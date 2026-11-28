"""Nightly 0050 v2 scan. Refreshes the data, applies the v2 rules, and writes the email to send.

Usage (from the project folder): python -I scripts/monitor_email.py data_live scripts/vendor data

Arguments: live data folder, vendor folder, folder used to seed the live folder on the first run.
Output: scans/latest_email.json (subject and body) and one appended line in scans/email_log.csv.
The research reports keep using the frozen data/ folder, so nightly updates never alter them.
"""
import csv
import datetime as dt
import importlib.util
import json
import os
import shutil
import sys
import traceback
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

UA = "Mozilla/5.0"
TAIPEI = dt.timezone(dt.timedelta(hours=8))
TIER_ACTION = {"tier1": "買進 30%（底倉）", "tier2": "加碼 40%", "tier3": "投入剩餘 30%（滿倉）"}
LINE = "=" * 40


def fetch(url, referer=None, accept=None):
    headers = {"User-Agent": UA}
    if referer:
        headers["Referer"] = referer
    if accept:
        headers["Accept"] = accept
        headers["X-Requested-With"] = "XMLHttpRequest"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
        return response.read()


def write_atomic(path, blob):
    temporary = path + ".tmp"
    with open(temporary, "wb") as handle:
        handle.write(blob)
    os.replace(temporary, path)


def refresh_yahoo(data_dir):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/{}?period1=0&period2=9999999999&interval=1d&events=split,div"
    for symbol, name in (("0050.TW", "yahoo_0050.json"), ("%5ETWII", "yahoo_twii.json")):
        blob = fetch(url.format(symbol))
        if not json.loads(blob)["chart"]["result"][0]["timestamp"]:
            raise ValueError("empty Yahoo response")
        write_atomic(os.path.join(data_dir, name), blob)


def refresh_wantgoo(data_dir):
    """WantGoo serves a rolling window, so new rows are merged into the stored history."""
    path = os.path.join(data_dir, "wantgoo_margin.json")
    page = "https://www.wantgoo.com/stock/margin-trading/market-price/taiex"
    base = "https://www.wantgoo.com/stock/0000A/margin-trading/"
    stored = {row["date"]: row for row in json.load(open(path, encoding="utf-8"))}
    for row in json.loads(fetch(base + "historical-lending-balance-long-term", referer=page, accept="application/json")):
        stored[row["date"]] = row
    try:  # newest row only; this endpoint answers 400 at times and the history above is enough
        latest = json.loads(fetch(base + "lending-balance", referer=page, accept="application/json"))
        if latest.get("date") and latest.get("marginRatio"):
            stored[latest["date"]] = latest
    except Exception:
        pass
    merged = [stored[key] for key in sorted(stored)]
    write_atomic(path, json.dumps(merged).encode("utf-8"))


def refresh_moneydj(data_dir):
    """MoneyDJ also serves a rolling window of 2000 days; merge by date."""
    path = os.path.join(data_dir, "moneydj_futures_oi.bcd")
    fresh = fetch("http://5850web.moneydj.com/z/zm/zmt/czmt.djbcd?BCDCN=6000&A=FITX&B=C").decode("latin-1").strip().split(" ")
    stored = open(path, encoding="latin-1").read().strip().split(" ")
    if len(fresh) != len(stored):
        raise ValueError("MoneyDJ columns changed")
    rows = {}
    for blocks in (stored, fresh):
        columns = [block.split(",") for block in blocks]
        for values in zip(*columns):
            rows[values[0]] = values
    ordered = [rows[key] for key in sorted(rows)]
    text = " ".join(",".join(column) for column in zip(*ordered))
    write_atomic(path, text.encode("latin-1"))


KGI = "https://kgiweb.moneydj.com/b2brwdCommon/jsondata/"
KGI_MARGIN = KGI + "32/06/4a/twstockdata.xdjjson?x=afterHours-market0002-1&b=d&c=300"
KGI_PB = KGI + "3d/cc/73/twstockdata.xdjjson?x=afterhours-market0005&b=m&c=240"


def kgi_rows(url):
    result = json.loads(fetch(url))["ResultSet"]
    if result.get("StatusCode") != 0 or not result.get("Result"):
        raise ValueError("empty KGI response")
    return result["Result"]


def refresh_kgi_pb(data_dir):
    """KGI's market P/B table (the same data as the 大盤PB比 page on kgi.com.tw), about 20 years of months."""
    rows = []
    for r in kgi_rows(KGI_PB):
        pb = float(r["V3"]) if r["V3"] else None
        rows.append({"month": r["V1"][:7].replace("/", "-"), "index": float(r["V2"]), "pb": pb, "updated": r["V4"]})
    rows.sort(key=lambda row: row["month"])
    if len(rows) < 60 or not rows[-1]["pb"]:
        raise ValueError("KGI P/B table incomplete")
    write_atomic(os.path.join(data_dir, "kgi_pb.json"), json.dumps(rows, ensure_ascii=False, indent=0).encode("utf-8"))


def refresh_kgi_margin(data_dir):
    """Fill the days WantGoo has not published with KGI's market margin ratio. Returns the days filled.

    KGI's figures match WantGoo's to within about 0.3 points, and a WantGoo row always replaces a KGI one.
    """
    path = os.path.join(data_dir, "wantgoo_margin.json")
    stored = {row["date"]: row for row in json.load(open(path, encoding="utf-8"))}
    filled = []
    for r in kgi_rows(KGI_MARGIN):
        day = dt.datetime.strptime(r["V1"], "%Y/%m/%d").date()
        stamp = int(dt.datetime(day.year, day.month, day.day, tzinfo=TAIPEI).timestamp() * 1000)
        if stamp in stored and stored[stamp].get("source") != "kgi":
            continue
        stored[stamp] = {"date": stamp, "marginRatio": float(r["V6"]) / 100.0, "source": "kgi"}
        filled.append(day)
    merged = [stored[key] for key in sorted(stored)]
    write_atomic(path, json.dumps(merged).encode("utf-8"))
    return filled


def fill_margin_from_twse(data_dir, day):
    """If WantGoo has not updated, apply the same formula to TWSE's own figures."""
    spec = importlib.util.spec_from_file_location("margin_fetch", os.path.join(HERE, "02_fetch_margin.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.estimate_for(day.strftime("%Y%m%d"))
    if "ratio" not in result:
        return False
    path = os.path.join(data_dir, "wantgoo_margin.json")
    rows = json.load(open(path, encoding="utf-8"))
    stamp = int(dt.datetime(day.year, day.month, day.day, tzinfo=TAIPEI).timestamp() * 1000)
    rows.append({"date": stamp, "marginRatio": result["ratio"] / 100.0, "source": "twse_estimate"})
    rows.sort(key=lambda row: row["date"])
    write_atomic(path, json.dumps(rows).encode("utf-8"))
    return True


def status_label(state):
    return {True: "ACTIVE", False: "OFF", None: "待更新"}[state]


def render(s):
    """Build the subject and body from a plain dictionary of readings."""
    day = s["date"]
    pending = [t for t in ("tier1", "tier2", "tier3") if s["state"][t] is None]
    fresh = [t for t in ("tier1", "tier2", "tier3") if s["new"][t]]
    waiting = [t for t in ("tier1", "tier2", "tier3") if s["state"][t] and not s["new"][t]]
    names = "/".join(t[-1] for t in fresh)

    if fresh:
        subject = f"🚨【0050買進訊號】觸發 Tier {names}！請確認明日開盤動作 ({day})"
        action = "；".join(f"Tier {t[-1]} 新訊號，下一交易日開盤{TIER_ACTION[t]}" for t in fresh)
        action = f"【買進】 {action}"
    elif pending:
        subject = f"[0050監控] 融資資料未更新，訊號待確認 ({day})"
        action = "【等待資料】 融資維持率尚未公布，Tier " + "/".join(t[-1] for t in pending) + " 暫時無法判定"
    elif waiting:
        subject = f"[0050監控] Tier {'/'.join(t[-1] for t in waiting)} 亮燈中，冷卻期內無新動作 ({day})"
        detail = "；".join(
            f"Tier {t[-1]} 已於 {s['last'][t]} 觸發，" + (f"冷卻期第 {s['since'][t]}/250 天" if s["since"][t] < 250 else "持續亮燈，需先熄燈再亮才算新訊號")
            for t in waiting)
        action = f"【不重複買進】 {detail}"
    else:
        subject = f"[0050監控] 今日無訊號 - 按兵不動 ({day})"
        action = "【按兵不動】 (未滿足任何進場條件，維持定期定額，保留現金)"

    mr = "待更新" if s["mr"] is None else f"{s['mr']:.1f}%"
    lines = [
        LINE, f"【0050 決策儀表板】 {day}", LINE, "[核心數據]",
        f"• 年線乖離率:     {s['bias']:+.1f}%  (門檻: -8.0%)",
        f"• 滾動3年P/B位階:  {s['rank3']:.1f}%  (Z: {s['z3']:+.2f}, 門檻: <=25%)",
        f"• 融資維持率:     {mr} (門檻: <140.0%)",
        f"• 外資淨空單:     {s['net_short']:,.0f}口 (分位: {s['short_rank']:.0f}%)",
        f"• 近20日回撤:     {s['drop20']:+.1f}%",
        "", "[訊號狀態]",
    ]
    lines += [f"• Tier {t[-1]}:  [ {status_label(s['state'][t])} ]" for t in ("tier1", "tier2", "tier3")]
    lines += ["", "[決策指令]", f">>> 動作: {action}", LINE]
    lines += [f"⚠ {note}" for note in s["notes"]]
    return subject, "\n".join(lines)


def scan(data_dir, seed_dir):
    if not os.path.isdir(data_dir):
        shutil.copytree(seed_dir, data_dir)
    now = dt.datetime.now(TAIPEI)
    today = now.date()
    notes = []
    kgi_days = []
    # KGI margin runs after WantGoo so that it only fills the days WantGoo has not published.
    for label, job in (("Yahoo", lambda: refresh_yahoo(data_dir)), ("玩股網", lambda: refresh_wantgoo(data_dir)),
                       ("凱基融資", lambda: kgi_days.extend(refresh_kgi_margin(data_dir))),
                       ("MoneyDJ", lambda: refresh_moneydj(data_dir)), ("凱基P/B", lambda: refresh_kgi_pb(data_dir))):
        try:
            job()
        except Exception as exc:
            notes.append(f"{label} 更新失敗，沿用舊資料 ({type(exc).__name__})")

    from signals_v2 import COOLDOWN, build_table, v1  # imported late: it reads sys.argv

    built = build_table(data_dir, pb_source="kgi")
    last_day = built.dates[-1].date()
    if last_day in kgi_days:
        notes.append("融資維持率取自凱基（玩股網尚未更新）")
    if built.table["mr"].isna().iloc[-1]:
        try:
            if fill_margin_from_twse(data_dir, last_day):
                built = build_table(data_dir, pb_source="kgi")
                notes.append("融資維持率取自證交所資料自算（玩股網尚未更新）")
        except Exception:  # falls through to the pending state below
            pass

    t = built.table
    row, previous = t.iloc[-1], t.iloc[-2]
    start = int(t["bias"].notna().values.argmax())
    usable = t.iloc[start:]
    mr_known = row["mr"] == row["mr"]
    mr_change_known = mr_known and previous["mr"] == previous["mr"]

    state = {"tier1": bool(row["tier1"])}
    if not row["bias10"]:
        state["tier2"] = False
    elif row["cheap"] or row["margin_on"]:
        state["tier2"] = True
    else:
        state["tier2"] = False if mr_change_known else None
    state["tier3"] = bool(row["mr135"]) if mr_known else None

    new, last, since = {}, {}, {}
    for tier in ("tier1", "tier2", "tier3"):
        picks = v1.first_triggers(usable[tier].values, COOLDOWN)
        final = len(usable) - 1
        new[tier] = bool(picks) and picks[-1] == final and state[tier] is True
        last[tier] = usable.index[picks[-1]].strftime("%Y-%m-%d") if picks else None
        since[tier] = final - picks[-1] if picks else None

    if last_day != today:
        notes.append(f"今日無新交易資料，顯示最近交易日 {last_day}")
    foreign_day = built.foreign.index[-1].date()
    net_short, short_rank = row["net_short"], row["short_rank"]
    if net_short != net_short:
        net_short, short_rank = built.foreign.iloc[-1], built.foreign_rank.iloc[-1]
        notes.append(f"外資資料停留在 {foreign_day}（僅供參考，不影響訊號）")

    return {
        "date": last_day.isoformat(), "bias": float(row["bias"]) * 100, "rank3": float(row["pb_rank3"]) * 100,
        "z3": float(row["pb_z3"]), "mr": float(row["mr"]) if mr_known else None, "net_short": float(net_short),
        "short_rank": float(short_rank) * 100, "drop20": float(row["drop20"]) * 100,
        "state": state, "new": new, "last": last, "since": since, "notes": notes,
    }


def main():
    data_dir, seed_dir = sys.argv[1], sys.argv[3]
    os.makedirs("scans", exist_ok=True)
    run_at = dt.datetime.now(TAIPEI).strftime("%Y-%m-%d %H:%M")
    try:
        readings = scan(data_dir, seed_dir)
        subject, body = render(readings)
        status = "ok"
    except Exception:
        readings = None
        subject = f"[0050監控] 掃描失敗，請檢查 ({run_at[:10]})"
        body = "今晚的掃描未完成，以下訊號無法判定。\n\n" + traceback.format_exc(limit=3)
        status = "failed"
    payload = {"run_at": run_at, "status": status, "subject": subject, "body": body, "readings": readings}
    write_atomic(os.path.join("scans", "latest_email.json"), json.dumps(payload, ensure_ascii=False, indent=1).encode("utf-8"))
    with open(os.path.join("scans", "email_log.csv"), "a", newline="", encoding="utf-8-sig") as handle:
        csv.writer(handle).writerow([run_at, status, subject])
    sys.stdout.reconfigure(encoding="utf-8")
    print(subject)
    print(body)
    return 0 if status == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())

"""Run the three-tier event study and write results.json.

Usage: python -I scripts/03_run_event_study.py <data_dir> <vendor_dir> <output_json>
"""
import glob
import json
import os
import re
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, sys.argv[2])
import xlrd  # noqa: E402
from common import load_0050, load_twii  # noqa: E402

HORIZONS = (250, 500, 750)
COOLDOWN = 250
WANTGOO_START = pd.Timestamp("2021-09-10")


def parse_market_pb(data_dir):
    values, no_market_row = {}, []
    for path in sorted(glob.glob(os.path.join(data_dir, "twse_pb", "*.zip"))):
        month = os.path.basename(path)[:6]
        with zipfile.ZipFile(path) as archive:
            book = xlrd.open_workbook(file_contents=archive.read(archive.infolist()[0]))
        found = None
        for sheet in book.sheets():
            for row in range(min(sheet.nrows, 40)):
                cells = [c for c in sheet.row_values(row) if str(c).strip()]
                if cells and str(cells[0]).replace(" ", "").replace("　", "") == "大盤":
                    numeric = []
                    for cell in cells[1:]:
                        try:
                            numeric.append(float(re.sub(r"[^\d.]", "", str(cell))))
                        except ValueError:
                            pass
                    found = numeric[-1] if numeric else None
                    break
            if found is not None:
                break
        if found is None:
            no_market_row.append(month)
        else:
            values[month] = found
    return values, no_market_row


def daily_pb(reports, twii):
    """Scale the last *published* month-end P/B by how far the index has moved since that month-end."""
    calendar = twii.index
    frame = pd.DataFrame({"period": calendar.to_period("M")}, index=calendar)
    month_end = frame.groupby("period").apply(lambda g: g.index[-1], include_groups=False)
    seventh = frame.groupby("period").apply(lambda g: g.index[min(6, len(g) - 1)], include_groups=False)
    rows = []
    for month in sorted(reports):
        period = pd.Period(month[:4] + "-" + month[4:], "M")
        following = period + 1
        if following not in seventh.index or period not in month_end.index:
            continue
        end_day = month_end[period]
        rows.append((seventh[following], reports[month], float(twii.loc[end_day])))
    series = pd.Series(np.nan, index=calendar, dtype=float)
    for position, (published, pb_value, index_level) in enumerate(rows):
        stop = rows[position + 1][0] if position + 1 < len(rows) else calendar[-1] + pd.Timedelta(days=1)
        window = (calendar >= published) & (calendar < stop)
        series[window] = twii[window] * pb_value / index_level
    return series.dropna()


def rolling_rank(values, window, minimum):
    out = np.full(len(values), np.nan)
    for i in range(len(values)):
        begin = max(0, i - window + 1)
        if i - begin + 1 >= minimum:
            sample = values[begin: i + 1]
            out[i] = float((sample <= values[i]).mean())
    return out


def load_margin(data_dir):
    records = json.load(open(os.path.join(data_dir, "wantgoo_margin.json"), encoding="utf-8"))
    wantgoo = pd.Series({pd.Timestamp(r["date"], unit="ms", tz="UTC").tz_convert("Asia/Taipei").normalize().tz_localize(None):
                         r["marginRatio"] * 100.0 for r in records}).sort_index()
    estimates, errors = {}, []
    for path in sorted(glob.glob(os.path.join(data_dir, "margin_est", "*.json"))):
        item = json.load(open(path, encoding="utf-8"))
        if "ratio" in item:
            estimates[pd.Timestamp(item["date"])] = item
        else:
            errors.append(item["date"])
    estimate = pd.Series({k: v["ratio"] for k, v in estimates.items()}).sort_index()
    unpriced = np.mean([v["unpriced"] / max(v["stocks"], 1) for v in estimates.values()])
    overlap = pd.concat([wantgoo.rename("wg"), estimate.rename("est")], axis=1).dropna()
    slope, intercept = np.polyfit(overlap["est"], overlap["wg"], 1)
    fitted = intercept + slope * overlap["est"]
    residual = overlap["wg"] - fitted
    calibration = {
        "slope": float(slope), "intercept": float(intercept), "n": int(len(overlap)),
        "r2": float(1 - (residual ** 2).sum() / ((overlap["wg"] - overlap["wg"].mean()) ** 2).sum()),
        "mean_abs_error": float(residual.abs().mean()), "max_abs_error": float(residual.abs().max()),
        "raw_mean_gap": float((overlap["est"] - overlap["wg"]).mean()),
        "failed_days": errors, "avg_unpriced_share": float(unpriced),
        "points": [[d.strftime("%Y-%m-%d"), round(float(a), 2), round(float(b), 2)]
                   for d, a, b in zip(overlap.index, overlap["est"], overlap["wg"])],
    }
    return wantgoo, intercept + slope * estimate, calibration


def load_foreign(data_dir):
    text = open(os.path.join(data_dir, "moneydj_futures_oi.bcd"), encoding="latin-1").read().strip()
    blocks = [b.split(",") for b in text.split(" ")]
    dates = pd.to_datetime(blocks[0], format="%Y%m%d")
    # Blocks are dealer / trust / foreign / total, each long, short, net.
    return pd.Series([-int(v) for v in blocks[9]], index=dates, dtype=float).sort_index()


def first_triggers(condition, cooldown):
    picks, last = [], -10 ** 9
    previous = False
    for i, active in enumerate(condition):
        if active and not previous and i - last >= cooldown:
            picks.append(i)
            last = i
        previous = bool(active)
    return picks


def stats(rows):
    returns = np.array([r["ret"] for r in rows], dtype=float)
    adverse = np.array([r["mae"] for r in rows], dtype=float)
    if len(returns) == 0:
        return {"n": 0}
    return {"n": int(len(returns)), "win": float((returns > 0).mean()), "mean": float(returns.mean()),
            "median": float(np.median(returns)), "best": float(returns.max()), "worst": float(returns.min()),
            "mae_mean": float(adverse.mean()), "mae_worst": float(adverse.min())}


def main(data_dir, output):
    prices, audit = load_0050(data_dir)
    twii = load_twii(data_dir)
    dates = prices.index
    n = len(dates)
    close, entry_px, low = prices["tr"].values, prices["tr_open"].values, prices["tr_low"].values

    reports, no_row = parse_market_pb(data_dir)
    pb_series = daily_pb(reports, twii)
    pb_rank = pd.Series(rolling_rank(pb_series.values, 2520, 756), index=pb_series.index)
    drop20 = twii / twii.rolling(20).max() - 1.0
    wantgoo, calibrated, calibration = load_margin(data_dir)
    foreign = load_foreign(data_dir)
    foreign_rank = pd.Series(rolling_rank(foreign.values, 756, 756), index=foreign.index)

    table = pd.DataFrame(index=dates)
    table["bias"] = prices["bias240"]
    table["pb"] = pb_series.reindex(dates, method="ffill")
    table["pb_rank"] = pb_rank.reindex(dates, method="ffill")
    table["drop20"] = drop20.reindex(dates, method="ffill")
    margin = calibrated.where(calibrated.index < WANTGOO_START).dropna()
    table["mr"] = pd.concat([margin, wantgoo]).reindex(dates)
    table["mr_up"] = table["mr"].diff() > 0
    table["net_short"] = foreign.reindex(dates)
    table["short_rank"] = foreign_rank.reindex(dates)

    table["pb_on"] = (table["pb"] < 1.6) | (table["pb_rank"] <= 0.25)
    table["bias8_on"] = table["bias"] <= -0.08
    table["bias10_on"] = table["bias"] <= -0.10
    table["margin_on"] = ((table["drop20"] <= -0.08) & table["mr_up"]) | (table["mr"] < 140)
    table["foreign_on"] = (table["short_rank"] >= 0.85) & (table["net_short"] > 0)
    table["low133"] = table["mr"] < 133
    table["tier1"] = table["bias8_on"]
    table["tier2"] = table["pb_on"] & table["bias10_on"] & table["margin_on"]
    table["tier3"] = (table["tier2"] & table["foreign_on"]) | table["low133"]

    start = int(np.argmax(table["bias"].notna().values))

    def forward(i, horizon):
        if i + horizon >= n or i + 1 >= n:
            return None
        entry = entry_px[i + 1]
        return {"ret": close[i + horizon] / entry - 1.0, "mae": float(low[i + 1: i + horizon + 1].min() / entry - 1.0)}

    def case(i):
        entry = entry_px[i + 1]
        end = min(i + 750, n - 1)
        window = low[i + 1: end + 1]
        trough_at = i + 1 + int(np.argmin(window))
        trough = float(window.min() / entry - 1.0)
        recover = 0
        if trough < 0:
            later = np.nonzero(close[trough_at:] >= entry)[0]
            recover = int(trough_at + later[0] - i) if len(later) else None
        row = table.iloc[i]
        item = {
            "date": dates[i].strftime("%Y-%m-%d"), "entry_date": dates[i + 1].strftime("%Y-%m-%d"),
            "pb": None if pd.isna(row["pb"]) else round(float(row["pb"]), 3),
            "pb_rank": None if pd.isna(row["pb_rank"]) else round(float(row["pb_rank"]), 3),
            "bias": round(float(row["bias"]), 4),
            "mr": None if pd.isna(row["mr"]) else round(float(row["mr"]), 1),
            "mr_source": "WantGoo" if dates[i] >= WANTGOO_START else "Estimate",
            "drop20": round(float(row["drop20"]), 4),
            "short_rank": None if pd.isna(row["short_rank"]) else round(float(row["short_rank"]), 3),
            "pb_on": bool(row["pb_on"]), "bias10_on": bool(row["bias10_on"]), "margin_on": bool(row["margin_on"]),
            "foreign_on": bool(row["foreign_on"]), "low133": bool(row["low133"]),
            "trough": trough, "trough_days": trough_at - i, "recover_days": recover,
            "days_available": int(n - 1 - i),
        }
        for horizon in HORIZONS:
            result = forward(i, horizon)
            item[f"ret{horizon}"] = None if result is None else result["ret"]
            item[f"mae{horizon}"] = None if result is None else result["mae"]
        return item

    usable = table.iloc[start:]
    offset = start
    event_index = {tier: [p + offset for p in first_triggers(usable[tier].values, COOLDOWN)]
                   for tier in ("tier1", "tier2", "tier3")}
    events = {tier: [case(i) for i in picks if i + 1 < n] for tier, picks in event_index.items()}

    summary, strict, baseline = {}, {}, {}
    for horizon in HORIZONS:
        key = str(horizon)
        rows = [r for r in (forward(i, horizon) for i in event_index["tier1"]) if r]
        summary[key] = stats(rows)
        strict_picks = [p + offset for p in first_triggers(usable["tier1"].values, horizon)]
        strict[key] = stats([r for r in (forward(i, horizon) for i in strict_picks) if r])
        baseline[key] = stats([r for r in (forward(i, horizon) for i in range(start, n)) if r])

    step = 5
    sample = table.iloc[start - 239 if start >= 239 else 0::step]
    chart = {
        "dates": [d.strftime("%Y-%m-%d") for d in sample.index],
        "tr": [round(float(v), 3) for v in prices["tr"].reindex(sample.index)],
        "bias": [None if pd.isna(v) else round(float(v) * 100, 2) for v in sample["bias"]],
        "pb": [None if pd.isna(v) else round(float(v), 3) for v in sample["pb"]],
        "pb_rank": [None if pd.isna(v) else round(float(v) * 100, 1) for v in sample["pb_rank"]],
    }
    mr_points = table["mr"].dropna()
    chart["mr"] = [[d.strftime("%Y-%m-%d"), round(float(v), 1), 1 if d < WANTGOO_START else 0] for d, v in mr_points.items()]
    fs = foreign.iloc[::5]
    chart["net_short"] = [[d.strftime("%Y-%m-%d"), int(v)] for d, v in fs.items()]

    active_days = {name: int(usable[name].sum()) for name in ("pb_on", "bias8_on", "bias10_on", "margin_on", "foreign_on", "low133", "tier1", "tier2", "tier3")}
    pb_months = sorted(reports)
    result = {
        "meta": {
            "price_first": dates[0].strftime("%Y-%m-%d"), "price_last": dates[-1].strftime("%Y-%m-%d"),
            "study_first": dates[start].strftime("%Y-%m-%d"), "study_days": int(n - start),
            "audit": audit, "pb_first": pb_months[0], "pb_last": pb_months[-1], "pb_months": len(pb_months),
            "pb_no_market_row": no_row,
            "pb_rolling_full_from": pb_rank.dropna().index[2520 - 756].strftime("%Y-%m-%d") if len(pb_rank.dropna()) > 1764 else None,
            "pb_rank_first": pb_rank.dropna().index[0].strftime("%Y-%m-%d"),
            "wantgoo_first": wantgoo.index[0].strftime("%Y-%m-%d"), "wantgoo_last": wantgoo.index[-1].strftime("%Y-%m-%d"),
            "wantgoo_days": int(len(wantgoo)), "estimated_days": int(margin.reindex(dates).notna().sum()),
            "foreign_first": foreign.index[0].strftime("%Y-%m-%d"),
            "foreign_rank_first": foreign_rank.dropna().index[0].strftime("%Y-%m-%d"),
            "latest": {
                "date": dates[-1].strftime("%Y-%m-%d"), "bias": float(table["bias"].iloc[-1]),
                "pb": float(table["pb"].iloc[-1]), "pb_rank": float(table["pb_rank"].iloc[-1]),
                "mr": float(table["mr"].iloc[-1]), "short_rank": float(table["short_rank"].iloc[-1]),
                "net_short": float(table["net_short"].iloc[-1]),
                "tier1": bool(table["tier1"].iloc[-1]), "tier2": bool(table["tier2"].iloc[-1]), "tier3": bool(table["tier3"].iloc[-1]),
            },
        },
        "calibration": calibration, "active_days": active_days, "events": events,
        "tier1_stats": summary, "tier1_strict": strict, "baseline": baseline, "chart": chart,
    }
    with open(output, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False)
    print(json.dumps({k: result[k] for k in ("active_days", "tier1_stats", "baseline", "tier1_strict")}, indent=0)[:2600])
    print({k: v for k, v in calibration.items() if k != "points"})
    for tier in events:
        print(tier, len(events[tier]), [e["date"] for e in events[tier]])
    print(result["meta"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[3])

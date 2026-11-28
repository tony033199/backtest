"""Estimate the market margin ratio from TWSE stock-level data, one trading day at a time.

Usage: python -I scripts/02_fetch_margin.py <data_dir>

Ratio estimate = sum(margin lots x 1000 x close) / total margin loan amount.
Only the days the event rules can use are fetched before WantGoo's history starts (2021-09-10):
days when 0050 is at least 8% below its 240-day average, and the trading day before each of them.
A sample of later days is fetched as well, to calibrate the estimate against WantGoo.
"""
import json
import os
import re
import sys
import time
import urllib.request

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_0050  # noqa: E402

UA = "Mozilla/5.0"
PAUSE_SECONDS = 2.6
WANTGOO_START = pd.Timestamp("2021-09-10")


def fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def number(text):
    cleaned = re.sub(r"<[^>]+>", "", str(text)).replace(",", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def estimate_for(day):
    margin = fetch_json(f"https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?date={day}&selectType=ALL&response=json")
    time.sleep(PAUSE_SECONDS)
    quotes = fetch_json(f"https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={day}&type=ALLBUT0999&response=json")
    time.sleep(PAUSE_SECONDS)
    if margin.get("stat") != "OK" or quotes.get("stat") != "OK":
        return {"date": day, "error": f"{margin.get('stat')}|{quotes.get('stat')}"}

    summary, detail = margin["tables"][0], margin["tables"][1]
    amount_row = next(row for row in summary["data"] if row[0].startswith("融資金額"))
    amount = number(amount_row[summary["fields"].index("今日餘額")]) * 1000.0
    if detail["fields"][6].strip() != "今日餘額":
        return {"date": day, "error": "unexpected margin columns"}

    table = next(t for t in quotes["tables"] if t.get("fields") and "收盤價" in t["fields"] and "證券代號" in t["fields"])
    code_at, close_at = table["fields"].index("證券代號"), table["fields"].index("收盤價")
    closes = {}
    for row in table["data"]:
        code = re.sub(r"<[^>]+>", "", row[code_at]).strip()
        closes[code] = number(row[close_at])

    value, stocks, unpriced = 0.0, 0, 0
    for row in detail["data"]:
        lots = number(row[6])
        if not lots:
            continue
        stocks += 1
        close = closes.get(row[0].strip())
        if close is None:
            unpriced += 1
            continue
        value += lots * 1000.0 * close
    return {"date": day, "market_value": value, "loan_amount": amount, "ratio": value / amount * 100.0,
            "stocks": stocks, "unpriced": unpriced}


def plan_days(data_dir):
    prices, _ = load_0050(data_dir)
    dates = prices.index
    flagged = prices["bias240"] <= -0.08
    wanted = set()
    for position in range(len(dates)):
        if flagged.iloc[position] and dates[position] < WANTGOO_START:
            wanted.add(dates[position])
            if position > 0:
                wanted.add(dates[position - 1])
    history = len(wanted)

    records = json.load(open(os.path.join(data_dir, "wantgoo_margin.json"), encoding="utf-8"))
    ratios = pd.Series({pd.Timestamp(r["date"], unit="ms", tz="UTC").tz_convert("Asia/Taipei").normalize().tz_localize(None):
                        r["marginRatio"] * 100.0 for r in records}).sort_index()
    calibration = set(ratios.index[::20]) | set(ratios.index[ratios < 142])
    wanted |= calibration
    print(f"history days={history}; calibration days={len(calibration)}; total={len(wanted)}", flush=True)
    return sorted(wanted)


def main(data_dir):
    out_dir = os.path.join(data_dir, "margin_est")
    os.makedirs(out_dir, exist_ok=True)
    days = plan_days(data_dir)
    failures = 0
    for count, stamp in enumerate(days, 1):
        day = stamp.strftime("%Y%m%d")
        path = os.path.join(out_dir, day + ".json")
        if os.path.exists(path):
            continue
        try:
            result = estimate_for(day)
            failures = 0
        except Exception as exc:
            failures += 1
            print(day, "retry later:", repr(exc)[:90], flush=True)
            if failures >= 5:
                print("stopping after repeated failures", flush=True)
                sys.exit(1)
            time.sleep(90)
            continue
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(result, handle)
        if count % 50 == 0:
            print(count, "/", len(days), day, result.get("ratio"), flush=True)
    print("finished", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])

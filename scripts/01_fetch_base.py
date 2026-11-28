"""Download the base datasets (everything except the day-by-day TWSE margin detail).

Usage: python -I scripts/01_fetch_base.py <data_dir>
Sources: Yahoo Finance (prices), TWSE monthly report (market P/B),
WantGoo (market margin ratio), MoneyDJ (foreign futures open interest).
"""
import json
import os
import sys
import time
import urllib.request

UA = "Mozilla/5.0"


def get(url, referer=None, accept=None):
    headers = {"User-Agent": UA}
    if referer:
        headers["Referer"] = referer
    if accept:
        headers["Accept"] = accept
        headers["X-Requested-With"] = "XMLHttpRequest"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def save(path, blob):
    with open(path, "wb") as fh:
        fh.write(blob)


def main(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    yahoo = "https://query1.finance.yahoo.com/v8/finance/chart/{}?period1=0&period2=9999999999&interval=1d&events=split,div"
    save(os.path.join(data_dir, "yahoo_0050.json"), get(yahoo.format("0050.TW")))
    save(os.path.join(data_dir, "yahoo_twii.json"), get(yahoo.format("%5ETWII")))
    print("yahoo ok", flush=True)

    page = "https://www.wantgoo.com/stock/margin-trading/market-price/taiex"
    blob = get("https://www.wantgoo.com/stock/0000A/margin-trading/historical-lending-balance-long-term",
               referer=page, accept="application/json")
    json.loads(blob)
    save(os.path.join(data_dir, "wantgoo_margin.json"), blob)
    print("wantgoo ok", flush=True)

    save(os.path.join(data_dir, "moneydj_futures_oi.bcd"),
         get("http://5850web.moneydj.com/z/zm/zmt/czmt.djbcd?BCDCN=6000&A=FITX&B=C"))
    print("moneydj ok", flush=True)

    pb_dir = os.path.join(data_dir, "twse_pb")
    os.makedirs(pb_dir, exist_ok=True)
    missing = []
    for year in range(2007, 2027):
        for month in range(1, 13):
            ym = f"{year}{month:02d}"
            if ym > "202610":
                continue
            path = os.path.join(pb_dir, ym + ".zip")
            if os.path.exists(path) and os.path.getsize(path) > 1000:
                continue
            url = f"https://www.twse.com.tw/staticFiles/inspection/inspection/04/001/{ym}_C04001.zip"
            try:
                blob = get(url)
                if blob[:2] != b"PK":
                    raise ValueError("not a zip")
                save(path, blob)
            except Exception as exc:  # recorded and reported, never silently filled
                missing.append((ym, repr(exc)[:60]))
            time.sleep(0.6)
    print("pb done; missing:", missing, flush=True)


if __name__ == "__main__":
    main(sys.argv[1])

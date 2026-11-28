"""Shared loading and cleaning for the 0050 event study."""
import json
import os

import numpy as np
import pandas as pd

SPLIT_BREAK = pd.Timestamp("2014-01-02")
LAST_UNSPLIT_DIVIDEND = pd.Timestamp("2014-12-31")

# Official TWSE ex-dividend records (TWT49U), NT$ per pre-split unit. Yahoo has no 2009-2012
# dividends and leaves 2014-10-24 unadjusted for the later 1-to-4 split.
TWSE_DIVIDENDS = {
    "2009-10-23": 1.00,
    "2010-10-25": 2.20,
    "2011-10-26": 1.95,
    "2012-10-24": 1.85,
    "2013-10-24": 1.35,
    "2014-10-24": 1.55,
}


def load_yahoo(path):
    result = json.load(open(path, encoding="utf-8"))["chart"]["result"][0]
    frame = pd.DataFrame(result["indicators"]["quote"][0])
    stamps = pd.to_datetime(result["timestamp"], unit="s", utc=True)
    frame.index = stamps.tz_convert("Asia/Taipei").normalize().tz_localize(None)
    frame.index.name = "date"
    return frame, result.get("events", {})


def load_twii(data_dir):
    frame, _ = load_yahoo(os.path.join(data_dir, "yahoo_twii.json"))
    return frame["close"].dropna()


def load_0050(data_dir):
    """Return split-consistent prices plus a total-return index and audit counts."""
    raw, events = load_yahoo(os.path.join(data_dir, "yahoo_0050.json"))
    audit = {"yahoo_rows": int(len(raw)), "null_rows_removed": int(raw["close"].isna().sum())}
    frame = raw.dropna(subset=["close"]).copy()
    audit["zero_volume_rows_removed"] = int((frame["volume"] == 0).sum())
    frame = frame[frame["volume"] > 0].copy()

    # Some Yahoo rows carry an open or low of zero; the close of that day is the only usable price.
    broken = (frame["open"].isna()) | (frame["open"] <= 0) | (frame["low"].isna()) | (frame["low"] <= 0)
    audit["zero_open_or_low_rows_repaired"] = int(broken.sum())
    frame.loc[broken, ["open", "low"]] = frame.loc[broken, "close"].values[:, None].repeat(2, axis=1)

    before_break = frame.index < SPLIT_BREAK
    audit["rows_divided_by_4"] = int(before_break.sum())
    for column in ["open", "high", "low", "close"]:
        frame.loc[before_break, column] = frame.loc[before_break, column] / 4.0

    dividends = pd.Series(0.0, index=frame.index)
    for day, amount in TWSE_DIVIDENDS.items():
        position = frame.index.searchsorted(pd.Timestamp(day))
        dividends.iloc[position] += amount / 4.0
    for item in events.get("dividends", {}).values():
        day = pd.Timestamp(item["date"], unit="s", tz="UTC").tz_convert("Asia/Taipei").normalize().tz_localize(None)
        if day > LAST_UNSPLIT_DIVIDEND:
            position = frame.index.searchsorted(day)
            if position < len(frame):
                dividends.iloc[position] += float(item["amount"])
    audit["dividends_used"] = int((dividends > 0).sum())

    growth = (frame["close"] + dividends) / frame["close"].shift(1)
    growth.iloc[0] = 1.0
    frame["tr"] = growth.cumprod() * frame["close"].iloc[0]
    scale = frame["tr"] / frame["close"]
    frame["tr_open"] = frame["open"] * scale
    # Yahoo has a couple of rows whose low sits above the close; take the true minimum.
    frame["tr_low"] = frame[["low", "open", "close"]].min(axis=1) * scale
    average = frame["tr"].rolling(240).mean()
    frame["bias240"] = frame["tr"] / average - 1.0
    frame["dividend"] = dividends
    return frame, audit

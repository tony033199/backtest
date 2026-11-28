"""The v2 signal rules, shared by the event study and the daily scan.

Import this from a script started as: python -I <script> <data_dir> <vendor_dir> ...
(03_run_event_study.py reads the vendor directory from sys.argv[2] when it is loaded.)
"""
import importlib.util
import os
import sys
from types import SimpleNamespace

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_spec = importlib.util.spec_from_file_location("v1_study", os.path.join(HERE, "03_run_event_study.py"))
v1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(v1)

from common import load_0050, load_twii  # noqa: E402

WINDOW = 756
COOLDOWN = 250
WANTGOO_START = v1.WANTGOO_START


def build_table(data_dir):
    """Return every input series plus the day-by-day v1 and v2 rule results."""
    prices, audit = load_0050(data_dir)
    twii = load_twii(data_dir)
    dates = prices.index
    reports, no_row = v1.parse_market_pb(data_dir)
    pb_series = v1.daily_pb(reports, twii)
    rank10 = pd.Series(v1.rolling_rank(pb_series.values, 2520, 756), index=pb_series.index)
    rank3 = pd.Series(v1.rolling_rank(pb_series.values, WINDOW, WINDOW), index=pb_series.index)
    roll = pb_series.rolling(WINDOW, min_periods=WINDOW)
    z3 = (pb_series - roll.mean()) / roll.std()
    drop20 = twii / twii.rolling(20).max() - 1.0
    wantgoo, calibrated, calibration = v1.load_margin(data_dir)
    foreign = v1.load_foreign(data_dir)
    foreign_rank = pd.Series(v1.rolling_rank(foreign.values, WINDOW, WINDOW), index=foreign.index)

    t = pd.DataFrame(index=dates)
    t["bias"] = prices["bias240"]
    t["pb"] = pb_series.reindex(dates, method="ffill")
    t["pb_rank10"] = rank10.reindex(dates, method="ffill")
    t["pb_rank3"] = rank3.reindex(dates, method="ffill")
    t["pb_z3"] = z3.reindex(dates, method="ffill")
    t["drop20"] = drop20.reindex(dates, method="ffill")
    margin = calibrated.where(calibrated.index < WANTGOO_START).dropna()
    t["mr"] = pd.concat([margin, wantgoo]).reindex(dates)
    t["mr_up"] = t["mr"].diff() > 0
    t["net_short"] = foreign.reindex(dates)
    t["short_rank"] = foreign_rank.reindex(dates)

    t["bias8"] = t["bias"] <= -0.08
    t["bias10"] = t["bias"] <= -0.10
    t["margin_on"] = ((t["drop20"] <= -0.08) & t["mr_up"]) | (t["mr"] < 140)
    t["foreign_on"] = (t["short_rank"] >= 0.85) & (t["net_short"] > 0)

    # v1, kept only so the two versions can be compared.
    t["v1_cheap"] = (t["pb"] < 1.6) | (t["pb_rank10"] <= 0.25)
    t["v1_tier1"] = t["bias8"]
    t["v1_tier2"] = t["v1_cheap"] & t["bias10"] & t["margin_on"]
    t["v1_tier3"] = (t["v1_tier2"] & t["foreign_on"]) | (t["mr"] < 133)

    # v2. Foreign futures are a displayed reading only and take no part in any v2 rule.
    t["cheap"] = (t["pb_rank3"] <= 0.25) | (t["pb_z3"] <= -1.2)
    t["tier1"] = t["bias8"]
    t["tier2"] = t["bias10"] & (t["margin_on"] | t["cheap"])
    t["mr135"] = t["mr"] < 135
    t["tier3"] = t["mr135"]

    return SimpleNamespace(prices=prices, audit=audit, twii=twii, dates=dates, reports=reports, no_row=no_row,
                           rank3=rank3, wantgoo=wantgoo, calibration=calibration, margin=margin, foreign=foreign,
                           foreign_rank=foreign_rank, table=t)

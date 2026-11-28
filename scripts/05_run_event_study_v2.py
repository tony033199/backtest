"""Run the v2 rules on the same data as v1 and write results_v2.json.

Usage: python -I scripts/05_run_event_study_v2.py <data_dir> <vendor_dir> <results_v1_json> <output_json>
"""
import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from signals_v2 import COOLDOWN, WANTGOO_START, build_table, v1  # noqa: E402

HORIZONS = (250, 500, 750)
FOCUS = {"2018 Q4 sell-off": ("2018-10-01", "2019-01-31"), "2022 bear market": ("2022-01-01", "2022-12-31")}


def main(data_dir, v1_path, output):
    built = build_table(data_dir)
    prices, audit, dates, t = built.prices, built.audit, built.dates, built.table
    reports, no_row, rank3, wantgoo, calibration = built.reports, built.no_row, built.rank3, built.wantgoo, built.calibration
    margin, foreign, foreign_rank = built.margin, built.foreign, built.foreign_rank
    n = len(dates)
    close, entry_px, low = prices["tr"].values, prices["tr_open"].values, prices["tr_low"].values

    start = int(np.argmax(t["bias"].notna().values))
    usable = t.iloc[start:]

    def forward(i, horizon):
        if i + horizon >= n or i + 1 >= n:
            return None
        entry = entry_px[i + 1]
        return {"ret": close[i + horizon] / entry - 1.0, "mae": float(low[i + 1: i + horizon + 1].min() / entry - 1.0)}

    def opt(value, digits):
        return None if pd.isna(value) else round(float(value), digits)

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
        row = t.iloc[i]
        item = {
            "date": dates[i].strftime("%Y-%m-%d"), "entry_date": dates[i + 1].strftime("%Y-%m-%d"),
            "pb": opt(row["pb"], 3), "pb_rank3": opt(row["pb_rank3"], 3), "pb_z3": opt(row["pb_z3"], 2),
            "pb_rank10": opt(row["pb_rank10"], 3), "bias": round(float(row["bias"]), 4),
            "mr": opt(row["mr"], 1), "mr_source": "WantGoo" if dates[i] >= WANTGOO_START else "Estimate",
            "drop20": opt(row["drop20"], 4), "short_rank": opt(row["short_rank"], 3),
            "cheap": bool(row["cheap"]), "margin_on": bool(row["margin_on"]), "foreign_on": bool(row["foreign_on"]),
            "mr135": bool(row["mr135"]), "bias10": bool(row["bias10"]),
            "v1_cheap": bool(row["v1_cheap"]),
            "trough": trough, "trough_days": trough_at - i, "recover_days": recover, "days_available": int(n - 1 - i),
        }
        for horizon in HORIZONS:
            result = forward(i, horizon)
            item[f"ret{horizon}"] = None if result is None else result["ret"]
            item[f"mae{horizon}"] = None if result is None else result["mae"]
        return item

    picks = {}
    for tier in ("tier1", "tier2", "tier3", "v1_tier1", "v1_tier2", "v1_tier3"):
        picks[tier] = [p + start for p in v1.first_triggers(usable[tier].values, COOLDOWN)]
    events = {tier: [case(i) for i in picks[tier] if i + 1 < n] for tier in ("tier1", "tier2", "tier3")}

    baseline = {str(h): v1.stats([r for r in (forward(i, h) for i in range(start, n)) if r]) for h in HORIZONS}
    tier_stats, strict = {}, {}
    for tier in ("tier1", "tier2", "tier3"):
        tier_stats[tier], strict[tier] = {}, {}
        for h in HORIZONS:
            tier_stats[tier][str(h)] = v1.stats([r for r in (forward(i, h) for i in picks[tier]) if r])
            spaced = [p + start for p in v1.first_triggers(usable[tier].values, h)]
            strict[tier][str(h)] = v1.stats([r for r in (forward(i, h) for i in spaced) if r])

    # Regression: the recomputed v1 must reproduce the published v1 event dates.
    published = json.load(open(v1_path, encoding="utf-8"))
    regression = {}
    for tier in ("tier1", "tier2", "tier3"):
        old = [e["date"] for e in published["events"][tier]]
        new = [dates[i].strftime("%Y-%m-%d") for i in picks["v1_" + tier]]
        regression[tier] = {"match": old == new, "v1_published": old, "v1_recomputed": new}

    focus = {}
    for name, (first, last) in FOCUS.items():
        w = t.loc[first:last]
        day = lambda s: None if not s.any() else s.index[s.values.argmax()].strftime("%Y-%m-%d")
        focus[name] = {
            "first": first, "last": last, "min_bias": float(w["bias"].min()),
            "min_bias_date": w["bias"].idxmin().strftime("%Y-%m-%d"),
            "min_mr": opt(w["mr"].min(), 1), "min_rank3": opt(w["pb_rank3"].min(), 3), "min_z3": opt(w["pb_z3"].min(), 2),
            "min_pb": opt(w["pb"].min(), 3), "min_rank10": opt(w["pb_rank10"].min(), 3),
            "days": {k: int(w[k].sum()) for k in ("bias8", "bias10", "margin_on", "cheap", "v1_cheap", "v1_tier2", "tier2", "v1_tier3", "tier3")},
            "first_on": {k: day(w[k]) for k in ("v1_tier1", "v1_tier2", "v1_tier3", "tier1", "tier2", "tier3")},
            "events": {k: [dates[i].strftime("%Y-%m-%d") for i in picks[k] if first <= dates[i].strftime("%Y-%m-%d") <= last]
                       for k in picks},
        }
        low_series = prices["tr_low"].loc[first:last]
        low_day = low_series.idxmin()
        focus[name]["low_date"] = low_day.strftime("%Y-%m-%d")
        focus[name]["first_cheap_gate"] = day(w["bias10"] & w["cheap"])
        focus[name]["first_margin_gate"] = day(w["bias10"] & w["margin_on"])
        focus[name]["cheap_gate_days"] = int((w["bias10"] & w["cheap"]).sum())
        focus[name]["margin_gate_days"] = int((w["bias10"] & w["margin_on"]).sum())
        fired = [i for i in picks["tier2"] if first <= dates[i].strftime("%Y-%m-%d") <= last]
        if fired:
            i = fired[0]
            focus[name]["tier2_trading_days_before_low"] = int(dates.get_loc(low_day) - i)
            focus[name]["tier2_buy_to_low"] = float(low_series.min() / entry_px[i + 1] - 1.0)
            focus[name]["tier2_ignored_later_days"] = int(w["tier2"].sum() - 1)

    # How much the unfetched pre-2021 margin days could matter for the 135% rule.
    full = t.loc[WANTGOO_START:]
    below = t[t["mr"] < 135]
    guard = {
        "wantgoo_days_under_135": int((full["mr"] < 135).sum()),
        "wantgoo_days_under_135_outside_bias8": int(((full["mr"] < 135) & ~full["bias8"]).sum()),
        "max_bias_under_135": float(below["bias"].max()),
        "estimate_days_under_135": int((t.loc[:WANTGOO_START - pd.Timedelta(days=1), "mr"] < 135).sum()),
    }

    step = 5
    sample = t.iloc[start - 239 if start >= 239 else 0::step]
    chart = {
        "dates": [d.strftime("%Y-%m-%d") for d in sample.index],
        "tr": [round(float(v), 3) for v in prices["tr"].reindex(sample.index)],
        "bias": [None if pd.isna(v) else round(float(v) * 100, 2) for v in sample["bias"]],
        "pb": [None if pd.isna(v) else round(float(v), 3) for v in sample["pb"]],
        "pb_rank3": [None if pd.isna(v) else round(float(v) * 100, 1) for v in sample["pb_rank3"]],
        "mr": [[d.strftime("%Y-%m-%d"), round(float(v), 1), 1 if d < WANTGOO_START else 0] for d, v in t["mr"].dropna().items()],
        "net_short": [[d.strftime("%Y-%m-%d"), int(v)] for d, v in foreign.iloc[::5].items()],
    }
    last = t.iloc[-1]
    latest = {"date": dates[-1].strftime("%Y-%m-%d"), "bias": float(last["bias"]), "pb": float(last["pb"]),
              "pb_rank3": float(last["pb_rank3"]), "pb_z3": float(last["pb_z3"]), "cheap": bool(last["cheap"]),
              "mr": float(last["mr"]), "short_rank": float(last["short_rank"]), "net_short": float(last["net_short"]),
              "drop20": float(last["drop20"]), "tier1": bool(last["tier1"]), "tier2": bool(last["tier2"]), "tier3": bool(last["tier3"])}
    active = {k: int(usable[k].sum()) for k in ("cheap", "v1_cheap", "bias8", "bias10", "margin_on", "foreign_on", "mr135", "tier1", "tier2", "tier3", "v1_tier2", "v1_tier3")}
    result = {
        "meta": {"price_first": dates[0].strftime("%Y-%m-%d"), "price_last": dates[-1].strftime("%Y-%m-%d"),
                 "study_first": dates[start].strftime("%Y-%m-%d"), "study_days": int(n - start), "audit": audit,
                 "pb_first": sorted(reports)[0], "pb_last": sorted(reports)[-1], "pb_months": len(reports), "pb_no_market_row": no_row,
                 "pb_rank3_first": rank3.dropna().index[0].strftime("%Y-%m-%d"),
                 "wantgoo_first": wantgoo.index[0].strftime("%Y-%m-%d"), "wantgoo_last": wantgoo.index[-1].strftime("%Y-%m-%d"),
                 "wantgoo_days": int(len(wantgoo)), "estimated_days": int(margin.reindex(dates).notna().sum()),
                 "foreign_first": foreign.index[0].strftime("%Y-%m-%d"), "foreign_rank_first": foreign_rank.dropna().index[0].strftime("%Y-%m-%d"),
                 "latest": latest},
        "calibration": {k: v for k, v in calibration.items() if k != "points"}, "active_days": active, "events": events,
        "stats": tier_stats, "strict": strict, "baseline": baseline, "v1_events": published["events"], "v1_tier_stats": published["tier1_stats"],
        "regression": regression, "focus": focus, "guard": guard, "chart": chart,
    }
    with open(output, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False)

    print("regression", {k: v["match"] for k, v in regression.items()})
    print("active", active)
    print("guard", guard)
    for tier in events:
        print(tier, len(events[tier]))
        for e in events[tier]:
            print("  ", e["date"], "bias", e["bias"], "pb", e["pb"], "r3", e["pb_rank3"], "z", e["pb_z3"], "mr", e["mr"], e["mr_source"], "short", e["short_rank"],
                  "cheap", e["cheap"], "margin", e["margin_on"], "mr135", e["mr135"], "ret", [None if e[f"ret{h}"] is None else round(e[f"ret{h}"], 3) for h in HORIZONS], "mae1y", None if e["mae250"] is None else round(e["mae250"], 3), "tr", round(e["trough"], 3), e["recover_days"])
    print("stats", json.dumps(tier_stats)[:1500])
    print("focus", json.dumps(focus, indent=0)[:2400])
    print("latest", latest)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[3], sys.argv[4])

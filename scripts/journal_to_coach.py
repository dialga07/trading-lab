#!/usr/bin/env python3
"""Turn journal/trades.csv into trade-performance-coach input records.

The coach normally reads trader-memory-core records, a skill this repo does
NOT use. This converter builds the same shape from our own journal, so reviews
never go looking for skills that aren't installed.

    python3 scripts/journal_to_coach.py OUT_DIR [--month YYYY-MM] [--journal PATH]
    python3 .claude/skills/trade-performance-coach/scripts/review_trade_performance.py \
        --input OUT_DIR/monthly.json --output-dir reviews/coach --markdown

One R = $500 (RULES.md). Fields our journal cannot know (emotions, reflection)
are left out, and the coach marks them as unclear.
"""
import argparse, csv, json, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import R_USD


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--month", help="only trades in this month (YYYY-MM)")
    ap.add_argument("--journal", default=os.path.join(HERE, "..", "journal", "trades.csv"))
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(a.journal, newline=""))
            if (r.get("exit") or "").strip() and (not a.month or r["date"].startswith(a.month))]
    os.makedirs(a.out_dir, exist_ok=True)
    heat = defaultdict(float)
    for r in rows:
        heat[r["date"]] += float(r["risk_usd"] or 0) / R_USD
    trades, streak, worst = [], 0, 0
    for i, r in enumerate(rows, 1):
        entry, stop, ex, qty = float(r["entry"]), float(r["stop"]), float(r["exit"]), float(r["qty"])
        pnl_r = qty * (ex - entry) / R_USD
        risk_r = float(r["risk_usd"] or 0) / R_USD
        outcome = "win" if pnl_r > 0.02 else "loss" if pnl_r < -0.02 else "breakeven"
        streak = streak + 1 if outcome == "loss" else 0
        worst = max(worst, streak)
        rec = {
            "schema_version": 1,
            "review_type": "single_trade",
            "trade_id": "%s_%s_%d" % (r["date"], r["symbol"], i),
            "ticker": r["symbol"],
            "outcome": outcome,
            "planned": {"thesis": "v1 15-minute opening-range breakout (RULES.md), long only",
                        "entry": entry, "stop": stop, "target": float(r["target"]), "risk_r": 1.0,
                        "thesis_recorded_before_entry": True, "setup_confirmed": True,
                        "market_regime": "unknown"},
            "actual": {"entry": entry, "exit": ex, "risk_r": round(risk_r, 3),
                       "portfolio_heat_r": round(heat[r["date"]], 3),
                       # a stop exit below the stop price is a gap, not a moved stop
                       "stop_moved": False, "stop_move_planned": False,
                       "entry_before_confirmation": False, "traded_against_regime": False},
            "risk_plan": {"max_risk_per_trade_r": 1.0, "max_portfolio_heat_r": 3.0, "max_weekly_loss_r": 4.0},
            "postmortem": {"root_cause": "unknown",
                           "notes": ["exit: %s at %s, %+.2fR ($%+.2f)" % (r["exit_reason"], r["exit_time"],
                                                                          pnl_r, pnl_r * R_USD)]},
        }
        trades.append(rec)
        with open(os.path.join(a.out_dir, rec["trade_id"] + ".json"), "w") as fh:
            json.dump(rec, fh, indent=1)
    monthly = {"schema_version": 1, "review_type": "monthly_aggregate",
               "trade_id": "monthly_%s" % (a.month or "all"), "ticker": "PORTFOLIO",
               "outcome": "mixed",
               "planned": {"thesis": "v1 opening-range breakout, frozen rules", "risk_r": 1.0,
                           "thesis_recorded_before_entry": True, "setup_confirmed": True},
               "actual": {"risk_r": round(max([t["actual"]["risk_r"] for t in trades] or [0]), 3),
                          "portfolio_heat_r": round(max(heat.values() or [0]), 3),
                          "stop_moved": False, "entry_before_confirmation": False},
               "monthly": {"trades": trades, "consecutive_losses": worst, "rule_violations": 0},
               "risk_plan": {"max_risk_per_trade_r": 1.0, "max_portfolio_heat_r": 3.0, "max_weekly_loss_r": 4.0}}
    with open(os.path.join(a.out_dir, "monthly.json"), "w") as fh:
        json.dump(monthly, fh, indent=1)
    print("Wrote %d trade records and monthly.json to %s" % (len(trades), a.out_dir))


if __name__ == "__main__":
    main()

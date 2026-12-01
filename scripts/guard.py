#!/usr/bin/env python3
"""Capital-protection circuit breaker. Run before any new entry.

Prints one line and exits 0 for OK, or 1 for HALT (no new entries):
  - this week (Mon-Fri, New York) is down 8R or more (4R until 2026-12-01)
  - the test's peak-to-trough drawdown has reached 15R (the pass/fail limit)
R = dollar P&L / $500, the same measure as scripts/stats.py.
Exits (stops, targets, the 15:50 flatten) are never blocked.
"""
import csv, json, datetime, os, sys

R_USD, WEEK_LIMIT, DD_LIMIT = 500.0, 8.0, 15.0
PATH = os.path.join(os.path.dirname(__file__), "..", "journal", "trades.csv")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else PATH
    today = datetime.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else datetime.date.today()
    monday = today - datetime.timedelta(days=today.weekday())
    since = None
    try:
        since = json.load(open(os.path.join(os.path.dirname(__file__), "..", "trader", "config.json"))).get("count_from")
    except (OSError, ValueError):
        pass
    week = eq = peak = dd = 0.0
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if not (r.get("exit") or "").strip():
                continue
            pnl = float(r["qty"]) * (float(r["exit"]) - float(r["entry"])) / R_USD
            if not since or (r.get("date") or r.get("exit_date") or r.get("entry_date") or "") >= since:   # drawdown: current rules version only
                eq += pnl
                peak = max(peak, eq)
                dd = max(dd, peak - eq)
            if datetime.date.fromisoformat(r.get("exit_date") or r.get("date")) >= monday:
                week += pnl
    if dd >= DD_LIMIT:
        print("HALT: drawdown %.1fR has reached the %.0fR limit. No new entries; tell the owner." % (dd, DD_LIMIT))
        return 1
    if week <= -WEEK_LIMIT:
        print("HALT: this week is %+.1fR (limit -%.0fR). No new entries until Monday." % (week, WEEK_LIMIT))
        return 1
    print("OK: week %+.1fR, drawdown %.1fR (limits -%.0fR a week, %.0fR in total)." % (week, dd, WEEK_LIMIT, DD_LIMIT))
    return 0


if __name__ == "__main__":
    sys.exit(main())

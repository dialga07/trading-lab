#!/usr/bin/env python3
"""Capital-protection circuit breaker. Run before any new entry.

Prints one line and exits 0 for OK, or 1 for HALT (no new entries):
  - this week (Mon-Fri, New York) is down 8R or more (4R until 2026-12-01)
  - the test's peak-to-trough drawdown has reached 15R (the pass/fail limit)
R = dollar P&L / $500, the same measure as scripts/stats.py.
Exits (stops, targets, the 15:50 flatten) are never blocked.
"""
import datetime, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import R_USD, closed, count_from, path as repo_path, pnl_usd, rows, trade_date

WEEK_LIMIT, DD_LIMIT = 8.0, 15.0
PATH = repo_path("journal", "trades.csv")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else PATH
    today = datetime.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else datetime.date.today()
    monday = today - datetime.timedelta(days=today.weekday())
    since, _ = count_from(path)   # drawdown: current rules version only (a backtest file: all)
    week = eq = peak = dd = 0.0
    for r in rows(path):
        if not closed(r):
            continue
        pnl = pnl_usd(r) / R_USD
        if not since or trade_date(r) >= since:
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

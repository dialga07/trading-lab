#!/usr/bin/env python3
"""Pass/fail report for the frozen v1 test. Reads journal/trades.csv."""
import csv, math, os, sys
from collections import defaultdict

SLIP = 0.03
PATH = os.path.join(os.path.dirname(__file__), "..", "journal", "trades.csv")


def main():
    rows = []
    with open(PATH, newline="") as f:
        for r in csv.DictReader(f):
            if (r.get("r_multiple") or "").strip():
                rows.append(r)
    n = len(rows)
    print("v1 closed trades: %d" % n)
    if n == 0:
        print("No closed trades yet.")
        return 0
    rs = [float(r["r_multiple"]) - SLIP for r in rows]
    mean = sum(rs) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in rs) / (n - 1)) if n > 1 else float("nan")
    se = sd / math.sqrt(n) if n > 1 else float("nan")
    lo, hi = mean - 1.96 * se, mean + 1.96 * se
    eq = peak = dd = 0.0
    for x in rs:
        eq += x
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    months = defaultdict(float)
    for r, x in zip(rows, rs):
        months[r["date"][:7]] += x
    wins = sum(1 for x in rs if x > 0)
    good_months = sum(1 for v in months.values() if v > 0)
    print("win rate %.1f%%, mean R after %.2fR slippage %+.3f, 95%% CI [%+.3f, %+.3f]"
          % (100.0 * wins / n, SLIP, mean, lo, hi))
    print("total %+.2fR, max drawdown %.2fR, months %d (%d profitable)"
          % (eq, dd, len(months), good_months))
    tests = [
        ("sample (>=200 trades, >=3 months)", n >= 200 and len(months) >= 3),
        ("edge (mean > +0.20R)", mean > 0.20),
        ("confidence (CI low > 0)", n > 1 and lo > 0),
        ("drawdown (< 15R)", dd < 15),
        ("consistency (>= 2/3 months profitable)", good_months * 3 >= 2 * len(months)),
    ]
    for name, ok in tests:
        print("  %-42s %s" % (name, "PASS" if ok else "not yet / FAIL"))
    if n >= 100 and hi < 0.05:
        print("EARLY STOP: the CI's upper edge is under +0.05R after 100+ trades. No edge worth finding.")
    print("VERDICT: %s" % ("PASS - eligible for small live test" if all(ok for _, ok in tests)
                           else "NOT READY - do not go live"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

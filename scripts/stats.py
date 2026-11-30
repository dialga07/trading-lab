#!/usr/bin/env python3
"""Pass/fail report for the frozen v1 test. Reads journal/trades.csv."""
import csv, json, math, os, sys
from collections import defaultdict

SLIP = 0.03
R_USD = 500.0
PATH = os.path.join(os.path.dirname(__file__), "..", "journal", "trades.csv")


def count_from():
    """First date of the current rules version (trader/config.json). Earlier trades
    stay in the journal but don't count toward pass/fail."""
    try:
        cfg = json.load(open(os.path.join(os.path.dirname(__file__), "..", "trader", "config.json")))
        return cfg.get("count_from"), cfg.get("rules_version", "v?")
    except (OSError, ValueError):
        return None, "v?"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else PATH
    since, ver = count_from()
    if os.path.abspath(path) != os.path.abspath(PATH):
        since, ver = None, "file"          # a backtest or other file: count everything
    rows, earlier = [], 0
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if (r.get("exit") or "").strip():
                if since and r["date"] < since:
                    earlier += 1
                    continue
                rows.append(r)
    n = len(rows)
    print("%s closed trades: %d  (%s)%s" % (ver, n, os.path.relpath(path),
          "; %d earlier-version trades not counted" % earlier if earlier else ""))
    if n == 0:
        print("No closed trades yet.")
        return 0
    # One R = the $500 planned risk (config max_loss_per_trade_usd). A trade's result
    # is its dollar P&L / $500, minus 0.03R slippage scaled to the dollars it risked.
    # (Price-based R overstates trades whose size the $25k order cap shrank.)
    def dollar_r(r):
        try:
            qty, entry, ex = float(r["qty"]), float(r["entry"]), float(r["exit"])
            risk_usd = float(r.get("risk_usd") or 0) or qty * (entry - float(r["stop"]))
        except (KeyError, ValueError):
            return float(r["r_multiple"]) - SLIP
        return qty * (ex - entry) / R_USD - SLIP * risk_usd / R_USD
    rs = [dollar_r(r) for r in rows]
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
    print("R = dollar P&L / $500. win rate %.1f%%, mean R after %.2fR slippage %+.3f, 95%% CI [%+.3f, %+.3f]"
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
    halted = False
    try:
        for d in csv.DictReader(open(os.path.join(os.path.dirname(__file__), "..", "journal", "days.csv"), newline="")):
            if (not since or d.get("date", "") >= since) and "drawdown" in (d.get("status", "") + d.get("notes", "")).lower() \
                    and "halt" in (d.get("status", "") + d.get("notes", "")).lower():
                halted = True
    except OSError:
        pass
    # Not-a-gamble check on the win rate itself: the Wilson 95% lower bound of the true
    # win rate must beat the break-even win rate implied by this strategy's own payoff
    # (average loss / (average win + average loss)); 35% if there's no data yet.
    p_hat = wins / n
    z = 1.96
    wil_lo = ((p_hat + z * z / (2 * n) - z * math.sqrt(p_hat * (1 - p_hat) / n + z * z / (4 * n * n)))
              / (1 + z * z / n))
    win_rs = [x for x in rs if x > 0]
    loss_rs = [-x for x in rs if x <= 0]
    if win_rs and loss_rs:
        avg_w, avg_l = sum(win_rs) / len(win_rs), sum(loss_rs) / len(loss_rs)
        breakeven = avg_l / (avg_w + avg_l)
    else:
        breakeven = 0.35
    gate = [
        ("win rate >= 51%", p_hat >= 0.51, "%.1f%%" % (100.0 * p_hat)),
        ("win rate not luck (95%% low > break-even %.0f%%)" % (100 * breakeven), wil_lo > breakeven,
         "%.1f%%" % (100 * wil_lo)),
        ("average R > +0.30", mean > 0.30, "%+.3f" % mean),
        ("95% low > 0", n > 1 and lo > 0, "%+.3f" % lo if n > 1 else "-"),
        ("drawdown < 15R, never halted", dd < 15 and not halted, "%.2fR%s" % (dd, ", HALTED" if halted else "")),
    ]
    print("GO-LIVE GATE (decision Sat Feb 20 2027, trades through Fri Feb 19; go-live Mon Feb 22 2027):")
    for name, ok, now in gate:
        print("  %-46s %-10s %s" % (name, now, "PASS" if ok else "not yet / FAIL"))
    print("GO-LIVE: %s" % ("PASS - eligible, owner decides" if all(ok for _, ok, _ in gate) else "NOT READY - keep paper trading"))
    print("VERDICT: %s" % ("PASS - eligible for small live test" if all(ok for _, ok in tests)
                           else "NOT READY - do not go live"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

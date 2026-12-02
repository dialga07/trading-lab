#!/usr/bin/env python3
"""Does locking in profit help? Replays the same ORB entries (v2: 9:50 scan, stop at
the range midpoint, 2R target, flat at 15:50) with different ways to move the stop
once a trade is winning, on the cached 5-minute charts.

    python3 backtest/lock_test.py --cache DIR [--scan-at 09:50]

Exit variants (a new stop applies from the NEXT 5-minute bar, so a bar that both
reaches the trigger and dips back is never counted in our favour):
  fixed            the current rule: stop and target never move
  BE at +1R        once price reaches entry + 1R, stop moves to the entry
  BE at +0.5R      the same, earlier
  lock 0.5R at 1R  at +1R, stop moves to entry + 0.5R
  trail 1R         at +1R, stop follows the highest high minus 1R
Costs: 0.03R a trade.
"""
import argparse, datetime, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
from common import load_module

orb = load_module("backtest/orb_backtest.py", "orb_backtest")
COST_R = 0.03


def load(cache):
    syms = sorted(set(open(os.path.join(cache, "liquid.txt")).read().split()) | set(orb.ETFS))
    data, _ = orb.fetch(syms, cache, 0)
    data = {s: orb.split_by_day(v) for s, v in data.items()}
    prev = {}
    for sym, by_day in data.items():
        last = {}
        for d, s in by_day.items():
            ses = orb.scan.session(d)
            for i, ts in enumerate(s["t"]):
                c = s["c"][i]
                if c is not None and ses and orb.scan.OPEN <= orb.scan.ts_to_eastern(ts).time() < ses[1]:
                    last[d] = c
        ds = sorted(last)
        prev[sym] = {ds[k]: last[ds[k - 1]] for k in range(1, len(ds))}
    days = sorted({d for b in data.values() for d in b})
    today = orb.scan.to_eastern(datetime.datetime.now(datetime.timezone.utc)).date()
    days = [d for d in days if d < today and orb.scan.session(d)][1:]
    return data, prev, days


def exit_with(after, fill, stop0, target, flat, how):
    risk = fill - stop0
    stop, hi, armed = stop0, fill, False
    for b in after:
        if b["start"] >= flat:
            return b["o"], "flatten"
        if b["o"] <= stop:
            return b["o"], "stop"
        if b["l"] <= stop:
            return stop, ("stop" if stop < fill else "locked")
        if target is not None and b["h"] >= target:
            return (b["o"] if b["o"] > target else target), "target"
        hi = max(hi, b["h"])
        # move the stop for the NEXT bar
        if how == "BE at +1R" and hi >= fill + risk:
            stop = max(stop, fill)
        elif how == "BE at +0.5R" and hi >= fill + 0.5 * risk:
            stop = max(stop, fill)
        elif how == "lock 0.5R at 1R" and hi >= fill + risk:
            stop = max(stop, fill + 0.5 * risk)
        elif how == "trail 1R" and (armed or hi >= fill + risk):
            armed = True
            stop = max(stop, hi - risk)
        elif how.startswith("lock+trail") and (armed or hi >= fill + risk):
            armed = True
            gap = float(how.split()[1].rstrip("R"))
            stop = max(stop, fill + 0.5 * risk, hi - gap * risk)
        elif how.startswith("trail-from-start") :
            gap = float(how.split()[1].rstrip("R"))
            stop = max(stop, hi - gap * risk)
    return after[-1]["c"], "flatten"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--scan-at", default="09:50")
    ap.add_argument("--max-trades", type=int, default=999, help="best-ranked trades a day (live: 3)")
    a = ap.parse_args()
    hh, mm = a.scan_at.split(":")
    orb.SCAN_AT = datetime.time(int(hh), int(mm))
    orb.MAX_TRADES = a.max_trades
    data, prev, days = load(a.cache)
    entries = []
    for d in days:
        t, _, _ = orb.simulate_day(d, data, prev)
        for tr in t:
            entries.append((d, tr))
    ways = ("fixed", "lock 0.5R at 1R", "trail 1R", "lock+trail 1R", "lock+trail 0.75R", "lock+trail 0.5R",
            "trail-from-start 1R", "trail-from-start 0.75R",
            "lock+trail 1R no target", "lock+trail 1.5R no target", "lock+trail 2R no target")
    res = {w: [] for w in ways}
    reasons = {w: {} for w in ways}
    for d, tr in entries:
        s = orb.scan.session(d)
        flat = min(datetime.datetime.combine(d, orb.FLAT_AT), datetime.datetime.combine(d, s[1]) - datetime.timedelta(minutes=10))
        cut = datetime.datetime.combine(d, orb.SCAN_AT)
        after = [b for b in orb.bars_with_open(data[tr["symbol"]][d], d) if b["start"] >= cut]
        fill, stop, target = float(tr["entry"]), float(tr["stop"]), float(tr["target"])
        for w in ways:
            runner = w.endswith("no target")
            ex, why = exit_with(after, fill, stop, None if runner else target, flat, w.replace(" no target", ""))
            res[w].append((ex - fill) / (fill - stop) - COST_R)
            reasons[w][why] = reasons[w].get(why, 0) + 1
    n = len(entries)
    print("%d trades over %d days (scan %s, stop at range midpoint, 2R target)\n" % (n, len(days), a.scan_at))
    print("%-16s %7s %6s %10s %9s  %s" % ("way", "avg R", "win%", "95% range", "worst run", "how trades ended"))
    for w in ways:
        r = res[w]
        m = sum(r) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in r) / (n - 1))
        eq, peak, dd = 0, 0, 0
        for x in r:
            eq += x; peak = max(peak, eq); dd = max(dd, peak - eq)
        print("%-16s %+7.3f %5.0f%% %+.2f/%+.2f %8.1fR  %s" % (
            w, m, 100 * sum(x > 0 for x in r) / n, m - 1.96 * sd / math.sqrt(n), m + 1.96 * sd / math.sqrt(n),
            dd, ", ".join("%s %d" % kv for kv in sorted(reasons[w].items(), key=lambda kv: -kv[1]))))


if __name__ == "__main__":
    main()

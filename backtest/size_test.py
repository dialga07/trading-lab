#!/usr/bin/env python3
"""One big trade or many small ones? Replays the 60-day ORB backtest trades on a
small live account, whole shares, with costs, stopping at a 40% loss.

    python3 backtest/size_test.py [--start 50 200 1000] [--fractional]

Ways to use the money (each day, signals taken in time order; all trades end the
same day, so the full balance is back the next morning):
  spread 2%     risk 2% of the balance a trade, as many trades as cash allows
  spread 5%     risk 5% a trade
  top 3         the first 3 signals of the day, a third of the cash each
  top 2         the first 2 signals, half the cash each
  all-in 1      the first signal of the day with all the cash
Costs: 0.05% of the price each way (spread + slippage).
"""
import argparse, csv, math, os
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
COST = 0.0005


def load():
    days = defaultdict(list)
    for r in csv.DictReader(open(os.path.join(HERE, "results", "trades-yahoo60d.csv"))):
        e, s, x = float(r["entry"]), float(r["stop"]), float(r["exit"])
        if e > s > 0:
            days[r["date"]].append((r["entry_time"], r["symbol"], e, s, x))
    return [sorted(v) for _, v in sorted(days.items())]


def shares(dollars, price, frac):
    return dollars / price if frac else math.floor(dollars / price)


def run(days, start, how, frac):
    eq, peak, mdd, trades, wins, stopped, pnl_list = start, start, 0.0, 0, 0, False, []
    for sigs in days:
        if eq <= start * 0.6:
            stopped = True
            break
        cash, day = eq, 0.0
        if how.startswith("spread"):
            pct = 0.02 if how == "spread 2%" else 0.05
            picks = [(sg, None) for sg in sigs]
        else:
            n = {"top 3": 3, "top 2": 2, "all-in 1": 1}[how]
            picks = [(sg, eq / n) for sg in sigs[:n]]
        for (t, sym, e, s, x), alloc in picks:
            if how.startswith("spread"):
                q = min(eq * pct / (e - s), cash / e)
                q = q if frac else math.floor(q)
            else:
                q = shares(min(alloc, cash), e, frac)
            if q <= 0 or q * e < 1:
                continue
            p = q * (x - e) - q * (e + x) * COST
            cash -= q * e
            day += p
            trades += 1
            wins += p > 0
            pnl_list.append(p)
        eq += day
        peak = max(peak, eq)
        mdd = max(mdd, (peak - eq) / peak)
    avg = sum(pnl_list) / len(pnl_list) if pnl_list else 0
    return {"end": eq, "ret": (eq / start - 1) * 100, "mdd": mdd * 100, "trades": trades,
            "win": 100 * wins / trades if trades else 0, "avg": avg, "stopped": stopped}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=float, nargs="+", default=[50, 200, 1000])
    ap.add_argument("--fractional", action="store_true")
    a = ap.parse_args()
    days = load()
    print("%d trading days, %d signals%s\n" % (len(days), sum(map(len, days)), " (fractional shares)" if a.fractional else " (whole shares)"))
    for st in a.start:
        print("Start $%.0f" % st)
        print("  %-10s %9s %8s %9s %7s %6s %9s  %s" % ("way", "end $", "return", "worst dip", "trades", "win%", "avg $/tr", ""))
        for how in ("spread 2%", "spread 5%", "top 3", "top 2", "all-in 1"):
            r = run(days, st, how, a.fractional)
            print("  %-10s %9.2f %+7.1f%% %8.1f%% %7d %5.0f%% %+9.2f  %s" % (
                how, r["end"], r["ret"], r["mdd"], r["trades"], r["win"], r["avg"], "HIT -40% STOP" if r["stopped"] else ""))
        print()


if __name__ == "__main__":
    main()

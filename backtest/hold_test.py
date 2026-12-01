#!/usr/bin/env python3
"""Does holding winners overnight beat selling everything at 15:50?

Takes the trades orb_backtest.py made (sold at 15:50 unless the stop or target
hit first) and replays the ones still open at 15:50 under a hold rule:

  hold if, at the close of the 15:45 bar, the trade is up at least MIN_R
  (in R from the fill) and the price is still above the opening-range high.
  Then the stop moves (breakeven, or kept), the target stays, and the
  position is walked through the next days' 5-minute bars: a gap through the
  stop fills at the open; it's sold at 15:50 on the last allowed day.

    python3 backtest/hold_test.py --cache DIR --trades backtest/results/X.csv
"""
import argparse, csv, datetime, gzip, importlib.util, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("bt", os.path.join(HERE, "orb_backtest.py"))
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)
scan = bt.scan


def load(cache, sym, memo):
    if sym not in memo:
        with gzip.open(os.path.join(cache, sym + ".json.gz"), "rt") as fh:
            memo[sym] = bt.split_by_day(scan.parse_chart(fh.read(), sym))
    return memo[sym]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--trades", required=True)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.trades)))
    memo = {}
    variants = [("flat every night (v2)", None, None, None)]
    for min_r in (0.5, 1.0):
        for days in (1, 3, 5):
            for stop in ("breakeven", "original"):
                variants.append(("hold if >= +%.1fR, %s stop, max %d day%s" % (min_r, stop, days, "" if days == 1 else "s"), min_r, days, stop))
    print("%d trades from %s\n" % (len(rows), os.path.basename(a.trades)))
    print("%-46s %6s %7s %8s %9s %6s" % ("rule", "held", "win %", "avg R", "total R", "gaps"))
    for name, min_r, days, stop_mode in variants:
        rs, held, gaps = [], 0, 0
        for t in rows:
            qty, fill, stop, target = float(t["qty"]), float(t["entry"]), float(t["stop"]), float(t["target"])
            pnl = qty * (float(t["exit"]) - fill)
            if min_r is not None and t["exit_reason"].startswith("flatten"):
                day = datetime.date.fromisoformat(t["date"])
                by_day = load(a.cache, t["symbol"], memo)
                today = bt.bars_with_open(by_day.get(day, {"t": []}), day) if day in by_day else []
                b345 = [b for b in today if b["start"].time() == datetime.time(15, 45)]
                rng = today[:3]
                if b345 and len(rng) == 3:
                    px, orh = b345[0]["c"], max(b["h"] for b in rng)
                    if (px - fill) / (fill - stop) >= min_r and px > orh:
                        held += 1
                        st = fill if stop_mode == "breakeven" else stop
                        later = sorted(d for d in by_day if d > day and scan.session(d))[:days]
                        ex = None
                        for k, d in enumerate(later):
                            bars = bt.bars_with_open(by_day[d], d)
                            for i, b in enumerate(bars):
                                last_day = k == len(later) - 1
                                if last_day and b["start"].time() >= datetime.time(15, 50):
                                    ex = b["o"]; break
                                if b["o"] <= st:
                                    ex = b["o"]; gaps += 1 if i == 0 else 0; break
                                if b["l"] <= st:
                                    ex = st; break
                                if b["h"] >= target:
                                    ex = max(target, b["o"]) if b["o"] > target else target; break
                            if ex is not None:
                                break
                        if ex is None:  # ran out of data: keep the 15:50 sale
                            ex = float(t["exit"]); held -= 1
                        pnl = qty * (ex - fill)
            rs.append(pnl / 500 - 0.03 * float(t["risk_usd"]) / 500)
        n = len(rs)
        print("%-46s %6d %6.1f%% %+8.3f %+9.2f %6d" % (name, held, 100 * sum(r > 0 for r in rs) / n, sum(rs) / n, sum(rs), gaps))


if __name__ == "__main__":
    sys.exit(main())

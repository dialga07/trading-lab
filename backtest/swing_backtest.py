#!/usr/bin/env python3
"""Swing 'breakout and hold' backtest on 2 years of daily bars (Yahoo).

Entries (decided on a day's close, bought at the next day's open):
  breakout:     close above the prior 20-day high close, volume >= 1.5x its
                20-day average, close above the 50-day average
  anticipation: close within 3% below the prior 20-day high, last 10 days'
                high-low range under 8%, close above the 50-day average
Initial stop: entry - 2 x ATR(14). Exits (on a close, sold next open):
  trail  : close below (highest close since entry - 2.5 x ATR)
  ma50   : close below the 50-day average
  (and the initial stop, hit intraday at the stop, or at the open on a gap)
One position per symbol at a time. R = (exit - entry) / (entry - stop),
minus SLIP R for costs. Liquid names only ($5+, $20M+ average daily value).

    python3 backtest/swing_backtest.py --cache DIR [--symbols-file liquid.txt]
"""
import argparse, json, math, os, sys, time, gzip
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
from common import load_module, scanner
scan = scanner()
swing = load_module("scripts/swing.py", "swing")   # the live S1 rules
SLIP = 0.05


def fetch(cache, syms, pause=0.25):
    out = {}
    for i, s in enumerate(syms):
        p = os.path.join(cache, s + ".d2y.json.gz")
        if not os.path.exists(p):
            try:
                txt = scan.yahoo_get(scan.chart_path(s, "2y", "1d"))
                with gzip.open(p, "wt") as fh:
                    fh.write(txt)
                time.sleep(pause)
            except Exception:
                continue
        try:
            with gzip.open(p, "rt") as fh:
                d = scan.parse_chart(fh.read(), s)
        except Exception:
            continue
        rows = [(d["t"][k], d["o"][k], d["h"][k], d["l"][k], d["c"][k], d["v"][k] or 0)
                for k in range(len(d["t"])) if None not in (d["o"][k], d["h"][k], d["l"][k], d["c"][k])]
        if len(rows) > 260:
            out[s] = rows
        if (i + 1) % 200 == 0:
            print("  %d of %d" % (i + 1, len(syms)), file=sys.stderr)
    return out


def sim(rows, entry_kind, exit_kind, mkt=None):
    o = [r[1] for r in rows]; h = [r[2] for r in rows]; l = [r[3] for r in rows]; c = [r[4] for r in rows]; v = [r[5] for r in rows]
    n = len(rows); trades = []
    bars = [{"o": r[1], "h": r[2], "l": r[3], "c": r[4], "v": r[5]} for r in rows]
    tr = [h[0] - l[0]] + [max(h[k] - l[k], abs(h[k] - c[k - 1]), abs(l[k] - c[k - 1])) for k in range(1, n)]
    k = 60
    while k < n - 1:
        ma50 = sum(c[k - 49:k + 1]) / 50
        hi20 = max(c[k - 20:k]); av20 = sum(c[j] * v[j] for j in range(k - 20, k)) / 20
        atr = sum(tr[k - 13:k + 1]) / 14
        ok_liq = c[k] >= 5 and av20 >= 20e6
        mkt_ok = True if mkt is None else mkt.get(time.strftime("%Y-%m-%d", time.gmtime(rows[k][0])), False)
        if not mkt_ok:
            sig = False
        elif entry_kind == "breakout":   # the live S1 rule, exactly (scripts/swing.py)
            sig = swing.signal(bars, k) is not None
        else:                            # research only: not a live rule
            rng = (max(h[k - 9:k + 1]) - min(l[k - 9:k + 1])) / c[k]
            sig = ok_liq and c[k] > ma50 and hi20 * 0.97 <= c[k] <= hi20 and rng < 0.08
        if not sig:
            k += 1; continue
        e = o[k + 1]; stop = e - 2 * atr
        if stop <= 0 or e <= stop:
            k += 1; continue
        risk = e - stop; hiC = e; j = k + 1; ex = None
        while j < n:
            if l[j] <= stop:
                ex = min(o[j], stop) if o[j] < stop else stop; break
            hiC = max(hiC, c[j])
            atrj = sum(tr[j - 13:j + 1]) / 14
            m50 = sum(c[j - 49:j + 1]) / 50
            out = (exit_kind == "trail" and c[j] < swing.trail_level(hiC, atrj)) or (exit_kind == "ma50" and c[j] < m50)
            if out and j + 1 < n:
                ex = o[j + 1]; j += 1; break
            j += 1
        if ex is None:
            ex = c[-1]
        trades.append({"t": rows[k + 1][0], "days": j - (k + 1), "r": (ex - e) / risk - SLIP})
        k = j
    return trades


def report(name, ts):
    if not ts:
        print("%-38s no trades" % name); return
    rs = [t["r"] for t in ts]; n = len(rs); m = sum(rs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in rs) / (n - 1)) if n > 1 else 0
    by = defaultdict(list)
    for t in ts:
        by[time.strftime("%Y", time.gmtime(t["t"]))].append(t["r"])
    yrs = "  ".join("%s %+.3f" % (y, sum(v) / len(v)) for y, v in sorted(by.items()))
    print("%-38s n=%5d win %4.1f%% avg %+.3fR CI[%+.3f,%+.3f] hold %4.1fd | %s" % (
        name, n, 100 * sum(x > 0 for x in rs) / n, m, m - 1.96 * sd / math.sqrt(n), m + 1.96 * sd / math.sqrt(n),
        sum(t["days"] for t in ts) / n, yrs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", required=True)
    ap.add_argument("--symbols-file")
    a = ap.parse_args()
    syms = open(a.symbols_file or os.path.join(a.cache, "liquid.txt")).read().split()
    data = fetch(a.cache, syms)
    print("%d symbols with 2 years of daily bars" % len(data))
    spy = fetch(a.cache, ["SPY"]).get("SPY", [])
    sc = [r[4] for r in spy]
    mkt = {time.strftime("%Y-%m-%d", time.gmtime(spy[k][0])): sc[k] > sum(sc[k - 49:k + 1]) / 50 for k in range(49, len(spy))}
    up = sum(mkt.values()); print("SPY above its 50-day average on %d of %d days" % (up, len(mkt)))
    for ek in ("breakout", "anticipation"):
        for xk in ("trail", "ma50"):
            for label, m in (("", None), (" + SPY>50d", mkt)):
                ts = [t for s, rows in data.items() for t in sim(rows, ek, xk, m)]
                report("%s, %s exit%s" % (ek, xk, label), ts)


if __name__ == "__main__":
    sys.exit(main())

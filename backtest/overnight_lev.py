#!/usr/bin/env python3
"""Does holding a leveraged fund overnight pay when the day's move is still strong?
Daily Yahoo bars, up to 20 years (since each fund launched).

    python3 backtest/overnight_lev.py

"Thesis intact" at the close (a daily proxy of the owner's hold idea, 2026-12-09):
  the fund closed up on the day, in the top 30% of its day range, above its 20-day
  average, and SPY agrees (long funds: SPY above its 50-day; inverse: below).
For those days it compares selling at the close (what we do) with holding:
  overnight = next open / close - 1; hold a day = next close / close - 1.
Long-fund results are shown next to every day as a baseline. Costs: 0.05% a trade.
"""
import math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from common import scanner
scan = scanner()
LONG = ["TQQQ", "SOXL", "UPRO", "SPXL", "TNA", "TECL", "FAS", "LABU", "TSLL", "NVDL", "CONL", "MSTU"]
INV = ["SQQQ", "SOXS", "SPXS", "TZA", "FAZ", "LABD", "TSLQ", "NVD", "MSTZ", "UVXY", "VXX"]
COST = 0.0005


def daily(sym):
    d = scan.parse_chart(scan.yahoo_get(scan.chart_path(sym, "20y", "1d")), sym)
    out = []
    for i in range(len(d["t"])):
        o, h, l, c = d["o"][i], d["h"][i], d["l"][i], d["c"][i]
        if None not in (o, h, l, c) and h > l:
            out.append((scan.ts_to_eastern(d["t"][i]).date(), o, h, l, c))
    return out


def stats(xs):
    if not xs:
        return "none"
    n = len(xs); m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)) if n > 1 else 0
    xs2 = sorted(xs)
    return "n=%5d avg %+.2f%% (95%% %+.2f/%+.2f) win %2.0f%% worst %+.1f%% 5th pct %+.1f%%" % (
        n, 100 * m, 100 * (m - 1.96 * sd / math.sqrt(n)), 100 * (m + 1.96 * sd / math.sqrt(n)),
        100 * sum(x > 0 for x in xs) / n, 100 * xs2[0], 100 * xs2[int(0.05 * n)])


spy = daily("SPY")
spy_ok = {}
for i in range(50, len(spy)):
    spy_ok[spy[i][0]] = spy[i][4] > sum(r[4] for r in spy[i - 50:i]) / 50
res = {k: [] for k in ("long_over", "long_day", "inv_over", "inv_day", "all_over")}
first = {}
for group, syms in (("long", LONG), ("inv", INV)):
    for s in syms:
        try:
            rows = daily(s)
        except Exception as e:
            print("skip", s, e); continue
        first[s] = rows[0][0] if rows else None
        for i in range(20, len(rows) - 1):
            d, o, h, l, c = rows[i]
            no, nc = rows[i + 1][1], rows[i + 1][4]
            if group == "long":
                res["all_over"].append(no / c - 1 - COST)
            if d not in spy_ok:
                continue
            sma = sum(r[4] for r in rows[i - 20:i]) / 20
            strong = c > o and (c - l) / (h - l) >= 0.7 and c > sma
            agree = spy_ok[d] if group == "long" else not spy_ok[d]
            if strong and agree:
                res[group + "_over"].append(no / c - 1 - COST)
                res[group + "_day"].append(nc / c - 1 - COST)
print("data since:", ", ".join("%s %s" % (s, d) for s, d in sorted(first.items(), key=lambda kv: kv[1] or "")))
print("long funds, every day, hold overnight:      ", stats(res["all_over"]))
print("long funds, thesis intact, hold overnight:  ", stats(res["long_over"]))
print("long funds, thesis intact, hold 1 more day: ", stats(res["long_day"]))
print("inverse,    thesis intact, hold overnight:  ", stats(res["inv_over"]))
print("inverse,    thesis intact, hold 1 more day: ", stats(res["inv_day"]))

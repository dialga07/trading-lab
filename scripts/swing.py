#!/usr/bin/env python3
"""S1 swing track: breakout entries and the trailing stop (RULES.md, "S1 swing").

    python3 scripts/swing.py scan  [--write]      # after ~15:45: tomorrow's buy list
    python3 scripts/swing.py trail [--write]      # open swing positions: hold or sell
    python3 scripts/swing.py size SYM --price P    # shares and stop for a buy now

Rules (same as backtest/swing_backtest.py, 2 years, stocks + ETFs):
  market  SPY close above its 50-day average, else no new entries
  entry   close above the prior 20-day high close, volume >= 1.5x its 20-day
          average, close above its own 50-day average, price >= $5,
          20-day average dollar volume >= $20M
  stop    entry - 2 x ATR(14) (a GTC stop order at the broker)
  trail   sell when a close is below (highest close since entry - 2.5 x ATR)
  skip    daily range (ATR) under 0.5% of the price: pinned stocks, e.g. pending buyouts
  size    risk $500 a trade, at most $10,000 a position, swing total <= $40,000
Daily bars from Yahoo (free, can lag). Read-only: it never places orders.
"""
import argparse, csv, datetime, gzip, importlib.util, json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, scanner
scan = scanner()

ETFS = ("SPY QQQ IWM DIA MDY RSP XLK XLF XLE XLV XLI XLY XLP XLU XLB XLRE XLC SMH SOXX IBB XBI KRE XHB ITB "
        "XRT IGV KWEB FXI EEM EFA EWJ EWZ INDA EWG GLD SLV GDX GDXJ USO UNG TLT IEF HYG LQD ARKK TAN URA COPX").split()
RISK_USD, MAX_POS_USD, MAX_SWING_USD = 500.0, 10000.0, 40000.0
SIGNALS = os.path.join(ROOT, "trader", "swing_signals.json")
JOURNAL = os.path.join(ROOT, "journal", "swing.csv")
COLS = ["entry_date", "symbol", "kind", "qty", "entry", "stop", "atr", "high_close", "trail",
        "exit_date", "exit", "exit_reason", "r_multiple", "stop_order_id", "notes"]


def bars(sym, rng="1y"):
    d = scan.parse_chart(scan.yahoo_get(scan.chart_path(sym, rng, "1d")), sym)
    out = []
    for k in range(len(d["t"])):
        o, h, l, c, v = d["o"][k], d["h"][k], d["l"][k], d["c"][k], (d["v"][k] or 0)
        if None not in (o, h, l, c):
            out.append({"d": scan.ts_to_eastern(d["t"][k]).date().isoformat(), "o": o, "h": h, "l": l, "c": c, "v": v})
    return out


def atr14(b, k=None):
    """ATR(14) at bar k (default: the last bar)."""
    k = len(b) - 1 if k is None else k
    if k < 14:
        return None
    return sum(max(b[j]["h"] - b[j]["l"], abs(b[j]["h"] - b[j - 1]["c"]), abs(b[j]["l"] - b[j - 1]["c"]))
               for j in range(k - 13, k + 1)) / 14


def market_ok():
    b = bars("SPY")
    c = [x["c"] for x in b]
    ma = sum(c[-50:]) / 50
    return c[-1] > ma, c[-1], ma


def signal(b, k=None):
    """The S1 entry signal on bar k's close (default: the last bar). The live scan and
    backtest/swing_backtest.py both call this, so they test the same rule."""
    k = len(b) - 1 if k is None else k
    if k < 59:
        return None
    last = b[k]
    hi20 = max(x["c"] for x in b[k - 20:k]); ma50 = sum(x["c"] for x in b[k - 49:k + 1]) / 50
    av_v = sum(x["v"] for x in b[k - 20:k]) / 20; av_dv = sum(x["c"] * x["v"] for x in b[k - 20:k]) / 20
    a = atr14(b, k)
    if a is None or a / last["c"] < 0.005:   # pinned stocks (pending buyouts) don't trend
        return None
    if last["c"] < 5 or av_dv < 20e6 or last["c"] <= ma50 or last["c"] <= hi20 or av_v <= 0 or last["v"] < 1.5 * av_v:
        return None
    return {"close": round(last["c"], 4), "hi20": round(hi20, 4), "ma50": round(ma50, 4), "atr": round(a, 4),
            "vol_x": round(last["v"] / av_v, 2), "dollar_volume": round(last["c"] * last["v"])}


def trail_level(high_close, atr):
    """The S1 trailing exit: sell on a close below this."""
    return high_close - 2.5 * atr


def cmd_scan(a):
    ok, spy, ma = market_ok()
    print("Market: SPY %.2f vs 50-day %.2f -> %s" % (spy, ma, "new swing entries ALLOWED" if ok else "NO new swing entries"))
    syms = [l.split("|")[0] for l in open(os.path.join(ROOT, "trader", "universe.txt")) if "|" in l]
    syms = [s for s in syms if s.replace(".", "").isalpha()]
    if ok:  # fast pre-filter: 1 month of daily closes, 20 symbols a request
        liquid = []
        for k in range(0, len(syms), scan.SPARK_MAX):
            try:
                res = scan.parse_spark(scan.yahoo_get(scan.spark_path(syms[k:k + scan.SPARK_MAX], "1mo", "1d")))
            except Exception:
                continue
            for sym, ser in res.items():
                cl = [x for x in ser["c"] if x]; vo = [x for x in (ser.get("v") or []) if x]
                avg_v = (sum(vo) / len(vo)) if vo else ((ser.get("meta") or {}).get("regularMarketVolume") or 0)
                if cl and cl[-1] >= 5 and cl[-1] * avg_v >= 20e6:
                    liquid.append(sym)
            time.sleep(0.2)
        print("Liquid pre-filter: %d of %d stocks" % (len(liquid), len(syms)))
        if len(liquid) < 200:
            raise SystemExit("Liquid pre-filter found only %d stocks: Yahoo data looks wrong, no signals written." % len(liquid))
        syms = liquid
    syms = syms + ETFS
    hits, failed = [], 0
    if ok:
        from concurrent.futures import ThreadPoolExecutor
        def one(s):
            try:
                sig = signal(bars(s))
            except Exception:
                return s, None, True
            return s, sig, False
        with ThreadPoolExecutor(max_workers=4) as pool:
            for s, sig, bad in pool.map(one, sorted(set(syms))):
                failed += bad
                if sig:
                    sig.update(symbol=s, kind="etf" if s in ETFS else "stock"); hits.append(sig)
        hits.sort(key=lambda x: -x["dollar_volume"])
    doc = {"date": datetime.date.today().isoformat(), "market_ok": ok, "spy": spy, "spy_ma50": round(ma, 2),
           "scanned": len(set(syms)) if ok else 0, "etfs": len(ETFS), "failed": failed, "signals": hits}
    for h in hits[:15]:
        print("  %-6s %-5s close %8.2f > 20d high %8.2f  vol %.1fx  ATR %.2f" % (h["symbol"], h["kind"], h["close"], h["hi20"], h["vol_x"], h["atr"]))
    print("%d signals%s" % (len(hits), (" (%d charts failed)" % failed) if failed else ""))
    if a.write:
        json.dump(doc, open(SIGNALS, "w"), indent=1); print("Wrote trader/swing_signals.json")


def open_rows():
    if not os.path.exists(JOURNAL):
        return []
    return [r for r in csv.DictReader(open(JOURNAL, newline="")) if not (r.get("exit") or "").strip()]


def cmd_trail(a):
    rows = open_rows()
    if not rows:
        print("No open swing positions."); return
    allr = list(csv.DictReader(open(JOURNAL, newline="")))
    for r in rows:
        b = [x for x in bars(r["symbol"], "6mo")]
        since = [x for x in b if x["d"] >= r["entry_date"]]
        hc = max([float(r.get("high_close") or 0)] + [x["c"] for x in since])
        atr = atr14(b); trail = trail_level(hc, atr); last = b[-1]["c"]
        action = "SELL (close below trail)" if last < trail else "HOLD"
        print("%-6s last %.2f  high close %.2f  trail %.2f  stop %.2f  -> %s" % (r["symbol"], last, hc, trail, float(r["stop"]), action))
        for x in allr:
            if x is not None and x["symbol"] == r["symbol"] and x["entry_date"] == r["entry_date"] and not (x.get("exit") or "").strip():
                x["high_close"] = "%.4f" % hc; x["trail"] = "%.4f" % trail
    if a.write:
        with open(JOURNAL, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLS); w.writeheader(); w.writerows(allr)
        print("Updated journal/swing.csv (high_close, trail)")


def cmd_size(a):
    sig = None
    if os.path.exists(SIGNALS):
        sig = next((s for s in json.load(open(SIGNALS))["signals"] if s["symbol"] == a.symbol.upper()), None)
    if not sig:
        print("NO: %s isn't in today's swing signals." % a.symbol); return 1
    open_usd = sum(float(r["qty"]) * float(r["entry"]) for r in open_rows())
    stop = round(a.price - 2 * sig["atr"], 2)
    if stop <= 0:
        print("NO: stop would be at or below zero."); return 1
    qty = int(min(RISK_USD / (a.price - stop), MAX_POS_USD / a.price, max(0, MAX_SWING_USD - open_usd) / a.price))
    if qty < 1:
        print("NO: no room (swing positions open: $%.0f of $%.0f)." % (open_usd, MAX_SWING_USD)); return 1
    print(json.dumps({"symbol": a.symbol.upper(), "qty": qty, "price": a.price, "stop": stop, "atr": sig["atr"],
                      "risk_usd": round(qty * (a.price - stop), 2), "value_usd": round(qty * a.price, 2),
                      "swing_open_after_usd": round(open_usd + qty * a.price, 2)}))
    return 0


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan"); p.add_argument("--write", action="store_true")
    p = sub.add_parser("trail"); p.add_argument("--write", action="store_true")
    p = sub.add_parser("size"); p.add_argument("symbol"); p.add_argument("--price", type=float, required=True)
    a = ap.parse_args()
    if not os.path.exists(JOURNAL):
        with open(JOURNAL, "w", newline="") as fh:
            csv.writer(fh).writerow(COLS)
    return {"scan": cmd_scan, "trail": cmd_trail, "size": cmd_size}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())

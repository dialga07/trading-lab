#!/usr/bin/env python3
"""Replay the frozen v1 strategy (RULES.md) on past 5-minute bars.

It uses the scanner's own code (session_bars, usable, orb_hit, the NYSE
calendar), so a breakout here is the same breakout the live 10:17 run sees.

Per trading day:
  1. Scan at 10:15 ET: every liquid chart whose first close above the 15-minute
     opening-range high happened by 10:15.
  2. Rank the hits by price x volume so far (9:30-10:15), most traded first.
  3. Walk the list, taking up to 3 trades that pass:
       - not up more than 8% from yesterday's close at entry
       - fill above the stop, and reward:risk from the fill >= 1.5
  4. Entry: market at the open of the 10:15 bar (about when the 10:17 run fills).
     Stop: the opening-range midpoint, rounded down to the cent (exit.py default).
     Target: 2R from the trigger price (exit.py default; the bracket's fixed price).
  5. Exit: the first bar whose low touches the stop (a gap below it fills at the
     open), or whose high touches the target. Both in one bar counts as the stop
     (conservative). Otherwise market at the 15:50 bar's open (early-close days:
     10 minutes before the close).

R = (exit - fill) / (fill - stop). scripts/stats.py takes 0.03R slippage off
each trade.

Not modelled (live v1 has these filters, so it can only skip trades this keeps):
earnings-day skips, news halts and offerings, the bid/ask spread filter,
FOMC/CPI/NFP days. The universe is today's liquid names (mild survivorship
bias). Data: Yahoo 5-minute bars, about the last 60 days only.
"""
import argparse, csv, datetime, gzip, importlib.util, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location("scan", os.path.join(ROOT, ".claude/skills/trader-scanner/scan.py"))
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

ETFS = ["SPY", "QQQ", "IWM", "DIA", "XLK", "XLF", "XLE", "SMH"]
N_RANGE = 3                      # 15-minute range = three 5-minute bars
SCAN_AT = datetime.time(10, 15)
FLAT_AT = datetime.time(15, 50)
MAX_TRADES, MAX_GAP_PCT, MIN_RR, TARGET_R = 3, 8.0, 1.5, 2.0
STOP_MODE = "mid"
COLS = ["date", "symbol", "setup", "entry_time", "entry", "stop", "target", "qty", "risk_usd",
        "exit_time", "exit", "exit_reason", "r_multiple", "notes"]


def bars_with_open(series, day):
    """All regular-session 5-minute bars of `day`, each with o/h/l/c."""
    s = scan.session(day)
    if not s:
        return []
    out = {}
    o = series.get("o") or [None] * len(series["t"])
    for i, ts in enumerate(series["t"]):
        c, h, l = series["c"][i], (series.get("h") or [None])[i], (series.get("l") or [None])[i]
        if None in (c, h, l, o[i]):
            continue
        et = scan.ts_to_eastern(ts)
        if et.date() != day or et.second or et.minute % 5 or not (scan.OPEN <= et.time() < s[1]):
            continue
        out[et] = {"start": et, "o": float(o[i]), "h": float(h), "l": float(l), "c": float(c),
                   "v": (series.get("v") or [0])[i] or 0}
    return [out[k] for k in sorted(out)]


def fetch(symbols, cache, pause):
    os.makedirs(cache, exist_ok=True)
    data, failed = {}, 0
    for i, sym in enumerate(symbols):
        p = os.path.join(cache, sym + ".json.gz")
        if not os.path.exists(p):
            try:
                txt = scan.yahoo_get(scan.chart_path(sym, "60d", "5m"))
                with gzip.open(p, "wt") as fh:
                    fh.write(txt)
                time.sleep(pause)
            except Exception:
                failed += 1
                continue
        try:
            with gzip.open(p, "rt") as fh:
                data[sym] = scan.parse_chart(fh.read(), sym)
        except Exception:
            failed += 1
        if (i + 1) % 100 == 0:
            print("  charts %d of %d" % (i + 1, len(symbols)), file=sys.stderr)
    return data, failed


def liquid_symbols(universe_path, min_price, min_avg_vol, pause):
    syms = scan.symbols_from_file(universe_path)
    keep = []
    for k in range(0, len(syms), scan.SPARK_MAX):
        chunk = syms[k:k + scan.SPARK_MAX]
        try:
            res = scan.parse_spark(scan.yahoo_get(scan.spark_path(chunk, "1mo", "1d")))
        except Exception:
            continue
        for sym, s in res.items():
            closes = [c for c in s["c"] if c]
            vols = [v for v in (s.get("v") or []) if v]
            if not closes:
                continue
            avg_v = (sum(vols) / len(vols)) if vols else (s["meta"].get("regularMarketVolume") or 0)
            if closes[-1] >= min_price and avg_v >= min_avg_vol:
                keep.append(sym)
        time.sleep(pause)
    return keep


def split_by_day(series):
    """{date: sub-series} so each day's bars are converted once, not once per day."""
    out = {}
    keys = ("t", "c", "o", "h", "l", "v")
    for i, ts in enumerate(series["t"]):
        d = scan.ts_to_eastern(ts).date()
        sub = out.setdefault(d, {k: [] for k in keys})
        for k in keys:
            col = series.get(k)
            sub[k].append(col[i] if col else None)
    for sub in out.values():
        sub["meta"] = series.get("meta") or {}
    return out


def simulate_day(day, data, prev_close):
    s = scan.session(day)
    cutoff = datetime.datetime.combine(day, SCAN_AT)
    close_dt = datetime.datetime.combine(day, s[1])
    flat = min(datetime.datetime.combine(day, FLAT_AT), close_dt - datetime.timedelta(minutes=10))
    hits = []
    for sym, by_day in data.items():
        series = by_day.get(day)
        if not series:
            continue
        done = scan.session_bars(series, day, cutoff)
        if not scan.usable(done, day, cutoff, N_RANGE):
            continue
        h = scan.orb_hit(done, N_RANGE)
        if not h:
            continue
        hits.append((sum(b["c"] * b["v"] for b in done), sym, h))
    hits.sort(reverse=True)
    trades, skips = [], []
    for _, sym, h in hits:
        if len(trades) >= MAX_TRADES:
            break
        full = bars_with_open(data[sym][day], day)
        after = [b for b in full if b["start"] >= cutoff]
        if not after or after[0]["start"] != cutoff:
            skips.append((sym, "no 10:15 bar"))
            continue
        fill = after[0]["o"]
        if STOP_MODE == "low":
            stop = int(h["or_low"] * 100) / 100.0
        else:
            stop = int(((h["or_high"] + h["or_low"]) / 2) * 100) / 100.0
        trig = h["price"]
        target = round(trig + TARGET_R * (trig - stop), 2)
        pc = prev_close.get(sym, {}).get(day)
        if pc and (fill / pc - 1) * 100 > MAX_GAP_PCT:
            skips.append((sym, "up more than 8%"))
            continue
        if fill <= stop or fill >= target:
            skips.append((sym, "fill outside stop/target"))
            continue
        if (trig - stop) / trig * 100 < 0.05:
            skips.append((sym, "stop under 0.05% (exit.py refuses)"))
            continue
        if (target - fill) / (fill - stop) < MIN_RR:
            skips.append((sym, "reward:risk under 1.5"))
            continue
        risk = fill - stop
        qty = int(500 // risk)
        if qty < 1 or qty * fill > 25000:
            qty = max(1, min(qty, int(25000 // fill)))
        ex = reason = ex_t = None
        for b in after:
            if b["start"] >= flat:
                ex, reason, ex_t = b["o"], "flatten", b["start"]
                break
            if b["o"] <= stop:
                ex, reason, ex_t = b["o"], "stop (gap)", b["start"]
                break
            if b["l"] <= stop:
                ex, reason, ex_t = stop, "stop", b["start"]
                break
            if b["h"] >= target:
                ex, reason, ex_t = (b["o"] if b["o"] > target else target), "target", b["start"]
                break
        if ex is None:
            ex, reason, ex_t = after[-1]["c"], "flatten (last bar)", after[-1]["start"]
        trades.append({"date": day.isoformat(), "symbol": sym, "setup": "orb15", "entry_time": "10:15",
                       "entry": "%.2f" % fill, "stop": "%.2f" % stop, "target": "%.2f" % target,
                       "qty": qty, "risk_usd": "%.2f" % (qty * risk), "exit_time": ex_t.strftime("%H:%M"),
                       "exit": "%.2f" % ex, "exit_reason": reason,
                       "r_multiple": "%.4f" % ((ex - fill) / risk),
                       "notes": "backtest; usd_pnl=%.2f" % (qty * (ex - fill))})
    return trades, skips, len(hits)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--universe", default=os.path.join(ROOT, "trader/universe.txt"))
    ap.add_argument("--cache", required=True, help="folder for the downloaded charts (not committed)")
    ap.add_argument("--out", default=os.path.join(HERE, "results/trades-yahoo60d.csv"))
    ap.add_argument("--min-price", type=float, default=5.0)
    ap.add_argument("--min-avg-volume", type=float, default=1_000_000)
    ap.add_argument("--pause", type=float, default=0.3)
    ap.add_argument("--target-r", type=float, default=2.0, help="target in R from the trigger (v1: 2)")
    ap.add_argument("--stop", choices=["mid", "low"], default="mid", help="opening-range midpoint (v1) or low")
    ap.add_argument("--min-rr", type=float, default=1.5, help="reward:risk floor from the fill (v1: 1.5)")
    ap.add_argument("--scan-at", default="10:15", help="scan cutoff, New York time (v2: 10:15)")
    a = ap.parse_args()
    global TARGET_R, STOP_MODE, MIN_RR
    TARGET_R, STOP_MODE, MIN_RR = a.target_r, a.stop, a.min_rr
    global SCAN_AT
    hh, mm = a.scan_at.split(":"); SCAN_AT = datetime.time(int(hh), int(mm))

    syms_path = os.path.join(a.cache, "liquid.txt")
    if os.path.exists(syms_path):
        syms = open(syms_path).read().split()
    else:
        print("Finding liquid names (spark, 1 month of daily bars)...", file=sys.stderr)
        syms = liquid_symbols(a.universe, a.min_price, a.min_avg_volume, a.pause)
        os.makedirs(a.cache, exist_ok=True)
        open(syms_path, "w").write("\n".join(syms))
    syms = sorted(set(syms) | set(ETFS))
    print("Fetching 5-minute charts for %d symbols..." % len(syms), file=sys.stderr)
    data, failed = fetch(syms, a.cache, a.pause)

    today = scan.to_eastern(datetime.datetime.now(datetime.timezone.utc)).date()
    data = {sym: split_by_day(s) for sym, s in data.items()}
    # yesterday's regular-session close per symbol, from the same bars
    prev_close = {}
    for sym, by_day in data.items():
        last = {}
        for d, s in by_day.items():
            for i, ts in enumerate(s["t"]):
                c = s["c"][i]
                et = scan.ts_to_eastern(ts)
                ses = scan.session(d)
                if c is not None and ses and scan.OPEN <= et.time() < ses[1]:
                    last[d] = c
        ds = sorted(last)
        prev_close[sym] = {ds[k]: last[ds[k - 1]] for k in range(1, len(ds))}
    days = sorted({d for by_day in data.values() for d in by_day})
    days = [d for d in days if d < today and scan.session(d)]
    if days:
        days = days[1:]  # the first day has no previous close

    all_trades, hit_days, skip_count = [], 0, {}
    for d in days:
        t, sk, n = simulate_day(d, data, prev_close)
        all_trades += t
        hit_days += 1 if n else 0
        for _, why in sk:
            skip_count[why] = skip_count.get(why, 0) + 1
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLS)
        w.writeheader()
        w.writerows(all_trades)
    print("Replayed %d sessions (%s to %s) over %d charts (%d failed). %d trades. Skips: %s"
          % (len(days), days[0] if days else "-", days[-1] if days else "-", len(data), failed,
             len(all_trades), skip_count or "none"))
    print("Wrote %s" % a.out)


if __name__ == "__main__":
    main()

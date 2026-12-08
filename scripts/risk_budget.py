#!/usr/bin/env python3
"""How much to risk on the next trade: the one place every screening and order run asks.

    python3 scripts/risk_budget.py [--now "YYYY-MM-DD HH:MM"] [--market bullish|neutral|bearish]

Risk per trade = $500 x (time weight x market weight x today weight), kept between
0.25x ($125) and 1.5x ($750). It takes more risk only when everything lines up
(a bullish market, the best part of the day, not a losing day) and cuts it
whenever something is off, so capital is protected first (RULES.md, "Risk budget").

  time    which part of the day the trade is in. Each part starts from a prior
          (backtest: the 9:50 breakouts were best, later ones weaker) and, once it
          has 20 closed trades, follows its own results in journal/trades.csv.
  market  SPY now: above its 50-day average AND above today's VWAP = bullish 1.5,
          one of the two = neutral 1.0, neither = bearish 0.5.
  today   today's closed paper trades: up or flat 1.0, down up to 2 x $500 = 0.75,
          down more = 0.5.

Inverse leveraged ETFs (INVERSE below) use the market weight flipped: bearish 1.5,
bullish 0.5, so the system leans into falls only when SPY is actually falling.

Live tests use the same weights but never more than their $1 (the multiplier is
capped at 1.0 there: protection only).
"""
import argparse, datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import R_USD, path, rows, pnl_usd, closed, dollar_r, scanner, count_from

MIN_X, MAX_X = 0.25, 1.5
BUCKETS = [  # (name, first scan time in it, prior weight)
    ("opening", "09:50", 1.0),
    ("late morning", "10:00", 0.75),
    ("midday", "12:00", 0.5),
    ("afternoon", "14:00", 0.5),
]
MIN_TRADES = 20


def bucket_of(hhmm):
    name = BUCKETS[0][0]
    for n, start, _ in BUCKETS:
        if hhmm >= start:
            name = n
    return name


def entry_hhmm(r):
    """'10:01' or '1:59 PM' -> 'HH:MM' (journal entry_time)."""
    t = (r.get("entry_time") or "").strip()
    try:
        if t.upper().endswith(("AM", "PM")):
            return datetime.datetime.strptime(t.upper(), "%I:%M %p").strftime("%H:%M")
        h, m = t.split(":")[:2]
        return "%02d:%02d" % (int(h), int(m))
    except ValueError:
        return ""


def time_weight(hhmm, trades):
    """(weight, how it was decided) for a trade at hhmm."""
    b = bucket_of(hhmm)
    prior = dict((n, w) for n, _, w in BUCKETS)[b]
    mine = [dollar_r(r) for r in trades if closed(r) and bucket_of(entry_hhmm(r)) == b and entry_hhmm(r)]
    if len(mine) < MIN_TRADES:
        return prior, "%s: prior %.2f (%d of %d trades needed)" % (b, prior, len(mine), MIN_TRADES)
    avg = sum(mine) / len(mine)
    w = 1.25 if avg > 0.3 else 1.0 if avg > 0 else 0.5 if avg > -0.2 else 0.25
    return w, "%s: %d trades, average %+.2f -> %.2f" % (b, len(mine), avg, w)


def market_state(today=None, quotes=None):
    """'bullish' / 'neutral' / 'bearish' and why, from SPY. quotes: tests."""
    try:
        if quotes is None:
            scan = scanner()
            daily = scan.parse_chart(scan.yahoo_get(scan.chart_path("SPY", "6mo", "1d")), "SPY")
            closes = [c for c in daily["c"] if c]
            intra = scan.parse_chart(scan.yahoo_get(scan.chart_path("SPY", "1d", "5m")), "SPY")
            bars = [(c, v) for c, v in zip(intra["c"], intra["v"]) if c and v]
            quotes = {"last": bars[-1][0] if bars else closes[-1],
                      "ma50": sum(closes[-50:]) / 50,
                      "vwap": (sum(c * v for c, v in bars) / sum(v for _, v in bars)) if bars else None}
        up_trend = quotes["last"] > quotes["ma50"]
        up_today = quotes["vwap"] is not None and quotes["last"] > quotes["vwap"]
        state = "bullish" if up_trend and up_today else "bearish" if not up_trend and not up_today else "neutral"
        why = "SPY %.2f vs 50-day %.2f (%s), vs VWAP %s (%s)" % (
            quotes["last"], quotes["ma50"], "above" if up_trend else "below",
            "%.2f" % quotes["vwap"] if quotes["vwap"] else "n/a", "above" if up_today else "below")
        return state, why
    except Exception as e:  # no data: assume the worst case that still trades
        return "bearish", "SPY data unavailable (%s): treated as bearish" % str(e)[:60]


MARKET_W = {"bullish": 1.5, "neutral": 1.0, "bearish": 0.5}
# Inverse leveraged ETFs (RULES 1b) rise when the market falls, so their market weight is
# flipped (owner 2026-12-07): bearish 1.5, neutral 1.0, bullish 0.5.
INVERSE = {"SQQQ", "SOXS", "SPXS", "TZA", "FAZ", "LABD", "TSLQ", "NVD", "MSTZ", "UVXY", "VXX"}  # VIX funds rise when stocks fall
LEVERAGED_LONG = {"TSLL", "NVDL", "SOXL", "TQQQ", "UPRO", "SPXL", "TNA", "TECL", "FAS", "LABU", "CONL", "MSTU", "SNDG"}
FLIP = {"bullish": "bearish", "neutral": "neutral", "bearish": "bullish"}


def for_symbol(bud, sym):
    """(risk_usd, mult, live_mult) for this symbol: the inverse funds use the flipped market weight."""
    if (sym or "").upper() in INVERSE and "inv_mult" in bud:
        return bud["inv_risk_usd"], bud["inv_mult"], bud["inv_live_mult"]
    return bud["risk_usd"], bud["mult"], bud["live_mult"]


def today_weight(trades, day):
    pnl = sum(pnl_usd(r) for r in trades if r.get("date") == day and closed(r))
    w = 1.0 if pnl >= 0 else 0.75 if pnl > -2 * R_USD else 0.5
    return w, "today's closed trades $%+.0f -> %.2f" % (pnl, w)


def budget(now_et, market=None, trades=None, quotes=None):
    """dict with mult, risk_usd (paper), live_mult and the reasons."""
    if trades is None:
        f = path("journal", "trades.csv")
        start = count_from()[0] if count_from()[0] else ""
        trades = [r for r in (rows(f) if os.path.exists(f) else []) if (r.get("date") or "") >= str(start or "")]
    hhmm, day = now_et.strftime("%H:%M"), now_et.date().isoformat()
    tw, twhy = time_weight(hhmm, trades)
    if market is None:
        market, mwhy = market_state(day, quotes)
    else:
        mwhy = "given: %s" % market
    mw = MARKET_W[market]
    dw, dwhy = today_weight(trades, day)
    mult = max(MIN_X, min(MAX_X, tw * mw * dw))
    inv_w = 1.0 if "unavailable" in mwhy else MARKET_W[FLIP[market]]  # no SPY data: never lean in
    inv = max(MIN_X, min(MAX_X, tw * inv_w * dw))
    return {"mult": round(mult, 3), "risk_usd": round(R_USD * mult, 2), "live_mult": round(min(1.0, mult), 3),
            "inv_mult": round(inv, 3), "inv_risk_usd": round(R_USD * inv, 2), "inv_live_mult": round(min(1.0, inv), 3),
            "market": market, "time": twhy, "market_why": mwhy, "today": dwhy}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--now", help='New York time "YYYY-MM-DD HH:MM"')
    ap.add_argument("--market", choices=list(MARKET_W))
    a = ap.parse_args()
    if a.now:
        now = datetime.datetime.strptime(a.now, "%Y-%m-%d %H:%M")
    else:
        sc = scanner()
        now = sc.to_eastern(datetime.datetime.now(datetime.timezone.utc)).replace(tzinfo=None)
    print(json.dumps(budget(now, a.market), indent=1))


if __name__ == "__main__":
    sys.exit(main())

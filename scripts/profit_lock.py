#!/usr/bin/env python3
"""Profit lock + trailing stop (RULES step 7b, owner 2026-12-02): once an open day
trade has been up by its full risk (1R), raise its stop to entry + 0.5R, so half that
gain is kept, then trail it 1R below the highest price since entry.

    python3 scripts/profit_lock.py [--live] [--now "YYYY-MM-DD HH:MM"] [--mark SYM --stop P]

Reads today's open trades (journal/trades.csv, or journal/live-tests.csv with --live)
and each one's 5-minute bars since its entry (Yahoo). Prints JSON, one item per trade
that needs action:
  raise_stop  the high since entry reached entry + 1R: move the broker stop up to
              new_stop (Alpaca: replace the bracket's stop leg; Robinhood: replace
              the OCO with the same target and the new stop)
  sell_now    it reached +1R but the price is already at or below new_stop: sell
              at market now (the raised stop would trigger at once)
Then the stop TRAILS: every run it moves up to the highest high since entry minus 1R
whenever that is higher (it never moves down). After each broker change, record it:
--mark SYM --stop P adds "locked_stop=P" to that trade's notes (the last one counts).
The journal's stop column keeps the original stop, so R stays the original risk.
"""
import argparse, csv, datetime, json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import path, scanner

LOCK_AT_R, KEEP_R, TRAIL_R = 1.0, 0.5, 1.0


def decide(entry, stop, highs, last, current=None):
    """Pure rule (tested in selftest): None, or (action, new_stop).
    Once the high since entry reaches entry + 1R: stop = the higher of entry + 0.5R
    (profit lock) and the highest high - 1R (trailing stop). It only ever moves up:
    nothing is returned unless the new stop is above `current` (the stop in place now)."""
    risk = entry - stop
    if risk <= 0 or not highs:
        return None
    hi = max(highs)
    if hi < entry + LOCK_AT_R * risk:
        return None
    new_stop = math.floor(max(entry + KEEP_R * risk, hi - TRAIL_R * risk) * 100) / 100.0
    if current is not None and new_stop <= current + 0.004:
        return None
    return ("sell_now" if last is not None and last <= new_stop else "raise_stop"), new_stop


def hhmm(t):
    t = (t or "").strip().upper()
    try:
        if t.endswith(("AM", "PM")):
            return datetime.datetime.strptime(t, "%I:%M %p").strftime("%H:%M")
        h, m = t.split(":")[:2]
        return "%02d:%02d" % (int(h), int(m))
    except ValueError:
        return "09:30"


def journal(live):
    return path("journal", "live-tests.csv" if live else "trades.csv")


def open_today(rows, day):
    return [r for r in rows if r.get("date") == day and not (r.get("exit") or "").strip()]


def current_stop(r):
    """The stop in place now: the last locked_stop= in the notes, else the original stop."""
    import re
    m = re.findall(r"locked_stop=([0-9.]+)", r.get("notes") or "")
    return float(m[-1]) if m else float(r["stop"])


def mark(file, sym, day, stop):
    rows = list(csv.DictReader(open(file, newline="")))
    cols = list(rows[0].keys()) if rows else []
    for r in rows:
        if r.get("date") == day and r.get("symbol", "").upper() == sym and not (r.get("exit") or "").strip():
            r["notes"] = ((r.get("notes") or "") + " locked_stop=%.2f" % stop).strip()
    with open(file, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--now", help='New York time "YYYY-MM-DD HH:MM" (tests)')
    ap.add_argument("--mark")
    ap.add_argument("--stop", type=float)
    a = ap.parse_args()
    scan = scanner()
    now = (datetime.datetime.strptime(a.now, "%Y-%m-%d %H:%M") if a.now else
           scan.to_eastern(datetime.datetime.now(datetime.timezone.utc)).replace(tzinfo=None))
    day = now.date().isoformat()
    f = journal(a.live)
    if a.mark:
        mark(f, a.mark.upper(), day, a.stop)
        print("Marked %s locked_stop=%.2f in %s" % (a.mark.upper(), a.stop, os.path.relpath(f)))
        return 0
    rows = list(csv.DictReader(open(f, newline=""))) if os.path.exists(f) else []
    out = []
    for r in open_today(rows, day):
        sym = r["symbol"].upper()
        try:
            entry, stop = float(r["entry"]), float(r["stop"])
            series = scan.parse_chart(scan.yahoo_get(scan.chart_path(sym, "1d", "5m")), sym)
        except Exception as e:
            out.append({"symbol": sym, "action": "check_failed", "why": str(e)[:80]})
            continue
        start = datetime.datetime.combine(now.date(), datetime.time(*map(int, hhmm(r.get("entry_time")).split(":"))))
        bars = [b for b in scan.session_bars(series, now.date(), now) if b["start"] >= start]
        highs = [b["h"] for b in bars if b.get("h") is not None]
        last = (series.get("meta") or {}).get("regularMarketPrice") or (bars[-1]["c"] if bars else None)
        d = decide(entry, stop, highs, last, current_stop(r) if "locked_stop=" in (r.get("notes") or "") else None)
        if d:
            out.append({"symbol": sym, "action": d[0], "new_stop": d[1], "entry": entry, "stop": stop,
                        "qty": r.get("qty"), "high_since_entry": max(highs), "last": last})
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

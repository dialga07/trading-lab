#!/usr/bin/env python3
"""Final double check before an entry order is sent (docs/TRADE_FLOW.md).

Run it right before place_stock_order, after trader-risk PASSED and
ticket.py approve recorded the yes. It re-checks everything at the last moment
against a FRESH Alpaca price, because the price can move between the risk
check and the order.

    python3 scripts/preflight_order.py --index 1 --price ASK [--now "YYYY-MM-DD HH:MM"]

--price is the ask from Alpaca get_stock_latest_quote, taken just now.
Prints GO or NO-GO with every reason. Exit 0 = GO, 1 = NO-GO. Read-only.
"""
import argparse, csv, datetime, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load_module as load


def jread(path, default=None):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return default


def ny_now(text):
    if text:
        return datetime.datetime.strptime(text, "%Y-%m-%d %H:%M")
    risk = load(".claude/skills/trader-risk/check.py", "check")
    utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    return utc + datetime.timedelta(hours=risk.eastern_offset(utc)) if hasattr(risk, "eastern_offset") else \
        load(".claude/skills/trader-scanner/scan.py", "scan").to_eastern(datetime.datetime.now(datetime.timezone.utc))


def company_key(name):
    """'Alphabet Inc. - Class C Capital Stock' -> 'alphabet'."""
    import re
    n = name.split(" - ")[0].lower()
    n = re.sub(r"\b(new )?(class [a-z]\b.*|common stock.*|capital stock.*|ordinary shares.*|"
               r"american depositary.*|common shares.*)", "", n)
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    words = [w for w in n.split() if w not in ("inc", "incorporated", "corp", "corporation", "co",
                                                 "company", "ltd", "plc", "the", "holdings", "group", "sa", "nv", "ag")]
    return " ".join(words)


def company_names(path):
    out = {}
    try:
        for line in open(path, encoding="utf-8"):
            if "|" in line:
                sym, name = line.rstrip("\n").split("|", 1)
                out[sym.strip().upper()] = company_key(name)
    except OSError:
        pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", type=int, default=1)
    ap.add_argument("--price", type=float, required=True, help="fresh Alpaca ask, taken just now")
    ap.add_argument("--now", help='New York time, e.g. "2026-12-01 10:18" (default: now)')
    ap.add_argument("--dir", default=ROOT, help="repo root holding trader/ and journal/")
    a = ap.parse_args()
    d = a.dir
    cfg = jread(os.path.join(d, "trader/config.json"), {})
    orders = (jread(os.path.join(d, "trader/orders.json"), {}) or {}).get("orders") or []
    risk = jread(os.path.join(d, "trader/state/risk.json"), {}) or {}
    broker = (jread(os.path.join(d, "trader/state/broker.json"), {}) or {}).get("orders") or []
    now = ny_now(a.now)
    today = now.date().isoformat()
    fails, notes = [], []

    if not (1 <= a.index <= len(orders)):
        print("NO-GO: no order %d in trader/orders.json" % a.index)
        return 1
    o = orders[a.index - 1]
    sym = str(o.get("symbol", "")).upper()
    fp = load(".claude/skills/trader-risk/check.py", "check").fingerprint(o)

    # D1 the same order passed the risk check today
    hit = [r for r in risk.get("results") or [] if r.get("fingerprint") == fp]
    if risk.get("date") != today or not hit or hit[-1].get("verdict") != "PASS":
        fails.append("D1 trader-risk has no PASS today for this exact order (fingerprint %s)" % fp)
    else:
        notes.append("D1 risk PASS today for this exact order")

    # D2 approved, and not already placed
    mine = [b for b in broker if b.get("fingerprint") == fp and b.get("date") == today]
    if not any(b.get("status") == "approved" for b in mine):
        fails.append("D2 no recorded approval for this order today (ticket.py approve)")
    elif any(b.get("status") == "placed" for b in mine):
        fails.append("D2 this exact order was already placed today: never send it twice")
    else:
        notes.append("D2 approved, not yet placed")

    # D3 order shape: whole-share long bracket, inside the order cap
    try:
        qty = float(o["qty"])
        stop = float(o["stop_loss_stop_price"])
        target = float(o["take_profit_limit_price"])
    except (KeyError, ValueError, TypeError):
        fails.append("D3 not a bracket order with qty, stop_loss_stop_price and take_profit_limit_price")
        qty = stop = target = None
    if qty is not None:
        bad = []
        if o.get("side") != "buy":
            bad.append("side is not buy")
        if qty != int(qty) or qty < 1:
            bad.append("qty is not whole shares")
        if qty * a.price > float(cfg.get("max_order_usd", 25000)) * 1.02:
            bad.append("value $%.0f is over the $%.0f order cap" % (qty * a.price, cfg.get("max_order_usd", 25000)))
        if bad:
            fails.append("D3 " + "; ".join(bad))
        else:
            notes.append("D3 long bracket, %d shares, $%.0f" % (qty, qty * a.price))

    # D4 the fresh price still fits the plan. Reward:risk is measured to the plan's 2R
    # level (trader/screen.json target_2r) when there is one: the order's take-profit
    # sits far away (10R) since there is no fixed target (RULES 7b).
    plan_t = (((jread(os.path.join(d, "trader/screen.json"), {}) or {}).get("plans") or {}).get(sym) or {}).get("target_2r")
    if qty is not None:
        max_loss = float(cfg.get("max_loss_per_trade_usd", 500))
        min_rr = float(cfg.get("min_reward_risk", 1.5))
        if not (stop < a.price < target):
            fails.append("D4 fresh price %.2f is not between the stop %.2f and the target %.2f" % (a.price, stop, target))
        else:
            loss = qty * (a.price - stop)
            rr = ((float(plan_t) if plan_t else target) - a.price) / (a.price - stop)
            if loss > max_loss * 1.05:
                fails.append("D4 at %.2f the loss at the stop is $%.0f, over the $%.0f limit" % (a.price, loss, max_loss))
            elif rr < min_rr:
                fails.append("D4 at %.2f reward:risk is %.2f, under %.1f: the move already ran" % (a.price, rr, min_rr))
            else:
                notes.append("D4 at %.2f: loss at stop $%.0f, reward:risk %.2f" % (a.price, loss, rr))

    # D5 time window
    t = now.strftime("%H:%M")
    lo, hi = cfg.get("no_entries_before", "09:45"), cfg.get("no_entries_after", "15:30")
    if now.weekday() >= 5 or not (lo <= t <= hi):
        fails.append("D5 %s ET is outside the entry window %s-%s" % (t, lo, hi))
    else:
        notes.append("D5 %s ET is inside %s-%s" % (t, lo, hi))

    # D6 today's trades and this symbol
    rows = []
    jp = os.path.join(d, "journal/trades.csv")
    if os.path.exists(jp):
        rows = [r for r in csv.DictReader(open(jp, newline="")) if r.get("date") == today]
    max_trades = int(cfg.get("max_trades_per_day", 3) or 0)  # 0 = no daily limit
    if max_trades and len(rows) >= max_trades:
        fails.append("D6 already %d trades today (max %d)" % (len(rows), max_trades))
    elif any(r.get("symbol", "").upper() == sym for r in rows):
        fails.append("D6 %s was already traded today: no re-entry" % sym)
    else:
        notes.append("D6 %d of %s trades today, %s not traded yet" % (len(rows), max_trades or "unlimited", sym))

    # D8 one share class per company per day (GOOG/GOOGL, BRK.A/BRK.B)
    names = company_names(os.path.join(d, "trader/universe.txt"))
    mine_co = names.get(sym)
    not_same = {frozenset(p) for p in (("FBNC", "FBP"), ("GHC", "GHM"), ("MRBK", "MRDN"), ("TTC", "TORO"), ("OWL", "OBDC"), ("IBCP", "INDB"))}  # same name, different companies
    def same_company(a, b):
        return (a != b and mine_co and names.get(a) == names.get(b) and a[:1] == b[:1]
                and frozenset((a, b)) not in not_same)
    twins = [r.get("symbol", "").upper() for r in rows if same_company(sym, r.get("symbol", "").upper())]
    if twins:
        fails.append("D8 same company as %s, already traded today (one share class per company)" % ", ".join(twins))
    else:
        notes.append("D8 no other share class of this company traded today")

    # D7 circuit breaker
    g = load("scripts/guard.py", "guard")
    old = sys.argv
    try:
        sys.argv = ["guard.py", jp, today] if os.path.exists(jp) else ["guard.py"]
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = g.main() if os.path.exists(jp) else 0
    finally:
        sys.argv = old
    if code:
        fails.append("D7 " + buf.getvalue().strip())
    else:
        notes.append("D7 circuit breaker OK")

    print("%s  %s order %d (%s)" % ("GO" if not fails else "NO-GO", sym, a.index, today))
    for n in notes:
        print("  ok   " + n)
    for f in fails:
        print("  STOP " + f)
    if fails:
        print("Do not send this order. Log the skip in journal/skips.csv with the first STOP reason.")
    else:
        print("All checks passed. Also confirm in Alpaca before sending: get_account_info is the paper account, "
              "get_clock is_open, and get_open_position(%s) has no position." % sym)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())

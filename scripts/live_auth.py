#!/usr/bin/env python3
"""Is a live test week authorized right now, and what are its limits? Exit 0 = yes, 1 = no.

    python3 scripts/live_auth.py [--today YYYY-MM-DD] [--json]

Owner, 2026-12-02: a live week uses ALL the money in the MCP account (no fixed
$50), and the most it may lose is 40% of what was in it when the week started.
live/authorization.json holds that starting balance (start_capital_usd, read from
Robinhood get_portfolio when the owner says "live test today") and the week's
Fed/CPI/NFP days in no_entry_days (RULES 10), on which the answer is NO.

Limits for the week (all from the starting balance C):
  money in use   up to all of C (cash only, never margin), normally up to 3 trades
                 open at once, each up to a third of C; more only for strong picks
                 (RULES.md "Live position rules")
  risk a trade   2% of C, times the risk budget's live multiplier (at most 1)
  loss cap       40% of C: losses of this week's trades (pnl_usd in
                 journal/live-tests.csv, dated inside the week) may not reach it
  loss room      40% of C + this week's P&L - the risk of trades still open; a new
                 trade never risks more than this, so even if every open stop is hit
                 the week cannot lose more than 40%
With --json it prints the limits for the live routines to use.
"""
import csv, datetime, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, "..", "live", "authorization.json")
J = os.path.join(HERE, "..", "journal", "live-tests.csv")
HALT = os.path.join(HERE, "..", "live", "HALT")
RISK_PCT, LOSS_PCT, MAX_POSITIONS = 2.0, 40.0, 3
MIN_POSITION_USD = 100.0  # a position may always use up to $100 (or all of C if less): small accounts need it for whole shares


def say(ok, msg, limits=None, as_json=False):
    if as_json:
        print(json.dumps(dict({"ok": ok, "message": msg}, **(limits or {})), indent=1))
    else:
        print(("YES: " if ok else "NO: ") + msg)
    return 0 if ok else 1


def main():
    as_json = "--json" in sys.argv
    today = datetime.date.today()
    if "--today" in sys.argv:
        today = datetime.date.fromisoformat(sys.argv[sys.argv.index("--today") + 1])
    if os.path.exists(HALT):  # owner's kill switch (RULES "Live kill switch"): nothing new, whatever else holds
        return say(False, "HALT: the owner's kill switch is on (live/HALT). No live entries until the owner says RESUME.", as_json=as_json)
    try:
        a = json.load(open(P))
    except (OSError, ValueError):
        return say(False, "no live authorization (live/authorization.json is missing). Real money stays off.", as_json=as_json)
    try:
        start, end = datetime.date.fromisoformat(a["start"]), datetime.date.fromisoformat(a["end"])
    except (KeyError, ValueError):
        return say(False, "authorization file is malformed. Real money stays off.", as_json=as_json)
    if not a.get("account_number") or a.get("account_number") == "named by the owner":
        return say(False, "no Robinhood account named by the owner.", as_json=as_json)
    if not (start <= today <= end):
        return say(False, "authorization runs %s to %s; today is %s. Expired or not started." % (start, end, today), as_json=as_json)
    if today.isoformat() in (a.get("no_entry_days") or []):  # RULES 10: Fed/CPI/NFP days (live runs have no calendar tool)
        return say(False, "%s is a macro day off (RULES 10: Fed/CPI/NFP), no live entries today." % today, as_json=as_json)
    try:  # older files used max_capital_usd for the same thing
        cap = float(a.get("start_capital_usd") or a.get("max_capital_usd") or 0)
    except (TypeError, ValueError):
        cap = 0.0
    if cap <= 0:
        return say(False, "no starting balance recorded (start_capital_usd). Real money stays off.", as_json=as_json)
    week_pnl, open_risk, open_n = 0.0, 0.0, 0
    if os.path.exists(J):
        for r in csv.DictReader(open(J, newline="")):
            if start.isoformat() <= (r.get("date") or "") <= end.isoformat():
                try:
                    if (r.get("exit") or "").strip() or (r.get("pnl_usd") or "").strip():
                        week_pnl += float(r.get("pnl_usd") or 0)
                    else:  # still open: its stop could still be hit, so its risk is already spoken for
                        open_risk += max(0.0, float(r.get("qty") or 0) * (float(r.get("entry") or 0) - float(r.get("stop") or 0)))
                        open_n += 1
                except ValueError:
                    pass
    max_loss = round(cap * LOSS_PCT / 100, 2)
    if a.get("max_total_loss_usd"):  # owner 2026-12-09: keep going only while the total loss stays under this
        max_loss = min(max_loss, float(a["max_total_loss_usd"]))
    room = round(max_loss + week_pnl - open_risk, 2)
    limits = {"start_capital_usd": cap, "max_in_use_usd": cap, "max_positions": MAX_POSITIONS, "open_positions": open_n,
              "slots_left": max(0, MAX_POSITIONS - open_n), "max_per_trade_usd": round(min(cap, max(cap / MAX_POSITIONS, MIN_POSITION_USD)), 2),
              "min_target_profit_usd": round(cap * 0.01, 2), "extra_slot_min_profit_usd": round(cap * 0.02, 2),
              "extra_slot_min_rr": 2.0, "risk_per_trade_usd": round(min(cap * RISK_PCT / 100, max(room, 0)), 2),
              "max_loss_usd": max_loss, "week_pnl_usd": round(week_pnl, 2), "open_risk_usd": round(open_risk, 2), "loss_room_usd": room,
              "account": str(a["account_number"]), "start": str(start), "end": str(end),
              # owner's day focus (RULES live rule 1b): "inverse" = buy only plans with "inverse": true today
              "focus": (a.get("focus") or {}).get(today.isoformat(), a.get("default_focus") or "all")}
    if room <= 0:
        return say(False, "live trades lost $%.2f, at or over the loss limit of $%.2f (starting balance $%.2f). Real money stays off."
                   % (-week_pnl, max_loss, cap), limits, as_json)
    return say(True, "live test week %s to %s, account ...%s: use up to $%.2f, risk $%.2f a trade, loss so far $%.2f of the $%.2f loss limit, $%.2f room left."
               % (start, end, str(a["account_number"])[-4:], cap, limits["risk_per_trade_usd"], max(0, -week_pnl), max_loss, room),
               limits, as_json)


if __name__ == "__main__":
    sys.exit(main())

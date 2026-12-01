#!/usr/bin/env python3
"""Is a live plumbing-test week authorized right now? Exit 0 = yes, 1 = no.

    python3 scripts/live_auth.py [--today YYYY-MM-DD]
"""
import datetime, json, os, sys

P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "live", "authorization.json")


def main():
    today = datetime.date.today()
    if "--today" in sys.argv:
        today = datetime.date.fromisoformat(sys.argv[sys.argv.index("--today") + 1])
    try:
        a = json.load(open(P))
    except (OSError, ValueError):
        print("NO: no live authorization (live/authorization.json is missing). Real money stays off.")
        return 1
    try:
        start, end = datetime.date.fromisoformat(a["start"]), datetime.date.fromisoformat(a["end"])
    except (KeyError, ValueError):
        print("NO: authorization file is malformed. Real money stays off.")
        return 1
    if not a.get("account_number") or a.get("account_number") == "named by the owner":
        print("NO: no Robinhood account named by the owner.")
        return 1
    if not (start <= today <= end):
        print("NO: authorization runs %s to %s; today is %s. Expired or not started." % (start, end, today))
        return 1
    if float(a.get("max_capital_usd", 0)) > 50:
        print("NO: max_capital_usd above the $50 the rules allow.")
        return 1
    cap = float(a.get("max_total_loss_usd", 20))
    jp = os.path.join(os.path.dirname(P), "..", "journal", "live-tests.csv")
    lost = 0.0
    if os.path.exists(jp):
        import csv
        for r in csv.DictReader(open(jp, newline="")):
            try:
                lost += float(r.get("pnl_usd") or 0)
            except ValueError:
                pass
    if lost <= -cap:
        print("NO: live tests have lost $%.2f in total, at or over the $%.0f cap (40%% of $50). Real money stays off." % (-lost, cap))
        return 1
    print("Live P&L so far: $%+.2f of the -$%.0f cap." % (lost, cap))
    print("YES: live test week %s to %s, account ...%s, max $%s in use, risk $%s/trade, no trade-count limit, total loss cap $%s."
          % (start, end, str(a["account_number"])[-4:], a.get("max_capital_usd"),
             a.get("max_risk_per_trade_usd", 1), a.get("max_total_loss_usd", 20)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

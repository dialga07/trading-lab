# Live plumbing tests

`authorization.json` exists only during an owner-started test week (RULES.md,
"Live plumbing tests"). It's written by Claude when the owner says
"live test today", and it expires on its `end` date. With no file, or an
expired one, nothing trades with real money.

Template (not active):

```json
{
  "owner_phrase": "live test today (YYYY-MM-DD)",
  "start": "YYYY-MM-DD",
  "end": "YYYY-MM-DD",
  "account_number": "named by the owner",
  "max_capital_usd": 50,
  "max_risk_per_trade_usd": 1,
  "max_trades_per_day": 0,
  "max_trades_per_week": 0,
  "_note": "0 = no trade-count limit (owner, 2026-12-01)",
  "max_weekly_loss_usd": 5
}
```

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
  "start_capital_usd": 50,
  "default_focus": "lev",
  "_note": "all of it may be used; risk 2% a trade; stop at a 40% loss (scripts/live_auth.py)"
}
```

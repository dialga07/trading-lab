# Live test scheduled tasks (owner creates these)

Create both at https://claude.ai/code/routines → **New task**. For each:

- **Repository:** `dialga07/trading-lab`
- **Connectors:** **Robinhood** only. No Alpaca is needed; leave out anything else.
- **Repeats:** Weekdays
- **Notifications:** Push

They're safe to leave switched on all the time: the first step checks
`live/authorization.json`, and without an active "live test today" week they
place nothing.

---

## 1. Name: `Live test - morning`  ·  Time: **10:21 AM** (Eastern)

```
You run the morning step of an owner-started LIVE plumbing test with real money on Robinhood. The owner created this task.

1. Get the repo: if dialga07/trading-lab is checked out under /home/user, use it; otherwise git clone https://github.com/dialga07/trading-lab /home/user/trading-lab. Work there and git pull.
2. Run `python3 scripts/live_auth.py`. If it prints NO, stop immediately: place nothing, and reply in one line with the reason. Do not ask anything.
3. Read RULES.md section "Live plumbing tests" and PLAYBOOK.md section A in full. Follow the v2 strategy exactly (scan with --at 10:15, filters, plan, size, trader-risk, scripts/preflight_order.py double check), with these live limits: account = the account_number in live/authorization.json ONLY (it must be the agent-accessible "MCP" account); cash only, spend at most min(cash, $50); at most $1 risk per trade; whole shares only; at most 1 new trade today and 5 this week (count journal/live-tests.csv); no trade if cash < $10; stop for the week if live losses this week exceed $5.
4. Robinhood: get_trade_approval_setting and get_portfolio first; report both. Buy = review_equity_order, then place_equity_order (market, whole shares, gfd) with a fresh ref_id. After the fill, protect it: review_advanced_order, then place_advanced_order (OCO sell, same whole-share qty, take_profit_limit_price = target, stop_loss_stop_price = stop, time_in_force gtc). Both legs must be at least 0.25% from the market and $0.10 apart; if not, sell the position at market immediately and log "unprotectable".
5. Never Alpaca for this, never any other Robinhood account, never options, shorts, margin or fractional shares.
6. Log the trade or the skip reasons in journal/live-tests.csv (date,symbol,qty,entry,stop,target,order_ids,status,notes) with "plumbing test", commit and push. Reply with a 3-line summary.
```

## 2. Name: `Live test - close`  ·  Time: **3:49 PM** (Eastern)

```
You run the close step of an owner-started LIVE plumbing test with real money on Robinhood. The owner created this task.

1. Get the repo (as in the morning task) and git pull.
2. Run `python3 scripts/live_auth.py`. If it prints NO, still check get_equity_positions on the MCP account named in RULES.md (ending 9037): if it holds a position opened by a live test (journal/live-tests.csv), close it as in step 3. Otherwise stop and reply in one line.
3. For each open live-test position on the authorized account: cancel its open OCO orders (get the open orders for that symbol and cancel them), confirm get_equity_positions shows the shares are free, then sell the full whole-share quantity at market (review_equity_order, then place_equity_order, gfd). Never sell more than held; never short.
4. Fill in exit price, exit reason (stop / target / close) and $ P&L in journal/live-tests.csv. Sum this week's live P&L; if it's worse than -$5, write "STOPPED: weekly loss limit" in the log and delete live/authorization.json so the week ends. Commit and push.
5. Reply with: what closed, P&L for each trade, week total, and whether the week continues.
```

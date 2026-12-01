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

## 1. Name: `Live testing - morning` (entries)  ·  Time: **hourly at :55, 9:55 AM to 2:55 PM** (Eastern)

Updated 2026-12-01 (owner: entries all day, no trade-count limit).

```
You run an entry step of an owner-started LIVE plumbing test with real money on Robinhood. The owner created this task; it runs hourly at :55 from 9:55 to 14:55 ET.

1. Get the repo: if dialga07/trading-lab is checked out under /home/user, use it; otherwise git clone https://github.com/dialga07/trading-lab /home/user/trading-lab. Work there and git pull.
2. Run `python3 scripts/live_auth.py`. If it prints NO, stop immediately: place nothing, and reply in one line with the reason. Do not ask anything.
3. Read RULES.md section "Live plumbing tests" and PLAYBOOK.md sections A and A2. Set CUT = this hour's :50 New York time (09:50 for the 9:55 run) and SINCE = the previous hour's :50 (none for the 9:55 run). Run the two scans with `--at CUT` (stock hits to trader/watchlist.json, ETF hits with `--out trader/etf_hits.json`), then `python3 scripts/screen_candidates.py --hits trader/watchlist.json --hits trader/etf_hits.json --cash 1000000 --cutoff CUT [--since SINCE] --json`. Do NOT use --write and do not commit trader/ files (the paper runs own them; `git checkout trader/` before committing). The JSON "plans" are the picks, best first.
4. Live limits for each plan, in order: account = the account_number in live/authorization.json ONLY (the "MCP" account); cash only; at most $50 in use at any time (count open live-test positions at cost); qty = floor(min($1 / (entry - stop), (50 - money in use) / price, cash / price)) at the fresh Robinhood price; skip if qty < 1; skip a symbol already traded live today (journal/live-tests.csv) or held; skip it if the fresh price is not between stop and target with reward:risk >= 1.5; no trade if cash < $10; stop for the week if live losses this week exceed $5. There is NO trade-count limit. Check earnings for each pick (Robinhood get_earnings_calendar: reported since yesterday's close or reports today = skip).
5. Robinhood: get_trade_approval_setting and get_portfolio first; report both. Buy = review_equity_order, then place_equity_order (market, whole shares, gfd) with a fresh ref_id. After the fill, protect it: review_advanced_order, then place_advanced_order (OCO sell, same whole-share qty, take_profit_limit_price = target, stop_loss_stop_price = stop, time_in_force gtc). Both legs must be at least 0.25% from the market and $0.10 apart; if not, sell the position at market immediately and log "unprotectable".
6. Never Alpaca for this, never any other Robinhood account, never options, shorts, margin or fractional shares. Any order-path error or rejected order: stop placing, report it.
7. Log each trade or skip in journal/live-tests.csv (date,symbol,qty,entry,stop,target,order_ids,status,notes) with "plumbing test" and the setup (orb or orb-late) in notes, commit and push (git pull --rebase first if rejected). Reply with a 3-line summary.
```

## 1b. `Live testing - late entries 3:25` and `Live testing - late entries 3:44` (two routines; the scheduler allows one run per hour each)  ·  created by Claude 2026-12-01

Same as 1 for the 15:25 (CUT 15:20, SINCE 14:50) and 15:44 (CUT 15:40, SINCE 15:20) runs, entries until 15:45 only, and each fill is journaled and pushed at once so the 15:49 close sees it. Needs the Robinhood connector and this repo attached.

## 2. Name: `Live test - close`  ·  Time: **3:49 PM** (Eastern)

```
You run the close step of an owner-started LIVE plumbing test with real money on Robinhood. The owner created this task.

1. Get the repo (as in the morning task) and git pull.
2. Run `python3 scripts/live_auth.py`. If it prints NO, still check get_equity_positions on the MCP account named in RULES.md (ending 9037): if it holds a position opened by a live test (journal/live-tests.csv), close it as in step 3. Otherwise stop and reply in one line.
3. For each open live-test position on the authorized account: cancel its open OCO orders (get the open orders for that symbol and cancel them), confirm get_equity_positions shows the shares are free, then sell the full whole-share quantity at market (review_equity_order, then place_equity_order, gfd). Never sell more than held; never short.
4. Fill in exit price, exit reason (stop / target / close) and $ P&L in journal/live-tests.csv. Sum this week's live P&L; if it's worse than -$5, write "STOPPED: weekly loss limit" in the log and delete live/authorization.json so the week ends. Commit and push.
5. Reply with: what closed, P&L for each trade, week total, and whether the week continues.
```

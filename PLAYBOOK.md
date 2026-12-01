# Playbook for scheduled sessions

Read `RULES.md` first. Follow it exactly; never improvise a trade. Work from
the repo root. The skills are in `.claude/skills/` (`S=.claude/skills`).
Do every step even on a quiet day, and always end by committing and pushing.

## A. Morning run (about 9:52 ET, weekdays)

1. Get the Alpaca `get_clock`. If the market is closed today, log a row in
   `journal/days.csv` (`date,status,notes` -> `closed`), then commit and stop.
2. Call `get_account_info`. Check it's the paper account and nothing is
   blocked. Call `get_all_positions`. If anything is left over from an earlier
   day, flatten it first (section B, steps 2-3) and note it.
3. Circuit breaker: `python3 scripts/guard.py`. If it prints HALT, log
   `halted - <reason>` in `journal/days.csv`, commit, push and stop (leftover
   positions are still flattened in step 2).
3b. Macro check: `GetEconomicCalendar` (Equibles) for today. If it's an FOMC,
   CPI or NFP day, log `skipped - macro`, then commit and stop. If the Equibles
   tools aren't attached, use Alpaca `get_news` (symbols SPY, last 24h) and
   look for "FOMC", "Fed decision", "CPI" or "jobs report" scheduled for
   today. Note `macro check: fallback` in the day's row.
3c. **S1 swing buys** (RULES.md "S1 swing track"). Skip unless
   `trader/swing_signals.json` is dated the previous trading day and says
   `market_ok: true`, and `python3 scripts/guard.py journal/swing.csv` is OK.
   For each signal in order: skip a symbol already held; get the ask
   (`get_stock_latest_quote`); `python3 scripts/swing.py size SYM --price ASK`;
   on a JSON answer, `place_stock_order` market buy of `qty`
   (client_order_id `sw-YYYYMMDD-SYM`, time_in_force day). Once filled,
   `place_stock_order` sell `qty`, type `stop`, `stop_price` = fill - 2 x atr,
   time_in_force `gtc` (client_order_id `sws-YYYYMMDD-SYM`). Append the row to
   `journal/swing.csv` (entry_date, symbol, kind, qty, entry=fill, stop, atr,
   high_close=fill, stop_order_id). Stop when `size` answers NO.
4. Scan:
   `python3 $S/trader-scanner/scan.py orb --at 09:50` and
   `python3 $S/trader-scanner/scan.py orb --at 09:50 --symbols SPY,QQQ,IWM,DIA,XLK,XLF,XLE,SMH --no-write --min-volume 0`.
   The cutoff is always 9:50 (RULES.md step 4), even if the run starts late.
   Combine the hits, most traded first. Exit code 1 with "No chart closed
   above its opening-range high" means no breakouts, not an error: log
   `no setups` and finish normally.
5. For each candidate in order, until the list runs out or trader-risk blocks for
   cash (there is no daily trade or loss limit):
   0. Skip any symbol with an open row in `journal/swing.csv` (rule 13).
   1. Filters (RULES.md step 3):
      - **News:** `python3 $S/trader-news/news.py --tickers SYM --hours 24`. Skip on
        a halt, a stock offering, bankruptcy or a restatement. (Debt or loans are
        not an offering.)
      - **Earnings:** skip if SYM reported since yesterday's close or reports
        today. Check both: `GetEarningsBrief` (Equibles, limit 1), where a call
        dated today or yesterday counts; and Alpaca `get_news` for SYM since
        yesterday 16:00 ET, where a headline about its own results, EPS,
        revenue, quarterly report or earnings date counts. Opinion pieces and
        forecasts mentioning "earnings" don't. news.py's `earnings` tag alone is
        not enough.
      - **Move:** `get_stock_snapshot`. Skip if up more than 8% from the
        previous close.
      - **Same company:** `preflight_order.py` checks this in step 7 (D8). You
        can skip an obvious second share class early.
      - There's no spread filter in v2 (see CHANGELOG.md).
      Log each skip with its reason in `journal/skips.csv` (`date,symbol,reason`).
   2. `python3 $S/trader-entry/entry.py check SYM --write`. It must say
      triggered. Cross-check the trigger price against Alpaca's
      `get_stock_bars` (5Min, today). If they differ by more than 0.3%, skip it
      as `data mismatch`.
   3. `python3 $S/trader-exit/exit.py plan --write`.
   4. `python3 $S/trader-timemachine/timemachine.py run --until 15:50 --write`
      (log only).
   5. `python3 $S/trader-alerts/alerts.py quote SYM --write` (refreshes
      `trader/prices.json`), then `python3 $S/trader-budget/size.py --write`.
   6. `python3 $S/trader-risk/check.py`. BLOCK = log the skip, next candidate.
   7. `python3 $S/trader-broker/ticket.py show`, then record the standing yes
      (`ticket.py approve --index 1 --reply "yes - standing paper authorization from the account owner"`).
      **Double check:** get the ask from Alpaca `get_stock_latest_quote` SYM and run
      `python3 scripts/preflight_order.py --index 1 --price ASK`. Only on **GO**,
      and after `get_account_info` shows paper, `get_clock` is_open and
      `get_open_position` SYM shows no position, call `place_stock_order` with
      exactly the ticket's JSON (`client_order_id` `tl-YYYYMMDD-SYM-1`). On
      **NO-GO**, log the first STOP line in `journal/skips.csv` and go to the
      next candidate. Then `ticket.py result --index 1 --status placed
      --broker-id ID --filled-qty Q --filled-price P` once `get_order_by_id`
      shows the fill.
   8. Append the open trade to `journal/trades.csv`, leaving the exit
      columns empty.
6. Log the day in `journal/days.csv` (`traded N` / `no setups`), then run
   `git add -A && git commit -m "morning YYYY-MM-DD" && git push`.

## B. Close run (about 15:47 ET, weekdays)

1. If the market is closed today, stop.
2. **Day trades only.** The positions to close are today's open rows in
   `journal/trades.csv` (no exit yet). For each: `get_orders` (status open,
   nested true) and `cancel_order_by_id` its bracket legs, then
   `ticket.py flatten --symbol SYM --qty <that row's qty>`, record the standing
   yes, `place_stock_order` (market sell of exactly that qty), `ticket.py result`.
   **Never sell shares that belong to an open `journal/swing.csv` row.**
3. **Shadow hold log** (RULES rule 12): before step 2's sales, for each open day
   trade note the 15:45 price; if it's up at least +1R and above the opening-range
   high (from trader/plan.json for that symbol, or the scanner's range), append
   `date,symbol,entry,stop,target,px_1545,qualified` to `journal/hold_shadow.csv`.
   Also fill `next_close` on yesterday's qualified rows from `get_stock_snapshot`.
4. For every day trade opened today, use `get_orders` (closed, today) to find how
   it ended: `stop`, `target` or `flatten`. Fill in exit_time, exit, exit_reason
   and r_multiple = (exit - entry) / (entry - stop) in `journal/trades.csv`.
5. **S1 swing exits.** `python3 scripts/swing.py trail --write`. For each SELL:
   cancel its GTC stop order (`stop_order_id`), market sell its qty, and fill in
   exit_date, exit, exit_reason `trail` and r_multiple in `journal/swing.csv`.
   For an open row whose position is gone (its GTC stop filled), fill it in from
   `get_orders` with exit_reason `stop`. Do this before 15:55.
6. **S1 swing scan for tomorrow:** `python3 scripts/swing.py scan --write`
   (takes a few minutes; fine after the close).
7. `python3 scripts/stats.py >> journal/stats.log` and
   `python3 scripts/stats.py journal/swing.csv >> journal/swing_stats.log`.
8. **Watch list (read-only, `trader/watch.json`).** For each symbol, never
   trade it. Use `get_stock_snapshot` for today's close and % change, and
   `get_news` for that symbol since yesterday's close. Append
   `date,symbol,close,day_pct,headline` to `journal/watch.csv`. Never write
   the owner's shares, costs or P&L anywhere in this repo. In the run's final
   summary add one line per symbol, starting with **ALERT** if the move is at
   least `alert_day_move_pct`, the close is below `alert_close_below`, or a
   headline matches an `alert_news` word. For a symbol with a `buy_zone`, add
   **NEAR BUY ZONE** when the close is within `alert_near_pct` percent above it,
   and **IN BUY ZONE** at or below it, with the price and distance. These are
   alerts only: never place an order for a watched symbol.
9. `git add -A && git commit -m "close YYYY-MM-DD" && git push`.

## Never

- Never trade Robinhood, crypto, futures, forex, options, shorts or margin under v1.
- Never change `RULES.md` or `trader/config.json` from a scheduled run.
- Never place an order that `trader-risk` did not PASS.
- Never re-enter a symbol that already stopped out today.

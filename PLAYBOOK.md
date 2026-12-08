# Playbook for scheduled sessions

Read `RULES.md` first. Follow it exactly; never improvise a trade. Work from
the repo root. The skills are in `.claude/skills/` (`S=.claude/skills`).
Do every step even on a quiet day, and always end by committing and pushing.

## A. Morning run (9:50 ET, weekdays: "Initial Screening")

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
   `python3 $S/trader-scanner/scan.py orb --at 09:50 --symbols SPY,QQQ,IWM,DIA,XLK,XLF,XLE,SMH,TSLL,NVDL,SOXL,TQQQ,UPRO,SPXL,TNA,TECL,FAS,LABU,CONL,MSTU,SNDG,SQQQ,SOXS,SPXS,TZA,FAZ,LABD,TSLQ,NVD,MSTZ,UVXY,VXX --out trader/etf_hits.json --min-volume 0 --min-price 1`.
   The cutoff is always 9:50 (RULES.md step 4), even if the run starts late.
   Exit code 1 with "No chart closed above its opening-range high" means no
   breakouts, not an error: log `no setups` and finish normally.
5. **Batch screen** (one command for every candidate, about 30-60 s):
   `python3 scripts/screen_candidates.py --hits trader/watchlist.json --hits trader/etf_hits.json --cash CASH --write`
   with CASH = `cash` from `get_account_info`. Most traded first, it skips swing
   holdings (rule 13), a second share class, up > 8%, halt/offering/bankruptcy/
   restatement news and headlines that look like the stock's own earnings; then
   runs trader-entry (triggered by 9:50), trader-exit (stop at the range
   midpoint, 2R) and trader-budget (cash shrinking order by order, each order sized to this run's
   risk budget from scripts/risk_budget.py, printed as "Risk budget: ...") with the
   skills' own code. It writes all GO orders, in rank order, to
   `trader/orders.json`, the prices it sized at to `trader/prices.json`, the
   plans to `trader/screen.json` and the skips to `journal/skips.csv`. No GO
   orders = log `no setups` and finish.
6. **Earnings and data check, GO orders only:** for each order, `GetEarningsBrief`
   (Equibles, limit 1; a call dated today or yesterday counts) and Alpaca
   `get_news` since yesterday 16:00 ET (a headline about its own results, EPS,
   revenue or quarterly report counts; opinion pieces don't). Also one Alpaca
   `get_stock_bars` (5Min, today) per order: if the 9:50 trigger bar differs
   from `trader/screen.json` `trigger_price` by more than 0.3%, it's a `data
   mismatch`. Note these orders' numbers: they are **not** placed (log the skip).
7. `python3 $S/trader-risk/check.py` once: it gives every order a PASS or BLOCK.
8. For each PASS order i, in order (skipping those noted in step 6):
   `python3 $S/trader-broker/ticket.py show --index i`, record the standing yes
   (`python3 .claude/skills/trader-broker/ticket.py approve --index i --reply "yes - standing paper authorization from the account owner"`,
   typed exactly like this from the repo root, as its own command with no `cd`/`$S`/`&&`, so the
   allow rule in `.claude/settings.json` matches it).
   **Double check:** get the ask from Alpaca `get_stock_latest_quote` SYM and run
   `python3 scripts/preflight_order.py --index i --price ASK`. Only on **GO**,
   and after `get_account_info` shows paper, `get_clock` is_open and
   `get_open_position` SYM shows no position, call `place_stock_order` with
   exactly the ticket's JSON (`client_order_id` `tl-YYYYMMDD-SYM-1`). On
   **NO-GO**, log the first STOP line in `journal/skips.csv` and go on. Then
   `ticket.py result --index i --status placed --broker-id ID --filled-qty Q
   --filled-price P` once `get_order_by_id` shows the fill, and append the open
   trade to `journal/trades.csv` (exit columns empty).
   Optional, log only: `python3 $S/trader-timemachine/timemachine.py run` for
   a placed trade, after placement, never before.
9. Log the day in `journal/days.csv` (`traded N` / `no setups`), then run
   `git add -A && git commit -m "morning YYYY-MM-DD" && git push`.

## A2. Intraday run (every 10 minutes, 10:00 to 15:40 ET)

Same as section A with these differences. Get this run's scan times with
`python3 scripts/screen_candidates.py --hits trader/watchlist.json --cash 1 --cutoff auto --since auto --print-cut`:
it prints `CUT SINCE` (e.g. `11:30 11:20`): CUT is this run's scan time, SINCE the
previous one, both from `scan_times` in trader/config.json. Live runs use the same.
Runs overlap now: before each order also check `get_orders` (open) for that symbol,
and never buy a symbol another run already holds or has an open order for.
- **Profit lock (RULES 7b), right after the sync below:** run
  `python3 scripts/profit_lock.py`. For each "raise_stop": `get_orders` (open,
  nested, that symbol), find the bracket's stop leg and `replace_order_by_id` it
  with stop_price = new_stop. For each "sell_now": cancel that symbol's bracket legs
  and market-sell the journal qty (exit_reason "locked"). After each change run
  `python3 scripts/profit_lock.py --mark SYM --stop NEW_STOP`, then commit and push.
- **First, sync with Alpaca:** for each of today's rows in `journal/trades.csv`
  with no exit, check `get_orders` (closed, today, nested). If its bracket stop
  or target filled, fill in the exit in the journal and record it with
  `ticket.py fill`, so `trader/portfolio.json` cash matches `get_account_info`
  before trader-risk runs (otherwise it blocks everything on stale cash).
- Skip A step 3c (swing buys happen in the morning run only).
- Step 4: `scan.py orb --at CUT` (both scans, ETF hits to `trader/etf_hits.json`).
  Use the same ETF list as A step 4 (index ETFs plus the leveraged ETFs, RULES step 1b).
- Step 5: `screen_candidates.py ... --cash CASH --cutoff auto --since auto --write`.
- Steps 6-8 as written; stocks already traded today are refused by preflight D6.
- Journal rows use setup `orb-late` (from `trader/screen.json`), so stats can
  compare them with the 9:50 entries.
- Every intraday run: append each trade to `journal/trades.csv`, commit and
  push **right after its fill**, so the 15:47 close run sees it.
- Step 9: log `intraday HH:MM traded N` (or `no setups`) in `journal/days.csv`,
  commit `intraday YYYY-MM-DD HH:MM` and push (`git pull --rebase` first if the
  push is rejected).

## B. Close run (about 15:47 ET, weekdays)

1. If the market is closed today, stop.
2. **Day trades only.** The positions to close are today's open rows in
   `journal/trades.csv` (no exit yet), plus any position whose entry order has a
   client_order_id `tl-YYYYMMDD-...` for today but no journal row yet (a late
   intraday run that hadn't pushed; add its row). For each: `get_orders` (status open,
   nested true) and `cancel_order_by_id` its bracket legs, then
   `ticket.py flatten --symbol SYM --qty <that row's qty>`, record the standing
   yes, `place_stock_order` (market sell of exactly that qty), `ticket.py result`.
   **Never sell shares that belong to an open `journal/swing.csv` row.**
3. **Shadow hold log** (RULES rule 12): before step 2's sales, for each open day
   trade note the 15:45 price; if it's up at least +1R and above the opening-range
   high (`trader/screen.json` plans[SYM].or_high), append
   `date,symbol,entry,stop,target,px_1545,qualified` to `journal/hold_shadow.csv`.
   Also fill `next_close` on yesterday's qualified rows from `get_stock_snapshot`.
4. For every day trade opened today, use `get_orders` (closed, today) to find how
   it ended: `stop`, `locked` (the raised stop filled, at or above the entry), `target` or `flatten`. Fill in exit_time, exit, exit_reason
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

## C. Optimization (8:50 ET, weekdays): debug first, then optimize

Goal: find and fix bugs, then make safe speed-ups and clean-ups, without changing
which trades get taken.
1. `git pull`, `python3 scripts/journal_dedupe.py`, then **debug**:
   `python3 scripts/debug_check.py`. It checks that the code compiles and is
   pyflakes-clean, the selftest passes, every everyday script runs on the real
   data, yesterday's trades are consistent (nothing left open, no missing exit, no
   entry after 15:45, no duplicates) and lists yesterday's run notes that mention
   an error. Fix every FIX line and look into every run note it lists. If the
   selftest fails and you can't fix it safely by 9:30, report it as URGENT.
2. **Optimize:** look for slow steps (time `screen_candidates.py` on the last hits
   file), repeated work, duplicate code and the causes of yesterday's run notes
   (e.g. "scan not done by the cutoff"). Use Graphify (query_graph,
   graphify_callers, graphify_impact) when connected.
3. **Allowed without asking:** speed, clean-up and bug fixes that leave every
   decision unchanged: `selftest.py` ALL PASS before and after, and the change
   touches no number or rule in RULES.md or trader/config.json. Keep it small.
   Must be pushed by **9:30 ET**; if it isn't ready, revert and report instead.
4. **Never automatic:** anything that changes which trades are taken, their size,
   stops, targets, times or limits, or the live-money limits. Write those as a
   proposal in `reviews/proposals.md` for the owner (and the monthly review).
5. Append one line to `journal/codecheck.csv` (`date,changed,summary`), commit
   `code check YYYY-MM-DD`, push. Report in 3 lines, in plain words.

## Saving work (all runs)

If `git pull` on main fails with "divergent branches" / "unrelated histories",
the container's clone is shallow or stale (seen in most runs on 2026-12-03): run
`git fetch --unshallow origin; git fetch origin main` and then
`git merge --ff-only origin/main`; if that still fails, `git branch -f backup-local-main`
and `git reset --hard origin/main` (only before this run has made any change).
After every `git pull` (at the start of a run too), run
`python3 scripts/journal_dedupe.py`: overlapping runs can leave an old "open" copy
of a trade next to its closed copy, and this keeps only the most complete one.
Commit, then `git push`. If the push is rejected because another run pushed first:
`git pull --rebase -X theirs`, `python3 scripts/journal_dedupe.py`, commit any fix,
and push again. Journal CSVs merge by keeping both
sides' rows (.gitattributes); for working files in trader/ the newer run's copy wins.


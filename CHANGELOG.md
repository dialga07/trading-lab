# Rule changes

## 2026-12-09 (owner: hide keys and vital information)

- Scan: no API keys or passwords in the repo or its history (brokers connect through
  the Claude connectors, not keys in files). The full Robinhood account number was
  in 2 files; now only its last 4 digits ("...9037"), runs look up the full number
  with get_accounts. .gitignore blocks .env, key and credential files.

## 2026-12-09 (owner: "if the loss is still less than $10 the live trade continues")

- **Live continues after Dec 11** while the total live loss stays under $10
  (max_total_loss_usd 10; end 2027-02-19). Leveraged funds only by default.
- **Limit raised to $20** (owner, same day).

## 2026-12-08 18:45 (owner: VIX "that's a good buy")

- **UVXY and VXX added** to the leveraged funds, treated as inverse (flipped market
  weight, `lev inv`, one of the two at a time). Backtest: 12 trades, 67% win.

## 2026-12-08 18:30 (owner: "keep the live running throughout the week", "pause paper for now")

- **Live trades Wed Dec 9 and Thu Dec 10 too** (owner chose it for more data, knowing
  the macro-day backtest was negative): no_entry_days emptied for this week. Focus
  for those days: leveraged only ("lev", owner: "no stocks just leveraged funds"). Paper routines paused until the owner says otherwise.

## 2026-12-08 11:20 (owner: "make leveraged only the default for next live week")

- **Live default focus "lev"** from the next live week: leveraged funds only (long
  or inverse), no plain stocks. live_auth.py reads "default_focus"; the template in
  live/README.md has it. Judge after ~30 live trades; paper unchanged.

## 2026-12-08 11:10 (owner: keep the inverse focus Friday, leveraged positions for a small account)

- **Fri Dec 11 live focus "inverse+lev":** inverse funds always; long leveraged
  funds only if SPY reads bullish; no plain stocks. Plans now carry "leveraged".

## 2026-12-08 10:25 (owner: "today let's focus on shorts and puts")

- **Live day focus:** live/authorization.json "focus" {"2026-12-08": "inverse"};
  live_auth.py reports it, live rule 1b buys only inverse-fund plans that day.
  Paper unchanged. Puts not started (no tested options order path; proposal only).

## 2026-12-07 13:00 (owner: "if the stock price is too high just buy leveraged instead")

- **Live position rule 5b:** a screened pick too expensive for one whole share is
  replaced by its long leveraged fund (scripts/proxy.py), only if the fund passes
  the same screen on its own chart. Tagged `lev proxy for SYM`. Live only (paper
  can always afford a share).

## 2026-12-07 12:45 (owner: "yes add it for both")

- **Inverse funds get the market weight flipped** in the risk budget (paper and
  live): bearish 1.5, neutral 1.0, bullish 0.5 for SQQQ, SOXS, SPXS, TZA, FAZ, LABD,
  TSLQ, NVD, MSTZ; stocks and long funds unchanged. No SPY data: inverse funds 1.0.
  screen_candidates.py sizes each plan with its own risk and writes risk_mult,
  live_mult and inverse into the plan. Still the `inv` variable, no count restart.

## 2026-12-07 10:30 (owner)

- **Live kill switch** (RULES "Live kill switch"): chat words KILL / SELL ALL /
  RESUME; `live/HALT` makes live_auth.py answer NO. Live only.
- **Fix: live runs pushed their journal rows to side branches**, so main (and the
  loss-cap check) missed HPQ/RKT/NFLX. Rows merged onto main; all 8 live routine
  prompts now work on main and push with `git push origin HEAD:main`.

## 2026-12-07 (owner: leveraged ETFs "as a new variable to the test", no restart)

- **Leveraged ETFs added to the scan** (RULES 1b), paper and live: TSLL, NVDL, SOXL,
  TQQQ, UPRO, SPXL, TNA, TECL, FAS, LABU, CONL, MSTU. Same rules and sizing; skip on
  the underlying's earnings; never together with their own underlying; tagged `lev`.
- **SNDG added** (owner, same day): Leverage Shares 2x long SanDisk (SNDK), the more
  traded of the two SNDK 2x funds (~21.7M shares a day vs ~1.6M for SNDC). It trades
  near $1.60, so the ETF scan's price floor is $1 instead of $5.
- **Inverse leveraged ETFs added** (owner, same day: "both long and shorts"): SQQQ,
  SOXS, SPXS, TZA, FAZ, LABD, TSLQ, NVD, MSTZ (each over ~1.5M shares a day; TECS,
  CONI and an SNDK inverse were left out: too thin or none on Robinhood). Bought with
  cash on their own breakout, never short selling. Never two positions on the same
  underlying at once. Tagged `lev inv`. Backtest: 57 trades, 65% win, +0.38R a trade.
- **Count not restarted** (owner's choice): stats.py prints a separate line for `lev`
  trades vs everything else so the variable can be judged at the reviews.

## 2026-12-07 (owner: "live test today")

- **First live week authorized:** Mon Dec 7 to Fri Dec 11, MCP account ...9037,
  starting balance $100 (Robinhood cash at 7:13 ET). Limits: $40 loss cap, $2 risk a
  trade, up to 3 positions, whole shares, cash only.
- **Live days off enforced in code:** live/authorization.json lists the week's
  Fed/CPI days (Dec 9, Dec 10) in no_entry_days and live_auth.py answers NO on them
  (the live routines have no calendar tool). Same rule as RULES 10, no change.

## 2026-12-03 (owner)

- **Paper and live run side by side in live weeks.** Paper routines stay fully on
  (9:50, then every 10 minutes to 3:40) while the live routines run, for more data
  and a same-day paper-vs-live comparison. No rule or number changes.

## 2026-12-01 (owner delegated: "what you think is best")

- **New S1 swing paper track from Dec 2** (RULES.md): breakout + trailing stop +
  SPY 50-day filter, stocks + 45 ETFs, $500 risk, $40k cap. Separate count.
- **Day-trade weekly breaker -4R -> -8R**, scaled to the uncapped trade count.
- **Shadow hold log** for day trades (no rule change; overnight holds were worse
  in all 12 backtest variants).
- **Day trades skip swing holdings, and the 3:50 sale sells day-trade shares only.**

Every rule change restarts the trade count (RULES.md).

## v2 (counted from 2026-12-01), decided by the owner on 2026-11-30

- **No daily limits at all from 2026-12-02** (owner, 2026-12-01: "the sole purpose
  of paper trading is finding if the strategy is working"). Removed the 20-trade
  ceiling, the 60-orders-a-day limit and the $5,000 daily risk budget
  (`max_trades_per_day`, `max_orders_per_day`, `max_daily_loss_usd` = 0, meaning
  off). Per-trade limits, the cash rules and the weekly/drawdown circuit breaker
  stay. Same reasoning as below: rank order is unchanged, so the count isn't restarted.

- **No fixed trades-per-day limit from 2026-12-02** (owner, 2026-12-01: more data
  for the pilot). Was 3. Daily risk budget raised from $1,500 to $5,000 (10R) so the
  change takes effect; cash and the $25k order cap still limit it. The count isn't
  restarted: candidates are still taken in the same rank order, so the first 3 each
  day are exactly what the old rule took, and the extra ones are lower-ranked trades
  under the same rules. Today's 3 trades (Dec 1) count.

- **Scan time 9:50, run at 9:52 ET** (was 10:15 / 10:17), decided 2026-12-01 before
  v2's first trade, so the v2 count is unaffected. Backtest (59 sessions): 9:50 scan
  38.4% wins, -0.02R avg; 10:15 31.6%, -0.04R; 10:30 27.7%, -0.11R. Not a proven
  edge, just the better of the variants.

- **Removed: the spread filter** (skip if the bid/ask spread > 0.15%). Alpaca's free
  quotes come from one exchange (IEX), so the "spread" was mostly bad data: on
  2026-11-30 it rejected 7 of 12 candidates, including TSM, ORCL and DELL. Every
  candidate is already a top-traded stock, and the pre-order double check re-tests
  the live price.
- **Added: one share class per company per day** (GOOG/GOOGL, BRK.A/BRK.B).
- **Added: the pre-order double check** (`scripts/preflight_order.py`) as a
  required step before every entry.
- Process (not a rule change): the earnings filter now uses the Equibles earnings
  brief plus Alpaca headlines that name results, not news.py's broad tags (which
  tagged an NFLX ad-forecast article as "earnings").

## v1 (2026-11-30 only)

3 trades (CRWV, IREN, NFLX), all closed at the 15:48 flatten, +$610 / +1.19R.
Late manual run from the setup session: the 10:17 routine had no repo access.

## 2026-12-01: batch screener (no rule change)
- `scripts/screen_candidates.py` replaces the per-candidate loop in PLAYBOOK A5.
  It calls the skills' own functions (found with Graphify: trader-entry
  `evaluate`, trader-exit `compute`, trader-budget `size_trade`/`bracket_order`),
  so the orders match running each skill by hand (Oct 19 TSLA fixture: 68 shares,
  stop 358.32, target 375.90, identical).
- Order of work: chart-only rules first for every hit (no network after the
  charts), then sizing in rank order, and news only for a candidate that gets an
  order. 94 hits today: 155 s -> 10 s. SEC's ticker map is cached once.
- trader-risk runs once for all orders; approve/quote/preflight/place stay per order.
  Earnings (Equibles + Alpaca) and the Alpaca bar cross-check run on GO orders only.
  The Time Machine is log-only, after placement.

## 2026-12-01: orders all through the trading day (owner's request)
- New intraday runs every hour at :52, 10:52-14:52 ET (PLAYBOOK A2), on top of
  the 9:52 morning run. Each takes only breakouts that first closed above the
  opening range since the previous run (`screen_candidates.py --since`), tagged
  setup `orb-late`. Entry window unchanged: 9:45-15:30; flatten 15:50.
- Caveat on record: the 60-day ORB backtest found the 9:50 cut best and later
  cuts weaker. The `orb-late` tag lets the monthly checks split them out.

## 2026-12-01: live tests trade all day too (owner's request)
- Live plumbing tests: no trade-count limit (was 1/day, 5/week). Entry runs hourly
  at :55, 9:55-14:55 ET, using the same picks as paper (`screen_candidates.py --json`).
  Unchanged caps: $50 in use at a time, $1 risk a trade, -$5 weekly stop, whole
  shares with a broker OCO, MCP account only, only after "live test today".
- Live rows now record R, and monthly checks compare live with paper fills.

## 2026-12-01: last entry 15:45 (owner's request)
- Entry window 9:45-15:45 (was 15:30): `no_entries_after` 15:45. New runs at
  15:22 and 15:42 (paper) and 15:25 and 15:44 (live). Close runs (15:47 paper,
  15:49 live, 15:54 backup) also close today's `tl-` orders not yet journaled.
- Known cost: a 15:42 entry lives about 5 minutes before the close sells it.

## 2026-12-01: runs every 30 minutes; live loss cap $20 total (owner's request)
- Entries allowed any time 9:45-15:45 ET with no trade-count limit, each screened
  first. Paper runs: 9:52, :22 and :52 each hour to 15:22, 15:42. Live runs 3
  minutes later (9:55, :25/:55 to 15:25, 15:44). SINCE = the previous run's cut.
- Live tests: the -$5 weekly stop is replaced by a **$20 total loss cap** (40% of
  the $50). `live_auth.py` answers NO once the sum of `pnl_usd` in
  `journal/live-tests.csv` reaches -$20; risk per trade = min($1, room left).
  The live journal gained exit_date, exit, exit_reason, pnl_usd, r_multiple.
- New "Live testing - close (v2, $20 cap)" routine replaces the owner's close
  routine, which still had the -$5 weekly stop.

## 2026-12-01: daily code check at 8:52 ET (owner's request)
- `scripts/selftest.py`: offline proof that the code still makes the same
  decisions (screener on the saved TSLA chart, --since, entry window, live-money
  lock and $20 cap). Under 1 s.
- PLAYBOOK C: an hour before trading, review the code; apply only speed / clean-up
  / bug fixes that keep selftest ALL PASS and change no rule or number, pushed by
  9:30. Anything that would change trades goes to reviews/proposals.md instead.

## 2026-12-02: last runs moved to 15:35 (paper) and 15:37 (live)
- The 15:42/15:44 runs could never order before the 15:45 cutoff (a run needs
  5-7 minutes; the 15:42 run on Dec 1 ran out of time). Now 15:35 / 15:37, CUT
  15:30, SINCE 15:20. Entry window unchanged (9:45-15:45).

## 2026-12-02: scans every 10 minutes (owner's request: equal intervals)
- Scan times 9:50, 10:00 ... 15:40 every 10 minutes, paper and live
  (`scan_times` in trader/config.json). `screen_candidates.py --cutoff auto
  --since auto` finds each run's own window, so routines carry no hard-coded times.
- Runs can overlap: journal CSVs merge by union (.gitattributes), pushes use
  `git pull --rebase -X theirs`, and each order first checks Alpaca for an open
  position or order in that symbol.
- Last buys 15:40 (orders by 15:45), paper sell-all 15:47, live sell-all 15:49,
  paper safety sell 15:55.

## 2026-12-02: overlap check of all routines
- No two routines run in the same minute on the same account; gaps are 7-10 min.
- Fixed: when overlapping runs saved the journal at once (one filling an exit,
  one adding a trade), the merge kept a stale "open" copy of the trade. New
  `scripts/journal_dedupe.py` keeps the most complete row; it runs after every
  git pull (PLAYBOOK "Saving work") and inside every journal reader (common.rows),
  so stats, the breaker and the close run never see the duplicate. In selftest.

## 2026-12-02: shared risk budget (owner's request)
- `scripts/risk_budget.py`: every run sizes to $500 x (time x market x today),
  $125-$750. Leans into the part of the day that pays (priors, then each part's own
  results after 20 trades), takes more risk only in a bullish market (SPY above its
  50-day and VWAP), and cuts risk on a losing day. Live tests: only ever lower.
- `max_loss_per_trade_usd` 500 -> 750 (the ceiling). Entry signals unchanged.
- `journal/screens.csv`: one line per run (window, market, budget, picks) shared
  by all runs. Selftest covers the budget's best, floor and losing-day cases.

## 2026-12-02: Optimization debugs first
- `scripts/debug_check.py` (read-only, ~2 s): compile + pyflakes, selftest, every
  everyday script on the real data, journal consistency (open trades from earlier
  days, missing exits, entries after 15:45, duplicates) and yesterday's run notes
  that mention errors. PLAYBOOK C runs it before any optimization.

## 2026-12-02: live weeks use the whole MCP balance, stop at -40% (owner's request)
- A live week records the account's starting balance C (start_capital_usd). It may
  use all of C (cash only), risks 2% of C a trade (x the risk budget's live
  multiplier, never more than the loss room), and stops at a 40% loss of C for the
  week. `live_auth.py --json` gives every live routine these limits; selftest covers
  a $200 week ($4 risk, $80 cap, shrinking risk near the cap, NO at -$80).

## 2026-12-02: live weeks trade the top 3 picks (owner's choice)
- At most 3 live trades open at once, each up to 1/3 of the starting balance
  (`live_auth.py --json`: max_positions, slots_left, max_per_trade_usd). Based on
  backtest/size_test.py: concentrating in the top 2-3 picks had smaller dips than
  one all-in trade or many thin ones. 40% cap and all protections unchanged.

## 2026-12-02: flexible live position count, "decent profit" floor (owner)
- RULES "Live position rules": normally up to 3 live trades open; a 4th or more
  for strong picks (reward:risk >= 2 and target profit >= 2% of the balance);
  every live trade must have target profit >= 1% of the balance. The 40% cap, cash
  only, broker stops and the MCP-only rule never flex. Paper rules stay fixed.

## 2026-12-02: profit lock on winning trades, paper and live (owner's choice)
- RULES 7b: once a trade's high since entry reaches +1R, its stop moves to
  entry + 0.5R. `scripts/profit_lock.py` finds the trades (raise_stop / sell_now)
  every 10-minute run; paper moves the Alpaca bracket stop, live replaces the
  Robinhood OCO. Entries unchanged; exits before/after this date are reported apart.
- Backtest (backtest/lock_test.py, top 3 a day, 59 days): win 38% -> 47%, average
  -0.05R -> +0.01R, worst losing run 31.9R -> 18.3R. Not yet statistically proven.
- Selftest covers the rule; debug_check runs the script daily.

## 2026-12-02: trailing stop after the profit lock (owner's request)
- profit_lock.py: after +1R the stop is max(entry + 0.5R, highest high - 1R) and
  keeps rising every run (never down); paper moves the Alpaca stop leg, live
  replaces the Robinhood OCO. Selftest covers trail and no-move-down.
- Backtest (lock_test.py, top 3 a day): with the 2R target kept, lock+trail is about
  the same as the lock alone (+0.003R vs +0.007R). Without a fixed target it was
  +0.063R, worst run 15.2R: proposed to the owner, not applied.

## 2026-12-02: no fixed target, paper and live (owner's request)
- Entries still need room to 2R (reward:risk >= 1.5 to the plan's target_2r), but
  the broker take-profit is set at 10R, far away, so the trailing stop and the
  15:47 close decide exits. screen_candidates.py writes target (10R) and target_2r;
  preflight D4 checks reward:risk against target_2r.
- Backtest (lock_test.py, top 3 a day): lock + 1R trail without a target +0.063R vs
  +0.003R with the 2R target; worst losing run 15.2R vs 17.7R. Not yet proven.

## 2026-12-02: live budget $100 (owner) and minimum position size
- Owner can put about $100 in the MCP account: at most $40 can be lost (40% cap),
  about $2 risk a trade. A live position may use up to $100 (or a third of the
  balance if larger, never more than the balance): with $33 slots only 3% of picks
  were affordable in whole shares; $100 positions took 18 trades vs 5 in 60 days
  (backtest/size_test.py --start 100).

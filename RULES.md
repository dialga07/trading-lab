# Test rules (frozen)

This is a test of ONE fixed strategy on the Alpaca **paper** account. Its
only job is to answer: does this strategy have an edge after costs, or not?
Changing any rule below restarts the trade count at zero (log it in
`CHANGELOG.md` with the date).

Version: **v2**, counted from **2026-12-01**. (v1 ran on 2026-11-30 only: 3 trades,
kept in the journal but not counted. See `CHANGELOG.md`.)

## Authorization

- The account owner gave standing permission (2026-11-29) for Claude to place
  **paper** orders on Alpaca without a per-order yes. Use this reply (no numbers in it, or the parser rejects it). When `ticket.py` asks for
  a reply, record: `yes - standing paper authorization from the account owner`.
- **Never** place orders on Robinhood or any live account. Never move money.
- **Only stocks, ETFs and (in Phase 2) options.** Never crypto, futures, forex
  or any other asset class, even though the Alpaca account allows crypto.
- If `get_account_info` ever does not look like the paper account, stop and
  place nothing.

## The strategy

1. **Universe:** US common stocks from `trader/universe.txt` ($5+), plus the ETFs
   SPY, QQQ, IWM, DIA, XLK, XLF, XLE, SMH.
1b. **Leveraged ETFs (test variable, owner 2026-12-07):** also scan TSLL, NVDL,
   SOXL, TQQQ, UPRO, SPXL, TNA, TECL, FAS, LABU, CONL, MSTU, SNDG (2x/3x long) and the
   inverse funds SQQQ, SOXS, SPXS, TZA, FAZ, LABD, TSLQ, NVD, MSTZ (2x/3x short: they
   rise when the market or stock falls), plus the VIX funds UVXY (1.5x) and VXX (owner
   2026-12-08; treated as inverse: they rise when stocks fall; day trades only, they
   lose value over time; backtest 12 trades, 67% win, too few to judge). All are BOUGHT with cash on their own
   breakout: never short selling, never margin. The ETF scan's price floor is $1
   (SNDG trades near $1.60). Same rules, sizing and stops as any other pick; the stop
   distance already caps the $ risk. Extra skips: when the underlying reports earnings
   (TSLL/TSLQ TSLA, NVDL/NVD NVDA, CONL COIN, MSTU/MSTZ MSTR, SNDG SNDK), and never
   hold two positions on the same underlying at once, long or inverse (families:
   QQQ TQQQ SQQQ; SMH SOXL SOXS; SPY UPRO SPXL SPXS; IWM TNA TZA; XLF FAS FAZ; LABU
   LABD; UVXY VXX; TSLA TSLL TSLQ; NVDA NVDL NVD; MSTR MSTU MSTZ; SNDK SNDG). Write `lev` in the
   notes (and `inv` for an inverse fund). They stay in the v2 count
   (no restart); `stats.py` shows them on a separate line so their effect can be judged.
   Backtest (Sep-Nov, 9:50, current exits): long funds 87 trades, 52% win, about
   +0.36R a trade; inverse funds 57 trades, 65% win, about +0.38R a trade.
2. **Setup:** 15-minute opening-range breakout (`scan.py orb`), long only.
3. **Selection:** the breakout hits, most traded first (price x volume). Skip a
   name if any of these is true:
   - it reports earnings today or reported since yesterday's close
   - `news.py` tags a halt, an offering, bankruptcy or a restatement in the last
     24h
   - it's already up more than 8% from yesterday's close
   - **same company:** another share class of the same company was already
     traded today (GOOG/GOOGL, BRK.A/BRK.B). Checked by `preflight_order.py` D8.
4. **Entry:** market bracket order at the scan time. Orders are allowed all
   through the entry window (9:45-15:45 ET), from scheduled runs **every 10
   minutes** from 9:50 to 15:40 (owner, 2026-12-02: equal intervals, no gaps), each
   one screened first, no limit on trades: the first scan at 9:50 (setup `orb`),
   then every :00, :10, :20, :30, :40, :50 to 15:40 (setup `orb-late`). The scan
   times are `scan_times` in trader/config.json; each run's cut is its own scan time.
   A run
   takes only breakouts whose first close above the range came after the
   previous run's cut (`--since`), so nothing already passed over is chased. Take **every** candidate that passes, in rank order
   (no daily limit of any kind since 2026-12-02: no trade count, no order count,
   no daily risk budget; only cash, the $25k order cap and the cash buffer limit it).
5. **Stop:** the opening-range midpoint (`exit.py` default). **No fixed target**
   (owner, 2026-12-02: "remove the target for both"): the price must still have room
   to 2R at entry (reward:risk >= 1.5 to that level), but the broker take-profit sits
   far away at 10R, so winners are ridden by the trailing stop (7b) until the close.
6. **Size:** `size.py`, risking the **risk budget** for that run ($125-$750; $500 x time x market x today, see "Risk budget").
7. **Exit:** whichever comes first: the stop (raised by the profit lock and the
   trailing stop, 7b), the far 10R take-profit, or the **15:47 ET** close-out
   (market sell).
   **7b. Profit lock (owner, 2026-12-02, from 2026-12-02 on, paper and live):** once
   an open trade's high since entry reaches entry + 1R (R = entry - original stop),
   its stop is raised to entry + 0.5R, so half that gain is kept, and from then on
   it TRAILS 1R below the highest price since entry (it only moves up; owner
   2026-12-02: "trailing stop to secure profits"). Every 10-minute
   run checks with `python3 scripts/profit_lock.py` (`--live` for live trades) and
   moves the broker stop; if the price is already below the new stop it sells at
   once. Backtest (backtest/lock_test.py, 59 days, top 3 a day): win rate 38% ->
   47%, average about -0.05R -> +0.01R, worst losing run 31.9R -> 18.3R. Entries
   are unchanged; report cards show results before and after this date.
8. **Hard limits:** `trader-risk` must PASS (per trade: stop, $500 max loss,
   reward:risk 1.5, order cap, cash, no margin). No daily trade or loss limit. No
   entries after 15:45.
9. **Circuit breaker (capital protection):** before any new entry, run
   `scripts/guard.py`. HALT means no new entries: after -8R in a week (was -4R
   until 2026-12-01, scaled for the larger number of trades), stop until next Monday. At a 15R drawdown, stop the test and tell the owner.
   Exits are never blocked.
10. **Days off:** no new entries on FOMC decision days or CPI/NFP release days.
   Check `GetEconomicCalendar`, and log the day as "skipped - macro".

11. **Double check before every entry:** `scripts/preflight_order.py`
    re-verifies every rule against a fresh Alpaca price right before the order
    goes out (risk PASS, approval, bracket shape, stop/target/loss/R:R at the
    fresh price, time window, no re-entry, same company, circuit breaker).
    NO-GO = skip. It can only skip trades.

The Time Machine runs for each trade, but **only as a log**. It is not a
filter.

12. **Shadow hold log (no rule change):** at the close run, every day trade still
    open at 3:45 PM that is up at least +1R and above its opening-range high is
    logged in `journal/hold_shadow.csv` as a hold candidate. It is still sold at
    3:50. The next close run fills in where it closed the next day, so the hold
    idea gets live evidence without overnight risk (backtest said no: all 12 hold
    variants were worse than selling).
13. **Day trades never touch swing positions:** skip any symbol the S1 swing track
    holds, and the 3:50 sale sells only today's day-trade shares.

## S1 swing track (second paper track, started 2026-12-02)

Separate from the v2 day-trading test: its own journal (`journal/swing.csv`),
count, stats and circuit breaker. Tool: `scripts/swing.py`. Backtest (2 years,
834 stocks + 45 ETFs, `backtest/swing_backtest.py`): breakout + trailing stop +
market filter: 3,139 trades, 34.9% wins, +0.22R a trade, 95% range +0.12 to
+0.31R, positive in 2025 (+0.40R) and 2026 (+0.04R). Universe of today's liquid
names flatters it, so expect worse.

1. **Market filter:** new swing entries only when SPY closes above its 50-day average.
2. **Universe:** US stocks in `trader/universe.txt` ($5+, $20M+ average daily
   dollar volume) plus 45 unleveraged ETFs (listed in `scripts/swing.py`).
3. **Signal (on the day's close, scanned in the close run):** close above the
   prior 20-day high close, volume at least 1.5x its 20-day average, close above
   its own 50-day average, and ATR(14) at least 0.5% of the price (skips stocks
   pinned by a pending buyout). Most traded first.
4. **Entry:** market buy in the next morning run, before the day-trade scan.
5. **Stop:** fill price - 2 x ATR(14), placed at Alpaca as a GTC stop order.
6. **Trailing exit:** sell in the close run when the price is below
   (highest close since entry - 2.5 x ATR(14)).
7. **Size:** risk $500 a trade, at most $10,000 a position, swing positions at
   most $40,000 in total. No new swing entry when there's no room.
8. **Breaker:** `scripts/guard.py journal/swing.csv` before each swing entry
   (-8R a week, 15R drawdown).
9. **Review:** the same go-live gates as v2, on its own trades, at the Feb 20 review.

## Pass / fail (decided before trade 1)

Measured in R, where **one R = $500**, the planned risk per trade. A trade's
result is its dollar P&L / $500, with **0.03R slippage** (scaled to the dollars
it risked) taken off every trade, because paper fills are too kind.
Price-based R overstates trades whose size the $25k order cap shrank, so it is
not used (fixed 2026-11-30, before trade 1).

| Test | Pass if |
| --- | --- |
| Sample | 200 or more closed trades AND 3 or more calendar months |
| Edge | average R after slippage > +0.20R |
| Confidence | the lower edge of the 95% confidence interval for average R is above 0 |
| Drawdown | worst peak-to-trough is smaller than 15R |
| Consistency | profitable in at least 2 of every 3 months |

`python3 scripts/stats.py` prints all five. **FAIL on any test = do not take
this strategy live.** Stop early if after 100 trades the upper edge of the 95%
confidence interval is below +0.05R: there is no edge worth finding.

## Monthly progress checks (second Monday of each month)

**Mon Dec 14 2026, Mon Jan 11 2027, Mon Feb 8 2027.** Each check runs
`scripts/stats.py` and writes `reviews/YYYY-MM-DD.md`. It covers trades so
far, average R and its confidence range, drawdown, the skip reasons that came
up most, and any process errors.

Progress checks **never** change the rules and **never** start live trading.
They can only:
- fix process bugs (a command that broke, a data host that moved), and
- trigger the early stop, after 100+ trades with the upper edge of the 95%
  confidence range below +0.05R.

### Review tools (research only, never place orders)

- **trade-performance-coach** (every progress check):
  `python3 scripts/journal_to_coach.py /tmp/coach --month YYYY-MM`, then
  `python3 .claude/skills/trade-performance-coach/scripts/review_trade_performance.py --input /tmp/coach/monthly.json --output-dir reviews/coach --markdown`.
  It reports process adherence, risk discipline and losing streaks.
- **residual-edge-analyzer** (March 1 only, needs 60+ daily observations): the
  strategy's daily returns against SPY's daily returns (from Alpaca bars). Is
  any edge just riding the market? A long-only breakout in a rising market can
  look good for that reason alone.
  Build the input CSV from `journal/trades.csv` (daily sum of dollar P&L / $500)
  and SPY's daily returns from Alpaca `get_stock_bars` (1Day). The input format
  is in its `references/input-contract.md`.
- **edge-strategy-reviewer**: only for drafting v2 ideas in `candidates/`,
  never for v1.
- These review skills mention `trader-memory-core`, `signal-postmortem` and
  `edge-strategy-designer`. Those skills are **not installed and not needed**;
  the inputs come from `journal/` as above. Don't look for or install them.

## Risk budget (owner, 2026-12-02: "take risk on a bullish signal, protect capital as much as possible")

Every screening and order run asks one shared function (`scripts/risk_budget.py`)
how much to risk, so all runs work from the same picture of the day:

- **Risk per paper trade = $500 x (time x market x today), kept between $125 and $750.**
- **Time** (which part of the day pays best): opening 9:50 = 1.0, late morning
  10:00-11:50 = 0.75, midday 12:00-13:50 = 0.5, afternoon 14:00-15:40 = 0.5 (priors
  from the backtest: 9:50 breakouts were best). Once a part of the day has 20
  closed trades it follows its own results: average > +0.3R = 1.25, > 0 = 1.0,
  > -0.2R = 0.5, else 0.25. So the system leans into the time span that works.
- **Market** (bullish signal): SPY above its 50-day average AND above today's VWAP
  = bullish 1.5; one of the two = neutral 1.0; neither = bearish 0.5. No data =
  bearish.
  **Inverse leveraged ETFs** (SQQQ, SOXS, SPXS, TZA, FAZ, LABD, TSLQ, NVD, MSTZ) use
  it flipped (owner 2026-12-07): bearish 1.5, neutral 1.0, bullish 0.5, so the
  system leans into falls only when SPY is actually falling. (No data = bearish
  for stocks; for inverse funds too, so 1.5 needs real data: if SPY data is
  missing, inverse funds use 1.0.)
- **Today** (protect capital): today's closed trades up or flat = 1.0; down up to
  $1,000 = 0.75; down more = 0.5.
- The most a trade can risk ($750) needs all three to line up. Any bad sign cuts
  it. The $25,000 order cap, the cash buffer, -8R week and 15R drawdown breakers
  (R = $500) all still apply. `max_loss_per_trade_usd` 750 is the ceiling.
- **Live tests:** the same weights can only lower risk: risk = min($1 x the
  multiplier capped at 1.0, the loss room left of the week's 40% cap).
- Each run logs its window, market state and budget in `journal/screens.csv`.
  The go-live gates still measure results in $500 units; reports show the budget
  used so results can be compared fairly.

## Notifications (owner, 2026-12-02: short, like Robinhood's)

Every routine ends with ONLY its notification: two lines, nothing else.
Line 1 = a short headline (max ~5 words). Line 2 = one plain sentence that starts
with an emoji. % and dollars, never "R". Real-money messages start with "LIVE:".

| Event | Line 1 | Line 2 |
| --- | --- | --- |
| bought | `CRM, NOW bought` | `📈 Bought CRM (128 sh at $194.21) and NOW (274 sh at $91.04), risking $375 each.` |
| nothing to buy | `No new trades` | `➖ Nothing broke out between 10:20 and 10:30.` |
| day summary (up) | `Day up +$412` | `📊 8 trades today: 5 up, 3 down. Best AVGO +$640 (+2.6%).` |
| day summary (down) | `Day down -$230` | `📉 6 trades today: 2 up, 4 down. Worst SE -$256 (-1.0%).` |
| sold leftovers / safety sell | `WDC sold at close` | `🧹 Sold 74 WDC the close missed, +$231 (+0.9%).` |
| nothing to sell | `All clear` | `✅ No open trades left.` |
| problem | `Run failed` | `⚠️ The 10:40 run couldn't reach Alpaca. Nothing was bought.` |
| urgent | `URGENT: <what>` | `🚨 <what is wrong and what you must do>.` |
| live bought | `LIVE: AAPL bought` | `💵 Bought 1 share of AAPL at $195.20, risking $3.20.` |
| live, no test week | `Live test off` | `💤 No live test this week, nothing to do.` |
| live day summary | `LIVE: day +$1.20` | `💵 3 real trades, 2 up. $78.80 of the $80 loss limit left.` |
| optimization | `Code check clean` | `🛠 All tests passed. Made the scan 2s faster.` |
| report card | `December report card` | `📋 48 trades, 56% wins, +$1,240 so far. On track.` |

Full details always go to the journal and the commit, not the notification.

## How results are reported to the owner (owner, 2026-12-01)

Every message, summary and review shows each trade's **% change** (exit / entry - 1)
and its **dollar profit or loss**, plus day / month totals in dollars and the win
rate in %. Do not show "R" to the owner. R stays internal only (the code and gates
use it). The go-live gates in plain terms: win rate at least 51% (and not luck),
**average profit above about $150 a trade after costs** (= +0.30R at $500 risk),
and the **worst drop from a peak under $7,500** (= 15R).

## Go-live gate: decision Saturday Feb 20, 2027, go-live Monday Feb 22, 2027

Decided by the owner on 2026-11-30: win-rate bar 51% with a statistical not-luck check, official go-live date Mon Feb 22, 2027. The review uses every v2 trade closed
through **Fri Feb 19, 2027** (about 55 trading days). Real money starts on
**Mon Feb 22, 2027** only if **all** of these hold:

| Gate | Pass if |
| --- | --- |
| Win rate (owner's bar) | **at least 51%** of v2 trades closed green (more wins than losses) |
| Win rate is not luck | the 95% lower bound of the true win rate (Wilson) is **above the break-even win rate** implied by the strategy's own payoff (average loss / (average win + average loss)); a lucky streak fails this |
| It made money | average R after slippage **> +0.30R** |
| Not luck | the low end of the 95% confidence range **> 0** |
| Capital protected | max drawdown **< 15R**, and the circuit breaker never halted the test for drawdown |

`python3 scripts/stats.py` prints these as "GO-LIVE GATE". If any fails, the
answer is "keep paper trading", and nothing goes live.

Even on a pass, nothing goes live without the owner's explicit "go" after
reading the Feb 20 review. Going live means:
- real money starts at about 1/10 of the test's size: about **$50 risk per
  trade**, or 0.5% of the funded amount, whichever is smaller
- a **$500 monthly loss limit**: hitting it stops live trading for the month
  and triggers a review
- whole shares only, so every position has a broker-held stop and target
- on Robinhood, every order also needs the owner's approval in the Robinhood app
- the Robinhood order path is built and dry-run tested with order previews
  (review_equity_order) before Feb 22

## Live plumbing tests (real money, Robinhood, owner-started)

### Live after the first week (owner, 2026-12-09)
Live keeps running past Dec 11 for more data, as long as the TOTAL live loss since
Dec 7 stays under $20 (`max_total_loss_usd` in live/authorization.json; live_auth.py
answers NO at -$20, and the Liquidation then ends the run). Authorization runs to
the go-live review (Feb 19, 2027) unless the owner stops it; leveraged funds only
(default_focus "lev"); weekly wrap-ups report it.

### Live kill switch (owner, 2026-12-07)
Two chat words, live money only (paper is not affected):
- **KILL**: Claude disables the 7 live order routines and writes `live/HALT` (pushed
  to main). `live_auth.py` answers NO while the file exists, so a run already
  starting places nothing. Open positions keep their broker stops; the 15:49
  Liquidation stays on and still sells them at the close.
- **SELL ALL**: KILL, then on the MCP account (...9037) only: cancel every open
  order, sell every position at market (whole shares, never more than held), and
  record the exits in journal/live-tests.csv.
- **RESUME**: Claude deletes `live/HALT` and re-enables the routines (only inside
  an authorized week).
Backup if Claude can't be reached: sell in the Robinhood app, and pause routines in
the Claude app.

Owner, 2026-12-03: paper trading keeps running in full during live weeks (both on,
for more data and a same-day paper-vs-live comparison).

Decided by the owner on 2026-11-30. These test the **real-money order path**
(Robinhood orders, app approvals, real fills, broker-held stops), not the
strategy's edge, which is the v2 paper test's job. They're kept out of the v2
count and the go-live gate (tiny whole-share sizes make their R noisy), but each
row records its R = $ P&L / $ risked, and the monthly checks compare live R with
paper R on the same days to measure real-fill slippage.

**How a test week starts.** Only when the owner writes **"live test today"** in
a conversation with Claude. Claude then switches ON the 7 live order routines
(Initial Order and the :00/:10/:20/:30/:40/:50's Order; they stay OFF between test
weeks so they don't send "Live test off" every 10 minutes; the 15:49 Liquidation
stays on all the time) and writes `live/authorization.json` with:
- `start`: that day
- `end`: the Friday of that week, or 4 trading days later if it starts on a
  Friday. **The authority expires at the end of `end`. A new week needs a new
  "live test today".**
- `account_number`: the Robinhood account the owner names, stored as its LAST 4
  DIGITS only ("...9037": the repo is public). Runs get the full number from
  Robinhood get_accounts: the one account with agentic_allowed true whose number
  ends in those digits; if none matches, place nothing. Claude never picks one.
- `start_capital_usd`: the MCP account's cash at that moment (Robinhood
  get_portfolio), and `owner_phrase`: the exact words, with the date

Within that window Claude may trade without asking again in chat, inside these
limits. **Robinhood trade approvals are OFF on the MCP account** (checked
2026-11-30 with get_trade_approval_setting), so orders execute immediately with
no tap. These limits are the only safety net. Re-check the setting at the start
of every test week and report it.

- **The only live account is "MCP" (account ending 9037)**, the one account the
  Robinhood connector lets Claude trade. Never any other account.
- **Cash only:** spend up to all of the week's starting balance. Never use margin
  buying power, even though the account is limited margin.
- First test week planned: **Mon Dec 7 to Fri Dec 11, 2026**. It starts only when
  the owner writes "live test today" on Dec 7.

| Limit | Setting |
| --- | --- |
| Money in use | **all of the account** (owner, 2026-12-02): up to the week's starting balance C, normally **up to 3 trades open at once, each up to a third of C or $100 (whichever is more, never more than C), more for strong picks** (see "Live position rules") ("top 3": the 3 best-ranked picks; backtest/size_test.py showed concentrating in the top 2-3 had smaller dips than one all-in trade or many thin ones) |
| Trades | **no trade-count limit** (owner, 2026-12-01: gather as much data as possible). Entries any time 9:45-15:45 ET from runs every 10 minutes (9:50 to 15:40, the same scan times as paper), always screened first, same picks as the paper runs (`screen_candidates.py --json`). One position per symbol, no re-entry in a symbol the same day. The money, risk and 40% loss limits still cap everything |
| Risk | **2% of C per trade**, times the risk budget's live multiplier (never above 2%), and never more than the loss room left. So money is spread over many small-risk trades |
| Loss cap | **40% of C** for the week (owner, 2026-12-01/02: "risk it, but lose at most 40%, nothing more"). Counted from `pnl_usd` of the week's rows in `journal/live-tests.csv`; `scripts/live_auth.py` answers NO once it's reached and the Liquidation run ends the week. With $50 that is $20; with $200, $80 |
| Shares | **whole shares only** (owner, 2026-12-02: kept for the first live week; Robinhood stop/OCO orders take whole shares only, so fractional positions could not have a broker-held stop). Every position gets a broker-held stop + target (Robinhood OCO, GTC, so the stop survives overnight if a sale isn't approved) |
| Strategy | the same v2 rules as paper: scan, filters, risk check, double check |
| Exit | stop or target at the broker, or a market sale at 15:50 ET (cancel the OCO first) |
| Funding | the owner funds the MCP account; with less than $10 cash, no trade. All live routines read their limits from `python3 scripts/live_auth.py --json` |
| Never | fractional positions without a stop, options, margin, shorts, more than the starting balance |
| Record | `journal/live-tests.csv`, labelled "plumbing test" |

### Live position rules (owner, 2026-12-02: "not absolute: 1-3 or more, if it passes the screening and has a decent locked-in profit")

Every live entry routine follows these, with the limits from
`python3 scripts/live_auth.py --json`:
1. Picks in rank order (best first), each already screened (`screen_candidates.py`).
1b. **Day focus:** if live_auth's "focus" is "inverse", buy only plans with
   "inverse": true (inverse leveraged funds) that day; everything else is skipped
   with "owner focus: inverse only". If "focus" is "inverse+lev": inverse funds
   always; long leveraged funds ("leveraged": true, "inverse": false) only when
   risk.market is "bullish"; stocks skipped ("owner focus: leveraged only"). A
   too-expensive stock's leveraged fund (rule 5b) counts as leveraged. If "focus"
   is "lev": any leveraged fund, long or inverse ("leveraged": true), no plain
   stocks. A day in the authorization's "focus" map wins over its "default_focus".
   Exits are never affected.
   **Default from the next live week (owner 2026-12-08): leveraged only.** Every
   new live/authorization.json gets "default_focus": "lev". Judge it after about
   30 live trades, not on one week's balance; paper keeps trading stocks and funds
   side by side for the comparison.
2. **Size:** risk = risk_per_trade_usd x the plan's live_mult (risk.live_mult; inverse funds
   use their own, flipped one, in the plan), never more than
   loss_room_usd; qty = floor(min(risk / (entry - stop), max_per_trade_usd / price,
   (max_in_use_usd - money in use) / price, cash / price)) at the fresh price.
3. **Decent profit:** profit at target = qty x (target - fresh price) must be at
   least min_target_profit_usd (1% of the starting balance); smaller = skip.
4. **How many:** normally up to 3 open at once (slots_left). A 4th or more is
   allowed only for a strong pick: reward:risk at the fresh price at least
   extra_slot_min_rr (2.0) AND profit at target at least extra_slot_min_profit_usd
   (2% of the balance), and only if cash and the loss room still cover it.
5. **Skip:** already traded today, held, open order on the account, earnings today
   or since yesterday's close, fresh price not between stop and target,
   reward:risk under 1.5 (measured to the plan's target_2r, not the far 10R
   take-profit), qty under 1, cash under $10, or after 15:45 ET. The OCO's
   take_profit_limit_price is the plan's "target" (10R, far away).
5b. **Too expensive -> leveraged fund** (owner 2026-12-07): if a pick fails only
   because one share costs more than max_per_trade_usd or the cash left (qty under 1),
   run `python3 scripts/proxy.py SYMBOL`. It maps the stock or index to its long
   leveraged fund (TSLA TSLL, NVDA NVDL, COIN CONL, MSTR MSTU, SNDK SNDG, QQQ TQQQ, SPY
   SPXL, IWM TNA, XLF FAS, SMH SOXL, XLK TECL) and screens the FUND on its own chart
   (its own breakout, stop, reward:risk, news). If it prints a plan, trade that plan
   with steps 2-5 (the fund's own price, stop and live_mult; skipped if the fund or
   its family is already held or traded today); notes `lev proxy for SYMBOL`. No plan
   = skip, never a guess.
6. **Profit lock first:** before any buy, run `python3 scripts/profit_lock.py --live`.
   For each raise_stop: replace that position's OCO (cancel it, then
   review_advanced_order + place_advanced_order with the same qty and target and
   stop_loss_stop_price = new_stop); for each sell_now: cancel the OCO and sell the
   qty at market. Then `python3 scripts/profit_lock.py --live --mark SYM --stop P`.
7. **Never flexible:** the 40% loss cap (open risk counted), cash only, a broker
   stop + target (OCO) on every position, the MCP account only, sold by 15:49.
Paper trading keeps its fixed rules, so the paper test stays a fair measure.

**Stop conditions** (stop trading and tell the owner; a new "live test today" is
needed to restart):
- any order-path error, a rejected order, or a position still open at 15:55
- the week's real losses reach **40% of its starting balance**
- `live/authorization.json` missing, expired, or naming a different account

**Leftovers:** the 9:50 Initial Order run first sells any live-test position
bought on an earlier day (it should have been sold at 15:49), even when no
week is authorized, and logs it with exit_reason `leftover`.

**Before the first test week:** run preview-only orders (`review_equity_order`)
for the buy, the OCO and the sale, which place nothing, to confirm the account
and the order rules.

## Review checkpoint: Monday, March 1, 2027

The owner reviews the result on **Mon Mar 1, 2027**, using every trade closed
through Fri Feb 26 (about 61 trading days). On that date:

- **Go small live:** average R after slippage > +0.30R, AND the lower edge of
  the 95% confidence interval > 0, AND drawdown < 15R.
- **Keep paper trading:** the average is positive but those tests aren't met.
  The edge may be real but isn't proven yet.
- **Stop:** the average R after slippage is at or below 0.
- **Not real edge:** if residual-edge-analyzer finds the result is explained by
  SPY's moves (residual edge not significant), say so. The verdict is then at
  best "keep paper trading".

The review date doesn't change the strategy, so it doesn't reset the count.

If it passes, the live plan is: 1/10 size ($50 risk a trade), a $500 monthly
loss limit that stops trading, and a fresh comparison against these paper
numbers after 100 live trades.

## Phase 2 (not started)

Options and other strategies get their own frozen rules and their own count,
after v1 has an answer. They never mix into this count.

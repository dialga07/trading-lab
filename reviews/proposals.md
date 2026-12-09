# Proposals for the owner (never applied automatically)

## 2026-12-02: second breakouts
Each stock is judged on its FIRST close above the 15-minute opening range. If that
breakout failed in the morning and the stock breaks out again in the afternoon,
later scans skip it ("screened by an earlier run"). Allowing a second breakout
would add trades but changes the strategy, so it needs the owner's decision and a
backtest first. Suggested for the Dec 14 report card.
Owner (2026-12-02): "let's try that on the other day". Plan: backtest it first
(first breakout only vs. allowing a second breakout after a failed first one) after
the Dec 2 close; nothing changes in live or paper rules without the owner's go.

## 2026-12-02: one big trade vs many small ones (backtest/size_test.py)
60-day ORB backtest, 177 signals, costs 0.05% each way, stop at -40%:
- Whole shares, $50: only 3-6 trades fit in 60 days (most stocks cost > $50).
- $200 whole shares: spread 5% +10.9%, spread 2% +5.9%, top 2 +4.5%, all-in 1 -0.3%.
- $1,000: top 2 +1.3% (dip 5.6%), top 3 -0.2%, spread/all-in about -6.5% (dip 8-10%).
- Fractional shares: every way lost 5-11%; top 2 lost least (-5%, dip 10%).
- ORB stops are tight (~1% of price), so 2% risk already needs the whole balance on
  one trade: "spread" and "all-in" mostly end up the same in a small account.
Takeaway: sizing changes the swings, not the edge. "Top 2" (the two best picks,
half the cash each) had the smallest dips and the best or least-bad result in 3 of
4 tests. Proposed for live weeks; needs the owner's yes.
Owner (2026-12-02): yes, as "top 3" (more flexible, still not spread thin). Applied:
at most 3 live trades open at once, each up to a third of the starting balance.

## 2026-12-02: lock in profit on winning trades (backtest/lock_test.py)
Same ORB entries, 59 days, stop moved only from the next 5-minute bar, 0.03R costs.
Top 3 picks a day (177 trades):
| way | avg R | win% | worst losing run |
| fixed (now) | -0.052 | 38% | 31.9R |
| stop to entry at +1R | -0.028 | 33% | 22.5R |
| stop to entry at +0.5R | -0.010 | 23% | 21.6R |
| stop to +0.5R at +1R | +0.007 | 47% | 18.3R |
| trail 1R after +1R | -0.010 | 47% | 19.8R |
All signals (5,649 trades) show the same order: every lock beats "fixed".
Best: once a trade is up 1R, move its stop to entry + 0.5R (half the gain locked).
Caveat: the 95% ranges overlap, so it is a likely improvement, not a proven one.
Needs the owner's yes; to run it, each 10-minute run would raise the stop of any
open trade that reached +1R (Alpaca: replace the bracket's stop leg; Robinhood:
replace the OCO).
Owner (2026-12-02): yes, option 2 (paper and live). Applied as RULES 7b from 2026-12-02.
Owner (2026-12-02): "remove the target for both" (priority: profitability and capital
protection, medium-to-high risk). Applied: take-profit at 10R, trailing stop exits.

## 2026-12-02: fractional shares for live weeks (deferred)
Robinhood takes fractional shares only on plain market orders; stop and OCO orders
take whole shares, so a fractional position cannot have a broker-held stop (only a
10-minute "watched" stop). Owner chose A: whole shares only for the first live week
(Dec 7-11). Option B (fractional for stocks above the per-trade limit, watched stop
checked first every run, counted at double risk against the 40% cap) can be tried
in a later live week if the owner asks.

## 2026-12-03: short interest as a tag (data only, no rule change)
Idea (owner, from AMPX: ~16% of float sold short): a breakout in a heavily shorted
stock may run further because shorts have to buy back. It may also just be a weaker
company. Untested, and short interest is only published twice a month.
Proposal: record each trade's short interest % of float in its notes (e.g.
"si=16%"), with nothing else changed. After 50+ trades, compare trades in stocks
above 10% short with the rest (win rate, average $). Only if the high-short group is
clearly better, propose a rule (e.g. a bigger risk multiplier), which would restart
the trade count. Status: waiting for the owner's yes to start recording.

## 2026-12-04: wide IEX quotes block good setups (needs the owner)

On 2026-12-03, 6 GO orders (MRVL, SPOT, BE, GE, INTU, RTX) passed trader-risk but
preflight said NO-GO only because the free IEX quote was wide (e.g. SPOT ask 650.92
vs bid 629.38 on a 630 stock), so the loss at the stop was measured from a fake ask.
Another 10 GO orders were blocked by the 10% cash buffer. Idea for the owner: when
the IEX spread is over ~1%, check the price against the last trade / last 1-min bar
close instead of the ask (keep every other preflight check). This changes which
trades are taken, so it is not applied; backtest the skipped setups first.

## 2026-12-04: trade macro days, just not in the hour after the news (tested: keep rule 10)
Owner's idea: on NFP/CPI/Fed days, only skip the hour after the announcement.
NFP and CPI come out at 8:30, so an hour later is already the 9:30 open: the idea
means trading those days normally. Test (scratchpad macro_test.py, current exits,
59 days Sep 4-Nov 27, 8 macro days: 3 NFP, 3 CPI, 2 Fed), average per trade at
$500 risk after costs:
| scan | normal days | macro days |
|---|---|---|
| 9:50 | -$24 (47% win) | -$49 (47% win) |
| 10:30 | +$21 (48% win) | -$91 (41% win) |
| 11:30 | +$4 (47% win) | -$35 (46% win) |
Macro days were worse at every scan time. Only 8 days, so not proof, but
consistent. Recommendation (owner decides): keep rule 10 (no entries on NFP/CPI/Fed days). Re-test when
more macro days are in the data.

## 2026-12-08: options as the next test (owner idea, not started)
Owner: "next testing I'm thinking options" (RULES already names options as Phase 2).
Plan to discuss: paper first on Alpaca (options enabled there), buying calls/puts
only (risk = premium paid, no selling or spreads), on the same breakout signals, as
a separate track with its own count. Live only after paper results; the MCP account
is option level 2 (long calls/puts). Open questions for the owner: which expiries
(same-day vs weekly), and whether a $100 account can hold a contract with a stop.

## 2026-12-09: hold leveraged funds overnight "if the thesis remains" (tested: no)
backtest/overnight_lev.py, daily bars up to 20 years (index funds since 2008-2010;
single-stock funds since 2022-24), 0.05% cost. "Thesis intact" at the close = fund
up on the day, in the top 30% of its range, above its 20-day average, SPY agreeing.
| case | trades | avg | win | worst | 1 in 20 nights worse than |
|---|---|---|---|---|---|
| long funds, ANY day, hold overnight | 37,354 | +0.10% | 54% | -39.9% | -4.2% |
| long funds, thesis intact, overnight | 8,649 | +0.11% | 53% | -21.6% | -2.8% |
| long funds, thesis intact, 1 more day | 8,649 | +0.03% | 52% | -30.6% | -5.8% |
| inverse funds, thesis intact, overnight | 2,602 | -0.44% | 41% | -66.0% | -6.6% |
| inverse funds, thesis intact, 1 more day | 2,602 | -1.17% | 42% | -63.1% | -12.8% |
Reading: the "thesis intact" filter adds nothing for long funds (+0.11% vs +0.10% on
any night: that is just 17 years of bull-market drift in funds that survived), and
holding another day earns ~0. Inverse funds lose clearly overnight. One night in 20
gaps more than our whole planned risk. Recommendation (owner decides): keep selling
everything at the close; never hold inverse or VIX funds overnight.

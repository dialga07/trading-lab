# v1 backtest

`orb_backtest.py` replays the frozen v1 rules (RULES.md) on past 5-minute bars.
It reuses the live scanner's code, so a breakout here is the breakout the 10:17
run would see. Check: it reproduces the skill pack's reference trade exactly
(TSLA, Mon Oct 19 2026: trigger $364.18 at 10:15, range $354.47-$362.18, stop
$358.32).

```bash
python3 backtest/orb_backtest.py --cache /some/scratch/folder   # ~10 min first run, ~1 min cached
python3 scripts/stats.py backtest/results/trades-yahoo60d.csv
```

## Result: Sep 4 - Nov 27, 2026 (59 sessions, 870 liquid stocks + 8 ETFs)

| | |
| --- | --- |
| Trades | 177 (54 Sep, 66 Oct, 57 Nov) |
| Win rate | 31.6% |
| Average R (R = $ P&L / $500, after 0.03R slippage) | **-0.036R**, 95% CI [-0.117, +0.044] |
| Total | -6.4R (about **-$2,100** on paper over 3 months) |
| Max drawdown | 11.2R |
| Months profitable | 1 of 3 (Sep -0.3R, Oct +0.2R, Nov -6.3R) |
| Exits | 108 stop, 57 flatten at 15:50, 12 target |
| `stats.py` | **EARLY STOP**: the upper edge of the confidence interval is below +0.05R |

How to read it: over these 3 months the strategy roughly broke even before
costs and lost a little after them. The best case the data allows is +0.04R a
trade, which isn't worth trading. The target is hit only 7% of the time; most
trades stop out, and the winners are mostly 15:50 flattens.

## What this backtest can't see (why it isn't the final word)

- **Only 60 days of data.** Yahoo keeps 5-minute bars for about 60 days, so
  this is one market regime. A multi-year test needs a paid or keyed intraday
  data source (for example Polygon/Massive or Tiingo).
- **Live filters not modelled:** earnings-day skips, news halts and offerings,
  the spread filter, and FOMC/CPI/NFP days. Live v1 can only skip trades this
  keeps, so it could do slightly better or worse.
- **Fills:** the 10:15 bar's open stands in for the 10:17 market fill. If the
  stop and target are touched in the same bar, the stop is assumed (conservative).
- **Universe:** today's liquid names (mild survivorship bias over 3 months).

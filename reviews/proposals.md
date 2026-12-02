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

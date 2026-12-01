# Live test routines (as of 2026-12-01)

All need the **Robinhood** connector and the **dialga07/trading-lab** repo
attached at claude.ai -> Routines. All are safe to leave on: they first run
`scripts/live_auth.py`, which answers NO unless the owner said "live test today"
for this week and total live losses are under the $20 cap.

| Routine | When (ET, weekdays) | Does |
| --- | --- | --- |
| Live testing - entries at :55 (9:55-2:55) | 9:55, 10:55 ... 14:55 | screen + buy, CUT :50, SINCE :20 |
| Live testing - entries at :25 (10:25-3:25) | 10:25 ... 15:25 | screen + buy, CUT :20, SINCE previous :50 |
| Live testing - late entries 3:44 | 15:44 | screen + buy, CUT 15:40, SINCE 15:20; nothing after 15:45 |
| Live testing - close (v2, $20 cap) | 15:49 | sell every live-test position, fill P&L, enforce the $20 cap |

Retired (owner turns these off): "Live testing - morning" (10:21) and
"Live test - close" (3:49, had the old -$5 weekly stop).

Limits: MCP account only, cash only, at most $50 in use, $1 risk a trade (less if
under $1 of loss room is left), whole shares with a broker OCO stop+target, no
trade-count limit, $20 total loss cap (40% of $50). The prompts are stored in the
routines themselves.

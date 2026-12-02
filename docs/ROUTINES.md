# Routines (as of 2026-12-02)

All times New York, weekdays. Paper = Alpaca paper account. Live = Robinhood MCP
account, only after the owner says "live test today" (else the run stops at once).
Scans every 10 minutes from 9:50 to 15:40 (`scan_times` in trader/config.json);
each run finds its own window with `screen_candidates.py --cutoff auto --since auto`.

| Routine | When | Needs | Does |
| --- | --- | --- | --- |
| Optimization | 8:50 | repo, Graphify | code check (PLAYBOOK C); never trades |
| Initial Screening | 9:50 | Alpaca, Equibles | first scan + buys, swing buys (PLAYBOOK A) |
| :00 Screening | 10:00-15:00 | Alpaca, Equibles | scan + buys (A2) |
| :10 Screening | 10:10-15:10 | Alpaca, Equibles | scan + buys |
| Second Screening | 10:20-15:20 | Alpaca, Equibles | scan + buys |
| :30 Screening | 10:30-15:30 | Alpaca, Equibles | scan + buys |
| :40 Screening | 10:40-14:40 | Alpaca, Equibles | scan + buys |
| Third Screening | 10:50-14:50 | Alpaca, Equibles | scan + buys |
| Last Screening | 15:40 | Alpaca, Equibles | last scan + buys (orders by 15:45) |
| Practice - sell all + summary 3:47 | 15:47 | Alpaca, Equibles | sells day trades, journal, swing, summary (PLAYBOOK B) |
| Paper Liquidation | 15:55 | (this session) | paper safety sell of anything left |
| Initial Order (OFF between test weeks) | 9:50 | Robinhood | live morning checks, sells any leftover from an earlier day, first scan + buys |
| :50's Order | 10:50-14:50 | Robinhood | live scan + buys |
| :00's Order | 10:00-15:00 | Robinhood | live scan + buys |
| :10's Order | 10:10-15:10 | Robinhood | live scan + buys |
| :20's Order | 10:20-15:20 | Robinhood | live scan + buys |
| :30's Order | 10:30-15:30 | Robinhood | live scan + buys |
| :40's Order | 10:40-15:40 | Robinhood | live scan + buys (15:40 is the last) |
| Liquidation | 15:49 | Robinhood | sells all live positions, enforces the $20 cap |
| First / Second / Third Testing Report | Dec 14, Jan 11, Feb 8 | repo | monthly report in % and $ |
| Verdict | Feb 20 | repo | go-live decision for Feb 22 |

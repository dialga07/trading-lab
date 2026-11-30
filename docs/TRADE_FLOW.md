# Trade flow: screening every trade

Every trade passes the same chain as the skill intake: a series of screens,
then a **double check against a fresh price**, and only then the order. Any
failure stops that trade (logged in `journal/skips.csv`), and the run moves on
to the next candidate or ends the day. The steps are in `PLAYBOOK.md`; the
rules are in `RULES.md`.

![Trade flow](trade-flow.png)

```mermaid
flowchart TD
    A([10:17 ET run]) --> T1{T1 Market open?<br/>paper account OK?}
    T1 -- Yes --> T2{T2 Circuit breaker<br/>week > -4R and<br/>drawdown < 15R?}
    T2 -- Yes --> T3{T3 Macro day?<br/>FOMC / CPI / jobs}
    T3 -- No --> T4{T4 Scan<br/>opening-range breakouts<br/>by 10:15?}
    T4 -- "Hits, most traded first" --> NEXT[Next candidate]
    NEXT --> T5{T5 Filters<br/>earnings? halt / offering news?<br/>up > 8%? spread > 0.15%?}
    T5 -- Clean --> T6{T6 Entry confirmed<br/>and matches Alpaca bars<br/>within 0.3%?}
    T6 -- Yes --> T7[T7 Plan<br/>stop = range midpoint<br/>target = 2R]
    T7 --> T8[T8 Size<br/>risk at most $500,<br/>order at most $25k]
    T8 --> T9{T9 Risk check<br/>trader-risk PASS?}
    T9 -- PASS --> T10[T10 Approve<br/>standing paper yes]
    T10 --> DC{DOUBLE CHECK<br/>preflight_order.py<br/>fresh price: still inside stop/target,<br/>loss at stop under $500, R:R at least 1.5,<br/>time window, not already traded,<br/>not sent twice, breaker OK}
    DC -- GO --> ALP{Alpaca final look<br/>paper? open? no position?}
    ALP -- Yes --> GO[PLACE bracket order<br/>stop + target live at Alpaca]
    GO --> LOG[Journal it, commit, push]
    LOG --> MORE{Fewer than 3 trades<br/>and more candidates?}
    MORE -- Yes --> LOOP[&#8634; back to Next candidate]
    MORE -- No --> DONE([Wait for exits:<br/>stop, target or the 15:50 flatten])

    T1 -- No --> X1[STOP the run<br/>log why]
    T2 -- HALT --> X2[STOP the run<br/>no new entries]
    T3 -- Yes --> X3[STOP the run<br/>skipped - macro]
    T4 -- "No hits" --> X4[END<br/>no setups today]
    T5 -- "Fails" --> S5[SKIP this one<br/>log reason, next]
    T6 -- No --> S6[SKIP this one<br/>log reason, next]
    T9 -- BLOCK --> S9[SKIP this one<br/>log reason, next]
    DC -- NO-GO --> SD[SKIP this one<br/>log first STOP reason, next]
    ALP -- No --> SA[SKIP this one<br/>log reason, next]

    classDef stop fill:#f8d7da,stroke:#b02a37,color:#58151c
    classDef skip fill:#fff3cd,stroke:#997404,color:#332701
    classDef go fill:#d1e7dd,stroke:#146c43,color:#051b11
    class X1,X2,X3,X4 stop
    class S5,S6,S9,SD,SA skip
    classDef loop fill:#e7f1ff,stroke:#0a58ca,color:#052c65
    class LOOP loop
    class GO,LOG,DONE go
```

## The double check (`scripts/preflight_order.py`)

Runs after the risk check PASSED and the approval was recorded, right before
`place_stock_order`, with the ask from Alpaca `get_stock_latest_quote` taken
just now:

```bash
python3 scripts/preflight_order.py --index 1 --price ASK
```

| Check | NO-GO when |
| --- | --- |
| D1 | trader-risk has no PASS today for this exact order (fingerprint) |
| D2 | no approval recorded, or the same order was already placed today |
| D3 | not a whole-share long bracket, or over the $25k order cap |
| D4 | the fresh price is outside stop/target, the loss at the stop is over $500, or reward:risk is under 1.5 |
| D5 | outside 09:45-15:30 ET, or a weekend |
| D6 | already 3 trades today, or this symbol already traded today |
| D7 | the circuit breaker says HALT |

Exits (stops, targets, the 15:50 flatten) never go through this gate: getting
out is never blocked.

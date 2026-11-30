# Skill intake: screening flow

Every new skill, and every replacement for an installed one, goes through
these gates in order. Any failure sends it back (reject, or park in
`candidates/` with the blocker written down). Only a skill that passes
everything, **and then passes the double check**, is installed.

![Skill intake flow](skill-intake-flow.png)

Run the automated gates first:

```bash
python3 scripts/screen_skill.py PATH/TO/SKILL_FOLDER
```

```mermaid
flowchart TD
    A([New skill found]) --> G1{G1 Scope<br/>stocks / ETFs / options?}
    G1 -- Yes --> G2{G2 Safety<br/>places orders? shell / eval?<br/>skip-confirmation text?}
    G2 -- Clean --> G3{G3 Access<br/>keys we have?<br/>hosts allowed?}
    G3 -- Yes --> G4{G4 Tests<br/>own test suite passes?}
    G4 -- "Passes<br/>(or only doc checks fail)" --> G5{G5 Integration<br/>name clash? writes our files?<br/>needs skills we don't have?}
    G5 -- Clean --> NEW{Does an installed skill<br/>already do this?}
    NEW -- No --> G6{G6b Value<br/>changes a real decision?<br/>better avg R, not just win rate}
    NEW -- Yes --> H2H{G6a Head-to-head<br/>beats the incumbent<br/>on the same data?}
    G6 -- Yes --> G7{G7 Frozen test<br/>does it change how v1<br/>picks, enters or exits?}
    H2H -- Yes --> G7
    G7 -- No --> DC{DOUBLE CHECK<br/>end-to-end playbook dry run<br/>+ all test suites together<br/>+ fresh second review}
    DC -- "All clear" --> GO[PROCEED<br/>install outside trading hours<br/>update index, commit, push]
    GO --> MON{Monthly review:<br/>did it help?}
    MON -- Yes --> KEEP([Keep])

    G2 -- "Places orders" --> OT[Order track:<br/>read every trading line<br/>+ owner approves] --> G3
    G1 -- No --> R1[REJECT<br/>log the reason]
    G2 -- "Bypass / hidden calls" --> R1b[REJECT<br/>log the reason]
    G3 -- No --> P1[PARK in candidates/<br/>blocker: key or host]
    G4 -- "Real failures" --> R4[REJECT<br/>log the reason]
    G5 -- "Writes trader/ or journal/" --> R5[REJECT<br/>log the reason]
    G6 -- No --> R6[SKIP<br/>no real value]
    H2H -- No --> R7[SKIP<br/>not better, only different]
    G7 -- Yes --> P2[PARK in candidates/<br/>own test after March 1]
    DC -- "Anything breaks" --> R3[Back out, fix or reject<br/>&#8634; back to start]
    MON -- No --> RB[Remove it, log why<br/>&#8634; back to start]

    classDef reject fill:#f8d7da,stroke:#b02a37,color:#58151c
    classDef park fill:#fff3cd,stroke:#997404,color:#332701
    classDef go fill:#d1e7dd,stroke:#146c43,color:#051b11
    class R1,R1b,R4,R5,R6,R7,R3,RB reject
    class P1,P2 park
    class GO,KEEP go
```

## The gates

| Gate | Question | Who checks | Fail means |
| --- | --- | --- | --- |
| G1 Scope | Is it about stocks, ETFs or options? | script | reject |
| G2 Safety | Does it place or cancel orders, run shell/eval, or tell Claude to skip confirmations? | script, then Claude reads the flagged lines | reject; order-capable skills take the **order track** |
| G3 Access | Does it need API keys we don't have, or hosts the network blocks? | script | park with the blocker |
| G4 Tests | Does its own test suite pass? (failures in doc/layout checks only are a warning) | script | reject |
| G5 Integration | Same name as an installed skill? Writes `trader/`, `journal/` or `reviews/`? Needs skills we don't have? | script | writes our state: reject; missing skills: warning |
| G6a Head-to-head | (replacement) Beats the installed skill on the same data? | Claude | skip |
| G6b Value | (new) Would it change a decision? A trading skill must improve **average R** in the backtest, not just the win rate | Claude, with `backtest/` | skip |
| G7 Frozen test | Does it change how v1 picks, enters or exits trades? | Claude | park until after the March 1 review |
| Double check | Full playbook dry run, every test suite together, and a second review from a fresh context | Claude + owner | back out, then fix or reject |
| Proceed | Install outside trading hours (before 10:00 or after 15:50 ET), update the index, commit, push | Claude | — |
| Monitor | At the monthly review: did it help? | review session | remove it and log why |

# trading-lab

A paper-trading test of one frozen day-trading strategy on Alpaca. It is not
financial advice, and it never trades a live account.

- `RULES.md`: the frozen strategy, the authorization, and the pass/fail test
- `PLAYBOOK.md`: what each scheduled session does (10:17 and 15:47 ET)
- `journal/`: trades, skips and days. `python3 scripts/stats.py` gives the verdict
- `.claude/skills/`: the 11 trader skills (MIT, Jakeschincariol/day-trader-skill)
- `trader/config.json`: limits ($500 risk a trade, $1,500 a day, 3 trades a day)

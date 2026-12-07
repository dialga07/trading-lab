#!/usr/bin/env python3
"""Live tests: a pick too expensive for one whole share -> its leveraged fund instead.

    python3 scripts/proxy.py SYMBOL [--cutoff auto] [--now "YYYY-MM-DD HH:MM"]

Owner, 2026-12-07: "if the stock price is too high just buy leveraged instead".
When a screened pick costs more than max_per_trade_usd (or the cash left) for one
share, the live run asks this script for the same-direction leveraged fund of that
stock or index (TSLA -> TSLL, QQQ -> TQQQ, ...). The fund must pass the SAME screen
on its OWN chart (its own opening-range breakout by the cutoff, its own stop at its
range midpoint, reward:risk at least 1.5 at the fresh price, news and earnings checks),
so every trade is still screened. No breakout on the fund = no trade.

Prints JSON: {"symbol", "proxy", "plan"} with the fund's plan, or {"symbol", "proxy",
"plan": null, "why"}. Exit 0 = a plan, 1 = none.
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# stock or index ETF -> its long leveraged fund (only funds in RULES 1b)
PROXY = {"TSLA": "TSLL", "NVDA": "NVDL", "COIN": "CONL", "MSTR": "MSTU", "SNDK": "SNDG",
         "QQQ": "TQQQ", "SPY": "SPXL", "IWM": "TNA", "XLF": "FAS", "SMH": "SOXL", "XLK": "TECL"}


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        print(__doc__)
        return 2
    sym = args[0].upper()
    fund = PROXY.get(sym)
    if not fund:
        print(json.dumps({"symbol": sym, "proxy": None, "plan": None, "why": "no leveraged fund for %s" % sym}))
        return 1
    hits = os.path.join(tempfile.mkdtemp(), "proxy_hits.json")
    json.dump({"hits": [{"symbol": fund}]}, open(hits, "w"))
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "screen_candidates.py"), "--hits", hits,
           "--cash", "1000000", "--json"] + (args[1:] or ["--cutoff", "auto"])
    if "--cutoff" not in cmd:
        cmd += ["--cutoff", "auto"]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, timeout=180)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        print(json.dumps({"symbol": sym, "proxy": fund, "plan": None, "why": "screen failed: %s" % (r.stderr or r.stdout)[-160:]}))
        return 1
    plans = out.get("plans") or []
    if not plans:
        why = "; ".join("%s" % s[1] if isinstance(s, (list, tuple)) else str(s) for s in (out.get("skips") or [])[:2])
        print(json.dumps({"symbol": sym, "proxy": fund, "plan": None, "why": why or "%s has no breakout that passes the screen" % fund}))
        return 1
    plan = dict(plans[0], proxy_for=sym)
    print(json.dumps({"symbol": sym, "proxy": fund, "plan": plan, "risk": out.get("risk")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

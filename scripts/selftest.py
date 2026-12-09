#!/usr/bin/env python3
"""Offline self-test: proves the trading code still makes the same decisions.

    python3 scripts/selftest.py        # exit 0 = all pass, 1 = something changed

Run it before and after any code change (the 8:52 code check does). No network,
no orders, writes nothing in the repo.
"""
import json, os, py_compile, subprocess, sys, glob, tempfile, shutil, csv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
fails = []


def run(args, **kw):
    return subprocess.run([PY] + args, capture_output=True, text=True, cwd=ROOT, timeout=120, **kw)


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  (" + detail + ")") if detail and not ok else ""))
    if not ok:
        fails.append(name)


# 1. every Python file compiles
bad = []
for f in glob.glob(os.path.join(ROOT, "scripts", "*.py")) + glob.glob(os.path.join(ROOT, "backtest", "*.py")) + \
        glob.glob(os.path.join(ROOT, ".claude", "skills", "*", "*.py")):
    try:
        py_compile.compile(f, doraise=True, cfile=os.path.join(tempfile.gettempdir(), "selftest.pyc"))
    except py_compile.PyCompileError:
        bad.append(os.path.relpath(f, ROOT))
check("all Python files compile", not bad, ", ".join(bad))

# 2. the screener picks the known trade on the saved TSLA chart (Oct 19, 10:15)
fx = os.path.join(ROOT, "tests", "fixtures")
hits = os.path.join(tempfile.mkdtemp(), "hits.json")
json.dump({"hits": [{"symbol": "TSLA"}]}, open(hits, "w"))
r = run(["scripts/screen_candidates.py", "--hits", hits, "--cash", "100000", "--now", "2026-10-19 10:15",
         "--cutoff", "10:15", "--offline", fx, "--no-news", "--risk-mult", "1", "--json"])
try:
    p = json.loads(r.stdout)["plans"][0]
    ok = (p["symbol"], p["qty"], p["stop"], p["target_2r"], p["target"]) == ("TSLA", 68, 358.32, 375.9, 422.78)
    check("screener: TSLA 68 shares, stop 358.32, 2R check 375.90, take-profit far at 10R 422.78", ok,
          str((p["qty"], p["stop"], p.get("target_2r"), p["target"])))
except Exception as e:
    check("screener: TSLA 68 shares, stop 358.32, 2R check 375.90, take-profit far at 10R 422.78", False, (r.stderr or str(e))[-200:])

# 3. --since skips a breakout an earlier run already saw
r = run(["scripts/screen_candidates.py", "--hits", hits, "--cash", "100000", "--now", "2026-10-19 10:15",
         "--cutoff", "10:15", "--since", "10:15", "--offline", fx, "--no-news", "--risk-mult", "1", "--json"])
try:
    check("screener: --since skips an already-seen breakout", json.loads(r.stdout)["plans"] == [])
except Exception as e:
    check("screener: --since skips an already-seen breakout", False, str(e))

# 3b. scan times: each run finds its own cut and the previous one
outs = [run(["scripts/screen_candidates.py", "--hits", hits, "--cash", "1", "--cutoff", "auto", "--since", "auto",
             "--print-cut", "--now", "2026-12-02 " + t]).stdout.strip() for t in ("09:51", "10:03", "15:41")]
check("scan times: 9:51->09:50/none, 10:03->10:00/09:50, 15:41->15:40/15:30",
      outs == ["09:50 none", "10:00 09:50", "15:40 15:30"], str(outs))

# 3c. merged journals: an old "open" copy next to the closed one collapses to the closed one
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import journal_dedupe as jd
kept, removed = jd.dedupe([{"date": "d", "symbol": "JPM", "entry_time": "10:01", "exit": ""},
                           {"date": "d", "symbol": "SN", "entry_time": "10:12", "exit": ""},
                           {"date": "d", "symbol": "JPM", "entry_time": "10:01", "exit": "325.10"}],
                          ("date", "symbol", "entry_time"))
check("journal: merge duplicate removed, closed copy kept in place",
      removed == 1 and [(r["symbol"], r["exit"]) for r in kept] == [("JPM", "325.10"), ("SN", "")])

# 3d. profit lock: up 1R -> stop to entry + 0.5R; already back below it -> sell now
import profit_lock as pl
check("profit lock: not yet +1R -> no change", pl.decide(100, 98, [101.5, 101.9], 101.8) is None)
check("profit lock: reached +1R -> raise stop to 101.00", pl.decide(100, 98, [101.0, 102.1], 101.7) == ("raise_stop", 101.0))
check("profit lock: reached +1R, now 100.90 -> sell now", pl.decide(100, 98, [102.3], 100.9) == ("sell_now", 101.0))
check("trailing stop: high 104.50 -> stop 102.50 (high - 1R)", pl.decide(100, 98, [104.5], 104.0, 101.0) == ("raise_stop", 102.5))
check("trailing stop: never moves down (already 102.50)", pl.decide(100, 98, [103.9], 103.0, 102.5) is None)

# 4. final pre-order check: entry window 9:45-15:45
cfg = json.load(open(os.path.join(ROOT, "trader", "config.json")))
check("config: entries 09:45-15:45, risk ceiling $750", cfg.get("no_entries_before") == "09:45" and
      cfg.get("no_entries_after") == "15:45" and float(cfg.get("max_loss_per_trade_usd")) == 750)

# 4b. risk budget: more only when everything lines up, less when anything is off
import datetime as _dt
rbm = __import__("risk_budget")
t = lambda d, h, e, x, p: {"date": d, "symbol": "X", "entry_time": h, "entry": str(e), "stop": str(e - 1), "qty": "500", "exit": str(x), "exit_reason": "stop"}
B = lambda when, mk, tr=(): rbm.budget(_dt.datetime.strptime(when, "%Y-%m-%d %H:%M"), mk, list(tr))
cases = [("best: opening + bullish", B("2026-12-03 09:50", "bullish"), 750.0),
         ("opening + neutral", B("2026-12-03 09:50", "neutral"), 500.0),
         ("afternoon + bearish = floor", B("2026-12-03 14:30", "bearish"), 125.0),
         ("losing day halves it", B("2026-12-03 09:50", "bullish", [t("2026-12-03", "09:51", 10, 7, 0)]), 375.0)]
for name, got, want in cases:
    check("risk budget: %s -> $%.0f" % (name, want), got["risk_usd"] == want and got["live_mult"] <= 1.0, str(got["risk_usd"]))
bear, bull = B("2026-12-03 09:50", "bearish"), B("2026-12-03 09:50", "bullish")
check("risk budget: inverse funds flip the market weight (bearish SQQQ $750 vs stock $250; bullish SQQQ $250 vs stock $750)",
      rbm.for_symbol(bear, "SQQQ")[0] == 750 and rbm.for_symbol(bear, "AAPL")[0] == 250 and rbm.for_symbol(bear, "TSLL")[0] == 250
      and rbm.for_symbol(bull, "SQQQ")[0] == 250 and rbm.for_symbol(bull, "AAPL")[0] == 750 and rbm.for_symbol(bear, "SQQQ")[2] == 1.0,
      str((bear.get("inv_risk_usd"), bull.get("inv_risk_usd"))))

# 5. live money stays locked without "live test today"; a week uses all its capital and may lose at most 40%
d = tempfile.mkdtemp()
for sub in ("scripts", "live", "journal"):
    os.makedirs(os.path.join(d, sub))
shutil.copy(os.path.join(ROOT, "scripts", "live_auth.py"), os.path.join(d, "scripts"))
def la(json_out=False):
    r = subprocess.run([PY, os.path.join(d, "scripts", "live_auth.py"), "--today", "2026-12-08"] + (["--json"] if json_out else []),
                       capture_output=True, text=True)
    return r.returncode, (json.loads(r.stdout) if json_out else None)
check("live: NO without an authorization file", la()[0] == 1)
json.dump({"start": "2026-12-07", "end": "2026-12-11", "account_number": "954799037", "start_capital_usd": 200},
          open(os.path.join(d, "live", "authorization.json"), "w"))
hdr = open(os.path.join(ROOT, "journal", "live-tests.csv")).readline()
open(os.path.join(d, "journal", "live-tests.csv"), "w").write(hdr)
code, lim = la(True)
check("live: YES in an authorized week, all $200 usable, up to $100 a position, $4 risk a trade, $80 loss cap",
      code == 0 and lim["max_in_use_usd"] == 200 and lim["max_per_trade_usd"] == 100 and lim["slots_left"] == 3
      and lim["risk_per_trade_usd"] == 4 and lim["max_loss_usd"] == 80
      and lim["min_target_profit_usd"] == 2 and lim["extra_slot_min_profit_usd"] == 4, str(lim))
cols = hdr.strip().split(",")
def add(day, pnl):
    with open(os.path.join(d, "journal", "live-tests.csv"), "a", newline="") as fh:
        csv.DictWriter(fh, fieldnames=cols).writerow({"date": day, "symbol": "X", "pnl_usd": pnl})
def add_open(day, qty, entry, stop):
    with open(os.path.join(d, "journal", "live-tests.csv"), "a", newline="") as fh:
        csv.DictWriter(fh, fieldnames=cols).writerow({"date": day, "symbol": "Y", "qty": qty, "entry": entry, "stop": stop, "status": "open"})
add_open("2026-12-08", "10", "20", "17")   # open trade risking $30
code, lim = la(True)
check("live: open trades' risk counts against the 40% ($80 - $30 open = $50 room), 2 slots left",
      code == 0 and lim["loss_room_usd"] == 50 and lim["slots_left"] == 2, str(lim))
open(os.path.join(d, "journal", "live-tests.csv"), "w").write(hdr)
json.dump({"start": "2026-12-07", "end": "2026-12-11", "account_number": "954799037", "start_capital_usd": 100},
          open(os.path.join(d, "live", "authorization.json"), "w"))
code, lim100 = la(True)
check("live: a $100 week may put all $100 in one position, risks $2 a trade, stops at -$40",
      code == 0 and lim100["max_per_trade_usd"] == 100 and lim100["risk_per_trade_usd"] == 2 and lim100["max_loss_usd"] == 40, str(lim100))
json.dump({"start": "2026-12-07", "end": "2026-12-11", "account_number": "954799037", "start_capital_usd": 200},
          open(os.path.join(d, "live", "authorization.json"), "w"))
add("2026-11-30", "-500")   # an older week does not count against this one
add("2026-12-07", "-78.50")
code, lim = la(True)
check("live: near the cap, risk shrinks to the $1.50 room left", code == 0 and lim["risk_per_trade_usd"] == 1.5, str(lim))
add("2026-12-08", "-1.50")
check("live: NO once this week's losses reach 40% ($80 of $200)", la()[0] == 1)
json.dump({"start": "2026-12-07", "end": "2026-12-11", "account_number": "954799037", "start_capital_usd": 100,
           "no_entry_days": ["2026-12-08"]}, open(os.path.join(d, "live", "authorization.json"), "w"))
open(os.path.join(d, "journal", "live-tests.csv"), "w").write(hdr)
check("live: NO on a macro day off listed in no_entry_days", la()[0] == 1)
open(os.path.join(d, "live", "authorization.json"), "w").write(json.dumps({"start": "2026-12-07", "end": "2026-12-11",
     "account_number": "954799037", "start_capital_usd": 100}))
check("live: YES again on a normal day", la()[0] == 0)
check("live: focus is 'all' unless the owner set one for the day", la(True)[1].get("focus") == "all")
open(os.path.join(d, "live", "authorization.json"), "w").write(json.dumps({"start": "2026-12-07", "end": "2026-12-11",
     "account_number": "954799037", "start_capital_usd": 100, "default_focus": "lev", "focus": {"2026-12-09": "inverse"}}))
check("live: default_focus 'lev' applies unless the day has its own focus", la(True)[1].get("focus") == "lev")
open(os.path.join(d, "live", "authorization.json"), "w").write(json.dumps({"start": "2026-12-07", "end": "2027-02-19",
     "account_number": "954799037", "start_capital_usd": 100, "max_total_loss_usd": 10}))
open(os.path.join(d, "journal", "live-tests.csv"), "w").write(hdr)
add("2026-12-07", "-9.00")
code, lim = la(True)
check("live: $10 total-loss limit: after -$9, $1 room and $1 risk", code == 0 and lim["loss_room_usd"] == 1 and lim["risk_per_trade_usd"] == 1, str(lim))
add("2026-12-08", "-1.00")
check("live: NO once the total loss reaches $10", la()[0] == 1)
open(os.path.join(d, "live", "HALT"), "w").write("KILL")
check("live: NO while the kill switch file live/HALT exists", la()[0] == 1)

import proxy as px
check("proxy: expensive stock maps to its long leveraged fund (TSLA TSLL, QQQ TQQQ), none for AAPL",
      px.PROXY.get("TSLA") == "TSLL" and px.PROXY.get("QQQ") == "TQQQ" and "AAPL" not in px.PROXY
      and all(f in rbm.INVERSE or f not in rbm.INVERSE for f in px.PROXY.values()) and not set(px.PROXY.values()) & rbm.INVERSE)

print("\n%s" % ("ALL PASS" if not fails else "FAILED: " + "; ".join(fails)))
sys.exit(1 if fails else 0)

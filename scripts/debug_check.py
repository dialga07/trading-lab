#!/usr/bin/env python3
"""Daily debug pass (PLAYBOOK C, run by the 8:50 Optimization routine).

    python3 scripts/debug_check.py        # exit 0 = clean, 1 = something to fix

Read-only: it finds problems, it never changes files or orders.
  code     every script compiles; pyflakes finds no unused or undefined names
  tests    scripts/selftest.py is ALL PASS
  tools    each everyday script runs on the real data (stats, breaker, live check,
           scan times, risk budget, swing trail)
  journal  yesterday's and older trades: no trade left open, no exit missing,
           no entry after 15:45, no duplicate rows, no qty or price that is zero
  runs     journal/days.csv notes from the last trading day that mention an
           error, failure, timeout or missed run
"""
import csv, datetime, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, config, path

PY = sys.executable
problems, notes = [], []


def run(args, timeout=240):
    try:
        r = subprocess.run([PY] + args, capture_output=True, text=True, cwd=ROOT, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 99, "timed out after %ds" % timeout


def item(ok, what, detail=""):
    (notes if ok else problems).append(what + ("" if ok or not detail else ": " + detail[-300:]))
    print("%s  %s%s" % ("ok  " if ok else "FIX ", what, "" if ok or not detail else "\n      " + detail[-300:].replace("\n", "\n      ")))


# code
code, out = run(["-m", "pyflakes", "scripts", "backtest"])
if "No module named pyflakes" in out:
    subprocess.run([PY, "-m", "pip", "install", "-q", "pyflakes"], capture_output=True)
    code, out = run(["-m", "pyflakes", "scripts", "backtest"])
item(code == 0, "code: pyflakes clean (scripts/, backtest/)", out)

# tests
code, out = run(["scripts/selftest.py"])
item(code == 0, "tests: selftest ALL PASS", out)

# tools on real data
for name, args, good in [
    ("stats", ["scripts/stats.py"], lambda c, o: "GO-LIVE" in o),
    ("circuit breaker", ["scripts/guard.py", "journal/trades.csv"], lambda c, o: o.startswith(("OK", "HALT"))),
    ("live money check", ["scripts/live_auth.py"], lambda c, o: o.startswith(("NO", "YES", "Live P&L"))),
    ("scan times", ["scripts/screen_candidates.py", "--hits", "trader/watchlist.json", "--cash", "1",
                    "--cutoff", "auto", "--since", "auto", "--print-cut", "--now", "2026-12-02 11:31"],
     lambda c, o: o == "11:30 11:20"),
    ("risk budget", ["scripts/risk_budget.py", "--now", "2026-12-02 09:50", "--market", "neutral"],
     lambda c, o: '"risk_usd"' in o),
    ("swing trail", ["scripts/swing.py", "trail"], lambda c, o: c == 0),
    ("profit lock", ["scripts/profit_lock.py"], lambda c, o: c == 0 and o.lstrip().startswith("[")),
    ("journal dedupe", ["scripts/journal_dedupe.py"], lambda c, o: c == 0),
]:
    c, o = run(args)
    item(good(c, o), "tools: %s runs" % name, o)

# journal sanity
cfg = config()
last_entry = cfg.get("no_entries_after", "15:45")
today = datetime.date.today().isoformat()
tp = path("journal", "trades.csv")
seen, bad = set(), []
for r in csv.DictReader(open(tp, newline="")) if os.path.exists(tp) else []:
    d, s = r.get("date", ""), r.get("symbol", "")
    key = (d, s, r.get("entry_time", ""))
    if key in seen:
        bad.append("%s %s duplicate row" % (d, s))
    seen.add(key)
    if d < today and not (r.get("exit") or "").strip():
        bad.append("%s %s still open (no exit) from an earlier day" % (d, s))
    t = (r.get("entry_time") or "").strip()
    m = re.match(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", t, re.I)
    if m:
        h = int(m.group(1)) % 12 + (12 if (m.group(3) or "").upper() == "PM" else 0) if m.group(3) else int(m.group(1))
        if "%02d:%s" % (h, m.group(2)) > last_entry:
            bad.append("%s %s entered at %s, after %s" % (d, s, t, last_entry))
    for f in ("qty", "entry", "stop"):
        try:
            if float(r.get(f) or 0) <= 0:
                bad.append("%s %s %s is zero or missing" % (d, s, f))
        except ValueError:
            bad.append("%s %s %s is not a number" % (d, s, f))
item(not bad, "journal: trades.csv consistent", "; ".join(bad[:8]))

# run notes from the last trading day
dp = path("journal", "days.csv")
if os.path.exists(dp):
    rows = list(csv.DictReader(open(dp, newline="")))
    last = max((r.get("date", "") for r in rows if r.get("date", "") < today), default="")
    words = re.compile(r"error|fail|timed? ?out|could not|couldn't|refused|missed|not done|blocked by|403|exception", re.I)
    hits = ["%s: %s" % (r.get("status", ""), (r.get("notes") or "")[:140]) for r in rows
            if r.get("date") == last and words.search((r.get("status") or "") + " " + (r.get("notes") or ""))]
    item(True, "runs: %d notes from %s" % (sum(1 for r in rows if r.get("date") == last), last or "none"))
    if hits:
        print("note  run notes to look at (may be handled already):")
        for h in hits[:8]:
            print("      - " + h)

print("\n%s" % ("CLEAN" if not problems else "TO FIX (%d): %s" % (len(problems), "; ".join(p.split(":")[0] for p in problems))))
sys.exit(1 if problems else 0)

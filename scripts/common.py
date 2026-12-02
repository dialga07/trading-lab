"""Shared helpers for the trading-lab scripts, so each rule lives in one place.

  R            one R = $500, the planned risk per trade (RULES.md)
  dollar_r     a closed trade's result in R: dollar P&L / $500, minus slippage
               scaled to the dollars it risked (0.03R per full-risk trade)
  count_from   the current rules version and the date it is counted from
  scanner()    the trader-scanner skill's code (Yahoo access, NYSE calendar)
"""
import csv, importlib.util, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R_USD = 500.0
SLIP = 0.03
JOURNALS = {os.path.join(ROOT, "journal", "trades.csv"), os.path.join(ROOT, "journal", "swing.csv")}
_modules = {}


def path(*parts):
    return os.path.join(ROOT, *parts)


def config():
    try:
        return json.load(open(path("trader", "config.json")))
    except (OSError, ValueError):
        return {}


def count_from(file=None):
    """(date, version) the pass/fail counts start from. A file that isn't one of the
    live journals (a backtest, say) counts everything: (None, "file")."""
    if file is not None and os.path.abspath(file) not in JOURNALS:
        return None, "file"
    c = config()
    return c.get("count_from"), c.get("rules_version", "v?")


def trade_date(r):
    """A journal row's date: day trades have `date`, swing trades `exit_date`/`entry_date`."""
    return r.get("date") or r.get("exit_date") or r.get("entry_date") or ""


def closed(r):
    return bool((r.get("exit") or "").strip())


def pnl_usd(r):
    return float(r["qty"]) * (float(r["exit"]) - float(r["entry"]))


def risk_usd(r):
    return float(r.get("risk_usd") or 0) or float(r["qty"]) * (float(r["entry"]) - float(r["stop"]))


def dollar_r(r, slip=SLIP):
    """Result in R after slippage. Falls back to the row's r_multiple if it lacks prices."""
    try:
        return pnl_usd(r) / R_USD - slip * risk_usd(r) / R_USD
    except (KeyError, ValueError, TypeError):
        return float(r["r_multiple"]) - slip


def rows(file):
    with open(file, newline="") as fh:
        out = list(csv.DictReader(fh))
    dd = load_module("scripts/journal_dedupe.py", "journal_dedupe")
    key = dd.key_for(file)
    return dd.dedupe(out, key)[0] if key else out


def load_module(rel, name):
    """Load a script or skill by its path in the repo (they aren't packages)."""
    if name not in _modules:
        spec = importlib.util.spec_from_file_location(name, path(*rel.split("/")))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _modules[name] = mod
    return _modules[name]


def scanner():
    return load_module(".claude/skills/trader-scanner/scan.py", "scan")

#!/usr/bin/env python3
"""Remove duplicate trade rows that a git merge can leave in the journals.

    python3 scripts/journal_dedupe.py          # fixes the files, prints what it removed

Runs overlap (scans every 10 minutes) and the journals merge by keeping both
sides' lines (.gitattributes). When one run fills in a trade's exit while another
adds a new trade, the old "open" copy of the first trade survives next to the
closed one. For each trade this keeps one row: the most complete one (most
filled-in fields; on a tie, the later one), in the place the trade first appeared.
"""
import csv, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT

KEYS = {  # what identifies one trade in each journal
    os.path.join("journal", "trades.csv"): ("date", "symbol", "entry_time"),
    os.path.join("journal", "live-tests.csv"): ("date", "symbol", "entry"),
    os.path.join("journal", "swing.csv"): ("entry_date", "symbol"),
}


def dedupe(rows, key):
    """rows (dicts) -> (kept rows, number removed)."""
    best, order = {}, []
    for r in rows:
        k = tuple((r.get(c) or "").strip() for c in key)
        if not any(k):
            k = ("__row", len(order))  # blank key: never merge
        filled = sum(1 for v in r.values() if (v or "").strip())
        if k not in best:
            order.append(k)
            best[k] = (filled, r)
        elif filled >= best[k][0]:
            best[k] = (filled, r)
    return [best[k][1] for k in order], len(rows) - len(order)


def key_for(file):
    rel = os.path.relpath(os.path.abspath(file), ROOT)
    return KEYS.get(rel)


def fix(file):
    key = key_for(file)
    if not key or not os.path.exists(file):
        return 0
    with open(file, newline="") as fh:
        rd = csv.DictReader(fh)
        cols, rows = rd.fieldnames, list(rd)
    kept, removed = dedupe(rows, key)
    if removed:
        with open(file, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(kept)
    return removed


def main():
    total = 0
    for rel in KEYS:
        n = fix(os.path.join(ROOT, rel))
        if n:
            print("%s: removed %d duplicate row(s)" % (rel, n))
        total += n
    if not total:
        print("journals: no duplicates")
    return 0


if __name__ == "__main__":
    sys.exit(main())

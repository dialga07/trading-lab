#!/usr/bin/env python3
"""Build trading-log.xlsx from the journal (the journal stays the record).

    python3 scripts/make_log_xlsx.py [OUT.xlsx]

Sheets: Summary, Trades, Daily, Skips. R = dollar P&L / $500 (RULES.md).
Regenerated after every close run, so never edit the .xlsx by hand: edits
are overwritten. Open it in Excel, or ask Claude in Excel about it.
"""
import csv, math, os, sys
from collections import OrderedDict
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R_USD, SLIP = 500.0, 0.03
import json as _json
try:
    V2_START = _json.load(open(os.path.join(ROOT, "trader", "config.json"))).get("count_from") or "2026-12-01"
except (OSError, ValueError):
    V2_START = "2026-12-01"   # rule version 2 (RULES.md); earlier trades are v1

GREEN, RED, BLUE, GOLD, GREY, PURPLE = "00B050", "FF5050", "8EA9DB", "FFC000", "808080", "7030A0"
LIGHT_GREEN, LIGHT_RED, LIGHT_GOLD = "A9D08E", "F4B084", "FFE699"
thin = Side(style="thin", color="000000")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
USD, PCT, NUM2 = '"$"#,##0.00;[Red]-"$"#,##0.00', "0.0%", '+0.00;[Red]-0.00'


def read(path):
    p = os.path.join(ROOT, path)
    return list(csv.DictReader(open(p, newline=""))) if os.path.exists(p) else []


def title(ws, row, text, color, ncols, size=16):
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=ncols)
    c = ws.cell(row=row, column=1, value=text)
    c.font = Font(bold=True, size=size, color="FFFFFF" if color in (GREY, PURPLE, RED) else "000000")
    c.fill = PatternFill("solid", fgColor=color)
    c.alignment = CENTER
    ws.row_dimensions[row].height = 28


def header(ws, row, names, color=BLUE):
    for i, n in enumerate(names, 1):
        c = ws.cell(row=row, column=i, value=n)
        c.font = Font(bold=True, size=11)
        c.fill = PatternFill("solid", fgColor=color)
        c.alignment = CENTER
        c.border = BOX


def cell(ws, row, col, value, fmt=None, fill=None, bold=False):
    c = ws.cell(row=row, column=col, value=value)
    c.border = BOX
    c.alignment = CENTER
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = PatternFill("solid", fgColor=fill)
    if bold:
        c.font = Font(bold=True)
    return c


def widths(ws, w):
    for i, x in enumerate(w, 1):
        ws.column_dimensions[get_column_letter(i)].width = x


def trade_numbers(t):
    qty, e, x = float(t["qty"]), float(t["entry"]), float(t["exit"])
    risk = float(t.get("risk_usd") or 0) or qty * (e - float(t["stop"]))
    pnl = qty * (x - e)
    return pnl, pnl / R_USD - SLIP * risk / R_USD


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "trading-log.xlsx")
    trades, skips, days = read("journal/trades.csv"), read("journal/skips.csv"), read("journal/days.csv")
    closed = [t for t in trades if (t.get("exit") or "").strip()]
    v2 = [t for t in closed if t["date"] >= V2_START]
    wb = Workbook()

    # ---- Trades
    ws = wb.active
    ws.title = "Trades"
    cols = ["DATE", "VER", "SYMBOL", "ENTRY TIME", "SHARES", "ENTRY", "STOP", "TARGET", "RISK $",
            "EXIT TIME", "EXIT", "HOW IT ENDED", "P&L $", "R", "NOTES"]
    title(ws, 1, "TRADES", GREEN, len(cols))
    header(ws, 2, cols)
    for i, t in enumerate(trades, 3):
        done = bool((t.get("exit") or "").strip())
        pnl, r = trade_numbers(t) if done else (None, None)
        fill = None if not done else (LIGHT_GREEN if pnl > 0 else LIGHT_RED if pnl < 0 else None)
        vals = [t["date"], "v2" if t["date"] >= V2_START else "v1", t["symbol"], t.get("entry_time"),
                float(t["qty"]), float(t["entry"]), float(t["stop"]), float(t["target"]),
                float(t.get("risk_usd") or 0), t.get("exit_time") or "OPEN",
                float(t["exit"]) if done else None, t.get("exit_reason") or "open", pnl, r, t.get("notes")]
        fmts = [None, None, None, None, "0", USD, USD, USD, USD, None, USD, None, USD, NUM2, None]
        for j, (v, f) in enumerate(zip(vals, fmts), 1):
            cell(ws, i, j, v, f, fill if j in (12, 13, 14) else None, bold=(j == 3))
        ws.cell(row=i, column=15).alignment = Alignment(horizontal="left", vertical="center")
    widths(ws, [12, 6, 9, 11, 9, 11, 11, 11, 10, 10, 11, 14, 12, 8, 60])
    ws.freeze_panes = "A3"

    # ---- Daily
    wd = wb.create_sheet("Daily")
    title(wd, 1, "DAILY RESULTS", GOLD, 7)
    header(wd, 2, ["DATE", "STATUS", "TRADES", "P&L $", "DAY R", "RUNNING R", "NOTES"])
    by_day = OrderedDict()
    for d in days:
        by_day.setdefault(d["date"], {"status": d.get("status", ""), "notes": d.get("notes", ""), "t": []})
    for t in closed:
        by_day.setdefault(t["date"], {"status": "", "notes": "", "t": []})["t"].append(t)
    run = 0.0
    for i, (d, info) in enumerate(sorted(by_day.items()), 3):
        nums = [trade_numbers(t) for t in info["t"]]
        pnl, r = sum(n[0] for n in nums), sum(n[1] for n in nums)
        run += r
        fill = LIGHT_GREEN if pnl > 0 else LIGHT_RED if pnl < 0 else None
        for j, (v, f) in enumerate(zip([d, info["status"], len(nums), pnl, r, run, info["notes"]],
                                       [None, None, "0", USD, NUM2, NUM2, None]), 1):
            cell(wd, i, j, v, f, fill if j in (4, 5) else None)
        wd.cell(row=i, column=7).alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    widths(wd, [12, 14, 8, 12, 9, 11, 90])
    wd.freeze_panes = "A3"

    # ---- Skips
    wk = wb.create_sheet("Skips")
    title(wk, 1, "SKIPPED CANDIDATES", RED, 3)
    header(wk, 2, ["DATE", "SYMBOL", "WHY IT WAS SKIPPED"])
    for i, s in enumerate(skips, 3):
        for j, v in enumerate([s["date"], s["symbol"], s["reason"]], 1):
            cell(wk, i, j, v, bold=(j == 2))
        wk.cell(row=i, column=3).alignment = Alignment(horizontal="left", vertical="center")
    widths(wk, [12, 10, 70])
    wk.freeze_panes = "A3"

    # ---- Summary (first sheet)
    sm = wb.create_sheet("Summary", 0)
    title(sm, 1, "PAPER TRADING TEST", GREEN, 4, size=18)
    rs = [trade_numbers(t)[1] for t in v2]
    n = len(rs)
    mean = sum(rs) / n if n else 0.0
    sd = math.sqrt(sum((x - mean) ** 2 for x in rs) / (n - 1)) if n > 1 else 0.0
    lo, hi = (mean - 1.96 * sd / math.sqrt(n), mean + 1.96 * sd / math.sqrt(n)) if n > 1 else (None, None)
    eq = pk = dd = 0.0
    for x in rs:
        eq += x
        pk = max(pk, eq)
        dd = max(dd, pk - eq)
    months = OrderedDict()
    for t, x in zip(v2, rs):
        months[t["date"][:7]] = months.get(t["date"][:7], 0.0) + x
    pnl_all = sum(trade_numbers(t)[0] for t in closed)
    rows = [
        ("Rules version", "v2 (from %s)" % V2_START, None),
        ("Closed trades, v2 (counted)", n, "0"),
        ("Closed trades, all versions", len(closed), "0"),
        ("Open trades", len(trades) - len(closed), "0"),
        ("Win rate (v2)", (sum(1 for x in rs if x > 0) / n) if n else None, PCT),
        ("Average R per trade (v2, after slippage)", mean if n else None, NUM2),
        ("95% range of average R: low", lo, NUM2),
        ("95% range of average R: high", hi, NUM2),
        ("Total R (v2)", eq, NUM2),
        ("Worst drawdown (R)", dd, '0.00'),
        ("Paper P&L, all trades ($)", pnl_all, USD),
    ]
    header(sm, 3, ["MEASURE", "VALUE", "", ""], color=GOLD)
    sm.merge_cells("B3:D3")
    for i, (k, v, f) in enumerate(rows, 4):
        cell(sm, i, 1, k, bold=True).alignment = Alignment(horizontal="left", vertical="center")
        sm.merge_cells(start_row=i, start_column=2, end_row=i, end_column=4)
        cell(sm, i, 2, v if v is not None else "-", f)
    r0 = len(rows) + 5
    title(sm, r0, "MARCH 1, 2027 PASS / FAIL", PURPLE, 4, size=14)
    header(sm, r0 + 1, ["TEST", "NEEDS", "NOW", "STATUS"])
    good_months = sum(1 for v in months.values() if v > 0)
    tests = [
        ("Sample", ">= 200 trades, >= 3 months", "%d trades, %d months" % (n, len(months)), n >= 200 and len(months) >= 3),
        ("Edge", "average > +0.30R", "%+.3fR" % mean if n else "-", n > 0 and mean > 0.30),
        ("Confidence", "95% low > 0", "%+.3fR" % lo if lo is not None else "-", lo is not None and lo > 0),
        ("Drawdown", "< 15R", "%.2fR" % dd, dd < 15),
        ("Consistency", ">= 2 of 3 months up", "%d of %d" % (good_months, len(months)),
         bool(months) and good_months * 3 >= 2 * len(months)),
    ]
    for i, (a, b, c, ok) in enumerate(tests, r0 + 2):
        for j, v in enumerate([a, b, c, "PASS" if ok else "NOT YET"], 1):
            cell(sm, i, j, v, fill=(LIGHT_GREEN if ok else LIGHT_GOLD) if j == 4 else None, bold=(j in (1, 4)))
    note = r0 + 2 + len(tests) + 1
    sm.merge_cells(start_row=note, start_column=1, end_row=note, end_column=4)
    c = sm.cell(row=note, column=1, value="Generated from journal/ after each close run. Don't edit this file: "
                "changes are overwritten. Paper results, not financial advice.")
    c.font = Font(italic=True, size=9, color="595959")
    c.alignment = Alignment(wrap_text=True)
    widths(sm, [42, 26, 22, 14])
    for sheet in wb.worksheets:
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(out)
    print("Wrote %s (%d trades, %d closed, %d v2 counted)" % (out, len(trades), len(closed), n))


if __name__ == "__main__":
    main()

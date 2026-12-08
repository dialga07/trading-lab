#!/usr/bin/env python3
"""Screen every breakout candidate in one pass (PLAYBOOK step A5).

    python3 scripts/screen_candidates.py --hits trader/watchlist.json [--hits trader/etf_hits.json] \
        --cash CASH [--cutoff 09:50] [--since HH:MM] [--now "YYYY-MM-DD HH:MM"] [--write]
Intraday runs (RULES step 4): --cutoff = this run's HH:50, --since = the previous run's cutoff.

For each hit, most traded first (dollar volume 9:30 to the cutoff), it applies the
v2 rules with the skills' own functions, so the result is exactly what running each
skill by hand gives:
  skip    swing-held symbol, same company as one taken today, up > 8% from the
          previous close, news (halt, offering, bankruptcy, restatement), a headline
          that looks like its own earnings (to verify), no breakout by the cutoff
  entry   trader-entry evaluate(): first 5-minute close above the 15-minute range
  plan    trader-exit compute(): stop at the range midpoint; 2R must still be
          reachable (entry check), but the order's take-profit sits at 10R: the
          trailing stop and the 15:47 close decide the exit (RULES 7b)
  size    trader-budget size_trade() + bracket_order(), cash shrinking as orders add up
It writes trader/orders.json (all GO orders, in rank order, for trader-risk and
ticket.py), trader/prices.json (the Yahoo last prices it sized at), and the skips
to journal/skips.csv. It never places an order: the per-order approval, the
fresh-price double check and the order itself stay in the playbook.
"""
import argparse, csv, datetime, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ROOT, config, load_module, path, rows, scanner

scan = scanner()
entry = load_module(".claude/skills/trader-entry/entry.py", "entry")
exitp = load_module(".claude/skills/trader-exit/exit.py", "exitp")
size = load_module(".claude/skills/trader-budget/size.py", "size")
pre = load_module("scripts/preflight_order.py", "preflight")
rb = load_module("scripts/risk_budget.py", "risk_budget")

HARD_NEWS = re.compile(r"\bhalt(?:s|ed)?\b|trading (?:pause|suspen)|\boffering\b|\bbankrupt|\brestat", re.I)
OWN_EARNINGS = re.compile(r"\b(reports?|posts?|beats?|miss(?:es)?|tops?)\b.*\b(results|earnings|EPS|revenue|quarter)\b|"
                          r"\b(Q[1-4]|first|second|third|fourth)[- ]quarter (?:results|earnings)\b|earnings (?:call|report|release)", re.I)
MAX_UP = 8.0
FAR_R = 10  # broker take-profit, far away: no fixed target (RULES 7b)


def hits_from(files):
    out = []
    for f in files:
        try:
            d = json.load(open(f))
        except (OSError, ValueError):
            continue
        for h in d.get("hits", d if isinstance(d, list) else []):
            s = (h.get("symbol") if isinstance(h, dict) else str(h)).upper()
            if s and s not in out:
                out.append(s)
    return out


def news_one(sym, hours=24):
    """[(title, tags)] for one ticker from trader-news, or raises."""
    state = path("trader", "state", "news-screen-%s.json" % sym)
    seed = path("trader", "state", "news-ciks.json")  # SEC ticker->CIK map, ~1 MB: download once, reuse
    if os.path.exists(seed):
        with open(seed) as src, open(state, "w") as dst:
            dst.write(src.read())
    cmd = [sys.executable, path(".claude", "skills", "trader-news", "news.py"), "--tickers", sym,
           "--hours", str(hours), "--all", "--json", "--no-moves", "--state", state]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=120, cwd=ROOT)
    try:
        if not os.path.exists(seed):
            ciks = json.load(open(state)).get("ciks")
            if ciks:
                tmp = seed + ".%s.tmp" % sym
                json.dump({"ciks": ciks}, open(tmp, "w"))
                os.replace(tmp, seed)
    except (OSError, ValueError):
        pass
    try:
        os.remove(state)
    except OSError:
        pass
    doc = json.loads(out.stdout or "{}")
    return [(it.get("title") or "", it.get("tags") or []) for it in doc.get("items", [])
            if sym in [str(it.get("ticker") or "").upper()] + [str(t).upper() for t in (it.get("touches") or [])]]


def news_for(symbols):
    """{SYM: [(title, tags)]}, 3 tickers at a time (each news.py paces its own SEC calls,
    3 together stay under SEC's 10 requests a second). A failure is reported, not fatal."""
    by, failed = {}, []
    def one(sym):
        try:
            return sym, news_one(sym), None
        except Exception as e:
            return sym, [], str(e)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for sym, items, err in pool.map(one, symbols):
            by[sym] = items
            if err:
                failed.append(sym)
    return by, failed


OFFLINE = None  # a folder of saved charts (SYM.json), for tests


def chart(sym):
    try:
        text = entry.read_text(entry.offline_file(OFFLINE, sym)) if OFFLINE else scan.yahoo_get(scan.chart_path(sym, "1d", "5m"))
        return sym, text, None
    except Exception as e:
        return sym, None, str(e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hits", action="append", required=True)
    ap.add_argument("--cash", type=float, required=True, help="paper account cash now (get_account_info)")
    ap.add_argument("--cutoff", default="09:50", help='latest breakout bar close, New York, or "auto": the latest scan time in config scan_times')
    ap.add_argument("--since", help="intraday runs: only breakouts whose first close came after this (the previous run's cutoff)")
    ap.add_argument("--now", help='New York time "YYYY-MM-DD HH:MM" (tests)')
    ap.add_argument("--offline", help="folder of saved 5-minute charts (tests)")
    ap.add_argument("--no-news", action="store_true", help="skip the news check (tests)")
    ap.add_argument("--market", choices=["bullish", "neutral", "bearish"], help="skip the SPY check (tests)")
    ap.add_argument("--risk-mult", type=float, help="fixed risk multiplier instead of the risk budget (tests)")
    ap.add_argument("--print-cut", action="store_true", help='print "CUT SINCE" for --cutoff/--since auto and exit')
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--json", action="store_true", help="print the GO plans as JSON only (live tests: no files written)")
    a = ap.parse_args()
    global OFFLINE
    OFFLINE = a.offline
    t0 = time.time()
    cfg = config()
    now_utc = entry.parse_now(a.now)
    today = entry.to_eastern(now_utc).date()
    times = sorted(cfg.get("scan_times") or ["09:50"])
    hm = entry.to_eastern(now_utc).strftime("%H:%M")
    if a.cutoff == "auto":  # the scheduled scan this run belongs to: the latest one at or before now
        past = [t for t in times if t <= hm]
        a.cutoff = past[-1] if past else times[0]
    if a.since == "auto":   # the scan before it (none for the first scan of the day)
        i = times.index(a.cutoff) if a.cutoff in times else 0
        a.since = times[i - 1] if i > 0 else None
    if a.print_cut:
        print(a.cutoff, a.since or "none")
        return 0
    cut = datetime.datetime.combine(today, datetime.time(*map(int, a.cutoff.split(":"))))
    # Risk budget (RULES "Risk budget"): one answer for this run, shared by paper and live.
    if a.risk_mult is not None:
        bud = {"mult": a.risk_mult, "risk_usd": round(500 * a.risk_mult, 2), "live_mult": min(1.0, a.risk_mult),
               "inv_mult": a.risk_mult, "inv_risk_usd": round(500 * a.risk_mult, 2), "inv_live_mult": min(1.0, a.risk_mult),
               "market": "fixed", "time": "fixed", "market_why": "fixed", "today": "fixed"}
    else:
        bud = rb.budget(cut, a.market)
    cfg = dict(cfg, max_loss_per_trade_usd=bud["risk_usd"])  # size every order to this run's budget

    syms = hits_from(a.hits)
    swing_held = {r["symbol"].upper() for r in (rows(path("journal", "swing.csv")) if os.path.exists(path("journal", "swing.csv")) else [])
                  if not (r.get("exit") or "").strip()}
    traded = [r for r in rows(path("journal", "trades.csv")) if r.get("date") == today.isoformat()]
    names = pre.company_names(path("trader", "universe.txt"))
    not_same = {frozenset(p) for p in (("FBNC", "FBP"), ("GHC", "GHM"), ("MRBK", "MRDN"), ("TTC", "TORO"), ("OWL", "OBDC"), ("IBCP", "INDB"))}

    with ThreadPoolExecutor(max_workers=8) as pool:
        charts = list(pool.map(chart, syms))
    cands, skips = [], []
    for sym, text, err in charts:
        if err:
            skips.append((sym, "chart didn't load: %s" % err)); continue
        series = scan.parse_chart(text, sym)
        done = scan.session_bars(series, today, cut)
        dv = sum(b["c"] * b["v"] for b in done)
        try:
            res = entry.evaluate(entry.parse_chart(text, sym), now_utc)
        except Exception as e:
            skips.append((sym, "entry check failed: %s" % e)); continue
        meta = series.get("meta") or {}
        upto = scan.session_bars(series, today, entry.to_eastern(now_utc).replace(tzinfo=None))
        last = upto[-1]["c"] if (OFFLINE and upto) else meta.get("regularMarketPrice")  # saved charts: price as of --now
        cands.append({"symbol": sym, "dv": dv, "res": res, "last": last,
                      "prev": meta.get("chartPreviousClose") or meta.get("previousClose")})
    cands.sort(key=lambda c: -c["dv"])

    # Pass 1, no network: the rules that need only the chart. Builds each plan.
    min_rr = float(cfg.get("min_reward_risk") or 1.5)
    viable = []
    for c in cands:
        sym, res = c["symbol"], c["res"]
        if sym in swing_held:
            skips.append((sym, "held by the S1 swing track (rule 13)")); continue
        if c["prev"] and c["last"] and (c["last"] / c["prev"] - 1) * 100 > MAX_UP:
            skips.append((sym, "up %.1f%% from the previous close (> %g%%)" % ((c["last"] / c["prev"] - 1) * 100, MAX_UP))); continue
        trig, rng = res.get("trigger") or {}, res.get("opening_range") or {}
        if res.get("status") != "triggered" or not trig.get("close_time") or trig["close_time"] > a.cutoff:
            skips.append((sym, "no breakout close by %s (%s)" % (a.cutoff, res.get("status")))); continue
        if a.since and trig["close_time"] <= a.since:
            skips.append((sym, "breakout at %s was screened by an earlier run" % trig["close_time"])); continue
        try:
            p = exitp.compute(trig["price"], "or_mid", None, "r", exitp.D("2"), rng["high"], rng["low"])
        except Exception as e:
            skips.append((sym, "plan refused: %s" % e)); continue
        stop, target, last = float(p["stop"]), float(p["target"]), c["last"]
        if last and not (stop < last < target and (target - last) / (last - stop) >= min_rr):
            skips.append((sym, "at %.2f the plan no longer works (stop %.2f, target %.2f, reward:risk under %.1f)" % (last, stop, target, min_rr))); continue
        # No fixed target (owner 2026-12-02): the 2R target above is only the entry check;
        # the broker take-profit sits at 10R so the trailing stop and the close decide the exit.
        far = float(exitp.compute(trig["price"], "or_mid", None, "r", exitp.D(str(FAR_R)), rng["high"], rng["low"])["target"])
        c["plan"] = {"symbol": sym, "side": "buy", "date": today.isoformat(), "setup": "orb" if a.cutoff <= "09:50" else "orb-late",
                     "entry": float(p["entry"]), "stop": stop, "target": far, "target_2r": target,
                     "entry_time": trig.get("time", ""), "flat_by": cfg.get("flat_by"),
                     "stop_label": p["stop_label"], "target_label": p["target_label"]}
        c["range"], c["trigger_price"] = rng, trig["price"]
        viable.append(c)

    # Pass 2, rank order: size with the cash left; news only for a candidate that gets an order.
    news, checked, failed_news, t1 = {}, 0, [], time.time()
    orders, taken, cash, plans = [], [], a.cash, {}
    for i, c in enumerate(viable):
        sym, plan, rng = c["symbol"], c["plan"], c["range"]
        same = [t for t in [r["symbol"].upper() for r in traded] + taken
                if t != sym and names.get(sym) and names.get(t) == names.get(sym) and t[:1] == sym[:1]
                and frozenset((t, sym)) not in not_same]
        if same:
            skips.append((sym, "same company as %s (one share class per company)" % same[0])); continue
        try:
            risk_s, mult_s, live_s = rb.for_symbol(bud, sym)   # inverse funds: flipped market weight
            s = size.size_trade(plan, dict(cfg, max_loss_per_trade_usd=risk_s), price=c["last"], cash=cash, today=today.isoformat())
        except Exception as e:
            skips.append((sym, "sizing refused: %s" % e)); continue
        o = size.bracket_order(s)
        if not o:
            skips.append((sym, (s.get("refusal") or "no order")[:140])); continue
        if not a.no_news and sym not in news:  # news only for a candidate that sizes to an order
            nxt = [sym] + [x["symbol"] for x in viable[i + 1:] if x["symbol"] not in news][:2]
            got, bad = news_for(nxt)
            news.update(got); failed_news += bad; checked += len(nxt)
        if sym in failed_news:
            skips.append((sym, "news check failed: can't rule out a halt or offering")); continue
        bad = [t for t, _ in news.get(sym, []) if HARD_NEWS.search(t)]
        if bad:
            skips.append((sym, "news: %s" % bad[0][:90])); continue
        earn = [t for t, tags in news.get(sym, []) if "earnings" in tags and OWN_EARNINGS.search(t)]
        if earn:
            skips.append((sym, "earnings headline (verify): %s" % earn[0][:80])); continue
        o["client_order_id"] = "tl-%s-%s-1" % (today.strftime("%Y%m%d"), sym)
        orders.append(o); taken.append(sym); cash -= s["cost"]; plans[sym] = {**plan, "or_high": rng["high"], "or_low": rng["low"], "qty": s["qty"], "trigger_price": c["trigger_price"],
                                                                         "risk_usd": round(s["qty"] * (plan["entry"] - plan["stop"]), 2), "risk_mult": mult_s,
                                                                         "live_mult": live_s, "inverse": sym.upper() in rb.INVERSE,
                                                                         "leveraged": sym.upper() in rb.INVERSE | rb.LEVERAGED_LONG}
        buffer = float(cfg.get("budget") or 0) * float(cfg.get("cash_buffer_pct") or 0) / 100
        if cash - buffer < float(cfg.get("min_order_usd") or 0) or len(orders) >= int(cfg.get("max_trades_per_day") or 20):
            break

    if a.json:
        print(json.dumps({"date": today.isoformat(), "cutoff": a.cutoff, "since": a.since, "risk": bud,
                          "plans": [plans[o["symbol"]] for o in orders], "skipped": len(skips)}, indent=1))
        return 0
    news_note = "news skipped" if a.no_news else "news on %d in %.0fs" % (checked, time.time() - t1)
    print("Screened %d candidates in %.0fs (%s): %d GO, %d skipped." % (len(syms), time.time() - t0, news_note, len(orders), len(skips)))
    print("Risk budget: $%.0f a trade (x%.2f) | %s | %s | %s" % (bud["risk_usd"], bud["mult"], bud["time"], bud["market_why"], bud["today"]))
    for i, o in enumerate(orders, 1):
        pl = plans[o["symbol"]]
        print("  GO %d  %-6s %4s sh  entry ~%.2f  stop %s  target %s  (range %.2f-%.2f)"
              % (i, o["symbol"], o["qty"], pl["entry"], o["stop_loss_stop_price"], o["take_profit_limit_price"], pl["or_low"], pl["or_high"]))
    for sym, why in skips[:40]:
        print("  skip %-6s %s" % (sym, why))
    if a.write:
        size.write_orders(path("trader", "orders.json"), orders, cfg, "scripts/screen_candidates.py %s" % today, now_utc)
        json.dump({"as_of": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "prices": {c["symbol"]: c["last"] for c in cands if c["last"] and c["symbol"] in taken}},
                  open(path("trader", "prices.json"), "w"), indent=1)
        json.dump({"date": today.isoformat(), "risk": bud, "plans": plans, "skips": skips}, open(path("trader", "screen.json"), "w"), indent=1)
        log = path("journal", "screens.csv")  # one line per run: what every scan saw and risked (shared by all runs)
        first = not os.path.exists(log)
        with open(log, "a", newline="") as fh:
            w = csv.writer(fh)
            if first:
                w.writerow(["date", "cut", "since", "market", "risk_mult", "risk_usd", "candidates", "go", "symbols"])
            w.writerow([today.isoformat(), a.cutoff, a.since or "", bud["market"], bud["mult"], bud["risk_usd"],
                        len(syms), len(orders), " ".join(o["symbol"] for o in orders)])
        sk = path("journal", "skips.csv")
        new = not os.path.exists(sk)
        with open(sk, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["date", "symbol", "reason"])
            for sym, why in skips:
                w.writerow([today.isoformat(), sym, why])
        print("Wrote trader/orders.json (%d orders), trader/prices.json, trader/screen.json, journal/skips.csv" % len(orders))
    return 0


if __name__ == "__main__":
    sys.exit(main())

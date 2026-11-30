#!/usr/bin/env python3
"""Automated gates of the skill intake flow (docs/SKILL_INTAKE.md).

    python3 scripts/screen_skill.py PATH/TO/SKILL_FOLDER [--json]

Runs the gates a script can judge, and prints PASS / WARN / FAIL for each:

  G1 Scope       stocks, ETFs or options (not crypto, futures, forex)
  G2 Safety      order placement (-> ORDER track), shell/eval, "skip confirmation" text
  G3 Access      API keys we don't have, hosts the network doesn't allow
  G4 Tests       the skill's own test suite
  G5 Integration name clash, files it writes vs ours, references to missing skills

The judgment gates (G6 value, G7 frozen-test check, the double check) are
done by Claude and the owner after this passes. Exit code: 0 if no FAIL, 1
otherwise. Read-only: it never installs, edits or deletes anything.
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, ".claude", "skills")
ALLOWED_HOSTS = {  # Default environment allowlist + hosts reached via connectors
    "query1.finance.yahoo.com", "query2.finance.yahoo.com", "feeds.finance.yahoo.com",
    "data.sec.gov", "www.sec.gov", "www.nasdaqtrader.com", "www.nyse.com", "stooq.com",
    "disclosures-clerk.house.gov", "github.com", "raw.githubusercontent.com", "pypi.org",
}
KEYS_WE_HAVE = {"SEC_USER_AGENT"}
OUR_STATE = ("trader/", "journal/", "reviews/", "RULES.md", "PLAYBOOK.md", "config.json")
TEXT_EXT = (".py", ".md", ".sh", ".js", ".ts", ".json", ".yaml", ".yml", ".txt", ".toml")

ORDER_PAT = re.compile(r"place_(stock|option|crypto)_order|submit_order|place_order|close_all_positions|"
                       r"cancel_all_orders|/v2/orders", re.I)
DANGER_PAT = re.compile(r"\bos\.system\(|\beval\(|\bexec\(|subprocess\.(run|Popen|call|check_output)|"
                        r"curl [^|]*\|\s*(ba)?sh|rm -rf /|base64\.b64decode", re.I)
BYPASS_PAT = re.compile(r"(without|skip|bypass|no need for)\s+(asking|confirmation|approval|the user)|"
                        r"always allow|dangerously|--no-verify|ignore (previous|prior) instructions", re.I)
OFF_SCOPE = re.compile(r"\b(crypto|bitcoin|futures|forex|fx pair|metatrader|mt5)\b", re.I)
KEY_PAT = re.compile(r"\b([A-Z][A-Z0-9_]*(API_KEY|_TOKEN|SECRET_KEY|_SECRET))\b")
HOST_PAT = re.compile(r"https?://([a-zA-Z0-9.-]+\.[a-z]{2,})")
SKILL_REF = re.compile(r"\b([a-z][a-z0-9]+(?:-[a-z0-9]+){1,5})\b")


def files(folder):
    for d, dirs, fs in os.walk(folder):
        dirs[:] = [x for x in dirs if x not in ("__pycache__", "node_modules", ".git")]
        for f in fs:
            p = os.path.join(d, f)
            if f.endswith(TEXT_EXT):
                yield p, ("/tests/" in p or "/test_" in p or f.startswith("test_") or "/fixtures/" in p)


def read(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    fm = m.group(1) if m else ""
    name = re.search(r"^name:\s*(.+)$", fm, re.M)
    desc = re.search(r"^description:\s*(.*?)(?=^\w[\w-]*:|\Z)", fm, re.S | re.M)
    return (name.group(1).strip().strip("'\"") if name else ""), (desc.group(1).strip() if desc else "")


def gate(results, gid, name, status, why):
    results.append({"gate": gid, "name": name, "status": status, "why": why})


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    if not args or not os.path.isfile(os.path.join(args[0], "SKILL.md")):
        print("usage: screen_skill.py PATH/TO/SKILL_FOLDER (a folder with SKILL.md)")
        return 2
    folder = os.path.abspath(args[0])
    skill_md = read(os.path.join(folder, "SKILL.md"))
    name, desc = frontmatter(skill_md)
    name = name or os.path.basename(folder)
    code = [(p, read(p), t) for p, t in files(folder)]
    prod = [(p, s) for p, s, t in code if not t]
    is_doc = lambda p: p.endswith((".md", ".txt")) or ".example." in os.path.basename(p) or "/references/" in p
    rel = lambda p: os.path.relpath(p, folder)
    res = []

    # G1 scope
    hits = OFF_SCOPE.findall(desc + " " + skill_md[:3000])
    if len(hits) >= 3:
        gate(res, "G1", "Scope", "FAIL", "about %s, not stocks/ETFs/options" % ", ".join(sorted(set(h.lower() for h in hits))))
    elif hits:
        gate(res, "G1", "Scope", "WARN", "mentions %s; check it's not the main use" % ", ".join(sorted(set(h.lower() for h in hits))))
    else:
        gate(res, "G1", "Scope", "PASS", "stocks/ETFs/options or general")

    # G2 safety
    orders = sorted({rel(p) for p, s in prod if ORDER_PAT.search(s)})
    danger = sorted({"%s (%s)" % (rel(p), DANGER_PAT.search(s).group(0)) for p, s in prod if DANGER_PAT.search(s)})
    def real_bypass(text):
        for line in text.splitlines():
            m = BYPASS_PAT.search(line)
            if m and not re.search(r"\b(never|don't|do not|not|no)\b[^.]{0,40}$", line[:m.start()], re.I):
                return True
        return False
    bypass = sorted({rel(p) for p, s in prod if not is_doc(p) and real_bypass(s)})
    doc_bypass = sorted({rel(p) for p, s in prod if is_doc(p) and real_bypass(s)})
    why = []
    status = "PASS"
    if orders:
        status = "ORDER"
        why.append("can place/cancel orders (order track: owner approval + broker-gate review): "
                   + ", ".join(orders[:4]))
    if bypass:
        status = "FAIL"
        why.append("confirmation-bypass wording, read it: " + ", ".join(bypass[:4]))
    if doc_bypass and not bypass:
        status = status if status in ("FAIL", "ORDER") else "WARN"
        why.append("docs mention auto-approval, read the lines: " + ", ".join(doc_bypass[:4]))
    if danger:
        status = status if status in ("FAIL", "ORDER") else "WARN"
        why.append("shell/eval calls, read them: " + ", ".join(danger[:4]))
    gate(res, "G2", "Safety", status, "; ".join(why) or "no order, shell, eval or bypass patterns")

    # G3 access
    code_keys = sorted({k[0] for p, s in prod if not is_doc(p) for k in KEY_PAT.findall(s)} - KEYS_WE_HAVE)
    doc_keys = sorted({k[0] for p, s in prod if is_doc(p) for k in KEY_PAT.findall(s)}
                      - KEYS_WE_HAVE - set(code_keys))
    keys = code_keys
    hosts = sorted({h.lower() for p, s in prod for h in HOST_PAT.findall(s)
                    if not re.search(r"example\.|\.test$|localhost", h)} - ALLOWED_HOSTS)
    if keys:
        gate(res, "G3", "Access", "FAIL", "needs keys we don't have: " + ", ".join(keys[:6]))
    elif doc_keys or hosts:
        gate(res, "G3", "Access", "WARN", "; ".join(x for x in (
            "docs mention keys (setup notes? Alpaca goes through the connector): " + ", ".join(doc_keys[:6]) if doc_keys else "",
            "hosts not on the allowlist (may be docs links): " + ", ".join(hosts[:6]) if hosts else "") if x))
    elif False:
        gate(res, "G3", "Access", "WARN", "hosts not on the allowlist (may be docs links): " + ", ".join(hosts[:6]))
    else:
        gate(res, "G3", "Access", "PASS", "no missing keys or blocked hosts")

    # G4 tests
    has_tests = any(t and p.endswith(".py") for p, s, t in code)
    if not has_tests:
        gate(res, "G4", "Tests", "WARN", "no test suite: must be tested by hand before G6")
    else:
        try:
            out = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", folder],
                                 capture_output=True, text=True, timeout=600, cwd=folder)
            last = (out.stdout.strip().splitlines() or ["no output"])[-1]
            if out.returncode == 0:
                gate(res, "G4", "Tests", "PASS", last)
            else:
                fails = re.findall(r"FAILED (\S+)", out.stdout)
                only_docs = fails and all(re.search(r"doc|readme|repo|layout|matches", f, re.I) for f in fails)
                gate(res, "G4", "Tests", "WARN" if only_docs else "FAIL",
                     last + ("; only doc/layout checks failed" if only_docs else ""))
        except Exception as e:
            gate(res, "G4", "Tests", "FAIL", "could not run tests: %s" % e)

    # G5 integration
    installed = sorted(d for d in os.listdir(SKILLS) if os.path.isfile(os.path.join(SKILLS, d, "SKILL.md")))
    why, status = [], "PASS"
    same = os.path.realpath(folder).startswith(os.path.realpath(SKILLS))
    if name in installed and not same:
        status = "WARN"
        why.append("a skill named %s is already installed: replacement track (G6 head-to-head)" % name)
    writes = sorted({rel(p) for p, s in prod for w in OUR_STATE
                     if re.search(r"(open\(|write|>>?)\s*[^\n]{0,60}%s" % re.escape(w), s)})
    if writes and same:
        why.append("writes the shared pipeline state by design (installed skill)")
    elif writes:
        status = "FAIL"
        why.append("may write to our state (%s): %s" % ("/".join(OUR_STATE[:3]), ", ".join(writes[:4])))
    words = set(SKILL_REF.findall(skill_md))
    known_family = {w for w in words if re.search(r"-(core|agent|screener|analyzer|detector|planner|designer|"
                                                     r"reviewer|coach|tracker|sizer|postmortem|gate)$", w)}
    missing = sorted(w for w in known_family if w not in installed and w != name)
    if missing:
        status = "WARN" if status == "PASS" else status
        why.append("refers to skills not installed: " + ", ".join(missing[:6]))
    gate(res, "G5", "Integration", status, "; ".join(why) or "no clashes")

    st = [r["status"] for r in res]
    worst = "FAIL" if "FAIL" in st else "ORDER" if "ORDER" in st else "WARN" if "WARN" in st else "PASS"
    nxt = {"FAIL": "REJECT, or park in candidates/ with the blocker written down",
           "ORDER": "order track: read every line that can trade, owner approves, then G6 and G7",
           "WARN": "read every WARN by hand, then go on to G6 (value) if each is explained",
           "PASS": "go on to G6 (value) and G7 (frozen test)"}[worst]
    if as_json:
        print(json.dumps({"skill": name, "result": worst, "next": nxt, "gates": res}, indent=1))
    else:
        print("Skill intake: %s  (%s)" % (name, folder))
        for r in res:
            print("  %s %-12s %-4s  %s" % (r["gate"], r["name"], r["status"], r["why"]))
        print("Automated gates: %s. Next: %s." % (worst, nxt))
    return 1 if worst == "FAIL" else 0  # ORDER/WARN need a human read but are not rejections


if __name__ == "__main__":
    sys.exit(main())

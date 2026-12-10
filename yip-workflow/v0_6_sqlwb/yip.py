#!/usr/bin/env python
"""YIP - Yield Improvement Project routine tool (v0.3, stdlib only).

Commands:
  init                         Create project skeleton in current folder
  new  <ID> <product> <bin>    New investigation, e.g. new INV-001 B10X3 TLCREAD
  log  "<text>" [--inv ID]     Append a note to today's journal
  gate <ID> <G#> <status>      Update gate status (todo/doing/done/blocked)
  decide <ID> <decision> "<rationale>"
                               Engineer decision: related/unrelated/confounded/needs_doe/inconclusive/keep
  file <path> <ID> [kind]      Copy a file into investigation (kind: data/evidence/chat/doc)
  wlbi <export.csv>            Import WLBI loss export -> last-30-day Pareto -> Kanban cards
  check                        Routine check: open gates, missing review, stale items
  dash                         Build dashboard.html and open it
"""
import sys, os, json, shutil, datetime, html, webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
INV = os.path.join(ROOT, "01_investigations")
JOUR = os.path.join(ROOT, "05_journal")
DEC_LOG = os.path.join(ROOT, "00_backbone", "decision_log.jsonl")
GATES = ["G0 Inventory", "G1 Detect", "G2 Collect", "G3 Correlate",
         "G4 Investigate", "G5 Decide", "G6 Persist", "G7 Act"]
DECISIONS = {"related", "unrelated", "confounded", "needs_doe", "inconclusive", "keep"}
STATUS = {"todo", "doing", "done", "blocked"}
DIRS = ["00_backbone", "01_investigations", "02_skills", "03_knowledge",
        "04_data_sources", "05_journal", "06_kanban", "90_inbox", "99_archive"]

def now(): return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
def today(): return datetime.date.today().isoformat()
def jload(p, d=None):
    if not os.path.exists(p): return d
    with open(p, encoding="utf-8") as f: return json.load(f)
def jsave(p, o):
    with open(p, "w", encoding="utf-8") as f: json.dump(o, f, indent=2, ensure_ascii=False)
def inv_dir(i):
    d = os.path.join(INV, i)
    if not os.path.isdir(d): sys.exit(f"[ERR] investigation not found: {i}")
    return d

def cmd_init():
    for d in DIRS: os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    if not os.path.exists(DEC_LOG): open(DEC_LOG, "w").close()
    print("[OK] skeleton ready:", ROOT)

def cmd_new(i, product, bin_):
    d = os.path.join(INV, i)
    if os.path.exists(d): sys.exit(f"[ERR] already exists: {i}")
    for s in ["data", "evidence", "chat", "doc"]: os.makedirs(os.path.join(d, s))
    jsave(os.path.join(d, "manifest.json"), {
        "id": i, "product": product, "target_bin": bin_, "created": now(),
        "owner": "Chan Park", "category": "TBD (test_sequence / nand_array / process)",
        "scope": {"lots": [], "wafers": [], "date_range": "", "population": "fail vs pass die, same wafers"},
        "baseline": {"loss_pct": None, "source": "Spotfire/YIELDOS pareto", "snapshot": ""},
        "gates": {g: "todo" for g in GATES}, "next_action": "Fill scope + get pareto export (G1)"})
    jsave(os.path.join(d, "review.json"), {
        "id": i, "statistical_status": "pending", "engineer_decision": "pending",
        "verification_status": "unverified", "rationale": "", "next_action": "", "history": []})
    with open(os.path.join(d, "notes.md"), "w", encoding="utf-8") as f:
        f.write(f"# {i}  {product} / {bin_}\n\n## Hypotheses\n- \n\n## Evidence summary\n- \n\n## Open questions\n- \n")
    print(f"[OK] created {i}. Edit manifest.json scope, then: yip gate {i} G1 doing")

def cmd_log(text, inv=None):
    os.makedirs(JOUR, exist_ok=True)
    p = os.path.join(JOUR, today() + ".md")
    new = not os.path.exists(p)
    with open(p, "a", encoding="utf-8") as f:
        if new: f.write(f"# Journal {today()}\n\n")
        tag = f"[{inv}] " if inv else ""
        f.write(f"- {datetime.datetime.now():%H:%M} {tag}{text}\n")
    print("[OK] logged ->", p)

def cmd_gate(i, g, st):
    st = st.lower()
    if st not in STATUS: sys.exit(f"[ERR] status must be one of {sorted(STATUS)}")
    d = inv_dir(i); m = jload(os.path.join(d, "manifest.json"))
    key = next((k for k in m["gates"] if k.split()[0].upper() == g.upper()), None)
    if not key: sys.exit(f"[ERR] gate not found: {g}")
    if g.upper() in ("G6", "G7") and st in ("doing", "done"):
        r = jload(os.path.join(d, "review.json"))
        if r["engineer_decision"] == "pending":
            sys.exit("[BLOCK] G5 engineer decision required first: yip decide ...")
    m["gates"][key] = st; jsave(os.path.join(d, "manifest.json"), m)
    cmd_log(f"gate {key} -> {st}", i)

def cmd_decide(i, dec, why):
    dec = dec.lower()
    if dec not in DECISIONS: sys.exit(f"[ERR] decision must be one of {sorted(DECISIONS)}")
    d = inv_dir(i); rp = os.path.join(d, "review.json"); r = jload(rp)
    entry = {"time": now(), "decision": dec, "rationale": why, "reviewer": "Chan Park"}
    r["history"].append(entry); r["engineer_decision"] = dec; r["rationale"] = why
    jsave(rp, r)
    with open(DEC_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"inv": i, **entry}, ensure_ascii=False) + "\n")
    m = jload(os.path.join(d, "manifest.json")); m["gates"]["G5 Decide"] = "done"
    jsave(os.path.join(d, "manifest.json"), m)
    cmd_log(f"DECISION {dec}: {why}", i)

def cmd_file(path, i, kind="doc"):
    d = inv_dir(i)
    if kind not in ("data", "evidence", "chat", "doc"): sys.exit("[ERR] kind: data/evidence/chat/doc")
    base = os.path.basename(path); stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    dst = os.path.join(d, kind, f"{stamp}_{base}")
    shutil.copy2(path, dst); cmd_log(f"filed {kind}: {base}", i); print("[OK] ->", dst)

def load_all():
    out = []
    if not os.path.isdir(INV): return out
    for i in sorted(os.listdir(INV)):
        d = os.path.join(INV, i)
        m = jload(os.path.join(d, "manifest.json")); r = jload(os.path.join(d, "review.json"))
        if m: out.append((i, d, m, r or {}))
    return out

def cmd_check():
    items = load_all(); issues = 0
    print(f"== YIP routine check {now()} ==")
    if not os.path.exists(os.path.join(JOUR, today() + ".md")):
        print("! no journal today -> yip log \"...\""); issues += 1
    inbox = os.path.join(ROOT, "90_inbox")
    n = len(os.listdir(inbox)) if os.path.isdir(inbox) else 0
    if n: print(f"! 90_inbox has {n} file(s) -> yip file <path> <INV> chat"); issues += 1
    bp = os.path.join(ROOT, "06_kanban", "board.json")
    if os.path.exists(bp):
        b = jload(bp, {}); imps = b.get("imports", [])
        if not imps: print("! no WLBI import yet -> export Spotfire CSV, yip wlbi <file>"); issues += 1
        else:
            last = datetime.datetime.strptime(imps[-1]["time"], "%Y-%m-%d %H:%M")
            if (datetime.datetime.now() - last).days >= 7:
                print(f"! WLBI data is {(datetime.datetime.now()-last).days}d old -> refresh Spotfire export"); issues += 1
        bl = [c for c in b.get("cards", []) if c["column"] == "Backlog"]
        if bl: print(f"- Kanban backlog: {len(bl)} card(s) >= threshold not yet triaged")
    for i, d, m, r in items:
        g = m["gates"]; cur = next((k for k in GATES if g.get(k) != "done"), None)
        age = (datetime.datetime.now() - datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(d, "manifest.json")))).days
        flag = []
        if g.get("G3 Correlate") == "done" and r.get("engineer_decision") == "pending": flag.append("needs G5 decision")
        if age >= 7: flag.append(f"stale {age}d")
        if any(v == "blocked" for v in g.values()): flag.append("BLOCKED")
        issues += len(flag)
        print(f"- {i} [{m['product']}/{m['target_bin']}] current={cur}  next={m.get('next_action','')}" + (f"  !! {', '.join(flag)}" if flag else ""))
    print("OK" if issues == 0 else f"{issues} item(s) need attention")

def cmd_dash():
    items = load_all(); e = html.escape
    color = {"done": "#0E7C86", "doing": "#F2A33A", "blocked": "#C0392B", "todo": "#CBD5E1"}
    rows = ""
    for i, d, m, r in items:
        cells = "".join(f'<td title="{e(k)}: {v}" style="background:{color.get(v,"#ddd")}"></td>' for k, v in m["gates"].items())
        rows += (f"<tr><td><b>{e(i)}</b></td><td>{e(m['product'])}</td><td>{e(m['target_bin'])}</td>{cells}"
                 f"<td>{e(str(r.get('engineer_decision','')))}</td><td>{e(m.get('next_action',''))}</td></tr>")
    decs = []
    if os.path.exists(DEC_LOG):
        decs = [json.loads(x) for x in open(DEC_LOG, encoding="utf-8") if x.strip()][-10:][::-1]
    dec_html = "".join(f"<li>{e(x['time'])} <b>{e(x['inv'])}</b> {e(x['decision'])} - {e(x['rationale'])}</li>" for x in decs) or "<li>none</li>"
    jp = os.path.join(JOUR, today() + ".md")
    jtxt = e(open(jp, encoding="utf-8").read()) if os.path.exists(jp) else "(no journal today)"
    head = "".join(f"<th>{g.split()[0]}</th>" for g in GATES)
    out = f"""<!doctype html><meta charset="utf-8"><title>YIP Dashboard</title>
<style>body{{font-family:Segoe UI,Calibri,sans-serif;margin:24px;color:#1F2933}}h1{{color:#0B1F3A}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #E2E8F0;padding:6px 8px;font-size:13px}}
th{{background:#0B1F3A;color:#fff}}td[title]{{width:28px}}pre{{background:#EEF3F7;padding:12px}}</style>
<h1>WLBI Yield Improvement - Dashboard</h1><p>Updated {now()}</p>
<h2>Investigations</h2><table><tr><th>ID</th><th>Product</th><th>Bin</th>{head}<th>Decision</th><th>Next action</th></tr>{rows or '<tr><td colspan=13>none</td></tr>'}</table>
<h2>Recent decisions</h2><ul>{dec_html}</ul><h2>Today</h2><pre>{jtxt}</pre>"""
    p = os.path.join(ROOT, "dashboard.html")
    with open(p, "w", encoding="utf-8") as f: f.write(out)
    print("[OK] dashboard ->", p)
    if "--no-open" not in sys.argv: webbrowser.open("file:///" + p.replace("\\", "/"))

def main(a):
    if not a: print(__doc__); return
    c = a[0]
    try:
        if c == "init": cmd_init()
        elif c == "new": cmd_new(a[1], a[2], a[3])
        elif c == "log":
            inv = a[a.index("--inv") + 1] if "--inv" in a else None
            cmd_log(a[1], inv)
        elif c == "gate": cmd_gate(a[1], a[2], a[3])
        elif c == "decide": cmd_decide(a[1], a[2], a[3])
        elif c == "file": cmd_file(a[1], a[2], a[3] if len(a) > 3 else "doc")
        elif c == "wlbi":
            import yip_kanban; yip_kanban.import_file(a[1])
        elif c == "check": cmd_check()
        elif c == "dash": cmd_dash()
        else: print(__doc__)
    except IndexError:
        print("[ERR] missing argument\n" + __doc__)
    except ValueError as e:
        print("[ERR]", e)

if __name__ == "__main__": main(sys.argv[1:])

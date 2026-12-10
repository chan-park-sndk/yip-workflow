#!/usr/bin/env python
"""YIP Control App v0.6 - local browser UI on top of yip.py + yip_kanban.py (stdlib only).
Run: start_app.cmd -> http://127.0.0.1:8765  (Ctrl+C in the window to stop). Listens on this PC only.
"""
import os, sys, json, io, contextlib, datetime, webbrowser, threading, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import yip, yip_kanban as kb, yip_sqlwb as sqlwb

PORT = 8765
ROOT = yip.ROOT
INBOX = os.path.join(ROOT, "90_inbox")
EXPORTS = os.path.join(ROOT, "04_data_sources", "spotfire_exports")

def run(fn, *a):
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): fn(*a)
        return {"ok": True, "msg": buf.getvalue().strip()}
    except SystemExit as e:
        return {"ok": False, "msg": (buf.getvalue() + str(e)).strip()}
    except Exception as e:
        return {"ok": False, "msg": f"{type(e).__name__}: {e}"}

def safe_name(n):
    n = os.path.basename(n or "").strip()
    return "".join(c for c in n if c not in '<>:"/\\|?*') or "upload.bin"

def list_files(d):
    out = []
    for kind in ("data", "evidence", "chat", "doc"):
        p = os.path.join(d, kind)
        if os.path.isdir(p):
            for f in sorted(os.listdir(p)):
                out.append({"kind": kind, "name": f, "size": os.path.getsize(os.path.join(p, f))})
    return out

def state():
    invs = []
    for i, d, m, r in yip.load_all():
        np_ = os.path.join(d, "notes.md")
        invs.append({"id": i, "manifest": m, "review": r, "files": list_files(d),
                     "notes": open(np_, encoding="utf-8").read() if os.path.exists(np_) else ""})
    decs = [json.loads(x) for x in open(yip.DEC_LOG, encoding="utf-8") if x.strip()][::-1] if os.path.exists(yip.DEC_LOG) else []
    jf = sorted(os.listdir(yip.JOUR), reverse=True) if os.path.isdir(yip.JOUR) else []
    return {"invs": invs, "decisions": decs,
            "journal": {f: open(os.path.join(yip.JOUR, f), encoding="utf-8").read() for f in jf[:14]},
            "inbox": sorted(os.listdir(INBOX)) if os.path.isdir(INBOX) else [],
            "check": run(yip.cmd_check)["msg"], "gates": yip.GATES, "decision_types": sorted(yip.DECISIONS),
            "root": ROOT, "now": yip.now(),
            "board": kb.board(), "kcols": kb.COLUMNS, "kcfg": kb.cfg(), "pareto": kb.latest_pareto()}

def save_manifest_fields(i, fields):
    d = yip.inv_dir(i); p = os.path.join(d, "manifest.json"); m = yip.jload(p)
    for k in ("next_action", "category"):
        if k in fields: m[k] = fields[k]
    if "loss_pct" in fields:
        v = fields["loss_pct"]; m["baseline"]["loss_pct"] = float(v) if str(v).strip() else None
    if "scope_text" in fields: m["scope"]["date_range"] = fields["scope_text"]
    yip.jsave(p, m); yip.cmd_log("manifest updated: " + ", ".join(fields.keys()), i)

def save_notes(i, text):
    with open(os.path.join(yip.inv_dir(i), "notes.md"), "w", encoding="utf-8") as f: f.write(text)
    yip.cmd_log("notes.md updated", i)

def file_from_inbox(name, i, kind):
    src = os.path.join(INBOX, safe_name(name))
    if not os.path.exists(src): sys.exit(f"[ERR] not in inbox: {name}")
    yip.cmd_file(src, i, kind)
    arch = os.path.join(ROOT, "99_archive", "inbox_filed"); os.makedirs(arch, exist_ok=True)
    os.replace(src, os.path.join(arch, datetime.datetime.now().strftime("%Y%m%d_%H%M%S_") + safe_name(name)))

def reimport_latest():
    fs = sorted(os.listdir(EXPORTS)) if os.path.isdir(EXPORTS) else []
    if not fs: sys.exit("[ERR] no saved Spotfire export yet")
    kb.import_file(os.path.join(EXPORTS, fs[-1]))

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def jsend(self, o): self.send(200, json.dumps(o, ensure_ascii=False))
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        if u.path == "/":
            return self.send(200, open(os.path.join(ROOT, "yip_app.html"), encoding="utf-8").read(), "text/html; charset=utf-8")
        if u.path == "/api/state": return self.jsend(state())
        if u.path == "/favicon.ico": return self.send(204, b"", "image/x-icon")
        if u.path == "/api/open":
            rel = urllib.parse.parse_qs(u.query).get("p", [""])[0]
            full = os.path.normpath(os.path.join(ROOT, rel))
            if not full.startswith(os.path.normpath(ROOT)) or not os.path.exists(full):
                return self.jsend({"ok": False, "msg": "path not allowed"})
            try: os.startfile(full); return self.jsend({"ok": True, "msg": "opened " + rel})
            except AttributeError: return self.jsend({"ok": False, "msg": "open supported on Windows only"})
        if u.path.startswith("/api/sqlwb/"):
            if not self.local_ok(): return self.send(403, "forbidden", "text/plain")
            try: return self.jsend(sqlwb.handle_get(u.path, urllib.parse.parse_qs(u.query)))
            except (ValueError, OSError) as e: return self.jsend({"ok": False, "msg": "[ERR] " + str(e)})
        self.send(404, "not found", "text/plain")
    def local_ok(self):  # DNS-rebinding guard: Host must be this local server
        return self.headers.get("Host", "") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")
    def do_POST(self):
        u = urllib.parse.urlparse(self.path); raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if u.path.startswith("/api/sqlwb/"):  # runs local programs -> CSRF guard: custom header forces a CORS preflight, which this server never grants
            if not self.local_ok() or self.headers.get("X-YIP") != "1": return self.send(403, "forbidden", "text/plain")
            try: bb = json.loads(raw or b"{}")
            except Exception: return self.jsend({"ok": False, "msg": "bad json"})
            return self.jsend(sqlwb.handle_post(u.path, bb))
        if u.path in ("/api/upload", "/api/wlbi_upload"):
            name = safe_name(urllib.parse.unquote(self.headers.get("X-Filename", "")))
            if u.path == "/api/upload":
                os.makedirs(INBOX, exist_ok=True)
                with open(os.path.join(INBOX, name), "wb") as f: f.write(raw)
                return self.jsend({"ok": True, "msg": f"[OK] saved to 90_inbox: {name}"})
            os.makedirs(EXPORTS, exist_ok=True)
            dst = os.path.join(EXPORTS, f"{datetime.datetime.now():%Y%m%d_%H%M%S}_{name}")
            with open(dst, "wb") as f: f.write(raw)
            return self.jsend(run(kb.import_file, dst))
        try: b = json.loads(raw or b"{}")
        except Exception: return self.jsend({"ok": False, "msg": "bad json"})
        g = lambda k: str(b.get(k, "")).strip()
        need_id = {"/api/new", "/api/gate", "/api/decide", "/api/notes", "/api/manifest", "/api/file"}
        if u.path in need_id and not g("id"): return self.jsend({"ok": False, "msg": "[ERR] investigation id required"})
        if u.path == "/api/log" and not g("text"): return self.jsend({"ok": False, "msg": "[ERR] text required"})
        routes = {
            "/api/new":      lambda: run(yip.cmd_new, g("id"), g("product"), g("bin")),
            "/api/gate":     lambda: run(yip.cmd_gate, g("id"), g("gate"), g("status")),
            "/api/decide":   lambda: run(yip.cmd_decide, g("id"), g("decision"), g("rationale")),
            "/api/log":      lambda: run(yip.cmd_log, g("text"), g("id") or None),
            "/api/notes":    lambda: run(save_notes, g("id"), b.get("text", "")),
            "/api/manifest": lambda: run(save_manifest_fields, g("id"), b.get("fields", {})),
            "/api/file":     lambda: run(file_from_inbox, g("name"), g("id"), g("kind") or "doc"),
            "/api/k_move":   lambda: run(kb.move, g("card"), g("column")),
            "/api/k_edit":   lambda: run(kb.edit, g("card"), b.get("fields", {})),
            "/api/k_promote":lambda: run(kb.promote, g("card"), g("id")),
            "/api/k_cfg":    lambda: run(kb.save_cfg, b.get("fields", {})),
            "/api/k_reimport": lambda: run(reimport_latest),
        }
        if u.path in routes: return self.jsend(routes[u.path]())
        self.send(404, "not found", "text/plain")

def main():
    run(yip.cmd_init); kb._init()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H); url = f"http://127.0.0.1:{PORT}"
    print(f"YIP Control App v0.6 running: {url}\nKeep this window open. Press Ctrl+C to stop.")
    if "--no-browser" not in sys.argv: threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: print("stopped")

if __name__ == "__main__": main()

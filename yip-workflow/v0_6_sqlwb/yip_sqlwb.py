"""YIP SQL Workbench bridge (v0.6, stdlib only).

Lets the YIP app (1) open SQL Workbench/J with the WLBI profile and (2) run a reviewed .sql file in batch mode,
then report log + exported files. Nothing here stores or reads a password: the connection lives in the
SQL Workbench profile (e.g. WLBI). Only read-only SQL (select / with / WbExport / explain / temp tables) is allowed.

Command lines (no shell, list args):
  GUI  : java -jar sqlworkbench.jar -profile=<P>
  Batch: java -Xmx512m -cp sqlworkbench.jar;ext/* workbench.console.SQLConsole -profile=<P> -script=<file> <extra_args>
         (same class that the official sqlwbconsole.cmd starts)
"""
import os, re, sys, json, glob, shutil, subprocess, threading, time, datetime, uuid
import yip

ROOT = yip.ROOT
KDIR = os.path.join(ROOT, "06_kanban")
CFGP = os.path.join(KDIR, "sqlwb_config.json")
RUNS = os.path.join(KDIR, "sqlwb_runs")
DEFAULT = {"sqlwb_dir": "", "java": "", "profile": "WLBI", "timeout_min": 30,
           "extra_args": ["-abortOnError=true", "-displayResult=true"]}
PROFILE_RX = re.compile(r"^[A-Za-z0-9_.\-]{1,40}$")
EXTRA_RX = re.compile(r"^-[A-Za-z]+(=[A-Za-z0-9_.\-]+)?$")
MAX_SQL = 200_000
JOBS, _LOCK = {}, threading.Lock()
IS_WIN = os.name == "nt"

# ------------------------------------------------------------------ config
def cfg():
    c = dict(DEFAULT); c.update(yip.jload(CFGP, {})); return c

def save_cfg(f):
    c = cfg()
    if "profile" in f:
        p = str(f["profile"]).strip()
        if not PROFILE_RX.match(p): raise ValueError("profile: letters, digits, _ . - only (max 40)")
        c["profile"] = p
    for k in ("sqlwb_dir", "java"):
        if k in f:
            v = str(f[k]).strip().strip('"')
            if v and not os.path.exists(v): raise ValueError(f"{k}: path not found: {v}")
            c[k] = v
    if "timeout_min" in f:
        t = int(f["timeout_min"])
        if not 1 <= t <= 240: raise ValueError("timeout_min must be 1..240")
        c["timeout_min"] = t
    if "extra_args" in f:
        ex = f["extra_args"] if isinstance(f["extra_args"], list) else str(f["extra_args"]).split()
        for a in ex:
            if not EXTRA_RX.match(a): raise ValueError(f"extra arg not allowed: {a!r}")
        c["extra_args"] = ex
    os.makedirs(KDIR, exist_ok=True); yip.jsave(CFGP, c); return c

# ------------------------------------------------------------------ locate tool
def _cands():
    h = os.path.expanduser("~"); out = []
    for k in ("SQLWB_HOME", "WORKBENCH_HOME"):
        if os.environ.get(k): out.append(os.environ[k])
    bases = [os.path.join(h, d) for d in ("Downloads", "Documents", "Desktop", "Tools", "")] + \
            [r"C:\SQLWBJ", r"C:\SQLWorkbench", r"C:\SQLWB", r"C:\Tools", "C:\\", r"D:\SQLWBJ", r"D:\Tools", r"C:\Program Files", r"C:\Program Files (x86)", os.path.dirname(ROOT)]
    for b in bases:
        if not os.path.isdir(b): continue
        out.append(b)
        try:
            for n in os.listdir(b):
                if re.search(r"workbench|sqlwb", n, re.I) and os.path.isdir(os.path.join(b, n)): out.append(os.path.join(b, n))
        except OSError: pass
    return out

def find_dir(c=None):
    c = c or cfg()
    for d in ([c["sqlwb_dir"]] if c["sqlwb_dir"] else []) + _cands():
        if d and os.path.isfile(os.path.join(d, "sqlworkbench.jar")): return d
    return ""

def find_java(c=None):
    c = c or cfg()
    if c["java"] and os.path.isfile(c["java"]): return c["java"]
    nm = "java.exe" if IS_WIN else "java"
    for root in (os.environ.get("WORKBENCH_JDK"), os.environ.get("JAVA_HOME")):
        if root and os.path.isfile(os.path.join(root, "bin", nm)): return os.path.join(root, "bin", nm)
    return shutil.which("java") or ""

def searched():
    seen = []
    for d in _cands():
        if d not in seen: seen.append(d)
    return seen[:25]

def tool_state():
    c = cfg(); d = find_dir(c); j = find_java(c)
    return {"cfg": c, "dir": d, "jar": bool(d), "java": j, "ready": bool(d and j), "searched": [] if d else searched()}

def gui_cmd(c, d, j):
    if IS_WIN and j.lower().endswith("java.exe"):
        w = j[:-8] + "javaw.exe"
        if os.path.isfile(w): j = w
    return [j, "-jar", os.path.join(d, "sqlworkbench.jar"), f"-profile={c['profile']}"]

def batch_cmd(c, d, j, sql):
    cp = os.pathsep.join([os.path.join(d, "sqlworkbench.jar"), os.path.join(d, "ext", "*")])
    return [j, "-Xmx512m", "-cp", cp, "workbench.console.SQLConsole", f"-profile={c['profile']}", f"-script={sql}"] + list(c["extra_args"])

# ------------------------------------------------------------------ files + lint
def _rel(p): return os.path.relpath(p, ROOT).replace("\\", "/")
def _abs(rel):
    full = os.path.normpath(os.path.join(ROOT, rel))
    if not full.startswith(os.path.normpath(ROOT) + os.sep) or not full.lower().endswith(".sql") or not os.path.isfile(full):
        raise ValueError("sql file not allowed / not found: " + str(rel))
    return full

def list_sql():
    pats = ["01_investigations/*/sql/*.sql", "06_kanban/sql/*.sql", "06_kanban/die_extract/**/*.sql", "90_inbox/*.sql"]
    seen, out = set(), []
    for p in pats:
        for f in glob.glob(os.path.join(ROOT, p), recursive=True):
            if f in seen or re.search(r"['\"`<>]", os.path.basename(f)): continue  # keep file names safe for the UI
            seen.add(f); st = os.stat(f)
            out.append({"rel": _rel(f), "size": st.st_size, "mtime": datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")})
    return sorted(out, key=lambda x: x["mtime"], reverse=True)

def _strip(sql):
    s = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", " ", s)

def _statements(sql):
    out = []
    for part in _strip(sql).split(";"):
        t = " ".join(part.split())
        if t: out.append(t)
    return out

ALLOWED = ("select", "with", "explain", "show", "wbexport", "wbvardef", "wbfeedback")
FILE_RX = re.compile(r"-file\s*=\s*(\"[^\"]+\"|'[^']+'|[^\s;]+)", re.I)

def export_paths(sql, cwd):
    """absolute paths of all WbExport -file targets (for reporting + safety)."""
    out = []
    for st in _statements(sql):
        if st.lower().startswith("wbexport"):
            m = FILE_RX.search(st)
            if m:
                p = m[1].strip("\"'")
                out.append(os.path.normpath(p if os.path.isabs(p) or re.match(r"^[A-Za-z]:[\\/]", p) else os.path.join(cwd, p)))
    return out

def lint(sql, cwd):
    errs, warns = [], []
    if len(sql) > MAX_SQL: errs.append("file too large")
    sts = _statements(sql)
    if not sts: errs.append("no statements")
    for i, st in enumerate(sts, 1):
        low = st.lower(); first = low.split(" ", 1)[0]
        ok = first in ALLOWED or re.match(r"^create\s+(temp|temporary)\s+table\b", low)
        if not ok: errs.append(f"stmt {i}: '{first}' not allowed (read-only: select/with/explain/WbExport/temp table)")
        if re.search(r"\b(wbinclude|wbcall|wbsysexec|wbsysopen|wbsetconfig|wbcopy|wbimport|unload|copy)\b", low): errs.append(f"stmt {i}: command not allowed")
        if "param_flat" in low:
            if re.search(r"select\s+(distinct\s+)?(\w+\.)?\*", low): warns.append(f"stmt {i}: 'select *' near param_flat (catalog rule: list columns)")
            if "teststart" not in low: warns.append(f"stmt {i}: no teststart date filter on param_flat")
    for p in export_paths(sql, cwd):
        if not os.path.normcase(p).startswith(os.path.normcase(os.path.normpath(ROOT)) + os.sep):
            errs.append("WbExport target outside project: " + p)
    return {"errors": errs, "warnings": warns, "statements": len(sts)}

# ------------------------------------------------------------------ run
def _flags(gui=False):
    if not IS_WIN: return {}
    f = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if gui: f = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)
    return {"creationflags": f}

def open_gui():
    t = tool_state()
    if not t["ready"]: raise ValueError("SQL Workbench or Java not found - set the folder in the SQL Workbench tab")
    cmd = gui_cmd(t["cfg"], t["dir"], t["java"])
    p = subprocess.Popen(cmd, cwd=t["dir"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **_flags(True))
    yip.cmd_log("SQL Workbench opened (profile " + t["cfg"]["profile"] + ")")
    return {"ok": True, "msg": f"[OK] SQL Workbench started (pid {p.pid}, profile {t['cfg']['profile']}). Enter the password in its dialog if asked.", "cmd": cmd}

def _job_view(j):
    d = {k: v for k, v in j.items() if not k.startswith("_")}
    try: d["log_tail"] = open(j["log"], encoding="utf-8", errors="replace").read()[-4000:]
    except OSError: d["log_tail"] = ""
    return d

def _worker(j, cmd, cwd, sql_text, timeout_s):
    t0 = time.time(); started = datetime.datetime.now().timestamp()
    try:
        with open(j["log"], "w", encoding="utf-8") as lf:
            lf.write("$ " + " ".join(cmd) + "\n\n"); lf.flush()
            p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT, **_flags())
            j["_proc"] = p; j["pid"] = p.pid
            while p.poll() is None:
                if time.time() - t0 > timeout_s: p.kill(); j["status"] = "timeout"; break
                if j.get("_cancel"): p.kill(); j["status"] = "cancelled"; break
                time.sleep(0.3)
            p.wait(); j["rc"] = p.returncode
    except Exception as e:
        j["status"] = "error"; j["error"] = f"{type(e).__name__}: {e}"
    outs = []
    for pth in export_paths(sql_text, cwd):
        if os.path.isfile(pth) and os.path.getmtime(pth) >= started - 1:
            try: n = max(sum(1 for _ in open(pth, "rb")) - 1, 0)
            except OSError: n = None
            outs.append({"rel": _rel(pth), "size": os.path.getsize(pth), "data_rows": n})
    j["outputs"] = outs; j["secs"] = round(time.time() - t0, 1)
    if j["status"] == "running": j["status"] = "ok" if j.get("rc") == 0 else "failed"
    j["ended"] = yip.now()
    m = re.search(r"01_investigations/([^/]+)/", j["rel"])
    yip.cmd_log(f"SQL run {j['rel']} -> {j['status']} rc={j.get('rc')} outputs={len(outs)} log={_rel(j['log'])}", m[1] if m else None)

def run_sql(rel, ack_warnings=False):
    t = tool_state()
    if not t["ready"]: raise ValueError("SQL Workbench or Java not found - set the folder in the SQL Workbench tab")
    full = _abs(rel); sql = open(full, encoding="utf-8", errors="replace").read(); cwd = os.path.dirname(full)
    lr = lint(sql, cwd)
    if lr["errors"]: return {"ok": False, "msg": "[BLOCK] " + "; ".join(lr["errors"]), "lint": lr}
    if lr["warnings"] and not ack_warnings: return {"ok": False, "need_ack": True, "msg": "[WARN] " + "; ".join(lr["warnings"]), "lint": lr}
    if not _LOCK.acquire(blocking=False): return {"ok": False, "msg": "[BUSY] another SQL run is in progress"}
    try:
        os.makedirs(RUNS, exist_ok=True); jid = datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:4]  # unique even within one second
        log = os.path.join(RUNS, f"{jid}_{re.sub(r'[^A-Za-z0-9_.-]', '_', os.path.basename(full))}.log")
        j = {"id": jid, "rel": _rel(full), "status": "running", "started": yip.now(), "log": log, "profile": t["cfg"]["profile"], "outputs": []}
        JOBS[jid] = j; cmd = batch_cmd(t["cfg"], t["dir"], t["java"], full)
        def go():
            try: _worker(j, cmd, cwd, sql, int(t["cfg"]["timeout_min"]) * 60)
            finally: _LOCK.release()
        threading.Thread(target=go, daemon=True).start()
    except Exception:
        _LOCK.release(); raise
    return {"ok": True, "msg": f"[OK] started {j['rel']} (profile {t['cfg']['profile']})", "job": jid}

def connect_test():
    os.makedirs(RUNS, exist_ok=True); p = os.path.join(RUNS, "s0_connect.sql")
    with open(p, "w", encoding="utf-8") as f: f.write("-- Backbone S0: connection test (VPN + profile)\nselect current_date as today;\n")
    return run_sql(_rel(p), True)

# ------------------------------------------------------------------ HTTP glue
def handle_get(path, q):
    if path == "/api/sqlwb/state":
        return {"ok": True, "tool": tool_state(), "files": list_sql(), "jobs": [_job_view(j) for j in sorted(JOBS.values(), key=lambda x: x["id"], reverse=True)[:8]]}
    if path == "/api/sqlwb/file":
        full = _abs(q.get("p", [""])[0]); s = open(full, encoding="utf-8", errors="replace").read(MAX_SQL + 1)
        return {"ok": True, "text": s[:MAX_SQL], "lint": lint(s, os.path.dirname(full))}
    if path == "/api/sqlwb/job":
        j = JOBS.get(q.get("id", [""])[0]); return {"ok": bool(j), **(_job_view(j) if j else {"msg": "job not found"})}
    return {"ok": False, "msg": "unknown route"}

def handle_post(path, b):
    try:
        if path == "/api/sqlwb/cfg": save_cfg(b.get("fields", {})); return {"ok": True, "msg": "[OK] SQL Workbench settings saved"}
        if path == "/api/sqlwb/open": return open_gui()
        if path == "/api/sqlwb/test": return connect_test()
        if path == "/api/sqlwb/run": return run_sql(str(b.get("rel", "")), bool(b.get("ack")))
        if path == "/api/sqlwb/cancel":
            j = JOBS.get(str(b.get("id", ""))); 
            if j and j["status"] == "running": j["_cancel"] = True; return {"ok": True, "msg": "[OK] cancel requested"}
            return {"ok": False, "msg": "no running job"}
    except (ValueError, OSError) as e:
        return {"ok": False, "msg": "[ERR] " + str(e)}
    return {"ok": False, "msg": "unknown route"}

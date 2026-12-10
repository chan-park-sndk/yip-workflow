"""YIP Kanban v0.3 - WLBI loss export (Spotfire CSV) -> last-N-day loss Pareto -> Kanban cards.
Stdlib only. Columns auto-detected; override in 06_kanban/import_config.json.
  LONG : date, bin, value [, total]   (one row per date/lot/wafer x bin)
  WIDE : date, <bin1>, <bin2>, ...    (one row per date/lot; bin columns hold loss %)
"""
import os, csv, json, datetime, re, statistics
import yip

KDIR = os.path.join(yip.ROOT, "06_kanban")
BOARD = os.path.join(KDIR, "board.json")
CFG = os.path.join(KDIR, "import_config.json")
COLUMNS = ["Backlog", "Investigating", "DOE / FA", "Action", "Done", "Keep"]
DEFAULT_CFG = {
    "product": "B10X3", "window_days": 30, "threshold_pct": 0.1, "format": "auto",
    "date_col": "", "bin_col": "", "value_col": "", "total_col": "",
    "value_is": "auto",
    "_value_is_options": "auto | loss_pct | fail_count | yield_pct",
    "bin_prefix": "SBI1.", "exclude_bins": "PASS|PASS_STAMP|STAMP$", "dedupe_keys": ["fablot", "wafer"],
    "pass_bin": "PASS", "device_filter": "",
    "exclude_cols": ["Lot", "LotID", "Lot ID", "Wafer", "WaferID", "Product", "Tester", "Yield",
                     "KGD", "KGD Yield", "Total", "Qty", "Input", "Tested"]
}
DATE_HINT = re.compile(r"date|time|week|ww|day|month", re.I)
BIN_HINT = re.compile(r"^bin$|^bin[_ ]?(name|code|desc)$|bin[_ ]?(name|code|desc)|fail(ure)?[_ ]?(item|mode|name|bin)|item|category", re.I)
VAL_HINT = re.compile(r"loss|fail|count|pct|percent|%|qty|value", re.I)
TOT_HINT = re.compile(r"total|tested|input|in[_ ]?qty|gross", re.I)
DATE_FMTS = ["%Y-%m-%d %H:%M:%S.%f", "%m/%d/%Y %I:%M %p", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%m/%d/%y", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y %H:%M",
             "%m/%d/%Y %I:%M:%S %p", "%m/%d/%Y %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d-%b-%Y", "%Y%m%d"]

def _init():
    os.makedirs(KDIR, exist_ok=True)
    if not os.path.exists(CFG): yip.jsave(CFG, DEFAULT_CFG)
    if not os.path.exists(BOARD): yip.jsave(BOARD, {"cards": [], "imports": []})
def cfg(): _init(); c = dict(DEFAULT_CFG); c.update(yip.jload(CFG, {})); return c
def board(): _init(); return yip.jload(BOARD)
def save_cfg(fields):
    c = cfg()
    for k in ("product", "device_filter", "date_col", "bin_col", "value_col", "total_col", "format", "value_is"):
        if k in fields: c[k] = str(fields[k]).strip()
    for k in ("window_days", "threshold_pct"):
        if k in fields and str(fields[k]).strip():
            c[k] = int(fields[k]) if k == "window_days" else float(fields[k])
    yip.jsave(CFG, c); print("[OK] import settings saved")

def pdate(s):
    s = str(s).strip()
    for f in DATE_FMTS:
        try: return datetime.datetime.strptime(s, f).date()
        except ValueError: pass
    m = re.match(r"(\d{4})[-_ ]?W{1,2}(\d{1,2})$", s, re.I)
    if m: return datetime.date.fromisocalendar(int(m[1]), int(m[2]), 1)
    return None
def pnum(s):
    s = str(s).strip().replace(",", "").replace("%", "")
    try: return float(s)
    except ValueError: return None

def read_rows(path):
    raw = open(path, "rb").read(); txt = None
    for enc in ("utf-8-sig", "utf-16", "cp1252"):
        try: txt = raw.decode(enc); break
        except UnicodeDecodeError: continue
    if raw[:2] == b"PK": raise ValueError("this looks like .xlsx - in Spotfire export as CSV / text (tab) instead")
    dialect = "excel-tab" if txt.count("\t") > txt.count(",") else "excel"
    rows = list(csv.DictReader(txt.splitlines(), dialect=dialect))
    if not rows: raise ValueError("file has no data rows")
    return rows

def detect(rows, c):
    cols = list(rows[0].keys()); sample = rows[:300]
    def frac(col, fn): return sum(fn(r.get(col, "")) is not None for r in sample) / len(sample)
    is_num = lambda col: frac(col, pnum) >= 0.8
    is_date = lambda col: frac(col, pdate) >= 0.8
    for k in ("date_col", "bin_col", "value_col", "total_col"):
        if c.get(k) and c[k] not in cols: raise ValueError(f"{k}='{c[k]}' not in file. columns={cols}")
    date_col = c["date_col"] or next((x for x in cols if x.lower() == "teststart" and is_date(x)), None) or next((x for x in cols if DATE_HINT.search(x) and is_date(x)), None) \
               or next((x for x in cols if is_date(x)), None)
    if not date_col: raise ValueError(f"no date column found. columns={cols}. Set Date column in Import settings")
    bin_col = c["bin_col"] or next((x for x in cols if x != date_col and BIN_HINT.search(x) and not is_num(x)), None)
    pre = c.get("bin_prefix", "")
    has_prefix = bool(pre) and sum(x.startswith(pre) for x in cols) >= 3
    if c["format"] in ("long", "wide"): fmt = c["format"]
    elif has_prefix: fmt = "wide"          # SBI1.* bin columns -> wide, ignore Bin_teststart etc.
    else: fmt = "long" if bin_col else "wide"
    info = {"format": fmt, "date_col": date_col, "columns": cols}
    if fmt == "long":
        if not bin_col: raise ValueError(f"long format needs Bin column. columns={cols}")
        num = [x for x in cols if x not in (date_col, bin_col) and is_num(x)]
        val = c["value_col"] or next((x for x in num if VAL_HINT.search(x) and not TOT_HINT.search(x)), None) or (num[0] if num else None)
        tot = c["total_col"] or next((x for x in num if TOT_HINT.search(x) and x != val), None)
        if not val: raise ValueError(f"no numeric value column. columns={cols}")
        info.update(bin_col=bin_col, value_col=val, total_col=tot)
    else:
        ex = {e.lower() for e in c["exclude_cols"]}
        pre = c.get("bin_prefix", "")
        cand = [x for x in cols if x.startswith(pre)] if pre and any(x.startswith(pre) for x in cols) else \
               [x for x in cols if x != date_col and x.lower() not in ex and is_num(x)]
        exb = re.compile(c["exclude_bins"], re.I) if c.get("exclude_bins") else None
        bins = [x for x in cand if not (exb and exb.search(x))]
        passc = [x for x in cand if c.get("pass_bin") and re.search(r"[._]" + re.escape(c["pass_bin"]) + r"$", x, re.I)]
        if not bins: raise ValueError(f"wide format: no bin columns. columns={cols}")
        tot = c["total_col"] or next((x for x in cols if x.lower() in ("testqty", "tested", "total", "test_qty") and is_num(x)), None)
        info.update(bin_cols=bins, total_col=tot, pass_col=passc[0] if passc else None, all_bin_cols=cand)
    return info

def compute(rows, info, c):
    dated = [(pdate(r[info["date_col"]]), r) for r in rows]
    dated = [(d, r) for d, r in dated if d]
    keys = [k for k in c.get("dedupe_keys", []) if k in info["columns"]]
    info["rows_in"] = len(dated)
    if keys:  # keep latest test per wafer (retest -> last result)
        last = {}
        for d, r in sorted(dated, key=lambda x: (x[0], r_ts(x[1], info["date_col"]))):
            last[tuple(r[k] for k in keys)] = (d, r)
        dated = list(last.values())
    info["rows_used"] = len(dated)
    if not dated: raise ValueError("no parsable dates")
    end = max(d for d, _ in dated); w = int(c["window_days"])
    cur0 = end - datetime.timedelta(days=w - 1); prv0 = cur0 - datetime.timedelta(days=w)
    acc = {}; chk = []; ylds = []; trows = []; pctrows = [0]
    def add(b, per, v, t): acc.setdefault(b, {"cur": [], "prv": []})[per].append((v, t))
    if info["format"] == "wide":  # trend rows: ALL dates, not only the window
        for d, r in dated:
            t = pnum(r[info["total_col"]]) if info.get("total_col") else None
            rs = sum(pnum(r[b]) or 0 for b in info["all_bin_cols"])
            pv = pnum(r[info["pass_col"]]) if info.get("pass_col") else None
            pct_row = abs(rs - 100) < 0.5
    if info["format"] == "wide":  # trend rows: ALL dates, not only the window
        for d, r in dated:
            t = pnum(r[info["total_col"]]) if info.get("total_col") else None
            rs = sum(pnum(r[b]) or 0 for b in info["all_bin_cols"])
            pv = pnum(r[info["pass_col"]]) if info.get("pass_col") else None
            pct_row = abs(rs - 100) < 0.5
            if pct_row: pctrows[0] += 1
            trows.append((d, r, pv if pct_row else (100.0 * pv / t if (pv is not None and t) else None), pct_row, t))
    pct_mode = bool(trows) and pctrows[0] >= 0.8 * len(trows)
    for d, r in dated:
        per = "cur" if d >= cur0 else ("prv" if d >= prv0 else None)
        if not per: continue
        if info["format"] == "long":
            v = pnum(r[info["value_col"]]); t = pnum(r[info["total_col"]]) if info.get("total_col") else None
            b = str(r[info["bin_col"]]).strip()
            if v is not None and b: add(b, per, v, t)
        else:
            t = pnum(r[info["total_col"]]) if info.get("total_col") else None
            for b in info["bin_cols"]:
                v = pnum(r[b])
                if v is not None: add(b, per, v, t)
            rs = sum(pnum(r[b]) or 0 for b in info["all_bin_cols"])
            pv = pnum(r[info["pass_col"]]) if info.get("pass_col") else None
            pct_row = abs(rs - 100) < 0.5
            if per == "cur":
                if t: chk.append(rs / t)
                if pv is not None: ylds.append(pv if pct_row else (100.0 * pv / t if t else None))
    kind_cfg = c["value_is"]; used = set()
    if kind_cfg == "auto" and pct_mode: kind_cfg = "loss_pct_mean"
    def loss(lst):
        if not lst: return None
        vals = [v for v, _ in lst]; full_tot = all(t for _, t in lst)
        kind = kind_cfg
        if kind == "auto":
            ints = all(float(v).is_integer() for v in vals)
            kind = "fail_count" if full_tot and (max(vals) > 100 or ints) else ("yield_pct" if statistics.mean(vals) > 50 else "loss_pct")
            if full_tot and kind == "loss_pct" and all(v <= t for v, t in lst) and max(vals) >= 1 and all(float(v).is_integer() for v in vals):
                kind = "fail_count"
        used.add(kind)
        if kind == "loss_pct_mean": return statistics.mean(vals)
        if kind == "fail_count":
            T = sum(t for _, t in lst if t); return 100.0 * sum(vals) / T if T else None
        if kind == "yield_pct": return 100.0 - statistics.mean(vals)
        if full_tot: return sum(v * t for v, t in lst) / sum(t for _, t in lst)
        return statistics.mean(vals)
    out = []
    for b, a in acc.items():
        lc, lp = loss(a["cur"]), loss(a["prv"])
        if lc is None: continue
        out.append({"bin": b, "loss_pct": round(lc, 4), "prev_pct": None if lp is None else round(lp, 4),
                    "delta": None if lp is None else round(lc - lp, 4), "n": len(a["cur"])})
    out.sort(key=lambda x: -x["loss_pct"])
    qa = {"rows_in": info.get("rows_in"), "rows_used": info.get("rows_used")}
    if chk: qa["bin_sum_over_testqty_median"] = round(statistics.median(chk), 3)
    ylds = [y for y in ylds if y is not None]
    if ylds: qa["pass_yield_pct"] = round(statistics.mean(ylds), 3)
    qa["value_mode"] = "percent_per_wafer" if pct_mode else "count"
    qa["wafers_in_window"] = max((len(a["cur"]) for a in acc.values()), default=0)
    if pct_mode: qa.pop("bin_sum_over_testqty_median", None); qa["row_sum_pct_median"] = round(statistics.median(chk), 2) if chk else None
    out_bins = [o["bin"] for o in out]
    trend = build_trend(trows, info, kind_cfg, out_bins[:8], c)
    return out, {"trend": trend, "qa": qa, "window": f"{cur0} ~ {end}", "prev_window": f"{prv0} ~ {cur0 - datetime.timedelta(days=1)}",
                 "value_is": ",".join(sorted(used))}

def build_trend(trows, info, kind, top, c):
    """Weekly (Mon start) and monthly yield + top-bin loss. Percent mode: mean of per-wafer %."""
    def agg(keyf):
        g = {}
        for d, r, y, pct, t in trows:
            e = g.setdefault(keyf(d), {"n": 0, "y": [], "b": {b: [] for b in top}})
            e["n"] += 1
            if y is not None: e["y"].append(y)
            for b in top:
                v = pnum(r[b])
                if v is None: continue
                e["b"][b].append(v if (pct or kind in ("loss_pct", "loss_pct_mean")) else (100.0 * v / t if t else 0))
        ks = sorted(g); m = lambda L: round(statistics.mean(L), 4) if L else None
        return {"x": [str(k) for k in ks], "wafers": [g[k]["n"] for k in ks], "yield": [m(g[k]["y"]) for k in ks],
                "bins": {b: [m(g[k]["b"][b]) for k in ks] for b in top}}
    return {"week": agg(lambda d: (d - datetime.timedelta(days=d.weekday())).isoformat()),
            "month": agg(lambda d: d.strftime("%Y-%m")),
            "labels": {b: label(b) for b in top}, "min_wafers": 5}

def r_ts(r, col):
    s = str(r.get(col, "")).strip()
    for f in DATE_FMTS:
        try: return datetime.datetime.strptime(s, f)
        except ValueError: pass
    return datetime.datetime.min
def label(raw):
    m = re.match(r"^[A-Za-z0-9]+\.(\d+)[._]+[A-Za-z0-9]{0,3}\.(.+)$", raw)
    return f"{m[1]} {m[2]}" if m else raw

def import_file(path):
    c = cfg(); rows = read_rows(path)
    devs = sorted({r.get("device", "") for r in rows if r.get("device")})
    if c.get("device_filter"): rows = [r for r in rows if r.get("device") == c["device_filter"]]
    if not rows: raise ValueError(f"no rows for device_filter={c.get('device_filter')}. devices={devs}")
    info = detect(rows, c)
    pareto, win = compute(rows, info, c)
    B = board(); now = yip.now(); thr = float(c["threshold_pct"]); created = updated = 0
    valid = {f'{c["product"]}:{p["bin"]}' for p in pareto}
    before = len(B["cards"])
    B["cards"] = [x for x in B["cards"] if x["id"] in valid or x.get("inv") or x.get("note")
                  or x["column"] != "Backlog" or x.get("product") != c["product"]]
    purged = before - len(B["cards"])
    for p in pareto: p["label"] = label(p["bin"])
    for p in pareto:
        cid = f'{c["product"]}:{p["bin"]}'
        card = next((x for x in B["cards"] if x["id"] == cid), None)
        hist = {"time": now, "window": win["window"], "loss_pct": p["loss_pct"], "delta": p["delta"]}
        if card:
            card.update(loss_pct=p["loss_pct"], prev_pct=p["prev_pct"], delta=p["delta"], n=p["n"],
                        updated=now, below_threshold=p["loss_pct"] < thr)
            card["history"].append(hist); updated += 1
        elif p["loss_pct"] >= thr:
            B["cards"].append({"id": cid, "product": c["product"], "bin": p["label"], "raw_bin": p["bin"], "column": "Backlog",
                               "loss_pct": p["loss_pct"], "prev_pct": p["prev_pct"], "delta": p["delta"], "n": p["n"],
                               "below_threshold": False, "category": "TBD", "inv": "", "owner": "Chan Park",
                               "note": "", "created": now, "updated": now, "history": [hist]})
            created += 1
    snap = {"time": now, "file": os.path.basename(path), "product": c["product"], "threshold": thr, "devices": devs,
            "detected": {k: v for k, v in info.items() if k not in ("columns", "bin_cols", "all_bin_cols")}, "columns": info["columns"],
            "window": {k: v for k, v in win.items() if k != "trend"}, "trend": win["trend"], "pareto": pareto, "rows": len(rows)}
    B["imports"].append({"time": now, "file": os.path.basename(path), "product": c["product"], "window": win["window"],
                         "bins": len(pareto), "over_threshold": sum(p["loss_pct"] >= thr for p in pareto),
                         "created": created, "updated": updated})
    yip.jsave(BOARD, B)
    yip.jsave(os.path.join(KDIR, f"pareto_{datetime.datetime.now():%Y%m%d_%H%M%S}.json"), snap)
    yip.cmd_log(f"WLBI import {os.path.basename(path)} [{c['product']}] {win['window']}: cards +{created} / updated {updated}")
    det = (f"bin={info['bin_col']}, value={info['value_col']}, total={info.get('total_col')}"
           if info["format"] == "long" else f"{len(info['bin_cols'])} bin columns, total={info.get('total_col')}, pass={info.get('pass_col')}")
    print(f"[OK] {len(rows)} rows, {len(pareto)} bins, window {win['window']} | >= {thr}%: {created} new, {updated} updated"
          + (f", purged {purged} stale backlog card(s)" if purged else "")
          + f"\n     QA: {win['qa']}\n     detected: format={info['format']}, date={info['date_col']}, {det}, value_is={win['value_is']}")
    return snap

def _card(B, cid):
    c = next((x for x in B["cards"] if x["id"] == cid), None)
    if not c: raise SystemExit(f"[ERR] card not found: {cid}")
    return c
def move(cid, col):
    if col not in COLUMNS: raise SystemExit(f"[ERR] column must be one of {COLUMNS}")
    B = board(); c = _card(B, cid)
    if col in ("Action", "Done") and c.get("inv"):
        r = yip.jload(os.path.join(yip.INV, c["inv"], "review.json"), {})
        if r.get("engineer_decision", "pending") == "pending":
            raise SystemExit(f"[BLOCK] {c['inv']} needs a G5 engineer decision before '{col}'")
    old = c["column"]; c["column"] = col; c["updated"] = yip.now(); yip.jsave(BOARD, B)
    yip.cmd_log(f"kanban {cid}: {old} -> {col}", c.get("inv") or None)
def edit(cid, fields):
    B = board(); c = _card(B, cid)
    for k in ("category", "note", "owner"):
        if k in fields: c[k] = str(fields[k])
    c["updated"] = yip.now(); yip.jsave(BOARD, B); print("[OK] card saved")
def promote(cid, inv_id):
    B = board(); c = _card(B, cid)
    if c.get("inv"): raise SystemExit(f"[ERR] already linked to {c['inv']}")
    yip.cmd_new(inv_id, c["product"], re.sub(r"[^\w.-]", "_", c["bin"]))
    mp = os.path.join(yip.INV, inv_id, "manifest.json"); m = yip.jload(mp)
    m["baseline"]["loss_pct"] = c["loss_pct"]; m["baseline"]["snapshot"] = c["updated"]
    if c.get("category", "TBD") != "TBD": m["category"] = c["category"]
    m["gates"]["G1 Detect"] = "done"; m["next_action"] = "G2: collect fail/pass die parameters + SCR test step"
    yip.jsave(mp, m)
    c["inv"] = inv_id; c["column"] = "Investigating"; c["updated"] = yip.now(); yip.jsave(BOARD, B)
    yip.cmd_log(f"kanban {cid} promoted -> {inv_id}", inv_id)
def latest_pareto():
    _init(); fs = sorted(f for f in os.listdir(KDIR) if f.startswith("pareto_"))
    return yip.jload(os.path.join(KDIR, fs[-1])) if fs else None

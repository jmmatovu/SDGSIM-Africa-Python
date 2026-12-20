"""Shared state of the SDGSIM Studio app: background job (calibration / run / microsimulation) with progress,
result caches and small helpers."""
import os
import sys
import threading
import time
import traceback
from datetime import datetime

import openpyxl
import pandas as pd

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
import sdgsim as S  # noqa: E402

NAVY, TEAL, ORANGE, GREY = "#1F4E78", "#009696", "#C05000", "#595959"
PALETTE = ["#1F4E78", "#C05000", "#009696", "#7F7F7F", "#548235", "#7030A0", "#BF9000", "#C00000", "#2E75B6", "#00B0F0"]


def safe(f, default):
    try:
        return f()
    except Exception:       # noqa: BLE001
        return default


def fmt(x, digits=None):
    if x is None or (isinstance(x, float) and x != x):
        return ""
    if isinstance(x, (int,)) and not isinstance(x, bool):
        return "{:,}".format(x)
    if not isinstance(x, float):
        return str(x)
    if digits is None:
        a = abs(x)
        digits = 0 if a >= 1000 else 1 if a >= 100 else 2 if a >= 1 else 4
    return "{:,.{d}f}".format(x, d=digits)


def countries():
    return S.countries()


def default_country():
    cs = countries()
    if not cs:
        return ""
    return "Uganda" if "Uganda" in cs else cs[0]


# ------------------------------------------------------------------ background job
class RunState:
    def __init__(self):
        self.running = False
        self.kind = ""
        self.country = ""
        self.frac = 0.0
        self.msg = ""
        self.log = []
        self.stop = False
        self.run_id = ""
        self.status = "IDLE"
        self.started = None
        self.finished = None
        self.lock = threading.Lock()

    def snapshot(self):
        with self.lock:
            return dict(running=self.running, kind=self.kind, country=self.country, frac=self.frac, msg=self.msg,
                        log=list(self.log[-400:]), run_id=self.run_id, status=self.status,
                        started=self.started.isoformat(timespec="seconds") if self.started else "",
                        finished=self.finished.isoformat(timespec="seconds") if self.finished else "")


RUN = RunState()


class Stopped(Exception):
    pass


def runlog(msg):
    with RUN.lock:
        RUN.log.append("%s  %s" % (datetime.now().strftime("%H:%M:%S"), msg))
        RUN.msg = msg


def progress_cb(msg, frac):
    if RUN.stop:
        raise Stopped("stopped by the user")
    with RUN.lock:
        RUN.frac = max(0.0, min(1.0, float(frac)))
    runlog(msg)


def start_job(kind, c, scen=None, final_year=None, run_id="", msopts=None):
    """Start a background job: kind = calibrate | run | microsim | dasp. Returns (ok, message)."""
    with RUN.lock:
        if RUN.running:
            return False, "A job is already running (%s %s)" % (RUN.kind, RUN.country)
        RUN.running, RUN.kind, RUN.country, RUN.frac, RUN.msg = True, kind, c, 0.0, ""
        RUN.log, RUN.stop, RUN.run_id, RUN.status = [], False, run_id, "RUNNING"
        RUN.started, RUN.finished = datetime.now(), None

    def work():
        t0 = time.time()
        try:
            if kind == "calibrate":
                runlog("Calibration of %s" % c)
                S.calibrate(c, progress=progress_cb)
            elif kind == "run":
                runlog("Run of %s: %s" % (c, ", ".join(scen or [])))
                rid = S.run(c, scen or [], final_year=final_year, progress=progress_cb)
                with RUN.lock:
                    RUN.run_id = rid
            elif kind == "microsim":
                runlog("Microsimulation of %s, run %s" % (c, run_id))
                S.microsim(c, run_id, progress=progress_cb, **(msopts or {}))
            elif kind == "dasp":
                runlog("Distributive analysis (DASP) of %s, run %s" % (c, run_id))
                S.run_dasp(c, run_id, options=msopts, progress=progress_cb)
            status = "DONE"
            runlog("finished in %.0f s" % (time.time() - t0))
        except Stopped:
            status = "STOPPED"
            runlog("stopped by the user")
        except Exception as e:      # noqa: BLE001
            status = "FAILED"
            runlog("ERROR: %s" % e)
            for line in traceback.format_exc().splitlines()[-6:]:
                runlog("  " + line)
        with RUN.lock:
            RUN.running = False
            RUN.status = status
            RUN.frac = 1.0 if status == "DONE" else RUN.frac
            RUN.finished = datetime.now()
        RCACHE.clear()
    threading.Thread(target=work, daemon=True).start()
    return True, "%s started" % kind


def stop_job():
    with RUN.lock:
        if RUN.running:
            RUN.stop = True
            return "stop requested (takes effect after the current year)"
    return "no job running"


# ------------------------------------------------------------------ results
RCACHE = {}


def rtable(c, rid, t):
    k = (c, rid, t)
    if k not in RCACHE:
        RCACHE[k] = safe(lambda: S.results(c, rid, t), pd.DataFrame())
    return RCACHE[k]


def sim_runs(c):
    return [r for r in safe(lambda: S.runs(c), []) if r.get("run_id") != "calib"]


def calib_run(c):
    return next((r for r in safe(lambda: S.runs(c), []) if r.get("run_id") == "calib"), None)


def results_dir(c, rid):
    return os.path.join(S.country_dir(c), "results", rid)


def report_years(c, years, all_=False):
    if all_ or not years:
        return years
    st = safe(lambda: S.settings(c), {})
    rf = int(st.get("rep_first", years[0]))
    rl = int(st.get("rep_last", years[-1]))
    ys = [y for y in years if y == years[0] or rf <= y <= rl or y == years[-1]]
    return ys or years


def transform(v, b, mode):
    if mode == "level":
        return v
    if b is None or b != b:
        return float("nan")
    if mode == "diff":
        return v - b
    return float("nan") if b == 0 else 100 * (v / b - 1)


def mode_label(mode):
    return {"level": "level", "pct": "% deviation from base"}.get(mode, "difference from base")


# ------------------------------------------------------------------ scenarios
MODE_HELP = {"abs": "abs - set the parameter to the value in the chosen years",
             "pct": "pct - % change from the base path",
             "add": "add - add the value to the base value (e.g. percentage points of TFP growth)",
             "growth": "growth - annual growth rate (%) applied from the start year"}
ECONWIDE = "(economy-wide)"


def shock_text(s):
    to = s.get("to")
    return "%s [%s] %s %s  %s-%s%s" % (s.get("param", ""), ", ".join(map(str, s.get("items", []))), s.get("mode", ""),
                                       fmt(float(s.get("value", 0) or 0)), s.get("from", ""), "last" if to in (None, "") else to,
                                       "  (by-year profile)" if s.get("profile") else "")


# ------------------------------------------------------------------ data workbooks
ACCOUNT_GROUPS = ["activities", "commodities", "factors", "households", "taxes", "capital", "investment", "other"]


def account_group(a):
    for p, g in (("a-", "activities"), ("c-", "commodities"), ("f-", "factors"), ("h-", "households"), ("tax", "taxes"),
                 ("cap", "capital")):
        if a.startswith(p):
            return g
    if a.startswith("inv") or a == "dstk":
        return "investment"
    return "other"


def workbook_files(c):
    d = os.path.join(S.country_dir(c), "datasets")
    return sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".xlsx") and not f.startswith("~"))


_WB = {}


def _book(path):
    k = (path, os.path.getmtime(path))
    if k not in _WB:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        sheets = {}
        for ws in wb.worksheets:
            sheets[ws.title] = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
        _WB[k] = sheets
    return _WB[k]


def symbol_list(c):
    """(workbook, type, name, range, text) of all symbols of the Index sheets."""
    out = []
    for f in workbook_files(c):
        ix = _book(f).get("Index", [])
        for r in ix[1:]:
            if not r or r[1] is None:
                continue
            out.append((os.path.basename(f), str(r[0] or ""), str(r[1]), str(r[2] or ""),
                        str(r[5]) if len(r) > 5 and r[5] is not None else ""))
    return out


def sheet_frame(c, wbname, sheet, maxrows=400):
    """A worksheet as a DataFrame of strings (first maxrows rows)."""
    for f in workbook_files(c):
        if os.path.basename(f) == wbname:
            rows = _book(f).get(sheet, [])[:maxrows]
            if not rows:
                return pd.DataFrame()
            w = max(len(r) for r in rows)
            data = [[("" if v is None else fmt(v) if isinstance(v, float) else str(v)) for v in r] + [""] * (w - len(r))
                    for r in rows]
            return pd.DataFrame(data, columns=[openpyxl.utils.get_column_letter(i + 1) for i in range(w)])
    return pd.DataFrame()


def build_log_text(c):
    d = os.path.join(S.country_dir(c), "datasets")
    fs = [f for f in safe(lambda: os.listdir(d), []) if f.endswith("build-log.txt")]
    if not fs:
        return ""
    with open(os.path.join(d, fs[0]), encoding="utf-8", errors="replace") as f:
        return f.read()

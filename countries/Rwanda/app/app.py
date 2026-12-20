"""SDGSIM Studio - Dash user interface of the Python SDGSIM model.  python app/app.py [--port 8060] [--country C]"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import pandas as pd  # noqa: E402
from dash import Dash, Input, Output, State, ctx, dcc, html, no_update  # noqa: E402
from flask import abort, send_file  # noqa: E402

import state as st  # noqa: E402
from state import S, safe, fmt  # noqa: E402
import pages  # noqa: E402

app = Dash(__name__, title="SDGSIM Studio", suppress_callback_exceptions=True, assets_folder=os.path.join(HERE, "assets"))
server = app.server

app.layout = html.Div([
    dcc.Location(id="url"),
    dcc.Store(id="scen-version", data=0),
    dcc.Interval(id="tick", interval=1500),
    pages.header(),
    html.Div(id="flash", className="flash"),
    html.Div(id="page", className="page"),
])


def records(df):
    return df.to_dict("records"), [{"name": str(c), "id": str(c)} for c in df.columns]


@app.callback(Output("page", "children"), Input("url", "pathname"))
def render(path):
    return pages.layout_for(path or "/")


@app.callback(Output("country", "options"), Output("country", "value"), Input("url", "pathname"), State("country", "value"))
def country_opts(_, cur):
    cs = st.countries()
    if cur in cs:
        return cs, no_update
    return cs, st.default_country()


# ================================================================== home
@app.callback(Output("home-status", "data"), Output("home-status", "columns"), Input("country", "value"),
              Input("tick", "n_intervals"), State("url", "pathname"))
def home_status(c, _, path):
    if (path or "/") not in ("/", "/home") or not c:
        return no_update, no_update
    if ctx.triggered_id == "tick" and not st.RUN.running and st.RUN.status == "IDLE":
        return no_update, no_update
    info = safe(lambda: S.country_info(c), {})
    stg = safe(lambda: S.settings(c), {})
    scs = safe(lambda: S.scenarios(c), [])
    rs = st.sim_runs(c)
    cr = st.calib_run(c)
    rows = [("Active dataset", "%s - %s (%s), base year %s, %s SAM accounts" % (
        info.get("dataset", c), info.get("name", c), str(info.get("iso", "")).upper(), info.get("base_year", "?"),
        info.get("n_accounts", "?")))]
    rows.append(("Model engine", "sdgsim Python package (semismooth Newton MCP solver, sparse LU)"))
    if cr is None:
        rows.append(("Base run (calibration)", "not calibrated - run Calibrate model"))
    else:
        rows.append(("Base run (calibration)", "%s %s - years %s" % (
            "calibrated" if cr.get("status") == "OK" else "calibration FAILED", cr.get("finished", ""),
            "-".join(map(str, cr.get("years", []))))))
    rows.append(("Simulation years", "%s-%s | reports %s-%s | poverty years %s" % (
        info.get("base_year", "?"), stg.get("final_year", "?"), stg.get("rep_first", "?"), stg.get("rep_last", "?"),
        ", ".join(map(str, stg.get("pov_years", []))))))
    rows.append(("Last simulation run", "none" if not rs else "%s - %s - %s" % (
        rs[0]["run_id"], ", ".join(rs[0].get("scenarios", [])), rs[0].get("status", ""))))
    na = sum(1 for s in scs if s.get("active", True) is True)
    rows.append(("Scenarios defined", "%d scenario(s), %d active for the next run" % (len(scs), na)))
    rows.append(("Latest results", "-" if not rs else st.results_dir(c, rs[0]["run_id"])))
    sn = st.RUN.snapshot()
    rows.append(("Run state", "%s%s" % (sn["status"], "  (%s %s) %s" % (sn["kind"], sn["country"], sn["msg"]) if sn["kind"] else "")))
    return [{"item": a, "value": b} for a, b in rows], [{"name": "Item", "id": "item"}, {"name": "Value", "id": "value"}]


@app.callback(Output("home-msg", "children"), Input("home-calibrate", "n_clicks"), State("country", "value"),
              prevent_initial_call=True)
def home_cal(_, c):
    ok, msg = st.start_job("calibrate", c)
    return msg + (" - follow the progress on the Run page" if ok else "")


# ================================================================== data
@app.callback([Output("data-" + t, "style") for t, _ in pages.DATA_TABS], Input("data-tab", "value"))
def data_tab(tab):
    return [{"display": "block" if t == tab else "none"} for t, _ in pages.DATA_TABS]


@app.callback(Output("data-info-table", "data"), Output("data-info-table", "columns"), Output("sym-pick", "options"),
              Output("build-log", "children"), Input("country", "value"))
def data_info(c):
    if not c:
        return [], [], [], ""
    info = safe(lambda: S.country_info(c), {})
    rows = [{"item": k, "value": ", ".join(map(str, v)) if isinstance(v, list) else fmt(v)} for k, v in info.items()]
    mi = safe(lambda: S.microsim_info(c), {})
    rows.append({"item": "microsimulation", "value": "%s (%s, %s households)" % (
        "available" if mi.get("available") else "not available", mi.get("tier", ""), mi.get("households", 0))})
    syms = safe(lambda: st.symbol_list(c), [])
    opts = [{"label": "%s  [%s]  %s - %s" % (n, t, wb, tx[:60]), "value": "%s::%s" % (wb, n)} for wb, t, n, rg, tx in syms]
    return rows, [{"name": "Item", "id": "item"}, {"name": "Value", "id": "value"}], opts, st.build_log_text(c)


@app.callback(Output("sam-table", "data"), Output("sam-table", "columns"), Output("sam-msg", "children"),
              Input("country", "value"), Input("sam-rows", "value"), Input("sam-cols", "value"))
def sam_table(c, rg, cg):
    if not c:
        return [], [], ""
    df = safe(lambda: S.sam(c), pd.DataFrame())
    if df.empty:
        return [], [], "no SAM"
    if rg:
        df = df[[st.account_group(a) in rg for a in df["row"]]]
    if cg:
        df = df[[st.account_group(a) in cg for a in df["col"]]]
    M = df.pivot_table(index="row", columns="col", values="value", aggfunc="sum", fill_value=0.0)
    M = M.round(2)
    M.index.name = None
    M.columns.name = None
    M.insert(0, "account", list(M.index))
    M = M.reset_index(drop=True)
    data, cols = records(M)
    return data, cols, "%d x %d accounts, total %s US$ million" % (M.shape[0], M.shape[1] - 1, fmt(float(df["value"].sum())))


@app.callback(Output("sym-table", "data"), Output("sym-table", "columns"), Output("sym-info", "children"),
              Input("sym-pick", "value"), State("country", "value"), prevent_initial_call=True)
def sym_table(v, c):
    if not v:
        return [], [], ""
    wb, n = v.split("::", 1)
    syms = {s[2]: s for s in st.symbol_list(c) if s[0] == wb}
    s = syms.get(n)
    if s is None:
        return [], [], "unknown symbol"
    sheet = s[3].split("!")[0].strip("'") if "!" in s[3] else ("Sets" if s[1].lower() == "set" else n)
    df = st.sheet_frame(c, wb, sheet)
    data, cols = records(df)
    return data, cols, "%s %s - workbook %s, range %s %s" % (s[1], n, wb, s[3], s[4])


# ================================================================== years
@app.callback(Output("final-year", "options"), Output("final-year", "value"), Output("rep-first", "options"),
              Output("rep-first", "value"), Output("rep-last", "options"), Output("rep-last", "value"),
              Output("pov-years", "options"), Output("pov-years", "value"), Output("years-base", "children"),
              Input("country", "value"), Input("years-reset", "n_clicks"))
def years_init(c, _):
    if not c:
        return [no_update] * 9
    if ctx.triggered_id == "years-reset":
        f = os.path.join(S.country_dir(c), "settings.json")
        if os.path.isfile(f):
            os.remove(f)
    info = safe(lambda: S.country_info(c), {})
    stg = safe(lambda: S.settings(c), {})
    yrs = info.get("years", [])
    by = info.get("base_year", yrs[0] if yrs else 2017)
    cr = st.calib_run(c)
    warn = "" if cr is None else ("" if cr.get("years", [0, 0])[-1] == stg.get("final_year") else
                                  " The final year differs from the last calibration: re-calibrate the model.")
    return ([y for y in yrs if y > by], stg.get("final_year"), yrs, stg.get("rep_first"), yrs, stg.get("rep_last"), yrs,
            stg.get("pov_years", []), "Base year %s; dataset years %s-%s.%s" % (by, yrs[0] if yrs else "", yrs[-1] if yrs else "",
                                                                               warn))


@app.callback(Output("years-msg", "children"), Input("years-save", "n_clicks"), State("country", "value"),
              State("final-year", "value"), State("rep-first", "value"), State("rep-last", "value"),
              State("pov-years", "value"), prevent_initial_call=True)
def years_save(_, c, fy, rf, rl, pv):
    info = S.country_info(c)
    by = info["base_year"]
    if not (by < fy and by <= rf <= rl <= fy):
        return "Invalid years: base year < final year, base year <= first report year <= last report year <= final year."
    d = S.settings(c)
    d.update({"final_year": fy, "rep_first": rf, "rep_last": rl, "pov_years": sorted(set(int(y) for y in (pv or []) if y <= fy))})
    S.save_settings(c, d)
    return "settings.json saved"


# ================================================================== run
@app.callback(Output("run-scens", "options"), Output("run-scens", "value"), Output("run-final", "options"),
              Output("run-final", "value"), Input("country", "value"))
def run_init(c):
    if not c:
        return [], [], [], None
    scs = safe(lambda: S.scenarios(c), [])
    names = [s["name"] for s in scs if s["name"] != "base"]
    act = [s["name"] for s in scs if s["name"] != "base" and s.get("active", True) is True]
    info = safe(lambda: S.country_info(c), {})
    stg = safe(lambda: S.settings(c), {})
    yrs = [y for y in info.get("years", []) if y > info.get("base_year", 0)]
    return [{"label": " " + n, "value": n} for n in names], act, yrs, stg.get("final_year")


@app.callback(Output("run-msg", "children"), Input("run-start", "n_clicks"), Input("run-calibrate", "n_clicks"),
              Input("run-ms", "n_clicks"), Input("run-stop", "n_clicks"), State("country", "value"),
              State("run-scens", "value"), State("run-final", "value"), prevent_initial_call=True)
def run_action(_a, _b, _c, _d, c, scens, fy):
    t = ctx.triggered_id
    if t == "run-stop":
        return st.stop_job()
    if t == "run-calibrate":
        return st.start_job("calibrate", c)[1]
    if t == "run-ms":
        rs = st.sim_runs(c)
        if not rs:
            return "no simulation run yet"
        from sdgsim.api import microsim_options
        return st.start_job("microsim", c, run_id=rs[0]["run_id"], msopts=microsim_options(S.settings(c)))[1]
    return st.start_job("run", c, scen=["base"] + list(scens or []), final_year=fy)[1]


@app.callback(Output("run-bar", "style"), Output("run-status", "children"), Output("run-log", "children"),
              Input("tick", "n_intervals"), State("url", "pathname"))
def run_progress(_, path):
    if path != "/run":
        return no_update, no_update, no_update
    sn = st.RUN.snapshot()
    status = "%s  %s %s  %s%s" % (sn["status"], sn["kind"], sn["country"], "%.0f%%" % (100 * sn["frac"]),
                                   ("  run %s" % sn["run_id"]) if sn["run_id"] else "")
    return {"width": "%.1f%%" % (100 * sn["frac"])}, status, "\n".join(sn["log"])


# ================================================================== downloads
SAFE_RUN = re.compile(r"^[A-Za-z0-9_\-]+$")
SAFE_FILE = re.compile(r"^[A-Za-z0-9_\-\.]+$")


@server.route("/files/<country>/<run>/<path:file>")
def files(country, run, file):
    sub = ""
    if file.startswith("microsim/"):
        sub, file = "microsim", file[len("microsim/"):]
    if country not in S.countries() or not SAFE_RUN.match(run) or not SAFE_FILE.match(file) or ".." in file:
        abort(404)
    p = os.path.join(S.country_dir(country), "results", run, sub, file)
    if not os.path.isfile(p):
        abort(404)
    return send_file(p, as_attachment=True, download_name="%s-%s-%s" % (country, run, file))


@server.route("/health")
def health():
    return "OK SDGSIM Python"


import callbacks  # noqa: E402  (scenarios, designer, results, microsim, calibration)

callbacks.register(app)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("SDGSIM_PORT", 8060)))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--debug", action="store_true")
    a = ap.parse_args()
    print("SDGSIM Studio: http://%s:%d" % (a.host, a.port), flush=True)
    app.run(host=a.host, port=a.port, debug=a.debug)


if __name__ == "__main__":
    main()

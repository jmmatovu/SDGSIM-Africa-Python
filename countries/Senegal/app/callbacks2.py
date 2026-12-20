"""Callbacks of the results, microsimulation and calibration pages."""
import os

import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html, no_update

import pages
import state as st
from state import S, safe, fmt, PALETTE, NAVY

ITEMCOL = {"meso": "item", "education": "cycle", "poverty": "household", "labour": "factor"}
DASH_IND = [("macro", "gdp_real", "Real GDP"), ("macro", "gdp_growth", "Real GDP growth (%)"),
            ("macro", "cons_real", "Household consumption"), ("macro", "unemployment", "Unemployment rate (%)"),
            ("macro", "gov_deficit_gdp", "Government deficit (% of GDP)"), ("sdg", "p0", "Poverty headcount (%)"),
            ("sdg", "u5mr", "Under-five mortality"), ("sdg", "watar", "Access to safe water (%)")]


def layout(title, ytitle="", height=360):
    return dict(title=dict(text=title, font=dict(size=14, color=NAVY)), height=height, margin=dict(l=60, r=20, t=40, b=40),
                legend=dict(orientation="h", y=-0.15), yaxis=dict(title=ytitle, gridcolor="#e5e5e5"),
                plot_bgcolor="#ffffff", paper_bgcolor="#ffffff", font=dict(family="Segoe UI, Arial", size=11))


def series(df, scens, mode, title, ytitle=""):
    fig = go.Figure()
    base = df[df["scenario"] == "base"].set_index("year")["value"] if "base" in set(df["scenario"]) else None
    for i, s in enumerate(scens):
        d = df[df["scenario"] == s].sort_values("year")
        if d.empty:
            continue
        ys = [st.transform(v, None if base is None else base.get(y), mode) for y, v in zip(d["year"], d["value"])]
        fig.add_trace(go.Scatter(x=list(d["year"]), y=ys, mode="lines+markers", name=s,
                                 line=dict(color=PALETTE[i % len(PALETTE)], width=2.5), marker=dict(size=4)))
    fig.update_layout(**layout(title + ("" if mode == "level" else " - " + st.mode_label(mode)), ytitle))
    return fig


def wide(df, scens, years, mode, label="indicator"):
    if df.empty:
        return pd.DataFrame()
    base = df[df["scenario"] == "base"].set_index("year")["value"] if "base" in set(df["scenario"]) else None
    rows = []
    for s in scens:
        d = df[df["scenario"] == s].set_index("year")["value"]
        r = {"scenario": s}
        for y in years:
            v = d.get(y)
            r[str(y)] = "" if v is None else fmt(st.transform(float(v), None if base is None else base.get(y), mode))
        rows.append(r)
    return pd.DataFrame(rows)


def dtable(df, id_):
    t = pages.table(id_, page_size=30)
    t.data = df.to_dict("records")
    t.columns = [{"name": str(c), "id": str(c)} for c in df.columns]
    return t


def register(app):
    @app.callback(Output("res-run", "options"), Output("res-run", "value"), Input("country", "value"))
    def res_runs(c):
        rs = safe(lambda: S.runs(c), []) if c else []
        opts = [{"label": "%s  %s  [%s]  %s" % (r["run_id"], r.get("status", ""), ", ".join(r.get("scenarios", [])),
                                                 r.get("message", "")[:60]), "value": r["run_id"]} for r in rs]
        first = next((r["run_id"] for r in rs if r["run_id"] != "calib"), rs[0]["run_id"] if rs else None)
        return opts, first

    @app.callback(Output("res-scens", "options"), Output("res-scens", "value"), Output("res-ind", "options"),
                  Output("res-ind", "value"), Output("res-item", "options"), Output("res-item", "value"),
                  Output("res-filters", "style"),
                  Input("res-run", "value"), Input("res-tab", "value"), State("country", "value"))
    def res_filters(rid, tab, c):
        if not rid or not c:
            return [no_update] * 7
        hide = {"display": "none"} if tab in ("dashboard", "downloads") else {"display": "flex"}
        mac = st.rtable(c, rid, "macro")
        scens = list(dict.fromkeys(mac["scenario"])) if not mac.empty else []
        tname = "macro" if tab in ("dashboard", "compare") else tab
        df = st.rtable(c, rid, tname)
        if df.empty or "indicator" not in df:
            return scens, scens, [], None, [], None, hide
        cat = S.indicators(tname)
        lab = dict(zip(cat["indicator"], cat["label"] + " (" + cat["unit"] + ")")) if not cat.empty else {}
        inds = list(dict.fromkeys(df["indicator"]))
        iopts = [{"label": lab.get(i, i), "value": i} for i in inds]
        ic = ITEMCOL.get(tname)
        items = list(dict.fromkeys(df[ic])) if ic else []
        return scens, scens, iopts, inds[0] if inds else None, items, items[0] if items else None, hide

    @app.callback(Output("res-body", "children"),
                  Input("res-run", "value"), Input("res-tab", "value"), Input("res-scens", "value"),
                  Input("res-ind", "value"), Input("res-item", "value"), Input("res-mode", "value"),
                  Input("res-allyears", "value"), State("country", "value"))
    def res_body(rid, tab, scens, ind, item, mode, allyears, c):
        if not rid or not c:
            return "no run selected"
        if tab == "downloads":
            d = st.results_dir(c, rid)
            fs = sorted(f for f in safe(lambda: os.listdir(d), []) if os.path.isfile(os.path.join(d, f)))
            ms = sorted(safe(lambda: os.listdir(os.path.join(d, "microsim")), []))
            return html.Div([html.H4("Files of run %s (%s)" % (rid, d))] +
                            [html.Div(html.A(f, href="/files/%s/%s/%s" % (c, rid, f))) for f in fs] +
                            ([html.H4("Microsimulation")] + [html.Div(html.A(f, href="/files/%s/%s/microsim/%s" % (c, rid, f)))
                                                             for f in ms] if ms else []), className="card")
        if tab == "dashboard":
            return dashboard(c, rid, mode)
        if tab == "compare":
            return compare(c, ind or "gdp_real", mode)
        df = st.rtable(c, rid, tab)
        if df.empty:
            return html.Div("no %s table in this run" % tab, className="card")
        scens = scens or list(dict.fromkeys(df["scenario"]))
        d = df[df["indicator"] == ind] if ind else df
        ic = ITEMCOL.get(tab)
        if ic and item is not None:
            d = d[d[ic].astype(str) == str(item)]
        years = sorted(set(d["year"]))
        ry = st.report_years(c, years, all_="all" in (allyears or []))
        cat = S.indicators(tab)
        lab = dict(zip(cat["indicator"], cat["label"])) if not cat.empty else {}
        unit = dict(zip(cat["indicator"], cat["unit"])) if not cat.empty else {}
        title = "%s%s" % (lab.get(ind, ind), "" if not ic else " - %s" % item)
        return html.Div([html.Div(dcc.Graph(figure=series(d, scens, mode, title, unit.get(ind, ""))), className="card"),
                         html.Div(dtable(wide(d, scens, ry, mode), "res-table"), className="card")])

    def dashboard(c, rid, mode):
        cards, figs = [], []
        for tname, ind, label in DASH_IND:
            df = st.rtable(c, rid, tname)
            if df.empty:
                continue
            d = df[df["indicator"] == ind]
            if d.empty:
                continue
            fy = int(d["year"].max())
            last = d[d["year"] == fy].set_index("scenario")["value"]
            b = last.get("base")
            txt = [html.Div(label, className="kpi-label"), html.Div("%s (%d, base)" % (fmt(float(b)) if b is not None else "-", fy),
                                                                    className="kpi-value")]
            for s, v in last.items():
                if s != "base" and b is not None:
                    txt.append(html.Div("%s: %s (%+.2f%s)" % (s, fmt(float(v)), (v - b) if "growth" in ind or tname == "sdg" or ind.endswith("_gdp") or ind == "unemployment" else 100 * (v / b - 1) if b else 0,
                                                             " pts" if ("growth" in ind or tname == "sdg" or ind.endswith("_gdp") or ind == "unemployment") else "%"),
                                        className="kpi-sub"))
            cards.append(html.Div(txt, className="kpi"))
            if ind in ("gdp_real", "p0", "u5mr", "cons_real"):
                scens = list(dict.fromkeys(d["scenario"]))
                figs.append(html.Div(dcc.Graph(figure=series(d, scens, mode, label)), className="card half"))
        return html.Div([html.Div(cards, className="kpis"), html.Div(figs, className="grid")])

    def compare(c, ind, mode):
        rs = [r for r in st.sim_runs(c) if r.get("status") in ("OK", "FAILED")][:6]
        rows = []
        fig = go.Figure()
        for i, r in enumerate(rs):
            df = st.rtable(c, r["run_id"], "macro")
            if df.empty:
                continue
            d = df[df["indicator"] == ind]
            if d.empty:
                continue
            fy = int(d["year"].max())
            base = d[d["scenario"] == "base"].set_index("year")["value"]
            for s, g in d.groupby("scenario", sort=False):
                v = float(g[g["year"] == fy]["value"].iloc[0]) if (g["year"] == fy).any() else float("nan")
                rows.append({"run": r["run_id"], "scenario": s, "year": fy,
                             "value": fmt(st.transform(v, base.get(fy), mode))})
            b = d[d["scenario"] == "base"].sort_values("year")
            fig.add_trace(go.Scatter(x=list(b["year"]), y=list(b["value"]), mode="lines", name="%s base" % r["run_id"],
                                     line=dict(color=PALETTE[i % len(PALETTE)])))
        fig.update_layout(**layout("%s - base scenario of the last runs" % ind))
        return html.Div([html.Div(dcc.Graph(figure=fig), className="card"),
                         html.Div(dtable(pd.DataFrame(rows), "cmp-table"), className="card")])

    # ------------------------------------------------------------ microsimulation
    @app.callback(Output("ms-info", "children"), Output("ms-run", "options"), Output("ms-run", "value"),
                  Output("ms-iter", "value"), Output("ms-seed", "value"), Output("ms-opts", "value"),
                  Input("country", "value"))
    def ms_init(c):
        if not c:
            return [no_update] * 6
        mi = safe(lambda: S.microsim_info(c), {})
        info = "Micro database: %s - %s; %s households, %s persons. %s" % (
            mi.get("tier", "-"), mi.get("survey", ""), mi.get("households", 0), mi.get("persons", 0), " ".join(mi.get("notes", [])))
        rs = st.sim_runs(c)
        opts = [{"label": "%s  [%s]%s" % (r["run_id"], ", ".join(r.get("scenarios", [])),
                                          "  - microsimulated" if S.has_microsim(c, r["run_id"]) else ""), "value": r["run_id"]}
                for r in rs]
        m = S.settings(c).get("microsim", {})
        flags = [k for k in ("occupational_choice", "wage_recalibration", "price_effects", "macro_consistency") if m.get(k, True)]
        return info, opts, rs[0]["run_id"] if rs else None, m.get("iterations", 5), m.get("seed", 20240101), flags

    @app.callback(Output("ms-msg", "children"), Input("ms-start", "n_clicks"), Input("ms-save", "n_clicks"),
                  State("country", "value"), State("ms-run", "value"), State("ms-iter", "value"), State("ms-seed", "value"),
                  State("ms-opts", "value"), prevent_initial_call=True)
    def ms_action(_a, _b, c, rid, it, seed, flags):
        from dash import ctx
        d = S.settings(c)
        m = d.get("microsim", {})
        m.update({"iterations": int(it or 5), "seed": int(seed or 20240101)})
        for k in ("occupational_choice", "wage_recalibration", "price_effects", "macro_consistency"):
            m[k] = k in (flags or [])
        d["microsim"] = m
        S.save_settings(c, d)
        if ctx.triggered_id == "ms-save":
            return "options saved"
        if not rid:
            return "no run"
        if not S.can_microsim(c, rid):
            return "run %s has no microlink.csv" % rid
        from sdgsim.api import microsim_options
        ok, msg = st.start_job("microsim", c, run_id=rid, msopts=microsim_options(d))
        return msg + (" - progress on the Run page; reload this page when done" if ok else "")

    @app.callback(Output("ms-group", "options"), Output("ms-group", "value"), Output("ms-metric", "options"),
                  Output("ms-metric", "value"), Input("ms-run", "value"), Input("ms-tab", "value"), State("country", "value"))
    def ms_filters(rid, tab, c):
        if not rid or not c or not S.has_microsim(c, rid):
            return [], None, [], None
        if tab == "summary":
            df = S.microsim_results(c, rid, "summary")
            gs = list(dict.fromkeys(df["group"]))
            return gs, "National", [{"label": l, "value": m} for m, l, _ in pages_ms_metrics()], "p0"
        if tab == "labour":
            df = S.microsim_results(c, rid, "labour")
            lt = list(dict.fromkeys(df["labtype"])) if not df.empty else []
            return lt, lt[0] if lt else None, [], None
        return [], None, [], None

    @app.callback(Output("ms-body", "children"), Input("ms-run", "value"), Input("ms-tab", "value"),
                  Input("ms-group", "value"), Input("ms-metric", "value"), State("country", "value"))
    def ms_body(rid, tab, grp, met, c):
        if not rid or not c:
            return ""
        if not S.has_microsim(c, rid):
            return html.Div("Run %s has not been microsimulated yet - press Run microsimulation." % rid, className="card")
        df = safe(lambda: S.microsim_results(c, rid, tab), pd.DataFrame())
        if df.empty:
            return html.Div("no %s results" % tab, className="card")
        fig = None
        if tab == "summary":
            d = df[(df["group"] == (grp or "National")) & (df["metric"] == (met or "p0"))]
            fig = series(d, list(dict.fromkeys(d["scenario"])), "level", "%s - %s" % (met, grp))
            df = d
        elif tab == "deciles":
            fy = df["year"].max()
            d = df[df["year"] == fy]
            fig = go.Figure([go.Bar(x=list(g["decile"]), y=list(g["mean_welfare"]), name=s, marker_color=PALETTE[i % 10])
                             for i, (s, g) in enumerate(d.groupby("scenario", sort=False))])
            fig.update_layout(**layout("Mean welfare by decile, %d" % fy))
        elif tab == "gic":
            fig = go.Figure([go.Scatter(x=list(g["percentile"]), y=list(g["growth"]), name=s, mode="lines",
                                        line=dict(color=PALETTE[i % 10])) for i, (s, g) in enumerate(df.groupby("scenario", sort=False))])
            fig.update_layout(**layout("Growth incidence curve (% growth of welfare by percentile)"))
        elif tab == "labour" and grp:
            df = df[df["labtype"] == grp]
        info = safe(lambda: S.microsim_results(c, rid, "info"), {})
        rep = info.get("report")
        link = html.A("Excel report", href="/files/%s/%s/microsim/%s" % (c, rid, os.path.basename(rep))) if rep else ""
        parts = [html.Div(["Tier %s, survey year %s, reference year %s. " % (info.get("tier"), info.get("survey_year"),
                                                                           info.get("base_year")), link], className="msg")]
        if fig is not None:
            parts.append(html.Div(dcc.Graph(figure=fig), className="card"))
        parts.append(html.Div(dtable(df.round(4), "ms-table"), className="card"))
        return html.Div(parts)

    # ------------------------------------------------------------ calibration
    @app.callback(Output("cal-info", "children"), Output("cal-gdp", "figure"), Output("cal-solve", "data"),
                  Output("cal-solve", "columns"), Input("country", "value"), Input("cal-start", "n_clicks"))
    def cal_page(c, n):
        from dash import ctx
        if not c:
            return [no_update] * 4
        msg = ""
        if ctx.triggered_id == "cal-start":
            msg = st.start_job("calibrate", c)[1] + " - progress on the Run page. "
        cr = st.calib_run(c)
        if cr is None:
            return msg + "Not calibrated yet.", go.Figure(), [], []
        msg += "Calibration %s, %s; %s. Solves %s/%s optimal." % (cr.get("status"), cr.get("finished", ""), cr.get("message", ""),
                                                                 cr.get("solves", {}).get("optimal"), cr.get("solves", {}).get("total"))
        mac = st.rtable(c, "calib", "macro")
        fig = go.Figure()
        for i, ind in enumerate(("gdp_growth", "gdp_growth_target")):
            d = mac[mac["indicator"] == ind] if not mac.empty else mac
            if not d.empty:
                fig.add_trace(go.Scatter(x=list(d["year"]), y=list(d["value"]), name=ind, mode="lines+markers",
                                         line=dict(color=PALETTE[i], dash="solid" if i == 0 else "dot")))
        fig.update_layout(**layout("Real GDP growth (%): calibrated vs target"))
        sol = st.rtable(c, "calib", "solve")
        return msg, fig, sol.to_dict("records"), [{"name": x, "id": x} for x in sol.columns]


def pages_ms_metrics():
    from sdgsim.microsim import MS_METRICS
    return MS_METRICS

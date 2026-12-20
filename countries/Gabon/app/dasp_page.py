"""Distributive analysis (DASP): page, charts and callbacks. The analyses are computed by sdgsim/dasp_report.py after the
microsimulation; this page shows every analysis of dasp_index.csv (tables, curves, surfaces) and runs it with other options."""
import os

import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html, no_update

import state as st
from state import NAVY, PALETTE, S, fmt, safe

ALL = "(compare all)"
OPTS = [("line_factor", "Poverty line x", 1, 0.05), ("relative_line", "Relative line (x median)", 0.6, 0.05),
        ("partition", "Quantile groups", 5, 1), ("transfer_pct", "Transfer (% of line)", 1, 0.5), ("cutoff_k", "Poverty cut-off k", 0.4, 0.05)]
_C = {}


def page():
    import pages
    dd = lambda i, w: dcc.Dropdown(id=i, clearable=False, style={"width": w})      # noqa: E731
    return html.Div([
        pages.card("Distributive analysis (DASP)",
                   html.Div([html.Label("Run"), dd("da-run", 520), html.A("Excel report", id="da-report", href="", style={"display": "none"})], className="row"),
                   html.Div(id="da-info", className="msg"),
                   html.Details([
                       html.Summary("Options of the analysis"),
                       html.Div([html.Label("Year"), dd("da-year", 110)] +
                                sum([[html.Label(l), dcc.Input(id="da-o-" + k, type="number", value=v, step=s, min=0, style={"width": 70})]
                                     for k, l, v, s in OPTS], []) +
                                [html.Button("Run the analysis", id="da-start", className="btn"),
                                 html.Button("Show results", id="da-load", className="btn btn-grey")], className="row")]),
                   html.Div(id="da-msg", className="msg")),
        html.Div([html.Label("Module"), dd("da-module", 240), html.Label("Analysis"), dd("da-id", 520)], className="row"),
        html.Div([html.Label("Measure"), dd("da-variant", 340), html.Label("Scenario / year"), dd("da-dist", 340),
                  html.Label("Chart shows"), dd("da-col", 180)], className="row"),
        html.Div(id="da-body"),
    ])


def data(c, rid):
    """tables of the analysis of a run (cached until the files change)"""
    f = os.path.join(st.results_dir(c, rid), "microsim", "dasp_info.json")
    if not os.path.isfile(f):
        return None
    k = (f, os.path.getmtime(f))
    if _C.get("key") != k:
        _C.update({"d": {t: S.dasp_results(c, rid, t) for t in ("index", "tables", "curves", "notes", "info")}, "key": k})
    return _C["d"]


def uniq(x):
    return list(dict.fromkeys(x))


def layout(title, xt="", yt="", h=430):
    return dict(title=dict(text=title, font=dict(size=14, color=NAVY)), height=h, margin=dict(l=70, r=20, t=44, b=50), barmode="group",
                legend=dict(orientation="h", y=-0.2), xaxis=dict(title=xt, gridcolor="#eeeeee", zerolinecolor="#999999"),
                yaxis=dict(title=yt, gridcolor="#e5e5e5", zerolinecolor="#999999"), plot_bgcolor="#ffffff", paper_bgcolor="#ffffff",
                font=dict(family="Segoe UI, Arial", size=11))


def rgba(h, a):
    return "rgba(%d,%d,%d,%g)" % (int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16), a)


def bar(t, col, title):
    """bars of column `col` by row; one colour per distribution; confidence interval if the column has one"""
    fig = go.Figure()
    for i, d in enumerate(uniq(t["dist"])):
        p = t[t["dist"] == d].pivot_table(index="row", columns="col", values="value", sort=False, dropna=False).reindex(uniq(t["row"]))
        if col not in p:
            continue
        e = None
        if col == "Estimate" and {"LB", "UB"} <= set(p.columns):
            e = dict(type="data", array=p["UB"] - p[col], arrayminus=p[col] - p["LB"], color="#555555", thickness=1.2, width=4)
        fig.add_trace(go.Bar(x=[str(r) for r in p.index], y=p[col], name=d, marker_color=PALETTE[i % len(PALETTE)], error_y=e))
    fig.update_layout(**layout(title, "", col))
    fig.update_xaxes(type="category")
    fig.update_layout(showlegend=t["dist"].nunique() > 1)
    return fig


def lines(t, title, xl, yl, ref45):
    fig = go.Figure()
    ss = uniq(t["series"])
    for i, s in enumerate(ss):
        g, c = t[t["series"] == s], PALETTE[i % len(PALETTE)]
        if len(ss) <= 2 and g["lb"].notna().any():
            fig.add_trace(go.Scatter(x=list(g["x"]) + list(g["x"])[::-1], y=list(g["ub"]) + list(g["lb"])[::-1], fill="toself", mode="lines",
                                     fillcolor=rgba(c, 0.18), line=dict(width=0), name="95% confidence interval", hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=g["x"], y=g["y"], mode="lines", name=s, line=dict(color=c, width=2.2)))
    if ref45:
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="45 degrees", line=dict(color="#999999", dash="dot", width=1)))
    fig.update_layout(**layout(title, xl, yl))
    return fig


def heat(t, title, xl, yl):
    p = t.pivot_table(index="row", columns="col", values="value", sort=False, dropna=False)
    m = float(p.abs().max().max() or 1)
    fig = go.Figure(go.Heatmap(z=p.values, x=[float(v) for v in p.columns], y=[float(v) for v in p.index], zmid=0, zmin=-m, zmax=m,
                               colorscale=[[0, "#1F4E78"], [0.5, "#f7f7f7"], [1, "#C05000"]]))
    fig.update_layout(**layout(title, xl, yl))
    return fig


def body(D, i, v, dist, col):
    """chart, notes and table of one analysis"""
    from callbacks2 import dtable
    r = D["index"][D["index"]["id"] == i].iloc[0]
    q = D["curves" if r["kind"] == "curve" else "tables"]
    q = q[(q["id"] == i) & (q["variant"] == v)]
    if dist != ALL:
        q = q[q["dist"] == dist]
    if q.empty:
        return html.Div("no results", className="card")
    title = "%s - %s%s" % (r["title"], v, "" if dist in (ALL, v) else ", " + dist)
    if r["kind"] == "curve":
        fig = lines(q, title, r["xlab"], r["ylab"], r["ref45"] == 1)
        p = q.pivot_table(index="x", columns="series", values="y", sort=False, dropna=False)[uniq(q["series"])]
        if p.shape[1] == 1 and q["lb"].notna().any():
            p["LB"], p["UB"] = q["lb"].values, q["ub"].values
        p = p.reset_index().rename(columns={"x": r["xlab"] or "x"})
    elif r["kind"] == "surface":
        fig = heat(q, title, r["xlab"], r["ylab"])
        p = q.pivot_table(index="row", columns="col", values="value", sort=False, dropna=False).reset_index().rename(
            columns={"row": "%s (rows), %s (columns)" % (r["ylab"], r["xlab"].lower())})
    else:
        fig = bar(q, col, title)
        if dist == ALL:
            p = q[q["col"] == col].pivot_table(index="row", columns="dist", values="value", sort=False, dropna=False)
            p = p[uniq(q["dist"])].reset_index().rename(columns={"row": col})
        else:
            p = q.pivot_table(index="row", columns="col", values="value", sort=False, dropna=False)[uniq(q["col"])].reset_index().rename(columns={"row": ""})
    n = D["notes"]
    n = n[(n["id"] == i) & ((n["variant"] == v) | (n["variant"] == "")) & ((n["dist"] == dist) | (n["dist"] == "") | (dist == ALL))]
    txt = [html.P(t) for t in uniq(([r["note"]] if r["note"] else []) + list(n["text"]))]
    for c in p.columns:
        if p[c].dtype.kind == "f":
            p[c] = [fmt(float(x)) if abs(x) >= 1 or x == 0 else "" if x != x else "%.5g" % x for x in p[c]]
    p.columns = [c or " " for c in p.columns]
    return html.Div([html.Div(dcc.Graph(id="da-graph", figure=fig), className="card"),
                     html.Div([html.Div("DASP: " + r["command"], className="msg")] + txt, className="card"),
                     html.Div(dtable(p, "da-table"), className="card")])


def dists(D, i, v):
    r = D["index"][D["index"]["id"] == i].iloc[0]
    q = D["curves" if r["kind"] == "curve" else "tables"]
    ds = uniq(q[(q["id"] == i) & (q["variant"] == v)]["dist"])
    return ([ALL] if r["kind"] == "table" and len(ds) > 1 else []) + ds


def register(app):
    @app.callback(Output("da-run", "options"), Output("da-run", "value"), Input("country", "value"))
    def runs(c):
        if not c:
            return no_update, no_update
        rs = [r for r in st.sim_runs(c)]
        o = [{"label": "%s  [%s]%s" % (r["run_id"], ", ".join(r.get("scenarios", [])), "" if S.has_dasp(c, r["run_id"]) else "  - not analysed"),
              "value": r["run_id"]} for r in rs]
        first = [r["run_id"] for r in rs if S.has_dasp(c, r["run_id"])] or [r["run_id"] for r in rs]
        return o, first[0] if first else None

    @app.callback([Output("da-year", "options"), Output("da-year", "value")] + [Output("da-o-" + k, "value") for k, *_ in OPTS],
                  Input("da-run", "value"), State("country", "value"))
    def options(rid, c):
        o, years, year = {}, [], None
        if rid and c and S.can_dasp(c, rid):
            import json
            with open(os.path.join(st.results_dir(c, rid), "microsim", "dasp_meta.json"), encoding="utf-8") as h:
                years = json.load(h)["years"]
            year = years[-1]
        D = data(c, rid) if rid and c else None
        if D:
            o, year = D["info"].get("options", {}), D["info"]["year"]
        return [years, year] + [o.get(k, v) for k, _, v, _ in OPTS]

    @app.callback(Output("da-msg", "children"), Input("da-start", "n_clicks"), State("country", "value"), State("da-run", "value"),
                  State("da-year", "value"), *[State("da-o-" + k, "value") for k, *_ in OPTS], prevent_initial_call=True)
    def start(n, c, rid, year, *vals):
        if not n or not rid:
            return no_update
        if not S.can_dasp(c, rid):
            return "Run %s has no household results: run the microsimulation first (page Microsimulation)." % rid
        o = {k: v for (k, *_), v in zip(OPTS, vals) if v is not None}
        o["partition"] = max(2, min(20, int(o.get("partition", 5))))
        return st.start_job("dasp", c, run_id=rid, msopts=dict(o, year=year))[1] + " - progress on the Run page; press Show results when it is done"

    @app.callback(Output("da-module", "options"), Output("da-module", "value"), Output("da-info", "children"), Output("da-report", "href"),
                  Output("da-report", "style"), Input("da-run", "value"), Input("da-load", "n_clicks"), State("country", "value"),
                  State("da-module", "value"))
    def load(rid, _, c, cur):
        hide = {"display": "none"}
        D = data(c, rid) if rid and c else None
        if D is None:
            m = "No simulation run yet." if not rid else "This run has no distributive analysis yet. " + (
                "Open the options and press Run the analysis." if S.can_dasp(c, rid) else "Run the microsimulation first (page Microsimulation).")
            return [], None, m, "", hide
        i, ms = D["info"], uniq(D["index"]["module"])
        txt = "%s; %s households (%s). Reference year %s, analysis year %s; scenarios: %s. Poverty line %s (%s). Standard errors: sampling of the " \
              "households with their weights, without survey clusters and without the uncertainty of the model." % (
                  i["survey"], fmt(i["households"]), i["tier"], i["reference_year"], i["year"], ", ".join(i["scenarios"]), fmt(i["poverty_line"]), i["welfare_unit"])
        if i["tier"] == "synthetic":
            txt += " Synthetic households: results are illustrative."
        if i.get("failed"):
            txt += " Failed: " + "; ".join(i["failed"])
        rep = i.get("report")
        return (ms, cur if cur in ms else ms[0], txt, "/files/%s/%s/microsim/%s" % (c, rid, os.path.basename(rep)) if rep else "",
                {"marginLeft": 12} if rep else hide)

    @app.callback(Output("da-id", "options"), Output("da-id", "value"), Input("da-module", "value"), Input("da-run", "value"),
                  Input("da-load", "n_clicks"), State("country", "value"), State("da-id", "value"))
    def analyses(m, rid, _, c, cur):
        D = data(c, rid) if rid and c and m else None
        if D is None:
            return [], None
        x = D["index"][D["index"]["module"] == m]
        return [{"label": t, "value": i} for i, t in zip(x["id"], x["title"])], cur if cur in set(x["id"]) else x["id"].iloc[0]

    @app.callback(Output("da-variant", "options"), Output("da-variant", "value"), Input("da-id", "value"), Input("da-load", "n_clicks"),
                  State("da-run", "value"), State("country", "value"), State("da-variant", "value"))
    def variants(i, _, rid, c, cur):
        D = data(c, rid) if rid and c and i else None
        if D is None:
            return [], None
        vs = uniq(D["tables"][D["tables"]["id"] == i]["variant"]) or uniq(D["curves"][D["curves"]["id"] == i]["variant"])
        return vs, cur if cur in vs else vs[0]

    @app.callback(Output("da-dist", "options"), Output("da-dist", "value"), Output("da-col", "options"), Output("da-col", "value"),
                  Input("da-variant", "value"), State("da-id", "value"), State("da-run", "value"), State("country", "value"),
                  State("da-dist", "value"), State("da-col", "value"))
    def picks(v, i, rid, c, cd, cc):
        D = data(c, rid) if rid and c and i and v else None
        if D is None:
            return [], None, [], None
        ds = dists(D, i, v)
        r = D["index"][D["index"]["id"] == i].iloc[0]
        cols = uniq(D["tables"][(D["tables"]["id"] == i) & (D["tables"]["variant"] == v)]["col"]) if r["kind"] == "table" else []
        return ds, cd if cd in ds else ds[0], cols, cc if cc in cols else r["chart"] if r["chart"] in cols else cols[0] if cols else None

    @app.callback(Output("da-body", "children"), Input("da-dist", "value"), Input("da-col", "value"), Input("da-variant", "value"),
                  Input("da-id", "value"), Input("da-load", "n_clicks"), State("da-run", "value"), State("country", "value"))
    def show(dist, col, v, i, _, rid, c):
        D = data(c, rid) if rid and c and i and v and dist else None
        if D is None:
            return ""
        if v not in set(D["tables"][D["tables"]["id"] == i]["variant"]) | set(D["curves"][D["curves"]["id"] == i]["variant"]) or dist not in dists(D, i, v):
            return no_update        # the dropdowns are still changing
        return body(D, i, v, dist, col)

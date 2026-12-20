"""Page layouts of SDGSIM Studio (Dash). Callbacks are in app.py."""
from dash import dash_table, dcc, html

import dasp_page
from state import NAVY, TEAL, ACCOUNT_GROUPS, MODE_HELP

NAV = [("/", "Home"), ("/data", "Data"), ("/years", "Years"), ("/scenarios", "Scenarios"), ("/designer", "Shock designer"),
       ("/run", "Run"), ("/results", "Results"), ("/microsim", "Microsimulation"), ("/dasp", "Distribution (DASP)"), ("/calibration", "Calibration"),
       ("/help", "Help")]

DATA_TABS = [("info", "Country"), ("sam", "SAM"), ("workbooks", "Workbooks"), ("log", "Build log")]
RESULT_TABS = [("dashboard", "Dashboard"), ("macro", "Macro"), ("meso", "Meso"), ("gov", "Government"),
               ("sdg", "SDGs"), ("education", "Education"), ("poverty", "Poverty"), ("labour", "Labour"),
               ("compare", "Compare runs"), ("downloads", "Downloads")]
MS_TABS = [("summary", "Summary"), ("deciles", "Deciles"), ("gic", "Growth incidence"), ("labour", "Labour market"),
           ("income", "Income sources"), ("shocks", "CGE shocks")]


def table(id_, page_size=25, editable=False, **kw):
    return dash_table.DataTable(id=id_, page_size=page_size, editable=editable, sort_action="native",
                                filter_action="native" if not editable else "none",
                                style_table={"overflowX": "auto"},
                                style_header={"backgroundColor": NAVY, "color": "white", "fontWeight": "bold"},
                                style_cell={"fontFamily": "Segoe UI, Arial", "fontSize": 12, "padding": "3px 6px",
                                            "minWidth": 60, "maxWidth": 320, "whiteSpace": "normal"},
                                **kw)


def card(title, *children):
    return html.Div([html.H3(title, className="card-title")] + list(children), className="card")


def header():
    return html.Div([
        html.Div([html.Span("SDGSIM Studio", className="brand"), html.Span(" Python", className="brand-sub")]),
        html.Div([dcc.Link(l, href=u, className="nav-link", id="nav-" + (u.strip("/") or "home")) for u, l in NAV],
                 className="nav"),
        html.Div([html.Span("Country "), dcc.Dropdown(id="country", clearable=False, style={"width": 220})],
                 className="country-pick"),
    ], className="header")


def page_home():
    return html.Div([
        card("Status", table("home-status", page_size=20)),
        card("Quick actions",
             html.Button("Calibrate model", id="home-calibrate", className="btn"),
             dcc.Link(html.Button("Run scenarios", className="btn"), href="/run"),
             dcc.Link(html.Button("View results", className="btn"), href="/results"),
             html.Div(id="home-msg", className="msg")),
    ])


def page_data():
    return html.Div([
        dcc.Tabs(id="data-tab", value="info", children=[dcc.Tab(label=l, value=v) for v, l in DATA_TABS]),
        html.Div(id="data-info", children=[card("Country", table("data-info-table"))]),
        html.Div(id="data-sam", children=[card("Social accounting matrix (US$ million)",
            html.Div([dcc.Dropdown(id="sam-rows", options=ACCOUNT_GROUPS, multi=True, placeholder="row groups (all)",
                                   style={"minWidth": 300}),
                      dcc.Dropdown(id="sam-cols", options=ACCOUNT_GROUPS, multi=True, placeholder="column groups (all)",
                                   style={"minWidth": 300})], className="row"),
            table("sam-table", page_size=60, fixed_columns={"headers": True, "data": 1}),
            html.Div(id="sam-msg", className="msg"))]),
        html.Div(id="data-workbooks", children=[card("Input workbooks",
            dcc.Dropdown(id="sym-pick", placeholder="symbol", style={"width": 520}),
            html.Div(id="sym-info", className="msg"),
            table("sym-table", page_size=40))]),
        html.Div(id="data-log", children=[card("Dataset build log", html.Pre(id="build-log", className="log"))]),
    ])


def page_years():
    return html.Div([card("Simulation and report years",
        html.Div(id="years-base", className="msg"),
        html.Div([html.Label("Final year"), dcc.Dropdown(id="final-year", clearable=False, style={"width": 140}),
                  html.Label("First report year"), dcc.Dropdown(id="rep-first", clearable=False, style={"width": 140}),
                  html.Label("Last report year"), dcc.Dropdown(id="rep-last", clearable=False, style={"width": 140})],
                 className="row"),
        html.Div([html.Label("Poverty years"), dcc.Dropdown(id="pov-years", multi=True, style={"minWidth": 400})],
                 className="row"),
        html.Button("Save", id="years-save", className="btn"),
        html.Button("Restore dataset values", id="years-reset", className="btn btn-grey"),
        html.Div(id="years-msg", className="msg"))])


def page_scenarios():
    return html.Div([card("Scenarios",
        table("scen-table", page_size=30, row_selectable="single"),
        html.Div([dcc.Input(id="scen-name", placeholder="name", debounce=True, style={"width": 160}),
                  dcc.Input(id="scen-desc", placeholder="description", style={"width": 420}),
                  html.Button("New", id="scen-new", className="btn"),
                  html.Button("Copy selected", id="scen-copy", className="btn"),
                  html.Button("Rename selected", id="scen-rename", className="btn"),
                  html.Button("Activate / deactivate", id="scen-toggle", className="btn"),
                  html.Button("Delete selected", id="scen-delete", className="btn btn-red"),
                  dcc.Link(html.Button("Edit shocks", className="btn"), id="scen-edit-link", href="/designer")],
                 className="row"),
        html.Div(id="scen-msg", className="msg"),
        html.H4("Shocks of the selected scenario"), html.Pre(id="scen-shocks", className="log"))])


def page_designer():
    return html.Div([
        card("Shock designer",
             html.Div([html.Label("Scenario"), dcc.Dropdown(id="des-scen", clearable=False, style={"width": 220}),
                       html.Label("Parameter"), dcc.Dropdown(id="des-param", clearable=False, style={"width": 380})],
                      className="row"),
             html.Div(id="des-help", className="help"),
             html.Div([html.Label("Mode"), dcc.Dropdown(id="des-mode", clearable=False, style={"width": 120}),
                       html.Label("Items"), dcc.Dropdown(id="des-items", multi=True, style={"minWidth": 420})],
                      className="row"),
             html.Div([html.Label("Value"), dcc.Input(id="des-value", type="number", value=0, style={"width": 100}),
                       html.Label("From"), dcc.Dropdown(id="des-from", style={"width": 110}),
                       html.Label("To"), dcc.Dropdown(id="des-to", placeholder="last", style={"width": 110}),
                       html.Button("Add shock", id="des-add", className="btn"),
                       html.Button("Remove selected shock", id="des-remove", className="btn btn-red")], className="row"),
             table("des-shocks", page_size=20, row_selectable="single"),
             html.Div(id="des-msg", className="msg"),
             html.Div(" ".join(MODE_HELP.values()), className="help")),
        card("Items x years matrix (shock sizes by year)",
             html.Div("Edit the size of the shock of the chosen parameter for each item and year (empty = no shock). "
                      "Saving replaces the shocks of this parameter in the scenario by one by-year shock ('profile') per item.",
                      className="help"),
             html.Div([html.Label("Mode"), dcc.Dropdown(id="mat-mode", clearable=False, style={"width": 120}),
                       html.Button("Load matrix", id="mat-load", className="btn"),
                       html.Button("Save matrix", id="mat-save", className="btn")], className="row"),
             table("mat-table", page_size=60, editable=True, fixed_columns={"headers": True, "data": 1}),
             html.Div(id="mat-msg", className="msg")),
    ])


def page_run():
    return html.Div([
        card("Run scenarios",
             html.Div([html.Label("Scenarios"), dcc.Checklist(id="run-scens", inline=True, className="checks")]),
             html.Div([html.Label("Final year"), dcc.Dropdown(id="run-final", clearable=False, style={"width": 140}),
                       html.Button("Run", id="run-start", className="btn"),
                       html.Button("Calibrate model", id="run-calibrate", className="btn btn-grey"),
                       html.Button("Microsimulation of last run", id="run-ms", className="btn btn-grey"),
                       html.Button("Stop", id="run-stop", className="btn btn-red")], className="row"),
             html.Div(id="run-msg", className="msg")),
        card("Progress",
             html.Div(html.Div(id="run-bar", className="bar-fill"), className="bar"),
             html.Div(id="run-status", className="msg"),
             html.Pre(id="run-log", className="log")),
    ])


def page_results():
    return html.Div([
        html.Div([html.Label("Run"), dcc.Dropdown(id="res-run", clearable=False, style={"width": 520}),
                  html.Label("Display"), dcc.Dropdown(id="res-mode", value="level", clearable=False, style={"width": 220},
                      options=[{"label": "level", "value": "level"}, {"label": "% deviation from base", "value": "pct"},
                               {"label": "difference from base", "value": "diff"}]),
                  dcc.Checklist(id="res-allyears", options=[{"label": " all years in tables", "value": "all"}], value=[])],
                 className="row"),
        dcc.Tabs(id="res-tab", value="dashboard", children=[dcc.Tab(label=l, value=v) for v, l in RESULT_TABS]),
        html.Div([html.Label("Scenarios"), dcc.Dropdown(id="res-scens", multi=True, style={"minWidth": 400}),
                  html.Label("Indicator"), dcc.Dropdown(id="res-ind", style={"minWidth": 340}),
                  html.Label("Item"), dcc.Dropdown(id="res-item", style={"minWidth": 220})], className="row", id="res-filters"),
        html.Div(id="res-body"),
    ])


def page_microsim():
    return html.Div([
        card("Microsimulation",
             html.Div(id="ms-info", className="msg"),
             html.Div([html.Label("Run"), dcc.Dropdown(id="ms-run", clearable=False, style={"width": 520}),
                       html.Button("Run microsimulation", id="ms-start", className="btn")], className="row"),
             html.Div([html.Label("Iterations"), dcc.Input(id="ms-iter", type="number", min=1, max=50, style={"width": 70}),
                       html.Label("Seed"), dcc.Input(id="ms-seed", type="number", style={"width": 120}),
                       dcc.Checklist(id="ms-opts", inline=True, options=[
                           {"label": " occupational choice", "value": "occupational_choice"},
                           {"label": " wage recalibration", "value": "wage_recalibration"},
                           {"label": " price effects", "value": "price_effects"},
                           {"label": " macro consistency", "value": "macro_consistency"}]),
                       html.Button("Save options", id="ms-save", className="btn btn-grey")], className="row"),
             html.Div(id="ms-msg", className="msg")),
        dcc.Tabs(id="ms-tab", value="summary", children=[dcc.Tab(label=l, value=v) for v, l in MS_TABS]),
        html.Div([html.Label("Group / metric"), dcc.Dropdown(id="ms-group", style={"width": 220}),
                  dcc.Dropdown(id="ms-metric", style={"width": 300})], className="row"),
        html.Div(id="ms-body"),
    ])


def page_calibration():
    return html.Div([
        card("Calibration (base run)",
             html.Div(id="cal-info", className="msg"),
             html.Button("Calibrate model", id="cal-start", className="btn")),
        card("GDP growth: target and calibrated", dcc.Graph(id="cal-gdp")),
        card("Solve statistics", table("cal-solve", page_size=30)),
    ])


def page_help():
    return html.Div([card("Help", dcc.Markdown(HELP_MD))])


HELP_MD = """
**SDGSIM Studio (Python)** is the user interface of the SDGSIM model: a dynamic-recursive computable general
equilibrium model with an SDG module (MAMS family), solved year by year as a mixed complementarity problem.

1. **Data** - country information, the SAM and every symbol of the input workbooks (`datasets/`).
2. **Years** - final simulation year, report years and poverty years (`settings.json`).
3. **Calibration** - the base run: TFP is calibrated to the GDP growth targets, then the reference path is solved
   with fixed TFP. Results in `results/calib/`. Recalibrate after changing the data or the final year.
4. **Scenarios / Shock designer** - define scenarios as lists of shocks (parameter, items, mode, value, years) or as
   an items x years matrix of shock sizes. Saved in `scenarios.json`.
5. **Run** - solves the base and the chosen scenarios; results in `results/<run_id>/` (CSV tables). The
   microsimulation runs after the scenarios when enabled in the settings.
6. **Results** - dashboard, tables and charts by indicator, comparison of runs, downloads.
7. **Microsimulation** - household-level poverty and inequality from the run (survey micro data or synthetic).
8. **Distribution (DASP)** - the distributive analysis that follows the microsimulation: 47 analyses in 12 modules (inequality,
   poverty, Lorenz / FGT / quantile / density curves, decompositions, dominance, polarization, pro-poor growth, targeting,
   elasticities, progressivity and incidence, multidimensional poverty and inequality) with standard errors, charts and an Excel
   report. Method: DASP (Araar and Duclos), translated from the R package daspr.

Python API: `import sdgsim as S; S.calibrate("Uganda"); rid = S.run("Uganda", ["health+"]); S.results("Uganda", rid, "macro")`.
"""


def layout_for(path):
    return {"/": page_home, "/home": page_home, "/data": page_data, "/years": page_years, "/scenarios": page_scenarios,
            "/designer": page_designer, "/run": page_run, "/results": page_results, "/microsim": page_microsim,
            "/dasp": dasp_page.page, "/calibration": page_calibration, "/help": page_help}.get(path, page_home)()

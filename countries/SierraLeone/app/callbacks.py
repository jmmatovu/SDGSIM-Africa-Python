"""Callbacks of the scenario manager, shock designer, results, microsimulation and calibration pages."""
import copy
import re

from dash import Input, Output, State, ctx, no_update

import state as st
from state import S, safe, fmt, ECONWIDE

NAME_RE = re.compile(r"^[A-Za-z0-9+_\-]{1,30}$")


def _cat():
    return {x["id"]: x for x in S.shock_catalog()}


def _sim_years(c):
    info = safe(lambda: S.country_info(c), {})
    return [y for y in info.get("years", []) if y > info.get("base_year", 0)]


def register(app):
    _reg_scen(app)
    _reg_designer(app)
    import callbacks2
    callbacks2.register(app)
    import dasp_page
    dasp_page.register(app)


# ================================================================== scenario manager
def _reg_scen(app):
    @app.callback(Output("scen-table", "data"), Output("scen-table", "columns"), Output("scen-msg", "children"),
                  Output("scen-version", "data"),
                  Input("country", "value"), Input("scen-new", "n_clicks"), Input("scen-copy", "n_clicks"),
                  Input("scen-rename", "n_clicks"), Input("scen-toggle", "n_clicks"), Input("scen-delete", "n_clicks"),
                  State("scen-table", "selected_rows"), State("scen-table", "data"), State("scen-name", "value"),
                  State("scen-desc", "value"), State("scen-version", "data"))
    def scen_table(c, _n, _c, _r, _t, _d, sel, data, name, desc, ver):
        if not c:
            return [], [], "", ver
        msg = ""
        t = ctx.triggered_id
        if t in ("scen-new", "scen-copy", "scen-rename", "scen-toggle", "scen-delete"):
            v = S.scenarios(c)
            cur = data[sel[0]]["name"] if sel and data and sel[0] < len(data) else None
            try:
                if t in ("scen-new", "scen-copy", "scen-rename"):
                    if not name or not NAME_RE.match(name):
                        raise ValueError("name: 1-30 characters A-Z a-z 0-9 + _ -")
                    if any(s["name"] == name for s in v):
                        raise ValueError("scenario %s exists" % name)
                if t == "scen-new":
                    v.append({"name": name, "description": desc or "", "active": True, "shocks": []})
                    msg = "scenario %s created - add shocks in the Shock designer" % name
                else:
                    if cur is None:
                        raise ValueError("select a scenario first")
                    s = next(s for s in v if s["name"] == cur)
                    if t == "scen-copy":
                        s2 = copy.deepcopy(s)
                        s2["name"] = name
                        s2["description"] = desc or s.get("description", "")
                        v.append(s2)
                        msg = "%s copied to %s" % (cur, name)
                    elif cur == "base" and t in ("scen-rename", "scen-delete", "scen-toggle"):
                        raise ValueError("the base scenario cannot be renamed, deleted or deactivated")
                    elif t == "scen-rename":
                        s["name"] = name
                        if desc:
                            s["description"] = desc
                        msg = "%s renamed to %s" % (cur, name)
                    elif t == "scen-toggle":
                        s["active"] = not (s.get("active", True) is True)
                        msg = "%s %s" % (cur, "activated" if s["active"] else "deactivated")
                    elif t == "scen-delete":
                        v = [x for x in v if x["name"] != cur]
                        msg = "%s deleted" % cur
                S.save_scenarios(c, v)
                ver = (ver or 0) + 1
            except Exception as e:      # noqa: BLE001
                msg = "Error: %s" % e
        v = safe(lambda: S.scenarios(c), [])
        rows = [{"name": s["name"], "active": "yes" if s.get("active", True) is True else "no",
                 "shocks": len(s.get("shocks", [])), "description": s.get("description", "")} for s in v]
        cols = [{"name": x, "id": x} for x in ("name", "active", "shocks", "description")]
        return rows, cols, msg, ver

    @app.callback(Output("scen-shocks", "children"), Output("scen-edit-link", "href"),
                  Input("scen-table", "selected_rows"), State("scen-table", "data"), State("country", "value"))
    def scen_shocks(sel, data, c):
        if not sel or not data or sel[0] >= len(data):
            return "", "/designer"
        nm = data[sel[0]]["name"]
        s = next((s for s in safe(lambda: S.scenarios(c), []) if s["name"] == nm), None)
        if s is None:
            return "", "/designer"
        txt = "\n".join(st.shock_text(x) for x in s.get("shocks", [])) or "(no shocks)"
        return txt, "/designer?scenario=" + nm


# ================================================================== shock designer
def _reg_designer(app):
    @app.callback(Output("des-scen", "options"), Output("des-scen", "value"), Output("des-param", "options"),
                  Output("des-param", "value"), Output("des-from", "options"), Output("des-to", "options"),
                  Output("des-from", "value"),
                  Input("country", "value"), State("url", "search"))
    def des_init(c, search):
        if not c:
            return [no_update] * 7
        names = [s["name"] for s in safe(lambda: S.scenarios(c), []) if s["name"] != "base"]
        want = None
        if search:
            m = re.search(r"scenario=([^&]+)", search)
            want = m.group(1) if m else None
        scen = want if want in names else (names[0] if names else None)
        params = [{"label": "%s - %s" % (x["id"], x["label"]), "value": x["id"]} for x in S.shock_catalog()]
        yrs = _sim_years(c)
        return names, scen, params, "tfp", yrs, yrs, (2025 if 2025 in yrs else (yrs[0] if yrs else None))

    @app.callback(Output("des-mode", "options"), Output("des-mode", "value"), Output("des-items", "options"),
                  Output("des-items", "value"), Output("des-help", "children"), Output("mat-mode", "options"),
                  Output("mat-mode", "value"),
                  Input("des-param", "value"), State("country", "value"))
    def des_param(p, c):
        if not p or not c:
            return [no_update] * 7
        x = _cat()[p]
        items = safe(lambda: S.domain_items(c, x["domain"]), []) if x["domain"] else []
        hlp = "%s (%s). %s" % (x["label"], x["unit"], x["description"])
        return x["modes"], x["modes"][0], items, [], hlp, x["modes"], x["modes"][0]

    @app.callback(Output("des-shocks", "data"), Output("des-shocks", "columns"), Output("des-msg", "children"),
                  Output("des-shocks", "selected_rows"),
                  Input("des-scen", "value"), Input("des-add", "n_clicks"), Input("des-remove", "n_clicks"),
                  Input("mat-msg", "children"),
                  State("country", "value"), State("des-param", "value"), State("des-mode", "value"),
                  State("des-items", "value"), State("des-value", "value"), State("des-from", "value"),
                  State("des-to", "value"), State("des-shocks", "selected_rows"))
    def des_shocks(scen, _a, _r, _m, c, p, mode, items, val, fr, to, sel):
        if not c or not scen:
            return [], [], "", []
        msg = ""
        t = ctx.triggered_id
        v = S.scenarios(c)
        s = next((s for s in v if s["name"] == scen), None)
        if s is None:
            return [], [], "unknown scenario", []
        if t == "des-add":
            try:
                x = _cat()[p]
                if x["domain"] and not items:
                    raise ValueError("choose at least one item")
                if val is None:
                    raise ValueError("value required")
                if fr is None:
                    raise ValueError("start year required")
                if to is not None and to < fr:
                    raise ValueError("end year before start year")
                s.setdefault("shocks", []).append({"param": p, "items": list(items or []), "mode": mode,
                                                   "value": float(val), "from": int(fr), "to": None if to is None else int(to)})
                S.save_scenarios(c, v)
                msg = "shock added to %s" % scen
            except Exception as e:      # noqa: BLE001
                msg = "Error: %s" % e
        elif t == "des-remove":
            if sel and sel[0] < len(s.get("shocks", [])):
                del s["shocks"][sel[0]]
                S.save_scenarios(c, v)
                msg = "shock removed"
            else:
                msg = "select a shock first"
        rows = [{"#": i + 1, "param": x.get("param", ""), "items": ", ".join(map(str, x.get("items", []))) or ECONWIDE,
                 "mode": x.get("mode", ""), "value": fmt(float(x.get("value", 0) or 0)), "from": x.get("from", ""),
                 "to": x.get("to") if x.get("to") not in (None, "") else "last",
                 "profile": " ".join("%s:%s" % (k, fmt(float(w))) for k, w in sorted((x.get("profile") or {}).items()))}
                for i, x in enumerate(s.get("shocks", []))]
        cols = [{"name": k, "id": k} for k in ("#", "param", "items", "mode", "value", "from", "to", "profile")]
        return rows, cols, msg, []

    @app.callback(Output("mat-table", "data"), Output("mat-table", "columns"), Output("mat-msg", "children"),
                  Input("mat-load", "n_clicks"), Input("mat-save", "n_clicks"), Input("des-param", "value"),
                  Input("des-scen", "value"),
                  State("mat-table", "data"), State("mat-mode", "value"), State("country", "value"))
    def matrix(_l, _s, p, scen, data, mode, c):
        if not c or not scen or not p:
            return [], [], ""
        x = _cat()[p]
        yrs = _sim_years(c)
        items = (safe(lambda: S.domain_items(c, x["domain"]), []) if x["domain"] else []) or [ECONWIDE]
        v = S.scenarios(c)
        s = next((s for s in v if s["name"] == scen), None)
        if s is None:
            return [], [], "unknown scenario"
        msg = ""
        if ctx.triggered_id == "mat-save":
            try:
                new = []
                for r in data or []:
                    it = r["item"]
                    prof = {}
                    for y in yrs:
                        cell = r.get(str(y))
                        if cell in (None, ""):
                            continue
                        prof[str(y)] = float(str(cell).replace(",", ""))
                    if not prof:
                        continue
                    ys = sorted(int(k) for k in prof)
                    new.append({"param": p, "items": [] if it == ECONWIDE else [it], "mode": mode,
                                "value": prof[str(ys[0])], "from": ys[0], "to": ys[-1], "profile": prof})
                s["shocks"] = [z for z in s.get("shocks", []) if z.get("param") != p] + new
                S.save_scenarios(c, v)
                msg = "matrix saved: %d by-year shock(s) of %s in %s (mode %s)" % (len(new), p, scen, mode)
            except Exception as e:      # noqa: BLE001
                return no_update, no_update, "Error: %s" % e
        M = {(it, y): "" for it in items for y in yrs}
        for z in s.get("shocks", []):
            if z.get("param") != p:
                continue
            its = z.get("items") or [ECONWIDE]
            prof = z.get("profile") or {}
            fr = int(z.get("from") or yrs[0])
            to = z.get("to")
            to = yrs[-1] if to in (None, "") else int(to)
            for it in its:
                for y in yrs:
                    if prof:
                        if str(y) in prof:
                            M[(it, y)] = prof[str(y)]
                    elif fr <= y <= to:
                        M[(it, y)] = z.get("value", 0)
        rows = [dict({"item": it}, **{str(y): M.get((it, y), "") for y in yrs}) for it in items]
        cols = [{"name": "item", "id": "item", "editable": False}] + [{"name": str(y), "id": str(y)} for y in yrs]
        return rows, cols, msg or "%d items x %d years; values in the unit of the parameter (mode %s)" % (len(items), len(yrs), mode)

"""Public API of package sdgsim (API.md). All file paths go through country_dir(c) (data.py)."""
import copy
import json
import os
import time
from datetime import datetime

import pandas as pd

from . import data as _data
from .calib import prepare
from .calib2 import calibrate_params
from .calib_sdg import calibrate_sdg
from .closure import base_rules
from .data import country_dir, datadir, getset, load_data, single_country_dir, root_dir
from .dynamics import base_from_ref0, calibrate_model, new_run, solve_run
from .microsim import microsim
from .poverty import poverty_calib
from .reports import COLUMNS, report_tables
from .scenarios import apply_shocks


def countries():
    """Country folders (multi-country layout) or the single country (single-country mode)."""
    sc = single_country_dir()
    if sc is not None:
        return [os.path.basename(sc)]
    d = os.path.join(root_dir(), "countries")
    if not os.path.isdir(d):
        return []
    return sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x)) and not x.startswith(".")
                  and os.path.isdir(os.path.join(d, x, "datasets")))


_NAMES = {"CotedIvoire": "Cote d'Ivoire", "DRCongo": "DR Congo", "CentralAfricanRep": "Central African Republic",
          "SierraLeone": "Sierra Leone", "SouthAfrica": "South Africa", "BurkinaFaso": "Burkina Faso",
          "EquatorialGuinea": "Equatorial Guinea"}


def country_info(c):
    """name, iso, dataset, base_year, years, survey, gdp_usd_mn, population, n_accounts."""
    D = load_data(c)
    t2 = list(getset(D, "t2"))
    S = D.pars["sam"]
    accs = set(k[0] for k in S.d) | set(k[1] for k in S.d)
    h, c_, gov, row = (list(getset(D, n)) for n in ("h", "c", "insgov", "insrow"))
    inv = list(getset(D, "inv")) + list(getset(D, "dstk"))

    def sm(r, cc):
        return sum(S[i, j] for i in r for j in cc)
    gdp = sm(c_, h) + sm(c_, gov) + sm(c_, inv) + sm(c_, row) - sm(row, c_)
    by = int(t2[0]) if t2 else 0
    pop = D.pars["pop0"]["total", str(by)] if "pop0" in D.pars else float("nan")
    hs = "household survey" if ("hhsurvey" in D.pars and not D.pars["hhsurvey"].isempty()) else None
    return {"name": _NAMES.get(c, c), "iso": D.iso, "dataset": "%s%d" % (c, by), "base_year": by,
            "years": [int(x) for x in t2], "survey": hs, "gdp_usd_mn": round(gdp, 1), "population": pop,
            "n_accounts": len(accs)}


def _default_settings(c):
    D = load_data(c)
    t2 = [int(x) for x in getset(D, "t2")]
    rf = t2[0] if getset(D, "tminrep").isempty() else int(getset(D, "tminrep").first())
    rl = t2[-1] if getset(D, "tmaxrep").isempty() else int(getset(D, "tmaxrep").first())
    return {"final_year": t2[-1], "rep_first": rf, "rep_last": rl, "pov_years": sorted(set([t2[0], t2[-1]] + ([2030] if t2[0] < 2030 < t2[-1] else []))),
            "microsim_after_run": True,
            "microsim": {"iterations": 5, "seed": 20240101, "occupational_choice": True, "wage_recalibration": True,
                         "price_effects": True, "macro_consistency": True, "years": "default", "dasp": True}}


def microsim_options(st):
    """Keyword options of microsim() from the settings of a country."""
    m = st.get("microsim", {})
    yrs = m.get("years", "default")
    return dict(iterations=int(m.get("iterations", 5)), seed=int(m.get("seed", 20240101)),
                occupational_choice=m.get("occupational_choice", True) is True,
                wage_recalibration=m.get("wage_recalibration", True) is True,
                price_effects=m.get("price_effects", True) is True,
                macro_consistency=m.get("macro_consistency", True) is True,
                years=None if yrs in ("default", None) else "all" if yrs == "all" else [int(y) for y in yrs],
                dasp=m.get("dasp", True) is True, dasp_options=m.get("dasp_options"))


def _readjson(f):
    with open(f, encoding="utf-8") as io:
        return json.load(io)


def _writejson(f, d):
    with open(f, "w", encoding="utf-8") as io:
        json.dump(d, io, indent=1)


def settings(c):
    """Settings of a country (settings.json merged over the defaults)."""
    d = _default_settings(c)
    f = os.path.join(country_dir(c), "settings.json")
    if os.path.isfile(f):
        d.update(_readjson(f))
    return d


def save_settings(c, d):
    _writejson(os.path.join(country_dir(c), "settings.json"), d)


_BASE_SCEN = {"name": "base", "description": "business as usual", "active": True, "shocks": []}


def scenarios(c):
    """Scenarios of a country (scenarios.json; created with a single 'base' scenario if missing)."""
    f = os.path.join(country_dir(c), "scenarios.json")
    if not os.path.isfile(f):
        v = [copy.deepcopy(_BASE_SCEN)]
        save_scenarios(c, v)
        return v
    v = _readjson(f)
    if not any(s.get("name", "") == "base" for s in v):
        v.insert(0, copy.deepcopy(_BASE_SCEN))
    return v


def save_scenarios(c, v):
    if not any(s["name"] == "base" for s in v):
        raise ValueError("scenario 'base' is required")
    _writejson(os.path.join(country_dir(c), "scenarios.json"), v)


# ------------------------------------------------------------------ calibration cache (per Python session)
class CountryBase:
    def __init__(self, C, Rref, infos, P, L0, PC, stamp):
        self.C, self.Rref, self.infos, self.P, self.L0, self.PC, self.stamp = C, Rref, infos, P, L0, PC, stamp


_CACHE = {}


def _datastamp(c):
    d = datadir(c)
    return max(os.path.getmtime(os.path.join(d, f)) for f in os.listdir(d))


def get_base(c, progress=None, force=False):
    """Calibrate (or take from the session cache) country c."""
    progress = progress or (lambda m, f: None)
    st = _datastamp(c)
    if not force and c in _CACHE and _CACHE[c].stamp == st:
        return _CACHE[c]
    progress("Reading data of %s" % c, 0.0)
    D = load_data(c)
    C = prepare(D)
    calibrate_params(C)
    if C.sdgmodel:
        calibrate_sdg(C)
    Rref, R1, infos = calibrate_model(C, progress=lambda m, f: progress(m, 0.02 + 0.9 * f))
    P, L0 = base_from_ref0(Rref)
    P.mpcapgov = C.mpcapgov0.copy()
    P.mtfp = C.mtfp0.copy()
    PC = poverty_calib(C, Rref.L)
    b = CountryBase(C, Rref, infos, P, L0, PC, st)
    _CACHE[c] = b
    return b


def _years_to(C, fy):
    return [t for t in C.t.els if int(t) <= fy]


def _write_tables(d, tabs):
    for n, df in tabs.items():
        df.to_csv(os.path.join(d, n + ".csv"), index=False)


def _now():
    return datetime.now().isoformat(timespec="milliseconds")


def calibrate(c, progress=None):
    """Base run / calibration (TFP calibrated to the GDP growth targets, then the reference path with fixed TFP);
    writes <country>/results/calib/ (tables of the reference path ref0, run.json)."""
    progress = progress or (lambda m, f: None)
    t0 = _now()
    d_ = os.path.join(country_dir(c), "results", "calib")
    os.makedirs(d_, exist_ok=True)
    d = {"run_id": "calib", "country": c, "scenarios": ["base"], "started": t0}
    try:
        b = get_base(c, progress=progress, force=True)
        C = b.C
        yrs = list(C.t.els)
        n = len(yrs)
        tabs = report_tables("base", b.Rref, yrs, b.infos[-n:], b.PC, gdptarget=True)
        cal = [("calibration", int(i.year), i.status, i.iterations, i.residual, i.seconds) for i in b.infos[:-n]]
        tabs["solve"] = pd.concat([pd.DataFrame(cal, columns=COLUMNS["solve"]), tabs["solve"]], ignore_index=True)
        _write_tables(d_, tabs)
        nopt = sum(i.status == "Optimal" for i in b.infos)
        d.update({"years": [int(yrs[0]), int(yrs[-1])], "finished": _now(), "status": "OK",
                  "message": "calibration: base-year residual %.1e; SAM balancing sumabsdef %.1e"
                             % (b.infos[0].residual0, C.sumabsdef),
                  "solves": {"total": len(b.infos), "optimal": nopt}})
        progress("Calibration finished", 1.0)
    except Exception as e:
        d.update({"finished": _now(), "status": "FAILED", "message": str(e), "solves": {"total": 0, "optimal": 0}})
        _writejson(os.path.join(d_, "run.json"), d)
        raise
    _writejson(os.path.join(d_, "run.json"), d)
    return d


def run(c, scenario_names, final_year=None, progress=None):
    """Solve the base and the chosen scenarios year by year; writes <country>/results/<run_id>/. Returns run_id."""
    progress = progress or (lambda m, f: None)
    st = settings(c)
    allsc = scenarios(c)
    names = list(dict.fromkeys(["base"] + list(scenario_names)))
    sel = []
    for n in names:
        s = next((s for s in allsc if s["name"] == n), None)
        if s is None:
            raise ValueError("unknown scenario %s" % n)
        sel.append(s)

    def newid():
        rid = datetime.now().strftime("%Y%m%d-%H%M%S")
        return rid, os.path.join(country_dir(c), "results", rid)
    rid, d_ = newid()
    while os.path.isdir(d_):
        time.sleep(1)
        rid, d_ = newid()
    os.makedirs(d_)
    d = {"run_id": rid, "country": c, "scenarios": names, "started": _now(), "finished": "", "status": "RUNNING",
         "message": "", "solves": {"total": 0, "optimal": 0}}
    _writejson(os.path.join(d_, "run.json"), d)
    ntot = nopt = 0
    try:
        b = get_base(c, progress=lambda m, f: progress(m, 0.3 * f))
        C = b.C
        fy = int(st["final_year"]) if final_year is None else int(final_year)
        fy = min(fy, int(C.t.last()))
        yrs = _years_to(C, fy)
        d["years"] = [int(yrs[0]), fy]
        tabs = {}
        rules0 = base_rules(C)
        for si, s in enumerate(sel):
            nm = str(s["name"])
            P, rules, sim = apply_shocks(C, b.P, b.L0, rules0, s.get("shocks", []), fy)
            R = new_run(C, P, b.L0, rules, sim=sim)
            frac0 = 0.3 + 0.7 * si / len(sel)
            infos = solve_run(R, yrs, label="Scenario %s:" % nm, stop_on_fail=False,
                              progress=lambda m, f, frac0=frac0: progress(m, frac0 + 0.7 * f / len(sel)))
            ntot += len(infos)
            nopt += sum(i.status == "Optimal" for i in infos)
            k = next((j for j, i in enumerate(infos) if i.status != "Optimal"), None)
            ry = yrs if k is None else yrs[:k]          # years after a failed solve are not reported
            for n, df in report_tables(nm, R, ry, infos, b.PC).items():
                tabs[n] = pd.concat([tabs[n], df], ignore_index=True) if n in tabs else df
        _write_tables(d_, tabs)
        d["status"] = "OK" if nopt == ntot else "FAILED"
        d["message"] = "all solves optimal" if nopt == ntot else \
            "%d solve(s) failed; results reported up to the year before the first failure" % (ntot - nopt)
        if st.get("microsim_after_run", True) is True:
            try:
                microsim(c, rid, progress=lambda m, f: progress("Microsimulation: " + m, 0.99), **microsim_options(st))
                d["microsim"] = "OK"
            except Exception as e:      # noqa: BLE001
                d["microsim"] = "FAILED: %s" % e
    except Exception as e:
        d.update({"status": "FAILED", "message": str(e), "finished": _now(), "solves": {"total": ntot, "optimal": nopt}})
        _writejson(os.path.join(d_, "run.json"), d)
        raise
    d["finished"] = _now()
    d["solves"] = {"total": ntot, "optimal": nopt}
    _writejson(os.path.join(d_, "run.json"), d)
    progress("Run %s finished" % rid, 1.0)
    return rid


def runs(c):
    """run.json of every run of country c, newest first."""
    rd = os.path.join(country_dir(c), "results")
    if not os.path.isdir(rd):
        return []
    out = []
    for r in os.listdir(rd):
        f = os.path.join(rd, r, "run.json")
        if os.path.isfile(f):
            try:
                out.append(_readjson(f))
            except Exception:       # noqa: BLE001
                pass
    out.sort(key=lambda d: str(d.get("started", "")), reverse=True)
    return out


def results(c, run_id, table):
    """Result table of a run (macro, meso, gov, sdg, education, poverty, labour, solve, microlink)."""
    f = os.path.join(country_dir(c), "results", run_id, "%s.csv" % table)
    if not os.path.isfile(f):
        raise FileNotFoundError("no table %s in run %s of %s" % (table, run_id, c))
    return pd.read_csv(f, keep_default_na=False, na_values=["", "NaN", "nan"],
                       dtype={k: str for k in ("scenario", "indicator", "group", "item", "cycle", "household", "factor",
                                                "status", "var")})

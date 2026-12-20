"""Distributive analysis (DASP) of the simulated households: runs all modules of dasp.py on the results of the microsimulation.

Input  (written by the microsimulation in its result folder):
    dasp_data.csv      one row per household: area, region, household size, weight, poverty line, budget shares and, for every
                       scenario and year, the welfare "y|scenario|year" and (surveys with persons) the income by source
    dasp_weights.csv   population growth factor by scenario, year and household type
    dasp_meta.json     country, survey, years, scenarios
Output (same folder):
    dasp_index.csv     the analyses: id, module, command, title, kind (table / curve / surface), axis titles, chart column, note
    dasp_tables.csv    id, variant, dist, row, col, value
    dasp_curves.csv    id, variant, dist, series, x, y, lb, ub
    dasp_notes.csv     id, variant, dist, text (for example the conclusion of a dominance test)
    dasp_info.csv, dasp_info.json, SDGSIM-DASP-<tag>.xlsx (tables and charts)"""
import csv
import json
import math
import os
import time
from datetime import datetime

import numpy as np
import pandas as pd

from . import dasp as P

MODULES = ["Inequality", "Poverty", "Curves", "Decomposition", "Dominance", "Polarization", "Pro-poor growth", "Targeting",
           "Poverty elasticities", "Progressivity and incidence", "Tools", "Multidimensional"]
OPTIONS = {"year": None, "scenarios": None, "modules": None, "line_factor": 1.0, "epsilon": [0.5, 1.0], "theta": [0, 1, 2],
           "relative_line": 0.6, "der_alpha": [0.5, 1.0], "partition": 5, "transfer_pct": 1.0, "cutoff_k": 0.4, "grid": 50}
CONS = [("food", "Food"), ("hlthedu", "Health and education"), ("housing", "Housing and energy"), ("durables", "Durables"), ("other", "Other")]
INC = [("wage", "Wages"), ("farm", "Farm income"), ("se", "Non-farm self-employment"), ("oth", "Other income")]

# id: module, DASP commands, title, kind, x axis, y axis, 45-degree line, chart column of a table, note
CATALOG = [
    ("ineq", "Inequality", "igini, iatkinson, ientropy, icvar", "Inequality indices", "table", "", "", 0, "Estimate", ""),
    ("ineq_grp", "Inequality", "igini, ientropy", "Inequality by population group", "table", "", "", 0, "Estimate", ""),
    ("conc", "Inequality", "igini (ranking variable)", "Concentration coefficients of income sources and consumption groups", "table", "", "", 0,
     "Estimate", "Households are ranked by total welfare.  A negative coefficient means that the poor receive more than the rich."),
    ("pov", "Poverty", "ifgt, iwatts, isst", "Poverty indices", "table", "", "", 0, "Estimate",
     "Relative poverty lines are estimated from the sample; their standard errors include the uncertainty of the line."),
    ("pov_grp", "Poverty", "ifgt, iwatts, isst", "Poverty by population group", "table", "", "", 0, "Estimate", ""),
    ("lorenz", "Curves", "clorenz", "Lorenz curves", "curve", "Cumulated population share", "Cumulated welfare share", 1, "", ""),
    ("glorenz", "Curves", "clorenz (generalized, absolute)", "Generalized and absolute Lorenz curves", "curve", "Cumulated population share", "Welfare", 0, "", ""),
    ("cconc", "Curves", "clorenz (ranking variable)", "Concentration curves of income sources and consumption groups", "curve",
     "Population share, ranked by welfare", "Cumulated share", 1, "", ""),
    ("cfgt", "Curves", "cfgt", "FGT curves (poverty for every poverty line)", "curve", "Poverty line", "FGT index", 0, "", ""),
    ("cquantile", "Curves", "cquantile", "Quantile curves (Pen's parade)", "curve", "Percentile", "Welfare", 0, "", ""),
    ("cdensity", "Curves", "cdensity", "Density of welfare", "curve", "Welfare", "Density", 0, "", "Gaussian kernel."),
    ("ccdf", "Curves", "ccdf", "Cumulative distribution of welfare", "curve", "Welfare", "Population share below", 0, "", ""),
    ("dfgt", "Decomposition", "dfgt_group", "FGT poverty by groups: contributions", "table", "", "", 0, "Rel.Contr%", ""),
    ("dent", "Decomposition", "dentropy_group", "Generalized entropy: within and between groups", "table", "", "", 0, "Rel.Contr%", ""),
    ("dgini", "Decomposition", "dgini_group", "Gini by groups: within, between, overlap", "table", "", "", 0, "Rel.Contr%", ""),
    ("dsrc", "Decomposition", "dgini_source", "Gini by income source and consumption group", "table", "", "", 0, "Rel.Contr%", ""),
    ("dtc", "Decomposition", "dtcpov", "Transient and chronic poverty over the simulated years", "table", "", "", 0, "Estimate",
     "The periods are the simulated years of the same households along the scenario (not an observed panel)."),
    ("dompov", "Dominance", "dompov, dicfgt", "Poverty dominance: difference of FGT curves", "curve", "Poverty line", "Distribution 2 - distribution 1", 0, "", ""),
    ("domineq", "Dominance", "domineq, diclorenz", "Inequality and welfare dominance: difference of Lorenz curves", "curve", "Percentile",
     "Distribution 2 - distribution 1", 0, "", ""),
    ("dombd", "Dominance", "dombdpov", "Bidimensional poverty dominance: welfare and food consumption", "surface", "Poverty line of food consumption",
     "Poverty line of welfare", 0, "", "Difference of the share of people poor in both dimensions."),
    ("pola", "Polarization", "ipola, ipolfw", "Polarization indices", "table", "", "", 0, "Estimate", ""),
    ("dipola", "Polarization", "dipola", "Polarization: alienation, identification, correlation", "table", "", "", 0, "Estimate", ""),
    ("gic", "Pro-poor growth", "gicur", "Growth incidence curves", "curve", "Percentile", "Growth of welfare", 0, "", ""),
    ("propoor", "Pro-poor growth", "ipropoor", "Pro-poor growth indices", "table", "", "", 0, "Estimate",
     "The growth is pro-poor if the Ravallion-Chen index or the poverty-equivalent growth rate (PEGR) exceeds the growth rate of the mean.  "
     "Blank: undefined, because growth is too small to move anybody over the poverty line or some poor households have zero welfare."),
    ("cpprimal", "Pro-poor growth", "cpropoor (primal)", "Pro-poor curves: difference of FGT curves", "curve", "Poverty line", "Difference", 0, "",
     "The growth is pro-poor where the curve is below zero."),
    ("cpdual", "Pro-poor growth", "cpropoor (dual)", "Pro-poor curves: difference of quantiles", "curve", "Percentile", "Difference", 0, "",
     "The growth is pro-poor where the curve is above zero."),
    ("targ", "Targeting", "itargetg", "Impact on poverty of a transfer to a group", "table", "", "", 0, "Impact.pop", ""),
    ("ogt", "Targeting", "ogtpr", "Optimal allocation of a transfer budget over groups", "table", "", "", 0, "Opt.transfer", ""),
    ("elg", "Poverty elasticities", "efgt_growth", "Elasticity of poverty to growth", "table", "", "", 0, "Estimate", ""),
    ("eli", "Poverty elasticities", "efgt_gini", "Elasticity of poverty to inequality (Gini)", "table", "", "", 0, "Estimate", ""),
    ("ela", "Poverty elasticities", "efgt_ineq", "Elasticity of poverty to inequality: analytic and simulated", "table", "", "", 0, "Analytic", ""),
    ("elc", "Poverty elasticities", "efgt_comp", "Poverty impact and elasticity by component", "table", "", "", 0, "Elasticity", ""),
    ("prog_gain", "Progressivity and incidence", "iprog", "Progressivity of the gains of a scenario", "table", "", "", 0, "Estimate",
     "The gain (or loss) of welfare compared with base in the final year is treated as a transfer, ranked by welfare in base.  "
     "If the mean gain is negative or close to zero the Kakwani index has no useful interpretation."),
    ("prog_src", "Progressivity and incidence", "iprog", "Progressivity of income sources", "table", "", "", 0, "Estimate",
     "Each source is treated as a transfer that is added to the rest of welfare."),
    ("cprog", "Progressivity and incidence", "cprog", "Progressivity curves", "curve", "Percentile", "Difference of curves", 0, "",
     "Progressive where the curve is above zero."),
    ("bian", "Progressivity and incidence", "bian", "Benefit incidence by quantile group", "table", "", "", 0, "Estimate",
     "Share of every quantile group of welfare in the gain of a scenario, an income source or a consumption group."),
    ("imbi", "Progressivity and incidence", "imbi", "Marginal benefit incidence (regions)", "table", "", "", 0, "Estimate", ""),
    ("imean", "Tools", "imean", "Mean welfare", "table", "", "", 0, "Estimate", ""),
    ("iprop", "Tools", "iprop", "Population by welfare class", "table", "", "", 0, "Estimate",
     "Classes by welfare in poverty lines: extreme poor < 0.5, poor 0.5-1, vulnerable 1-1.5, middle 1.5-3, upper > 3."),
    ("quinsh", "Tools", "quinsh", "Welfare shares of quantile groups", "table", "", "", 0, "Estimate", ""),
    ("af", "Multidimensional", "imdpov", "Multidimensional poverty (Alkire-Foster)", "table", "", "", 0, "Estimate", ""),
    ("af_dim", "Multidimensional", "imdpov", "Contribution of the dimensions to multidimensional poverty", "table", "", "", 0, "Estimate", ""),
    ("moda", "Multidimensional", "imoda", "Overlapping deprivations (MODA)", "table", "", "", 0, "Estimate", ""),
    ("mdi", "Multidimensional", "imdi", "Multidimensional inequality index", "table", "", "", 0, "Estimate", "Dimensions: the five consumption groups."),
    ("mdi_dim", "Multidimensional", "imdi", "Contribution of the dimensions to multidimensional inequality", "table", "", "", 0, "Estimate", ""),
    ("ungr", "Multidimensional", "ungroup", "Distribution rebuilt from decile shares (ungroup)", "curve", "Cumulated population share",
     "Cumulated welfare share", 1, "", "Test of the ungroup method: the simulated deciles are ungrouped into 1000 incomes."),
    ("ungr_gini", "Multidimensional", "ungroup, igini", "Gini of the households and of the ungrouped distribution", "table", "", "", 0, "Micro data", ""),
]


class Dist:
    """welfare of one scenario and year: y (welfare), x (welfare in the national poverty line), weights"""

    def __init__(self, data, s, y, f, zbar, inc):
        self.s, self.year = s, y
        self.y = data["y|%s|%d" % (s, y)].values.astype(float)
        self.x = self.y * (zbar / data["pline"].values.astype(float))
        self.f = np.array([f.get((s, y, c), 1.0) for c in data["cgehh"]])
        self.w = data["wgt"].values.astype(float) * self.f
        self.d = P.Design(self.w)
        self.cons = {l: self.y * data["w_" + k].values.astype(float) for k, l in CONS}
        self.inc = None
        if inc:
            c = np.column_stack([data["%s|%s|%d" % (k, s, y)].values.astype(float) for k, _ in INC])
            t = c.sum(axis=1)
            sh = np.where(t[:, None] > 0, c / np.where(t > 0, t, 1)[:, None], np.array([0.0, 0, 0, 1])[None, :])
            self.inc = {l: self.y * sh[:, j] for j, (_, l) in enumerate(INC)}


class Out:
    def __init__(self):
        self.tables, self.curves, self.notes, self.used = [], [], [], []

    def _use(self, i):
        if i not in self.used:
            self.used.append(i)

    def table(self, i, variant, dist, t, rows=None):
        self._use(i)
        for c, vs in t.cols.items():
            for r, v in zip(rows or t.rows, vs):
                self.tables.append((i, variant, dist, r, c, v))

    def rows(self, i, variant, dist, items):
        """one row per (label, one-row Table)"""
        self._use(i)
        for lab, t in items:
            for c, vs in t.cols.items():
                self.tables.append((i, variant, dist, lab, c, vs[-1]))

    def curve(self, i, variant, dist, c, names=None):
        self._use(i)
        for k, v in c.series.items():
            for j, x in enumerate(c.x):
                self.curves.append((i, variant, dist, names or k, x, v[j], P.NA if c.lb is None else c.lb[j], P.NA if c.ub is None else c.ub[j]))

    def note(self, i, variant, dist, text):
        self.notes.append((i, variant, dist, text))


def load(folder):
    with open(os.path.join(folder, "dasp_meta.json"), encoding="utf-8") as h:
        meta = json.load(h)
    d = pd.read_csv(os.path.join(folder, "dasp_data.csv"), dtype={k: str for k in ("hhid", "area", "region", "cgehh")}, keep_default_na=False,
                    na_values=[])
    w = pd.read_csv(os.path.join(folder, "dasp_weights.csv"), dtype={"scenario": str, "cgehh": str}, keep_default_na=False, na_values=[])
    f = {(s, int(y), c): float(v) for s, y, c, v in zip(w["scenario"], w["year"], w["cgehh"], w["factor"])}
    return meta, d, f


def read(folder, table):
    """"index", "tables", "curves", "notes" (DataFrames) or "info" (dict)"""
    if table == "info":
        with open(os.path.join(folder, "dasp_info.json"), encoding="utf-8") as h:
            return json.load(h)
    num = {"value", "x", "y", "lb", "ub", "ref45"}
    d = pd.read_csv(os.path.join(folder, "dasp_%s.csv" % table), dtype=str, keep_default_na=False)
    for c in num & set(d.columns):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def has_data(folder):
    return all(os.path.isfile(os.path.join(folder, f)) for f in ("dasp_data.csv", "dasp_weights.csv", "dasp_meta.json"))


def run(folder, options=None, progress=None):
    """Runs the distributive analysis on the microsimulation results in `folder` and writes the tables there."""
    t0 = time.time()
    opt = dict(OPTIONS)
    opt.update({k: v for k, v in (options or {}).items() if v is not None})
    log = []

    def say(m, fr=0.0):
        log.append(m)
        if progress:
            progress(m, fr)
    if not has_data(folder):
        raise RuntimeError("no household results for the distributive analysis in %s - run the microsimulation again" % folder)
    meta, data, fac = load(folder)
    say("Distributive analysis (DASP) of %s: %d households" % (meta["country"], len(data)), 0.01)
    O = Out()
    by = int(meta["base_year"])
    years = [int(y) for y in meta["years"]]
    Y = int(opt["year"] or meta["final_year"])
    if Y not in years:
        raise RuntimeError("year %d is not in the household results (%s)" % (Y, ", ".join(map(str, years))))
    inc = meta["tier"] == "persons"
    hs = data["hsize"].values.astype(float)
    pl = data["pline"].values.astype(float)
    w0 = data["wgt"].values.astype(float) * hs
    zb = float((w0 * pl).sum() / w0.sum())
    z = zb * float(opt["line_factor"])
    want = opt["scenarios"]
    sims = [s for s in meta["scenarios"] if want is None or s in want or s == "base"]
    miss = [s for s in sims if "y|%s|%d" % (s, Y) not in data.columns]
    sims = [s for s in sims if s not in miss]
    for s in miss:
        O.note("", "", s, "Scenario %s has no results for %d and is left out." % (s, Y))
    ref = Dist(data, "base" if "base" in meta["scenarios"] else meta["scenarios"][0], by, fac, zb, inc)
    R0 = "%d (reference)" % by
    D = [(R0, ref)]
    if Y != by:
        D += [("%s %d" % (s, Y), Dist(data, s, Y, fac, zb, inc)) for s in sims]
    B = dict(D).get("base %d" % Y)
    comp = []          # comparisons: label, distribution 1, distribution 2
    if Y != by:
        comp = [("%s: %d compared with %d" % (s, Y, by), ref, d) for s, (_, d) in zip(sims, D[1:])]
        if B is not None:
            comp += [("%s compared with base, %d" % (d.s, Y), B, d) for _, d in D[1:] if d.s != "base"]
    G = []
    for v in ("area", "region"):
        g = data[v].values.astype(str)
        n = len(set(g))
        if n >= 2 and (v == "area" or (n <= 40 and "" not in set(g))):
            G.append(("by " + v, g))
    n = int(opt["grid"])
    part = int(opt["partition"])
    mods = opt["modules"] or MODULES
    ALL = "All scenarios"
    vz = np.unique(pl)
    if len(vz) > 1:
        O.note("pov", "", "", "The poverty line differs between households: welfare is expressed in the mean poverty line for the poverty measures.")

    def k_(d):
        return dict(hsize=hs, design=d.d)

    def src(d):
        return ([("Income sources", {k: v for k, v in d.inc.items() if v.sum() > 0})] if d.inc else []) + \
               [("Consumption groups", {k: v for k, v in d.cons.items() if v.sum() > 0})]

    def m_inequality():
        V = [("Gini", lambda d: P.igini(d.y, **k_(d))), ("Absolute Gini", lambda d: P.igini(d.y, typ="abs", **k_(d)))]
        V += [("Atkinson (epsilon = %g)" % e, lambda d, e=e: P.iatkinson(d.y, epsilon=e, **k_(d))) for e in opt["epsilon"]]
        nm = {0: "mean log deviation", 1: "Theil"}
        V += [("Entropy (theta = %g%s)" % (t, ", " + nm[t] if t in nm else ""), lambda d, t=t: P.ientropy(d.y, theta=t, **k_(d))) for t in opt["theta"]]
        V += [("Coefficient of variation", lambda d: P.icvar(d.y, **k_(d)))]
        for v, f in V:
            O.rows("ineq", v, ALL, [(l, f(d)) for l, d in D])
        for l, d in D:
            for gn, g in G:
                O.table("ineq_grp", "Gini, " + gn, l, P.igini(d.y, group=g, **k_(d)))
                O.table("ineq_grp", "Theil, " + gn, l, P.ientropy(d.y, theta=1, group=g, **k_(d)))
            for sn, S in src(d):
                O.rows("conc", sn, l, [(k, P.igini(v, rank=d.y, **k_(d))) for k, v in S.items()])

    def m_poverty():
        r = float(opt["relative_line"])
        V = [("Headcount (FGT0)", lambda d, g=None: P.ifgt(d.x, z, 0, group=g, **k_(d))),
             ("Poverty gap (FGT1)", lambda d, g=None: P.ifgt(d.x, z, 1, group=g, **k_(d))),
             ("Severity (FGT2)", lambda d, g=None: P.ifgt(d.x, z, 2, group=g, **k_(d))),
             ("Watts", lambda d, g=None: P.iwatts(d.x, z, group=g, **k_(d))),
             ("Sen-Shorrocks-Thon", lambda d, g=None: P.isst(d.x, z, group=g, **k_(d)))]
        W = [("Equally distributed gap (FGT2, EDE)", lambda d: P.ifgt(d.x, z, 2, index="ede", **k_(d))),
             ("Relative: headcount, line %g x median" % r, lambda d: P.ifgt(d.y, None, 0, opl="median", prop=r, **k_(d))),
             ("Relative: gap, line %g x median" % r, lambda d: P.ifgt(d.y, None, 1, opl="median", prop=r, **k_(d))),
             ("Relative: headcount, line 0.5 x mean", lambda d: P.ifgt(d.y, None, 0, opl="mean", prop=0.5, **k_(d)))]
        for v, f in V + W:
            O.rows("pov", v, ALL, [(l, f(d)) for l, d in D])
        for l, d in D:
            for gn, g in G:
                for v, f in V:
                    O.table("pov_grp", v + ", " + gn, l, f(d, g))

    def m_curves():
        hi = max(P.wq(d.y, d.w * hs, 0.95) for _, d in D)

        def allc(i, v, f):
            for l, d in D:
                O.curve(i, v, ALL, f(d, None), l)
            for gn, g in G:
                if gn == "by area":
                    for l, d in D:
                        O.curve(i, v + ", " + gn if v != ALL else "By area", l, f(d, g))
        kw = dict(n=n)
        allc("lorenz", ALL, lambda d, g: P.clorenz(d.y, d.w, hs, g, **kw))
        allc("glorenz", "Generalized", lambda d, g: P.clorenz(d.y, d.w, hs, g, typ="gen", **kw))
        allc("glorenz", "Absolute", lambda d, g: P.clorenz(d.y, d.w, hs, g, typ="abs", **kw))
        for a in (0, 1, 2):
            allc("cfgt", "alpha = %d" % a, lambda d, g, a=a: P.cfgt(d.x, a, d.w, hs, g, lo=0.0, hi=2 * z, **kw))
        allc("cquantile", "Welfare", lambda d, g: P.cquantile(d.y, d.w, hs, g, "none", 0.0, 0.99, n))
        allc("cquantile", "Welfare / mean", lambda d, g: P.cquantile(d.y, d.w, hs, g, "nor", 0.0, 0.99, n))
        allc("cdensity", ALL, lambda d, g: P.cdensity(d.y, d.w, hs, g, 0.0, hi, n))
        allc("ccdf", ALL, lambda d, g: P.ccdf(d.y, d.w, hs, g, 0.0, hi, n))
        for l, d in D:
            for sn, S in src(d):
                O.curve("cconc", sn, l, P.clorenz(d.y, d.w, hs, n=n), "Lorenz curve of welfare")
                for k, v in S.items():
                    O.curve("cconc", sn, l, P.clorenz(v, d.w, hs, rank=d.y, n=n), k)

    def m_decomposition():
        for l, d in D:
            for gn, g in G:
                for a in (0, 1, 2):
                    O.table("dfgt", "alpha = %d, %s" % (a, gn), l, P.dfgt_group(d.x, g, z, a, **k_(d)))
                for t in opt["theta"]:
                    O.table("dent", "theta = %g, %s" % (t, gn), l, P.dentropy_group(d.y, g, t, **k_(d)))
                O.table("dgini", gn[0].upper() + gn[1:], l, P.dgini_group(d.y, g, **k_(d)))
            for sn, S in src(d):
                O.table("dsrc", sn, l, P.dgini_source(S, **k_(d)))
        for s in sims if len(years) > 1 else []:
            ys = [y for y in years if y <= Y and "y|%s|%d" % (s, y) in data.columns]
            if len(ys) < 2:
                continue
            X = np.column_stack([data["y|%s|%d" % (s, y)].values.astype(float) * (zb / pl) for y in ys])
            lab = "%s %d-%d" % (s, ys[0], ys[-1])
            for a in (0, 1, 2):
                O.table("dtc", "Jalan-Ravallion, alpha = %d" % a, lab, P.dtcpov(X, z, a, "jr", **k_(ref)))
            O.table("dtc", "Duclos-Araar-Giles, alpha = 2", lab, P.dtcpov(X, z, 2, "dag", **k_(ref)))

    def stack(a, b):
        u = np.arange(len(hs))
        return np.concatenate([hs, hs]), np.repeat([1, 2], len(hs)), P.Design(np.concatenate([a.w, b.w]), None, np.concatenate([u, u]))

    def m_dominance():
        for l, a, b in comp:
            h2, g, dd = stack(a, b)
            x, y = np.concatenate([a.x, b.x]), np.concatenate([a.y, b.y])
            txt = " Distribution 1: %s %d; distribution 2: %s %d." % (a.s, a.year, b.s, b.year)
            for o in (1, 2, 3):
                r = P.dompov(x, order=o, hsize1=h2, group=g, design1=dd, lo=0.0, hi=2 * z, n=n)
                v = "Order %d (%s)" % (o, ["headcount", "poverty gap", "severity"][o - 1])
                O.curve("dompov", v, l, r)
                c = r.extra["intersections"]
                O.note("dompov", v, l, r.extra["conclusion"] + (" Crossing at: %s." % ", ".join("%.6g" % q for q in c[:6]) if c else "") + txt)
            for t, v in (("rel", "Lorenz curves (inequality)"), ("gen", "Generalized Lorenz curves (welfare)")):
                r = P.domineq(y, hsize1=h2, group=g, design1=dd, typ=t, n=n)
                O.curve("domineq", v, l, r)
                c = r.extra["intersections"]
                O.note("domineq", v, l, r.extra["conclusion"] + (" Crossing at percentile: %s." % ", ".join("%.3f" % q for q in c[:6]) if c else "") + txt)
            f1, f2 = a.cons["Food"] * (zb / pl), b.cons["Food"] * (zb / pl)
            zf = z * share["food"]
            r = P.dombdpov(x, np.concatenate([f1, f2]), g, 0, 0, h2, dd, lo1=0.2 * z, hi1=2 * z, lo2=0.2 * zf, hi2=2 * zf, par1=9, par2=9)
            for v, m in (("Difference", r.dif), ("t value", np.where(r.se > 0, r.dif / np.where(r.se > 0, r.se, 1), 0.0))):
                O.table("dombd", v, l, P.Table(["%.5g" % q for q in r.z1], {"%.5g" % q: m[:, j] for j, q in enumerate(r.z2)}))
            O.note("dombd", "Difference", l, r.conclusion + txt)

    def m_polarization():
        for a in opt["der_alpha"]:
            T = [(l, P.dipola(d.y, a, **k_(d))) for l, d in D]
            O.rows("dipola", "alpha = %g" % a, ALL, T)
            O.rows("pola", "Duclos-Esteban-Ray (alpha = %g)" % a, ALL,
                   [(l, P.Table(t.rows, {c: t.cols[c] for c in ("Estimate", "STE", "LB", "UB")})) for l, t in T])
        O.rows("pola", "Foster-Wolfson", ALL, [(l, P.ipolfw(d.y, **k_(d))) for l, d in D])
        for gn, g in G:
            if gn == "by area":
                for l, d in D:
                    O.table("pola", "Foster-Wolfson, " + gn, l, P.ipolfw(d.y, group=g, **k_(d)))

    def m_propoor():
        W = P.Design(data["wgt"].values.astype(float))
        for l, a, b in comp:
            kw = dict(hsize1=hs * a.f, hsize2=hs * b.f, design=W)
            r = P.gicur(a.x, b.x, pline=z, n=n, **kw)
            O.curve("gic", "Growth rate", l, r, "Growth of the quantile")
            O.curve("gic", "Growth rate", l, P.Curve(r.x, {"m": np.full(len(r.x), r.extra["mean_growth"])}, "", "", ""), "Growth of the mean")
            O.note("gic", "Growth rate", l, "Growth of mean welfare: %.2f %%. Mean growth of the poor: %s." % (
                100 * r.extra["mean_growth"], "-" if not math.isfinite(r.extra["poor_growth"]) else "%.2f %%" % (100 * r.extra["poor_growth"])))
            for al in (0, 1, 2):
                O.table("propoor", "alpha = %d" % al, l, P.ipropoor(a.x, b.x, z, al, **kw))
            for al in (0, 1):
                for ap, nm in (("abs", "Absolute"), ("rel", "Relative")):
                    O.curve("cpprimal", "%s, order %d" % (nm, al + 1), l, P.cpropoor(a.x, b.x, True, al, ap, lo=0.0, hi=2 * z, n=n, **kw))
            for c, nm in ((1, "Change of the quantile"), (2, "Growth of the quantile"), (3, "Growth of the quantile - growth of the mean")):
                O.curve("cpdual", nm, l, P.cpropoor(a.x, b.x, False, crv=c, n=n, **kw))

    def m_targeting():
        tr = z * float(opt["transfer_pct"]) / 100
        O.note("targ", "", "", "Lump-sum: %.6g per person of the group (%g %% of the poverty line); proportional: %g %% of income." % (
            tr, opt["transfer_pct"], opt["transfer_pct"]))
        O.note("ogt", "", "", "Budget: %.6g per person of the population (%g %% of the poverty line)." % (tr, opt["transfer_pct"]))
        for l, d in D:
            for gn, g in G:
                for a in (0, 1, 2):
                    O.table("targ", "Lump-sum, alpha = %d, %s" % (a, gn), l, P.itargetg(d.x, g, z, a, "lump", constam=tr, **k_(d)))
                    O.table("targ", "Proportional, alpha = %d, %s" % (a, gn), l, P.itargetg(d.x, g, z, a, "prop", prop=float(opt["transfer_pct"]), **k_(d)))
                for a in (1, 2):
                    O.table("ogt", "alpha = %d, %s" % (a, gn), l, P.ogtpr(d.x, g, z, a, tr, 50, **k_(d)))

    def m_elasticities():
        for a in (0, 1, 2):
            v = "alpha = %d" % a
            O.rows("elg", v, ALL, [(l, P.efgt_growth(d.x, z, a, **k_(d))) for l, d in D])
            O.rows("eli", v, ALL, [(l, P.efgt_gini(d.x, z, a, **k_(d))) for l, d in D])
            T = [(l, P.efgt_ineq(d.x, z, a, **k_(d))) for l, d in D]
            O.rows("ela", v, ALL, [(l, P.Table([l], {"Analytic": [t.cols["Estimate"][0]], "Simulated": [t.cols["Estimate"][1]]})) for l, t in T])
            for l, d in D:
                for gn, g in G:
                    O.table("elg", v + ", " + gn, l, P.efgt_growth(d.x, z, a, g, **k_(d)))
                for sn, S in src(d):
                    S = {k: q * (zb / pl) for k, q in S.items()}
                    O.table("elc", v + ", " + sn[0].lower() + sn[1:], l, P.efgt_comp(S, z, a, **k_(d)))

    def m_progressivity():
        rg = dict(G).get("by region")
        if B is not None:
            T = []
            for l, d in D[1:]:
                g = d.y - B.y
                if d.s == "base" or not np.abs(g).max() > 1e-9 * B.y.mean():
                    continue
                if abs((B.w * hs * g).sum()) < 1e-9 * (B.w * hs * B.y).sum():
                    continue
                T.append((d, g, "%s, gain %d" % (d.s, Y)))
            for ix, nm in (("kakwani", "Kakwani"), ("reynolds", "Reynolds-Smolensky")):
                if T:
                    O.rows("prog_gain", nm, ALL, [(d.s, P.iprog(g, B.y, ix, "transfer", **k_(B))) for d, g, _ in T])
            for d, g, l in T:
                O.table("bian", "Gain of the scenario", l, P.bian(g, B.y, partition=part, **k_(B)))
                O.curve("cprog", "Gain of the scenario (TR)", ALL, P.cprog(g, B.y, B.w, hs, "transfer", "tr", n), d.s)
                O.curve("cprog", "Gain of the scenario (IR)", ALL, P.cprog(g, B.y, B.w, hs, "transfer", "ir", n), d.s)
                if rg is not None:
                    O.table("imbi", "Gain of the scenario", l, P.imbi(g, B.y, rg, B.w, hs, part))
        for l, d in D:
            for sn, S in src(d):
                if sn == "Income sources":
                    for ix, nm in (("kakwani", "Kakwani"), ("reynolds", "Reynolds-Smolensky")):
                        O.rows("prog_src", nm, l, [(k, P.iprog(v, d.y - v, ix, "transfer", **k_(d))) for k, v in S.items()])
                    for k, v in S.items():
                        O.curve("cprog", "Income sources (TR)", l, P.cprog(v, d.y - v, d.w, hs, "transfer", "tr", n), k)
                        O.curve("cprog", "Income sources (IR)", l, P.cprog(v, d.y - v, d.w, hs, "transfer", "ir", n), k)
                for k, v in S.items():
                    O.table("bian", k, l, P.bian(v, d.y, partition=part, **k_(d)))
                    if rg is not None:
                        O.table("imbi", k, l, P.imbi(v, d.y, rg, d.w, hs, part))
        if rg is None:
            O.note("bian", "", "", "The marginal benefit incidence (imbi) needs regions; the household data of this country have none.")

    def m_tools():
        O.rows("imean", "National", ALL, [(l, P.imean(d.y, **k_(d))) for l, d in D])
        C = ["Extreme poor", "Poor", "Vulnerable", "Middle", "Upper"]
        for l, d in D:
            for gn, g in G:
                O.table("imean", gn[0].upper() + gn[1:], l, P.imean(d.y, group=g, **k_(d)))
            c = np.array(C)[np.searchsorted(np.array([0.5, 1.0, 1.5, 3.0]), d.x / z, side="right")]
            O.table("iprop", "Welfare class", l, P.iprop(c, values=C, **k_(d)))
            for K in sorted(set((part, 10))):
                for t, nm in (("share", "Shares"), ("cum", "Cumulated shares")):
                    O.table("quinsh", "%s, %d groups" % (nm, K), l, P.quinsh(d.y, partition=K, typ=t, **k_(d)))

    def m_multidimensional():
        adj = zb / pl
        cut = [z] + [z * share[k] for k, _ in CONS if k != "other" and share[k] > 0]
        use = [(k, l) for k, l in CONS if k != "other" and share[k] > 0]
        ed = pd.to_numeric(data["educ"], errors="coerce").values.astype(float)
        he = np.isfinite(ed).any()
        W = [1 / 3] + [1 / 3 / len(use)] * len(use) + [1 / 3] if he else [0.5] + [0.5 / len(use)] * len(use)
        if he:
            cut.append(6.0)
        O.note("af", "", "", "Dimensions and cut-offs: welfare below the poverty line; consumption of %s below the poverty line times the mean budget share%s. "
               "Weights: %s. A person is poor if the weighted share of deprivations is at least %g." % (
                   ", ".join(l.lower() for _, l in use), "; no adult with 6 years of schooling (schooling does not change in the simulation)" if he else "",
                   "one third each for welfare, consumption groups, schooling" if he else "one half for welfare, one half for the consumption groups",
                   opt["cutoff_k"]))
        for l, d in D:
            X = {"Welfare": d.x}
            X.update({lb: d.cons[lb] * adj for _, lb in use})
            if he:
                X["Schooling"] = ed
            t = P.imdpov(X, cut, float(opt["cutoff_k"]), W, **k_(d))
            O.table("af", "National", l, t)
            O.table("af_dim", "National", l, t.extra["contrib"])
            for gn, g in G:
                if gn == "by area":
                    O.table("af", "By area", l, P.imdpov(X, cut, float(opt["cutoff_k"]), W, group=g, **k_(d)))
            O.table("moda", "National", l, P.imoda(X, cut, **k_(d)))
        M = [(l, P.imdi(dict(src(d))["Consumption groups"], **k_(d))) for l, d in D]
        O.rows("mdi", "National", ALL, M)
        for l, t in M:
            O.table("mdi_dim", "National", l, t.extra["contrib"])
        T = []
        for l, d in D:
            L = P.clorenz(d.y, d.w, hs, n=10)
            u, uw = P.ungroup(L.x[1:], L.series["curve"][1:], 1000)
            O.curve("ungr", "National", l, P.clorenz(d.y, d.w, hs, n=n), "Simulated households")
            O.curve("ungr", "National", l, P.clorenz(u, uw, n=n), "Ungrouped from deciles")
            T.append((l, P.Table([l], {"Micro data": [P.igini(d.y, **k_(d)).cols["Estimate"][0]], "Ungrouped": [P.igini(u, uw).cols["Estimate"][0]]})))
        O.rows("ungr_gini", "National", ALL, T)

    share = {k: float((w0 * data["w_" + k].values.astype(float)).sum() / w0.sum()) for k, _ in CONS}
    F = [m_inequality, m_poverty, m_curves, m_decomposition, m_dominance, m_polarization, m_propoor, m_targeting, m_elasticities,
         m_progressivity, m_tools, m_multidimensional]
    bad = []
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        for i, (nm, f) in enumerate(zip(MODULES, F)):
            if nm not in mods:
                continue
            t1 = time.time()
            try:
                f()
                say("  %-28s %.1f s" % (nm, time.time() - t1), 0.05 + 0.85 * (i + 1) / len(F))
            except Exception as e:      # noqa: BLE001  (one module must not stop the others)
                bad.append("%s: %s" % (nm, e))
                say("  %-28s FAILED: %s" % (nm, e), 0.05 + 0.85 * (i + 1) / len(F))
    info = {"country": meta["country"], "tag": meta["tag"], "survey": meta["survey"], "tier": meta["tier"], "households": len(data),
            "reference_year": by, "year": Y, "scenarios": sims, "poverty_line": z, "welfare_unit": meta["welfare_unit"], "failed": bad,
            "options": {k: opt[k] for k in OPTIONS}, "generated": datetime.now().isoformat(timespec="seconds")}
    write(folder, O, info)
    rep = os.path.join(folder, "SDGSIM-DASP-%s.xlsx" % meta["tag"])
    try:
        write_report(rep, O, info)
        info["report"] = rep
    except Exception as e:      # noqa: BLE001
        say("Excel report not written: %s" % e, 0.98)
    info["seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(folder, "dasp_info.json"), "w", encoding="utf-8") as h:
        json.dump(info, h, indent=1)
    with open(os.path.join(folder, "dasp_info.csv"), "w", encoding="utf-8", newline="") as h:
        c = csv.writer(h)
        c.writerow(["key", "value"])
        for k, v in info.items():
            if k != "options":
                c.writerow([k, " ".join(v) if k == "scenarios" else "; ".join(v) if k == "failed" else v])
    say("distributive analysis: %d analyses, %d table values, %d curve points, %.0f s" % (
        len(O.used), len(O.tables), len(O.curves), time.time() - t0), 1.0)
    with open(os.path.join(folder, "dasp_log.txt"), "w", encoding="utf-8") as h:
        h.write("\n".join(log))
    return info


def _num(v):
    return "" if not math.isfinite(v) else "%.10g" % v


def write(folder, O, info):
    def w(name, head, rows):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as h:
            c = csv.writer(h, lineterminator="\n")
            c.writerow(head)
            c.writerows(rows)
    w("dasp_index.csv", ["id", "module", "command", "title", "kind", "xlab", "ylab", "ref45", "chart", "note"], [r for r in CATALOG if r[0] in O.used])
    w("dasp_tables.csv", ["id", "variant", "dist", "row", "col", "value"], [r[:5] + (_num(r[5]),) for r in O.tables])
    w("dasp_curves.csv", ["id", "variant", "dist", "series", "x", "y", "lb", "ub"], [r[:4] + tuple(_num(v) for v in r[4:]) for r in O.curves])
    w("dasp_notes.csv", ["id", "variant", "dist", "text"], O.notes)


# ============================================================================================ Excel report
def write_report(path, O, info):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference, ScatterChart, Series
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    hd, hf, bf = PatternFill("solid", fgColor="1F3864"), Font(bold=True, color="FFFFFF"), Font(bold=True)
    ws = wb.active
    ws.title = "Contents"
    ws.append(["SDGSIM - distributive analysis (DASP)"])
    ws["A1"].font = Font(bold=True, size=14)
    for k in ("country", "tag", "survey", "tier", "households", "reference_year", "year", "poverty_line", "welfare_unit", "generated"):
        ws.append([k.replace("_", " "), info[k]])
    ws.append(["scenarios", ", ".join(info["scenarios"])])
    ws.append([])
    ws.append(["Sheet", "Module", "DASP command", "Analysis", "Note"])
    for c in ws[ws.max_row]:
        c.fill, c.font = hd, hf
    for c, wd in zip("ABCDE", (14, 26, 34, 64, 100)):
        ws.column_dimensions[c].width = wd
    tab, cur = {}, {}
    for i, v, d, r, c, x in O.tables:
        tab.setdefault(i, {}).setdefault((v, d), {}).setdefault(r, {})[c] = x
    for i, v, d, s, x, y, lb, ub in O.curves:
        q = cur.setdefault(i, {}).setdefault((v, d), {})
        q.setdefault(x, {})[s] = y
        if math.isfinite(lb):
            q[x]["LB"], q[x]["UB"] = lb, ub
    note = {}
    for i, v, d, t in O.notes:
        note.setdefault((i, v, d), []).append(t)

    def val(x):
        return None if x is None or not math.isfinite(x) else x
    for i, mod, cmd, title, kind, xl, yl, r45, bar, nt in CATALOG:
        if i not in O.used:
            continue
        ws.append([i, mod, cmd, title, nt])
        ws.cell(ws.max_row, 1).hyperlink = "#'%s'!A1" % i
        sh = wb.create_sheet(i)
        sh.append([title])
        sh["A1"].font = Font(bold=True, size=13)
        sh.append(["DASP: " + cmd + ("   " + nt if nt else "")])
        for t in note.get((i, "", ""), []):
            sh.append([t])
        sh.append([])
        sh.column_dimensions["A"].width = 44
        done = 0
        for (v, d), rows in (tab if kind != "curve" else cur)[i].items():
            cols = list(dict.fromkeys(c for q in rows.values() for c in q))
            sh.append(["%s  |  %s" % (v, d)])
            sh.cell(sh.max_row, 1).font = bf
            for t in note.get((i, v, d), []):
                sh.append([t])
            sh.append([xl if kind == "curve" else ""] + cols)
            top = sh.max_row
            for c in sh[top]:
                c.fill, c.font = hd, hf
            for r, q in rows.items():
                sh.append([r] + [val(q.get(c)) for c in cols])
            bot = sh.max_row
            sh.append([])
            if done < 3 and kind != "surface":           # charts of the first variants; the application draws all
                at = "%s%d" % ("P" if len(cols) < 14 else "AA", 4 + 18 * done)
                if kind == "curve":
                    ch = ScatterChart()
                    ch.style, ch.x_axis.title, ch.y_axis.title = 2, xl, yl
                    for j in range(len(cols)):
                        s = Series(Reference(sh, min_col=2 + j, min_row=top + 1, max_row=bot), Reference(sh, min_col=1, min_row=top + 1, max_row=bot), title=cols[j])
                        s.marker.symbol, s.smooth = "none", False
                        ch.series.append(s)
                elif bar in cols:
                    ch = BarChart()
                    ch.add_data(Reference(sh, min_col=2 + cols.index(bar), min_row=top, max_row=bot), titles_from_data=True)
                    ch.set_categories(Reference(sh, min_col=1, min_row=top + 1, max_row=bot))
                    ch.y_axis.title = bar
                else:
                    continue
                ch.x_axis.delete = ch.y_axis.delete = False
                ch.title = "%s: %s" % (v, d)
                ch.height, ch.width = 8.5, 17
                sh.add_chart(ch, at)
                done += 1
    wb.save(path)

"""Microsimulation: top-down with behaviour (TDB), linked to the SDGSIM results of a run.
Port of the Excel version's Python engine (after the TDBmicrosim toolkit of Tiberti & Cicowiez), generalised to the
African datasets (labour types f-labn/f-labs/f-labt, households h-rur/h-urb, 5 consumption groups).

Micro database (<country>/microsim/), one of three tiers:
  persons     households + persons: reweighting, occupational choice (multinomial logit + job queuing), wages, farm /
              non-farm self-employment / other income, prices, macro consistency
  households  households only: reweighting, per-capita income of the CGE household type, prices, macro consistency
  synthetic   no survey microdata: lognormal households of the poverty module (rural/urban)
Shocks are ratios to the survey year (clamped to the years of the run) along the same scenario path.
Random numbers: numpy Generator (PCG64) seeded with seed + year (common random numbers across scenarios).
"""
import json
import math
import os
import time
from datetime import datetime

import numpy as np
import pandas as pd

from . import dasp_report
from .data import country_dir, load_data
from .poverty import Phiinv

MS_GROUPS = ["food", "hlthedu", "housing", "durables", "other"]
MS_GROUP_LABELS = {"food": "Food", "hlthedu": "Health and education", "housing": "Housing and energy",
                   "durables": "Durables", "other": "Other"}
OCC_NAMES = {1: "Wage employee", 2: "Non-farm self-employed", 3: "Farmer", 4: "Not working"}
MS_METRICS = [("p0", "Poverty headcount (FGT0)", "%"), ("p1", "Poverty gap (FGT1)", "%"),
              ("p2", "Poverty severity (FGT2)", "%"), ("gini", "Gini coefficient (x100)", "x100"),
              ("theil", "Theil T (x100)", "x100"), ("mean_welfare", "Mean welfare", "survey units"),
              ("poor_mn", "Number of poor", "million"), ("pop_mn", "Population", "million")]
MS_TABLES = ("summary", "deciles", "gic", "labour", "income", "shocks")


def microsim_dir(c):
    return os.path.join(country_dir(c), "microsim")


def commodity_group(C, cc):
    """Consumption group of a CGE commodity (for the household price indices)."""
    s = cc[2:] if cc.startswith("c-") else cc
    if s.startswith("edu") or s.startswith("heal"):
        return "hlthedu"
    if s in ("real", "elec", "watr", "util", "fuel", "frst", "fore"):
        return "housing"
    if s in ("mach", "furn", "metl", "omnf"):
        return "durables"
    if cc in C.cagr or s in ("food", "hotl", "prfd", "prfi", "prgr", "meat", "bvtb", "feed", "oils"):
        return "food"
    return "other"


# ============================================================================================ micro database
class MicroBase:
    def __init__(self, tier, H, P, meta):
        self.tier, self.H, self.P, self.meta = tier, H, P, meta


def _readcsv(f, strcols):
    return pd.read_csv(f, dtype={s: str for s in strcols}, keep_default_na=False, na_values=[])


def load_microbase_files(c):
    d = microsim_dir(c)
    fh = os.path.join(d, "households.csv")
    if not os.path.isfile(fh):
        return None
    with open(os.path.join(d, "meta.json"), encoding="utf-8") as f:
        meta = json.load(f)
    H = _readcsv(fh, ["hhid", "area", "cgehh", "region"])
    fp = os.path.join(d, "persons.csv")
    P = _readcsv(fp, ["hhid", "educ", "labtype", "region"]) if os.path.isfile(fp) else None
    return MicroBase(str(meta["tier"]), H, P, meta)


def synthetic_microbase(c, N=2000):
    """Synthetic micro database from the lognormal poverty module (no survey microdata)."""
    from .api import get_base
    b = get_base(c)
    C, PC = b.C, b.PC
    if PC is None:
        return None
    conv = C.scaling0["qlab"] / C.scaling0["sam"] * 1e3     # model units -> US$ per person
    rows = []
    for h in sorted(PC.groups):
        g = PC.groups[h]
        tot = sum(C.S(cc, h) for cc in C.c)
        sh = {gg: 0.0 for gg in MS_GROUPS}
        for cc in C.c:
            sh[commodity_group(C, cc)] += C.S(cc, h) / tot
        area = "rural" if h in C.hrur else "urban"
        for k in range(1, N + 1):
            w = math.exp(g["mu"] + g["sigma"] * Phiinv((k - 0.5) / N)) * conv
            r = {"hhid": "%s-%d" % (h, k), "area": area, "cgehh": h, "region": "", "hsize": 1.0,
                 "wgt": g["pop0"] * 1000 / N, "welfare": w, "pline": g["z"] * conv, "income": w}
            for gg in MS_GROUPS:
                r["w_" + gg] = sh[gg]
            rows.append(r)
    H = pd.DataFrame(rows)
    meta = {"tier": "synthetic", "survey": "none (synthetic lognormal distribution)", "survey_year": int(PC.tb),
            "welfare_unit": "base-year US$ per person per year",
            "notes": ["No household survey microdata for this country: %d synthetic households per household type, "
                      "lognormal welfare with the Gini and poverty rate of the poverty module (sdg-data workbook)." % N,
                      "Distribution-neutral within rural and urban households; only the CGE household budget shares "
                      "differentiate price effects. Results are close to the lognormal poverty module of the model."]}
    return MicroBase("synthetic", H, None, meta)


def load_microbase(c):
    mb = load_microbase_files(c)
    return synthetic_microbase(c) if mb is None else mb


def microsim_info(c):
    """available, tier, survey, survey_year, households, persons, welfare_unit, notes."""
    mb = load_microbase_files(c)
    if mb is None:
        D = load_data(c)
        ok = "povdata" in D.pars and not D.pars["povdata"].isempty()
        return {"available": ok, "tier": "synthetic", "survey": "none (synthetic lognormal distribution)",
                "survey_year": None, "households": 4000 if ok else 0, "persons": 0,
                "welfare_unit": "base-year US$ per person per year",
                "notes": ["No household survey microdata for this country: synthetic lognormal households (rural/urban) "
                          "calibrated to the poverty data of the model; distribution-neutral within each household type."]
                if ok else ["No survey microdata and no poverty data: the microsimulation is not available."]}
    m = mb.meta
    return {"available": True, "tier": mb.tier, "survey": m.get("survey", ""), "survey_year": m.get("survey_year"),
            "households": len(mb.H), "persons": 0 if mb.P is None else len(mb.P),
            "welfare_unit": m.get("welfare_unit", ""), "notes": m.get("notes", [])}


# ============================================================================================ statistics
def fgt(y, z, w, a):
    """FGT index (%) of welfare y with poverty lines z and weights w."""
    poor = y < z
    if a == 0:
        s = w[poor].sum()
    else:
        s = (w[poor] * ((z[poor] - y[poor]) / z[poor]) ** a).sum()
    return 100 * s / w.sum()


def ms_gini(y, w):
    """Gini (x100), trapezoid area under the weighted Lorenz curve."""
    o = np.argsort(y, kind="stable")
    y, w = y[o], w[o]
    cw = np.cumsum(w)
    cy = np.cumsum(y * w)
    W, Y = cw[-1], cy[-1]
    if Y <= 0:
        return float("nan")
    lx = np.concatenate(([0.0], cw / W))
    ly = np.concatenate(([0.0], cy / Y))
    return 100 * (1 - ((lx[1:] - lx[:-1]) * (ly[1:] + ly[:-1])).sum())


def theil(y, w):
    y = np.maximum(y, 1e-9)
    mu = (y * w).sum() / w.sum()
    return 100 * (w * (y / mu) * np.log(y / mu)).sum() / w.sum()


def quantile_means(y, w, n=10):
    """Mean of y by n weighted quantile groups."""
    o = np.argsort(y, kind="stable")
    y, w = y[o], w[o]
    cw = np.cumsum(w) / w.sum()
    grp = np.minimum(np.floor(cw * n - 1e-12).astype(int), n - 1)
    out = []
    for g in range(n):
        m = grp == g
        out.append((y[m] * w[m]).sum() / w[m].sum() if m.any() else float("nan"))
    return out


def ms_summary(y, z, w):
    poor = w[y < z].sum()
    return [("p0", fgt(y, z, w, 0)), ("p1", fgt(y, z, w, 1)), ("p2", fgt(y, z, w, 2)), ("gini", ms_gini(y, w)),
            ("theil", theil(y, w)), ("mean_welfare", (y * w).sum() / w.sum()), ("poor_mn", poor / 1e6),
            ("pop_mn", w.sum() / 1e6)]


def wmedian(v):
    s = np.sort(np.asarray(v, dtype=float))
    n = len(s)
    return s[(n - 1) // 2] if n % 2 == 1 else (s[n // 2 - 1] + s[n // 2]) / 2


# ============================================================================================ multinomial logit
def mlogit(X, y, K, maxiter=100, tol=1e-7):
    """Multinomial logit by Newton-Raphson (base alternative 1; y in 1..K). Alternatives without observations get
    utility -1e6. Returns (B (p x K), pseudo R2)."""
    n, p = X.shape
    B = np.zeros((p, K))
    cnt = [int((y == k).sum()) for k in range(1, K + 1)]
    free = [k for k in range(1, K) if cnt[k] > 0]          # 0-based alternative indices, excluding the base
    absent = [k for k in range(K) if cnt[k] == 0]
    m = len(free)
    Y = np.zeros((n, K))
    Y[np.arange(n), y - 1] = 1.0

    def probs(B):
        V = X @ B
        V[:, absent] = -1e6
        V -= V.max(axis=1, keepdims=True)
        E = np.exp(V)
        return E / E.sum(axis=1, keepdims=True)

    def ll(Pm):
        return np.log(np.maximum(Pm[np.arange(n), y - 1], 1e-300)).sum()
    Pm = probs(B)
    L0 = ll(Pm)
    for _ in range(maxiter):
        g = np.zeros(p * m)
        Hs = np.zeros((p * m, p * m))
        for a, j in enumerate(free):
            g[a * p:(a + 1) * p] = X.T @ (Y[:, j] - Pm[:, j])
            for b, l in enumerate(free):
                wv = Pm[:, j] * ((1.0 if j == l else 0.0) - Pm[:, l])
                Hs[a * p:(a + 1) * p, b * p:(b + 1) * p] = X.T @ (X * wv[:, None])
        if np.max(np.abs(g)) < tol * n:
            break
        D = np.linalg.solve(Hs + 1e-8 * np.eye(p * m), g)
        step = 1.0
        while True:
            Bn = B.copy()
            for a, j in enumerate(free):
                Bn[:, j] += step * D[a * p:(a + 1) * p]
            Pn = probs(Bn)
            if ll(Pn) >= L0 - 1e-10 or step < 1e-4:
                Pm = Pn
                break
            step /= 2
        Lnew = ll(Pm)
        B = Bn
        done = abs(Lnew - L0) < 1e-10 * max(1.0, abs(L0))
        L0 = Lnew
        if done:
            break
    llnull = sum(cnt[k] * math.log(cnt[k] / n) for k in range(K) if cnt[k] > 0)
    return B, 1 - L0 / llnull


# ============================================================================================ model
class MicroModel:
    def __init__(self, mb, logv=None):
        logv = [] if logv is None else logv
        self.mb, self.log = mb, logv
        H = mb.H.copy().reset_index(drop=True)
        self.H = H
        W = np.column_stack([H["w_" + g].astype(float).values for g in MS_GROUPS])
        rs = W.sum(axis=1)
        W = np.where(rs[:, None] > 0, W / np.where(rs > 0, rs, 1)[:, None], 1 / len(MS_GROUPS))
        self.W = W
        nh = len(H)
        if mb.P is None:
            self.P = None
            self.ph = np.zeros(0, dtype=int)
            self.wa = np.zeros(0, dtype=int)
            self.logp = np.zeros((0, 4))
            self.sigma = 0.0
            self.fpw = np.zeros(nh)
            self.spw = np.zeros(nh)
            self.labtypes = []
            self.pseudo_r2 = float("nan")
            return
        hidx = {h: i for i, h in enumerate(H["hhid"])}
        P = mb.P[[h in hidx for h in mb.P["hhid"]]].reset_index(drop=True)
        self.P = P
        ph = np.array([hidx[h] for h in P["hhid"]], dtype=int)
        self.ph = ph
        nf = H["n_farm"].astype(float).values
        ns = H["n_se"].astype(float).values
        with np.errstate(divide="ignore", invalid="ignore"):
            fpw = np.where(nf > 0, H["farm_inc"].astype(float).values / np.where(nf > 0, nf, 1), np.nan)
            spw = np.where(ns > 0, H["se_inc"].astype(float).values / np.where(ns > 0, ns, 1), np.nan)
        strat = (H["region"].astype(str) + "_" + H["area"].astype(str)).values

        def impute(v):
            out = v.copy()
            allv = v[~np.isnan(v)]
            gm = 0.0 if len(allv) == 0 else wmedian(allv)
            med = {}
            for s in pd.unique(strat):
                x = v[(strat == s) & ~np.isnan(v)]
                med[s] = gm if len(x) == 0 else wmedian(x)
            for i in range(len(out)):
                if np.isnan(out[i]):
                    out[i] = med[strat[i]]
            return out
        self.fpw = np.where(nf > 0, fpw, impute(fpw))
        self.spw = np.where(ns > 0, spw, impute(spw))
        nchild = np.bincount(ph[P["age"].values < 15], minlength=nh).astype(float)
        wa = np.flatnonzero(P["working_age"].values == 1)
        self.wa = wa
        regs = sorted(pd.unique(P["region"].astype(str)))
        regs = regs[:16]
        Pw = P.iloc[wa]
        ed = Pw["educ"].astype(str).values
        cols = [np.ones(len(wa)), Pw["age"].astype(float).values, Pw["age"].astype(float).values ** 2 / 100,
                Pw["female"].astype(float).values, Pw["head"].astype(float).values, Pw["married"].astype(float).values,
                Pw["urban"].astype(float).values, nchild[ph[wa]],
                (ed == "p").astype(float), (ed == "s").astype(float), (ed == "t").astype(float)]
        rg = Pw["region"].astype(str).values
        for r in regs[1:]:
            cols.append((rg == r).astype(float))
        X = np.column_stack(cols)
        keepc = [j == 0 or len(np.unique(X[:, j])) > 1 for j in range(X.shape[1])]
        X = X[:, keepc]
        y = Pw["occ"].astype(int).values
        try:
            B, r2 = mlogit(X, y, 4)
        except Exception as e:      # noqa: BLE001
            logv.append("multinomial logit failed (%s) - occupation shares used" % e)
            B, r2 = np.zeros((X.shape[1], 4)), float("nan")
        logv.append("multinomial logit (occupation): %d working-age persons, pseudo-R2 = %.3f" % (len(y), r2))
        V = X @ B
        V -= V.max(axis=1, keepdims=True)
        self.logp = V - np.log(np.exp(V).sum(axis=1, keepdims=True))
        self.sigma = float(mb.meta.get("mincer_sigma", 0.9))
        self.labtypes = sorted(pd.unique(P["labtype"].astype(str)))
        self.pseudo_r2 = r2


# ============================================================================================ CGE link
class LinkData:
    def __init__(self, df, C):
        self.d = {}
        for s, y, v, it, x in zip(df["scenario"], df["year"], df["var"], df["item"], df["value"]):
            self.d[(str(s), int(y), str(v), str(it))] = float(x)
        self.years = sorted(set(int(y) for y in df["year"]))
        self.scenarios = list(dict.fromkeys(str(s) for s in df["scenario"]))
        self.comgroup = {cc: commodity_group(C, cc) for cc in C.c}

    def solved(self, s):
        """Years of scenario s with CGE results (years after a failed solve are absent)."""
        return sorted(set(y for ss, y, v, _ in self.d if ss == s and v == "pop"))

    def lv(self, s, y, v, it=""):
        return self.d.get((s, y, v, it), float("nan"))


def _ratio(a, b):
    return 1.0 if (math.isnan(a) or math.isnan(b) or b == 0) else a / b


def ms_shocks(L, C, s, y, by):
    """Shock ratios (scenario s, year y) relative to year by of the same scenario."""
    def r(v, it=""):
        return _ratio(L.lv(s, y, v, it), L.lv(s, by, v, it))
    hh = list(C.h)
    sh = {"pop": {h: r("pop", h) for h in hh}, "cons": {h: r("cons_pc", h) for h in hh}}
    sh["income_pc"] = {h: _ratio(L.lv(s, y, "yi", h) / L.lv(s, y, "pop", h), L.lv(s, by, "yi", h) / L.lv(s, by, "pop", h))
                       for h in hh}
    sh["other"] = {h: _ratio((L.lv(s, y, "yi", h) - L.lv(s, y, "ylab", h)) / L.lv(s, y, "pop", h),
                             (L.lv(s, by, "yi", h) - L.lv(s, by, "ylab", h)) / L.lv(s, by, "pop", h)) for h in hh}
    labs = [ff for ff in C.flab if (s, by, "wage", ff) in L.d]
    sh["wage"] = {ff: r("wage", ff) for ff in labs}
    sh["emp_ag"] = {ff: r("emp_ag", ff) for ff in labs}
    sh["emp_nag"] = {ff: r("emp_nag", ff) for ff in labs}
    sh["farm"] = r("va_farm")
    sh["se"] = r("va_se")
    sh["cpi"] = r("cpi")
    gp = {}
    for h in hh:
        gp[h] = {}
        for g in MS_GROUPS:
            num = den = 0.0
            for cc in C.c:
                if L.comgroup[cc] != g:
                    continue
                q = L.d.get((s, by, "qh", cc + "|" + h), 0.0)
                if q == 0:
                    continue
                num += L.lv(s, y, "pq", cc) * q
                den += L.lv(s, by, "pq", cc) * q
            gp[h][g] = num / den if den > 0 else sh["cpi"]
    sh["pgroup"] = gp
    return sh


def shock_rows(sh, s, y):
    rows = []
    for k in ("pop", "cons", "income_pc", "other", "wage", "emp_ag", "emp_nag"):
        for it in sorted(sh[k]):
            rows.append((s, y, k, it, sh[k][it]))
    for k in ("farm", "se", "cpi"):
        rows.append((s, y, k, "", sh[k]))
    for h in sorted(sh["pgroup"]):
        for g in MS_GROUPS:
            rows.append((s, y, "price_" + g, h, sh["pgroup"][h][g]))
    return rows


# ============================================================================================ simulation
def ms_simulate(M, sh, rng, opt):
    """One draw for one scenario-year: household weights, welfare, occupations, income components."""
    H = M.H
    nh = len(H)
    cg = H["cgehh"].astype(str).values
    w_h = H["wgt"].astype(float).values * np.array([sh["pop"].get(c, 1.0) for c in cg])
    if opt["price_effects"]:
        lp = np.array([[math.log(sh["pgroup"][c][g]) if c in sh["pgroup"] else 0.0 for g in MS_GROUPS] for c in cg])
        pidx = np.exp((M.W * lp).sum(axis=1))
    else:
        pidx = np.ones(nh)
    y0 = H["income"].astype(float).values
    wel0 = H["welfare"].astype(float).values
    if M.P is None:
        ratio = np.array([sh["income_pc"].get(c, 1.0) for c in cg])
        welfare = wel0 * ratio / pidx
        comp = {"wage": np.zeros(nh), "farm": np.zeros(nh), "se": np.zeros(nh), "other": y0 * ratio, "pidx": pidx}
        return w_h, welfare, np.zeros(0, dtype=int), comp
    P = M.P
    np_ = len(P)
    ph = M.ph
    w_p = w_h[ph]
    wb_p = H["wgt"].astype(float).values[ph]
    occ0 = P["occ"].astype(int).values
    occ = occ0.copy()
    lab = P["labtype"].astype(str).values
    if opt["occupational_choice"] and len(M.wa):
        score = M.logp - np.log(-np.log(rng.random(M.logp.shape)))
        wapos = {p: k for k, p in enumerate(M.wa)}
        for Lt in M.labtypes:
            inL = [p for p in M.wa if lab[p] == Lt]
            if not inL:
                continue
            for e in (1, 2, 3):
                g = sh["emp_ag"].get(Lt, 1.0) if e == 3 else sh["emp_nag"].get(Lt, 1.0)
                base_n = sum(wb_p[p] for p in inL if occ0[p] == e)
                current = sum(w_p[p] for p in inL if occ[p] == e)
                d = base_n * g - current
                if abs(d) < 1e-9:
                    continue
                if d < 0:
                    cand = sorted([p for p in inL if occ[p] == e], key=lambda p: score[wapos[p], e - 1])
                else:
                    cand = sorted([p for p in inL if occ[p] == 4], key=lambda p: -score[wapos[p], e - 1])
                if not cand:
                    continue
                cw = np.cumsum(w_p[cand])
                k = int(np.searchsorted(cw, abs(d), side="left")) + 1
                k = min(k, len(cand))
                for p in cand[:k]:
                    occ[p] = 4 if d < 0 else e
    wg = np.array([sh["wage"].get(l, 1.0) for l in lab])
    pw0 = P["wage"].astype(float).values
    lnw = P["lnw_hat"].astype(float).values
    wage = np.zeros(np_)
    for p in range(np_):
        if occ[p] == 1:
            wage[p] = pw0[p] * wg[p] if occ0[p] == 1 else math.exp(lnw[p] + M.sigma * rng.standard_normal()) * wg[p]
    if opt["wage_recalibration"]:
        for Lt in M.labtypes:
            m1 = (lab == Lt) & (occ == 1)
            m0 = (lab == Lt) & (occ0 == 1)
            if not m1.any() or not m0.any():
                continue
            base_mean = (pw0[m0] * wb_p[m0]).sum() / wb_p[m0].sum()
            sim_mean = (wage[m1] * w_p[m1]).sum() / w_p[m1].sum()
            if sim_mean > 0:
                wage[m1] *= base_mean * sh["wage"].get(Lt, 1.0) / sim_mean
    wage_h = np.bincount(ph, weights=wage, minlength=nh)
    n_farm = np.bincount(ph[occ == 3], minlength=nh).astype(float)
    n_se = np.bincount(ph[occ == 2], minlength=nh).astype(float)
    farm_h = M.fpw * n_farm * sh["farm"]
    se_h = M.spw * n_se * sh["se"]
    oth = H["other_inc"].astype(float).values * np.array([sh["other"].get(c, 1.0) for c in cg])
    y1 = wage_h + farm_h + se_h + oth
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(y0 > 0, np.clip(y1 / np.where(y0 > 0, y0, 1), 0.05, 20.0), 1.0)
    welfare = wel0 * ratio / pidx
    comp = {"wage": wage_h, "farm": farm_h, "se": se_h, "other": oth, "pidx": pidx}
    return w_h, welfare, occ, comp


def ms_point(M, sh, opt, n_iter, seed):
    """Median welfare over iterations (+ macro consistency); occupations of the first draw; mean income components."""
    rng = np.random.default_rng(seed)
    wels, occs, comps = [], [], []
    w_h = None
    for _ in range(1 if M.P is None else max(1, n_iter)):
        w_h, wel, occ, comp = ms_simulate(M, sh, rng, opt)
        wels.append(wel)
        occs.append(occ)
        comps.append(comp)
    welfare = wels[0].copy() if len(wels) == 1 else np.median(np.vstack(wels), axis=0)
    if opt["macro_consistency"]:
        H = M.H
        cg = H["cgehh"].astype(str).values
        hs = H["hsize"].astype(float).values
        wg = H["wgt"].astype(float).values
        w0 = H["welfare"].astype(float).values
        for h in pd.unique(cg):
            m = cg == h
            pw0 = wg[m] * hs[m]
            pw1 = w_h[m] * hs[m]
            mean0 = (w0[m] * pw0).sum() / pw0.sum()
            mean1 = (welfare[m] * pw1).sum() / pw1.sum()
            if mean1 > 0:
                welfare[m] *= mean0 * sh["cons"].get(h, 1.0) / mean1
    comp = {k: sum(c[k] for c in comps) / len(comps) for k in comps[0]}
    return w_h, welfare, occs[0], comp


def dasp_export(folder, country, tag, mb, M, sims, yrs, by, hh):
    """Files for the distributive analysis (dasp_report.py): households by scenario and year; hh[(s, y)] = (factor, welfare, income)"""
    H = M.H
    ys = [y for y in yrs if y == by or y % 5 == 0 or y == yrs[-1]]
    D = {"hhid": H["hhid"].astype(str).values, "area": H["area"].astype(str).values, "region": H["region"].astype(str).values,
         "cgehh": H["cgehh"].astype(str).values, "hsize": H["hsize"].astype(float).values, "wgt": H["wgt"].astype(float).values,
         "pline": H["pline"].astype(float).values}
    ed = np.full(len(H), np.nan)
    if M.P is not None:
        ad = M.P["age"].values >= 15
        yr = M.P["educ_years"].astype(float).values
        for h, e in zip(M.ph[ad], yr[ad]):
            if not ed[h] >= e:
                ed[h] = e
    D["educ"] = ["" if math.isnan(e) else "%g" % e for e in ed]
    for g in MS_GROUPS:
        D["w_" + g] = H["w_" + g].astype(float).values
    W = []
    for s in sims:
        for y in ys:
            if (s, y) not in hh:
                continue
            f, wel, comp = hh[(s, y)]
            W += [(s, y, h, f[h]) for h in sorted(f)]
            D["y|%s|%d" % (s, y)] = wel
            if M.P is not None:
                for k, c in (("wage", "wage"), ("farm", "farm"), ("se", "se"), ("oth", "other")):
                    D["%s|%s|%d" % (k, s, y)] = comp[c]
    pd.DataFrame(D).to_csv(os.path.join(folder, "dasp_data.csv"), index=False, float_format="%.9g")
    pd.DataFrame(W, columns=["scenario", "year", "cgehh", "factor"]).to_csv(os.path.join(folder, "dasp_weights.csv"), index=False, float_format="%.12g")
    with open(os.path.join(folder, "dasp_meta.json"), "w", encoding="utf-8") as f:
        json.dump({"country": country, "tag": tag, "tier": mb.tier, "survey": mb.meta.get("survey", ""), "welfare_unit": mb.meta.get("welfare_unit", ""),
                   "base_year": by, "final_year": yrs[-1], "years": ys, "scenarios": list(sims)}, f, indent=1)


# ============================================================================================ driver
def microsim(c, run_id, iterations=5, seed=20240101, occupational_choice=True, wage_recalibration=True,
             price_effects=True, macro_consistency=True, years=None, progress=None, dasp=True, dasp_options=None):
    """Runs the microsimulation on the results of run `run_id` (needs microlink.csv) and writes
    <country>/results/<run_id>/microsim/: summary, deciles, gic, labour, income, shocks (CSV), info.json, log.txt and the
    Excel report SDGSIM-Microsim-<c>-<run_id>.xlsx. years: None (survey year, every 5th year and the last year),
    "all", or a list of years. dasp: the distributive analysis (DASP, dasp_report.py) follows; see run_dasp()."""
    from .api import get_base
    progress = progress or (lambda msg, frac: None)
    t0 = time.time()
    rdir = os.path.join(country_dir(c), "results", run_id)
    lf = os.path.join(rdir, "microlink.csv")
    if not os.path.isfile(lf):
        raise RuntimeError("run %s has no microlink.csv - run the scenarios again" % run_id)
    out = os.path.join(rdir, "microsim")
    os.makedirs(out, exist_ok=True)
    logv = []

    def say(m, f):
        logv.append(m)
        progress(m, f)
    say("Microsimulation of %s, run %s - reading the micro database" % (c, run_id), 0.02)
    b = get_base(c)
    C = b.C
    mb = load_microbase(c)
    if mb is None:
        raise RuntimeError("no micro database and no poverty data for %s" % c)
    say("micro database: %s - %s (%d households%s" % (mb.tier, mb.meta.get("survey", ""), len(mb.H),
        ")" if mb.P is None else ", %d persons)" % len(mb.P)), 0.05)
    M = MicroModel(mb, logv)
    progress(logv[-1], 0.1)
    df = pd.read_csv(lf, dtype={"item": str, "var": str, "scenario": str}, keep_default_na=False, na_values=[])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    L = LinkData(df, C)
    sims = [s for s in L.scenarios if s == "base"] + [s for s in L.scenarios if s != "base"]
    ry = L.years
    sy = mb.meta.get("survey_year")
    sy = int(ry[0] if sy is None else sy)
    by = min(max(sy, ry[0]), ry[-1])
    if years is None:
        yrs = [y for y in ry if y >= by and (y == by or y % 5 == 0 or y == ry[-1])]
    elif years == "all":
        yrs = [y for y in ry if y >= by]
    else:
        yrs = sorted(set(int(y) for y in years if by <= int(y) <= ry[-1] and int(y) in ry))
    if by not in yrs:
        yrs.insert(0, by)
    # a scenario is simulated only for the years that the CGE model solved
    solved = {s: set(L.solved(s)) for s in sims}
    notes = list(mb.meta.get("notes", []))
    for s in sims:
        miss = [y for y in yrs if y not in solved[s]]
        if by not in solved[s]:
            msg = "Scenario %s is left out: the CGE model has no solution for the reference year %d." % (s, by)
        elif miss:
            msg = ("Scenario %s: the CGE model has no solution for %s; these years are left out (no growth incidence curve "
                   "and income table if the final year is missing)." % (s, ", ".join(map(str, miss))))
        else:
            continue
        notes.append(msg)
        say("*** " + msg, 0.1)
    sims = [s for s in sims if by in solved[s]]
    if not sims:
        raise RuntimeError("no scenario has CGE results for the reference year %d" % by)
    opt = {"occupational_choice": bool(occupational_choice and M.P is not None),
           "wage_recalibration": bool(wage_recalibration), "price_effects": bool(price_effects),
           "macro_consistency": bool(macro_consistency)}
    say("survey year %d, reference year %d; years %s; scenarios %s" % (sy, by, ", ".join(map(str, yrs)), ", ".join(sims)), 0.1)
    H = M.H
    z = H["pline"].astype(float).values
    hs = H["hsize"].astype(float).values
    area = H["area"].astype(str).values
    reg = H["region"].astype(str).values
    groups = ["National", "Rural", "Urban"]
    gmask = {"National": np.ones(len(H), dtype=bool), "Rural": area == "rural", "Urban": area == "urban"}
    regs = sorted(set(r for r in reg if r != ""))
    if 2 <= len(regs) <= 20:
        for r in regs:
            groups.append(r)
            gmask[r] = reg == r
    summ, dec, labt, inc, shk = [], [], [], [], []
    store, hhr = {}, {}
    npts = len(sims) * len(yrs)
    k = 0
    for s in sims:
        for y in yrs:
            k += 1
            if y not in solved[s]:
                continue
            sh = ms_shocks(L, C, s, y, by)
            shk.extend(shock_rows(sh, s, y))
            # common random numbers: the same draws for every scenario in a year
            w_h, wel, occ, comp = ms_point(M, sh, opt, iterations, seed + y)
            pw = w_h * hs
            nat = {}
            for g in groups:
                m = gmask[g]
                if not m.any():
                    continue
                for met, v in ms_summary(wel[m], z[m], pw[m]):
                    summ.append((s, y, g, met, v))
                    if g == "National":
                        nat[met] = v
            for d, v in enumerate(quantile_means(wel, pw, 10), 1):
                dec.append((s, y, d, v))
            store[(s, y)] = (wel, pw)
            hhr[(s, y)] = (sh["pop"], wel, comp)
            if M.P is not None:
                wp = w_h[M.ph]
                plab = M.P["labtype"].astype(str).values
                pwa = M.P["working_age"].values == 1
                for Lt in M.labtypes:
                    for o in range(1, 5):
                        msk = (plab == Lt) & pwa & (occ == o)
                        labt.append((s, y, Lt, OCC_NAMES[o], float(wp[msk].sum())))
            if y == yrs[-1]:
                w0 = H["welfare"].astype(float).values
                o = np.argsort(w0, kind="stable")
                pw0 = H["wgt"].astype(float).values * hs
                cw = np.cumsum(pw0[o]) / pw0.sum()
                grp = np.zeros(len(H), dtype=int)
                grp[o] = np.minimum(np.floor(cw * 10 - 1e-12).astype(int), 9)
                for d in range(10):
                    m = grp == d
                    ww = w_h[m]

                    def av(v):
                        return (v[m] * ww).sum() / ww.sum()
                    inc.append((s, d + 1, av(comp["wage"]), av(comp["farm"]), av(comp["se"]), av(comp["other"]),
                                av(comp["pidx"])))
            say("  %-14s %d  headcount %6.2f%%  Gini %5.2f   (%.0f s)" % (s, y, nat["p0"], nat["gini"], time.time() - t0),
                0.1 + 0.85 * k / npts)
    fy = yrs[-1]
    gic = []
    b0 = quantile_means(*store[("base", fy)], 100) if ("base", fy) in store else None
    for s in sims:
        if (s, fy) not in store:
            continue
        a = quantile_means(*store[(s, by)], 100)
        bq = quantile_means(*store[(s, fy)], 100)
        for p in range(100):
            gic.append((s, p + 1, 100 * (bq[p] / a[p] - 1),
                        float("nan") if (b0 is None or s == "base") else 100 * (bq[p] / b0[p] - 1)))
    tabs = {"summary": pd.DataFrame(summ, columns=["scenario", "year", "group", "metric", "value"]),
            "deciles": pd.DataFrame(dec, columns=["scenario", "year", "decile", "mean_welfare"]),
            "gic": pd.DataFrame(gic, columns=["scenario", "percentile", "growth", "vs_base"]),
            "labour": pd.DataFrame(labt, columns=["scenario", "year", "labtype", "occupation", "persons"]),
            "income": pd.DataFrame(inc, columns=["scenario", "decile", "wage", "farm", "selfemp", "other", "price_index"]),
            "shocks": pd.DataFrame(shk, columns=["scenario", "year", "shock", "item", "ratio"])}
    dasp_export(out, c, "%s-%s" % (c, run_id), mb, M, sims, yrs, by, hhr)
    for n, d in tabs.items():
        d.to_csv(os.path.join(out, n + ".csv"), index=False)
    info = {"country": c, "run_id": run_id, "tier": mb.tier, "survey": mb.meta.get("survey", ""), "survey_year": sy,
            "base_year": by, "final_year": fy, "years": yrs, "scenarios": sims, "groups": groups,
            "households": len(H), "persons": 0 if M.P is None else len(M.P),
            "population_million": float((H["wgt"].astype(float) * hs).sum() / 1e6),
            "welfare_unit": mb.meta.get("welfare_unit", ""), "options": opt, "iterations": iterations, "seed": seed,
            "mlogit_pseudo_r2": None if math.isnan(M.pseudo_r2) else float(M.pseudo_r2),
            "notes": notes, "generated": datetime.now().isoformat(timespec="seconds"),
            "seconds": round(time.time() - t0, 1)}
    rep = os.path.join(out, "SDGSIM-Microsim-%s-%s.xlsx" % (c, run_id))
    try:
        write_microsim_report(rep, tabs, info)
        info["report"] = rep
    except Exception as e:      # noqa: BLE001
        logv.append("Excel report not written: %s" % e)
    with open(os.path.join(out, "info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    say("done in %.0f s" % (time.time() - t0), 0.9 if dasp else 1.0)
    if dasp:
        try:
            dasp_report.run(out, dasp_options, lambda m, f: say(m, 0.9 + 0.1 * f))
        except Exception as e:      # noqa: BLE001  (the microsimulation results stay valid)
            say("*** distributive analysis (DASP) failed: %s" % e, 1.0)
    with open(os.path.join(out, "log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(logv))
    return info


def microsim_results(c, run_id, table):
    """Result table of the microsimulation of a run (summary, deciles, gic, labour, income, shocks) or "info" (dict)."""
    d = os.path.join(country_dir(c), "results", run_id, "microsim")
    table = str(table)
    if table == "info":
        with open(os.path.join(d, "info.json"), encoding="utf-8") as f:
            return json.load(f)
    f = os.path.join(d, table + ".csv")
    if not os.path.isfile(f):
        raise RuntimeError("no microsimulation table %s for run %s of %s" % (table, run_id, c))
    return pd.read_csv(f, dtype={"scenario": str, "group": str, "item": str, "labtype": str}, keep_default_na=False,
                       na_values=["", "NaN", "nan"])


def run_dasp(c, run_id, options=None, progress=None):
    """Distributive analysis (DASP) of the simulated households of a run: inequality, poverty, curves, decompositions, dominance,
    polarization, pro-poor growth, targeting, elasticities, progressivity, multidimensional measures. options: see
    dasp_report.OPTIONS. The microsimulation runs it with the default options."""
    return dasp_report.run(os.path.join(country_dir(c), "results", run_id, "microsim"), options, progress)


def dasp_results(c, run_id, table="tables"):
    """Results of the distributive analysis: "index", "tables", "curves", "notes" (DataFrames) or "info" (dict)"""
    return dasp_report.read(os.path.join(country_dir(c), "results", run_id, "microsim"), table)


def has_dasp(c, run_id):
    return os.path.isfile(os.path.join(country_dir(c), "results", run_id, "microsim", "dasp_info.json"))


def can_dasp(c, run_id):
    return dasp_report.has_data(os.path.join(country_dir(c), "results", run_id, "microsim"))


def has_microsim(c, run_id):
    return os.path.isfile(os.path.join(country_dir(c), "results", run_id, "microsim", "info.json"))


def can_microsim(c, run_id):
    return os.path.isfile(os.path.join(country_dir(c), "results", run_id, "microlink.csv"))


# ============================================================================================ Excel report
def write_microsim_report(path, tabs, info):
    S = tabs["summary"]
    lab = {m: l for m, l, _ in MS_METRICS}
    yrs = sorted(set(S["year"]))
    rows = []
    nat = S[S["group"] == "National"].set_index(["scenario", "year", "metric"])["value"]
    for s in pd.unique(S["scenario"]):
        for m, l, _ in MS_METRICS:
            rows.append([s, l] + [nat.get((s, y, m), float("nan")) for y in yrs])
    head = pd.DataFrame(rows, columns=["scenario", "indicator"] + [str(y) for y in yrs])
    S2 = S.copy()
    S2["indicator"] = [lab.get(m, m) for m in S2["metric"]]
    cover = pd.DataFrame({"item": ["Country", "Run", "Micro database", "Survey", "Survey year", "Reference year (shocks = 1)",
                                   "Final year", "Scenarios", "Households", "Persons", "Population represented (million)",
                                   "Welfare unit", "Options", "Iterations", "Occupation logit pseudo-R2", "Generated"],
                          "value": [str(x) for x in [info["country"], info["run_id"], info["tier"], info["survey"],
                                    info["survey_year"], info["base_year"], info["final_year"], ", ".join(info["scenarios"]),
                                    info["households"], info["persons"], round(info["population_million"], 3),
                                    info["welfare_unit"], "; ".join("%s=%s" % kv for kv in info["options"].items()),
                                    info["iterations"], "-" if info["mlogit_pseudo_r2"] is None else info["mlogit_pseudo_r2"],
                                    info["generated"]]]})
    method = pd.DataFrame({"step": ["1 Reweighting", "2 Occupations", "3 Incomes", "4 Prices", "5 Welfare", "Notes"],
        "description": [
            "Household weights grow with the CGE population of rural / urban households (h-rur / h-urb).",
            "Persons tier only: multinomial logit (wage employee / non-farm self-employed / farmer / not working) on working-age "
            "persons; job queuing (random Gumbel draws) moves people until employment of each labour type matches the CGE change "
            "in agricultural (farmers) and non-agricultural (wage, self-employed) employment.",
            "Persons tier: wages scale with the CGE average wage of the labour type (new wage earners: Mincer wage + random "
            "residual; mean re-calibrated); farm / self-employment income per worker with CGE value added per worker in "
            "agriculture / informal activities; other income with CGE non-labour income per capita. Other tiers: CGE per-capita "
            "income of the household type.",
            "Household Cobb-Douglas price index over 5 consumption groups (food, health+education, housing+energy, durables, "
            "other) with CGE composite prices (PQ) weighted by CGE household consumption.",
            "Welfare = base welfare x income ratio / price index; median over iterations; optional macro consistency: mean of "
            "rural / urban welfare rescaled to the CGE change in real per-capita consumption.",
            " ".join(info["notes"])]})
    labour = tabs["labour"] if len(tabs["labour"]) else pd.DataFrame(
        {"note": ["No person-level micro data (tier %s): no labour-market results." % info["tier"]]})
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, d in (("Cover", cover), ("Headline", head), ("Summary", S2), ("Deciles", tabs["deciles"]),
                        ("GIC", tabs["gic"]), ("Labour market", labour), ("Income sources", tabs["income"]),
                        ("CGE shocks", tabs["shocks"]), ("Method", method)):
            d.to_excel(xw, sheet_name=name, index=False)
    return path

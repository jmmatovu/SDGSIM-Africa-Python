r"""
Builds the SDGSIM/MAMS dataset of one African country (base year 2017) from

  * the GTAP 11b SAM of the country (gtap_sam.py)                         -> SAM (US$ million, 2017)
  * GTAP parameters (Armington ESBD, value-added ESBV, CDE INCP/SUBP)      -> trade and production elasticities,
                                                                              LES fallback elasticities
  * World Bank WDI (data/wdi/wdi_long.csv, download_wdi.py)               -> population, labour, growth, fiscal,
                                                                              education, health and WASH indicators
  * household surveys where available (data/surveys/<iso>-*.csv)           -> LES elasticities, Frisch, poverty, Gini,
                                                                              rural/urban consumption

    python build_country.py ken            (GTAP region code; 'all' = every country in countries.py)

Output: <OUT>/<Country>/datasets/<iso>-general-data.xlsx, <iso>-sdg-data.xlsx, <iso>-build-log.txt
        (OUT = SDGSIM-Africa-Python/countries, or the environment variable SDGSIM_BUILDER_OUT).
Python port of SDGSIM-Africa/builder/build_country.py: the GAMS load files (.inc) are not written (the Python model reads
the workbooks directly) and the empty hhdsurvey symbol of fix_hhdsurvey.py is added with openpyxl (add_hhdsurvey).
Input data (read only): SDGSIM_BUILDER_DATA (default SDGSIM-Africa/data: wdi, surveys), GTAP 11b in D:\EDIP\Data\MRIO\GTAP,
the Sierra Leone dataset (label list of the global set ac).   Values that are assumptions are RED in the workbooks and listed in the build log.
"""
import os
import shutil
import sys
from collections import OrderedDict, defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PYROOT = os.path.dirname(HERE)
DATA = os.environ.get("SDGSIM_BUILDER_DATA", r"F:\CGE-MAMS\SDGSIM\SDGSIM-Africa\data")
OUTROOT = os.environ.get("SDGSIM_BUILDER_OUT", os.path.join(PYROOT, "countries"))
sys.path.insert(0, HERE)
import gtap_sam as GS  # noqa: E402
import wbwriter as WW  # noqa: E402
from countries import COUNTRIES  # noqa: E402

SL = r"F:\CGE-MAMS\SDGSIM\SDGSIM-SierraLeone"
SL_DS = os.path.join(SL, "datasets", "SierraLeone2017")
GTAP = r"D:\EDIP\Data\MRIO\GTAP"
BASE = 2017
YEARS = list(range(BASE, 2051))
T11 = list(range(1991, 2051))
FOLD_TAXACT = False
GOV = ["ogov", "inftrns", "infwat", "infagr", "infenr", "edupg", "edusg", "edutg", "healthg"]

_WDI = None
_GPAR = {}


def wdi_all():
    global _WDI
    if _WDI is None:
        _WDI = pd.read_csv(os.path.join(DATA, "wdi", "wdi_long.csv"))
    return _WDI


class Ctx:
    """country context: data access and the list of assumptions"""

    def __init__(self, gcode):
        self.g = gcode
        self.iso, self.name = COUNTRIES[gcode]
        self.pfx = self.iso.lower()
        self.ds = self.name + "2017"
        self.root = os.path.join(OUTROOT, self.name)
        self.out = os.path.join(self.root, "datasets")
        d = wdi_all()
        self.w = d[d.iso3 == self.iso]
        self.assump = []
        self.notes = []
        self.survey = self._survey()
        self.drop_va = 5e-4          # activities with value added below this share of GDP are dropped
        self.lt_cap = 7.0            # upper bound of long-run GDP growth (%)
        self.t2end = 2040            # last solved year

    def series(self, code):
        s = self.w[self.w.indicator_code == code]
        return {int(y): float(v) for y, v in zip(s.year, s.value)}

    def near(self, code, year=BASE, maxgap=5, default=None):
        ser = self.series(code)
        if not ser:
            return default, None
        best = min(ser, key=lambda y: (abs(y - year), -y))
        if abs(best - year) <= maxgap:
            return ser[best], best
        return default, None

    def A(self, topic, text):
        self.assump.append((topic, text))

    def _survey(self):
        p = os.path.join(DATA, "surveys", "%s-survey-summary.csv" % self.pfx)
        q = os.path.join(DATA, "surveys", "%s-les-parameters.csv" % self.pfx)
        if os.path.exists(p) and os.path.exists(q):
            try:
                s, l = pd.read_csv(p), pd.read_csv(q)
                if set(s.area) >= {"rural", "urban"} and len(l) >= 8:
                    return {"summary": s, "les": l}
            except Exception:
                pass
        return None


# ----------------------------------------------------------------------------- GTAP parameters
def gpar(name):
    if name not in _GPAR:
        _GPAR[name] = pd.read_csv(os.path.join(GTAP, "default", name + ".csv"))
        _GPAR[name].columns = ["k", "reg", "v"]
    d = _GPAR[name]
    return d


def gtap_elas(ctx, N):
    """value-weighted Armington (ESBD) and VA substitution (ESBV) elasticities by aggregated sector"""
    esbd = gpar("ESBD")
    esbd = dict(zip(esbd[esbd.reg == ctx.g].k, esbd[esbd.reg == ctx.g].v))
    esbv = gpar("ESBV")
    esbv = dict(zip(esbv[esbv.reg == ctx.g].k, esbv[esbv.reg == ctx.g].v))
    g = GS.load_gsam()
    k = g[g.reg == ctx.g]
    imp = k[k.r.str.startswith("m_")].groupby(k.r.str[2:]).v.sum()
    va = k[k.r.isin(["Land", "NatRes", "UnSkLab", "SkLab", "Capital"]) & k.c.str.startswith("a_")].groupby(k.c.str[2:]).v.sum()
    sq, pe = {}, {}
    for s, _, _, gs in GS.AGG:
        gs = gs.split()
        wq = np.array([max(imp.get(x, 0), 1e-9) for x in gs])
        sq[s] = float(np.average([esbd.get(x, 2.0) for x in gs], weights=wq))
        wv = np.array([max(va.get(x, 0), 1e-9) for x in gs])
        pe[s] = float(np.average([esbv.get(x, 0.5) for x in gs], weights=wv))
    return sq, pe


def cde_income_elasticities(ctx, N):
    """Income elasticities implied by the GTAP CDE demand system (INCPAR e, SUBPAR b) at the 2017 budget shares:
       eta_i = [e_i (1 - a_i) + sum_k s_k e_k a_k] / sum_k s_k e_k + a_i - sum_k s_k a_k,  a = 1 - b"""
    inc = gpar("INCP")
    sub = gpar("SUBP")
    e = dict(zip(inc[inc.reg == ctx.g].k, inc[inc.reg == ctx.g].v))
    b = dict(zip(sub[sub.reg == ctx.g].k, sub[sub.reg == ctx.g].v))
    g = GS.load_gsam()
    k = g[(g.reg == ctx.g) & (g.c == "PRIV") & (g.r.str.match(r"^[dm]_"))]
    cons = k.groupby(k.r.str[2:]).v.sum()
    cons = cons[cons > 0]
    s = cons / cons.sum()
    E = sum(s[i] * e.get(i, 1) for i in s.index)
    a = {i: 1 - b.get(i, 0.5) for i in s.index}
    SA = sum(s[i] * a[i] for i in s.index)
    SEA = sum(s[i] * e.get(i, 1) * a[i] for i in s.index)
    eta = {i: (e.get(i, 1) * (1 - a[i]) + SEA) / E + a[i] - SA for i in s.index}
    # aggregate to SDGSIM sectors with consumption weights
    out = defaultdict(float)
    wt = defaultdict(float)
    for i, v in eta.items():
        sc = GS.G2S[i]
        out[sc] += cons[i] * v
        wt[sc] += cons[i]
    return {sc: out[sc] / wt[sc] for sc in out if wt[sc] > 0}


# ----------------------------------------------------------------------------- SAM
def build_sam(ctx):
    N0, info = GS.raw_sam(ctx.g)
    neg = [k for k, v in N0.items() if k[1] == "INV" and v < 0]
    for k in neg:
        N0.pop(k)
        ctx.A("Investment", "negative investment demand %s set to zero (GTAP stock changes)" % k[0])
    N0 = GS.clean_and_balance(N0)
    # activities without value added or with negligible output (GTAP placeholders): supply -> imports, rebalance
    tot0 = sum(v for (r, c), v in N0.items() if r.startswith("f-"))
    drop = []
    for a in sorted({c for (r, c) in N0 if c.startswith("a-")}):
        va = sum(v for (r, c), v in N0.items() if c == a and r.startswith("f-"))
        out = sum(v for (r, c), v in N0.items() if r == a)
        if va <= ctx.drop_va * tot0 or out <= 1e-4 * tot0:
            drop.append(a)
    for a in drop:
        for (r, c) in list(N0):
            if r == a:
                N0[("row", c)] = N0.get(("row", c), 0.0) + N0.pop((r, c))
            elif c == a:
                N0.pop((r, c))
        ctx.A("Sectors", "%s dropped (value added below %.2f%% of GDP in GTAP); its supply is imported" % (a, 100 * ctx.drop_va))
    # re-exports: exports may not exceed 98% of domestic output (net the excess against imports of the commodity)
    for c in sorted({r for (r, cc) in N0 if r.startswith("c-")}):
        X = sum(v for (r, cc), v in N0.items() if cc == c and r.startswith("a-"))
        E = N0.get((c, "row"), 0.0)
        tx = N0.get(("tax-exp", c), 0.0)
        if E - tx > 0.98 * X:
            d = E - tx - 0.98 * X
            M = N0.get(("row", c), 0.0)
            d = min(d, M) if M > 0 else 0.0
            if d > 0:
                N0[(c, "row")] -= d
                N0[("row", c)] -= d
                ctx.A("Re-exports", "%s: exports reduced by %.1f US$ mn (re-exports netted against imports)" % (c, d))
                drop.append(c)
    if drop:
        N0 = GS.clean_and_balance(N0, rel=0)
    N = defaultdict(float)
    for k, v in N0.items():
        N[k] += v

    def add(r, c, v):
        if abs(v) > 1e-12:
            N[(r, c)] += v

    def mv(src, dst, share, axis):
        """move share of the row (axis=0) or column (axis=1) of account src to dst"""
        for (r, c) in list(N):
            if axis == 0 and r == src:
                v = N[(r, c)] * share
                N[(r, c)] -= v
                add(dst, c, v)
            elif axis == 1 and c == src:
                v = N[(r, c)] * share
                N[(r, c)] -= v
                add(r, dst, v)
    rt, ct = GS.totals(N)
    gdp0 = sum(v for (r, c), v in N.items() if r.startswith("f-")) + sum(v for (r, c), v in N.items()
                                                                          if r in ("tax-com", "tax-imp", "tax-act"))
    ctx.gdp = gdp0
    ctx.notes.append("GTAP 11b SAM %s: GDP at market prices %.0f US$ million (2017), %d cells" % (ctx.g, gdp0, len(N0)))
    sectors = [s for s, _, _, _ in GS.AGG]
    # ---- 1. split government sectors (admn, educ, heal) into government services by function and a private part
    gx = {}
    ed_sh = [ctx.near(c, BASE, 6)[0] for c in ("SE.XPD.PRIM.ZS", "SE.XPD.SECO.ZS", "SE.XPD.TERT.ZS")]
    if all(x is not None and x > 0 for x in ed_sh):
        t = sum(ed_sh)
        eshare = {"edupg": ed_sh[0] / t, "edusg": ed_sh[1] / t, "edutg": ed_sh[2] / t}
        ctx.notes.append("government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: %s" %
                         ", ".join("%s %.3f" % kv for kv in eshare.items()))
    else:
        eshare = {"edupg": 0.45, "edusg": 0.35, "edutg": 0.20}
        ctx.A("Education split", "government education spending by level 0.45/0.35/0.20 (no WDI data)")
    ashare = OrderedDict([("inftrns", 0.10), ("infwat", 0.03), ("infagr", 0.05), ("infenr", 0.04)])
    ashare["ogov"] = 1 - sum(ashare.values())
    ctx.A("Government services by function", "public administration (GTAP osg) bought by government split into transport "
          "0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)")
    parts = {"educ": eshare, "heal": {"healthg": 1.0}, "admn": ashare}
    privmap = {"admn": "osrv", "educ": "edung", "heal": "healthng"}
    for s in ("admn", "educ", "heal"):
        a, c = "a-" + s, "c-" + s
        X = N.get((a, c), 0.0)
        G = N.get((c, "gov"), 0.0)
        if X <= 0:
            continue
        E = N.get((c, "row"), 0.0) - N.get(("tax-exp", c), 0.0)
        gov_out = max(min(G, X * 0.999, X - E / 0.85), 0.0)     # the private part must still cover exports
        sg = gov_out / X
        gx[s] = sg
        col = [(r, v) for (r, cc), v in N.items() if cc == a]
        labs = {r: v for r, v in col if r in ("f-labn", "f-labsk")}
        labtot = sum(labs.values())
        mix = {f: v / labtot for f, v in labs.items()} if labtot else {"f-labn": 0.5, "f-labsk": 0.5}
        va_other = sum(v for r, v in col if r in ("f-capprv", "f-land", "tax-act"))
        for part, sh in parts[s].items():
            ga, gc = "a-" + part, "c-" + part
            w = sg * sh
            for r, v in col:
                if r.startswith("c-"):
                    add(r, ga, w * v)
            for f in mix:
                add(f, ga, w * (labtot + va_other) * mix[f])   # government value added = labour
            add(ga, gc, w * X)
            add(gc, "gov", w * X)
        # private remainder
        for r, v in col:
            N[(r, a)] = v * (1 - sg)
        N[(a, c)] = X * (1 - sg)
        N[(c, "gov")] = G - gov_out
        ctx.notes.append("split %s: government share of output %.3f" % (s, sg))
    # minimum government health and education services (half of WDI public spending), moved from other government
    def gov_out(p):
        return N.get(("a-" + p, "c-" + p), 0.0)

    def shift(src, dst, amt):
        Xs = gov_out(src)
        if Xs <= 0 or amt <= 0:
            return 0.0
        f = min(amt / Xs, 0.6)
        for (r, c) in list(N):
            if c == "a-" + src:
                v = N[(r, c)] * f
                N[(r, c)] -= v
                add(r, "a-" + dst, v)
        v = Xs * f
        N[("a-" + src, "c-" + src)] -= v
        add("a-" + dst, "c-" + dst, v)
        N[("c-" + src, "gov")] -= v
        add("c-" + dst, "gov", v)
        return v
    for code, prts, lab in (("SH.XPD.GHED.GD.ZS", {"healthg": 1.0}, "health"), ("SE.XPD.TOTL.GD.ZS", eshare, "education")):
        r_, y_ = ctx.near(code, BASE, 5)
        if not r_:
            continue
        tgt = 0.5 * r_ / 100 * gdp0
        cur = sum(gov_out(p) for p in prts)
        if cur < tgt:
            moved = sum(shift("ogov", p, (tgt - cur) * sh) for p, sh in prts.items())
            ctx.A("Government services", "government %s services raised from %.1f%% to %.1f%% of GDP (half of WDI %s %s "
                  "%.1f%%), moved from other government services (GTAP books part of public %s spending under "
                  "public administration)" % (lab, 100 * cur / gdp0, 100 * (cur + moved) / gdp0, code, y_, r_, lab))
    # rename the private parts (admn -> osrv, educ -> edung, heal -> healthng)
    for s, p in privmap.items():
        for old, new in (("a-" + s, "a-" + p), ("c-" + s, "c-" + p)):
            for (r, c) in list(N):
                if r == old or c == old:
                    v = N.pop((r, c))
                    add(new if r == old else r, new if c == old else c, v)
    for k in [k for k, v in N.items() if abs(v) < 1e-9]:
        N.pop(k)
    # ---- 1b. production taxes / subsidies (GTAP tprd, tfe) -> folded into private capital income of the activity
    if FOLD_TAXACT:
        ta = 0.0
        for (r, c) in list(N):
            if r == "tax-act":
                v = N.pop((r, c))
                fac = {f: N.get((f, c), 0.0) for f in ("f-labn", "f-labsk", "f-capprv", "f-land")}
                fac = {f: x for f, x in fac.items() if x > 0}
                tf = sum(fac.values())
                for f, x in fac.items():
                    add(f, c, v * x / tf)
                ta += v
        N.pop(("gov", "tax-act"), None)
        ctx.A("Production taxes", "GTAP output and factor-use taxes/subsidies (net %.0f US$ mn, %.1f%% of GDP) spread over "
              "the factor incomes of each activity in proportion (no activity-tax account)" % (ta, 100 * ta / gdp0))
    # ---- 2. skilled labour -> secondary (f-labs) and tertiary (f-labt) completers
    tert = defaultdict(lambda: 0.30)
    for x in ["a-" + p for p in GOV] + ["a-edung", "a-healthng", "a-finc", "a-comm", "a-busi"]:
        tert[x] = 0.55
    for (r, c) in list(N):
        if r == "f-labsk":
            v = N.pop((r, c))
            add("f-labt", c, v * tert[c])
            add("f-labs", c, v * (1 - tert[c]))
    N.pop(("HH", "f-labsk"), None)
    # every activity needs labour: at least 5% of value added (taken from capital and land)
    for a in sorted({c for (r, c) in N if c.startswith("a-")}):
        lab = sum(N.get((f, a), 0.0) for f in ("f-labn", "f-labs", "f-labt"))
        oth = {f: N.get((f, a), 0.0) for f in ("f-capprv", "f-land") if N.get((f, a), 0.0) > 0}
        va = lab + sum(oth.values())
        if va > 0 and lab < 0.05 * va and oth:
            x = 0.05 * va - lab
            for f, v in oth.items():
                N[(f, a)] -= x * v / sum(oth.values())
            add("f-labn", a, x)
            ctx.A("Labour", "%s has (almost) no labour payments in GTAP: labour set to 5%% of value added" % a)
    # every private activity needs capital: at least 5% of value added (taken from land and labour)
    for a in sorted({c for (r, c) in N if c.startswith("a-") and c[2:] not in GOV}):
        cap = N.get(("f-capprv", a), 0.0)
        oth = {f: N.get((f, a), 0.0) for f in ("f-land", "f-labn", "f-labs", "f-labt") if N.get((f, a), 0.0) > 0}
        va = cap + sum(oth.values())
        if va > 0 and cap < 0.05 * va and oth:
            x = 0.05 * va - cap
            for f, v in oth.items():
                N[(f, a)] -= x * v / sum(oth.values())
            add("f-capprv", a, x)
            ctx.A("Capital", "%s has (almost) no capital payments in GTAP: capital set to 5%% of value added" % a)
    # factor and tax accounts pay their whole income to households / government: re-align the payments with the
    # (changed) factor and tax incomes and let household / government savings absorb the difference
    rt, ct = GS.totals(N)
    for acc, payee in [(f, "HH") for f in ("f-labn", "f-labs", "f-labt", "f-capprv", "f-land")] + \
                      [(t, "gov") for t in ("tax-com", "tax-imp", "tax-act", "tax-exp")]:
        if not any(r == acc for (r, c) in N):
            continue
        others = sum(v for (r, c), v in N.items() if c == acc and r != payee)
        N[(payee, acc)] = rt[acc] - others
    rt, ct = GS.totals(N)
    for inst in ("HH", "gov"):
        add("SAV", inst, rt[inst] - ct[inst])
    rt, ct = GS.totals(N)
    add("INV", "SAV", rt["SAV"] - ct["SAV"])
    ctx.A("Labour by education", "GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 "
          "in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled "
          "labour = f-labn (no or primary education)")
    # ---- 3. external and fiscal flows not in GTAP: remittances, budget grants, social transfers, tax revenue
    rem, ry = ctx.near("BX.TRF.PWKR.CD.DT", BASE, 3)
    rem = (rem or 0) / 1e6
    rem = min(rem, 0.15 * gdp0)
    oda, oy = ctx.near("DT.ODA.ODAT.CD", BASE, 3)
    grant = max(oda or 0, 0) / 1e6 * 0.30
    grant = min(grant, 0.05 * gdp0)
    soc = 0.01 * gdp0
    ctx.A("Transfers", "remittances = WDI BX.TRF.PWKR.CD.DT %s (%.0f US$ mn); budget grants = 30%% of net ODA (WDI "
          "DT.ODA.ODAT.CD %s) = %.0f; government transfers to households = 1%% of GDP (%.0f) - illustrative"
          % (ry, rem, oy, grant, soc))
    add("HH", "row", rem)
    add("SAV", "HH", rem)
    add("SAV", "row", -rem)
    add("gov", "row", grant)
    add("SAV", "gov", grant)
    add("SAV", "row", -grant)
    add("HH", "gov", soc)
    add("SAV", "gov", -soc)
    add("SAV", "HH", soc)
    taxes = sum(v for (r, c), v in N.items() if r == "gov" and c.startswith("tax-"))
    trat, ty = ctx.near("GC.TAX.TOTL.GD.ZS", BASE, 4)
    top = 0.0
    if trat:
        top = max(0.0, trat / 100 * gdp0 - taxes)
        ctx.notes.append("tax revenue GTAP %.1f%% of GDP; WDI GC.TAX.TOTL.GD.ZS %s %.1f%%" % (100 * taxes / gdp0, ty, trat))
    if not trat:
        ctx.A("Direct taxes", "no WDI tax revenue data: GTAP taxes kept")
    if top > 0:
        add("tax-dir", "HH", top)
        add("gov", "tax-dir", top)
        add("SAV", "HH", -top)
        add("SAV", "gov", top)
        ctx.A("Direct taxes", "household direct taxes raised by %.0f US$ mn (%.1f%% of GDP) so that total tax revenue matches WDI "
              "(GTAP covers few income taxes)" % (top, 100 * top / gdp0))
    # minimum savings: households 5% of income, government 1% of GDP; shortfalls are covered by additional current
    # transfers from abroad (private transfers / budget support) instead of foreign savings
    rt, ct = GS.totals(N)
    hhinc = rt["HH"]
    hhsav = N.get(("SAV", "HH"), 0.0)
    if hhsav < 0.05 * hhinc:
        x = 0.05 * hhinc - hhsav
        add("HH", "row", x)
        add("SAV", "HH", x)
        add("SAV", "row", -x)
        ctx.A("Transfers", "household savings below 5%% of income: additional private transfers from abroad of %.0f US$ mn "
              "(%.1f%% of GDP) instead of foreign savings" % (x, 100 * x / gdp0))
    govsav = N.get(("SAV", "gov"), 0.0)
    if govsav < 0.01 * gdp0:
        x = 0.01 * gdp0 - govsav
        add("gov", "row", x)
        add("SAV", "gov", x)
        add("SAV", "row", -x)
        ctx.A("Transfers", "government savings below 1%% of GDP: additional budget support from abroad of %.0f US$ mn "
              "(%.1f%% of GDP) instead of foreign savings" % (x, 100 * x / gdp0))
    # ---- 4. households: rural / urban
    hh_split(ctx, N, add)
    # ---- 5. capital accounts: institutions' savings and investment by capital type
    hsav = {h: N.pop(("SAV", h), 0.0) for h in ("h-rur", "h-urb")}
    govsav = N.pop(("SAV", "gov"), 0.0)
    rowsav = N.pop(("SAV", "row"), 0.0)
    N.pop(("INV", "SAV"), None)
    invcol = {r: v for (r, c), v in N.items() if c == "INV"}
    invtot = sum(invcol.values())
    for r in invcol:
        N.pop((r, "INV"))
    # public investment: 25% of investment, financed by government savings, foreign project loans (at least 10% of
    # public investment) and domestic borrowing (at least 2% of total investment); if government savings are larger,
    # public investment is larger (the model needs non-zero foreign and domestic government financing)
    pshare = 0.25
    G0 = pshare * invtot
    F_row = max(0.10 * G0, min(0.4 * max(rowsav, 0), G0 - govsav))
    D_dom = max(0.02 * invtot, G0 - govsav - F_row)
    G_inv = govsav + F_row + D_dom
    if G_inv > 0.6 * invtot:
        # government savings larger than 60% of investment: the excess is transferred to households (who save it)
        x = G_inv - 0.6 * invtot
        sh = {"h-rur": ctx.rur_share_pop, "h-urb": 1 - ctx.rur_share_pop}
        for h in sh:
            add(h, "gov", x * sh[h])
            hsav[h] += x * sh[h]
        govsav -= x
        G_inv = 0.6 * invtot
        ctx.A("Government investment", "government savings exceed 60%% of total investment: %.0f US$ mn (%.1f%% of GDP) "
              "transferred to households instead" % (x, 100 * x / gdp0))
    ctx.A("Government investment", "public investment = %.0f%% of total investment (%.0f US$ mn, %.1f%% of GDP), financed by "
          "government savings %.0f, foreign project loans %.0f and domestic borrowing %.0f" %
          (100 * G_inv / invtot, G_inv, 100 * G_inv / gdp0, govsav, F_row, D_dom))
    gshare = OrderedDict([("inftrns", 0.38), ("infenr", 0.14), ("infwat", 0.07), ("infagr", 0.06), ("healthg", 0.07),
                          ("edupg", 0.06), ("edusg", 0.05), ("edutg", 0.03), ("ogov", 0.14)])
    ctx.A("Public investment by function", "shares: " + ", ".join("%s %.2f" % kv for kv in gshare.items()) +
          " (typical African public investment programmes; replace with the country's capital budget)")
    for r, v in invcol.items():
        for k, sh in gshare.items():
            add(r, "inv-" + k, v * G_inv / invtot * sh)
        add(r, "inv-prv", v * (1 - G_inv / invtot))
    add("cap-gov", "gov", govsav)
    add("cap-gov", "cap-row", F_row)
    add("cap-gov", "cap-ngov", D_dom)
    for k, sh in gshare.items():
        add("inv-" + k, "cap-gov", G_inv * sh)
    add("cap-row", "row", rowsav)
    add("cap-ngov", "cap-row", rowsav - F_row)
    for h, v in hsav.items():
        add("cap-ngov", h, v)
    add("inv-prv", "cap-ngov", invtot - G_inv)
    # ---- 6. exports at most 90% of domestic output (after all restructuring); excess netted against imports
    changed = False
    for c in sorted({r for (r, cc) in N if r.startswith("c-")}):
        X = sum(v for (r, cc), v in N.items() if cc == c and r.startswith("a-"))
        E = N.get((c, "row"), 0.0)
        tx = N.get(("tax-exp", c), 0.0)
        if (E != 0 or tx != 0) and (X <= 0 or E - tx <= 1e-6 * max(X, 1.0)):
            N.pop((c, "row"), None)                       # no domestic output: no exports and no export tax
            N.pop(("tax-exp", c), None)
            changed = True
            ctx.A("Exports", "%s: exports without domestic output removed" % c)
            continue
        if E > 0 and E - tx > 0.90 * X:
            d = E - tx - 0.90 * X
            d = min(d, E)
            N[(c, "row")] = E - d
            M = N.get(("row", c), 0.0)
            dm = min(d, M)
            if dm > 0:
                N[("row", c)] = M - dm
            changed = True
            ctx.A("Exports", "%s: exports reduced by %.1f US$ mn to 90%% of domestic output" % (c, d))
    if changed:
        for k in [k for k, v in N.items() if abs(v) < 1e-9]:
            N.pop(k)
        N = defaultdict(float, GS.clean_and_balance(dict(N), rel=0))
    # ---- 7. check
    for k in [k for k, v in N.items() if abs(v) < 1e-9]:
        N.pop(k)
    imb = GS.imbalance(N)
    gap = max([abs(v) for v in imb.values()] or [0])
    ctx.notes.append("SDGSIM SAM: %d accounts, %d cells, max imbalance %.6f" % (len({a for k in N for a in k}), len(N), gap))
    if gap > 1e-4 * gdp0:
        raise RuntimeError("SAM not balanced: %s" % sorted(imb.items(), key=lambda x: -abs(x[1]))[:6])
    priv = [s for s in sectors if s not in ("admn", "educ", "heal") and ("a-" + s, "c-" + s) in N]
    ctx.gshare = gshare
    return dict(N), priv


def hh_split(ctx, N, add):
    """HH -> h-rur / h-urb"""
    rur, ry = ctx.near("SP.RUR.TOTL.ZS", BASE, 2, 50.0)
    rur /= 100
    ctx.rur_share_pop = rur
    sv = ctx.survey
    if sv is not None:
        sm = sv["summary"].set_index("area")
        ratio = float(sm.loc["urban", "pc_consumption_usd"] / sm.loc["rural", "pc_consumption_usd"])
        les = sv["les"]
        fs = {a: float(les[(les.area == a) & (les.group == "food")].budget_share.iloc[0]) for a in ("rural", "urban")}
        src = "survey %s %s" % (sv["summary"].get("survey", pd.Series(["?"])).iloc[0], sv["summary"].get("year", pd.Series(["?"])).iloc[0])
    else:
        ratio = 2.0
        fs = {"rural": 0.60, "urban": 0.45}
        src = "assumption"
        ctx.A("Rural / urban households", "urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, "
              "0.45 urban (no household survey)")
    ratio = min(max(ratio, 1.1), 4.0)
    thC = rur / (rur + (1 - rur) * ratio)          # rural share of household consumption
    ctx.notes.append("households: rural population share %.3f (WDI %s); urban/rural per-capita consumption %.2f (%s); "
                     "rural share of consumption %.3f" % (rur, ry, ratio, src, thC))
    # consumption: RAS on the 2-column matrix, seeded by food / non-food weights
    food = {"c-cere", "c-vegf", "c-ocrp", "c-lvst", "c-fish", "c-food"}
    cons = {r: v for (r, c), v in N.items() if c == "HH" and r.startswith("c-")}
    C = sum(cons.values())
    Cfood = sum(v for r, v in cons.items() if r in food)
    seed = {}
    for r, v in cons.items():
        fr = fs["rural"] / max(Cfood / C, 1e-6) if r in food else (1 - fs["rural"]) / max(1 - Cfood / C, 1e-6)
        fu = fs["urban"] / max(Cfood / C, 1e-6) if r in food else (1 - fs["urban"]) / max(1 - Cfood / C, 1e-6)
        seed[r] = [v * thC * fr, v * (1 - thC) * fu]
    tgt = [thC * C, (1 - thC) * C]
    for it in range(200):
        for r in seed:                                  # row totals (signed values stay signed)
            s = sum(seed[r])
            if abs(s) > 1e-12:
                seed[r] = [x * cons[r] / s for x in seed[r]]
        for j in range(2):
            s = sum(seed[r][j] for r in seed)
            seed_scale = tgt[j] / s
            for r in seed:
                seed[r][j] *= seed_scale
    # factor income: land and unskilled labour mostly rural, skilled labour and capital mostly urban
    fac = {f: N.pop(("HH", f), 0.0) for f in ("f-labn", "f-labs", "f-labt", "f-capprv", "f-land")}
    Y = sum(fac.values())
    other = {c: N.pop(("HH", c), 0.0) for c in ("gov", "row")}
    tax = N.pop(("tax-dir", "HH"), 0.0)
    sav = N.pop(("SAV", "HH"), 0.0)
    for r in cons:
        N.pop((r, "HH"))
    # rural income such that both household groups save the same share of their income, reached through the capital share
    rs = {"f-land": 0.90, "f-labn": min(0.95, rur * 1.10), "f-labs": 0.25, "f-labt": 0.10}
    s_avg = sav / (Y + sum(other.values()))
    target = (thC * C + 0.2 * tax) / (1 - s_avg)
    rem_r = target - sum(fac[f] * rs[f] for f in rs) - other["row"] * 0.4 - other["gov"] * rur
    kr = rem_r / fac["f-capprv"] if fac["f-capprv"] > 0 else 0.3
    kr = min(max(kr, 0.05), 0.80)
    rs["f-capprv"] = kr
    ctx.A("Rural / urban households", "factor income shares of rural households: land 0.90, unskilled labour %.2f, secondary "
          "labour 0.25, tertiary labour 0.10, capital %.2f (capital share solved so that both groups save the same "
          "share of income); remittances 40%% rural; direct taxes 20%% rural" % (rs["f-labn"], kr))
    if kr in (0.05, 0.80):
        ctx.notes.append("NOTE capital share of rural households at its bound (%.2f): savings rates differ by group" % kr)
    inc = {"h-rur": 0.0, "h-urb": 0.0}
    for f, v in fac.items():
        add("h-rur", f, v * rs[f])
        add("h-urb", f, v * (1 - rs[f]))
        inc["h-rur"] += v * rs[f]
        inc["h-urb"] += v * (1 - rs[f])
    for c, v in other.items():
        sh = 0.4 if c == "row" else rur
        add("h-rur", c, v * sh)
        add("h-urb", c, v * (1 - sh))
        inc["h-rur"] += v * sh
        inc["h-urb"] += v * (1 - sh)
    for j, h in enumerate(("h-rur", "h-urb")):
        for r in seed:
            add(r, h, seed[r][j])
        th = 0.2 if h == "h-rur" else 0.8
        add("tax-dir", h, tax * th)
        s = inc[h] - tax * th - sum(seed[r][j] for r in seed)
        add("SAV", h, s)
        ctx.notes.append("%s: income %.0f, consumption %.0f, savings %.0f (%.1f%% of income)" %
                         (h, inc[h], sum(seed[r][j] for r in seed), s, 100 * s / inc[h]))
        if s < 0:
            ctx.notes.append("WARNING %s savings negative" % h)


def household_params(ctx, N):
    """rural share, poverty, Gini, Frisch and the source texts used by the workbooks"""
    rur, _ = ctx.near("SP.RUR.TOTL.ZS", BASE, 2, 50.0)
    ctx.rur = rur / 100
    sv = ctx.survey
    pop = ctx.near("SP.POP.TOTL", BASE, 1)[0] / 1000
    cons = {h: sum(v for (r, c), v in N.items() if c == h and r.startswith("c-")) for h in ("h-rur", "h-urb")}
    pc = {"h-rur": cons["h-rur"] * 1e6 / (pop * 1000 * ctx.rur), "h-urb": cons["h-urb"] * 1e6 / (pop * 1000 * (1 - ctx.rur))}
    if sv is not None:
        sm = sv["summary"].set_index("area")
        sname = "%s %s" % (sm["survey"].iloc[0] if "survey" in sm else "survey", sm["year"].iloc[0] if "year" in sm else "")
        yr = int(str(sm["year"].iloc[0])[:4]) if "year" in sm else 2018
        ctx.pov = {h: {"p0": float(sm.loc[a, "poverty_p0"]), "gini": float(sm.loc[a, "gini"]), "obs": int(sm.loc[a, "obs"])}
                   for h, a in (("h-rur", "rural"), ("h-urb", "urban"))}
        ctx.pov_src, ctx.pov_red = "%s microdata (national poverty line), rural / urban" % sname, False
        ctx.povyear = min(max(yr, BASE), 2030)
        ctx.frisch = {"h-rur": float(sm.loc["rural", "frisch"]), "h-urb": float(sm.loc["urban", "frisch"])}
        ctx.frisch_src = "%s per-capita consumption, Lluch-Powell-Williams: -36*cpc^-0.36" % sname
        ctx.les_src = "%s Working-Leser Engel curves by group (food, health+education, housing, durables, other) mapped to commodities" % sname
    else:
        nat, ny = ctx.near("SI.POV.NAHC", BASE, 8)
        if nat is None:
            nat, ny = ctx.near("SI.POV.DDAY", BASE, 8, 35.0)
            src = "WDI SI.POV.DDAY (US$2.15 a day) %s" % ny
        else:
            src = "WDI SI.POV.NAHC (national line) %s" % ny
        nat /= 100
        pr = min(nat * 1.3, 0.95)
        pu = max((nat - ctx.rur * pr) / (1 - ctx.rur), 0.02)
        gi, gy = ctx.near("SI.POV.GINI", BASE, 10, 40.0)
        gi /= 100
        ctx.pov = {"h-rur": {"p0": pr, "gini": gi * 0.9}, "h-urb": {"p0": pu, "gini": gi}}
        ctx.pov_src, ctx.pov_red = ("%s; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI %s (rural 0.9 x) - "
                                    "replace with survey values" % (src, gy)), True
        ctx.povyear = BASE
        ctx.A("Poverty", "no household survey: " + ctx.pov_src)
        ctx.frisch = {h: -36 * max(v, 50) ** (-0.36) for h, v in pc.items()}
        ctx.frisch_src = "Lluch-Powell-Williams -36*cpc^-0.36 with per-capita consumption from the SAM (US$)"
        ctx.les_src = ("GTAP 11b CDE demand system (INCPAR, SUBPAR) income elasticities at 2017 budget shares; rural non-food "
                       "+5% (no household survey)")
    ctx.p0_nat = ctx.rur * ctx.pov["h-rur"]["p0"] + (1 - ctx.rur) * ctx.pov["h-urb"]["p0"]


def add_hhdsurvey(path):
    """Empty hhdsurvey(ac,ac) symbol (poverty module: no survey records, lognormal approach) - fix_hhdsurvey.py."""
    import openpyxl
    from openpyxl.styles import Font
    wb = openpyxl.load_workbook(path)
    if "hhdsurvey" not in wb.sheetnames:
        ws = wb.create_sheet("hhdsurvey")
        ws["A1"] = "hhdsurvey(ac,ac)"
        ws["A1"].font = Font(bold=True, size=13, color="1F3864")
        ws["A2"] = "household survey records for the poverty module (none: lognormal approach)"
        ws["A3"] = "Source: empty (model defaults)"
        ws["A3"].font = Font(size=8, color="595959")
        ws["A5"] = "ac"
        ws["A5"].font = Font(bold=True)
    ix = wb["Index"]
    if not any(str(ix.cell(i, 2).value).lower() == "hhdsurvey" for i in range(1, ix.max_row + 1)):
        r = ix.max_row + 1
        for k, v in enumerate(("par", "hhdsurvey", "hhdsurvey!A5", 1, 1), 1):
            ix.cell(r, k, v)
    if "Sources" in wb.sheetnames:
        so = wb["Sources"]
        if not any(str(so.cell(i, 1).value) == "hhdsurvey" for i in range(1, so.max_row + 1)):
            r = so.max_row + 1
            for k, v in enumerate(("hhdsurvey", "household survey records for the poverty module (none: lognormal approach)",
                                   "empty (model defaults)", "data"), 1):
                so.cell(r, k, v)
    wb.save(path)


def build(gcode, robust=False, short=False):
    import workbooks as WB
    WW.LOG.clear()
    ctx = Ctx(gcode)
    if robust:
        ctx.drop_va, ctx.lt_cap = 3e-3, 5.0
        ctx.A("Robust build", "second attempt: sectors below 0.3% of GDP dropped and long-run growth capped at 5% "
              "(the first build did not solve over the whole period)")
    if short:
        ctx.t2end = 2035
        ctx.A("Simulation period", "the model is solved 2017-2035 (it did not solve up to 2040 with this dataset); "
              "use Simulation years to try a later final year after improving the data")
    os.makedirs(ctx.out, exist_ok=True)
    N, priv = build_sam(ctx)
    household_params(ctx, N)
    Wg, ac = WB.build_general(ctx, N, priv)
    Ws, labels = WB.build_sdg(ctx, ac)
    acset = Wg.syms["ac"]
    years = {str(y) for y in T11}
    for x in sorted(labels):
        if (x,) not in acset.recs and x not in years and x != "dummy":
            acset.add(x)
    if ("dummy",) not in acset.recs:
        acset.add("dummy")
    Wg.write(os.path.join(ctx.out, "%s-general-data.xlsx" % ctx.pfx))
    Ws.write(os.path.join(ctx.out, "%s-sdg-data.xlsx" % ctx.pfx))
    add_hhdsurvey(os.path.join(ctx.out, "%s-general-data.xlsx" % ctx.pfx))
    with open(os.path.join(ctx.out, "%s-build-log.txt" % ctx.pfx), "w", encoding="utf-8") as f:
        f.write("%s SDGSIM dataset (base year 2017) - build log\n\n" % ctx.name + "\n".join(ctx.notes) +
                "\n\nASSUMPTIONS (shown in red in the workbooks)\n")
        for k, v in ctx.assump:
            f.write("- %s: %s\n" % (k, v))
    return ctx


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "ken"
    todo = list(COUNTRIES) if arg == "all" else arg.split(",")
    for g in todo:
        try:
            c = build(g)
            print("OK", g, c.name, "%d notes, %d assumptions" % (len(c.notes), len(c.assump)), flush=True)
        except Exception as e:
            import traceback
            traceback.print_exc()
            print("FAILED", g, e, flush=True)

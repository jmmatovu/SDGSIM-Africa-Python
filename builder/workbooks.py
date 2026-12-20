"""
SDGSIM input workbooks for an African country (adapted from SDGSIM-SierraLeone/src/build_sln_workbooks.py).
Writes <iso>-general-data.xlsx and <iso>-sdg-data.xlsx into ctx.out.
"""
import math
import os
from collections import OrderedDict

import pandas as pd

import build_country as BC
import gtap_sam as GS
import wbwriter as WW

BASE = BC.BASE
YEARS = BC.YEARS
T11 = BC.T11
GOV = BC.GOV


def gdx_labels():
    """model labels of the SDGSIM global set ac from the Sierra Leone dataset (non-SAM labels), read from the set
    column of sln-general-data.xlsx (the workbook from which gdxxrw made the gdx; same element order)"""
    import openpyxl
    wb = openpyxl.load_workbook(os.path.join(BC.SL_DS, "sln-general-data.xlsx"), read_only=True, data_only=True)
    ix = {str(r[1]).lower(): r for r in wb["Index"].iter_rows(values_only=True) if r and len(r) > 2 and r[1] is not None}
    sh, cell = str(ix["ac"][2]).split("!")
    cell = cell.split(":")[0]
    sh = sh.strip("'")
    col = "".join(ch for ch in cell if ch.isalpha())
    row0 = int("".join(ch for ch in cell if ch.isdigit()))
    ci = openpyxl.utils.column_index_from_string(col)
    out = []
    for r in wb[sh].iter_rows(min_row=row0, min_col=ci, max_col=ci, values_only=True):
        v = r[0]
        if v is None:
            if out:
                break
            continue
        out.append(str(v).strip())
    wb.close()
    return [x for x in out if x.lower() != "ac"]


def build_general(ctx, N, priv):
    W = WW.WB("general", "%s 2017" % ctx.name)
    agr = [s for s in priv if GS.SCLASS.get(s) == "agr"]
    ind = [s for s in priv if GS.SCLASS.get(s) in ("min", "man", "util", "cons")]
    man = [s for s in priv if GS.SCLASS.get(s) == "man"]
    mins = [s for s in priv if GS.SCLASS.get(s) == "min"]
    sern = [s for s in priv if s not in agr and s not in ind]
    privx = priv + ["edung", "healthng"]
    privx = [s for s in privx if ("a-" + s, "c-" + s) in N]
    sern = [s for s in sern if s in privx] + [s for s in ("edung", "healthng") if s in privx]
    gov = [g for g in GOV if ("a-" + g, "c-" + g) in N]
    A = ["a-" + s for s in privx] + ["a-" + g for g in gov]
    # commodities: produced ones + imported-only ones
    Cset = {r for (r, c) in N if r.startswith("c-")} | {c for (r, c) in N if c.startswith("c-")}
    C = ["c-" + a[2:] for a in A] + sorted(x for x in Cset if x not in ["c-" + a[2:] for a in A])
    F_lab = ["f-labn", "f-labs", "f-labt"]
    F_gcap = ["f-cap" + g for g in gov]
    F = F_lab + ["f-lab", "f-capprv"] + F_gcap + ["f-land"]
    INV = ["inv-prv"] + ["inv-" + g for g in gov]
    extra = ["total", "ngov", "hhd", "ageg1", "agelabent", "agelab", "agep", "ages", "aget", "ageplast", "ageslast", "agetlast",
             "trngovgov", "subcomz", "trrowgov", "trgovrow", "trgovngov", "ndfgov", "nffgov", "trngovrow", "trfacrow", "nffngov",
             "fdiz", "dkngov", "mps", "tins", "uerat", "cpi", "approach", "welfareindex", "p0", "gini", "group", "numobs",
             "tfplagtrd", "shrdkgov", "prodelasva", "prodelasva2", "grwexpeclag", "gdppcdol", "exr00dol", "netprfrat", "sam", "qlab",
             "sigmat", "sigmaq", "marg-m", "marg-e", "gov", "row",
             "prmngr", "u5mr", "matmr", "watar", "sanar", "dummy", "qhpc", "edu-qual", "wage-prem", "goal", "baseyr", "1990",
             "neting1", "prom", "grdcont", "rep", "dropout", "grdexit", "grd1", "grd2", "grd3", "grd4", "grd5", "grd6"]
    ac = list(OrderedDict.fromkeys(A + C + F + ["h-rur", "h-urb", "gov", "row", "tax-com", "tax-imp", "tax-act", "tax-exp", "tax-dir", "marg-d",
                                                "cap-ngov", "cap-gov", "cap-row"] + INV + ["dstk"] + extra))
    acc = sorted({r for r, c in N} | {c for r, c in N})
    ac += [a for a in acc if a not in ac]
    for x in gdx_labels():
        if x not in ac and not x.startswith(("a-", "c-", "f-lab-", "f-cap", "inv-")):
            ac.append(x)
    # ---- time sets
    s = W.sym("t11", "set", ["t11"], "all years (incl. years before the simulation period)", "model template")
    for y in T11:
        s.add(str(y))
    s = W.sym("t1", "set", ["t11"], "all potential years for model simulations", "model template")
    for y in YEARS:
        s.add(str(y))
    s = W.sym("t2", "set", ["t1"], "auxiliary time set identical to t as defined initially", "model template")
    for y in range(BASE, ctx.t2end + 1):
        s.add(str(y))
    s = W.sym("tminrep", "set", ["t1"], "first year in standard reports", "set to 2022 (assumption)", True)
    s.add("2022")
    s = W.sym("tmaxrep", "set", ["t1"], "last year in standard reports", "set to 2030 (assumption)", True)
    s.add("2030")
    s = W.sym("tpovdata", "set", ["t1"], "year of the poverty data", "survey / WDI")
    s.add(str(ctx.povyear))
    s = W.sym("ac", "set", ["*"], "global set: SAM accounts and model labels", "GTAP 11b SAM restructured + SDGSIM labels")
    for a in ac:
        s.add(a)

    def sset(name, items, desc, dom="ac", src="GTAP 11b SAM restructured"):
        s = W.sym(name, "set", [dom], desc, src)
        for x in items:
            s.add(x)
        return s
    sset("a", A, "activities")
    sset("aprv", ["a-" + x for x in privx], "private activities")
    sset("aagr", ["a-" + x for x in agr], "agricultural activities (report set)", "a")
    sset("aind", ["a-" + x for x in ind], "industrial activities (report set)", "a")
    sset("aindmin", ["a-" + x for x in mins], "mining (report set)", "a")
    sset("aindman", ["a-" + x for x in man], "manufacturing (report set)", "a")
    sset("asernongov", ["a-" + x for x in sern], "non-government services (report set)", "a")
    sset("c", C, "commodities")
    sset("cagr", [c for c in C if c[2:] in agr], "agricultural commodities (report set)", "c")
    sset("cind", [c for c in C if c[2:] in ind], "industrial commodities (report set)", "c")
    sset("cindmin", [c for c in C if c[2:] in mins], "mining commodities (report set)", "c")
    sset("cindman", [c for c in C if c[2:] in man], "manufactured commodities (report set)", "c")
    sset("csernongov", [c for c in C if c[2:] in sern], "non-government services (report set)", "c")
    sset("f", F, "factors")
    sset("flab", F_lab + ["f-lab"], "labour (by highest education cycle completed) and the labour aggregate", "f")
    sset("fcap", ["f-capprv"] + F_gcap, "capital", "f")
    sset("fcapgov", F_gcap, "government capital", "f")
    sset("fcapgovinf2", F_gcap, "government capital (infrastructure-type treatment)", "f")
    sset("ins", ["h-rur", "h-urb", "gov", "row"], "institutions")
    sset("h", ["h-rur", "h-urb"], "households (rural / urban)", "ins")
    sset("hrur", ["h-rur"], "rural households", "h")
    sset("insgov", ["gov"], "government", "ins")
    sset("insngov", ["ngov"], "non-government (aggregate)", "ac")
    sset("insrow", ["row"], "rest of the world", "ins")
    sset("tacd", [], "domestic trade and transport margins (none: GTAP values at purchaser prices)", "ac")
    taxes = [t for t in ("tax-com", "tax-imp", "tax-act", "tax-exp", "tax-dir") if any(r == t for (r, c) in N)]
    sset("tax", taxes, "tax accounts")
    sset("taximp", ["tax-imp"], "import tariffs", "tax")
    sset("taxcom", ["tax-com"], "sales taxes on commodities", "tax")
    sset("taxact", [t for t in taxes if t == "tax-act"], "taxes on production and factor use", "tax")
    sset("taxexp", [t for t in taxes if t == "tax-exp"], "export taxes (GTAP)", "tax")
    sset("capins", ["cap-ngov", "cap-gov", "cap-row"], "capital accounts of institutions")
    for nm, dom, d in (("ced", "c", "commodities with export demand elasticity"), ("cencet", "c", "commodities not in CET"),
                       ("ghg", "ac", "greenhouse gases"), ("insngo", "ins", "non-government organisations"),
                       ("intdomrow", "ac", "interest payments"), ("tace", "ac", "export margins"), ("tacm", "ac", "import margins"),
                       ("taxva", "tax", "value-added taxes on factors"),
                       ("taxvac", "tax", "VAT on commodities"), ("subcom", "ac", "commodity subsidies"),
                       ("capfin", "ac", "financial capital accounts"), ("fcapgovinf", "f", "government infrastructure capital (special)")):
        sset(nm, [], d + " (none in this dataset)", dom)
    sset("hpovcpi", ["h-rur"], "household whose CPI determines changes in the poverty line", "h")
    W.sym("mhpov", "set", ["ac", "ac"], "household aggregation for poverty reports (none)", "-")
    sset("inv", INV, "investment by capital type")
    sset("dstk", ["dstk"], "stock change")
    s = W.sym("mfcapinv", "set", ["ac", "ac"], "capital stock -> investment account", "SDGSIM convention")
    s.add(("f-capprv", "inv-prv"))
    for g in gov:
        s.add(("f-cap" + g, "inv-" + g))
    s = W.sym("mactinv", "set", ["ac", "ac"], "activity -> investment account (capital used)", "SDGSIM convention")
    for a in A:
        g = a[2:]
        s.add((a, "inv-" + g if g in gov else "inv-prv"))
    s = W.sym("mfacnest", "set", ["ac", "ac"], "labour types nested in the labour aggregate", "SDGSIM convention")
    for f in F_lab:
        s.add((f, "f-lab"))
    W.sym("mapaggreg", "set", ["ac", "ac"], "aggregation of accounts (none)", "-")
    # ---- SAM
    s = W.sym("sam", "par", ["ac", "ac"], "Social accounting matrix 2017 in SDGSIM format (US$ million)",
              "GTAP 11b (2017) SAM of %s restructured: government services by function, labour by education, rural/urban "
              "households, capital account by institution and investment type, transfers from WDI" % ctx.name)
    order = [x for x in ac if any(k[0] == x or k[1] == x for k in N)]
    for r in order:
        for c in order:
            if (r, c) in N:
                s.add((r, c), round(N[(r, c)], 6))
    red_rows = {"inv-" + g for g in gov} | {"cap-gov", "cap-row", "h-rur", "h-urb"}
    for k in list(s.recs):
        if k[0] in red_rows or k[1] in red_rows:
            s.red.add(k)
    # ---- growth, closures, rules
    g = ctx.series("NY.GDP.MKTP.KD.ZG")
    hist = [g[y] for y in range(2010, 2020) if y in g]
    lt = min(max(sum(hist) / len(hist) if hist else 4.5, 2.0), ctx.lt_cap)
    s = W.sym("gdpgrw", "par", ["t1"], "real GDP growth at factor cost (%/100)",
              "WDI NY.GDP.MKTP.KD.ZG 2018-2024; later years assumption %.1f%% (2010-19 average, bounded 2-%.0f%%)" % (lt, ctx.lt_cap))
    for y in range(BASE + 1, 2041):
        if y in g and y <= 2024:
            v = min(max(g[y], -3.0), 12.0)
            s.add(str(y), round(v / 100, 5), red=(v != g[y]))
            if v != g[y]:
                ctx.A("GDP growth", "%d: WDI growth %.1f%% bounded to %.1f%% (the TFP calibration cannot follow large "
                      "one-year shocks)" % (y, g[y], v))
        else:
            s.add(str(y), round(lt / 100, 5), red=True)
    s = W.sym("tfp010", "par", ["a", "t1"], "TFP index in the base year", "model convention")
    for a in A:
        s.add((a, str(BASE)), 1)
    s = W.sym("tfpelastrd0", "par", ["a", "t1"], "elasticity of TFP with respect to trade", "template default", True)
    for a in A:
        s.add((a, str(BASE)), 0.001)
    s = W.sym("mtfp0", "par", ["a", "f"], "TFP depends on public capital (value = relative strength)",
              "SDGSIM convention: other government, transport and energy capital raise TFP in all private activities; "
              "agricultural public capital in agriculture only (assumption)")
    for a in ["a-" + x for x in privx]:
        for fg in ("f-capogov", "f-capinftrns", "f-capinfenr"):
            if fg in F_gcap:
                s.add((a, fg), 1, red=(fg == "f-capinfenr"))
        if a[2:] in agr and "f-capinfagr" in F_gcap:
            s.add((a, "f-capinfagr"), 1, red=True)
    for nm, v, d in (("govclos0", 1, "government closure (1 = domestic taxes scaled)"), ("siclos0", 5, "savings-investment closure"),
                     ("rowclos0", 1, "rest-of-world closure (flexible exchange rate)")):
        s = W.sym(nm, "par", ["t1"], d, "template default", True)
        s.add(str(BASE), v)
    s = W.sym("govspndrule0", "par", ["ac", "t1"], "government spending rules (2 = share of GDP)", "template default", True)
    for g_ in gov:
        s.add(("c-" + g_, str(BASE)), 2)
        s.add(("f-cap" + g_, str(BASE)), 2)
    for c in C:
        if c[2:] not in gov and abs(N.get((c, "gov"), 0)) > 0:
            s.add((c, str(BASE)), 2)                      # government purchases of private goods and services
    for x in ("trngovgov", "subcomz", "trrowgov"):
        s.add((x, str(BASE)), 2)
    s = W.sym("govrecrule0", "par", ["ac", "t1"], "government receipt rules (2 = share of GDP)", "template default", True)
    for x, v in [(t, 2) for t in taxes] + [("trgovrow", 2), ("trgovngov", 1),
                 ("ndfgov", 2), ("nffgov", 2)]:
        s.add((x, str(BASE)), v)
    s = W.sym("ngovpayrule0", "par", ["ac", "t1"], "non-government payment rules", "template default", True)
    for x in ("trngovrow", "trfacrow", "nffngov", "fdiz", "dkngov"):
        s.add((x, str(BASE)), 2)
    s = W.sym("facclos0", "par", ["f", "t1"], "factor market closures (2 = endogenous unemployment, 1 = full employment)",
              "template default", True)
    for f in F_lab:
        s.add((f, str(BASE)), 2)
    for f in ("f-capprv", "f-land"):
        s.add((f, str(BASE)), 1)
    s = W.sym("govinv0", "par", ["f", "t11"], "government investment by capital type in the years before the base year (US$ mn)",
              "2017 = SAM public investment by function; earlier years back-cast at 5.5% real growth", True)
    for g_ in gov:
        v17 = sum(v for (r, c), v in N.items() if r == "inv-" + g_)
        for y in range(2013, 2018):
            s.add(("f-cap" + g_, str(y)), round(v17 / 1.055 ** (2017 - y), 4))
    s = W.sym("govsergrw", "par", ["c"], "real growth of government services (reference path)", "template default", True)
    for g_ in gov:
        s.add("c-" + g_, 0.055)
    s = W.sym("deprcap", "par", ["f", "t1"], "depreciation rates", "template default", True)
    s.add(("f-capprv", str(BASE)), 0.045)
    for g_ in gov:
        s.add(("f-cap" + g_, str(BASE)), 0.035)
    # ---- population
    grp = {}
    for lo in range(0, 80, 5):
        code = "SP.POP.%02d%02d" % (lo, lo + 4)
        fe, ma = ctx.series(code + ".FE"), ctx.series(code + ".MA")
        grp[lo] = {y: (fe.get(y, 0) + ma.get(y, 0)) / 1000 for y in set(fe) | set(ma)}
    tot = {y: v / 1000 for y, v in ctx.series("SP.POP.TOTL").items()}
    last = max(tot)

    def proj(d, y):
        if y in d:
            return d[y]
        ys = sorted(d)
        g5 = (d[ys[-1]] / d[ys[-6]]) ** 0.2 - 1
        v = d[ys[-1]]
        for yy in range(ys[-1] + 1, y + 1):
            v *= 1 + max(g5 - 0.0004 * (yy - ys[-1]), 0.003)
        return v
    rshare = ctx.rur
    s = W.sym("pop0", "par", ["ac", "t11"], "population ('000) by household, age cohort and total",
              "WDI SP.POP.TOTL and 5-year age groups (2017-%d); projections (red) continue recent growth, slowing 0.04 pp a "
              "year; single-year cohorts = 5-year groups / 5; rural/urban split WDI SP.RUR.TOTL.ZS 2017" % last)
    for y in YEARS:
        g5 = lambda lo: proj(grp[lo], y)
        red = y > last
        T = proj(tot, y)
        s.add(("total", str(y)), round(T, 3), red)
        s.add(("agelab", str(y)), round(sum(g5(lo) for lo in range(15, 65, 5)), 3), red)
        s.add(("ageg1", str(y)), round(g5(5) / 5, 3), red)
        s.add(("agep", str(y)), round(g5(5) * 4 / 5 + g5(10) * 2 / 5, 3), red)
        s.add(("ageplast", str(y)), round(g5(10) / 5, 3), red)
        s.add(("ages", str(y)), round(g5(10) * 3 / 5 + g5(15) * 3 / 5, 3), red)
        s.add(("ageslast", str(y)), round(g5(15) / 5, 3), red)
        s.add(("aget", str(y)), round(g5(15) * 2 / 5 + g5(20) * 2 / 5, 3), red)
        s.add(("agetlast", str(y)), round(g5(20) / 5, 3), red)
        s.add(("agelabent", str(y)), round(g5(15) / 5, 3), red)
        if y == BASE:
            s.add(("h-rur", str(y)), round(T * rshare, 3))
            s.add(("h-urb", str(y)), round(T * (1 - rshare), 3))
    ctx.pop17 = proj(tot, BASE)
    # ---- labour
    lf, _ = ctx.near("SL.TLF.TOTL.IN", BASE, 3)
    uer, _ = ctx.near("SL.UEM.TOTL.ZS", BASE, 3, 5.0)
    wbill = {f: sum(v for (r, c), v in N.items() if r == f and c.startswith("a-")) for f in F_lab}
    rel = {"f-labn": 1.0, "f-labs": 2.5, "f-labt": 5.0}
    persons = {f: wbill[f] / rel[f] for f in F_lab}
    pt = sum(persons.values())
    ue = {"f-labn": max(uer / 100 * 0.8, 0.02), "f-labs": max(uer / 100 * 1.3, 0.03), "f-labt": max(uer / 100 * 1.1, 0.03)}
    emp = {f: lf / 1000 * persons[f] / pt * (1 - ue[f]) for f in F_lab}
    ctx.A("Labour by education", "employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / "
          "secondary / tertiary) and the WDI labour force %.0f thousand; unemployment rates from WDI SL.UEM.TOTL.ZS %.1f%% "
          "scaled 0.8 / 1.3 / 1.1 by type" % (lf / 1000, uer))
    s = W.sym("qfbase0", "par", ["f", "a"], "employment by labour type and activity ('000 workers, 2017)",
              "labour force WDI SL.TLF.TOTL.IN; types from wage bills (assumed relative wages); equal wages within a type", True)
    for f in F_lab:
        wb_ = {a: N.get((f, a), 0) for a in A}
        tw = sum(wb_.values())
        for a, v in wb_.items():
            if v > 0:
                s.add((f, a), round(emp[f] * v / tw, 4))
    s = W.sym("uerat00", "par", ["f"], "unemployment rate by labour type, base year", "WDI SL.UEM.TOTL.ZS scaled (assumption)", True)
    for f, v in ue.items():
        s.add(f, round(v, 4))
    s = W.sym("ueratmin", "par", ["f", "t1"], "minimum unemployment rate", "template default", True)
    for f in F_lab:
        s.add((f, str(BASE)), round(min(0.02, ue[f] * 0.5), 4))
    s = W.sym("wfreselas", "par", ["f", "ac"], "reservation wage elasticities", "template default", True)
    for f in F_lab:
        s.add((f, "uerat"), -0.5)
        s.add((f, "cpi"), 1)
    s = W.sym("qfacgrw0", "par", ["f", "t1"], "growth of labour and land supply",
              "labour = growth of the 15-64 population (WDI/projection); land 1% (assumption)")
    agelab = {int(k[1]): v for k, v in W.syms["pop0"].recs.items() if k[0] == "agelab"}
    for y in range(BASE + 1, 2041):
        gr = agelab[y] / agelab[y - 1] - 1
        for f in F_lab:
            s.add((f, str(y)), round(gr, 5), red=y > last)
        s.add(("f-land", str(y)), 0.01, red=True)
    # ---- elasticities (GTAP)
    sq, pe = BC.gtap_elas(ctx, N)
    s = W.sym("tradelas", "par", ["c", "ac"], "Armington (sigmaq) and CET (sigmat) elasticities",
              "sigmaq: GTAP 11b ESBD (import-weighted); sigmat: 2 (assumption); government services 2", False)
    for c in C:
        k = c[2:]
        base_s = {"edung": "educ", "healthng": "heal"}.get(k, k)
        s.add((c, "sigmat"), 2.0, red=True)
        s.add((c, "sigmaq"), round(sq.get(base_s, 2.0), 3), red=base_s not in sq)
    s = W.sym("prodelasva", "par", ["a"], "elasticity of substitution between factors (value added)",
              "GTAP 11b ESBV (value-added weighted); government activities 0.5")
    for a in A:
        k = {"edung": "educ", "healthng": "heal"}.get(a[2:], a[2:])
        s.add(a, round(max(pe.get(k, 0.5), 0.1), 3), red=k not in pe)
    s = W.sym("prodelasva2", "par", ["f", "a"], "elasticity of substitution among labour types", "template default", True)
    for a in A:
        s.add(("f-lab", a), 3.1)
    # ---- LES
    food = {"cere", "vegf", "ocrp", "lvst", "fish", "food"}
    grpmap = lambda k: ("food" if k in food else "hlthedu" if k in ("edung", "healthng") else "housing" if k in ("real", "elec", "watr")
                        else "durables" if k in ("mach", "metl", "wood") else "other")
    s = W.sym("leselas1", "par", ["c", "h"], "LES expenditure elasticities by commodity and household",
              ctx.les_src, ctx.survey is None)
    cde = BC.cde_income_elasticities(ctx, N)
    for c in C:
        k = c[2:]
        if k in gov:
            continue
        if not any(r == c and cc in ("h-rur", "h-urb") for (r, cc) in N):
            continue
        for h, area in (("h-rur", "rural"), ("h-urb", "urban")):
            if ctx.survey is not None:
                les = ctx.survey["les"]
                v = float(les[(les.area == area) & (les.group == grpmap(k))].elasticity.iloc[0])
            else:
                v = cde.get({"edung": "educ", "healthng": "heal"}.get(k, k), 1.0)
                v = v * (1.05 if area == "rural" and grpmap(k) != "food" else 1.0)
            s.add((c, h), round(min(max(v, 0.1), 3.0), 4))
    s = W.sym("frisch", "par", ["h"], "Frisch parameter (LES)", ctx.frisch_src, ctx.survey is None)
    for h, v in ctx.frisch.items():
        s.add(h, round(v, 3))
    s = W.sym("savelas", "par", ["h"], "savings elasticity", "template default", True)
    s.add("h-rur", 0.001)
    s.add("h-urb", 0.001)
    s = W.sym("savtaxadj", "par", ["ac", "h"], "savings / tax adjustment switches", "template default", True)
    for x in ("mps", "tins"):
        for h in ("h-rur", "h-urb"):
            s.add((x, h), 1)
    # ---- poverty
    s = W.sym("povmodule", "par", ["ac"], "poverty module settings", "template default", True)
    s.add("approach", 2)
    s.add("welfareindex", 1)
    s = W.sym("povdata", "par", ["h", "ac"], "poverty headcount and Gini by household group", ctx.pov_src, ctx.pov_red)
    for h, d in ctx.pov.items():
        s.add((h, "p0"), round(d["p0"], 4))
        s.add((h, "gini"), round(d["gini"], 4))
        s.add((h, "group"), 1 if h == "h-rur" else 2)
        s.add((h, "numobs"), int(d.get("obs", 1000)))
    # household survey records for reppov.gms (empty: lognormal approach); the symbol must exist in the GDX
    W.sym("hhdsurvey", "par", ["ac", "ac"], "household survey records for the poverty module (none: lognormal approach)",
          "empty (model defaults)")
    # ---- finance, misc
    s = W.sym("debt00", "par", ["ac", "ac"], "initial debt stocks (switches)", "template default", True)
    for k in (("row", "gov"), ("row", "ngov"), ("ngov", "gov")):
        s.add(k, 1)
    s = W.sym("fintrat0", "par", ["ac", "t1"], "interest rate on foreign government debt", "template default (concessional 1.5%)", True)
    for y in range(BASE, 2041):
        s.add(("gov", str(y)), 0.015)
    s = W.sym("gintrat0", "par", ["ac", "t1"], "interest rate on domestic debt", "assumption 10%", True)
    for y in range(BASE, 2041):
        s.add(("ngov", str(y)), 0.10)
    s = W.sym("shrndfgms0", "par", ["t1"], "share of domestic financing from money creation", "template default", True)
    s.add(str(BASE), 0.01)
    gdp = ctx.gdp
    s = W.sym("miscdata", "par", ["ac"], "miscellaneous data", "GDP per capita from the SAM (US$) and WDI population; SAM in US$")
    for k, v, red in (("tfplagtrd", 10, True), ("shrdkgov", 0.25, True), ("prodelasva", 0.7, True), ("prodelasva2", 0.8, True),
                      ("grwexpeclag", 2, True), ("gdppcdol", round(gdp * 1e6 / (ctx.pop17 * 1000), 2), False),
                      ("exr00dol", 1, False), ("netprfrat", 0.1, True)):
        s.add(k, v, red)
    s = W.sym("scaling0", "par", ["ac"], "scaling of SAM values and labour quantities", "model setting (SAM total near 10^4)")
    s.add("sam", 10.0 ** (3 - math.floor(math.log10(gdp))))
    s.add("qlab", 0.1 if lf / 1000 > 2000 else 1.0)
    for nm, dims, d in (("govspndgrw0", ["ac", "t1"], "growth of government spending items"), ("govspndgdp0", ["ac", "t1"], "GDP shares of government spending"),
                        ("govspndabs0", ["ac", "t1"], "absorption shares of government spending"), ("govrecgrw0", ["ac", "t1"], "growth of government receipts"),
                        ("govrecgdp0", ["ac", "t1"], "GDP shares of government receipts"), ("govrecabs0", ["ac", "t1"], "absorption shares of government receipts"),
                        ("taxrate0", ["ac", "ac", "t1"], "tax rates"), ("pwegrw", ["c", "t1"], "world export price growth"),
                        ("pwmgrw", ["c", "t1"], "world import price growth"), ("qegrw", ["c", "t1"], "export demand growth"),
                        ("DRF0", ["t1"], "change in foreign reserves"), ("fdebtrelief0", ["ac", "t1"], "foreign debt relief"),
                        ("labpartrat0", ["t1"], "labour force participation rate"), ("leselas2", ["c", "h", "ac"], "LES elasticities (alternative)"),
                        ("mpcapgov0", ["t1"], "marginal product of government capital"), ("ngovpayabs0", ["ac", "t1"], "non-government payments (absorption shares)"),
                        ("ngovpaygdp0", ["ac", "t1"], "non-government payments (GDP shares)"), ("ngovpaygrw0", ["ac", "ac", "ac", "t1"], "non-government payment growth"),
                        ("govcapstk00", ["f"], "government capital stocks"), ("shrdkgov0", ["f", "t1"], "share of government in investment"),
                        ("shrhome", ["c", "h", "ac"], "home consumption shares"), ("hhsurvey", ["ac", "ac"], "household survey records (none: lognormal approach)"),
                        ("debtgrw", ["ac", "ac", "t1"], "growth of debt stocks")):
        W.sym(nm, "par", dims, d, "empty (model defaults)")
    return W, ac


def build_sdg(ctx, ac):
    W = WW.WB("sdg", "%s 2017" % ctx.name)
    edu = OrderedDict([("c-edupg", "primary"), ("c-edusg", "secondary"), ("c-edutg", "tertiary")])

    def sset(name, items, desc, dom="ac", src="SDGSIM SDG module"):
        s = W.sym(name, "set", [dom], desc, src)
        for x in items:
            s.add(x)
        return s
    sset("sdg", ["p0", "u5mr", "matmr", "watar", "sanar"], "SDG indicators in the model")
    sset("p0", ["p0"], "poverty headcount", "sdg")
    sset("u5mr", ["u5mr"], "under-five mortality rate", "sdg")
    sset("matmr", ["matmr"], "maternal mortality ratio", "sdg")
    sset("watar", ["watar"], "access to basic drinking water", "sdg")
    sset("sanar", ["sanar"], "access to basic sanitation", "sdg")
    sset("cedu", list(edu), "education cycles", "c")
    sset("cedup1", ["c-edupg"], "primary cycle", "c")
    sset("cedus", ["c-edusg"], "secondary cycle", "c")
    sset("cedut", ["c-edutg"], "tertiary cycle", "c")
    sset("grd", ["grd1", "grd2", "grd3", "grd4", "grd5", "grd6"], "grades within a cycle")
    s = W.sym("sdgkeyindic", "par", ["ac", "ac"], "SDG indicators: 1990, base year (2017) and goal",
              "WDI (UN IGME U5MR, WHO MMR, JMP water and sanitation), nearest year to 2017; goals illustrative (2030)")
    for k, code in (("u5mr", "SH.DYN.MORT"), ("matmr", "SH.STA.MMRT"), ("watar", "SH.H2O.BASW.ZS"), ("sanar", "SH.STA.BASS.ZS")):
        v, y = ctx.near(code, BASE, 6)
        v90, _ = ctx.near(code, 1990, 5)
        if v is None:
            v = {"u5mr": 80.0, "matmr": 400.0, "watar": 60.0, "sanar": 30.0}[k]
            ctx.A("SDG data", "%s base value missing in WDI: %.0f assumed" % (k, v))
        v = min(v, 99.0) if k in ("watar", "sanar") else v
        s.add((k, "baseyr"), round(v, 2))
        if v90:
            s.add((k, "1990"), round(v90, 2))
        goal = round(v * 0.5, 1) if k in ("u5mr", "matmr") else round(v + 0.5 * (100 - v), 1)
        s.add((k, "goal"), goal, red=True)
        ctx.notes.append("SDG %s: base %.1f (%s), goal %.1f (illustrative)" % (k, v, y, goal))
    p0 = ctx.p0_nat
    s.add(("p0", "baseyr"), round(100 * p0, 1))
    s.add(("p0", "goal"), round(50 * p0, 1), red=True)
    s = W.sym("ext_sdg0", "par", ["sdg"], "extreme (best attainable) values for mortality indicators", "template default", True)
    s.add("u5mr", 2.5)
    s.add("matmr", 3)
    s = W.sym("trgyrsdg", "set", ["ac", "ac", "t1"], "target years for the calibration of the logistic functions", "template", True)
    for k in ("u5mr", "matmr", "watar", "sanar"):
        s.add((k, "dummy", "2030"))
    for b, c in (("neting1", "c-edupg"), ("prom", "c-edupg"), ("prom", "c-edusg"), ("prom", "c-edutg"), ("grdcont", "c-edusg"), ("grdcont", "c-edutg")):
        s.add((b, c, "2030"))
    el = {"u5mr": {"c-healthg": -0.5, "f-capinftrns": -0.048, "qhpc": -0.2, "watar": -0.097, "sanar": -0.097},
          "matmr": {"c-healthg": -0.5, "f-capinftrns": -0.048, "qhpc": -0.2, "watar": -0.086, "sanar": -0.086},
          "watar": {"c-infwat": 0.7, "f-capinftrns": 0.1, "qhpc": 0.2},
          "sanar": {"c-infwat": 0.7, "f-capinftrns": 0.1, "qhpc": 0.2}}
    eel = {"edu-qual": 1, "f-capinftrns": 0.1, "qhpc": 0.5, "u5mr": 0.1}
    s = W.sym("sdgelas", "par", ["ac", "ac", "ac"], "elasticities of the SDG and education indicators with respect to their determinants",
              "MAMS literature defaults (template) - ASSUMPTION: replace with country estimates", True)
    for k, d in el.items():
        for dd, v in d.items():
            s.add((k, "dummy", dd), v)
    for b, c, wp in (("neting1", "c-edupg", 0.001), ("prom", "c-edupg", 0.001), ("prom", "c-edusg", 0.2), ("prom", "c-edutg", 0.2),
                     ("grdcont", "c-edusg", 0.2), ("grdcont", "c-edutg", 0.2)):
        for dd, v in eel.items():
            s.add((b, c, dd), v)
        s.add((b, c, "wage-prem"), wp)
    # education
    durp, _ = ctx.near("SE.PRM.DURS", BASE, 6, 6.0)
    durs, _ = ctx.near("SE.SEC.DURS", BASE, 6, 6.0)
    durp, durs = int(round(min(max(durp, 4), 6))), int(round(min(max(durs, 4), 6)))
    s = W.sym("qenr00", "par", ["c"], "number enrolled by cycle in the base year ('000)", "WDI enrolment (nearest year to 2017)")
    pop = ctx.pop17
    dflt = {"c-edupg": pop * 0.17, "c-edusg": pop * 0.08, "c-edutg": pop * 0.008}
    for c, code in (("c-edupg", "SE.PRM.ENRL"), ("c-edusg", "SE.SEC.ENRL"), ("c-edutg", "SE.TER.ENRL")):
        v, y = ctx.near(code, BASE, 6)
        if v:
            s.add(c, round(v / 1000, 3), red=(y != BASE))
        else:
            s.add(c, round(dflt[c], 3), red=True)
            ctx.A("Education", "%s enrolment missing in WDI: %.0f thousand assumed" % (c, dflt[c]))
    s = W.sym("yrcyc", "par", ["c"], "years in each school cycle", "WDI SE.PRM.DURS / SE.SEC.DURS; tertiary 4 (assumption)")
    s.add("c-edupg", durp)
    s.add("c-edusg", durs)
    s.add("c-edutg", 4, red=True)
    s = W.sym("shrenr00", "par", ["c", "ac"], "base-year share of enrolment by grade", "geometric decline by grade (assumption)", True)
    for c, n, dec in (("c-edupg", durp, 0.92), ("c-edusg", durs, 0.88), ("c-edutg", 4, 0.85)):
        w = [dec ** i for i in range(n)]
        for i in range(n):
            s.add((c, "grd%d" % (i + 1)), round(w[i] / sum(w), 4))
    rep_p = (ctx.near("SE.PRM.REPT.ZS", BASE, 8, 8.0)[0]) / 100
    rep_s = (ctx.near("SE.SEC.REPT.ZS", BASE, 8, 5.0)[0]) / 100
    trans = min((ctx.near("SE.SEC.PROG.ZS", BASE, 8, 75.0)[0]) / 100, 0.95)
    s = W.sym("shredu0", "par", ["ac", "c", "t11"], "student behaviour rates in the base year (entry, promotion, repetition, dropout, continuation)",
              "WDI: repetition primary %.3f, secondary %.3f, transition primary->secondary %.3f; other rates assumed (red)"
              % (rep_p, rep_s, trans))
    y = str(BASE)
    s.add(("neting1", "c-edupg", y), 0.90, red=True)
    s.add(("rep", "c-edupg", y), round(min(rep_p, 0.25), 4))
    s.add(("rep", "c-edusg", y), round(min(rep_s, 0.2), 4))
    s.add(("rep", "c-edutg", y), 0.03, red=True)
    s.add(("dropout", "c-edupg", y), 0.06, red=True)
    s.add(("dropout", "c-edusg", y), 0.08, red=True)
    s.add(("dropout", "c-edutg", y), 0.10, red=True)
    for c in edu:
        r = {k[0]: v for k, v in s.recs.items() if k[1] == c and k[0] in ("rep", "dropout")}
        s.add(("prom", c, y), round(1 - r["rep"] - r["dropout"], 4))
    s.add(("grdcont", "c-edusg", y), round(trans, 4))
    s.add(("grdcont", "c-edutg", y), 0.30, red=True)
    s.add(("grdexit", "c-edusg", y), round(1 - trans, 4))
    s.add(("grdexit", "c-edutg", y), 0.70, red=True)
    s = W.sym("mchdc", "set", ["ac", "ac"], "government service -> private complement (household demand)", "SDGSIM convention")
    s.add(("c-healthg", "c-healthng"))
    for c in edu:
        s.add((c, c))
    s = W.sym("mflabc", "set", ["f", "c"], "labour type -> highest education cycle completed", "SDGSIM convention")
    s.add(("f-labn", "c-edupg"))
    s.add(("f-labs", "c-edusg"))
    s.add(("f-labt", "c-edutg"))
    s = W.sym("mwageprem", "set", ["c", "f", "f"], "wage premium relevant for the decision to continue", "SDGSIM convention")
    s.add(("c-edupg", "f-labs", "f-labn"))
    s.add(("c-edusg", "f-labs", "f-labn"))
    s.add(("c-edutg", "f-labt", "f-labs"))
    s = W.sym("mcedugrdlabent", "set", ["c", "ac"], "grade after which students leaving the cycle join the labour force", "assumption", True)
    s.add(("c-edusg", "grd%d" % min(3, durs)))
    s = W.sym("shrlabent0", "par", ["c", "t1"], "labour-force entry share of those leaving a cycle", "template default", True)
    s.add(("c-edusg", y), 0.9)
    s.add(("c-edutg", y), 0.985)
    s = W.sym("deprlab", "par", ["f", "t1"], "attrition of the labour force (retirement, mortality)", "template default", True)
    for f, v in (("f-labn", 0.03), ("f-labs", 0.025), ("f-labt", 0.02)):
        s.add((f, y), v)
    s = W.sym("sdgscen", "par", ["ac", "ac", "ac"], "determinant values at which the goal would be reached (logistic calibration)",
              "template default (MAMS) - ASSUMPTION", True)
    for k in ("u5mr", "matmr"):
        for dd, v in (("c-healthg", 2.4 if k == "u5mr" else 4.8), ("f-capinftrns", 1.886), ("qhpc", 2), ("watar", 2.561), ("sanar", 4.5)):
            s.add((k, "dummy", dd), v)
    for k in ("watar", "sanar"):
        for dd, v in (("c-infwat", 4), ("f-capinftrns", 1.886), ("qhpc", 4.15)):
            s.add((k, "dummy", dd), v)
    for (k, col), v in W.syms["sdgkeyindic"].recs.items():
        if col == "goal" and k != "p0":
            s.add((k, "dummy", "goal"), v)
    sh = W.syms["shredu0"].recs
    for (b, c), gv in ((("neting1", "c-edupg"), 0.99), (("prom", "c-edupg"), 0.95), (("prom", "c-edusg"), 0.94),
                       (("prom", "c-edutg"), 0.92), (("grdcont", "c-edusg"), 0.96), (("grdcont", "c-edutg"), 0.60)):
        bv = sh.get((b, c, str(BASE)), 0.5)
        gv = min(max(gv, bv + 0.5 * (1 - bv)), 0.995)        # goal above the base value
        s.add((b, c, "goal"), round(gv, 3))
    for b, c in (("neting1", "c-edupg"), ("prom", "c-edupg"), ("prom", "c-edusg"), ("prom", "c-edutg"), ("grdcont", "c-edusg"), ("grdcont", "c-edutg")):
        for dd, v in (("edu-qual", 3.25), ("f-capinftrns", 2.5), ("qhpc", 2.5), ("u5mr", 0.75), ("wage-prem", 1.1)):
            s.add((b, c, dd), v)
    for nm, dims, d in (("qenrnewoth0", ["c", "ac", "t1"], "other new entrants (e.g. adults) by grade"),
                        ("shrlabent20", ["f", "t1"], "labour-force participation of those leaving school"),
                        ("eduqualgrw", ["c", "t1"], "growth of education quality"), ("fpelas00", ["ac", "f", "a"], "productivity elasticities"),
                        ("sdgshr", ["ac", "ac", "ac"], "shares in composite determinants")):
        W.sym(nm, "par", dims, d, "empty (model defaults)")
    labels = set()
    for s in W.syms.values():
        for k in s.recs:
            for x in k:
                labels.add(x)
    return W, labels

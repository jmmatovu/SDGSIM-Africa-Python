"""
Writes the Sierra Leone SDGSIM input workbooks (prefix 'sln', base year 2017):

    python src\\build_sln_workbooks.py

  datasets\\SierraLeone2017\\sln-general-data.xlsx   general data (SAM in SDGSIM/MAMS format, sets, parameters)
  datasets\\SierraLeone2017\\sln-sdg-data.xlsx       SDG module data (education, U5MR, MMR, water, sanitation)
  datasets\\SierraLeone2017\\sln-general-data2.inc / sln-sdg-data2.inc / sln-sdg-data.inc
  datasets\\SierraLeone2017\\sln-build-log.txt

Sources: SAM 2017 (restructured by build_sln_dataset.py), MDA budget 2016-2025, SLIHS 2018 (LES, population,
poverty), WDI / UIS / WHO / DHS / JMP / ILOSTAT downloads (data\\online).  Values that are assumptions or template
defaults are written in RED and listed on the 'Sources' sheet.
"""
import os
import re
import shutil
import sys
from collections import OrderedDict, defaultdict

import openpyxl
import pandas as pd
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_sln_dataset as B  # noqa: E402

ROOT = B.ROOT
OUT = B.OUT
ONL = B.DATA
SURV = B.DATA
RED = Font(color="FFC00000", bold=False)
YEARS = list(range(B.BASE, 2051))
T11 = list(range(1991, 2051))


# ----------------------------------------------------------------------------- data access
def online(sheet):
    p = os.path.join(ONL, "SL-%s.csv" % sheet)
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()


def series(df, code, dim=None):
    s = df[df.indicator_code == code]
    if dim is not None and "dimension" in s:
        s = s[s.dimension.astype(str) == dim]
    return {int(r.year): float(r.value) for r in s.itertuples() if pd.notna(r.value)}


def near(ser, year, maxgap=3):
    """value for year, else the closest year within maxgap (returns value, year)"""
    if not ser:
        return None, None
    best = min(ser, key=lambda y: (abs(y - year), -y))
    if abs(best - year) <= maxgap:
        return ser[best], best
    return None, None


# ----------------------------------------------------------------------------- workbook writer (app layout)
class WB:
    def __init__(self, title):
        self.title = title
        self.syms = OrderedDict()

    def sym(self, name, typ, dims, desc, src, assumed=False):
        s = B.Sym(name, typ, dims, desc, src, assumed)
        self.syms[name] = s
        return s

    def write(self, path):
        wb = openpyxl.Workbook()
        con = wb.active
        con.title = "Contents"
        ix = wb.create_sheet("Index")
        so = wb.create_sheet("Sources")
        st = wb.create_sheet("Sets")
        ix.append(["", "", "", "rdim", "cdim", "values"])
        st["A1"] = "One-dimensional sets (one per column, elements from row 6)"
        st["A2"], st["A3"], st["A4"] = "set", "description", "domain"
        col = 1
        con["B1"] = "SDGSIM input data - Sierra Leone 2017 (%s)" % os.path.basename(path)
        con["B1"].font = Font(size=15, bold=True, color="FF1F3864")
        con["B2"] = ("Edit the data sheets, save, then use SDGSIM Studio > Data > Compile Excel data.  Values in RED are "
                     "ASSUMPTIONS / placeholders (template or illustrative values) to be replaced with Sierra Leone data.")
        con["B2"].font = Font(italic=True, color="FFC00000")
        con.append([])
        con.append(["", "#", "Symbol", "Type", "Dim", "Description", "Records", "Source / status", "Sheet"])
        for c in con[4]:
            c.font = Font(bold=True, color="FFFFFFFF")
            c.fill = PatternFill("solid", fgColor="FF1F3864")
        so.append(["Symbol", "Description", "Source", "Status"])
        for c in so[1]:
            c.font = Font(bold=True, color="FFFFFFFF")
            c.fill = PatternFill("solid", fgColor="FF1F3864")
        used = {"Contents", "Index", "Sources", "Sets"}
        for i, (nm, s) in enumerate(self.syms.items(), 1):
            d = len(s.dims)
            status = "ASSUMPTION - replace" if s.assumed else ("partly assumed (red cells)" if s.red else "data")
            if s.typ == "set" and d == 1:
                col += 1
                L = get_column_letter(col)
                st.cell(2, col, nm).font = Font(bold=True)
                st.cell(3, col, s.desc)
                st.cell(4, col, ",".join(s.dims))
                for j, k in enumerate(s.recs, 6):
                    c = st.cell(j, col, str(k[0]))
                    c.number_format = "@"
                    if s.assumed or k in s.red:
                        c.font = RED
                ix.append(["set", nm, "Sets!%s6:%s%d" % (L, L, 6 + len(s.recs) + 100), 1, 0, "NoData"])
                sheet = "Sets!" + L
            else:
                sh = nm[:31]
                while sh in used:
                    sh = sh[:29] + "_" + str(len(used))
                used.add(sh)
                ws = wb.create_sheet(sh)
                ws["A1"] = "%s(%s)" % (nm, ",".join(s.dims)) if d else nm
                ws["A1"].font = Font(bold=True, size=13, color="FF1F3864")
                ws["A2"] = s.desc
                ws["A3"] = "Source: " + s.src + ("   (RED = assumption / placeholder)" if (s.assumed or s.red) else "")
                ws["A3"].font = Font(size=8, color="FFC00000" if (s.assumed or s.red) else "FF595959")
                if s.typ == "set":
                    for j in range(d):
                        ws.cell(5, j + 1, s.dims[j]).font = Font(bold=True)
                    for r, k in enumerate(s.recs, 6):
                        for j in range(d):
                            c = ws.cell(r, j + 1, str(k[j]))
                            c.number_format = "@"
                            if s.assumed or k in s.red:
                                c.font = RED
                    ix.append(["set", nm, "%s!A6" % sh, d, 0, "NoData"])
                elif d == 0:
                    v = s.recs.get((), None)
                    c = ws.cell(5, 1, v)
                    if s.assumed:
                        c.font = RED
                    ix.append(["par", nm, "%s!A5" % sh, 0, 0])
                elif d == 1:
                    ws.cell(4, 1, s.dims[0]).font = Font(bold=True)
                    ws.cell(4, 2, "value").font = Font(bold=True)
                    for r, (k, v) in enumerate(s.recs.items(), 5):
                        c0 = ws.cell(r, 1, str(k[0]))
                        c0.number_format = "@"
                        c = ws.cell(r, 2, v)
                        if s.assumed or k in s.red:
                            c.font = RED
                    ix.append(["par", nm, "%s!A5" % sh, 1, 0])
                else:
                    rows, cols = OrderedDict(), OrderedDict()
                    for k in s.recs:
                        rows.setdefault(k[:-1], len(rows))
                        cols.setdefault(k[-1], len(cols))
                    if d == 2 and s.dims[0] == s.dims[1]:
                        # square matrix (e.g. the SAM): same accounts, same order in rows and columns
                        order = [r[0] for r in rows] + [c for c in cols if (c,) not in rows]
                        rows = OrderedDict(((a,), i) for i, a in enumerate(order))
                        cols = OrderedDict((a, i) for i, a in enumerate(order))
                    for j in range(d - 1):
                        ws.cell(5, j + 1, s.dims[j]).font = Font(bold=True)
                    for cl, ci in cols.items():
                        c = ws.cell(5, d + ci, str(cl))
                        c.number_format = "@"
                        c.font = Font(bold=True)
                    for rk, ri in rows.items():
                        for j in range(d - 1):
                            c = ws.cell(6 + ri, j + 1, str(rk[j]))
                            c.number_format = "@"
                    for k, v in s.recs.items():
                        c = ws.cell(6 + rows[k[:-1]], d + cols[k[-1]], v)
                        if s.assumed or k in s.red:
                            c.font = RED
                    ix.append(["par", nm, "%s!A5" % sh, d - 1, 1])
                sheet = sh
            con.append(["", i, nm, s.typ, d, s.desc, len(s.recs), status, sheet])
            if s.assumed or s.red:
                con.cell(con.max_row, 8).font = RED
            so.append([nm, s.desc, s.src, status])
            if s.assumed or s.red:
                so.cell(so.max_row, 4).font = RED
        for ws, widths in ((con, [2, 5, 18, 8, 5, 60, 9, 26, 14]), (so, [18, 60, 70, 26])):
            for j, w in enumerate(widths, 1):
                ws.column_dimensions[get_column_letter(j)].width = w
        ix.column_dimensions["C"].width = 22
        wb.save(path)
        B.log("written %s (%d symbols)" % (path, len(self.syms)))


# ----------------------------------------------------------------------------- general data
def build_general(N, priv):
    W = WB("general")
    acc = sorted({r for r, c in N} | {c for r, c in N})
    gov = ["ogov", "inftrns", "infwat", "infagr", "infenr", "edupg", "edusg", "edutg", "healthg"]
    A = ["a-" + s for s in priv] + ["a-edung", "a-healthng"] + ["a-" + g for g in gov]
    C = ["c-" + a[2:] for a in A]
    agr = [s for s in priv if s in ("maiz rice ocer cass ipot spot mato oils bean vege frui expc catt "
                                    "poul oliv fore fish").split()]
    ind = [s for s in priv if s in "mine meat prfi prgr feed prfd bvtb text wood fuel chem mach furn oman util cons".split()]
    man = [s for s in ind if s not in ("mine", "util", "cons")]
    sern = [s for s in priv if s not in agr and s not in ind] + ["edung", "healthng"]
    F_lab = ["f-labn", "f-labs", "f-labt"]
    F_gcap = ["f-cap" + g for g in gov]
    F = F_lab + ["f-lab", "f-capprv"] + F_gcap + ["f-land"]
    INV = ["inv-prv"] + ["inv-" + g for g in gov]
    # population cohorts and other model labels (must be elements of ac)
    extra = ["total", "ngov", "hhd", "ageg1", "agelabent", "agelab", "agep", "ages", "aget", "ageplast", "ageslast", "agetlast",
             "trngovgov", "subcomz", "trrowgov", "trgovrow", "trgovngov", "ndfgov", "nffgov", "trngovrow", "trfacrow", "nffngov",
             "fdiz", "dkngov", "mps", "tins", "uerat", "cpi", "approach", "welfareindex", "p0", "gini", "group", "numobs",
             "tfplagtrd", "shrdkgov", "prodelasva", "prodelasva2", "grwexpeclag", "gdppcdol", "exr00dol", "netprfrat", "sam", "qlab",
             "sigmat", "sigmaq", "marg-m", "marg-e", "gov", "row",
             # SDG module labels
             "prmngr", "u5mr", "matmr", "watar", "sanar", "dummy", "qhpc", "edu-qual", "wage-prem", "goal", "baseyr", "1990",
             "neting1", "prom", "grdcont", "rep", "dropout", "grdexit", "grd1", "grd2", "grd3", "grd4", "grd5", "grd6"]
    ac = list(OrderedDict.fromkeys(A + C + F + ["h-rur", "h-urb", "gov", "row", "tax-com", "tax-imp", "tax-dir", "marg-d",
                                                "cap-ngov", "cap-gov", "cap-row"] + INV + ["dstk"] + extra))
    missing = [a for a in acc if a not in ac]
    ac += missing
    # model labels of the SDGSIM global set (from the template), excluding the template's own SAM accounts
    _, tac = B.gdx_read(B.TPL_GEN, "ac")
    _, tsam = B.gdx_read(B.TPL_GEN, "sam")
    tsamacc = {r[0] for r in tsam} | {r[1] for r in tsam}
    for r in tac:
        x = r[0]
        if x not in tsamacc and not x.startswith(("a-", "c-", "f-lab-", "f-cap", "inv-")) and x not in ac:
            ac.append(x)
    # ---- time sets (as the SDGSIM template: base 2017)
    s = W.sym("t11", "set", ["t11"], "all years (incl. years before the simulation period)", "model template")
    for y in T11:
        s.add(str(y))
    s = W.sym("t1", "set", ["t11"], "all potential years for model simulations", "model template")
    for y in YEARS:
        s.add(str(y))
    s = W.sym("t2", "set", ["t1"], "auxiliary time set identical to t as defined initially", "model template")
    for y in range(B.BASE, 2041):
        s.add(str(y))
    s = W.sym("tminrep", "set", ["t1"], "first year in standard reports", "set to 2022 (assumption)", True)
    s.add("2022")
    s = W.sym("tmaxrep", "set", ["t1"], "last year in standard reports", "set to 2030 (assumption)", True)
    s.add("2030")
    s = W.sym("tpovdata", "set", ["t1"], "year of the poverty data", "SLIHS 2018")
    s.add("2018")
    # ---- account sets
    s = W.sym("ac", "set", ["*"], "global set: SAM accounts and model labels", "SAM 2017 restructured + SDGSIM labels")
    for a in ac:
        s.add(a)

    def sset(name, items, desc, dom="ac", src="SAM 2017 restructured"):
        s = W.sym(name, "set", [dom], desc, src)
        for x in items:
            s.add(x)
        return s
    sset("a", A, "activities")
    sset("aprv", ["a-" + x for x in priv] + ["a-edung", "a-healthng"], "private activities")
    sset("aagr", ["a-" + x for x in agr], "agricultural activities (report set)", "a")
    sset("aind", ["a-" + x for x in ind], "industrial activities (report set)", "a")
    sset("aindmin", ["a-mine"], "mining (report set)", "a")
    sset("aindman", ["a-" + x for x in man], "manufacturing (report set)", "a")
    sset("asernongov", ["a-" + x for x in sern], "non-government services (report set)", "a")
    sset("c", C, "commodities")
    sset("cagr", ["c-" + x for x in agr], "agricultural commodities (report set)", "c")
    sset("cind", ["c-" + x for x in ind], "industrial commodities (report set)", "c")
    sset("cindmin", ["c-mine"], "mining commodities (report set)", "c")
    sset("cindman", ["c-" + x for x in man], "manufactured commodities (report set)", "c")
    sset("csernongov", ["c-" + x for x in sern], "non-government services (report set)", "c")
    sset("f", F, "factors")
    sset("flab", F_lab + ["f-lab"], "labour (by highest education cycle completed) and the labour aggregate", "f")
    sset("fcap", ["f-capprv"] + F_gcap, "capital", "f")
    sset("fcapgov", F_gcap, "government capital", "f")
    sset("fcapgovinf2", F_gcap, "government capital (infrastructure-type treatment)", "f")
    sset("ins", ["h-rur", "h-urb", "gov", "row"], "institutions")
    sset("h", ["h-rur", "h-urb"], "households (SLIHS 2018 rural / urban)", "ins")
    sset("hrur", ["h-rur"], "rural households", "h")
    sset("insgov", ["gov"], "government", "ins")
    sset("insngov", ["ngov"], "non-government (aggregate)", "ac")
    sset("insrow", ["row"], "rest of the world", "ins")
    sset("tacd", ["marg-d"], "domestic trade and transport margins")
    sset("tax", ["tax-com", "tax-imp", "tax-dir"], "tax accounts")
    sset("taximp", ["tax-imp"], "import tariffs", "tax")
    sset("taxcom", ["tax-com"], "sales tax / GST on commodities", "tax")
    sset("capins", ["cap-ngov", "cap-gov", "cap-row"], "capital accounts of institutions")
    # sets the model expects even when empty in this dataset
    for nm, dom, d in (("ced", "c", "commodities with export demand elasticity"), ("cencet", "c", "commodities not in CET"),
                       ("ghg", "ac", "greenhouse gases"), ("insngo", "ins", "non-government organisations"),
                       ("intdomrow", "ac", "interest payments"), ("tace", "ac", "export margins"), ("tacm", "ac", "import margins"),
                       ("taxexp", "tax", "export taxes"), ("taxva", "tax", "value-added taxes on factors"),
                       ("taxact", "tax", "activity taxes"), ("taxvac", "tax", "VAT on commodities"), ("subcom", "ac", "commodity subsidies"),
                       ("capfin", "ac", "financial capital accounts"), ("fcapgovinf", "f", "government infrastructure capital (special)")):
        sset(nm, [], d + " (none in this dataset)", dom)
    sset("hpovcpi", ["h-rur"], "household whose CPI determines changes in the poverty line", "h")
    W.sym("mhpov", "set", ["ac", "ac"], "household aggregation for poverty reports (none)", "-")
    sset("inv", INV, "investment by capital type")
    sset("dstk", ["dstk"], "stock change")
    # ---- mappings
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
    scale = 1.0
    s = W.sym("sam", "par", ["ac", "ac"], "Social accounting matrix 2017 in SDGSIM format (million old Leones)",
              "SL SAM 2017 (2017 SUT) restructured: government services by function and level (MDA budget), labour by "
              "education, enterprise account removed, capital account by institution and investment type")
    rows = OrderedDict((a, 0) for a in ac if any(r == a for r, c in N))
    for r in [x for x in ac if any(k[0] == x for k in N)]:
        for c in [x for x in ac if (r, x) in N]:
            s.add((r, c), round(N[(r, c)] * scale, 6))
    # government purchases of the private commodities are none; flows are listed by the builder
    for k in list(s.recs):
        if k[0] in B.ASSUMED_CELLS or k[1] in B.ASSUMED_CELLS:
            s.red.add(k)
    # ---- growth, closures, rules
    pm = online("Poverty-Macro")
    g = series(pm, "NY.GDP.MKTP.KD.ZG")
    s = W.sym("gdpgrw", "par", ["t1"], "real GDP growth at factor cost (%/100)", "WDI NY.GDP.MKTP.KD.ZG 2018-2024; later years assumption 4.5%")
    for y in range(B.BASE + 1, 2041):
        if y in g:
            s.add(str(y), round(g[y] / 100, 5))
        else:
            s.add(str(y), 0.045, red=True)
    s = W.sym("tfp010", "par", ["a", "t1"], "TFP index in the base year", "model convention")
    for a in A:
        s.add((a, str(B.BASE)), 1)
    s = W.sym("tfpelastrd0", "par", ["a", "t1"], "elasticity of TFP with respect to trade", "template default", True)
    for a in A:
        s.add((a, str(B.BASE)), 0.001)
    s = W.sym("mtfp0", "par", ["a", "f"], "TFP depends on public capital (value = relative strength)",
              "SDGSIM convention: other government, transport and energy capital raise TFP in all private activities; "
              "agricultural public capital (irrigation, research, extension, fisheries) in agriculture only (assumption)")
    for a in ["a-" + x for x in priv] + ["a-edung", "a-healthng"]:
        s.add((a, "f-capogov"), 1)
        s.add((a, "f-capinftrns"), 1)
        s.add((a, "f-capinfenr"), 1, red=True)
        if a[2:] in agr:
            s.add((a, "f-capinfagr"), 1, red=True)
    for nm, v, d in (("govclos0", 1, "government closure (1 = domestic taxes scaled)"), ("siclos0", 5, "savings-investment closure"),
                     ("rowclos0", 1, "rest-of-world closure (flexible exchange rate)")):
        s = W.sym(nm, "par", ["t1"], d, "template default", True)
        s.add(str(B.BASE), v)
    s = W.sym("govspndrule0", "par", ["ac", "t1"], "government spending rules (2 = share of GDP)", "template default", True)
    for g_ in gov:
        s.add(("c-" + g_, str(B.BASE)), 2)
        s.add(("f-cap" + g_, str(B.BASE)), 2)
    for x in ("trngovgov", "subcomz", "trrowgov"):
        s.add((x, str(B.BASE)), 2)
    s = W.sym("govrecrule0", "par", ["ac", "t1"], "government receipt rules (2 = share of GDP)", "template default", True)
    for x, v in (("tax-com", 2), ("tax-imp", 2), ("tax-dir", 2), ("trgovrow", 2), ("trgovngov", 1), ("ndfgov", 2), ("nffgov", 2)):
        s.add((x, str(B.BASE)), v)
    s = W.sym("ngovpayrule0", "par", ["ac", "t1"], "non-government payment rules", "template default", True)
    for x in ("trngovrow", "trfacrow", "nffngov", "fdiz", "dkngov"):
        s.add((x, str(B.BASE)), 2)
    s = W.sym("facclos0", "par", ["f", "t1"], "factor market closures (2 = endogenous unemployment, 1 = full employment)", "template default", True)
    for f in F_lab:
        s.add((f, str(B.BASE)), 2)
    for f in ("f-capprv", "f-land"):
        s.add((f, str(B.BASE)), 1)
    # past public investment (for the initial public capital stocks)
    s = W.sym("govinv0", "par", ["f", "t11"], "government investment by capital type in the years before the base year (million Le)",
              "2017 = SAM public investment by function; earlier years back-cast at 5.5% real growth", True)
    for g_ in gov:
        v17 = sum(v for (r, c), v in N.items() if r == "inv-" + g_)
        for y in range(2013, 2018):
            s.add(("f-cap" + g_, str(y)), round(v17 / 1.055 ** (2017 - y), 3))
    s = W.sym("govsergrw", "par", ["c"], "real growth of government services (reference path)", "template default", True)
    for g_ in gov:
        s.add("c-" + g_, 0.055)
    s = W.sym("deprcap", "par", ["f", "t1"], "depreciation rates", "template default", True)
    s.add(("f-capprv", str(B.BASE)), 0.045)
    for g_ in gov:
        s.add(("f-cap" + g_, str(B.BASE)), 0.035)
    # ---- population (WDI 5-year groups; single-year cohorts by interpolation)
    pop = online("Population")
    grp = {}
    for lo in range(0, 80, 5):
        code = "SP.POP.%02d%02d" % (lo, lo + 4)
        fe, ma = series(pop, code + ".FE"), series(pop, code + ".MA")
        grp[lo] = {y: (fe.get(y, 0) + ma.get(y, 0)) / 1000 for y in set(fe) | set(ma)}
    tot = {y: v / 1000 for y, v in series(pop, "SP.POP.TOTL").items()}
    last = max(tot)

    def proj(d, y):
        if y in d:
            return d[y]
        ys = sorted(d)
        if len(ys) < 6:
            return None
        g5 = (d[ys[-1]] / d[ys[-6]]) ** 0.2 - 1
        g = max(g5 - 0.0004 * (y - ys[-1]), 0.003)
        v = d[ys[-1]]
        for yy in range(ys[-1] + 1, y + 1):
            v *= 1 + max(g5 - 0.0004 * (yy - ys[-1]), 0.003)
        return v
    surv = pd.read_csv(os.path.join(SURV, "sln-survey-summary.csv"))
    rshare = float(surv[surv.area == "rural"].population.iloc[0] / surv.population.sum())
    s = W.sym("pop0", "par", ["ac", "t11"], "population ('000) by household, age cohort and total",
              "WDI SP.POP.TOTL and 5-year age groups (2017-%d); projections (red) continue recent growth, slowing 0.04 pp a year; "
              "single-year cohorts = 5-year groups / 5; rural/urban split SLIHS 2018" % last)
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
        if y == B.BASE:
            s.add(("h-rur", str(y)), round(T * rshare, 3))
            s.add(("h-urb", str(y)), round(T * (1 - rshare), 3))
    # ---- labour: employment by education type and activity ('000 workers)
    lab = online("Labour")
    lf, _ = near(series(lab, "SL.TLF.TOTL.IN"), B.BASE)
    cal = pd.read_csv(os.path.join(ONL, "SL-Calibration-summary.csv"))

    def calv(name, default):
        r = cal[cal.target.str.contains(name, case=False, regex=False)]
        return float(r.value.iloc[0]) if len(r) else default
    # ILOSTAT 2018 shares (less than basic + basic, intermediate, advanced) understate tertiary attainment of
    # workers relative to the SAM's skilled wage bill: illustrative attainment shares are used (ASSUMPTION)
    ilo = (calv("less than basic", 64.1) + calv("education: basic", 23.7), calv("intermediate", 10.7), calv("advanced", 1.5))
    sh_n, sh_s, sh_t = 0.76, 0.19, 0.05
    B.ASSUMPTIONS.append(("Labour by education", "employment shares f-labn/f-labs/f-labt = 0.76/0.19/0.05 (illustrative; ILOSTAT "
                          "2018 labour force by education %.1f/%.1f/%.1f%%) - replace with SLIHS 2018 / LFS microdata" % ilo))
    tot_sh = sh_n + sh_s + sh_t
    ue = {"f-labn": 0.03, "f-labs": 0.08, "f-labt": 0.07}
    emp = {"f-labn": lf * sh_n / tot_sh / 1000 * (1 - ue["f-labn"]), "f-labs": lf * sh_s / tot_sh / 1000 * (1 - ue["f-labs"]),
           "f-labt": lf * sh_t / tot_sh / 1000 * (1 - ue["f-labt"])}
    s = W.sym("qfbase0", "par", ["f", "a"], "employment by labour type and activity ('000 workers, 2017)",
              "labour force WDI SL.TLF.TOTL.IN %d; education shares ILOSTAT 2018; distributed across activities by wage bill "
              "(i.e. equal wages within a labour type - assumption)" % (lf or 0))
    for f in F_lab:
        wb_ = {a: N.get((f, a), 0) for a in A}
        tw = sum(wb_.values())
        for a, v in wb_.items():
            if v > 0:
                s.add((f, a), round(emp[f] * v / tw, 4), red=True)
    s = W.sym("uerat00", "par", ["f"], "unemployment rate by labour type, base year", "placeholder (WDI total unemployment ~3-5%)", True)
    for f, v in ue.items():
        s.add(f, v)
    s = W.sym("ueratmin", "par", ["f", "t1"], "minimum unemployment rate", "template default", True)
    for f in F_lab:
        s.add((f, str(B.BASE)), 0.02)
    s = W.sym("wfreselas", "par", ["f", "ac"], "reservation wage elasticities", "template default", True)
    for f in F_lab:
        s.add((f, "uerat"), -0.5)
        s.add((f, "cpi"), 1)
    s = W.sym("qfacgrw0", "par", ["f", "t1"], "growth of labour and land supply", "labour = growth of the 15-64 population (WDI/projection); land 1% (assumption)")
    agelab = {y: v for (k, y), v in [((k[0], int(k[1])), v) for k, v in W.syms["pop0"].recs.items() if k[0] == "agelab"]}
    for y in range(B.BASE + 1, 2041):
        gr = agelab[y] / agelab[y - 1] - 1
        for f in F_lab:
            s.add((f, str(y)), round(gr, 5), red=y > last)
        s.add(("f-land", str(y)), 0.01, red=True)
    # ---- elasticities
    tr = pd.read_csv(os.path.join(os.path.dirname(B.SAMGDX), "..", "..", "src", "_tradelas.csv")) if False else None
    _, recs = B.gdx_read(B.SAMGDX, "TRADELAS")
    trd = {(r[0], r[1].lower()): float(r[2]) for r in recs}
    s = W.sym("tradelas", "par", ["c", "ac"], "Armington (sigmaq) and CET (sigmat) elasticities",
              "SL CGE model (IFPRI template values); government services and split sectors: 2 (assumption)", True)
    for c in C:
        code = "c" + c[2:]
        for e in ("sigmat", "sigmaq"):
            v = trd.get((code, e), 2.0)
            s.add((c, e), v)
    _, recs = B.gdx_read(B.SAMGDX, "PRODELASTAB")
    pe = {r[0]: float(r[2]) for r in recs if r[1].upper() == "PRODELAS"}
    s = W.sym("prodelasva", "par", ["a"], "elasticity of substitution between factors (value added)", "SL CGE model (IFPRI template values)", True)
    for a in A:
        s.add(a, pe.get("a" + a[2:], 0.7))
    s = W.sym("prodelasva2", "par", ["f", "a"], "elasticity of substitution among labour types", "template default", True)
    for a in A:
        s.add(("f-lab", a), 3.1)
    # LES from SLIHS 2018
    les = pd.read_csv(os.path.join(SURV, "sln-les-parameters.csv"))
    el = {(r.area, r.group): r.elasticity for r in les.itertuples()}
    food = set(agr + ["meat", "prfi", "prgr", "prfd", "bvtb", "feed"]) - {"fore", "expc"}
    s = W.sym("leselas1", "par", ["c", "h"], "LES expenditure elasticities by commodity and household",
              "SLIHS 2018 Working-Leser Engel curves by group (food, health+education, housing, durables, other) mapped to commodities")
    for c in C:
        code = c[2:]
        if code in gov:
            continue
        grp_ = ("food" if code in food else "hlthedu" if code in ("edung", "healthng") else "housing" if code in ("real", "util")
                else "durables" if code in ("mach", "furn") else "other")
        for h, area in (("h-rur", "rural"), ("h-urb", "urban")):
            s.add((c, h), round(el[(area, grp_)], 4))
    s = W.sym("frisch", "par", ["h"], "Frisch parameter (LES)", "SLIHS 2018 per-capita consumption, Lluch-Powell-Williams: -36*cpc^-0.36")
    for r in surv.itertuples():
        s.add("h-rur" if r.area == "rural" else "h-urb", r.frisch)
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
    s = W.sym("povdata", "par", ["h", "ac"], "poverty headcount and Gini by household group (2018)", "SLIHS 2018 microdata (official national line)")
    for r in surv.itertuples():
        h = "h-rur" if r.area == "rural" else "h-urb"
        s.add((h, "p0"), r.poverty_p0)
        s.add((h, "gini"), r.gini)
        s.add((h, "group"), 1 if h == "h-rur" else 2)
        s.add((h, "numobs"), int(r.obs))
    # ---- finance, misc
    s = W.sym("debt00", "par", ["ac", "ac"], "initial debt stocks (switches)", "template default", True)
    for k in (("row", "gov"), ("row", "ngov"), ("ngov", "gov")):
        s.add(k, 1)
    s = W.sym("fintrat0", "par", ["ac", "t1"], "interest rate on foreign government debt", "template default (concessional 1.5%)", True)
    for y in range(B.BASE, 2041):
        s.add(("gov", str(y)), 0.015)
    s = W.sym("gintrat0", "par", ["ac", "t1"], "interest rate on domestic debt", "assumption 10% (Sierra Leone T-bill rates were higher)", True)
    for y in range(B.BASE, 2041):
        s.add(("ngov", str(y)), 0.10)
    s = W.sym("shrndfgms0", "par", ["t1"], "share of domestic financing from money creation", "template default", True)
    s.add(str(B.BASE), 0.01)
    gdp = sum(v for (r, c), v in N.items() if r in ("f-labn", "f-labs", "f-labt", "f-capprv", "f-land")) + \
        sum(v for (r, c), v in N.items() if r in ("tax-com", "tax-imp"))
    exr = 7384.0
    s = W.sym("miscdata", "par", ["ac"], "miscellaneous data", "GDP per capita from the SAM and WDI population; exchange rate 2017 (old Le/US$)")
    for k, v, red in (("tfplagtrd", 10, True), ("shrdkgov", 0.25, True), ("prodelasva", 0.7, True), ("prodelasva2", 0.8, True),
                      ("grwexpeclag", 2, True), ("gdppcdol", round(gdp * 1e6 / (proj(tot, 2017) * 1000) / exr, 2), False),
                      ("exr00dol", exr, False), ("netprfrat", 0.1, True)):
        s.add(k, v, red)
    s = W.sym("scaling0", "par", ["ac"], "scaling of SAM values and labour quantities", "model setting")
    s.add("sam", 1e-4)
    s.add("qlab", 0.1)
    # empty symbols kept for completeness (filled by the model defaults)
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
                        ("shrhome", ["c", "h", "ac"], "home consumption shares"), ("hhdsurvey", ["ac", "ac"], "household survey records for the poverty module (none: lognormal approach)"), ("debtgrw", ["ac", "ac", "t1"], "growth of debt stocks")):
        W.sym(nm, "par", dims, d, "empty (model defaults)")
    return W, ac


# ----------------------------------------------------------------------------- SDG data
def build_sdg(ac):
    W = WB("sdg")
    edu = OrderedDict([("c-edupg", "primary (6 years)"), ("c-edusg", "secondary (JSS 3 + SSS 3 years)"), ("c-edutg", "tertiary (4 years)")])
    cal = pd.read_csv(os.path.join(ONL, "SL-Calibration-summary.csv"))
    ed = online("Education")
    hl = online("Health")
    wa = online("WASH")

    def calv(pattern, default):
        r = cal[cal.target.str.contains(pattern, case=False, regex=True)]
        return (float(r.value.iloc[0]), int(r.year.iloc[0]), r.source.iloc[0]) if len(r) else (default, None, "assumption")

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
    # base-year values of the indicators (2017, else nearest year)
    u5 = series(hl, "SH.DYN.MORT")
    mm = series(hl, "SH.STA.MMRT")
    wt = series(wa, "SH.H2O.BASW.ZS")
    sn = series(wa, "SH.STA.BASS.ZS")
    s = W.sym("sdgkeyindic", "par", ["ac", "ac"], "SDG indicators: 1990, base year (2017) and goal",
              "WDI / UN IGME (U5MR), WHO MMEIG (MMR), JMP (water, sanitation) 2017; SLIHS 2018 poverty; goals = SDG targets (2030)")
    for k, ser in (("u5mr", u5), ("matmr", mm), ("watar", wt), ("sanar", sn)):
        v, y = near(ser, B.BASE)
        v90, _ = near(ser, 1990, 5) if ser else (None, None)
        s.add((k, "baseyr"), round(v, 2))
        if v90:
            s.add((k, "1990"), round(v90, 2))
        # illustrative 2030 goals (ASSUMPTION): halve mortality, close half of the access gap
        goal = round(v * 0.5, 1) if k in ("u5mr", "matmr") else round(v + 0.5 * (100 - v), 1)
        s.add((k, "goal"), goal, red=True)
        B.log("SDG %s: base %.1f (%s), goal %.1f (illustrative)" % (k, v, y, goal))
    s.add(("p0", "baseyr"), 56.8)
    s.add(("p0", "goal"), 28.4, red=True)
    s = W.sym("ext_sdg0", "par", ["sdg"], "extreme (best attainable) values for mortality indicators", "template default", True)
    s.add("u5mr", 2.5)
    s.add("matmr", 3)
    s = W.sym("trgyrsdg", "set", ["ac", "ac", "t1"], "target years for the calibration of the logistic functions", "template", True)
    for k in ("u5mr", "matmr", "watar", "sanar"):
        s.add((k, "dummy", "2030"))
    for b, c in (("neting1", "c-edupg"), ("prom", "c-edupg"), ("prom", "c-edusg"), ("prom", "c-edutg"), ("grdcont", "c-edusg"), ("grdcont", "c-edutg")):
        s.add((b, c, "2030"))
    # determinants and elasticities (MAMS literature / template values: replace with Sierra Leone estimates)
    det = ["c-healthg", "c-infwat", "edu-qual", "f-capinftrns", "qhpc", "u5mr", "watar", "sanar", "wage-prem"]
    el = {"u5mr": {"c-healthg": -0.5, "f-capinftrns": -0.048, "qhpc": -0.2, "watar": -0.097, "sanar": -0.097},
          "matmr": {"c-healthg": -0.5, "f-capinftrns": -0.048, "qhpc": -0.2, "watar": -0.086, "sanar": -0.086},
          "watar": {"c-infwat": 0.7, "f-capinftrns": 0.1, "qhpc": 0.2},
          "sanar": {"c-infwat": 0.7, "f-capinftrns": 0.1, "qhpc": 0.2}}
    eel = {"edu-qual": 1, "f-capinftrns": 0.1, "qhpc": 0.5, "u5mr": 0.1}
    s = W.sym("sdgelas", "par", ["ac", "ac", "ac"], "elasticities of the SDG and education indicators with respect to their determinants",
              "MAMS literature defaults (template) - ASSUMPTION: replace with Sierra Leone estimates", True)
    for k, d in el.items():
        for dd, v in d.items():
            s.add((k, "dummy", dd), v)
    for b, c, wp in (("neting1", "c-edupg", 0.001), ("prom", "c-edupg", 0.001), ("prom", "c-edusg", 0.2), ("prom", "c-edutg", 0.2),
                     ("grdcont", "c-edusg", 0.2), ("grdcont", "c-edutg", 0.2)):
        for dd, v in eel.items():
            s.add((b, c, dd), v)
        s.add((b, c, "wage-prem"), wp)
    # education: enrolment, structure by grade, behaviour rates
    enr = {"c-edupg": series(ed, "SE.PRM.ENRL"), "c-edusg": series(ed, "SE.SEC.ENRL"), "c-edutg": series(ed, "SE.TER.ENRL")}
    s = W.sym("qenr00", "par", ["c"], "number enrolled by cycle in the base year ('000)", "WDI / UIS enrolment (nearest year to 2017)")
    for c, ser in enr.items():
        v, y = near(ser, B.BASE, 6)
        if v:
            s.add(c, round(v / 1000, 3), red=(y != B.BASE))
        else:
            s.add(c, {"c-edupg": 1300.0, "c-edusg": 700.0, "c-edutg": 45.0}[c], red=True)
    s = W.sym("yrcyc", "par", ["c"], "years in each school cycle", "UIS official durations (primary 6, secondary 3+3); tertiary 4 (assumption)")
    s.add("c-edupg", 6)
    s.add("c-edusg", 6)
    s.add("c-edutg", 4, red=True)
    s = W.sym("shrenr00", "par", ["c", "ac"], "base-year share of enrolment by grade", "geometric decline by grade (assumption: no grade data for Sierra Leone)", True)
    for c, n, dec in (("c-edupg", 6, 0.92), ("c-edusg", 6, 0.88), ("c-edutg", 4, 0.85)):
        w = [dec ** i for i in range(n)]
        for i in range(n):
            s.add((c, "grd%d" % (i + 1)), round(w[i] / sum(w), 4))
    rep_p = calv("Repetition rate primary", 5.9)[0] / 100
    rep_s = calv("Repetition rate lower secondary", 2.4)[0] / 100
    trans = calv("Transition rate", 90.5)[0] / 100
    s = W.sym("shredu0", "par", ["ac", "c", "t11"], "student behaviour rates in the base year (entry, promotion, repetition, dropout, continuation)",
              "UIS / WDI: repetition primary %.3f, lower secondary %.3f, transition primary->secondary %.3f; other rates derived or assumed (red)"
              % (rep_p, rep_s, trans))
    y = str(B.BASE)
    s.add(("neting1", "c-edupg", y), 0.92, red=True)
    s.add(("rep", "c-edupg", y), round(rep_p, 4))
    s.add(("rep", "c-edusg", y), round(rep_s, 4))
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
    s = W.sym("mcedugrdlabent", "set", ["c", "ac"], "grade after which students leaving the cycle join the labour force", "assumption (JSS 3)", True)
    s.add(("c-edusg", "grd3"))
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
    # goal value of each indicator (used by the model to calibrate the logistic functions)
    for (k, col), v in W.syms["sdgkeyindic"].recs.items():
        if col == "goal" and k != "p0":
            s.add((k, "dummy", "goal"), v)
    # goals for the student behaviour rates (ASSUMPTION: illustrative 2030 values above the base rates)
    for (b, c), gv in ((("neting1", "c-edupg"), 0.99), (("prom", "c-edupg"), 0.95), (("prom", "c-edusg"), 0.94),
                       (("prom", "c-edutg"), 0.92), (("grdcont", "c-edusg"), 0.96), (("grdcont", "c-edutg"), 0.60)):
        s.add((b, c, "goal"), gv)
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


def main():
    B.ASSUMPTIONS.clear()
    N, priv, rt = B.build_sam()
    os.makedirs(OUT, exist_ok=True)
    Wg, ac = build_general(N, priv)
    Ws, labels = build_sdg(ac)
    # every label used in the SDG data must be in ac (domain-checked loading)
    acset = Wg.syms["ac"]
    years = {str(y) for y in T11}
    for x in sorted(labels):
        if x not in acset.recs and (x,) not in acset.recs and x not in years and x not in ("dummy",):
            acset.add(x)
    if ("dummy",) not in acset.recs:
        acset.add("dummy")
    os.makedirs(OUT, exist_ok=True)
    Wg.write(os.path.join(OUT, "%s-general-data.xlsx" % B.PFX))
    Ws.write(os.path.join(OUT, "%s-sdg-data.xlsx" % B.PFX))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "%s-build-log.txt" % B.PFX), "w", encoding="utf-8") as f:
        f.write("Sierra Leone SDGSIM dataset - build log\n\n" + "\n".join(B.LOG) + "\n\nASSUMPTIONS (shown in red in the workbooks)\n")
        for k, v in B.ASSUMPTIONS:
            f.write("- %s: %s\n" % (k, v))
    print("done")


if __name__ == "__main__":
    main()

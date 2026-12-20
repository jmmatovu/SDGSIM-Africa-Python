"""Report tables (macro, meso, gov, sdg, education, poverty, labour, solve, microlink) computed from the solution
levels. Monetary values in base-year US$ million (SAM units; the GAMS scaling factor scaling0('sam') is removed), people in
the units of the population data (thousands), rates in %, prices and quantities as indices (base = 100)."""
import pandas as pd

from .closure import lev
from .poverty import poverty_indicators

_IND = {
    
    "macro": [("gdp_real", "Real GDP (market prices)", "base-year US$ mn", "GDP"),
        ("gdp_growth", "Real GDP growth", "%", "GDP"),
        ("gdp_growth_target", "GDP growth target (gdpgrw)", "%", "GDP"),
        ("gdp_fc_real", "Real GDP at factor cost", "base-year US$ mn", "GDP"),
        ("gdp_per_capita", "Real GDP per capita", "base-year US$", "GDP"),
        ("gdp_nominal", "Nominal GDP", "US$ mn", "GDP"),
        ("cons_real", "Household consumption", "base-year US$ mn", "Demand"),
        ("gov_cons", "Government consumption", "base-year US$ mn", "Demand"),
        ("inv_real", "Fixed investment", "base-year US$ mn", "Demand"),
        ("absorption", "Absorption", "base-year US$ mn", "Demand"),
        ("exports", "Exports", "base-year US$ mn", "Trade"), ("imports", "Imports", "base-year US$ mn", "Trade"),
        ("exr", "Exchange rate", "index", "Prices"), ("exr_real", "Real exchange rate (EXR/DPI)", "index", "Prices"),
        ("cpi", "Consumer price index", "index", "Prices"), ("dpi", "Domestic producer price index", "index", "Prices"),
        ("tfp_avg", "Average TFP (VA-weighted)", "index", "Productivity"),
        ("unemployment", "Unemployment rate (labour)", "%", "Labour"), ("labour_supply", "Labour supply", "'000", "Labour"),
        ("population", "Population", "'000", "Population"),
        ("gov_rev_gdp", "Government revenue", "% of GDP", "Government"),
        ("gov_spend_gdp", "Government spending (current + investment)", "% of GDP", "Government"),
        ("gov_deficit_gdp", "Government deficit", "% of GDP", "Government"),
        ("gov_borrowing_gdp", "Government net borrowing (domestic + foreign)", "% of GDP", "Government"),
        ("inv_gdp", "Fixed investment", "% of GDP", "Demand"),
        ("foreign_savings_gdp", "Foreign savings", "% of GDP", "Trade")],
    "meso": [("output", "Output", "base-year US$ mn", "activity"), ("va", "Value added", "base-year US$ mn", "activity"),
        ("employment", "Labour employment", "'000", "activity"), ("price", "Price", "index", "activity"),
        ("tfp", "TFP", "index", "activity"),
        ("exports", "Exports", "base-year US$ mn", "commodity"), ("imports", "Imports", "base-year US$ mn", "commodity"),
        ("consumption", "Household consumption", "base-year US$ mn", "commodity"),
        ("gov_consumption", "Government consumption", "base-year US$ mn", "commodity"),
        ("wage", "Wage", "index", "factor"), ("income", "Income", "US$ mn", "factor/household/institution"),
        ("consumption_pc", "Consumption per capita", "base-year US$", "household"), ("population", "Population", "'000", "household")],
    "gov": [("revenue_gdp", "Revenue", "% of GDP", "Government"), ("spending_gdp", "Spending", "% of GDP", "Government"),
        ("deficit_gdp", "Deficit", "% of GDP", "Government"), ("borrowing_gdp", "Net borrowing", "% of GDP", "Government"),
        ("consumption", "Consumption", "base-year US$ mn", "Government"), ("investment", "Investment", "base-year US$ mn", "Government"),
        ("tdomscal", "Domestic tax scaling (TDOMSCAL)", "", "Government")],
    "sdg": [("u5mr", "Under-five mortality", "per 1000 live births", "SDG 3"), ("matmr", "Maternal mortality", "per 100000 live births", "SDG 3"),
        ("watar", "Access to safe water", "% of population", "SDG 6"), ("sanar", "Access to basic sanitation", "% of population", "SDG 6"),
        ("p0", "Poverty headcount", "%", "SDG 1")],
    "education": [("enrolment", "Enrolment", "'000", "SDG 4"), ("gross_enrolment", "Gross enrolment rate", "%", "SDG 4"),
        ("entry_rate", "Net intake rate (grade 1)", "%", "SDG 4"), ("promotion_rate", "Promotion rate", "%", "SDG 4"),
        ("repetition_rate", "Repetition rate", "%", "SDG 4"), ("dropout_rate", "Dropout rate", "%", "SDG 4"),
        ("continuation_rate", "Continuation from previous cycle", "%", "SDG 4"), ("completion_rate", "Cohort completion rate", "%", "SDG 4"),
        ("graduates", "Graduates", "'000", "SDG 4"), ("quality", "Educational quality", "index", "SDG 4")],
    "poverty": [("p0", "Poverty headcount", "%", "Poverty"), ("p1", "Poverty gap", "%", "Poverty"),
        ("gini", "Gini coefficient", "index", "Inequality"), ("consumption_pc", "Real consumption per capita", "base-year US$", "Poverty")],
    "labour": [("labour_supply", "Labour supply", "'000", "Labour"), ("employment", "Employment", "'000", "Labour"),
        ("unemployment_rate", "Unemployment rate", "%", "Labour"), ("wage", "Wage", "index", "Labour")],
    "solve": [("status", "Solve status", "", "Solve"), ("iterations", "Iterations", "", "Solve"), ("residual", "Max residual", "", "Solve"),
        ("seconds", "Solve time", "s", "Solve")]}


def indicators(table):
    """Catalogue of the indicators of a result table: indicator id, label, unit, group."""
    v = _IND.get(str(table), [])
    return pd.DataFrame({"indicator": [x[0] for x in v], "label": [x[1] for x in v], "unit": [x[2] for x in v],
                         "group": [x[3] for x in v]})


_AGEGRP = {"cedup1": "agep", "cedus": "ages", "cedut": "aget"}

COLUMNS = {"macro": ["scenario", "year", "indicator", "value"],
           "meso": ["scenario", "year", "group", "item", "indicator", "value"],
           "gov": ["scenario", "year", "indicator", "value"],
           "sdg": ["scenario", "year", "indicator", "value"],
           "education": ["scenario", "year", "cycle", "indicator", "value"],
           "poverty": ["scenario", "year", "household", "indicator", "value"],
           "labour": ["scenario", "year", "factor", "indicator", "value"],
           "solve": ["scenario", "year", "status", "iterations", "residual", "seconds"],
           "microlink": ["scenario", "year", "var", "item", "value"]}


def report_tables(scen, R, years, infos, PC, gdptarget=False):
    """Compute all report tables for one scenario run. Returns dict table -> DataFrame."""
    C, L = R.C, R.L

    def l(n, *k):
        return lev(L, n, k)
    ssam = C.scaling0["sam"]
    slab = C.scaling0["qlab"]
    T = {k: [] for k in COLUMNS}
    labf = [ff for ff in C.flab if ff in C.fvafn]
    va00 = sum(C.pva00[aa] * C.qva00[aa] for aa in C.a)
    prevgdp = None
    for t in years:
        y = int(t)

        def m(ind, v):
            T["macro"].append((scen, y, ind, v))
        gdp = l("GDPREAL", t) / ssam
        m("gdp_real", gdp)
        m("gdp_growth", 0.0 if prevgdp is None else 100 * (gdp / prevgdp - 1))
        if gdptarget:
            m("gdp_growth_target", 0.0 if t == C.tmin else 100 * C.gdpgrw[t])
        prevgdp = gdp
        m("gdp_fc_real", l("GDPREALFC", t) / ssam)
        gdpn = l("GDPNOM", t)
        m("gdp_nominal", gdpn / ssam)
        cons = sum(C.pq00[cc] * l("QH", cc, h, t) for cc in C.c for h in C.h) / ssam
        gcons = sum(C.pq00[cc] * l("QG", cc, t) for cc in C.c) / ssam
        inv = sum(C.pq00[cc] * l("QINV", cc, iv, t) for cc in C.c for iv in C.inv) / ssam
        dst = sum(C.pq00[cc] * (R.P.qdstg[cc, t] + l("NGOVPAYSCAL", "dstkngov", t) * R.P.qdstdng[cc, t]) for cc in C.c) / ssam
        ex = sum(C.pwe00[cc] * l("QE", cc, t) for cc in C.c) * C.exr00 / ssam
        im = sum(C.pwm00[cc] * l("QM", cc, t) for cc in C.c) * C.exr00 / ssam
        m("cons_real", cons)
        m("gov_cons", gcons)
        m("inv_real", inv)
        m("absorption", cons + gcons + inv + dst)
        m("exports", ex)
        m("imports", im)
        m("exr", 100 * l("EXR", t))
        m("cpi", 100 * l("CPI", t))
        m("dpi", 100 * l("DPI", t) / C.dpi00)
        m("exr_real", 100 * l("EXR", t) / (l("DPI", t) / C.dpi00))
        m("tfp_avg", 100 * sum(0.0 if C.alphava00[aa] == 0 else
                               C.pva00[aa] * C.qva00[aa] * l("ALPHAVA", aa, t) / C.alphava00[aa] for aa in C.a) / va00)
        lsup = sum(l("QFINS", i, ff, t) for ff in labf for i in C.ins)
        unemp = sum(l("UERAT", ff, t) * sum(l("QFINS", i, ff, t) for i in C.ins) for ff in labf)
        m("unemployment", 0.0 if lsup == 0 else 100 * unemp / lsup)
        m("labour_supply", lsup / slab)
        popt = l("POP", "total", t) / slab
        m("population", popt)
        m("gdp_per_capita", gdp / popt * 1000)
        govinv = sum(l("PK", ff, t) * l("DKINS", g, ff, t) for ff in C.fcap for g in C.insgov)
        m("gov_rev_gdp", 100 * l("YG", t) / gdpn)
        m("gov_spend_gdp", 100 * (l("EG", t) + govinv) / gdpn)
        m("gov_deficit_gdp", 100 * (l("EG", t) + govinv - l("YG", t)) / gdpn)
        borrow = l("NDFG", t) + l("NFFG", t) * l("EXR", t)
        m("gov_borrowing_gdp", 100 * borrow / gdpn)
        invn = sum(l("PQ", cc, t) * l("QINV", cc, iv, t) for cc in C.c for iv in C.inv)
        m("inv_gdp", 100 * invn / gdpn)
        m("foreign_savings_gdp", 100 * l("FSAV", t) * l("EXR", t) / gdpn)

        def g(ind, v):
            T["gov"].append((scen, y, ind, v))
        g("revenue_gdp", 100 * l("YG", t) / gdpn)
        g("spending_gdp", 100 * (l("EG", t) + govinv) / gdpn)
        g("deficit_gdp", 100 * (l("EG", t) + govinv - l("YG", t)) / gdpn)
        g("borrowing_gdp", 100 * borrow / gdpn)
        g("consumption", gcons)
        g("investment", sum(C.pk00[ff] * l("DKINS", g_, ff, t) for ff in C.fcap for g_ in C.insgov) / ssam)
        g("tdomscal", l("TDOMSCAL", t))
        for x in C.acgovrec:
            if C.govrec00[x] != 0:
                g("rec_" + x + "_gdp", 100 * l("GOVREC", x, t) / gdpn)
        for x in C.acgovspnd:
            if C.govspnd00[x] != 0:
                g("spnd_" + x + "_gdp", 100 * l("GOVSPND", x, t) / gdpn)

        def me(gr, it, ind, v):
            T["meso"].append((scen, y, gr, it, ind, v))
        for aa in C.a:
            me("activity", aa, "output", C.pa00[aa] * l("QA", aa, t) / ssam)
            me("activity", aa, "va", C.pva00[aa] * l("QVA", aa, t) / ssam)
            me("activity", aa, "employment", sum(l("QF", ff, aa, t) for ff in labf) / slab)
            me("activity", aa, "price", 100 * l("PA", aa, t))
            if C.alphava00[aa] != 0:
                me("activity", aa, "tfp", 100 * l("ALPHAVA", aa, t) / C.alphava00[aa])
        for cc in C.c:
            if cc in C.ce:
                me("commodity", cc, "exports", C.pwe00[cc] * l("QE", cc, t) * C.exr00 / ssam)
            if cc in C.cm:
                me("commodity", cc, "imports", C.pwm00[cc] * l("QM", cc, t) * C.exr00 / ssam)
            if C.pq00[cc] != 0:
                me("commodity", cc, "price", 100 * l("PQ", cc, t) / C.pq00[cc])
            me("commodity", cc, "consumption", sum(C.pq00[cc] * l("QH", cc, h, t) for h in C.h) / ssam)
            if C.qg00[cc] != 0:
                me("commodity", cc, "gov_consumption", C.pq00[cc] * l("QG", cc, t) / ssam)
        for ff in C.f:
            if ff not in C.fvafn:
                continue
            me("factor", ff, "wage", 100 * l("WF", ff, t) / C.wf00[ff])
            me("factor", ff, "employment", sum(l("QF", ff, aa, t) for aa in C.a) / (slab if ff in C.flab else ssam))
            me("factor", ff, "income", l("YF", ff, t) / ssam)
        for h in C.h:
            me("household", h, "income", l("YI", h, t) / ssam)
            me("household", h, "consumption", l("EH", h, t) / l("CPI", t) / ssam)
            me("household", h, "consumption_pc", (l("EH", h, t) / l("CPI", t) / ssam) / (l("POP", h, t) / slab) * 1000)
            me("household", h, "population", l("POP", h, t) / slab)
        me("institution", "gov", "income", l("YG", t) / ssam)
        for s in C.sdgstd:
            T["sdg"].append((scen, y, s, l("SDGVAL", s, t)))
        if C.sdgmodel:
            for cc in C.cedu:
                cyc = "primary" if cc in C.cedup1 else "secondary" if cc in C.cedus else "tertiary" if cc in C.cedut else cc

                def e(ind, v, cyc=cyc):
                    T["education"].append((scen, y, cyc, ind, v))
                grs = [gx for gx in C.grd if (cc, gx) in C.mcedugrd]
                enr = sum(l("QENR", cc, gx, t) for gx in grs)
                e("enrolment", enr / slab)
                agk = "cedup1" if cc in C.cedup1 else "cedus" if cc in C.cedus else "cedut"
                pa = lev(R.L0, "POP", (_AGEGRP[agk], t))
                if pa == 0:
                    pa = C.pop0[_AGEGRP[agk], t]
                if pa != 0:
                    e("gross_enrolment", 100 * enr / pa)
                if cc in C.cedup1:
                    e("entry_rate", 100 * l("SHREDU", "neting1", cc, t))
                e("promotion_rate", 100 * l("SHREDU", "prom", cc, t))
                e("repetition_rate", 100 * l("SHREDU", "rep", cc, t))
                e("dropout_rate", 100 * l("SHREDU", "dropout", cc, t))
                if C.shredu00["grdcont", cc] != 0:
                    e("continuation_rate", 100 * l("SHREDU", "grdcont", cc, t))
                e("completion_rate", 100 * l("SHREDU", "prom", cc, t) ** C.yrcyc[cc] *
                  (l("SHREDU", "neting1", cc, t) if cc in C.cedup1 else 1.0))
                gmax = [gx for gx in grs if (cc, gx) in C.mcedugrdmax]
                e("graduates", sum(l("SHREDU", "prom", cc, t) * l("QENR", cc, gx, t) for gx in gmax) / slab)
                e("quality", 100 * l("EDUQUAL", cc, t))
        for ff in labf:
            ls = sum(l("QFINS", i, ff, t) for i in C.ins)
            T["labour"].append((scen, y, ff, "labour_supply", ls / slab))
            T["labour"].append((scen, y, ff, "employment", sum(l("QF", ff, aa, t) for aa in C.a) / slab))
            T["labour"].append((scen, y, ff, "unemployment_rate", 100 * l("UERAT", ff, t)))
            T["labour"].append((scen, y, ff, "wage", 100 * l("WF", ff, t) / C.wf00[ff]))
        T["labour"].append((scen, y, "total", "labour_supply", lsup / slab))
        T["labour"].append((scen, y, "total", "unemployment_rate", 0.0 if lsup == 0 else 100 * unemp / lsup))
        microlink_rows(T["microlink"], C, L, scen, t, labf)
    for h, y, ind, v in poverty_indicators(C, L, PC, years):
        T["poverty"].append((scen, y, h, ind, v))
        if h == "total" and ind == "p0":
            T["sdg"].append((scen, y, "p0", v))
    T["sdg"].sort(key=lambda r: r[1])           # stable, like sort!(sdg, [:year])
    for i in infos:
        T["solve"].append((scen, int(i.year), i.status, i.iterations, i.residual, i.seconds))
    return {k: pd.DataFrame(v, columns=COLUMNS[k]) for k, v in T.items()}


_INFORMAL = {"food", "text", "wood", "omnf", "cons", "trad", "hotl", "tran", "osrv", "furn", "prfd", "prgr", "prfi", "meat",
             "bvtb", "oman", "csrv"}


def informal_activities(C):
    """Informal non-farm activities (small-scale manufacturing, construction, trade, hotels, transport, services)."""
    return [aa for aa in C.a if (aa[2:] if aa.startswith("a-") else aa) in _INFORMAL]


def microlink_rows(lnk, C, L, scen, t, labf):
    """CGE variables used by the microsimulation (cgelink.py of the Excel version), levels in model units."""
    y = int(t)

    def l(n, *k):
        return lev(L, n, k)

    def p(v, it, x):
        lnk.append((scen, y, v, it, x))
    agr = [aa for aa in C.a if aa in C.aagr]
    inf = informal_activities(C)
    for h in C.h:
        p("pop", h, l("POP", h, t))
        p("yi", h, l("YI", h, t))
        p("ylab", h, sum(l("YIF", h, ff, t) for ff in labf))
        p("cons_pc", h, l("EH", h, t) / l("CPI", t) / l("POP", h, t))
    for ff in labf:
        q = sum(l("QF", ff, aa, t) for aa in C.a)
        p("wage", ff, 0.0 if q == 0 else sum(l("WF", ff, t) * l("WFDIST", ff, aa, t) * l("QF", ff, aa, t) for aa in C.a) / q)
        p("emp_ag", ff, sum(l("QF", ff, aa, t) for aa in agr))
        p("emp_nag", ff, q - sum(l("QF", ff, aa, t) for aa in agr))

    def vapw(as_):
        n = sum(l("QF", ff, aa, t) for aa in as_ for ff in labf)
        return float("nan") if n == 0 else sum(l("PVA", aa, t) * l("QVA", aa, t) for aa in as_) / n
    p("va_farm", "", vapw(agr))
    p("va_se", "", vapw(inf))
    for cc in C.c:
        p("pq", cc, l("PQ", cc, t))
        for h in C.h:
            q = l("QH", cc, h, t)
            if q != 0:
                p("qh", cc + "|" + h, q)
    p("cpi", "", l("CPI", t))

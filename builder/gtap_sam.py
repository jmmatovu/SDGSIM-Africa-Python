"""
GTAP 11b (2017) SAM of one region -> SDGSIM/MAMS "raw" SAM (US$ million, 2017).

Source: D:\\EDIP\\Data\\MRIO\\GTAP\\gtapsam\\GSAM.csv (GTAP-SAM, 47-region aggregation, 65 sectors).

GTAP-SAM accounts and their treatment
  a_<i>            activities                        -> a-<s>  (aggregated sector s, see AGG)
  d_<i>, m_<i>     domestic / imported commodity     -> c-<s>  (one composite commodity per sector)
  Land, NatRes     endowments                        -> f-land  (land and natural resources)
  UnSkLab          unskilled labour                  -> f-labn
  SkLab            skilled labour                    -> f-labsk (split later into f-labs / f-labt)
  Capital          capital                           -> f-capprv
  tssd_/tssm_<i>   sales taxes paid by the user      -> tax-com, re-routed through the commodity column
                                                        (the user pays the purchaser price to c-<s>)
  tee_<r>          export taxes                      -> tax-exp (paid by the commodity column)
  tmm_<r>          import tariffs                    -> tax-imp
  tprd_<i>         output taxes / subsidies          -> tax-act
  tfe_<f>          taxes on factor use               -> tax-act (paid by the activity)
  tinc_<i>         income taxes on factor income     -> tax-dir, paid by households
  ww_<r>, otp_/wtp_/atp_<r|pvst>  world, intl. transport  -> row
  REGHOUS          GTAP regional household           -> removed: factor income to households, taxes to government
  PRIV / GOVT      private / government demand       -> HH (split rural/urban later) / gov
  SAVINV           savings-investment                -> INV (investment demand) and the savings accounts
Depreciation (Capital -> SAVINV) is paid to households and saved by them.
"""
import os
from collections import defaultdict

import numpy as np
import pandas as pd

GTAP = r"D:\EDIP\Data\MRIO\GTAP"
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "gtap")

# aggregation of the 65 GTAP sectors to SDGSIM sectors: code -> (description, class, GTAP sectors)
AGG = [
    ("cere", "cereals (paddy, wheat, other grains)", "agr", "pdr wht gro"),
    ("vegf", "vegetables, fruit, nuts, roots", "agr", "v_f"),
    ("ocrp", "oil seeds, sugar crops, fibres, other crops", "agr", "osd c_b pfb ocr"),
    ("lvst", "livestock and animal products", "agr", "ctl oap rmk wol"),
    ("frst", "forestry", "agr", "frs"),
    ("fish", "fishing", "agr", "fsh"),
    ("ogas", "coal, crude oil and gas", "min", "coa oil gas"),
    ("omin", "other mining", "min", "oxt"),
    ("food", "food, beverages and tobacco", "man", "cmt omt vol mil pcr sgr ofd b_t"),
    ("text", "textiles, apparel, leather", "man", "tex wap lea"),
    ("wood", "wood, paper and printing", "man", "lum ppp"),
    ("petr", "petroleum and coal products", "man", "p_c"),
    ("chem", "chemicals, pharmaceuticals, rubber and plastics", "man", "chm bph rpp"),
    ("metl", "minerals and metals", "man", "nmm i_s nfm fmp"),
    ("mach", "machinery, equipment and vehicles", "man", "ele eeq ome mvh otn"),
    ("omnf", "other manufacturing", "man", "omf"),
    ("elec", "electricity and gas distribution", "util", "ely gdt"),
    ("watr", "water supply", "util", "wtr"),
    ("cons", "construction", "cons", "cns"),
    ("trad", "trade", "ser", "trd"),
    ("hotl", "accommodation and food services", "ser", "afs"),
    ("tran", "transport and storage", "ser", "otp wtp atp whs"),
    ("comm", "communication", "ser", "cmn"),
    ("finc", "finance and insurance", "ser", "ofi ins"),
    ("real", "real estate and dwellings", "ser", "rsa dwe"),
    ("busi", "business services", "ser", "obs"),
    ("osrv", "other services (incl. recreation)", "ser", "ros"),
    ("admn", "public administration and defence", "gov", "osg"),
    ("educ", "education", "gov", "edu"),
    ("heal", "health and social work", "gov", "hht"),
]
G2S = {g: s for s, _, _, gs in AGG for g in gs.split()}
SDESC = {s: d for s, d, _, _ in AGG}
SCLASS = {s: k for s, _, k, _ in AGG}


def load_gsam():
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, "gsam.parquet")
    if not os.path.exists(p):
        g = pd.read_csv(os.path.join(GTAP, "gtapsam", "GSAM.csv"))
        g.columns = ["r", "c", "reg", "v"]
        g.to_parquet(p)
    return pd.read_parquet(p)


def mapacc(x):
    """GTAP-SAM account -> raw SDGSIM account"""
    if x.startswith("a_"):
        return "a-" + G2S[x[2:]]
    if x.startswith(("d_", "m_")):
        return "c-" + G2S[x[2:]]
    if x in ("Land", "NatRes"):
        return "f-land"
    if x == "UnSkLab":
        return "f-labn"
    if x == "SkLab":
        return "f-labsk"
    if x == "Capital":
        return "f-capprv"
    if x.startswith(("tmm_",)):
        return "tax-imp"
    if x.startswith(("tee_",)):
        return "tax-exp"
    if x.startswith(("tprd_", "tfe_")):
        return "tax-act"
    if x.startswith("tinc_"):
        return "tax-dir"
    if x.startswith(("ww_", "otp_", "wtp_", "atp_")):
        return "row"
    if x == "PRIV":
        return "HH"
    if x == "GOVT":
        return "gov"
    if x == "SAVINV":
        return "SAVINV"
    if x == "REGHOUS":
        return "REGHOUS"
    if x.startswith(("tssd_", "tssm_")):
        return "SALESTAX:" + G2S[x[5:]]
    raise KeyError(x)


def raw_sam(reg, g=None):
    """Returns dict (row, col) -> value (US$ million) for GTAP region reg, plus info dict."""
    if g is None:
        g = load_gsam()
    k = g[g.reg == reg]
    M = defaultdict(float)
    for r, c, v in zip(k.r.values, k.c.values, k.v.values):
        M[(mapacc(r), mapacc(c))] += float(v)
    N = defaultdict(float)
    info = {}
    # sales taxes: the user (activity, HH, gov, SAVINV) pays the tax to the commodity, the commodity pays tax-com
    for (r, c), v in M.items():
        if r.startswith("SALESTAX:"):
            com = "c-" + r.split(":")[1]
            N[(com, c)] += v
            N[("tax-com", com)] += v
        elif c.startswith("SALESTAX:"):
            N[(r, "tax-com")] += v              # the sales-tax account pays its revenue (to REGHOUS -> gov)
        else:
            N[(r, c)] += v
    # factor columns: GTAP pays tinc (income tax), REGHOUS (net income) and SAVINV (depreciation).
    # SDGSIM: factors pay their whole income to households (HH); households pay tax-dir and save the depreciation.
    tinc = sum(v for (r, c), v in N.items() if r == "tax-dir")
    dep = sum(v for (r, c), v in N.items() if r == "SAVINV" and c.startswith("f-"))
    for (r, c) in list(N):
        if c.startswith("f-") and r in ("tax-dir", "REGHOUS", "SAVINV"):
            N[("HH", c)] += N.pop((r, c))
    N[("tax-dir", "HH")] += tinc
    info["income_tax"] = tinc
    info["depreciation"] = dep
    # REGHOUS: receives taxes (tax accounts' columns) and pays PRIV, GOVT and SAVINV.
    #   taxes -> gov; PRIV and GOVT spending are financed by their own incomes; savings by institution follow below.
    for (r, c) in list(N):
        if r == "REGHOUS" and c.startswith("tax-"):
            N[("gov", c)] += N.pop((r, c))
    for (r, c) in list(N):
        if c == "REGHOUS" or r == "REGHOUS":
            N.pop((r, c))
    # SAVINV row = savings: from factors (moved to HH above), from REGHOUS (removed) and from world/transport (foreign savings)
    rowsav = sum(v for (r, c), v in N.items() if r == "SAVINV" and c == "row")
    N.pop(("SAVINV", "row"), None)
    # investment demand: SAVINV column -> INV
    for (r, c) in list(N):
        if c == "SAVINV":
            N[(r, "INV")] += N.pop((r, c))
    N.pop(("SAVINV", "SAVINV"), None)
    # row x row and other diagonal cells are irrelevant
    for (r, c) in list(N):
        if r == c:
            N.pop((r, c))
    info["rowsav"] = rowsav
    # savings of households and government = income - spending (closing the accounts)
    rt, ct = totals(N)
    hh_sav = rt["HH"] - ct["HH"]
    gov_sav = rt["gov"] - ct["gov"]
    N[("SAV", "HH")] += hh_sav
    N[("SAV", "gov")] += gov_sav
    N[("SAV", "row")] += rowsav
    N[("INV", "SAV")] += hh_sav + gov_sav + rowsav
    # INV row: the investment account pays its column (commodities); its row must equal it
    rt, ct = totals(N)
    info["inv_gap"] = rt["INV"] - ct["INV"]
    return {k: v for k, v in N.items() if abs(v) > 0}, info


def totals(N):
    rt, ct = defaultdict(float), defaultdict(float)
    for (r, c), v in N.items():
        rt[r] += v
        ct[c] += v
    return rt, ct


def imbalance(N):
    rt, ct = totals(N)
    return {a: rt[a] - ct[a] for a in set(rt) | set(ct) if abs(rt[a] - ct[a]) > 1e-6}


def clean_and_balance(N, rel=2e-6, keep=()):
    """Drops cells below rel * (total of the matrix), drops empty accounts, then restores exact balance by a
    weighted least-squares adjustment x_ij = x0_ij + |x0_ij| (l_i - l_j)."""
    tot = sum(abs(v) for v in N.values())
    thr = rel * tot
    N = {k: v for k, v in N.items() if abs(v) >= thr or k in keep}
    acc = sorted({r for r, c in N} | {c for r, c in N})
    ix = {a: i for i, a in enumerate(acc)}
    n = len(acc)
    for it in range(5):
        rt, ct = totals(N)
        d = np.array([rt[a] - ct[a] for a in acc])
        if np.max(np.abs(d)) < 1e-9 * tot:
            break
        # L l = -d with L = Laplacian of weights
        L = np.zeros((n, n))
        for (r, c), v in N.items():
            w = abs(v)
            i, j = ix[r], ix[c]
            if i == j:
                continue
            L[i, i] += w
            L[j, j] += w
            L[i, j] -= w
            L[j, i] -= w
        lam, *_ = np.linalg.lstsq(L, -d, rcond=None)
        N = {(r, c): v + abs(v) * (lam[ix[r]] - lam[ix[c]]) for (r, c), v in N.items()}
    return N


if __name__ == "__main__":
    import sys
    reg = sys.argv[1] if len(sys.argv) > 1 else "ken"
    N, info = raw_sam(reg)
    print(reg, info)
    print("imbalance before cleaning:", sorted(imbalance(N).items(), key=lambda x: -abs(x[1]))[:6])
    N2 = clean_and_balance(N)
    print("cells %d -> %d; imbalance after: %s" % (len(N), len(N2), sorted(imbalance(N2).items(), key=lambda x: -abs(x[1]))[:4]))
    rt, ct = totals(N2)
    gdp = sum(v for (r, c), v in N2.items() if r.startswith("f-")) + sum(v for (r, c), v in N2.items() if r in ("tax-com", "tax-imp", "tax-act"))
    print("GDP at market prices (US$ mn): %.0f" % gdp)
    for a in ("HH", "gov", "row", "SAV", "INV", "tax-com", "tax-imp", "tax-act", "tax-dir"):
        print("  %-8s %12.1f" % (a, rt[a]))
    print({(r, c): round(v, 1) for (r, c), v in N2.items() if r in ("SAV", "INV") and not c.startswith("c-")})

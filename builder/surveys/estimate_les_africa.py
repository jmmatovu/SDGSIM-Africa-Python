"""
LES / household-survey parameters for SDGSIM-Africa country models, replicating
SDGSIM-SierraLeone/src/estimate_les_slihs.py for every African survey with usable consumption microdata.

    python -I builder\\surveys\\estimate_les_africa.py <extracted-survey-root> [ISO3 ...]

<extracted-survey-root> holds one sub-folder per survey, extracted from the (untrusted) zips under
D:\\EDIP\\Data\\HouseholdSurveys with builder\\surveys\\extract_zip.py (see survey_index.csv / FILES below).

Method (identical to the Sierra Leone script)
  1. Working-Leser Engel curves by WLS (household weights), separately for rural and urban households:
         w_ig = a_g + b_g ln(x_i/n_i) + c_g ln(n_i) + e_ig
     w_ig = budget share of group g, x = total consumption (sum of the 5 groups), n = household size.
  2. eta_g = 1 + b_g / mean(w_g)  (weighted means).
  3. Engel aggregation imposed by a proportional adjustment (sum_g w_g eta_g = 1).
  4. Frisch = -36 * cpc^-0.36, cpc = mean annual per-capita consumption (nominal, LCU -> US$ at the survey-period
     average of WDI PA.NUS.FCRF, average over the calendar years of fieldwork), population weighted.
  5. Households, population, mean household size, poverty headcount (survey's own national poverty line and welfare
     measure where available; otherwise documented substitute), Gini of the survey welfare measure (pop. weighted).
Groups: food (purchased + own production + gifts, incl. beverages and meals away from home),
        hlthedu (health + education), housing (actual + imputed rent, water, electricity, cooking/lighting fuels),
        durables (use value of durables where the aggregate has it, else purchases of furniture/appliances/equipment),
        other (all remaining non-food consumption).
Outputs: data\\surveys\\<iso3>-les-parameters.csv, <iso3>-survey-summary.csv, survey_index.csv
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "data", "surveys")
GROUPS = ["g_food", "g_hlthedu", "g_housing", "g_durables", "g_other"]


# ----------------------------------------------------------------------------------------------- helpers
def wls(y, X, w):
    W = np.sqrt(w)[:, None]
    beta, *_ = np.linalg.lstsq(X * W, y * W[:, 0], rcond=None)
    return beta


def gini(x, w):
    o = np.argsort(x)
    x, w = x[o], w[o]
    cw = np.cumsum(w) / w.sum()
    cx = np.cumsum(x * w) / (x * w).sum()
    return 1 - np.sum((cw - np.r_[0, cw[:-1]]) * (cx + np.r_[0, cx[:-1]]))


def wdi(fname, iso, years):
    d = json.load(open(os.path.join(HERE, fname)))[1]
    v = {r["date"]: r["value"] for r in d if r["countryiso3code"] == iso and r["value"] is not None}
    return float(np.mean([v[str(y)] for y in years]))


def exr(iso, years):
    return wdi("wdi_PA.NUS.FCRF.json", iso, years)


def cpi(iso, years):
    return wdi("wdi_FP.CPI.TOTL.json", iso, years)


def rd(path):
    return pd.read_stata(path, convert_categoricals=False)


# ----------------------------------------------------------------------------------------------- loaders
# Each loader returns (df, meta). df: one row per household with columns
#   area ('rural'/'urban'), hhsize, wta_hh, wta_pop, g_* (annual nominal LCU, or consistently deflated),
#   pc (annual per-capita nominal LCU, for Frisch), welfare (survey welfare measure, for Gini), poor (0/1)
# meta: survey, year, years (fieldwork calendar years), files, notes

EHCVM_POV = {  # published national headcount (%) EHCVM 2018/19, national poverty line (INS reports / WB PovcalNet notes)
    "BEN": 38.5, "BFA": 41.4, "CIV": 39.4, "MLI": 42.1, "NER": 40.8, "SEN": 37.8, "TGO": 45.5}


def ehcvm_group(codpr):
    c = codpr
    food = c < 200                                              # food, beverages, meals out, own-consumption
    hlthedu = c.isin([642, 643, 651]) | c.between(661, 692)    # schooling, training, health care, health insurance
    housing = (c.isin([202, 203, 204, 205, 206, 303, 304, 331, 332, 333, 334,
                       601, 602, 608, 609, 610, 611, 648, 649]))  # rent (+imputed, modep 5), water, electricity, fuels
    durables = c.between(801, 843) | c.between(612, 622) | c.between(633, 636)  # use value + furnishing/equipment
    g = np.select([food, hlthedu, housing, durables], ["g_food", "g_hlthedu", "g_housing", "g_durables"], "g_other")
    return g


def load_ehcvm(src, iso):
    d = os.path.join(src, iso)
    w = rd(os.path.join(d, f"ehcvm_welfare_{iso.lower()}2018.dta"))
    c = rd(os.path.join(d, f"ehcvm_conso_{iso.lower()}2018.dta"))
    c["g"] = ehcvm_group(c.codpr)
    g = c.pivot_table(index="hhid", columns="g", values="depan", aggfunc="sum", fill_value=0)
    df = w.set_index("hhid").join(g, how="inner")
    df["area"] = np.where(df.milieu == 1, "urban", "rural")
    df["wta_hh"] = df.hhweight
    df["wta_pop"] = df.hhweight * df.hhsize
    df["pc"] = df.dtot / df.hhsize
    df["welfare"] = df.pcexp                                   # dtot / (hhsize * def_spa * def_temp)
    df["poor"] = (df.pcexp < df.zref).astype(float)
    ratio = (df[GROUPS].sum(axis=1) / df.dtot)
    meta = dict(survey="EHCVM 2018/19", year=2018, years=(2018, 2019),
                files=f"ehcvm_welfare_{iso.lower()}2018.dta; ehcvm_conso_{iso.lower()}2018.dta "
                      f"({iso}_2018_EHCVM_v0x_M_Stata.zip)",
                notes=(f"Consumption: EHCVM harmonised aggregate; groups built from ehcvm_conso (codpr/depan, all modes "
                       f"incl. own-consumption, gifts, imputed rent, durable use value); sum(depan)/dtot median "
                       f"{ratio.median():.3f} (festival meals/clothing 152/521 included in conso items). "
                       f"Poverty: pcexp<zref (national line {df.zref.iloc[0]:,.0f} FCFA/person/yr, spatially+temporally "
                       f"deflated per-capita welfare); published national {EHCVM_POV[iso]}%. Currency FCFA (XOF)."))
    return df, meta


def load_mwi(src):
    f = os.path.join(src, "MWI", "MWI_2016_IHS-IV_v04_M_STATA14", "consumption_aggregate",
                     "ihs4 consumption aggregate.dta")
    df = rd(f)
    r = lambda *k: df[[f"rexp_cat{x}" for x in k]].fillna(0).sum(axis=1)
    df["g_food"] = r("011", "012", "021", "111")
    df["g_hlthedu"] = r("061", "062", "063", "101")
    df["g_housing"] = r("041", "042", "044", "045")
    df["g_durables"] = r("051", "052", "053", "054", "055", "071", "091", "092")
    tot_all = r("01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12")
    df["g_other"] = tot_all - df[["g_food", "g_hlthedu", "g_housing", "g_durables"]].sum(axis=1)
    df["area"] = np.where(df.urban == 1, "urban", "rural")
    df["wta_hh"] = df.hh_wgt
    df["wta_pop"] = df.hh_wgt * df.hhsize
    df["pc"] = df.expagg / df.hhsize                              # nominal
    df["welfare"] = df.rexpaggpc
    df["poor"] = (df.poor > 0).astype(float)
    meta = dict(survey="IHS4 2016/17", year=2016, years=(2016, 2017),
                files="consumption_aggregate/ihs4 consumption aggregate.dta (MWI_2016_IHS-IV_v04_M_STATA14.zip)",
                notes=("IHS4 (Apr 2016-Apr 2017) chosen over IHS5 2019/20 as closer to the 2017 base year. "
                       "Consumption: NSO/WB IHS4 aggregate, components rexp_cat* (real, April 2016 prices; shares unaffected "
                       "since one deflator per household). food=011+012+021(alcohol)+111(restaurants); hlthedu=06+10; "
                       "housing=041+042(imputed rent)+044+045; durables=05(furnishings/appliances)+071+091+092 "
                       "(IHS4 aggregate has no separate durable use value); other=rest. Frisch uses nominal expagg. "
                       "Poverty: official 'poor' flag (pline_2016 = MWK 137,428 per capita/yr); published IHS4 51.5% "
                       "(rural 59.5, urban 17.7). Gini of rexpaggpc. Currency MWK."))
    return df, meta


def load_tza(src):
    f = os.path.join(src, "TZA5", "consumption_real_y4.dta")
    df = rd(f)
    df["g_food"] = df[["foodIN", "foodOUT"]].fillna(0).sum(axis=1)
    df["g_hlthedu"] = df[["health", "educa"]].fillna(0).sum(axis=1)
    df["g_housing"] = df[["rent_exp", "nf_utilities"]].fillna(0).sum(axis=1)
    df["g_durables"] = df["dur_exp"].fillna(0)
    oth = ["nf_clothing", "nf_hhexpenses", "nf_transport", "nf_communic", "nf_recreat", "nf_other"]
    df["g_other"] = df[oth].fillna(0).sum(axis=1)
    resid = (df.expm - df[GROUPS].sum(axis=1)) / df.expm
    df["area"] = np.where(df.urban == 2, "urban", "rural")   # NPS coding: 1 = rural, 2 = urban
    df["wta_hh"] = df.hhweight
    df["wta_pop"] = df.hhweight * df.hhsize
    df["pc"] = df.expm / df.hhsize
    # poverty line: HBS 2017/18 basic-needs line TZS 49,320 /adult-eq./28 days (Dec17-Nov18 prices), deflated by CPI
    # to NPS4 fieldwork (Oct 2014-Nov 2015) prices; welfare = expmR_pae (real, NPS4 base, per AE per 28 days).
    lam = cpi("TZA", (2014, 2015)) / cpi("TZA", (2017, 2018))
    zline = 49320 * lam
    df["poor"] = (df.expmR_pae < zline).astype(float)
    df["welfare"] = df.expmR_pae * df.adulteq / df.hhsize      # real per-capita (Gini)
    meta = dict(survey="NPS Wave 4 2014/15", year=2014, years=(2014, 2015),
                files="consumption_real_y4.dta (NPS4 aggregate re-released with NPS5, TZA_2020_NPS-R5_v02_M_STATA14.zip)",
                notes=(f"NPS4 (Oct 2014-Nov 2015) used as the NPS wave closest to 2017 (NPS5 2020/21 also on disk); the "
                       f"NPS5-release revision of the NPS4 aggregate is used because it adds durable user cost and "
                       f"imputed rent. food=foodIN+foodOUT (incl. alcohol); hlthedu=health+educa; housing=rent_exp+"
                       f"nf_utilities (water, kerosene, lighting); durables=dur_exp (user cost); other=clothing, hh "
                       f"expenses, transport, communication, recreation, other. Groups vs expm residual median "
                       f"{resid.median():.4f}. Poverty: NO line in the file; HBS 2017/18 basic-needs line 49,320 "
                       f"TZS/AE/28d deflated by CPI ({lam:.3f}) = {zline:,.0f} applied to expmR_pae (approximation; "
                       f"official HBS: 28.2% 2011/12, 26.4% 2017/18, mainland). Currency TZS."))
    return df, meta


def load_uga(src):
    b = os.path.join(src, "UGA", "HH")
    p = rd(os.path.join(src, "UGA", "pov2018_19.dta")).set_index("hhid")
    g1 = rd(os.path.join(b, "GSEC1.dta")).set_index("hhid")
    B = rd(os.path.join(b, "GSEC15B.dta"))
    C = rd(os.path.join(b, "GSEC15C.dta"))
    D = rd(os.path.join(b, "GSEC15D.dta"))
    # annualise: food 7-day x 52; non-durables 30-day x 12; semi-durables/durables 12-month
    B["v"] = B[["CEB07", "CEB09", "CEB11", "CEB013"]].fillna(0).sum(axis=1) * 52
    C["v"] = C[["CEC05", "CEC07", "CEC09"]].fillna(0).sum(axis=1) * 12
    D["v"] = D[["CED03", "CED04", "CED05"]].fillna(0).sum(axis=1)
    B["g"] = "g_food"
    for X in (C, D):
        X["g"] = np.select([X.coicop_2.isin([6, 10]), X.coicop_2 == 4], ["g_hlthedu", "g_housing"], "g_other")
    D.loc[D.coicop_2.isin([5, 7, 8, 9]), "g"] = "g_durables"   # furniture, utensils, bicycles, phones, radios ...
    C.loc[C.coicop_2.isin([1, 2, 11]), "g"] = "g_food"
    allx = pd.concat([B[["hhid", "g", "v"]], C[["hhid", "g", "v"]], D[["hhid", "g", "v"]]])
    g = allx.pivot_table(index="hhid", columns="g", values="v", aggfunc="sum", fill_value=0)
    df = p.join(g, how="inner").join(g1[["wgt"]], how="left")
    df = df[df.welfare.notna() & df.wgt.notna()]
    ratio = df[GROUPS].sum(axis=1) / (df.nrrexp30 * 12)
    df["hhsize"] = df.hsize
    df["area"] = np.where(df.urban == 1, "urban", "rural")
    df["wta_hh"] = df.wgt
    df["wta_pop"] = df.wgt * df.hsize
    df["pc"] = df.nrrexp30 * 12 / df.hsize
    df["poor"] = (df.welfare < df.spline).astype(float)          # official: per AE, 2009/10 prices
    df["welfare"] = df.cpexp30 / df.hsize                          # real per-capita (Gini)
    meta = dict(survey="UNPS 2018/19", year=2018, years=(2018, 2019),
                files="pov2018_19.dta; HH/GSEC1.dta; HH/GSEC15B/C/D.dta (UGA_2018_UNPS_v02_M_STATA14.zip)",
                notes=(f"UNPS 2018/19 used (closer to 2017 than 2019/20; both on disk). pov2018_19 has only the total and "
                       f"a food aggregate, so the 5 groups are rebuilt from the COICOP-coded consumption modules "
                       f"(15B food x52 incl. purchases at/away home, own produce, in-kind; 15C non-durables x12; 15D "
                       f"semi-durables/durables 12m; 15E non-consumption excluded). hlthedu=COICOP 06+10; housing=COICOP 04 "
                       f"(rent, imputed rent, water, energy); durables=15D COICOP 05/07/08/09 (purchases, no use value). "
                       f"Rebuilt total / official nrrexp30*12 median {ratio.median():.3f}. Frisch uses official nrrexp30. "
                       f"Poverty: welfare (per AE, 2009/10 prices) < spline (UBOS national line); UBOS UNHS 2019/20 20.3%. "
                       f"Weights: GSEC1 wgt (cross-section). Currency UGX."))
    return df, meta


def load_nga(src):
    f = os.path.join(src, "NGA", "Household", "totcons.dta")
    df = rd(f)
    fc = [c for c in df.columns if c.startswith(("food_own", "food_purch"))] + ["food_meals20"]
    df["g_food"] = df[fc].fillna(0).sum(axis=1)
    df["g_hlthedu"] = df[["edu29", "edu30", "health31", "health32"]].fillna(0).sum(axis=1)
    df["g_housing"] = df[["rent33", "nonfood22", "nonfood23"]].fillna(0).sum(axis=1)
    df["g_durables"] = df["nonfood26"].fillna(0)
    df["g_other"] = df[["nonfood21", "nonfood24", "nonfood25", "nonfood27", "nonfood28"]].fillna(0).sum(axis=1)
    resid = df[GROUPS].sum(axis=1) / (df.totcons_pc * df.hhsize)
    df["area"] = np.where(df.sector == 1, "urban", "rural")
    df["wta_hh"] = df.wt_final
    df["wta_pop"] = df.popw
    df["pc"] = df.totcons_pc
    df["welfare"] = df.totcons_adj
    df["poor"] = (df.totcons_adj < 137430).astype(float)
    meta = dict(survey="NLSS 2018/19", year=2018, years=(2018, 2019),
                files="Household/totcons.dta (NGA_2018_LSS_v01_M_Stata.zip)",
                notes=(f"Nigeria Living Standards Survey 2018/19 (NBS official poverty survey, 22,110 hh, Borno excluded) "
                       f"used instead of GHS-Panel W4 2018/19 because it carries the official consumption aggregate and "
                       f"poverty line. food=all food_own*/food_purch* (incl. alcohol) + meals out; hlthedu=edu29-30+"
                       f"health31-32; housing=rent33 (actual+imputed)+fuel+electricity; durables=nonfood26 'household "
                       f"items' (PROXY: aggregate excludes durables); other=transport, entertainment, services, clothing, "
                       f"petrol. Sum of groups / (totcons_pc*hhsize) median {resid.median():.4f}. Poverty: totcons_adj "
                       f"< NGN 137,430 per capita/yr (official); published 40.1% (rural 52.1, urban 18.0), Gini 35.1. "
                       f"Currency NGN."))
    return df, meta


def load_eth(src):
    d = os.path.join(src, "ETH")
    df = rd(os.path.join(d, "cons_agg_w4.dta")).set_index("household_id")
    a = rd(os.path.join(d, "sect7a_hh_w4.dta"))
    b = rd(os.path.join(d, "sect7b_hh_w4.dta"))
    h = rd(os.path.join(d, "sect3_hh_w4.dta"))
    a["v"] = a.s7q02.fillna(0) * 12
    b["v"] = b.s7q04.fillna(0)
    rent = a[a.item_cd_30day == 13].groupby("household_id").v.sum()
    fuel = a[a.item_cd_30day.isin([3, 7, 8, 9])].groupby("household_id").v.sum()
    dur = b[b.item_cd_12months.isin([5, 6, 7, 8])].groupby("household_id").v.sum()
    health = h.groupby("household_id").s3q18.sum()
    for n, s in (("rent", rent), ("fuel", fuel), ("dur", dur), ("health", health)):
        df[n] = s.reindex(df.index).fillna(0)
    nf = df.nonfood_cons_ann.fillna(0)
    df["g_food"] = df.food_cons_ann.fillna(0) + df.fafh_cons_ann.fillna(0)
    df["g_hlthedu"] = df.educ_cons_ann.fillna(0) + df.health
    df["g_housing"] = df.utilities_cons_ann.fillna(0) + df.rent + np.minimum(df.fuel, nf)
    df["g_durables"] = np.minimum(df.dur, np.maximum(nf - np.minimum(df.fuel, nf), 0))
    df["g_other"] = np.maximum(nf - np.minimum(df.fuel, nf) - df.g_durables, 0)
    df = df[df.hh_size > 0]
    df["hhsize"] = df.hh_size
    df["area"] = np.where(df.saq14 == 2, "urban", "rural")
    df["wta_hh"] = df.pw_w4
    df["wta_pop"] = df.pw_w4 * df.hh_size
    df["pc"] = df.total_cons_ann / df.hh_size
    lam = cpi("ETH", (2018, 2019)) / cpi("ETH", (2015, 2016))
    zline = 7184 * lam
    df["poor"] = (df.spat_totcons_aeq < zline).astype(float)
    df["welfare"] = df.spat_totcons_aeq * df.adulteq / df.hh_size   # per-capita (Gini)
    meta = dict(survey="ESS Wave 4 2018/19", year=2018, years=(2018, 2019),
                files="cons_agg_w4.dta; sect7a_hh_w4.dta; sect7b_hh_w4.dta; sect3_hh_w4.dta (ETH_2018_ESS_v04_M_Stata.zip)",
                notes=(f"ESS4 (Sep 2018-Aug 2019; new sample, urban representative). The ESS aggregate has only food, "
                       f"food away, education, utilities and 'selected' non-food; health (sect3 s3q18, 12m) and rent "
                       f"(sect7a item 13 x12) are ADDED from the modules; fuels (7a items 3,7,8,9) and durables (7b items "
                       f"5-8: kitchen equipment, linens, furniture, lamps; PURCHASES, no use value) are carved out of "
                       f"nonfood_cons_ann. Poverty: ESS has NO poverty line; HCES 2015/16 national line 7,184 birr/AE/yr "
                       f"inflated by CPI ({lam:.3f}) = {zline:,.0f} applied to spat_totcons_aeq (food-price spatial "
                       f"adjustment only) - APPROXIMATE, not comparable with official HCES 2015/16 23.5% (rural 25.6, urban "
                       f"14.8). Currency ETB."))
    return df, meta


def load_gha(src):
    d = os.path.join(src, "GHA")
    a = rd(os.path.join(d, "agg", "aggregated_expenditure.dta")).set_index("hhno")
    p = rd(os.path.join(d, "agg", "percapita_expenditure.dta")).set_index("hhno")
    k = rd(os.path.join(d, "GHA_2009_GSPS_v01_M_STATA8", "key_hhld_info.dta")).set_index("hhno")
    c = rd(os.path.join(d, "agg", "consumption_expenditure.dta"))
    it = c[c.item_id.notna()].pivot_table(index="hhno", columns="item_id", values="s11c", aggfunc="sum",
                                          fill_value=0)       # S11C 'other items' (monthly); clothing rows have s11c=0
    transfers = it[[1.0, 2.0, 3.0, 4.0, 5.0]].sum(axis=1)      # remittances, gifts, donations: not consumption
    house_it = it[[6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0]].sum(axis=1)  # rent, owner-occ. rent, water, repairs
    df = a.join(p[["hhsize", "adult_eq_hhsize"]], how="inner").join(k[["urbrur", "hhweight3"]], how="inner")
    df["transfers"] = transfers.reindex(df.index).fillna(0)
    df["house_it"] = house_it.reindex(df.index).fillna(0)
    m = 12  # monthly -> annual
    df["g_food"] = (df.food_exp.fillna(0) + df.own_produce.fillna(0)) * m
    df["g_hlthedu"] = df.education_expenditure.fillna(0) + df.health_expenses.fillna(0) * m
    df["g_housing"] = (df.dwelling_expenses.fillna(0) + df.fuel_exp.fillna(0) + df.house_it) * m
    df["g_durables"] = 0.0
    df["g_other"] = (df[["children_exp", "elderly_exp", "maleAdults_exp", "femaleAdults_exp", "otherItems_exp"]]
                     .fillna(0).sum(axis=1) - df.transfers - df.house_it).clip(lower=0) * m
    df = df[(df.hhsize > 0) & df.hhweight3.notna()]
    df["area"] = np.where(df.urbrur == 1, "urban", "rural")
    df["wta_hh"] = df.hhweight3
    df["wta_pop"] = df.hhweight3 * df.hhsize
    tot = df[GROUPS].sum(axis=1)
    df["pc"] = tot / df.hhsize
    lam = cpi("GHA", (2009, 2010)) / cpi("GHA", (2005, 2006))
    zline = 370.89 * lam
    df["poor"] = (tot / df.adult_eq_hhsize < zline).astype(float)
    df["welfare"] = df.pc
    meta = dict(survey="GSPS Wave 1 2009/10", year=2009, years=(2009, 2010),
                files="Consumption Aggregates_STATA8.zip (aggregated_expenditure.dta, percapita_expenditure.dta); "
                      "key_hhld_info.dta (GHA_2009_GSPS_v01_M_STATA8.zip)",
                notes=(f"OLD SURVEY (2009/10): LOW CONFIDENCE. Researcher-built (not GSS) aggregate; no spatial "
                       f"deflator, no durable use value or durable purchases (durables group = 0, elasticity undefined, "
                       f"reported as 1). food=food_exp+own_produce (monthly x12); hlthedu=education (yearly)+health "
                       f"(monthly x12); housing=dwelling_expenses (housing module; heavily right-skewed, mean 144 vs median "
                       f"26 GHS/month, not cleaned)+fuel+S11C rent/owner-occupied rent/water/sewerage/minor repairs; other="
                       f"clothing by member group + remaining S11C items; S11C remittances/gifts/donations (items 1-5) "
                       f"and gifts_given excluded as transfers. Poverty: GSPS has no line; GLSS5 upper "
                       f"line GHS 370.89/AE/yr (2005/06) x CPI ({lam:.3f}) = {zline:,.0f} on nominal per-AE consumption "
                       f"- APPROXIMATE (GLSS5 2005/06 28.5%, GLSS6 2012/13 24.2%). Currency GHS (new cedi)."))
    return df, meta


# ----------------------------------------------------------------------------------------------- estimation
def estimate(df, iso, meta, exrate):
    df = df.copy()
    for g in GROUPS:
        df[g] = df[g].clip(lower=0)
    df["tot"] = df[GROUPS].sum(axis=1)
    df = df[(df.tot > 0) & (df.hhsize > 0) & (df.wta_hh > 0)]
    rows, summ = [], []
    for area in ("rural", "urban"):
        s = df[df.area == area]
        w = s.wta_hh.values
        lx = np.log(s.tot.values / s.hhsize.values)
        ln = np.log(s.hhsize.values)
        X = np.c_[np.ones(len(s)), lx, ln]
        eta, shr = {}, {}
        for g in GROUPS:
            y = (s[g] / s.tot).values
            a, b, c = wls(y, X, w)
            wbar = np.average(y, weights=w)
            shr[g] = wbar
            eta[g] = 1 + b / wbar if wbar > 0 else 1.0
        agg = sum(shr[g] * eta[g] for g in GROUPS)
        for g in GROUPS:
            rows.append({"area": area, "group": g[2:], "budget_share": round(shr[g], 4),
                         "elasticity_raw": round(eta[g], 4), "elasticity": round(eta[g] / agg, 4),
                         "survey": meta["survey"], "year": meta["year"]})
        wp = s.wta_pop.values
        pcusd = np.average(s.pc.values, weights=wp) / exrate
        frisch = -36 * pcusd ** (-0.36)
        ok = s.welfare.notna().values & (s.welfare.values > 0)
        summ.append({"area": area, "households": round(w.sum()), "population": round(wp.sum()),
                     "hhsize": round(np.average(s.hhsize, weights=w), 2),
                     "poverty_p0": round(np.average(s.poor, weights=wp), 4),
                     "gini": round(gini(s.welfare.values[ok], wp[ok]), 4),
                     "pc_consumption_usd": round(pcusd, 1), "frisch": round(frisch, 3), "obs": len(s),
                     "survey": meta["survey"], "year": meta["year"]})
    nat = {"p0": np.average(df.poor, weights=df.wta_pop),
           "gini": gini(df.welfare.values[df.welfare.values > 0], df.wta_pop.values[df.welfare.values > 0])}
    return pd.DataFrame(rows), pd.DataFrame(summ), nat


def checks(par):
    flags = []
    for _, r in par.iterrows():
        if r.group == "food" and not 0.4 <= r.budget_share <= 0.7:
            flags.append(f"{r.area} food share {r.budget_share:.3f} outside 0.4-0.7")
        if r.group == "food" and not 0 < r.elasticity < 1:
            flags.append(f"{r.area} food elasticity {r.elasticity:.3f} not in (0,1)")
        if r.group == "durables" and r.budget_share > 0 and r.elasticity <= 1:
            flags.append(f"{r.area} durables elasticity {r.elasticity:.3f} <= 1")
        if r.group == "durables" and r.budget_share == 0:
            flags.append(f"{r.area} durables not observed (elasticity undefined, set 1)")
        if r.budget_share > 0 and r.elasticity <= 0:
            flags.append(f"{r.area} {r.group} elasticity {r.elasticity:.3f} <= 0")
    return flags


LOADERS = {iso: (lambda src, i=iso: load_ehcvm(src, i)) for iso in EHCVM_POV}
LOADERS.update({"MWI": load_mwi, "TZA": load_tza, "UGA": load_uga, "NGA": load_nga, "ETH": load_eth,
                "GHA": load_gha})


# Countries estimated but not recommended: outputs go to data/surveys/flagged/ so the pipeline does not pick them up.
FLAGGED = {"GHA": "FLAGGED (low confidence; outputs in data/surveys/flagged/, not for use without review): GSPS "
                  "2009/10 researcher-built aggregate gives urban food share 0.32 and housing 0.45 (dwelling_expenses "
                  "outliers), no durables, p0 ~14% vs official 24-28%"}
STATUS_NOTE = {"ETH": "OK (caution: ESS aggregate is partial - rural food share 0.84; poverty p0 uses a CPI-inflated "
                      "HCES 2015/16 line and is NOT an official figure)",
               "TZA": "OK (caution: poverty line is a CPI-deflated HBS 2017/18 line, not official for NPS4)",
               "NGA": "OK (durables group is a proxy: 'household items' purchases)"}

NO_DATA = "no household consumption microdata on disk (not in D:/EDIP/Data/HouseholdSurveys; AICTEM raw/ is empty)"
SKIPPED = {
    "ZAF": ("IHS (PSLSD) 1993", 1993, "ZAF_1993_IHS_v01_M_STATA.ZIP",
            "skipped: only survey on disk is the 1993 PSLSD, 24 years before the 2017 base and pre-democracy; "
            "use StatsSA LCS 2014/15 or IES 2010/11 if obtained"),
}
for _iso, _n in {"EGY": 0, "MAR": 0, "TUN": 0, "DZA": 0, "GIN": 0, "GNQ": 0, "GAB": 0, "COM": 0, "MDG": 0,
                 "MUS": 0, "BWA": 0, "SWZ": 0, "CMR": 7, "CAF": 4, "TCD": 7, "COG": 4, "COD": 1, "KEN": 16,
                 "RWA": 1, "MOZ": 6, "SDN": 5, "ZMB": 1, "ZWE": 8, "NAM": 2}.items():
    SKIPPED[_iso] = ("", "", "", "skipped: " + NO_DATA + (f"; coverage catalogue lists {_n} survey(s) online, none "
                                                         f"downloaded" if _n else "; none listed in coverage catalogue"))


def main():
    src = sys.argv[1]
    isos = sys.argv[2:] or list(LOADERS)
    os.makedirs(OUT, exist_ok=True)
    idx_path = os.path.join(OUT, "survey_index.csv")
    cols = ["survey", "year", "files_used", "status", "notes"]
    idx = (pd.read_csv(idx_path, dtype=str).set_index("iso3") if os.path.exists(idx_path)
           else pd.DataFrame(columns=cols))
    for iso in isos:
        df, meta = LOADERS[iso](src)
        xr = exr(iso, meta["years"])
        par, summ, nat = estimate(df, iso, meta, xr)
        od = os.path.join(OUT, "flagged") if iso in FLAGGED else OUT
        os.makedirs(od, exist_ok=True)
        par.to_csv(os.path.join(od, f"{iso.lower()}-les-parameters.csv"), index=False)
        summ.to_csv(os.path.join(od, f"{iso.lower()}-survey-summary.csv"), index=False)
        flags = checks(par)
        print(f"\n===== {iso} {meta['survey']}  exr={xr:.3f}  national p0={nat['p0']:.4f} gini={nat['gini']:.4f}")
        print(par.drop(columns=["survey", "year"]).to_string(index=False))
        print(summ.drop(columns=["survey", "year"]).to_string(index=False))
        print("FLAGS:", flags)
        note = (meta["notes"] + f" Exchange rate {xr:.4g} LCU/US$ (WDI PA.NUS.FCRF, mean of "
                f"{'/'.join(map(str, meta['years']))}). National p0 {nat['p0']:.3f}, Gini {nat['gini']:.3f} (this "
                f"estimate; Gini of real per-capita welfare, population weighted). Sanity flags: "
                f"{'; '.join(flags) if flags else 'none'}.")
        status = FLAGGED.get(iso) or STATUS_NOTE.get(iso, "OK")
        idx.loc[iso, cols] = [meta["survey"], str(meta["year"]), meta["files"], status, note]
    for iso, (sv, yr, fl, why) in SKIPPED.items():
        idx.loc[iso, cols] = [sv, str(yr), fl, why, ""]
    idx.index.name = "iso3"
    idx.to_csv(idx_path)


if __name__ == "__main__":
    main()

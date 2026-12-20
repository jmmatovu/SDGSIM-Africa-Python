# SDGSIM Zimbabwe (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Zimbabwe, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Zimbabwe and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Zimbabwe", ["health+"]); S.results("Zimbabwe", rid, "macro")` (see API.md of the
  master folder).
* Every simulation run is followed by the microsimulation (micro database: synthetic).

Requirements: Python 3.10+ with the packages of `requirements.txt` (`python -m pip install -r requirements.txt`).

## Folders
| folder / file | content |
|---|---|
| `sdgsim/` | the SDGSIM model (Python package) |
| `app/` | SDGSIM Studio (Dash) |
| `datasets/` | input workbooks (general data with the SAM, SDG data); values in red are assumptions |
| `microsim/` | micro database of the microsimulation (absent: synthetic households of the poverty module) |
| `scenarios.json`, `settings.json` | scenarios (base + 12 examples) and simulation / report years |
| `results/` | one folder per run (CSV tables, run.json, microsim/) |
| `reference/` | GAMS results of the Excel app used to validate the model (CSV extracted with gdxdump) |

## Build log of the dataset
```
Zimbabwe SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM zwe: GDP at market prices 17576 US$ million (2017), 794 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.522, edusg 0.294, edutg 0.184
split admn: government share of output 0.962
split educ: government share of output 0.454
split heal: government share of output 0.509
tax revenue GTAP 15.6% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 5.5%
households: rural population share 0.653 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.485
h-rur: income 8231, consumption 6860, savings 1215 (14.8% of income)
h-urb: income 9284, consumption 7291, savings 1371 (14.8% of income)
SDGSIM SAM: 101 accounts, 1208 cells, max imbalance 0.000000
SDG u5mr: base 56.7 (2017), goal 28.4 (illustrative)
SDG matmr: base 389.0 (2017), goal 194.5 (illustrative)
SDG watar: base 67.2 (2017), goal 83.6 (illustrative)
SDG sanar: base 36.9 (2017), goal 68.5 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Re-exports: c-petr: exports reduced by 3.0 US$ mn (re-exports netted against imports)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Government services: government education services raised from 2.6% to 3.1% of GDP (half of WDI SE.XPD.TOTL.GD.ZS 2014 6.1%), moved from other government services (GTAP books part of public education spending under public administration)
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (1730 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 218; government transfers to households = 1% of GDP (176) - illustrative
- Transfers: government savings below 1% of GDP: additional budget support from abroad of 1250 US$ mn (7.1% of GDP) instead of foreign savings
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.72, secondary labour 0.25, tertiary labour 0.10, capital 0.40 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (431 US$ mn, 2.5% of GDP), financed by government savings 176, foreign project loans 43 and domestic borrowing 212
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2017; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2017 (rural 0.9 x) - replace with survey values
- GDP growth: 2019: WDI growth -6.3% bounded to -3.0% (the TFP calibration cannot follow large one-year shocks)
- GDP growth: 2020: WDI growth -7.8% bounded to -3.0% (the TFP calibration cannot follow large one-year shocks)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 5544 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 6.3% scaled 0.8 / 1.3 / 1.1 by type
```

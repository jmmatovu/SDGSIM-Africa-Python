# SDGSIM Mali (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Mali, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Mali and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Mali", ["health+"]); S.results("Mali", rid, "macro")` (see API.md of the
  master folder).
* Every simulation run is followed by the microsimulation (micro database: persons).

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
Mali SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM mli: GDP at market prices 15365 US$ million (2017), 818 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.451, edusg 0.374, edutg 0.175
split admn: government share of output 0.999
split educ: government share of output 0.792
split heal: government share of output 0.860
tax revenue GTAP 13.9% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 13.3%
households: rural population share 0.729 (WDI 2017); urban/rural per-capita consumption 2.04 (survey EHCVM 2018/19 2018); rural share of consumption 0.569
h-rur: income 8193, consumption 6547, savings 1522 (18.6% of income)
h-urb: income 6700, consumption 4956, savings 1244 (18.6% of income)
SDGSIM SAM: 100 accounts, 1252 cells, max imbalance 0.000000
SDG u5mr: base 100.6 (2017), goal 50.3 (illustrative)
SDG matmr: base 453.0 (2017), goal 226.5 (illustrative)
SDG watar: base 76.4 (2017), goal 88.2 (illustrative)
SDG sanar: base 38.7 (2017), goal 69.3 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-ogas dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour: a-real has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (885 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 408; government transfers to households = 1% of GDP (154) - illustrative
- Transfers: government savings below 1% of GDP: additional budget support from abroad of 219 US$ mn (1.4% of GDP) instead of foreign savings
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.80, secondary labour 0.25, tertiary labour 0.10, capital 0.41 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (691 US$ mn, 4.5% of GDP), financed by government savings 154, foreign project loans 69 and domestic borrowing 468
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 7140 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 1.5% scaled 0.8 / 1.3 / 1.1 by type
```

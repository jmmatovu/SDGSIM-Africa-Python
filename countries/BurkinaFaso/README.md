# SDGSIM BurkinaFaso (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Burkina Faso, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Burkina Faso and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("BurkinaFaso", ["health+"]); S.results("BurkinaFaso", rid, "macro")` (see API.md of the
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
BurkinaFaso SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM bfa: GDP at market prices 13935 US$ million (2017), 801 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.618, edusg 0.236, edutg 0.146
split admn: government share of output 0.980
split educ: government share of output 0.886
split heal: government share of output 0.932
tax revenue GTAP 16.4% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 15.3%
households: rural population share 0.740 (WDI 2017); urban/rural per-capita consumption 2.94 (survey EHCVM 2018/19 2018); rural share of consumption 0.492
h-rur: income 6146, consumption 4547, savings 1489 (24.2% of income)
h-urb: income 6775, consumption 4694, savings 1642 (24.2% of income)
SDGSIM SAM: 101 accounts, 1214 cells, max imbalance 0.000000
SDG u5mr: base 94.1 (2017), goal 47.0 (illustrative)
SDG matmr: base 298.0 (2017), goal 149.0 (illustrative)
SDG watar: base 51.3 (2017), goal 75.7 (illustrative)
SDG sanar: base 24.7 (2017), goal 62.3 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-ogas dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour: a-real has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (417 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 268; government transfers to households = 1% of GDP (139) - illustrative
- Transfers: government savings below 1% of GDP: additional budget support from abroad of 184 US$ mn (1.3% of GDP) instead of foreign savings
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.81, secondary labour 0.25, tertiary labour 0.10, capital 0.38 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (725 US$ mn, 5.2% of GDP), financed by government savings 139, foreign project loans 72 and domestic borrowing 513
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 8529 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 4.7% scaled 0.8 / 1.3 / 1.1 by type
```

# SDGSIM Senegal (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Senegal, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Senegal and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Senegal", ["health+"]); S.results("Senegal", rid, "macro")` (see API.md of the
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
Senegal SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM sen: GDP at market prices 20997 US$ million (2017), 879 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.389, edusg 0.207, edutg 0.404
split admn: government share of output 0.806
split educ: government share of output 0.880
split heal: government share of output 0.979
tax revenue GTAP 22.8% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 15.9%
households: rural population share 0.521 (WDI 2017); urban/rural per-capita consumption 2.12 (survey EHCVM 2018/19 2018); rural share of consumption 0.339
h-rur: income 6450, consumption 5680, savings 598 (9.3% of income)
h-urb: income 12975, consumption 11084, savings 1203 (9.3% of income)
SDGSIM SAM: 101 accounts, 1293 cells, max imbalance 0.000000
SDG u5mr: base 49.4 (2017), goal 24.7 (illustrative)
SDG matmr: base 325.0 (2017), goal 162.5 (illustrative)
SDG watar: base 80.0 (2017), goal 90.0 (illustrative)
SDG sanar: base 55.1 (2017), goal 77.5 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-ogas dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour: a-real has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (2149 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 272; government transfers to households = 1% of GDP (210) - illustrative
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.57, secondary labour 0.25, tertiary labour 0.10, capital 0.22 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 31% of total investment (1883 US$ mn, 9.0% of GDP), financed by government savings 1607, foreign project loans 154 and domestic borrowing 123
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 4146 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 4.1% scaled 0.8 / 1.3 / 1.1 by type
```

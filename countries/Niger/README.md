# SDGSIM Niger (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Niger, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Niger and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Niger", ["health+"]); S.results("Niger", rid, "macro")` (see API.md of the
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
Niger SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM ner: GDP at market prices 11133 US$ million (2017), 763 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.541, edusg 0.198, edutg 0.261
split admn: government share of output 0.988
split educ: government share of output 0.811
split heal: government share of output 0.630
households: rural population share 0.835 (WDI 2017); urban/rural per-capita consumption 2.54 (survey EHCVM 2018/19 2018); rural share of consumption 0.666
h-rur: income 7035, consumption 4878, savings 2099 (29.8% of income)
h-urb: income 3816, consumption 2448, savings 1139 (29.8% of income)
SDGSIM SAM: 102 accounts, 1199 cells, max imbalance 0.000000
SDG u5mr: base 123.1 (2017), goal 61.5 (illustrative)
SDG matmr: base 433.0 (2017), goal 216.5 (illustrative)
SDG watar: base 48.7 (2017), goal 74.3 (illustrative)
SDG sanar: base 13.3 (2017), goal 56.6 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-elec dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Government services: government health services raised from 0.8% to 0.9% of GDP (half of WDI SH.XPD.GHED.GD.ZS 2017 1.9%), moved from other government services (GTAP books part of public health spending under public administration)
- Labour: a-ogas has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (264 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 367; government transfers to households = 1% of GDP (111) - illustrative
- Direct taxes: no WDI tax revenue data: GTAP taxes kept
- Transfers: government savings below 1% of GDP: additional budget support from abroad of 450 US$ mn (4.0% of GDP) instead of foreign savings
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.92, secondary labour 0.25, tertiary labour 0.10, capital 0.49 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (660 US$ mn, 5.9% of GDP), financed by government savings 111, foreign project loans 66 and domestic borrowing 483
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- GDP growth: 2022: WDI growth 12.2% bounded to 12.0% (the TFP calibration cannot follow large one-year shocks)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 7997 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 0.6% scaled 0.8 / 1.3 / 1.1 by type
```

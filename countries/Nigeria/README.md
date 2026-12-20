# SDGSIM Nigeria (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Nigeria, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Nigeria and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Nigeria", ["health+"]); S.results("Nigeria", rid, "macro")` (see API.md of the
  master folder).
* Every simulation run is followed by the microsimulation (micro database: households).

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
Nigeria SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM nga: GDP at market prices 375541 US$ million (2017), 750 cells
split admn: government share of output 0.857
split educ: government share of output 0.607
split heal: government share of output 0.619
households: rural population share 0.427 (WDI 2017); urban/rural per-capita consumption 1.65 (survey NLSS 2018/19 2018); rural share of consumption 0.310
NOTE capital share of rural households at its bound (0.05): savings rates differ by group
h-rur: income 122192, consumption 94986, savings 24818 (20.3% of income)
h-urb: income 267250, consumption 211042, savings 46657 (17.5% of income)
SDGSIM SAM: 102 accounts, 1163 cells, max imbalance 0.000000
SDG u5mr: base 117.2 (2017), goal 58.6 (illustrative)
SDG matmr: base 1142.0 (2017), goal 571.0 (illustrative)
SDG watar: base 71.4 (2017), goal 85.7 (illustrative)
SDG sanar: base 41.2 (2017), goal 70.6 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Re-exports: c-petr: exports reduced by 128.8 US$ mn (re-exports netted against imports)
- Education split: government education spending by level 0.45/0.35/0.20 (no WDI data)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour: a-cons has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour: a-ogas has (almost) no labour payments in GTAP: labour set to 5% of value added
- Capital: a-busi has (almost) no capital payments in GTAP: capital set to 5% of value added
- Capital: a-edung has (almost) no capital payments in GTAP: capital set to 5% of value added
- Capital: a-healthng has (almost) no capital payments in GTAP: capital set to 5% of value added
- Capital: a-osrv has (almost) no capital payments in GTAP: capital set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (22037 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 1007; government transfers to households = 1% of GDP (3755) - illustrative
- Direct taxes: no WDI tax revenue data: GTAP taxes kept
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.47, secondary labour 0.25, tertiary labour 0.10, capital 0.05 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (14053 US$ mn, 3.7% of GDP), financed by government savings 4270, foreign project loans 1405 and domestic borrowing 8377
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- GDP growth: 2020: WDI growth -6.4% bounded to -3.0% (the TFP calibration cannot follow large one-year shocks)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 90906 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 4.8% scaled 0.8 / 1.3 / 1.1 by type
```

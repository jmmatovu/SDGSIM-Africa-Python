# SDGSIM Algeria (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Algeria, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Algeria and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Algeria", ["health+"]); S.results("Algeria", rid, "macro")` (see API.md of the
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
Algeria SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM dza: GDP at market prices 169520 US$ million (2017), 782 cells
split admn: government share of output 0.999
split educ: government share of output 0.999
split heal: government share of output 0.999
households: rural population share 0.287 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.167
NOTE capital share of rural households at its bound (0.05): savings rates differ by group
h-rur: income 33163, consumption 11670, savings 13329 (40.2% of income)
h-urb: income 120096, consumption 58050, savings 29391 (24.5% of income)
SDGSIM SAM: 101 accounts, 1238 cells, max imbalance 0.000000
SDG u5mr: base 24.0 (2017), goal 12.0 (illustrative)
SDG matmr: base 77.0 (2017), goal 38.5 (illustrative)
SDG watar: base 91.7 (2017), goal 95.9 (illustrative)
SDG sanar: base 86.5 (2017), goal 93.2 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-fish dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-omnf dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Re-exports: c-fish: exports reduced by 8.3 US$ mn (re-exports netted against imports)
- Education split: government education spending by level 0.45/0.35/0.20 (no WDI data)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Government services: government education services raised from 2.8% to 2.9% of GDP (half of WDI SE.XPD.TOTL.GD.ZS 2017 5.7%), moved from other government services (GTAP books part of public education spending under public administration)
- Labour: a-ogas has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour: a-real has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (1792 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 52; government transfers to households = 1% of GDP (1695) - illustrative
- Direct taxes: no WDI tax revenue data: GTAP taxes kept
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.32, secondary labour 0.25, tertiary labour 0.10, capital 0.05 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 47% of total investment (31470 US$ mn, 18.6% of GDP), financed by government savings 28464, foreign project loans 1670 and domestic borrowing 1336
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2011; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2011 (rural 0.9 x) - replace with survey values
- GDP growth: 2020: WDI growth -5.0% bounded to -3.0% (the TFP calibration cannot follow large one-year shocks)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 12361 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 12.0% scaled 0.8 / 1.3 / 1.1 by type
```

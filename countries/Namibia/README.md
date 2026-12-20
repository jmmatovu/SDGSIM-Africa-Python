# SDGSIM Namibia (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Namibia, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Namibia and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Namibia", ["health+"]); S.results("Namibia", rid, "macro")` (see API.md of the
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
Namibia SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM nam: GDP at market prices 12802 US$ million (2017), 819 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.204, edusg 0.185, edutg 0.611
split admn: government share of output 0.967
split educ: government share of output 0.827
split heal: government share of output 0.899
tax revenue GTAP 23.2% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 31.3%
households: rural population share 0.532 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.362
h-rur: income 3963, consumption 3239, savings 191 (4.8% of income)
h-urb: income 8230, consumption 5702, savings 396 (4.8% of income)
SDGSIM SAM: 100 accounts, 1200 cells, max imbalance 0.000000
SDG u5mr: base 49.8 (2017), goal 24.9 (illustrative)
SDG matmr: base 213.0 (2017), goal 106.5 (illustrative)
SDG watar: base 83.8 (2017), goal 91.9 (illustrative)
SDG sanar: base 36.1 (2017), goal 68.0 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-ocrp dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-ogas dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Re-exports: c-ocrp: exports reduced by 4.1 US$ mn (re-exports netted against imports)
- Re-exports: c-petr: exports reduced by 0.3 US$ mn (re-exports netted against imports)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour: a-real has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (48 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 57; government transfers to households = 1% of GDP (128) - illustrative
- Direct taxes: household direct taxes raised by 1039 US$ mn (8.1% of GDP) so that total tax revenue matches WDI (GTAP covers few income taxes)
- Transfers: household savings below 5% of income: additional private transfers from abroad of 464 US$ mn (3.6% of GDP) instead of foreign savings
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.59, secondary labour 0.25, tertiary labour 0.10, capital 0.14 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 35% of total investment (798 US$ mn, 6.2% of GDP), financed by government savings 695, foreign project loans 57 and domestic borrowing 45
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2015; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2015 (rural 0.9 x) - replace with survey values
- GDP growth: 2020: WDI growth -8.1% bounded to -3.0% (the TFP calibration cannot follow large one-year shocks)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 947 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 21.7% scaled 0.8 / 1.3 / 1.1 by type
```

# SDGSIM CentralAfricanRep (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Central African Republic, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Central African Republic and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("CentralAfricanRep", ["health+"]); S.results("CentralAfricanRep", rid, "macro")` (see API.md of the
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
CentralAfricanRep SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM caf: GDP at market prices 2065 US$ million (2017), 713 cells
split admn: government share of output 0.974
split educ: government share of output 0.912
split heal: government share of output 0.882
tax revenue GTAP 8.5% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 7.1%
households: rural population share 0.592 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.420
NOTE capital share of rural households at its bound (0.05): savings rates differ by group
h-rur: income 810, consumption 633, savings 172 (21.3% of income)
h-urb: income 1131, consumption 873, savings 240 (21.2% of income)
SDGSIM SAM: 101 accounts, 1129 cells, max imbalance 0.000000
SDG u5mr: base 155.2 (2017), goal 77.6 (illustrative)
SDG matmr: base 1093.0 (2017), goal 546.5 (illustrative)
SDG watar: base 40.2 (2017), goal 70.1 (illustrative)
SDG sanar: base 15.2 (2017), goal 57.6 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Simulation period: the model is solved 2017-2035 (it did not solve up to 2040 with this dataset); use Simulation years to try a later final year after improving the data
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-text dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Re-exports: c-mach: exports reduced by 0.2 US$ mn (re-exports netted against imports)
- Re-exports: c-text: exports reduced by 3.4 US$ mn (re-exports netted against imports)
- Education split: government education spending by level 0.45/0.35/0.20 (no WDI data)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour: a-real has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT None (0 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 103; government transfers to households = 1% of GDP (21) - illustrative
- Transfers: government savings below 1% of GDP: additional budget support from abroad of 18 US$ mn (0.9% of GDP) instead of foreign savings
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.65, secondary labour 0.25, tertiary labour 0.10, capital 0.05 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (110 US$ mn, 5.3% of GDP), financed by government savings 21, foreign project loans 11 and domestic borrowing 78
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Exports: c-mach: exports reduced by 4.4 US$ mn to 90% of domestic output
- Exports: c-omin: exports reduced by 0.3 US$ mn to 90% of domestic output
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2021; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2021 (rural 0.9 x) - replace with survey values
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 1794 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 5.8% scaled 0.8 / 1.3 / 1.1 by type
```

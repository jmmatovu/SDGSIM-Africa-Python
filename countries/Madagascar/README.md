# SDGSIM Madagascar (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Madagascar, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Madagascar and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Madagascar", ["health+"]); S.results("Madagascar", rid, "macro")` (see API.md of the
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
Madagascar SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM mdg: GDP at market prices 13176 US$ million (2017), 924 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.710, edusg 0.290, edutg 0.000
split admn: government share of output 0.972
split educ: government share of output 0.985
split heal: government share of output 0.976
tax revenue GTAP 5.7% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 10.0%
households: rural population share 0.703 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.542
h-rur: income 6750, consumption 4733, savings 1840 (27.3% of income)
h-urb: income 6464, consumption 3994, savings 1762 (27.3% of income)
SDGSIM SAM: 100 accounts, 1368 cells, max imbalance 0.000000
SDG u5mr: base 64.9 (2017), goal 32.5 (illustrative)
SDG matmr: base 469.0 (2017), goal 234.5 (illustrative)
SDG watar: base 49.9 (2017), goal 74.9 (illustrative)
SDG sanar: base 12.1 (2017), goal 56.1 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-ogas dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Re-exports: c-hotl: exports reduced by 7.5 US$ mn (re-exports netted against imports)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (343 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 234; government transfers to households = 1% of GDP (132) - illustrative
- Direct taxes: household direct taxes raised by 564 US$ mn (4.3% of GDP) so that total tax revenue matches WDI (GTAP covers few income taxes)
- Transfers: government savings below 1% of GDP: additional budget support from abroad of 673 US$ mn (5.1% of GDP) instead of foreign savings
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.77, secondary labour 0.25, tertiary labour 0.10, capital 0.32 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (553 US$ mn, 4.2% of GDP), financed by government savings 132, foreign project loans 55 and domestic borrowing 366
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Exports: c-hotl: exports reduced by 66.9 US$ mn to 90% of domestic output
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2021; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2021 (rural 0.9 x) - replace with survey values
- GDP growth: 2020: WDI growth -7.1% bounded to -3.0% (the TFP calibration cannot follow large one-year shocks)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 13481 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 2.1% scaled 0.8 / 1.3 / 1.1 by type
```

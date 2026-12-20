# SDGSIM Ghana (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Ghana, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Ghana and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Ghana", ["health+"]); S.results("Ghana", rid, "macro")` (see API.md of the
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
Ghana SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM gha: GDP at market prices 60350 US$ million (2017), 811 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.282, edusg 0.481, edutg 0.237
split admn: government share of output 0.812
split educ: government share of output 0.536
split heal: government share of output 0.635
tax revenue GTAP 18.1% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 11.6%
households: rural population share 0.453 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.293
NOTE capital share of rural households at its bound (0.05): savings rates differ by group
h-rur: income 18543, consumption 13914, savings 4093 (22.1% of income)
h-urb: income 37768, consumption 33601, savings 2021 (5.4% of income)
SDGSIM SAM: 102 accounts, 1212 cells, max imbalance 0.000000
SDG u5mr: base 48.2 (2017), goal 24.1 (illustrative)
SDG matmr: base 287.0 (2017), goal 143.5 (illustrative)
SDG watar: base 82.7 (2017), goal 91.3 (illustrative)
SDG sanar: base 22.9 (2017), goal 61.5 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Re-exports: c-petr: exports reduced by 8.0 US$ mn (re-exports netted against imports)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Government services: government education services raised from 1.3% to 1.8% of GDP (half of WDI SE.XPD.TOTL.GD.ZS 2017 3.5%), moved from other government services (GTAP books part of public education spending under public administration)
- Labour: a-ogas has (almost) no labour payments in GTAP: labour set to 5% of value added
- Capital: a-ogas has (almost) no capital payments in GTAP: capital set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (3536 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 379; government transfers to households = 1% of GDP (604) - illustrative
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.50, secondary labour 0.25, tertiary labour 0.10, capital 0.05 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 57% of total investment (6826 US$ mn, 11.3% of GDP), financed by government savings 6289, foreign project loans 298 and domestic borrowing 239
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2016; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2016 (rural 0.9 x) - replace with survey values
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 12411 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 3.4% scaled 0.8 / 1.3 / 1.1 by type
```

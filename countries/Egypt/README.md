# SDGSIM Egypt (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Egypt, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Egypt and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Egypt", ["health+"]); S.results("Egypt", rid, "macro")` (see API.md of the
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
Egypt SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM egy: GDP at market prices 235739 US$ million (2017), 952 cells
split admn: government share of output 0.770
split educ: government share of output 0.356
split heal: government share of output 0.598
tax revenue GTAP -0.3% of GDP; WDI GC.TAX.TOTL.GD.ZS 2015 12.5%
households: rural population share 0.576 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.404
h-rur: income 102170, consumption 84722, savings 8713 (8.5% of income)
h-urb: income 174827, consumption 124978, savings 14909 (8.5% of income)
SDGSIM SAM: 101 accounts, 1458 cells, max imbalance 0.000000
SDG u5mr: base 25.6 (2017), goal 12.8 (illustrative)
SDG matmr: base 21.0 (2017), goal 10.5 (illustrative)
SDG watar: base 97.8 (2017), goal 98.9 (illustrative)
SDG sanar: base 95.6 (2017), goal 97.8 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-frst dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Education split: government education spending by level 0.45/0.35/0.20 (no WDI data)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour: a-ogas has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (24737 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 10; government transfers to households = 1% of GDP (2357) - illustrative
- Direct taxes: household direct taxes raised by 30241 US$ mn (12.8% of GDP) so that total tax revenue matches WDI (GTAP covers few income taxes)
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.63, secondary labour 0.25, tertiary labour 0.10, capital 0.31 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (8815 US$ mn, 3.7% of GDP), financed by government savings 3151, foreign project loans 3395 and domestic borrowing 2269
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2021; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2017 (rural 0.9 x) - replace with survey values
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 30715 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 11.8% scaled 0.8 / 1.3 / 1.1 by type
```

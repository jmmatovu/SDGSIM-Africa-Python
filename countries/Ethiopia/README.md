# SDGSIM Ethiopia (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Ethiopia, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Ethiopia and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Ethiopia", ["health+"]); S.results("Ethiopia", rid, "macro")` (see API.md of the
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
Ethiopia SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM eth: GDP at market prices 81777 US$ million (2017), 773 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.294, edusg 0.194, edutg 0.512
split admn: government share of output 0.951
split educ: government share of output 0.794
split heal: government share of output 0.882
tax revenue GTAP 14.2% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 7.6%
households: rural population share 0.797 (WDI 2017); urban/rural per-capita consumption 1.89 (survey ESS Wave 4 2018/19 2018); rural share of consumption 0.675
h-rur: income 48325, consumption 38264, savings 9718 (20.1% of income)
h-urb: income 24805, consumption 18443, savings 4988 (20.1% of income)
SDGSIM SAM: 100 accounts, 1197 cells, max imbalance 0.000000
SDG u5mr: base 58.4 (2017), goal 29.2 (illustrative)
SDG matmr: base 327.0 (2017), goal 163.5 (illustrative)
SDG watar: base 45.1 (2017), goal 72.6 (illustrative)
SDG sanar: base 8.0 (2017), goal 54.0 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Government services: government education services raised from 1.9% to 2.7% of GDP (half of WDI SE.XPD.TOTL.GD.ZS 2017 5.5%), moved from other government services (GTAP books part of public education spending under public administration)
- Labour: a-fish has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour: a-frst has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour: a-real has (almost) no labour payments in GTAP: labour set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (393 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 1237; government transfers to households = 1% of GDP (818) - illustrative
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.88, secondary labour 0.25, tertiary labour 0.10, capital 0.62 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 27% of total investment (8846 US$ mn, 10.8% of GDP), financed by government savings 2529, foreign project loans 5662 and domestic borrowing 655
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 47740 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 2.7% scaled 0.8 / 1.3 / 1.1 by type
```

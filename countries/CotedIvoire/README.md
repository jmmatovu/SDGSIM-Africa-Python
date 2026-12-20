# SDGSIM CotedIvoire (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Cote d'Ivoire, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Cote d'Ivoire and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("CotedIvoire", ["health+"]); S.results("CotedIvoire", rid, "macro")` (see API.md of the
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
CotedIvoire SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM civ: GDP at market prices 51464 US$ million (2017), 828 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.408, edusg 0.324, edutg 0.268
split admn: government share of output 0.952
split educ: government share of output 0.815
split heal: government share of output 0.454
tax revenue GTAP 14.4% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 11.8%
households: rural population share 0.496 (WDI 2017); urban/rural per-capita consumption 1.86 (survey EHCVM 2018/19 2018); rural share of consumption 0.346
h-rur: income 15709, consumption 12195, savings 3357 (21.4% of income)
h-urb: income 30083, consumption 23026, savings 6428 (21.4% of income)
SDGSIM SAM: 103 accounts, 1253 cells, max imbalance 0.000000
SDG u5mr: base 80.5 (2017), goal 40.2 (illustrative)
SDG matmr: base 465.0 (2017), goal 232.5 (illustrative)
SDG watar: base 75.0 (2017), goal 87.5 (illustrative)
SDG sanar: base 33.9 (2017), goal 67.0 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (308 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 249; government transfers to households = 1% of GDP (515) - illustrative
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.55, secondary labour 0.25, tertiary labour 0.10, capital 0.17 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (2589 US$ mn, 5.0% of GDP), financed by government savings 1910, foreign project loans 259 and domestic borrowing 420
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 10180 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 3.3% scaled 0.8 / 1.3 / 1.1 by type
```

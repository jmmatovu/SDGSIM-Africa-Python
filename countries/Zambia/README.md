# SDGSIM Zambia (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Zambia, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Zambia and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Zambia", ["health+"]); S.results("Zambia", rid, "macro")` (see API.md of the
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
Zambia SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM zmb: GDP at market prices 25788 US$ million (2017), 768 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.676, edusg 0.234, edutg 0.090
split admn: government share of output 0.955
split educ: government share of output 0.820
split heal: government share of output 0.894
tax revenue GTAP 10.2% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 15.2%
households: rural population share 0.573 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.401
h-rur: income 9057, consumption 4566, savings 3956 (43.7% of income)
h-urb: income 15898, consumption 6813, savings 6944 (43.7% of income)
SDGSIM SAM: 102 accounts, 1169 cells, max imbalance 0.000000
SDG u5mr: base 55.2 (2017), goal 27.6 (illustrative)
SDG matmr: base 141.0 (2017), goal 70.5 (illustrative)
SDG watar: base 65.9 (2017), goal 83.0 (illustrative)
SDG sanar: base 32.7 (2017), goal 66.3 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-omnf dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Re-exports: c-omnf: exports reduced by 39.4 US$ mn (re-exports netted against imports)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Capital: a-busi has (almost) no capital payments in GTAP: capital set to 5% of value added
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (94 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 312; government transfers to households = 1% of GDP (258) - illustrative
- Direct taxes: household direct taxes raised by 1291 US$ mn (5.0% of GDP) so that total tax revenue matches WDI (GTAP covers few income taxes)
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.63, secondary labour 0.25, tertiary labour 0.10, capital 0.15 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (2351 US$ mn, 9.1% of GDP), financed by government savings 644, foreign project loans 235 and domestic borrowing 1471
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Exports: c-metl: exports reduced by 101.7 US$ mn to 90% of domestic output
- Exports: c-omnf: exports without domestic output removed
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2015; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2015 (rural 0.9 x) - replace with survey values
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 5669 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 4.5% scaled 0.8 / 1.3 / 1.1 by type
- Education: c-edusg enrolment missing in WDI: 1395 thousand assumed
```

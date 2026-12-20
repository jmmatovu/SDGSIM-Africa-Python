# SDGSIM Botswana (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Botswana, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Botswana and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Botswana", ["health+"]); S.results("Botswana", rid, "macro")` (see API.md of the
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
Botswana SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM bwa: GDP at market prices 16087 US$ million (2017), 734 cells
split admn: government share of output 0.967
split educ: government share of output 0.669
split heal: government share of output 0.716
tax revenue GTAP 12.6% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 23.9%
households: rural population share 0.341 (WDI 2017); urban/rural per-capita consumption 2.00 (assumption); rural share of consumption 0.205
h-rur: income 3175, consumption 1408, savings 1135 (35.8% of income)
h-urb: income 12423, consumption 5451, savings 4442 (35.8% of income)
SDGSIM SAM: 99 accounts, 1141 cells, max imbalance 0.000000
SDG u5mr: base 42.1 (2017), goal 21.1 (illustrative)
SDG matmr: base 46.0 (2017), goal 23.0 (illustrative)
SDG watar: base 89.8 (2017), goal 94.9 (illustrative)
SDG sanar: base 68.6 (2017), goal 84.3 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Sectors: a-fish dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-ocrp dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Sectors: a-petr dropped (value added below 0.05% of GDP in GTAP); its supply is imported
- Education split: government education spending by level 0.45/0.35/0.20 (no WDI data)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Government services: government education services raised from 3.9% to 3.9% of GDP (half of WDI SE.XPD.TOTL.GD.ZS 2017 7.8%), moved from other government services (GTAP books part of public education spending under public administration)
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (39 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 31; government transfers to households = 1% of GDP (161) - illustrative
- Direct taxes: household direct taxes raised by 1830 US$ mn (11.4% of GDP) so that total tax revenue matches WDI (GTAP covers few income taxes)
- Transfers: government savings below 1% of GDP: additional budget support from abroad of 1168 US$ mn (7.3% of GDP) instead of foreign savings
- Rural / urban households: urban per-capita consumption = 2.0 x rural; food budget shares 0.60 rural, 0.45 urban (no household survey)
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.37, secondary labour 0.25, tertiary labour 0.10, capital 0.08 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: public investment = 25% of total investment (989 US$ mn, 6.2% of GDP), financed by government savings 161, foreign project loans 99 and domestic borrowing 730
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Poverty: no household survey: WDI SI.POV.NAHC (national line) 2015; rural = 1.3 x national, urban residual; Gini WDI SI.POV.GINI 2015 (rural 0.9 x) - replace with survey values
- GDP growth: 2020: WDI growth -8.7% bounded to -3.0% (the TFP calibration cannot follow large one-year shocks)
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 940 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 19.7% scaled 0.8 / 1.3 / 1.1 by type
```

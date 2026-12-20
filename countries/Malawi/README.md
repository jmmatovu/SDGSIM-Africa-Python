# SDGSIM Malawi (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Malawi, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Malawi and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("Malawi", ["health+"]); S.results("Malawi", rid, "macro")` (see API.md of the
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
Malawi SDGSIM dataset (base year 2017) - build log

GTAP 11b SAM mwi: GDP at market prices 8878 US$ million (2017), 671 cells
government education split from WDI SE.XPD.PRIM/SECO/TERT.ZS: edupg 0.459, edusg 0.300, edutg 0.241
split admn: government share of output 0.985
split educ: government share of output 0.943
split heal: government share of output 0.947
tax revenue GTAP 15.3% of GDP; WDI GC.TAX.TOTL.GD.ZS 2017 12.2%
households: rural population share 0.840 (WDI 2017); urban/rural per-capita consumption 3.14 (survey IHS4 2016/17 2016); rural share of consumption 0.626
h-rur: income 5881, consumption 5468, savings 251 (4.3% of income)
h-urb: income 4081, consumption 3261, savings 174 (4.3% of income)
SDGSIM SAM: 97 accounts, 1015 cells, max imbalance 0.000000
SDG u5mr: base 53.8 (2017), goal 26.9 (illustrative)
SDG matmr: base 284.0 (2017), goal 142.0 (illustrative)
SDG watar: base 67.5 (2017), goal 83.8 (illustrative)
SDG sanar: base 38.5 (2017), goal 69.2 (illustrative)

ASSUMPTIONS (shown in red in the workbooks)
- Robust build: second attempt: sectors below 0.3% of GDP dropped and long-run growth capped at 5% (the first build did not solve over the whole period)
- Simulation period: the model is solved 2017-2035 (it did not solve up to 2040 with this dataset); use Simulation years to try a later final year after improving the data
- Sectors: a-busi dropped (value added below 0.30% of GDP in GTAP); its supply is imported
- Sectors: a-mach dropped (value added below 0.30% of GDP in GTAP); its supply is imported
- Sectors: a-metl dropped (value added below 0.30% of GDP in GTAP); its supply is imported
- Sectors: a-ogas dropped (value added below 0.30% of GDP in GTAP); its supply is imported
- Sectors: a-omnf dropped (value added below 0.30% of GDP in GTAP); its supply is imported
- Sectors: a-petr dropped (value added below 0.30% of GDP in GTAP); its supply is imported
- Re-exports: c-busi: exports reduced by 3.8 US$ mn (re-exports netted against imports)
- Re-exports: c-mach: exports reduced by 13.1 US$ mn (re-exports netted against imports)
- Re-exports: c-metl: exports reduced by 9.9 US$ mn (re-exports netted against imports)
- Re-exports: c-ogas: exports reduced by 0.4 US$ mn (re-exports netted against imports)
- Re-exports: c-omnf: exports reduced by 0.6 US$ mn (re-exports netted against imports)
- Government services by function: public administration (GTAP osg) bought by government split into transport 0.10, water 0.03, agriculture 0.05, energy 0.04 and other government 0.78 (no functional budget data)
- Labour by education: GTAP skilled labour split into f-labs (secondary) and f-labt (tertiary): tertiary share 0.55 in government, education, health, finance, communication and business services, 0.30 elsewhere; GTAP unskilled labour = f-labn (no or primary education)
- Transfers: remittances = WDI BX.TRF.PWKR.CD.DT 2017 (79 US$ mn); budget grants = 30% of net ODA (WDI DT.ODA.ODAT.CD 2017) = 444; government transfers to households = 1% of GDP (89) - illustrative
- Transfers: household savings below 5% of income: additional private transfers from abroad of 1457 US$ mn (16.4% of GDP) instead of foreign savings
- Rural / urban households: factor income shares of rural households: land 0.90, unskilled labour 0.92, secondary labour 0.25, tertiary labour 0.10, capital 0.36 (capital share solved so that both groups save the same share of income); remittances 40% rural; direct taxes 20% rural
- Government investment: government savings exceed 60% of total investment: 10 US$ mn (0.1% of GDP) transferred to households instead
- Government investment: public investment = 60% of total investment (798 US$ mn, 9.0% of GDP), financed by government savings 738, foreign project loans 33 and domestic borrowing 27
- Public investment by function: shares: inftrns 0.38, infenr 0.14, infwat 0.07, infagr 0.06, healthg 0.07, edupg 0.06, edusg 0.05, edutg 0.03, ogov 0.14 (typical African public investment programmes; replace with the country's capital budget)
- Exports: c-mach: exports without domestic output removed
- Exports: c-metl: exports without domestic output removed
- Exports: c-omnf: exports without domestic output removed
- Labour by education: employment by type from GTAP wage bills with relative wages 1 / 2.5 / 5 (none-primary / secondary / tertiary) and the WDI labour force 6338 thousand; unemployment rates from WDI SL.UEM.TOTL.ZS 5.0% scaled 0.8 / 1.3 / 1.1 by type
```

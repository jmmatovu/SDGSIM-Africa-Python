# SDGSIM SierraLeone (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for Sierra Leone, base year 2017: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of Sierra Leone and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("SierraLeone", ["health+"]); S.results("SierraLeone", rid, "macro")` (see API.md of the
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
Sierra Leone SDGSIM dataset - build log

SL SAM: 108 accounts, 44 sectors
government education split (budget 2018-19): primary 0.440 secondary 0.360 tertiary 0.200
government administration split (recurrent 2017-19): water 0.007 transport/works 0.099 agriculture 0.035 energy 0.042 other 0.817
split admn: government share of output 0.983 (gov purchases 1451138 of output 1475953)
split educ: government share of output 0.393 (gov purchases 940543 of output 2394532)
split heal: government share of output 0.446 (gov purchases 297270 of output 666910)
public investment shares (capital budget 2017-19, with minimum shares): inftrns 0.618, infwat 0.053, infagr 0.030, infenr 0.119, healthg 0.040, edupg 0.035, edusg 0.030, edutg 0.015, ogov 0.059
SDGSIM SAM: 131 accounts, 1045 nonzero cells, max imbalance 0.000000
SDG u5mr: base 117.0 (2017), goal 58.5 (illustrative)
SDG matmr: base 578.0 (2017), goal 289.0 (illustrative)
SDG watar: base 59.9 (2017), goal 80.0 (illustrative)
SDG sanar: base 18.3 (2017), goal 59.2 (illustrative)
written F:\CGE-MAMS\SDGSIM\SDGSIM-SierraLeone\datasets\SierraLeone2017\sln-general-data.xlsx (117 symbols)
written F:\CGE-MAMS\SDGSIM\SDGSIM-SierraLeone\datasets\SierraLeone2017\sln-sdg-data.xlsx (31 symbols)

ASSUMPTIONS (shown in red in the workbooks)
- Sector aggregation: cotton, flowers, tea, tobacco and coffee/cocoa merged into export crops (expc); fertiliser into chemicals; R&D into other services (very small or export-only sectors)
- Labour split: Skilled labour income split into f-labs (secondary) / f-labt (tertiary): tertiary share 0.55 in education, health, administration, finance, communication and business services, 0.30 elsewhere; self-employed and unskilled labour -> f-labn (no or primary education)
- Education split: tertiary share of government education spending set to 0.20
- Education split: primary share of basic & senior secondary (MBSSE) spending = 0.55 (placeholder: replace with MBSSE programme budget primary vs secondary)
- Enterprises: the SAM enterprise account is removed: capital income is paid directly to households, and enterprise direct tax and dividends to government are recorded as government capital income
- Government investment: public investment = government savings in the SAM + foreign project financing (15% of foreign savings) + domestic borrowing (2% of total investment) = 1636472 (32.6% of total investment)
- Public investment by function: share of healthg raised from 0.001 to 0.040 (domestic capital budget excludes most donor-financed projects)
- Public investment by function: share of edupg raised from 0.004 to 0.035 (domestic capital budget excludes most donor-financed projects)
- Public investment by function: share of edusg raised from 0.003 to 0.030 (domestic capital budget excludes most donor-financed projects)
- Public investment by function: share of edutg raised from 0.004 to 0.015 (domestic capital budget excludes most donor-financed projects)
- Public investment by function: share of infagr raised from 0.011 to 0.030 (domestic capital budget excludes most donor-financed projects)
- Labour by education: employment shares f-labn/f-labs/f-labt = 0.76/0.19/0.05 (illustrative; ILOSTAT 2018 labour force by education 87.8/10.7/1.5%) - replace with SLIHS 2018 / LFS microdata
```

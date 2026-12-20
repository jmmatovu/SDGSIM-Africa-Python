# SDGSIM-Africa-Python

SDGSIM (MAMS — Maquette for MDG/SDG Simulations — with the SDG module) for 39 African countries in pure Python, with
SDGSIM Studio, a Dash web application that replaces the Excel app. The model is a translation of the GAMS model and data
of the SDGSIM-Africa Excel apps (`SDGSIM-Africa/<Country>`), validated against their GAMS results.

* Only Python code; no GAMS, Julia, R, VBA or batch files. Input data are the Excel workbooks of the Excel apps.
* Year-by-year mixed complementarity problems (the GAMS MCP model of each year), solved by a semismooth Newton method
  (Fischer-Burmeister, sparse LU, line search, Levenberg-Marquardt fallback), residual tolerance 1e-9.
* Same calibration sequence as the Excel app: SAM balancing (cross entropy), parameter calibration, TFP calibrated to
  the GDP growth targets, reference path; the simulations start from it.
* Microsimulation after every run (household survey where available, otherwise synthetic households).

## Quick start

```
python -m pip install -r requirements.txt
python start_app.py                 # SDGSIM Studio at http://127.0.0.1:8060 (all countries)
python run_base.py Uganda           # calibration of one country (no argument: all countries)
```

In Python:

```python
import sdgsim as S
S.countries()                                      # 39 countries
rid = S.run("Uganda", ["health+", "edu+"])         # base + scenarios -> countries/Uganda/results/<rid>/
S.results("Uganda", rid, "macro")                  # pandas DataFrame
```

The interface (functions, scenarios.json, settings.json, result files) is described in [API.md](API.md).

Every country folder `countries/<Country>/` is also a self-contained package (model, app, data, scenarios, reference
results) that can be copied on its own: `python start_app.py` inside it opens the app for that country.

## SDGSIM Studio pages

Home (country choice and overview), Data (SAM, workbook symbols), Years (simulation and report years), Scenarios
(manager), Shock designer (shocks, matrix of items by year), Run (progress monitor), Results (tables, charts, dashboard,
scenario comparison, downloads), Microsimulation, Calibration, Help.

## Distributive analysis (DASP)

After every microsimulation the simulated households are analysed with the methods of DASP (Distributive Analysis Stata Package, Araar and Duclos; R port `daspr` 0.1.0, GPL-3): 47 analyses in 12 modules - inequality, poverty, curves, decomposition, dominance, polarization, pro-poor growth, targeting, poverty elasticities, progressivity and incidence, tools, multidimensional - each with chart, table, standard errors where the method provides them, and an Excel report. App page **Distribution (DASP)**; code `sdgsim/dasp.py`, `sdgsim/dasp_report.py`; functions `run_dasp`, `dasp_results`. Files `dasp_*.csv` and `SDGSIM-DASP-<run>.xlsx` in `results/<run_id>/microsim/`. Analyses that need regions, income sources or a second scenario are listed only where these exist. Standard errors cover sampling only, without survey clusters and model uncertainty. See [docs/SDGSIM-DASP-Guide.pdf](docs/SDGSIM-DASP-Guide.pdf).

## Folders

| folder | content |
|---|---|
| `sdgsim/` | model package (data, calibration, model equations, MCP solver, dynamics, scenarios, poverty, microsimulation, reports, API) |
| `app/` | SDGSIM Studio (Dash) |
| `builder/` | data pipeline: GTAP 11b SAM -> SDGSIM SAM, WDI, household surveys, input workbooks, example scenarios, packaging |
| `countries/` | one package per country |
| `test/` | validation against the GAMS results of the Excel apps; app smoke test |

## Validation

`python test/validate.py` (Uganda: base path and the 12 example scenarios), `python test/validate.py all` (base path of
all countries). The reference values in `test/reference/` were extracted with gdxdump from the GAMS results of the Excel
apps (`defaults.gdx`, `rep1-disp-gdx.gdx`). Results: `test/validation_<Country>.csv`, `test/validation_summary.csv`.

## Rebuilding the data

```
cd builder
python download_wdi.py                  # WDI indicators
python pipeline.py all                  # datasets -> calibration -> example scenarios
python package_countries.py all         # self-contained country folders
python summarize.py                     # builder/overview/
```
GTAP 11b is read from `D:\EDIP\Data\MRIO\GTAP` (read only); survey and WDI inputs from `SDGSIM-Africa/data` (or
`SDGSIM_BUILDER_DATA`).

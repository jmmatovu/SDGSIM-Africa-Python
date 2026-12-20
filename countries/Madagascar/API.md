# SDGSIM-Africa-Python — architecture and interface contract

Pure-Python re-implementation of SDGSIM (MAMS with the SDG module) for 39 African countries (38 GTAP countries + Sierra
Leone), translated from the GAMS model and data of the SDGSIM-Africa Excel apps (`SDGSIM-Africa/<Country>/model`,
`datasets/<Country>2017`). The web application SDGSIM Studio (Dash) replaces the Excel app. Solver: a Fischer-Burmeister
semismooth Newton method for the yearly mixed complementarity problems (`sdgsim/mcp.py`), tolerance 1e-8 or better.

Only Python code (`.py`) in this folder; data files are `.xlsx`, `.csv`, `.json`, `.parquet`, `.txt` and `.md`.

## Folders

```
SDGSIM-Africa-Python/
  requirements.txt               numpy, scipy, pandas, openpyxl, dash, plotly (pyarrow for the builder's parquet file)
  start_app.py                   starts SDGSIM Studio (http://127.0.0.1:8060; --port, --no-browser)
  run_base.py                    calibrates a country from the command line: python run_base.py Uganda
  sdgsim/                        the model package - the ONLY interface the app uses
     data.py        reads the input workbooks (Index sheet, one sheet per symbol), sets and parameters
     gams.py        small GAMS-like containers (ordered sets, sparse parameters)
     calib.py, calib2.py, calib_sdg.py   data processing and calibration (data1/data2.gms, sambal.inc, SDG module)
     expr.py        expression tape with sparse forward-mode Jacobians
     mcp.py         semismooth Newton (Fischer-Burmeister) MCP solver
     model.py, closure.py   equations of a year, variable bounds / fixing, MCP pairing (GAMS model statement)
     dynamics.py    year-by-year solution, calibration sequence of mod.gms (fixgdp, ref0), redefinitions for sim.gms
     scenarios.py   shock catalogue and application of scenarios.json shocks
     poverty.py     lognormal poverty module (p0, gini) by household
     microsim.py    top-down microsimulation (survey or synthetic households; numpy RNG, common random numbers)
     reports.py     result tables (macro, meso, gov, sdg, education, poverty, labour, solve, microlink)
     api.py         public functions below
  app/                           SDGSIM Studio (Dash): app.py, pages.py, callbacks*.py, state.py, assets/
  builder/                       data pipeline (GTAP SAM -> SDGSIM SAM, WDI, surveys, input workbooks; no GAMS)
  countries/<Country>/           self-contained package of each country (see below)
  test/validate.py               validation against the GAMS results of the Excel apps (test/reference/*.csv)
```

## Public API (`import sdgsim as S`)

```python
S.countries() -> list[str]                    # folder names under countries/
S.country_info(c) -> dict                     # name, iso, dataset, base_year, years (t2), survey, gdp_usd_mn,
                                              # population, n_accounts
S.load_data(c) -> SDGData                     # all symbols of the two input workbooks (cached; reread when changed)
S.sam(c) -> DataFrame                         # columns row, col, value (US$ million)
S.settings(c) -> dict;  S.save_settings(c, d) # settings.json (defaults from the data / Excel Years sheet)
S.scenarios(c) -> list[dict];  S.save_scenarios(c, v)
S.shock_catalog() -> list[dict]               # id, label, domain, unit, modes, description
S.domain_items(c, domain) -> list[str]        # elements of a shock domain (a, c, gov, tax, h, f, ...)
S.calibrate(c, progress=None) -> dict         # base run; writes countries/<c>/results/calib/
S.run(c, scenario_names, final_year=None, progress=None) -> str   # run_id; base is always solved first
S.runs(c) -> list[dict]                       # run.json of every run, newest first
S.results(c, run_id, table) -> DataFrame      # macro, meso, gov, sdg, education, poverty, labour, solve, microlink
S.indicators(table) -> DataFrame              # catalogue: indicator, label, unit, group
S.microsim_info(c) -> dict                    # available, tier (persons/households/synthetic), survey, ...
S.microsim(c, run_id, iterations=5, seed=20240101, occupational_choice=True, wage_recalibration=True,
           price_effects=True, macro_consistency=True, years=None, progress=None) -> dict
S.microsim_results(c, run_id, table)          # summary, deciles, gic, labour, income, shocks -> DataFrame; info -> dict
S.has_microsim(c, run_id), S.can_microsim(c, run_id)
S.run_dasp(c, run_id, options=None)           # distributive analysis (DASP); runs by itself after microsim (dasp=False: not)
                                              # options: line_factor, year, relative_line, partition, transfer_pct, cutoff_k, modules
S.dasp_results(c, run_id, table)              # index, tables, curves, notes -> DataFrame; info -> dict
S.has_dasp(c, run_id), S.can_dasp(c, run_id)
S.set_root(path), S.root_dir(), S.country_dir(c)   # folder holding countries/ (a country package sets itself)
```

`progress(msg, frac)` is called with a message and a fraction in [0, 1]. Runs are synchronous; the app runs them in a
background thread. The calibrated base of a country is cached in memory (`S.get_base(c)`).

## scenarios.json

```json
[ {"name": "base", "description": "business as usual", "active": true, "shocks": []},
  {"name": "health+", "description": "...", "active": true,
   "shocks": [ {"param": "govspnd_gdp", "items": ["c-healthg"], "from": 2020, "to": 2040, "mode": "pct", "value": 50} ] } ]
```
Modes: `abs` = set the value, `pct` = % change from the base path, `add` = add to the base value, `growth` = annual growth
rate (%) applied from `from`. Optional `"profile": {"<year>": value, ...}` gives a size per year (shock matrix): the
shock then applies only in the listed years; for `growth` the yearly rates are compounded from the year before the first
one. `base` always exists and has no shocks. Every country has the 12 example scenarios of `builder/examples.json`.

## settings.json

`{"final_year": 2040, "rep_first": 2022, "rep_last": 2030, "pov_years": [2017, 2030, 2040], "microsim_after_run": true,
"microsim": {"iterations": 5, "seed": 20240101, "occupational_choice": true, "wage_recalibration": true,
"price_effects": true, "macro_consistency": true, "years": "default"}}` — years as in the Years sheet of the Excel app.

## Results of a run: countries/<c>/results/<run_id>/

`run_id` = `yyyymmdd-HHMMSS`.
- `run.json` — run_id, country, scenarios, years [first, last], started, finished, status (OK/FAILED), message,
  solves {total, optimal}, microsim.
- `macro.csv` (scenario, year, indicator, value), `meso.csv` (scenario, year, group, item, indicator, value), `gov.csv`,
  `sdg.csv`, `education.csv`, `poverty.csv`, `labour.csv`, `solve.csv` (scenario, year, status, iterations, residual,
  seconds), `microlink.csv` (macro-micro link variables).
- `microsim/` — summary, deciles, gic, labour, income, shocks CSVs, info.json, log.txt and SDGSIM-Microsim-<c>-<run_id>.xlsx.

Values in base-year US$ million (real), index or % as listed by `S.indicators(table)`. Years after a failed solve are not
reported.

## Validation

`python test/validate.py [Uganda | all | base <Country> ...]` compares the Python base path with the GAMS results of the
Excel app (gdxdump CSV extracts in `test/reference/`) and writes `test/validation_<Country>.csv` and
`test/validation_summary.csv`. Each country is compared twice: with the SAM balanced in Python and with the SAM balanced
by GAMS (`*_gams_xsam.csv`), because the cross-entropy SAM balancing is non-convex and PATHNLP stops at non-stationary
points for some countries.

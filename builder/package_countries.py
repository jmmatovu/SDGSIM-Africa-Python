"""Makes every country folder a self-contained SDGSIM (Python) package: model code, data, app and examples.

    python builder/package_countries.py [all | Country,Country,...] [--no-calibrate]

countries/<Country>/
    sdgsim/                       the model (copy of the master package)
    app/                          SDGSIM Studio (Dash, copy of the master app)
    datasets/                     input workbooks of the country (Excel-app datasets / builder)
    microsim/                     micro database of the microsimulation (survey; absent = synthetic households)
    reference/                    GAMS results of the Excel app used to validate the model (CSV, from gdxdump)
    scenarios.json                base + the 12 example scenarios (builder/examples.json, items filtered)
    settings.json                 simulation and report years of the Excel app (sheet Years)
    results/calib/                calibration (base run) tables
    start_app.py, run_base.py, requirements.txt, README.md
"""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import examples as EX  # noqa: E402
import sdgsim as S  # noqa: E402

AFR = r"F:\CGE-MAMS\SDGSIM\SDGSIM-Africa"
SLE = r"F:\CGE-MAMS\SDGSIM\SDGSIM-SierraLeone"
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc")


def excel_app(c):
    p = os.path.join(SLE, "SDGSIM-SierraLeone.xlsm") if c == "SierraLeone" else os.path.join(AFR, c, "SDGSIM-%s.xlsm" % c)
    return p if os.path.isfile(p) else None


def _years(txt):
    if txt is None or str(txt).strip() == "":
        return None
    s = str(txt).strip().lower()
    if s == "all":
        return "all"
    return [int(float(x)) for x in s.replace(";", ",").split(",") if x.strip()]


def excel_settings(c):
    """Years of the Excel app (sheet Years: 'Next calibration' column, report years from 'Your choice')."""
    p = excel_app(c)
    if p is None:
        return {}
    import openpyxl
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True, keep_vba=False)
    out = {}
    if "Years" in wb.sheetnames:
        for r in wb["Years"].iter_rows(max_row=40, max_col=6, values_only=True):
            lab = str(r[1] or "")
            if lab.startswith("Final simulation year") and r[4]:
                out["final_year"] = int(r[4])
            elif lab.startswith("First report year") and r[4]:
                out["rep_first"] = int(r[4])
            elif lab.startswith("Last report year") and r[4]:
                out["rep_last"] = int(r[4])
            elif lab.startswith("Poverty report years"):
                y = _years(r[3])
                if y:
                    out["pov_years"] = y
            elif lab.startswith("Inequality report years"):
                y = _years(r[3])
                if y:
                    out["ineq_years"] = y
            elif lab.startswith("Microsimulation years"):
                y = _years(r[3])
                if y:
                    out["microsim_years"] = y
    wb.close()
    return out


def readme(c, log, tier):
    info = S.country_info(c)
    return """# SDGSIM %s (Python version)

Self-contained SDGSIM (MAMS with the SDG module) package for %s, base year %s: the model (pure Python: numpy, scipy;
year-by-year mixed complementarity problems solved by a semismooth Newton method), the data and SDGSIM Studio (Dash).
The model is a translation of the GAMS model of the SDGSIM-Africa Excel app of %s and reproduces its results.

## Start
* `python start_app.py` opens SDGSIM Studio in the browser (http://127.0.0.1:8060).
* Without the app: `python run_base.py` calibrates the model (results in `results/calib/`).
* In Python: `import sdgsim as S; rid = S.run("%s", ["health+"]); S.results("%s", rid, "macro")` (see API.md of the
  master folder).
* Every simulation run is followed by the microsimulation (micro database: %s).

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
%s
```
""" % (c, info["name"], info["base_year"], info["name"], c, c, tier, log.strip())


def package(c, calibrate=True):
    t0 = time.time()
    cdir = os.path.join(ROOT, "countries", c)
    if not os.path.isdir(os.path.join(cdir, "datasets")):
        raise RuntimeError("%s: no datasets folder" % c)
    for d in ("sdgsim", "app"):
        dst = os.path.join(cdir, d)
        if os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(os.path.join(ROOT, d), dst, ignore=IGNORE)
    for f in ("start_app.py", "run_base.py", "requirements.txt"):
        shutil.copy2(os.path.join(ROOT, f), os.path.join(cdir, f))
    os.makedirs(os.path.join(cdir, "results"), exist_ok=True)
    ref = os.path.join(cdir, "reference")
    os.makedirs(ref, exist_ok=True)
    for f in os.listdir(os.path.join(ROOT, "test", "reference")):
        if f.startswith(c + "_gams_"):
            shutil.copy2(os.path.join(ROOT, "test", "reference", f), ref)
    # settings of the Excel app, scenarios = base + examples
    st = S.api._default_settings(c)
    xs = excel_settings(c)
    if "microsim_years" in xs:
        st["microsim"]["years"] = xs.pop("microsim_years")
    st.update(xs)
    S.save_settings(c, st)
    f = os.path.join(cdir, "scenarios.json")
    keep = []
    if os.path.isfile(f):
        names = {e["name"] for e in json.load(open(os.path.join(HERE, "examples.json"), encoding="utf-8"))}
        keep = [s for s in S.scenarios(c) if s["name"] not in names]
    S.save_scenarios(c, keep or [dict(S.api._BASE_SCEN)])
    EX.add_examples(c)
    logf = [x for x in os.listdir(os.path.join(cdir, "datasets")) if x.endswith("-build-log.txt")]
    log = open(os.path.join(cdir, "datasets", logf[0]), encoding="utf-8").read() if logf else ""
    tier = S.microsim_info(c).get("tier", "synthetic")
    with open(os.path.join(cdir, "README.md"), "w", encoding="utf-8") as io:
        io.write(readme(c, log, tier))
    msg = ""
    if calibrate:
        d = S.calibrate(c, progress=lambda m, f: None)
        msg = "calibration %s (%s)" % (d["status"], d["message"])
    return "%-18s packaged  %s  %.0f s" % (c, msg, time.time() - t0)


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "all"
    cs = S.countries() if arg == "all" else arg.split(",")
    for c in cs:
        try:
            print(package(c, calibrate="--no-calibrate" not in sys.argv), flush=True)
        except Exception as e:      # noqa: BLE001
            print("%-18s FAILED %s" % (c, e), flush=True)

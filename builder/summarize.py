"""Overview of all country datasets and calibrations of SDGSIM-Africa-Python.

    python builder/summarize.py

Writes builder/overview/SDGSIM-Africa-Python-overview.xlsx and builder/overview/countries.md from the build logs
(countries/<C>/datasets/*-build-log.txt), the micro databases, the calibration runs (countries/<C>/results/calib/run.json)
and the validation summary (test/validation_summary.csv). Python port of SDGSIM-Africa/builder/summarize.py (which
read the GAMS calibration status files).
"""
import csv
import json
import os
import re
import sys

import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from countries import COUNTRIES  # noqa: E402

OUT = os.path.join(HERE, "overview")


def _validation():
    p = os.path.join(ROOT, "test", "validation_summary.csv")
    if not os.path.isfile(p):
        return {}
    return {r["country"]: r for r in csv.DictReader(open(p, encoding="utf-8"))}


def main():
    val = _validation()
    names = [(g, v[0], v[1]) for g, v in COUNTRIES.items()]
    if not any(n == "SierraLeone" for _, _, n in names):
        names.append(("", "SLE", "SierraLeone"))
    rows = []
    for g, iso, name in names:
        cdir = os.path.join(ROOT, "countries", name)
        ds = os.path.join(cdir, "datasets")
        logf = [x for x in os.listdir(ds) if x.endswith("-build-log.txt")] if os.path.isdir(ds) else []
        log = open(os.path.join(ds, logf[0]), encoding="utf-8").read() if logf else ""
        gdp = re.search(r"GDP at market prices (\d+)", log)
        acc = re.search(r"SDGSIM SAM: (\d+) accounts", log)
        tier = "synthetic"
        if os.path.isdir(os.path.join(cdir, "microsim")) and os.listdir(os.path.join(cdir, "microsim")):
            tier = "survey"
        cal = os.path.join(cdir, "results", "calib", "run.json")
        cs = "not run"
        if os.path.isfile(cal):
            d = json.load(open(cal, encoding="utf-8"))
            s = d.get("solves", {})
            cs = "%s %s/%s %s" % (d.get("status", ""), s.get("optimal", ""), s.get("total", ""),
                                  "-".join(str(y) for y in d.get("years", [])))
        v = val.get(name, {})
        rows.append([name, iso, g, int(gdp.group(1)) if gdp else None, int(acc.group(1)) if acc else None, tier,
                     log.count("\n- "), cs, v.get("maxdev", ""), v.get("maxdev_gams_sam", "")])
    hdr = ["Country", "ISO3", "GTAP region", "GDP 2017 (US$ mn, SAM)", "SAM accounts", "Micro database",
           "Assumptions (red)", "Calibration", "Max rel. dev. vs GAMS", "Max rel. dev. (GAMS SAM)"]
    os.makedirs(OUT, exist_ok=True)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Countries"
    ws["A1"] = "SDGSIM-Africa-Python: country datasets and calibrations (base year 2017)"
    ws["A1"].font = Font(bold=True, size=14, color="FF1F3864")
    ws.append([])
    ws.append(hdr)
    for c in ws[3]:
        c.font = Font(bold=True, color="FFFFFFFF")
        c.fill = PatternFill("solid", fgColor="FF1F3864")
    for r in rows:
        ws.append(r)
    for j, w in enumerate([20, 7, 8, 14, 9, 12, 10, 26, 14, 14], 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    wb.save(os.path.join(OUT, "SDGSIM-Africa-Python-overview.xlsx"))
    md = ["# SDGSIM-Africa-Python: countries", "", "| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    for r in rows:
        md.append("| " + " | ".join("" if x is None else str(x) for x in r) + " |")
    open(os.path.join(OUT, "countries.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("%d countries -> %s" % (len(rows), OUT))


if __name__ == "__main__":
    main()

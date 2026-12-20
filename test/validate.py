"""Validation of the Python port against the GAMS model of the SDGSIM-Africa Excel apps.

    python test/validate.py Uganda            base (calibration) + the 12 example scenarios vs GAMS
    python test/validate.py all               calibration of every country vs GAMS (defaults.gdx)
    python test/validate.py base Kenya Mali   calibration of the given countries vs GAMS

Reference data (test/reference/, extracted with gdxdump from the Excel apps - no gdx in this folder):
  <C>_gams_base.csv        levels of the reference path ref0 after the redefinitions of mod.gms (defaults.gdx)
  Uganda_gams_scenarios.csv  levels of base + 12 examples (results/Uganda2017_20261207-1639/rep1-disp-gdx.gdx)
  <C>_dataset/             input workbooks of the GAMS run when the country's workbooks changed later (Sierra Leone)
  <C>_gams_xsam.csv        balanced SAM of GAMS (XSAM); the base is validated twice: with the Python SAM balancing and
                           with the GAMS-balanced SAM (isolates the non-convex SAM-balancing NLP, see gams_sam)
Deviation = |python - gams| / max(1, |gams|). Pass: max deviation <= 1e-5.
Writes test/validation_<C>.csv (per variable and scenario) and test/validation_summary.csv (all mode)."""
import csv
import os
import sys
import time
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, ROOT)
import sdgsim as S  # noqa: E402
import sdgsim.calib as _calib  # noqa: E402
import sdgsim.api as _api  # noqa: E402
from sdgsim.api import get_base, _years_to  # noqa: E402
from sdgsim.closure import base_rules  # noqa: E402
from sdgsim.dynamics import new_run, solve_run  # noqa: E402
from sdgsim.scenarios import apply_shocks  # noqa: E402

REF = os.path.join(HERE, "reference")
TOL = 1e-5
# SDGVAL('p0') is not a model variable (poverty is computed by the poverty module of the reports); defaults.gdx holds EPS
SKIP = {("SDGVAL", "p0")}
RESCALED = {"TDOMSCAL", "TQ", "NGOVPAYSCAL", "NFFDNG", "GOVSPNDSCAL", "GOVRECSCAL", "TRNSFRPC", "TINSADJ", "DTINS"}


def _key(idx, year):
    return (tuple(idx.split("|")) if idx else ()) + (year,)


def compare(L, ref, scen=""):
    """ref: rows (var, idx, year, value). Returns {var: [n, maxdev, worst key, py, gams]} over keys of the Python model."""
    out = {}
    for v, idx, y, g in ref:
        k = _key(idx, y)
        if (v, k[0]) in SKIP:
            continue
        d = L.get(v)
        if d is None or k not in d:
            continue
        p = d[k]
        dev = abs(p - g) / max(1.0, abs(g))
        r = out.setdefault(v, [0, 0.0, "", 0.0, 0.0])
        r[0] += 1
        if dev >= r[1]:
            r[1:] = [dev, "|".join(k), p, g]
    return out


def read_ref(f, scen_col=False):
    rows = defaultdict(list) if scen_col else []
    with open(f, newline="") as io:
        for r in csv.DictReader(io):
            val = float(r.get("value", r.get("level")))
            if scen_col:
                rows[r["scenario"]].append((r["var"], r["idx"], r["year"], val))
            else:
                rows.append((r["var"], r["idx"], r["year"], val))
    return rows


def base_levels(b):
    """Levels of the reference path as stored in defaults.gdx (scaling variables folded into the parameters)."""
    L = {n: d for n, d in b.Rref.L.items() if n not in RESCALED}
    for n in RESCALED:
        if n in b.L0:
            L[n] = b.L0[n]
        elif n in b.Rref.L:
            L[n] = b.Rref.L[n]
    return L


class gams_sam:
    """Context: SAM balancing replaced by the balanced SAM of GAMS (XSAM of defaults.gdx). The SAM-balancing NLP of
    sambal.inc is non-convex (savcapshr) and PATHNLP can stop at a point that is not stationary; this isolates the
    comparison of the CGE model from that step."""

    def __init__(self, c):
        self.f = os.path.join(REF, c + "_gams_xsam.csv")

    def __enter__(self):
        X = {}
        with open(self.f, newline="") as io:
            for r in csv.DictReader(io):
                X[(r["row"].lower(), r["col"].lower())] = 0.0 if r["value"] in ("Eps", "EPS") else float(r["value"])
        self.orig = _calib.sam_balance

        def bal(Sm, C):
            Sm.d.clear()
            Sm.d.update({k: v for k, v in X.items() if v != 0})
        _calib.sam_balance = bal
        return self

    def __exit__(self, *a):
        _calib.sam_balance = self.orig
        _api._CACHE.clear()


class ref_dataset:
    """Use test/reference/<C>_dataset/ (the input workbooks of the GAMS reference run) when the country's workbooks were
    changed after the GAMS calibration of the Excel app (Sierra Leone: infrastructure-energy sector added later)."""

    def __init__(self, c):
        self.c = c
        self.d = os.path.join(REF, c + "_dataset")
        self.tmp = None

    def __enter__(self):
        if os.path.isdir(self.d):
            import shutil
            import tempfile
            self.tmp = tempfile.mkdtemp(prefix="sdgsim-val-")
            shutil.copytree(self.d, os.path.join(self.tmp, "countries", self.c, "datasets"))
            self.old = S.root_dir()
            S.set_root(self.tmp)
            _api._CACHE.clear()
        return self

    def __exit__(self, *a):
        if self.tmp:
            import shutil
            S.set_root(self.old)
            _api._CACHE.clear()
            shutil.rmtree(self.tmp, ignore_errors=True)


def validate_base(c, rows_out, label="base"):
    with ref_dataset(c):
        return _validate_base(c, rows_out, label)


def _validate_base(c, rows_out, label="base"):
    f = os.path.join(REF, c + "_gams_base.csv")
    t0 = time.time()
    b = get_base(c, force=True)
    secs = time.time() - t0
    nopt = sum(i.status == "Optimal" for i in b.infos)
    res = compare(base_levels(b), read_ref(f)) if os.path.isfile(f) else {}
    for v, r in sorted(res.items()):
        rows_out.append([c, label, v, r[0], "%.3e" % r[1], r[2], r[3], r[4]])
    mx = max((r[1] for r in res.values()), default=float("nan"))
    n = sum(r[0] for r in res.values())
    return b, dict(country=c, years="%s-%s" % (b.C.t.first(), b.C.t.last()), solves="%d/%d" % (nopt, len(b.infos)),
                   compared=n, maxdev=mx, seconds=secs, ok=(nopt == len(b.infos) and n > 0 and mx <= TOL))


def validate_scenarios(c, b, rows_out):
    ref = read_ref(os.path.join(REF, c + "_gams_scenarios.csv"), scen_col=True)
    C = b.C
    yrs = _years_to(C, int(C.t.last()))
    summ = []
    for s in S.scenarios(c):
        nm = s["name"]
        if nm not in ref:
            continue
        t0 = time.time()
        P, rules, sim = apply_shocks(C, b.P, b.L0, base_rules(C), s.get("shocks", []), int(yrs[-1]))
        R = new_run(C, P, b.L0, rules, sim=sim)
        infos = solve_run(R, yrs, stop_on_fail=False)
        res = compare(R.L, ref[nm], nm)
        for v, r in sorted(res.items()):
            rows_out.append([c, nm, v, r[0], "%.3e" % r[1], r[2], r[3], r[4]])
        mx = max((r[1] for r in res.values()), default=float("nan"))
        nopt = sum(i.status == "Optimal" for i in infos)
        summ.append(dict(scenario=nm, solves="%d/%d" % (nopt, len(infos)), compared=sum(r[0] for r in res.values()),
                         maxdev=mx, seconds=time.time() - t0, ok=(nopt == len(infos) and mx <= TOL)))
    return summ


HDR = ["country", "scenario", "variable", "n", "max_rel_dev", "worst_key", "python", "gams"]


def write(c, rows):
    with open(os.path.join(HERE, "validation_%s.csv" % c), "w", newline="") as io:
        w = csv.writer(io)
        w.writerow(HDR)
        w.writerows(rows)


def main(args):
    if not args:
        args = ["Uganda"]
    if args[0] == "all" or args[0] == "base":
        cs = args[1:] or S.countries()
        summary = []
        for c in cs:
            rows = []
            try:
                _, r = validate_base(c, rows)
                with gams_sam(c):
                    _, r2 = validate_base(c, rows, "base-gams-sam")
                r["maxdev_gams_sam"] = r2["maxdev"]
                r["ok_gams_sam"] = r2["ok"]
            except Exception as e:      # noqa: BLE001
                r = dict(country=c, years="", solves="", compared=0, maxdev=float("nan"), seconds=0, ok=False, error=str(e),
                         maxdev_gams_sam=float("nan"), ok_gams_sam=False)
            write(c, rows)
            summary.append(r)
            print("%-18s %-10s solves %-8s compared %6d  max dev %.2e  %5.1f s  %s | GAMS SAM: max dev %.2e %s%s" % (
                c, r["years"], r["solves"], r["compared"], r["maxdev"], r["seconds"], "PASS" if r["ok"] else "FAIL",
                r["maxdev_gams_sam"], "PASS" if r["ok_gams_sam"] else "FAIL",
                ("  " + r["error"]) if "error" in r else ""), flush=True)
        sf = os.path.join(HERE, "validation_summary.csv")
        if args[0] == "base" and os.path.isfile(sf):      # merge the countries rerun into the existing summary
            old = list(csv.DictReader(open(sf, encoding="utf-8")))
            new = {r["country"]: r for r in summary}
            summary = [new.pop(r["country"], r) for r in old] + list(new.values())
            for r in summary:
                for k in ("ok", "ok_gams_sam"):
                    r[k] = r.get(k) in (True, "True")
        if True:
            with open(sf, "w", newline="") as io:
                w = csv.DictWriter(io, fieldnames=["country", "years", "solves", "compared", "maxdev", "seconds", "ok",
                                                   "maxdev_gams_sam", "ok_gams_sam", "error"])
                w.writeheader()
                for r in summary:
                    w.writerow(r)
        print("%d/%d countries pass (tolerance %.0e); with the GAMS-balanced SAM: %d/%d" % (
            sum(r["ok"] for r in summary), len(summary), TOL, sum(r.get("ok_gams_sam", False) for r in summary), len(summary)))
        return
    for c in args:
        rows = []
        b, r = validate_base(c, rows)
        print("%s base: years %s, solves %s, compared %d levels, max dev %.2e, %.1f s  %s" % (
            c, r["years"], r["solves"], r["compared"], r["maxdev"], r["seconds"], "PASS" if r["ok"] else "FAIL"), flush=True)
        if os.path.isfile(os.path.join(REF, c + "_gams_scenarios.csv")):
            for s in validate_scenarios(c, b, rows):
                print("  %-12s solves %-6s compared %6d  max dev %.2e  %5.1f s  %s" % (
                    s["scenario"], s["solves"], s["compared"], s["maxdev"], s["seconds"], "PASS" if s["ok"] else "FAIL"),
                    flush=True)
        write(c, rows)


if __name__ == "__main__":
    main(sys.argv[1:])

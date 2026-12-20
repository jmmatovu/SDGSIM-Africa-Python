"""Dataset build -> calibration -> example scenarios for a list of countries (pure Python; replaces the GAMS/Excel steps
run_country.py / make_apps.py of SDGSIM-Africa/builder).
    python builder/pipeline.py ken,uga [--robust] [--short] [--run]      ('all' / 'half1' / 'half2' / 'sln' for Sierra Leone)
--robust / --short: build options of build_country (drop small sectors / solve to 2035); a failed calibration is retried
with the robust build and then with the short build (as the Excel pipeline). --run: also runs base + the 12 examples."""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import build_country as BC  # noqa: E402
import examples as EX  # noqa: E402
import sdgsim as S  # noqa: E402
from countries import COUNTRIES  # noqa: E402


def calibrate(name):
    S.api._CACHE.pop(name, None)
    d = S.calibrate(name, progress=lambda m, f: None)
    return d["status"] == "OK", d.get("message", "")


def one(g, robust=False, short=False, run=False):
    t0 = time.time()
    if g == "sln":
        name = "SierraLeone"
        subprocess.run([sys.executable, os.path.join(HERE, "sierraleone", "build_sln_workbooks.py")], check=True)
        ok, msg = calibrate(name)
    else:
        name = COUNTRIES[g][1]
        ok = False
        for rb, sh in ((robust, short), (True, short), (True, True)):
            BC.build(g, robust=rb, short=sh)
            try:
                ok, msg = calibrate(name)
            except Exception as e:      # noqa: BLE001
                ok, msg = False, str(e)
            if ok:
                break
            print("  %s: calibration failed (%s) - retry with %s" % (name, msg[:120], "robust+short" if rb else "robust"),
                  flush=True)
    nm = EX.add_examples(name)
    print("%-18s calibration %s  %s  %d examples  %.0f s" % (name, "OK" if ok else "FAILED", msg[:100], len(nm), time.time() - t0),
          flush=True)
    if ok and run:
        rid = S.run(name, ["base"] + nm, progress=lambda m, f: None)
        print("%-18s run %s" % (name, rid), flush=True)


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "uga"
    allc = list(COUNTRIES)
    todo = allc + ["sln"] if arg == "all" else allc[0::2] if arg == "half1" else allc[1::2] if arg == "half2" else arg.split(",")
    for g in todo:
        try:
            one(g, "--robust" in sys.argv, "--short" in sys.argv, "--run" in sys.argv)
        except Exception as e:      # noqa: BLE001
            print("FAILED", g, e, flush=True)

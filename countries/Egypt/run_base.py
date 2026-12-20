"""Calibrate the model (base run) of one or all countries without the app.
    python run_base.py              all countries (multi-country layout) or the single country
    python run_base.py Uganda Kenya
Writes <country>/results/calib/ (report tables of the reference path, run.json)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sdgsim as S  # noqa: E402

if __name__ == "__main__":
    cs = sys.argv[1:] or S.countries()
    for c in cs:
        t0 = time.time()
        try:
            d = S.calibrate(c, progress=lambda m, f: None)
            print("%-18s %s  %s  solves %d/%d  %.1f s" % (c, d["status"], d["message"], d["solves"]["optimal"],
                                                        d["solves"]["total"], time.time() - t0), flush=True)
        except Exception as e:      # noqa: BLE001
            print("%-18s FAILED  %s" % (c, e), flush=True)

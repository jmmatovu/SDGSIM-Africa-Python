"""Re-run the microsimulation of the latest (or a given) run of countries.
    python builder/rerun_microsim.py [Country ...] [--run RUN_ID]"""
import os
import sys

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import sdgsim as S  # noqa: E402
from sdgsim.api import microsim_options  # noqa: E402

if __name__ == "__main__":
    args = sys.argv[1:]
    rid = None
    if "--run" in args:
        i = args.index("--run")
        rid = args[i + 1]
        del args[i:i + 2]
    for c in args or S.countries():
        rs = [r["run_id"] for r in S.runs(c) if r["run_id"] != "calib" and S.can_microsim(c, r["run_id"])]
        r = rid or (rs[0] if rs else None)
        if r is None:
            print(c, "no run with microlink.csv")
            continue
        try:
            info = S.microsim(c, r, **microsim_options(S.settings(c)))
            print(c, r, info["tier"], "%.1f s" % info["seconds"], flush=True)
        except Exception as e:      # noqa: BLE001
            print(c, r, "FAILED", e, flush=True)

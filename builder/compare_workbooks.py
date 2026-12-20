"""Compare two SDGSIM dataset folders symbol by symbol (sets, multi-dim sets, parameters) and the build logs.
    python builder/compare_workbooks.py <dir A> <dir B>        (dirs with <iso>-general-data.xlsx, <iso>-sdg-data.xlsx)"""
import os
import sys

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
from sdgsim.data import read_workbook  # noqa: E402


def load(d):
    sets, msets, pars, order, uel = {}, {}, {}, [], []
    for f in sorted(os.listdir(d)):
        if f.endswith(("-general-data.xlsx", "-sdg-data.xlsx")) and not f.startswith("~"):
            read_workbook(os.path.join(d, f), sets, msets, pars, order, uel)
    return sets, msets, pars


def compare(a, b, tol=1e-9):
    A, B = load(a), load(b)
    nsym = ndiff = 0
    maxrel = 0.0
    out = []
    for i, kind in enumerate(("set", "mset", "par")):
        for k in sorted(set(A[i]) | set(B[i])):
            nsym += 1
            if k not in A[i] or k not in B[i]:
                ndiff += 1
                out.append("%s %s only in %s" % (kind, k, "A" if k in A[i] else "B"))
                continue
            x, y = A[i][k], B[i][k]
            if kind == "par":
                ks = set(x.d) | set(y.d)
                bad = []
                for kk in ks:
                    u, v = x.d.get(kk, 0.0), y.d.get(kk, 0.0)
                    r = abs(u - v) / max(1.0, abs(v))
                    maxrel = max(maxrel, r)
                    if r > tol:
                        bad.append((r, kk, u, v))
                if bad:
                    ndiff += 1
                    bad.sort(reverse=True)
                    out.append("par %s: %d records differ, max rel %.2e at %s (%s vs %s)" % (k, len(bad), *bad[0]))
            elif (list(x) if kind == "set" else sorted(x)) != (list(y) if kind == "set" else sorted(y)):
                ndiff += 1
                out.append("%s %s differs" % (kind, k))
    return nsym, ndiff, maxrel, out


if __name__ == "__main__":
    n, nd, mr, out = compare(sys.argv[1], sys.argv[2])
    print("%d symbols, %d differ, max relative difference %.3e" % (n, nd, mr))
    for l in out[:40]:
        print("  " + l)

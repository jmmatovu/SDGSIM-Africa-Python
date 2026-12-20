"""Year-by-year solution with the MCP solver (mcp.py, replaces PATH), the dynamic sequence of mod.gms (TFP calibration
to gdpgrw with fixed GDP, then the reference path ref0 with fixed TFP) and the redefinitions after ref0 that give the
base of the simulations (par-redefn-0.inc and the end of mod.gms).
GAMS solves the multi-pass runs year by year and the single-pass ones for all years at once; the model is recursive
(no forward-looking terms), so both give the same solution. This port solves year by year."""
import time

import numpy as np

from . import mcp
from .closure import Run, base_params, base_rules, fixval, init_levels, laglev, lev, setlev
from .expr import Tape, isnum
from .gams import NS, Par
from .model import V, YearModel, build_equations

TOL = 1e-9          # max |Phi| at the solution (PATH: convergence_tolerance 1e-8)
ACCEPT = 1e-8


class SolveInfo:
    def __init__(self, year, status, iterations, residual, residual0, seconds, nvars):
        self.year = year
        self.status = status
        self.iterations = iterations
        self.residual = residual
        self.residual0 = residual0
        self.seconds = seconds
        self.nvars = nvars


def solve_year(R, t, check_only=False):
    """Build the model of year t, pair equations and variables (GAMS MCP rules), solve and store the levels."""
    C = R.C
    tp = C.prev.get(t, "")
    t0 = time.time()
    Y = YearModel(R, t, tp)
    build_equations(Y)
    pairs = []            # (f, var index, eq)
    unmatched = []
    matched = set()
    for e in Y.eqs:
        if e.mvar is not None:
            key = e.mvar
            fx = Y.fixcache.get(key, "miss")
            if fx == "miss":
                fx = fixval(R, key[0], key[1], t)
                Y.fixcache[key] = None if fx is None else float(fx)
                fx = Y.fixcache[key]
            if fx is not None:
                continue                       # matched variable fixed: equation dropped
            x = V(Y, key[0], *key[1])
            if key in matched:
                raise RuntimeError("variable %s matched twice" % (key,))
            matched.add(key)
            pairs.append((e.f, x.i, e))
        else:
            if isnum(e.f):
                continue                       # constant equation dropped
            unmatched.append(e)
    R.yearmodels[t] = Y
    freevars = [(k, x) for k, x in Y.vars.items() if k not in matched]
    freevars.sort(key=lambda z: (z[0][0], z[0][1]))
    if len(freevars) != len(unmatched):
        eqb, vb = {}, {}
        for e in unmatched:
            eqb[e.name] = eqb.get(e.name, 0) + 1
        for k, _ in freevars:
            vb[k[0]] = vb.get(k[0], 0) + 1
        raise RuntimeError("model of %s is not square: %d unmatched equations %s, %d unmatched free variables %s"
                           % (t, len(unmatched), eqb, len(freevars), vb))
    for e, (k, x) in zip(unmatched, freevars):
        pairs.append((e.f, x.i, e))
    n = len(Y.keys)
    # equation of variable i (MCP: F_i perp x_i)
    order = sorted(range(len(pairs)), key=lambda j: pairs[j][1])
    eqs = [pairs[j][0] for j in order]
    isE = np.array([pairs[j][2].typ == "E" for j in order], dtype=bool)
    T = Tape(eqs, n)
    x0 = np.array(Y.start, dtype=float)
    lo = np.array(Y.lo, dtype=float)
    up = np.array(Y.up, dtype=float)
    F0 = T.forward(x0)
    res0 = float(np.max(np.abs(F0[isE]))) if isE.any() else 0.0
    if check_only:
        return Y, res0
    r = mcp.solve(T, x0, lo=lo, up=up, tol=TOL, accept=ACCEPT)
    if not r.ok:
        # fallbacks (PATH is more robust than the plain semismooth Newton method from a far start): start from the
        # previous-year solution extrapolated with its growth rate, then from a start moved off the active bounds
        for xs in _fallback_starts(R, Y, t, x0, lo, up):
            r2 = mcp.solve(T, xs, lo=lo, up=up, tol=TOL, accept=ACCEPT)
            r2.iterations += r.iterations
            if r2.ok or not (r.residual <= r2.residual):
                r = r2
            if r.ok:
                break
    ok = r.ok
    if ok or np.all(np.isfinite(r.x)):
        F = T.forward(r.x)
        res = float(np.max(np.abs(F[isE]))) if isE.any() else 0.0
    else:
        res = float("nan")
    if ok:
        xs = r.x
        for i, k in enumerate(Y.keys):
            setlev(R.L, k[0], k[1] + (t,), float(xs[i]))
    for k, fx in Y.fixcache.items():
        if fx is not None:
            setlev(R.L, k[0], k[1] + (t,), fx)
    if ok and t == C.tmin and R.sim.get("start_L0", False):
        # variables outside the base-year model keep their initial levels (GAMS .L), e.g. POP of age groups, QFINS of
        # government capital
        for n, d in R.L0.items():
            Ln = R.L.setdefault(n, {})
            for k, v in d.items():
                if k[-1] == t and k not in Ln:
                    Ln[k] = v
    return SolveInfo(t, "Optimal" if ok else r.status, r.iterations, res, res0, time.time() - t0, n)


def _fallback_starts(R, Y, t, x0, lo, up):
    C = R.C
    tp = C.prev.get(t, "")
    tpp = C.prev.get(tp, "") if tp else ""
    if tp and tpp:
        x1 = x0.copy()
        for i, key in enumerate(Y.keys):
            d = R.L.get(key[0], {})
            a = d.get(key[1] + (tp,))
            b = d.get(key[1] + (tpp,))
            if a is not None and b is not None and b != 0 and a / b > 0:
                x1[i] = min(max(a * (a / b), lo[i]), up[i])
        yield x1
    hasup = np.isfinite(up)
    haslo = np.isfinite(lo)
    x2 = x0.copy()
    m = hasup & (x0 >= up - 1e-12)
    x2[m] = up[m] - 0.02 * np.maximum(1.0, np.abs(up[m]))
    m = haslo & (x0 <= lo + 1e-12)
    x2[m] = lo[m] + 0.02 * np.maximum(1.0, np.abs(lo[m]))
    yield x2


def solve_run(R, years, progress=None, label="", stop_on_fail=True):
    """Solve years first..last of a run."""
    infos = []
    for i, t in enumerate(years):
        info = solve_year(R, t)
        infos.append(info)
        if progress:
            progress("%s %s: %s (residual %.1e, %.1f s)" % (label, t, info.status, info.residual, info.seconds), (i + 1) / len(years))
        if info.status != "Optimal" and stop_on_fail:
            raise RuntimeError("%s: solve of year %s failed: %s" % (label, t, info.status))
    return infos


def new_run(C, P, L0, rules, gdpfix=False, sim=None):
    sim = {} if sim is None else sim
    fu = {}
    for ff in C.f:
        fu[ff] = ff in C.fvafn and rules.facclos[ff, C.tmin] == 2
    fp = {}
    for k, v in P.fpelas.d.items():
        fp.setdefault((k[0], k[1]), []).append((k[2], v))
    return Run(C, P, L0, {}, gdpfix, rules, fu, fp, sim)


def copylev(L):
    return {n: dict(d) for n, d in L.items()}


def copyns(P):
    Q = NS()
    for n in P.names():
        v = getattr(P, n)
        setattr(Q, n, v.copy() if isinstance(v, Par) else v)
    return Q


def par_redefn(R):
    """par-redefn-0.inc: level parameters X0 = levels of the run; growth parameters of government demand updated."""
    C = R.C
    P = R.P
    L0 = copylev(R.L0)
    for n, d in R.L.items():
        dd = L0.setdefault(n, {})
        dd.update(d)
    for cc in C.c:
        if not any(C.S(cc, g) != 0 for g in C.insgov):
            continue
        for tt in C.tnotmin:
            P.qggrwbar[cc, tt] = P.qggrwbar[cc, tt] + sum(P.qg01[cc, cp, tt] * lev(R.L, "QGGRW", (cp, tt)) for cp in C.c)
            setlev(L0, "QGGRW", (cc, tt), 0.0)
    for ff in C.fcapgovinf2:
        for tt in C.tnotmin:
            P.qfggrwbar[ff, tt] = P.qfggrwbar[ff, tt] + lev(R.L, "QFGGRW", (ff, tt))
            setlev(L0, "QFGGRW", (ff, tt), 0.0)
    for tt in C.t:
        setlev(L0, "QFLABADJ2", (tt,), 1.0)
    for par, var in (("shif0", "SHIF"), ("mps0lev", "MPS"), ("shredu0lev", "SHREDU"), ("govrecgdp0lev", "GOVRECGDP"),
                     ("govrecabs0lev", "GOVRECABS"), ("qfins0lev", "QFINS"), ("qfins0base", "QFINS")):
        Pp = getattr(P, par)
        for k in list(Pp.d):
            Pp[k] = lev(L0, var, k)
    for aa in C.a:
        for tt in C.t:
            P.qva10[aa, tt] = lev(L0, "QVA1", (aa, tt))
    return L0


def calibrate_model(C, years=None, progress=None):
    """Calibration sequence of mod.gms: (1) TFP calibrated to the GDP growth targets gdpgrw (GDPREALFC fixed, CALTFPGT
    free), (2) exogenous TFP growth alphavag from (1), labour depreciation adjusted by QFLABADJ, (3) reference path ref0
    with fixed TFP. Returns (ref0 run, calibration run, infos)."""
    years = C.t.els if years is None else years
    pr = progress or (lambda m, f: None)
    rules = base_rules(C)
    P = base_params(C)
    for ff in C.fcap:   # mpcapgovsim = 1e-13 in the set-up simulations
        if P.mpcapgov[ff] != 0:
            P.mpcapgov[ff] = 1e-13
    for k in list(P.mtfp.d):
        P.mtfp.d[k] = 1e-13
    L0 = init_levels(C)
    R1 = new_run(C, P, L0, rules, gdpfix=True)
    i1 = solve_run(R1, years, progress=lambda m, f: pr("TFP calibration: " + m, 0.5 * f), label="fixgdp")
    L02 = par_redefn(R1)
    P2 = copyns(R1.P)
    C.ref_L0_fixgdp = L02
    for aa in C.a:
        for tt in years:
            if tt == C.tmin:
                continue
            tp = C.prev[tt]
            P2.alphavag[aa, tt] = laglev(R1, "ALPHAVA2", (aa,), tt) / laglev(R1, "ALPHAVA2", (aa,), tp) - 1
    if C.sdgmodel:
        for ff in C.flab:
            for tt in C.t:
                nx = [x for x in C.t if C.prev.get(x, "") == tt]
                if not nx:
                    q = 0.0
                elif nx[0] not in years:
                    q = 1.0
                else:
                    q = lev(R1.L, "QFLABADJ", (nx[0],))
                P2.depr[ff, tt] = P2.depr[ff, tt] * q
        for tt in C.t:
            setlev(L02, "QFLABADJ", (tt,), 1.0)
    R2 = new_run(C, P2, L02, rules, gdpfix=False, sim={"start_L0": True})
    i2 = solve_run(R2, years, progress=lambda m, f: pr("Reference path ref0: " + m, 0.5 + 0.5 * f), label="ref0")
    return R2, R1, i1 + i2


def base_from_ref0(Rref):
    """Redefinitions at the end of mod.gms after ref0 (tax rates absorb the scaling variables, transfers absorb the
    scaling factors) and par-redefn-0.inc: the base of the simulations of sim.gms."""
    C = Rref.C
    P = copyns(Rref.P)
    L = Rref.L

    def l(n, *k):
        return lev(L, n, k)
    t = C.t
    for x in C.insdng:
        for tt in t:
            if P.tinsbar[x, tt] != 0:
                P.tinsbar[x, tt] = l("TINS", x, tt)
    for cc in C.c:
        for tt in t:
            P.te[cc, tt] = sum(l("GOVRECSCAL", tx, tt) for tx in C.taxexp) * P.te[cc, tt]
            P.tm[cc, tt] = sum(l("GOVRECSCAL", tx, tt) for tx in C.taximp) * P.tm[cc, tt] * P.tmscal[cc, tt]
            P.tq[cc, tt] = sum((1 + C.td010[tx, cc, tt] * l("TDOMSCAL", tt)) * l("GOVRECSCAL", tx, tt) for tx in C.taxcom) * P.tq[cc, tt]
    for aa in C.a:
        for tt in t:
            P.ta[aa, tt] = sum((1 + C.td010[tx, aa, tt] * l("TDOMSCAL", tt)) * l("GOVRECSCAL", tx, tt) for tx in C.taxact) * P.ta[aa, tt]
    L2 = copylev(L)
    for tt in t:
        tr = L2.get("TRNSFR", {})
        for k in list(tr):
            if k[-1] != tt:
                continue
            i, j = k[0], k[1]
            if i in C.insdng and i not in C.hh and j in C.insrow:
                tr[k] *= l("NGOVPAYSCAL", "trngovrow", tt)
            elif i in C.insdnh and j in C.insgov:
                tr[k] *= l("GOVSPNDSCAL", "trngovgov", tt)
            elif i in C.insrow and j in C.insgov:
                tr[k] *= l("GOVSPNDSCAL", "trrowgov", tt)
            elif i in C.f and j in C.insrow:
                tr[k] *= l("NGOVPAYSCAL", "trfacrow", tt)
        tpc = L2.get("TRNSFRPC", {})
        for k in list(tpc):
            if k[-1] != tt:
                continue
            if k[1] in C.insrow:
                tpc[k] *= l("NGOVPAYSCAL", "trngovrow", tt)
            elif k[1] in C.insgov:
                tpc[k] *= l("GOVSPNDSCAL", "trngovgov", tt)
        for k, v in list(P.shii.d.items()):
            if k[0] in C.insgov and k[2] == tt:
                P.shii[k] = v * l("GOVRECSCAL", "trgovngov", tt)
        for cc in C.c:
            P.qdstdng[cc, tt] = l("NGOVPAYSCAL", "dstkngov", tt) * P.qdstdng[cc, tt]
        for r in C.insrow:
            P.fdi[r, tt] = l("NGOVPAYSCAL", "fdiz", tt) * P.fdi[r, tt]
        setlev(L2, "NFFDNG", (tt,), l("NGOVPAYSCAL", "nffngov", tt) * l("NFFDNG", tt))
        for cc in C.c:
            if (cc, tt) in L2.get("TQ", {}) or P.tq[cc, tt] != 0:
                setlev(L2, "TQ", (cc, tt), P.tq[cc, tt])       # TQ.FX(c,t) = tq0(c,t)
        setlev(L2, "TINSADJ", (tt,), 0.0)
        setlev(L2, "DTINS", (tt,), 0.0)
        setlev(L2, "TDOMSCAL", (tt,), 0.0)
        for tx in C.acgovrecscal:
            setlev(L2, "GOVRECSCAL", (tx, tt), 1.0)
        for x in C.acgovspndscal:
            setlev(L2, "GOVSPNDSCAL", (x, tt), 1.0)
        for x in C.acngovpayscal:
            if (x, tt) in L2.get("NGOVPAYSCAL", {}):
                setlev(L2, "NGOVPAYSCAL", (x, tt), 1.0)
    Rtmp = Run(C, P, Rref.L0, L2, False, Rref.rules, Rref.fuendog, Rref.fpelasfa, {})
    L0 = par_redefn(Rtmp)
    return P, L0

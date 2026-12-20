"""Calibration, part 1: data1.gms (defaults), data2.gms + the dataset include files (<iso>-general-data2.inc,
<iso>-sdg-data2.inc: identical template for all GTAP datasets) and the SAM treatment at the start of mod.gms
(netting of capital-account payments, scaling, balancing with sambal.inc).
Only the features used by the datasets are ported; unsupported features stop with an error (check_supported).
Naming: all GAMS parameter names in lower case (C.qfins0 = QFINS0); C is an NS name space."""
import numpy as np

from . import mcp
from .data import getmset, getset
from .expr import Tape, Var, xlog, xsum
from .gams import NS, Par


class SAMData:
    """SAM with cached row/column totals; S(i, j) = cell value."""

    def __init__(self):
        self.d = {}
        self.acc = []
        self.row = {}
        self.col = {}

    def __call__(self, i, j):
        return self.d.get((i, j), 0.0)


def settotals(s):
    s.row = {}
    s.col = {}
    for (i, j), v in s.d.items():
        s.row[i] = s.row.get(i, 0.0) + v
        s.col[j] = s.col.get(j, 0.0) + v
    return s


def srow(s, i):
    return s.row.get(i, 0.0)          # sam(i,'total')  (receipts, row total)


def scol(s, j):
    return s.col.get(j, 0.0)          # sam('total',j)  (outlays, column total)


def setsam(s, i, j, v):
    if v == 0:
        s.d.pop((i, j), None)
    else:
        s.d[(i, j)] = v


class UnsupportedFeature(Exception):
    pass


class DataError(Exception):
    pass


_SETS1 = ["t11", "t1", "t2", "tminrep", "tmaxrep", "tpovdata", "a", "aprv", "aagr", "aind", "aindmin", "aindman",
          "asernongov", "c", "cagr", "cind", "cindmin", "cindman", "csernongov", "f", "flab", "fcap", "fcapgov", "fcapgovinf2",
          "ins", "h", "hrur", "insgov", "insngov", "insrow", "tacd", "tax", "taximp", "taxcom", "taxact", "taxexp", "capins",
          "ced", "cencet", "ghg", "insngo", "intdomrow", "tace", "tacm", "taxva", "taxvac", "subcom", "capfin", "fcapgovinf",
          "hpovcpi", "inv", "dstk", "sdg", "p0", "u5mr", "matmr", "watar", "sanar", "cedu", "cedup1", "cedus", "cedut", "grd",
          "prmngr", "aces"]


def check_supported(D):
    for s in ("taxva", "taxvac", "subcom", "insngo", "intdomrow", "capfin", "ced", "cencet", "ghg", "fcapgovinf"):
        if not getset(D, s).isempty():
            raise UnsupportedFeature("set %s is not empty (not used by the GTAP datasets, not ported)" % s)
    m = getmset(D, "mapaggreg")
    if any(k[0] != k[1] for k in m):
        raise UnsupportedFeature("SAM aggregation (mapaggreg) is not ported")


def prepare(D):
    """Sets and data after data1/data2 (with the dataset template includes) and the SAM treatment of mod.gms
    (netting, scaling, balancing). Returns the name space C."""
    check_supported(D)
    C = NS()
    C.D = D
    for s in _SETS1:
        setattr(C, s, getset(D, s))
    for k, v in D.msets.items():
        setattr(C, k, set(v))
    for k, v in D.pars.items():
        if k == "sam":
            continue
        setattr(C, k, v.copy())
    for s in ("mfcapinv", "mactinv", "mfacnest", "mapaggreg", "mhpov", "trgyrsdg", "mchdc", "mflabc", "mwageprem",
              "mcedugrdlabent"):
        if not C.has(s):
            setattr(C, s, set())
    C.sdgmodel = ("sdgkeyindic" in D.pars) or not getset(D, "sdg").isempty()
    C.hh = C.h
    if "sam" not in D.pars:
        raise DataError("no SAM in the general-data workbook")
    S = SAMData()
    for k, v in D.pars["sam"].d.items():
        if v == 0:
            continue
        S.d[(k[0], k[1])] = v
    accset = set()
    for (i, j) in S.d:
        accset.add(i)
        accset.add(j)
    S.acc = [x for x in D.uel if x in accset]
    for x in sorted(accset):
        if x not in S.acc:
            S.acc.append(x)
    for (i, j), v in S.d.items():
        if v < 0 and not _neg_ok(C, i, j):
            raise DataError("negative SAM cell sam(%s,%s) = %s" % (i, j, v))
    # ---------------- netting of capital-account payments (mod.gms, "Data Aggregation")
    capins, insgov, insrow, h = C.capins, C.insgov, C.insrow, C.h
    for ci in capins:
        setsam(S, ci, ci, 0.0)
    for grp in (insrow, h):
        old = dict(S.d)

        def os_(i, j):
            return old.get((i, j), 0.0)
        for ci in capins:
            for cj in capins:
                if any(os_(ci, g) != 0 for g in insgov) and any(os_(cj, r) != 0 for r in grp):
                    setsam(S, ci, cj, os_(ci, cj) - os_(cj, ci))
        for ci in capins:
            for cj in capins:
                if any(S(cj, g) != 0 for g in insgov) and any(S(ci, r) != 0 for r in grp):
                    setsam(S, ci, cj, 0.0)
    # ---------------- scaling (mod.gms "Data Scaling")
    sc = C.scaling0
    for f in C.f:
        if sc[f] == 0 and f not in C.fcap:
            sc[f] = 1.0
    if sc["qlab"] == 0:
        sc["qlab"] = 1.0
    if sc["sam"] == 0:
        sc["sam"] = 1.0
    ssam = sc["sam"]
    slab = sc["qlab"]
    for k in list(S.d):
        S.d[k] *= ssam
    for p in ("drf0", "govinv0", "govcapstk00", "fdi0", "dkins0"):
        P = getattr(C, p)
        for k in list(P.d):
            P.d[k] *= ssam
    qfb = Par()
    for k, v in C.qfbase0.d.items():
        f = k[0]
        if f in C.flab:
            qfb[k] = v * slab
        elif sc[f] != 0:
            qfb[k] = v * sc[f]
        else:
            qfb[k] = v
    C.qfbase = qfb
    for p in ("pop0", "qenr00", "qenrnewoth0"):
        P = getattr(C, p)
        for k in list(P.d):
            P.d[k] *= slab
    C.govinv = C.govinv0.copy()
    # tax accounts with zero net receipts carry no revenue (no cells after sambal.inc in GAMS)
    for tx in C.tax:
        cells = [k for k in S.d if k[0] == tx]
        if not cells:
            continue
        tot = sum(S.d[k] for k in cells)
        if abs(tot) < 1e-9 * max(1.0, sum(abs(S.d[k]) for k in cells)):
            for k in cells:
                del S.d[k]
            for k in [k for k in S.d if k[1] == tx]:
                del S.d[k]
    # ---------------- SAM balancing (sambal.inc)
    for k in list(S.d):
        if abs(S.d[k]) < 1e-8:
            del S.d[k]
    settotals(S)
    sumabsdef = sum(abs(srow(S, a) - scol(S, a)) for a in S.acc)
    C.sumabsdef = sumabsdef
    if sumabsdef > 1e-6:
        tot = sum(srow(S, a) for a in S.acc)
        if sumabsdef > 0.01 * tot:
            worst = sorted([(abs(srow(S, a) - scol(S, a)), a) for a in S.acc], reverse=True)[0]
            raise DataError("SAM is not balanced: sum of absolute row-column imbalances = %.4g (largest: account %s, %.4g)"
                            % (sumabsdef / ssam, worst[1], worst[0] / ssam))
        sam_balance(S, C)
        settotals(S)
    C.S = S
    return C


def _neg_ok(C, i, j):
    """Negative SAM cells that GAMS accepts (samlegalneg in diagnostics-data.inc)."""
    S = C.D.pars["sam"]

    def mcap(ci, x):
        return S[ci, x] != 0
    if i in C.taxva and j in C.a:
        return True
    if i in C.taxact and j in C.a:
        return True
    if (i in C.taxexp or i in C.taximp or i in C.taxcom) and j in C.c:
        return True
    if i in C.capins and j in C.ins and mcap(i, j):
        return True
    if i in C.insgov and j in C.tax:
        return True
    if i in C.capins and j in C.capins:
        return True
    if i in C.capfin or j in C.capfin:
        return True
    if i in C.inv and j in C.capins:
        return True
    if i in C.dstk and j in C.capins:
        return True
    if i in C.c and j in C.dstk:
        return True
    return False


def sam_balance(S, C):
    """SAM balancing of sambal.inc: cross-entropy program (minimise sum COEFF*(log(COEFF+delta) - log(coeff0+delta)))
    subject to row = column totals, sum of coefficients = 1 and, for households, savings share = capital-income share
    (savcapshr). Solved through its first-order (KKT) conditions as an MCP. One row-column balance and one savcapshr
    equation are redundant and dropped (the primal solution is unchanged)."""
    acc = S.acc
    settotals(S)
    irow = set(acc)
    for a in acc:
        if srow(S, a) <= 0:
            irow.discard(a)
            r = srow(S, a)
            c = scol(S, a)
            for b in acc:
                v = S(b, a)
                if v != 0 and r != 0:
                    S.d[(b, a)] = v * c / r
    totw = sum(S.d.values())
    dl = 1e-5
    dl2 = 1e-8 / totw
    cells = [(k, v / totw) for k, v in S.d.items() if v > 0 and k[0] in irow and k[1] in irow]
    fixedc = {k: v / totw for k, v in S.d.items() if not (v > 0 and k[0] in irow and k[1] in irow)}
    n = len(cells)
    idx = {cells[i][0]: i for i in range(n)}
    nv = 0
    x = [Var(i) for i in range(n)]
    nv = n
    rows = [a for a in acc if a in irow]
    bal = rows[:-1]
    lam = {}
    for a in bal:
        lam[a] = Var(nv)
        nv += 1
    mu = Var(nv)
    nv += 1
    hh = [h for h in C.h if any(S(ci, h) != 0 for ci in C.capins) and any(S(h, f) != 0 for f in C.fcap)]
    shh = hh[:-1]
    nu = {}
    for h in shh:
        nu[h] = Var(nv)
        nv += 1

    def cval(k):
        return x[idx[k]] if k in idx else fixedc.get(k, 0.0)
    hhcap = [(ci, h) for h in C.h for ci in C.capins if S(ci, h) != 0]
    hhfac = [(h, f) for h in C.h for f in C.fcap if S(h, f) != 0]

    def sav(h):
        return xsum(cval(k) for k in hhcap if k[1] == h)

    def kin(h):
        return xsum(cval(k) for k in hhfac if k[0] == h)
    Ssum = xsum(cval(k) for k in hhcap)
    Ksum = xsum(cval(k) for k in hhfac)
    hhcapS = set(hhcap)
    hhfacS = set(hhfac)

    def dsav(h, k):
        e = 0.0
        if k[1] == h and k in hhcapS:
            e = e + Ksum
        if k in hhfacS:
            e = e + sav(h)
        if k[0] == h and k in hhfacS:
            e = e - Ssum
        if k in hhcapS:
            e = e - kin(h)
        return e
    eqs = []
    for i in range(n):
        k = cells[i][0]
        c0 = cells[i][1]
        ex = xlog(x[i] + dl) - np.log(c0 + dl) + x[i] / (x[i] + dl) - mu
        if k[1] in lam:
            ex = ex - lam[k[1]]
        if k[0] in lam:
            ex = ex + lam[k[0]]
        for h in shh:
            d = dsav(h, k)
            if not (isinstance(d, float) and d == 0):
                ex = ex - nu[h] * d
        eqs.append(ex)
    for a in bal:
        eqs.append(xsum(cval((b, a)) for b in acc) - xsum(cval((a, b)) for b in acc))
    eqs.append(xsum(x) + sum(fixedc.values()) - 1.0)
    for h in shh:
        eqs.append(sav(h) * Ksum - kin(h) * Ssum)
    T = Tape(eqs, nv)
    x0 = np.zeros(nv)
    x0[:n] = [c[1] for c in cells]
    x0[mu.i] = 1.0          # multiplier of sum(x) = 1: x/(x+delta) ~ 1 at the prior
    lo = np.full(nv, -np.inf)
    lo[:n] = dl2
    r = mcp.solve(T, x0, lo=lo, tol=1e-13, accept=1e-11, maxit=1000)
    if not r.ok:
        raise DataError("SAM balancing (cross-entropy, sambal.inc) failed: %s" % r.message)
    for i in range(n):
        S.d[cells[i][0]] = r.x[i] * totw
    return S

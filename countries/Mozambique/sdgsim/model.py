"""The SDGSIM model for one year (mod.gms equation definitions and the MODEL SDGSIM statement).
Year-by-year solution ("multi-pass"): lagged variables are constants from the previous year. Matched equation-variable
pairs follow the MODEL statement; a pair is dropped when its variable is fixed; unmatched equations are paired with the
remaining free variables (as GAMS does for MCP models)."""
import math

from .calib import srow
from .closure import bounds, fixval, laglev, lev, startval
from .expr import Var, isnum, pw, xexp, xprod, xsum

NAN = float("nan")


def is0(x):
    return isnum(x) and x == 0


class EqRec:
    __slots__ = ("name", "idx", "f", "mvar", "typ")

    def __init__(self, name, idx, f, mvar, typ):
        self.name = name
        self.idx = idx
        self.f = f
        self.mvar = mvar
        self.typ = typ


class YearModel:
    def __init__(self, R, t, tp):
        self.R = R
        self.t = t
        self.tp = tp
        self.vars = {}          # (name, idx) -> Var
        self.keys = []          # index -> (name, idx)
        self.start = []
        self.lo = []
        self.up = []
        self.fixcache = {}
        self.eqs = []


_MISS = object()


def V(Y, n, *idx):
    """Current-year variable (Var or fixed value)."""
    key = (n, idx)
    fx = Y.fixcache.get(key, _MISS)
    if fx is _MISS:
        fx = fixval(Y.R, n, idx, Y.t)
        if fx is not None:
            fx = float(fx)
        Y.fixcache[key] = fx
    if fx is not None:
        return fx
    x = Y.vars.get(key)
    if x is None:
        x = Var(len(Y.keys))
        Y.vars[key] = x
        Y.keys.append(key)
        Y.start.append(startval(Y.R, n, idx, Y.t))
        lo, up = bounds(Y.R, n, idx, Y.t)
        Y.lo.append(lo)
        Y.up.append(up)
    return x


def VL(Y, n, *idx):
    """Lagged variable (level of year tp)."""
    return laglev(Y.R, n, idx, Y.tp)


def VT(Y, n, tt, *idx):
    """Level of any year (current year: variable)."""
    return V(Y, n, *idx) if tt == Y.t else laglev(Y.R, n, idx, tt)


def addeq(Y, name, idx, lhs, rhs, mvar=None, typ="E"):
    Y.eqs.append(EqRec(name, idx, lhs - rhs, mvar, typ))


def build_equations(Y):
    """All equation instances of year t (mod.gms equation definitions, restricted to the features of the datasets)."""
    R = Y.R
    C = R.C
    P = R.P
    t = Y.t
    tp = Y.tp
    T0 = tp == ""
    S = C.S
    a, c, f, ins, h, hh = C.a, C.c, C.f, C.ins, C.h, C.hh
    insgov, insrow, insdng, flab, fcap = C.insgov, C.insrow, C.insdng, C.flab, C.fcap
    taximp, taxexp, taxcom, taxact, taxdir = C.taximp, C.taxexp, C.taxcom, C.taxact, C.taxdir
    cd, ce, cm, ct, inv, dstk = C.cd, C.ce, C.cm, C.ct, C.inv, C.dstk

    def v(n, *i):
        return V(Y, n, *i)

    def vl(n, *i):
        return VL(Y, n, *i)

    def GRS(tx):
        return v("GOVRECSCAL", tx)
    TDS = v("TDOMSCAL")
    EXR = v("EXR")
    CPI = v("CPI")

    def td01(x, y):
        return P.td01[x, y, t]

    def pqd(cc):
        return v("PQ", cc)

    def ngs(x):
        return v("NGOVPAYSCAL", x)

    def gss(x):
        return v("GOVSPNDSCAL", x)

    # ---------------- price block
    for cc in cm:
        tmscal = P.tmscal[cc, t]
        addeq(Y, "PMDEF", (cc,), v("PM", cc),
              xsum([v("PWM", cc) * (1.0 if P.tm[cc, t] * tmscal == 0 else 1 + xsum(GRS(tx) for tx in taximp) * P.tm[cc, t] * tmscal) * EXR] +
                   [pqd(x) * P.icm[x, cc, t] for x in ct if P.icm[x, cc, t] != 0]))
    for cc in ce:
        addeq(Y, "PEDEF", (cc,), v("PE", cc),
              xsum([v("PWE", cc) * (1.0 if P.te[cc, t] == 0 else 1 - xsum(GRS(tx) for tx in taxexp) * P.te[cc, t]) * EXR] +
                   [-pqd(x) * P.ice[x, cc, t] for x in ct if P.ice[x, cc, t] != 0]), ("PE", (cc,)))
    for cc in cd:
        addeq(Y, "PDDDEF", (cc,), v("PDD", cc),
              xsum([v("PDS", cc)] + [pqd(x) * P.icd[x, cc, t] for x in ct if P.icd[x, cc, t] != 0]), ("PDD", (cc,)))
    for cc in c:
        if not (cc in cd or cc in cm):
            continue
        tdc = xsum(td01(tx, cc) for tx in taxcom)
        tqv = v("TQ", cc)
        addeq(Y, "PQDEF", (cc,),
              v("PQ", cc) * (1.0 if is0(tqv) else (1 - (1 + tdc * TDS) * xsum(GRS(tx) for tx in taxcom) * tqv)) * v("QQ", cc),
              v("PDD", cc) * v("QD", cc) + v("PM", cc) * v("QM", cc))
    for cc in c:
        if not (cc in cd or cc in ce):
            continue
        addeq(Y, "PXDEF", (cc,), v("PX", cc) * v("QX", cc), v("PDS", cc) * v("QD", cc) + v("PE", cc) * v("QE", cc), ("PX", (cc,)))
    for aa in a:
        addeq(Y, "PADEF", (aa,), v("PA", aa), xsum(v("PXAC", aa, cc) * P.theta[aa, cc] for cc in c if P.theta[aa, cc] != 0))
        icas = [cc for cc in c if P.ica[cc, aa, t] != 0]
        if icas:
            addeq(Y, "PINTADEF", (aa,), v("PINTA", aa), xsum(pqd(cc) * P.ica[cc, aa, t] for cc in icas), ("PINTA", (aa,)))
        addeq(Y, "PVADEF", (aa,),
              v("PA", aa) * (1.0 if P.ta[aa, t] == 0 else (1 - xsum((1 + td01(tx, aa) * TDS) * GRS(tx) for tx in taxact) * P.ta[aa, t])) * v("QA", aa),
              v("PVA", aa) * v("QVA", aa) + v("PINTA", aa) * v("QINTA", aa), ("PVA", (aa,)))
    addeq(Y, "CPIDEF", (), CPI, xsum(C.cwts[cc, x] * pqd(cc) for cc in c for x in h if C.cwts[cc, x] != 0) / C.cpiind)
    addeq(Y, "DPIDEF", (), v("DPI"), xsum(C.dwts[cc] * v("PDS", cc) for cc in cd))

    # ---------------- production and trade
    for aa in a:
        addeq(Y, "LEOAGGVA", (aa,), v("QVA", aa), P.iva[aa, t] * v("QA", aa), ("QA", (aa,)))
        if C.inta0[aa, C.tmin] != 0:
            addeq(Y, "LEOAGGINT", (aa,), v("QINTA", aa), P.inta[aa, t] * v("QA", aa), ("QINTA", (aa,)))
        fs = [ff for ff in f if C.delta_va[ff, aa] != 0]
        rho = C.rho_va[aa]
        if fs:
            inner = xsum(C.delta_va[ff, aa] * pw(v("FPRD", ff, aa) * v("QF", ff, aa), -rho) for ff in fs)
            addeq(Y, "CESVAPRD1", (aa,), v("QVA1", aa), v("ALPHAVA", aa) * pw(inner, -1 / rho), ("QVA1", (aa,)))
            shr = 1 - xsum(v("SHROPSURP", fp, aa) for fp in f if fp in C.fvanotvafn)
            for ff in fs:
                addeq(Y, "CESVAFOC", (ff, aa), v("WF", ff) * v("WFDIST", ff, aa),
                      shr * v("PVA", aa) * v("QVA", aa) * pw(inner, -1) * C.delta_va[ff, aa] * pw(v("FPRD", ff, aa), -rho) *
                      pw(v("QF", ff, aa), -rho - 1), ("QF", (ff, aa)))
        else:
            addeq(Y, "CESVAPRD1", (aa,), v("QVA1", aa), 0.0, ("QVA1", (aa,)))
        adj = []
        for ff in fcap:
            if not (P.mpcapgov[ff] != 0 and P.mtfp[aa, ff] != 0):
                continue
            adj.append((xsum(v("QFINS", i, ff) for i in ins) - sum(P.qfins0base[i, ff, t] for i in ins)) * P.mpk[aa, ff, t] *
                       (v("QVA1", aa) / P.qva10[aa, t]))
        addeq(Y, "QVADEF", (aa,), v("QVA", aa), xsum([v("QVA1", aa)] + adj), ("QVA", (aa,)))
        for ff in f:
            if (ff, aa) in C.mfa and ff in C.faggtop:
                addeq(Y, "QFAGGTOPDEF", (ff, aa), v("QFAGGTOP", ff, aa), v("QF", ff, aa), ("QFAGGTOP", (ff, aa)))
    for aa in a:
        for ff in f:
            fps = [fp for fp in f if (fp, ff, aa) in C.mfa2]
            if not fps:
                continue
            r2 = C.rho_va2[ff, aa]
            inner = xsum(C.delta_va2[fp, ff, aa] * pw(v("FPRD", fp, aa) * v("QF", fp, aa), -r2) for fp in fps)
            addeq(Y, "CESVAPRD2", (ff, aa), v("QF", ff, aa), C.alpha_va200[ff, aa] * pw(inner, -1 / r2))
            for fp in fps:
                addeq(Y, "CESVAFOC2", (fp, ff, aa), v("WF", fp) * v("WFDIST", fp, aa),
                      v("WF", ff) * v("WFDIST", ff, aa) * v("QF", ff, aa) * pw(inner, -1) * C.delta_va2[fp, ff, aa] *
                      pw(v("FPRD", fp, aa), -r2) * pw(v("QF", fp, aa), -r2 - 1))
    for cc in c:
        for aa in a:
            if P.ica[cc, aa, t] != 0:
                addeq(Y, "INTDEM", (cc, aa), v("QINT", cc, aa), P.ica[cc, aa, t] * v("QINTA", aa), ("QINT", (cc, aa)))
    for aa in a:
        for cc in c:
            if P.theta[aa, cc] != 0:
                addeq(Y, "COMPRDFN", (aa, cc), v("QXAC", aa, cc), P.theta[aa, cc] * v("QA", aa))
    for cc in c:
        if not (cc in cd or cc in ce):
            continue
        as_ = [aa for aa in a if C.delta_ac[aa, cc] != 0]
        rho = C.rho_ac[cc]
        inner = xsum(C.delta_ac[aa, cc] * pw(v("QXAC", aa, cc), -rho) for aa in as_)
        addeq(Y, "OUTAGGFN", (cc,), v("QX", cc), C.alpha_ac[cc] * pw(inner, -1 / rho), ("QX", (cc,)))
        for aa in as_:
            addeq(Y, "OUTAGGFOC", (aa, cc), v("PXAC", aa, cc),
                  v("PX", cc) * v("QX", cc) * pw(inner, -1) * C.delta_ac[aa, cc] * pw(v("QXAC", aa, cc), -rho - 1), ("QXAC", (aa, cc)))
    for cc in c:
        if cc in C.cecet and cc in cd:
            rt = P.rho_t[cc, t]
            dt = P.delta_t[cc, t]
            addeq(Y, "CET", (cc,), v("QX", cc),
                  P.alpha_t[cc, t] * pw(dt * pw(v("QE", cc), rt) + (1 - dt) * pw(v("QD", cc), rt), 1 / rt))
            addeq(Y, "ESUPPLY", (cc,), v("QE", cc),
                  v("QD", cc) * pw((v("PE", cc) / v("PDS", cc)) * ((1 - dt) / dt), 1 / (rt - 1)), ("QE", (cc,)))
        if (cc in cd and cc not in ce) or (cc in ce and cc not in cd) or (cc in cd and cc in ce and cc not in C.cecet):
            addeq(Y, "CET2", (cc,), v("QX", cc), v("QD", cc) + v("QE", cc))
        if cc in cm and cc in cd:
            rq = C.rho_q[cc]
            dq = P.delta_q[cc, t]
            addeq(Y, "ARMINGTON", (cc,), v("QQ", cc),
                  P.alpha_q[cc, t] * pw(dq * pw(v("QM", cc), -rq) + (1 - dq) * pw(v("QD", cc), -rq), -1 / rq))
            addeq(Y, "COSTMIN", (cc,), v("QM", cc),
                  v("QD", cc) * pw((v("PDD", cc) / v("PM", cc)) * (dq / (1 - dq)), 1 / (1 + rq)), ("QM", (cc,)))
        if (cc in cd and cc not in cm) or (cc in cm and cc not in cd):
            addeq(Y, "ARMINGTON2", (cc,), v("QQ", cc), v("QD", cc) + v("QM", cc))
    for x in ct:
        addeq(Y, "QTDEM", (x,), v("QT", x),
              xsum(P.icm[x, cp, t] * v("QM", cp) + P.ice[x, cp, t] * v("QE", cp) + P.icd[x, cp, t] * v("QD", cp) for cp in c
                   if P.icm[x, cp, t] != 0 or P.ice[x, cp, t] != 0 or P.icd[x, cp, t] != 0), ("QT", (x,)))

    # ---------------- institutions
    for ff in f:
        if srow(S, ff) == 0:
            continue
        terms = []
        if ff in C.fvafn or ff in C.fvanotvafn:
            for aa in a:
                if not (S(ff, aa) != 0 or (ff, aa) in C.mfa):
                    continue
                terms.append(v("WF", ff) * v("WFDIST", ff, aa) * v("QF", ff, aa))
        for r in insrow:
            x = v("TRNSFR", ff, r)
            if is0(x):
                continue
            terms.append(ngs("trfacrow") * x * EXR)
        addeq(Y, "YFDEF", (ff,), v("YF", ff), xsum(terms), ("YF", (ff,)))
    shif0 = P.shif0
    for ff in f:
        for i in ins:
            if shif0[i, ff, t] == 0:
                continue
            if ff in C.fvafn:
                addeq(Y, "SHIFDEF", (i, ff), v("SHIF", i, ff) * (1 + v("SHIFADJ", i, ff)),
                      v("QFINS", i, ff) / xsum(v("QFINS", ip, ff) for ip in ins if shif0[ip, ff, t] != 0), ("SHIF", (i, ff)))
            addeq(Y, "YIFDEF", (i, ff),
                  v("YIF", i, ff) * xsum(v("SHIF", ip, ff) * (1 + v("SHIFADJ", i, ff)) for ip in ins if shif0[ip, ff, t] != 0),
                  v("SHIF", i, ff) * (1 + v("SHIFADJ", i, ff)) * (1 - P.tf[ff, t]) * v("YF", ff))

    def disp(x):
        return (1 - v("TINS", x)) * v("YI", x) - v("INSSAV", x)

    def shiiterm(i, x):
        if i in insgov:
            return P.shii[i, x, t] * GRS("trgovngov")
        if i in insrow:
            return P.shii[i, x, t] * ngs("trrowngov")
        return P.shii[i, x, t]
    for i in ins:
        for x in insdng:
            if P.shii[i, x, t] == 0:
                continue
            addeq(Y, "TRIIDEF", (i, x), v("TRII", i, x), shiiterm(i, x) * disp(x), ("TRII", (i, x)))

    def govtr(x):
        return xsum((1 + P.govtrnsfr01[x, t] * v("GOVTRNSFRADJ")) * (v("TRNSFRPC", x, g) + P.govtrnsfr01[x, t] * v("GOVTRNSFRADJ2"))
                    for g in insgov)
    for x in insdng:
        terms = []
        for ff in f:
            if shif0[x, ff, t] != 0:
                terms.append(v("YIF", x, ff))
        for xp in insdng:
            if P.shii[x, xp, t] != 0:
                terms.append(v("TRII", x, xp))
        for g in insgov:
            tr = v("TRNSFR", x, g)
            if not is0(tr):
                terms.append(gss("trngovgov") * tr * CPI)
        if x in hh:
            gt = govtr(x)
            if not is0(gt):
                terms.append(gss("trngovgov") * gt * v("POP", x) * CPI)
        for r in insrow:
            tr = v("TRNSFR", x, r)
            if not is0(tr):
                terms.append(ngs("trngovrow") * tr * EXR)
            tpc = v("TRNSFRPC", x, r)
            if x in hh and not is0(tpc):
                terms.append(ngs("trngovrow") * tpc * v("POP", x) * EXR)
        addeq(Y, "YIDEF", (x,), v("YI", x), xsum(terms), ("YI", (x,)))
        if P.tinsbar[x, t] != 0:
            addeq(Y, "TINSDEF", (x,), v("TINS", x),
                  (1 + xsum(td01(tx, x) for tx in taxdir) * TDS) * (P.tinsbar[x, t] * (1 + v("TINSADJ") * P.tins01[x]) + v("DTINS") * P.tins01[x]),
                  ("TINS", (x,)))
        if P.mps0lev[x, t] != 0:
            addeq(Y, "MPSDEF", (x,), v("MPS", x),
                  P.mpsbar[x, t] * pw((1 - v("TINS", x)) * v("YI", x) / v("POP", x), P.rho_sav[x]) * (1 + v("MPSADJ") * P.mps01[x]) +
                  v("DMPS") * P.mps01[x], ("MPS", (x,)))
            addeq(Y, "INSSAVDEF", (x,), v("INSSAV", x),
                  P.alpha_sav[x, t] * v("POP", x) * CPI + v("MPS", x) * (1 - v("TINS", x)) * v("YI", x), ("INSSAV", (x,)))
    for x in h:
        sh = xsum(shiiterm(i, x) for i in ins if P.shii[i, x, t] != 0)
        addeq(Y, "EHDEF", (x,), v("EH", x), (1 - sh) * disp(x), ("EH", (x,)))
    for x in h:
        cs = [cc for cc in c if C.beta_m00[cc, x] != 0]
        supern = v("EH", x) / v("POP", x) - xsum(pqd(cp) * C.gamma_m[cp, x] for cp in c if C.gamma_m[cp, x] != 0)
        for cc in cs:
            addeq(Y, "HMDEM", (cc, x), pqd(cc) * v("QH", cc, x),
                  v("POP", x) * (pqd(cc) * C.gamma_m[cc, x] + P.beta_m[cc, x, t] * supern), ("QH", (cc, x)))
    # government
    yg = []
    for x in insdng:
        yg.append(v("TINS", x) * v("YI", x))
    for ff in f:
        if P.tf[ff, t] != 0:
            yg.append(P.tf[ff, t] * v("YF", ff))
    for aa in a:
        if P.ta[aa, t] != 0:
            yg.append(xsum((1 + td01(tx, aa) * TDS) * GRS(tx) for tx in taxact) * P.ta[aa, t] * v("PA", aa) * v("QA", aa))
    for cc in c:
        if P.tm[cc, t] != 0 and P.tmscal[cc, t] != 0:
            yg.append(xsum(GRS(tx) for tx in taximp) * P.tm[cc, t] * P.tmscal[cc, t] * v("PWM", cc) * v("QM", cc) * EXR)
        if P.te[cc, t] != 0:
            yg.append(xsum(GRS(tx) for tx in taxexp) * P.te[cc, t] * v("PWE", cc) * v("QE", cc) * EXR)
        tq = v("TQ", cc)
        if not is0(tq):
            yg.append(xsum((1 + td01(tx, cc) * TDS) * GRS(tx) for tx in taxcom) * tq * v("PQ", cc) * v("QQ", cc))
    for g in insgov:
        for x in insdng:
            if P.shii[g, x, t] != 0:
                yg.append(v("TRII", g, x))
        for ff in f:
            if shif0[g, ff, t] != 0:
                yg.append(v("YIF", g, ff))
        for r in insrow:
            if lev(R.L0, "TRNSFR", (g, r, t)) != 0:
                yg.append(v("TRNSFR", g, r) * EXR)
    addeq(Y, "YGDEF", (), v("YG"), xsum(yg), ("YG", ()))
    eg = []
    for cc in c:
        for g in insgov:
            if S(cc, g) != 0:
                eg.append(pqd(cc) * v("QG", cc))
    for x in C.insdnh:
        for g in insgov:
            tr = v("TRNSFR", x, g)
            if not is0(tr):
                eg.append(gss("trngovgov") * tr * CPI)
    gts = [(x, govtr(x)) for x in hh]
    gts = [(x, gt) for (x, gt) in gts if not is0(gt)]
    if gts:
        eg.append(gss("trngovgov") * xsum(gt * v("POP", x) for (x, gt) in gts) * CPI)
    for r in insrow:
        for g in insgov:
            tr = v("TRNSFR", r, g)
            if not is0(tr):
                eg.append(gss("trrowgov") * tr * EXR)
    addeq(Y, "EGDEF", (), v("EG"), xsum(eg), ("EG", ()))
    if not T0:
        for cc in c:
            if C.qg00[cc] == 0:
                continue
            addeq(Y, "QGDEF", (cc,), v("QG", cc),
                  (1 + P.qggrwbar[cc, t] + xsum(P.qg01[cc, cp, t] * v("QGGRW", cp) for cp in c if P.qg01[cc, cp, t] != 0)) * vl("QG", cc))
    addeq(Y, "GSAVDEF", (), v("GSAV"), v("YG") - v("EG"))

    # ---------------- investment
    if not T0:
        for ff in C.fcapgovinf2:
            addeq(Y, "DKGOVDEF3", (ff,), xsum(v("DKINS", g, ff) for g in insgov),
                  sum(vl("DKINS", g, ff) for g in insgov) * (1 + P.qfggrwbar[ff, t] + v("QFGGRW", ff)))
    for ff in fcap:
        ivs = [iv for iv in inv if (ff, iv) in C.mfcapinv]
        if not ivs:
            continue
        addeq(Y, "PKDEF", (ff,), v("PK", ff), xsum(P.capcomp[cc, ff, t] * pqd(cc) for cc in c for iv in ivs if P.capcomp[cc, ff, t] != 0),
              ("PK", (ff,)))
    addeq(Y, "GOVINVFUND", (), xsum(v("PK", ff) * v("DKINS", g, ff) for g in insgov for ff in fcap),
          v("GSAV") - xsum(pqd(cc) * P.qdstg[cc, t] for cc in c if P.qdstg[cc, t] != 0) + v("NDFG") + v("NFFG") * EXR)
    addeq(Y, "NGOVINVFUND", (), v("INVVALDNG"),
          xsum([v("INSSAV", x) for x in insdng] + [ngs("nffngov") * v("NFFDNG") * EXR, -v("DRF") * EXR, -v("NDFG")] +
               [-ngs("dstkngov") * pqd(cc) * P.qdstdng[cc, t] for cc in c if P.qdstdng[cc, t] != 0]), ("INVVALDNG", ()))
    totsav = xsum(v("INSSAV", x) for x in insdng)
    for x in insdng:
        if C.invval00[x] != 0:
            addeq(Y, "NGOVINVFUND2", (x,), v("INVVAL", x), v("INVVALDNG") * v("INSSAV", x) / totsav, ("INVVAL", (x,)))
    for i in C.insng:
        for ff in fcap:
            if P.gfcfshr[ff, i, t] == 0:
                continue
            addeq(Y, "DKNGOVDEF", (i, ff), v("PK", ff) * v("DKINS", i, ff),
                  P.gfcfshr[ff, i, t] * (v("INVVAL", i) + ngs("fdiz") * P.fdi[i, t] * EXR))
    for cc in c:
        for iv in inv:
            fs = [ff for ff in fcap if (ff, iv) in C.mfcapinv and P.capcomp[cc, ff, t] != 0]
            if not fs:
                continue
            addeq(Y, "INVDEMTOT", (cc, iv), v("QINV", cc, iv),
                  xsum(P.capcomp[cc, ff, t] * xsum(v("DKINS", i, ff) for i in ins) for ff in fs), ("QINV", (cc, iv)))

    # ---------------- system constraints and macro
    lhs = []
    for cc in cm:
        lhs.append(v("PWM", cc) * v("QM", cc))
    for r in insrow:
        for ff in f:
            if shif0[r, ff, t] != 0:
                lhs.append(v("YIF", r, ff) / EXR)
        for x in insdng:
            if P.shii[r, x, t] != 0:
                lhs.append(v("TRII", r, x) / EXR)
        for g in insgov:
            tr = v("TRNSFR", r, g)
            if not is0(tr):
                lhs.append(gss("trrowgov") * tr)
    rhs = []
    for cc in ce:
        rhs.append(v("PWE", cc) * v("QE", cc))
    for r in insrow:
        for g in insgov:
            if lev(R.L0, "TRNSFR", (g, r, t)) != 0:
                rhs.append(v("TRNSFR", g, r))
        for x in hh:
            tpc = v("TRNSFRPC", x, r)
            if not is0(tpc):
                rhs.append(ngs("trngovrow") * tpc * v("POP", x))
        for ff in f:
            tr = v("TRNSFR", ff, r)
            if not is0(tr):
                rhs.append(ngs("trfacrow") * tr)
    rhs.append(v("FSAV"))
    rhs.append(v("WALRAS"))
    addeq(Y, "CURACCBAL", (), xsum(lhs), xsum(rhs))
    addeq(Y, "CAPACCBAL", (), v("FSAV"),
          ngs("nffngov") * v("NFFDNG") + v("NFFG") + ngs("fdiz") * sum(P.fdi[r, t] for r in insrow) - v("DRF"), ("FSAV", ()))
    for cc in c:
        terms = []
        for aa in a:
            if P.ica[cc, aa, t] != 0:
                terms.append(v("QINT", cc, aa))
        for x in h:
            if C.beta_m00[cc, x] != 0:
                terms.append(v("QH", cc, x))
        terms.append(v("QG", cc))
        for iv in inv:
            if any((ff, iv) in C.mfcapinv and P.capcomp[cc, ff, t] != 0 for ff in fcap):
                terms.append(v("QINV", cc, iv))
        if cc in ct:
            terms.append(v("QT", cc))
        terms.append(P.qdstg[cc, t])
        if P.qdstdng[cc, t] != 0:
            terms.append(ngs("dstkngov") * P.qdstdng[cc, t])
        addeq(Y, "COMEQUIL", (cc,), v("QQ", cc), xsum(terms))
    for ff in C.fvafn:
        addeq(Y, "FACEQUIL", (ff,), xsum(v("QF", ff, aa) for aa in a if (ff, aa) in C.mfa or any((ff, fp, aa) in C.mfa2 for fp in f)),
              (1 - v("UERAT", ff)) * xsum(v("QFINS", i, ff) for i in ins))
        if R.fuendog[ff]:
            def phi(x):
                return P.phi_wf[ff, x]
            addeq(Y, "WFRESDEF", (ff,), v("WFRES", ff),
                  C.wf00[ff] * pw(v("QHPC") / C.qhpc00, phi("qhpc")) * pw(v("PVAAVG") / C.pvaavg00, phi("pva")) *
                  pw((1 - v("UERAT", ff)) / (1 - C.uerat00[ff]), phi("erat")) * pw(v("UERAT", ff) / C.uerat00[ff], phi("uerat")) *
                  pw(CPI, phi("cpi")), ("WFRES", (ff,)))
            addeq(Y, "WFCONST", (ff,), v("WF", ff), v("WFRES", ff), ("UERAT", (ff,)), typ="G")
    addeq(Y, "PVAAVGDEF", (), v("PVAAVG"), xsum(v("PVA", aa) * v("QVA", aa) for aa in a) / xsum(v("QVA", aa) for aa in a), ("PVAAVG", ()))
    for (ff, aa) in sorted(C.fcapprvlowlim):
        if not T0:
            addeq(Y, "QFCAPLOWLIM", (ff, aa), (1 - P.depr[ff, tp]) * vl("QF", ff, aa), v("QF", ff, aa), ("WFDISTCAP", (ff, aa)), typ="L")
        addeq(Y, "WFDISTCAPDEF", (ff, aa), v("WFDIST", ff, aa), v("WFDISTCAP", ff, aa))
    # nominal aggregates
    invcc = {}

    def hasinv(cc, iv):
        k = (cc, iv)
        r = invcc.get(k)
        if r is None:
            r = any((ff, iv) in C.mfcapinv and P.capcomp[cc, ff, t] != 0 for ff in fcap)
            invcc[k] = r
        return r
    hcons = xsum(pqd(cc) * v("QH", cc, x) for cc in c for x in h if C.beta_m00[cc, x] != 0)
    gcons = xsum(pqd(cc) * v("QG", cc) for cc in c for g in insgov if S(cc, g) != 0)
    invv = xsum(pqd(cc) * v("QINV", cc, iv) for cc in c for iv in inv if hasinv(cc, iv))
    dstg = xsum(pqd(cc) * P.qdstg[cc, t] for cc in c if P.qdstg[cc, t] != 0)
    dstn = xsum(ngs("dstkngov") * pqd(cc) * P.qdstdng[cc, t] for cc in c if P.qdstdng[cc, t] != 0)
    absn = xsum([hcons, gcons, invv, dstg, dstn])
    addeq(Y, "GDPNOMDEF", (), v("GDPNOM"),
          xsum([absn] + [EXR * v("PWE", cc) * v("QE", cc) for cc in ce] + [-EXR * v("PWM", cc) * v("QM", cc) for cc in cm]), ("GDPNOM", ()))
    addeq(Y, "ABSNOMDEF", (), v("ABSNOM"), absn, ("ABSNOM", ()))

    def dkngov_val(i):
        return xsum(pqd(cc) * P.capcomp[cc, ff, t] * v("DKINS", i, ff) for ff in fcap for cc in c
                    if P.capcomp[cc, ff, t] != 0 and any((ff, iv) in C.mfcapinv for iv in inv))
    for x in C.acngovpay:
        if C.ngovpay00[x] == 0:
            continue
        if x == "trngovrow":
            e = ngs("trngovrow") * EXR * xsum(v("TRNSFRPC", y, r) * v("POP", y) for y in hh for r in insrow)
        elif x == "trrowngov":
            e = xsum(v("TRII", r, y) for r in insrow for y in insdng if P.shii[r, y, t] != 0)
        elif x == "trfacrow":
            e = ngs("trfacrow") * EXR * xsum(v("TRNSFR", ff, r) for ff in f for r in insrow)
        elif x == "nffngov":
            e = ngs("nffngov") * EXR * v("NFFDNG")
        elif x == "fdiz":
            e = ngs("fdiz") * EXR * sum(P.fdi[r, t] for r in insrow)
        elif x == "dkngov":
            e = xsum(dkngov_val(i) for i in insdng)
        elif x == "dstkngov":
            e = dstn
        else:
            raise ValueError("NGOVPAY item %s" % x)
        addeq(Y, "NGOVPAYDEF", (x,), v("NGOVPAY", x), e)
        addeq(Y, "NGOVPAYGDPDEF", (x,), v("NGOVPAYGDP", x) * v("GDPNOM"), v("NGOVPAY", x))
        addeq(Y, "NGOVPAYABSDEF", (x,), v("NGOVPAYABS", x) * v("ABSNOM"), v("NGOVPAY", x))
    if not T0:
        for ff in fcap:
            if C.dknggdp00[ff] == 0:
                continue
            val = xsum(pqd(cc) * P.capcomp[cc, ff, t] * xsum(v("DKINS", i, ff) for i in C.insng) for cc in c if P.capcomp[cc, ff, t] != 0)
            addeq(Y, "DKNGGDPDEF", (ff,), v("DKNGGDP", ff) * v("GDPNOM"), val)
            addeq(Y, "DKNGABSDEF", (ff,), v("DKNGABS", ff) * v("ABSNOM"), val)

    def govinvval(ff):
        return xsum(pqd(cc) * P.capcomp[cc, ff, t] * v("DKINS", g, ff) for g in insgov for cc in c
                    if P.capcomp[cc, ff, t] != 0 and any((ff, iv) in C.mfcapinv for iv in inv))
    for x in C.acgovspnd:
        if C.govspnd00[x] == 0:
            continue
        terms = []
        if (x, x) in C.macgovdem and x in c:
            terms.append(pqd(x) * v("QG", x))
        if (x, x) in C.macgovdem and x in fcap:
            terms.append(govinvval(x))
        if x == "trngovgov":
            terms.append(gss("trngovgov") * (xsum(v("TRNSFR", y, g) for y in C.insdnh for g in insgov) * CPI +
                                             xsum(v("TRNSFRPC", y, g) * v("POP", y) for y in hh for g in insgov) * CPI))
        elif x == "trrowgov":
            terms.append(gss("trrowgov") * xsum(v("TRNSFR", r, g) for r in insrow for g in insgov) * EXR)
        elif x == "qgz":
            terms.append(gcons)
        elif x == "dkgovz":
            terms.append(xsum(govinvval(ff) for ff in fcap))
        addeq(Y, "GOVSPNDDEF", (x,), v("GOVSPND", x), xsum(terms))
        if not T0:
            addeq(Y, "GOVSPNDGDPDEF", (x,), v("GOVSPNDGDP", x) * v("GDPNOM"), v("GOVSPND", x))
            addeq(Y, "GOVSPNDABSDEF", (x,), v("GOVSPNDABS", x) * v("ABSNOM"), v("GOVSPND", x))
    taxdirinc = xsum(v("TINS", x) * v("YI", x) for x in insdng)
    for x in C.acgovrec:
        if C.govrec00[x] == 0:
            continue
        terms = []
        if x == "trgovrow":
            terms.append(xsum(v("TRNSFR", g, r) * EXR for g in insgov for r in insrow))
        elif x == "trgovngov":
            terms.append(xsum(v("TRII", g, y) for g in insgov for y in insdng if P.shii[g, y, t] != 0))
        elif x == "ndfgov":
            terms.append(v("NDFG") * CPI)
        elif x == "nffgov":
            terms.append(v("NFFG") * EXR)
        isdir = x in taxdir
        isdom = x == "tax-dom"
        if isdir or isdom:
            terms.append(taxdirinc)
        if isdir:
            terms.append(xsum(P.tf[ff, t] * v("YF", ff) for ff in f if P.tf[ff, t] != 0))
        if x in taximp:
            terms.append(xsum(GRS(tx) * P.tm[cc, t] * P.tmscal[cc, t] * v("PWM", cc) * v("QM", cc) * EXR for tx in taximp for cc in c
                              if P.tm[cc, t] != 0 and P.tmscal[cc, t] != 0))
        if x in taxexp:
            terms.append(xsum(GRS(tx) * P.te[cc, t] * v("PWE", cc) * v("QE", cc) * EXR for tx in taxexp for cc in c if P.te[cc, t] != 0))
        if x in taxact or isdom:
            terms.append(xsum((1 + td01(tx, aa) * TDS) * GRS(tx) * P.ta[aa, t] * v("PA", aa) * v("QA", aa) for tx in taxact for aa in a
                              if P.ta[aa, t] != 0))
        if x in taxcom or isdom:
            terms.append(xsum((1 + td01(tx, cc) * TDS) * GRS(tx) * v("TQ", cc) * v("PQ", cc) * v("QQ", cc) for tx in taxcom for cc in c
                              if not is0(v("TQ", cc))))
        addeq(Y, "GOVRECDEF", (x,), v("GOVREC", x), xsum(terms))
        if P.govrecgdp0lev[x, t] != 0:
            addeq(Y, "GOVRECGDPDEF", (x,), v("GOVRECGDP", x) * v("GDPNOM"), v("GOVREC", x))
        if P.govrecabs0lev[x, t] != 0:
            addeq(Y, "GOVRECABSDEF", (x,), v("GOVRECABS", x) * v("ABSNOM"), v("GOVREC", x))
    if not T0:
        den = xsum(v("PVA", ap) * v("QVA", ap) for ap in a)
        for aa in a:
            addeq(Y, "GDPNOMASHRDEF", (aa,), v("GDPNOMASHR", aa), v("PVA", aa) * v("QVA", aa) / den)

    # ---------------- between-period: stocks
    if not T0:
        for x in hh:
            addeq(Y, "POPDEF", (x,), v("POP", x),
                  v("POPSCAL") * vl("POP", x) * xsum(v("QFINS", x, ff) for ff in flab) / sum(vl("QFINS", x, ff) for ff in flab))
        addeq(Y, "POPCONST", (), v("POP", "total"), xsum(v("POP", x) for x in hh))
        for x in hh:
            for ff in C.fexog:
                if ff in flab or P.qfpc[x, ff, t] == 0:
                    continue
                addeq(Y, "QFEXOGDEF", (x, ff), v("QFINS", x, ff), v("QFSCAL", ff) * v("POP", x) * P.qfpc[x, ff, t])
    for ff in C.fexog:
        if ff in flab:
            continue
        addeq(Y, "QFEXOGCONST", (ff,), P.qfhhtot[ff, t], xsum(v("QFINS", x, ff) for x in hh))
    if not T0:
        for i in ins:
            for ff in fcap:
                if P.qfins0lev[i, ff, t] == 0:
                    continue
                addeq(Y, "QFCAPDEF", (i, ff), v("QFINS", i, ff), vl("QFCAPRED", i, ff) + vl("DKINS", i, ff) + P.qfinsadj[i, ff, tp])
                if i in C.insnh:
                    addeq(Y, "QFCAPREDDEF", (i, ff), v("QFCAPRED", i, ff), (1 - P.depr[ff, t]) * v("QFINS", i, ff))
                else:
                    addeq(Y, "QFCAPREDDEF", (i, ff), v("QFCAPRED", i, ff),
                          v("QFSCAL", ff) * (1 - P.depr[ff, t]) * v("QFINS", i, ff) * v("POP", i) / vl("POP", i))
        for ff in fcap:
            if not any(P.qfins0lev[x, ff, t] != 0 for x in hh):
                continue
            addeq(Y, "QFCAPCONST", (ff,), xsum(v("QFCAPRED", x, ff) for x in hh), (1 - P.depr[ff, t]) * xsum(v("QFINS", x, ff) for x in hh))
    # ---------------- TFP
    gdpreal = xsum([C.pq00[cc] * v("QH", cc, x) for cc in c for x in h if C.beta_m00[cc, x] != 0] +
                   [C.pq00[cc] * v("QG", cc) for cc in c for g in insgov if S(cc, g) != 0] +
                   [C.pq00[cc] * v("QINV", cc, iv) for cc in c for iv in inv if hasinv(cc, iv)] +
                   [C.pq00[cc] * P.qdstg[cc, t] for cc in c if P.qdstg[cc, t] != 0] +
                   [ngs("dstkngov") * C.pq00[cc] * P.qdstdng[cc, t] for cc in c if P.qdstdng[cc, t] != 0] +
                   [C.exr00 * C.pwe00[cc] * v("QE", cc) for cc in ce] +
                   [-C.exr00 * C.pwm00[cc] * v("QM", cc) for cc in cm])
    addeq(Y, "GDPREALDEF", (), v("GDPREAL"), gdpreal, ("GDPREAL", ()))
    addeq(Y, "TRDGDPDEF", (), v("TRDGDP") * v("GDPREAL"),
          xsum([C.exr00 * C.pwe00[cc] * v("QE", cc) for cc in ce] + [C.exr00 * C.pwm00[cc] * v("QM", cc) for cc in cm]), ("TRDGDP", ()))
    for aa in a:
        if C.trdgdpa00[aa] == 0:
            continue
        addeq(Y, "TRDGDPADEF", (aa,), v("TRDGDPA", aa) * C.pva00[aa] * v("QVA", aa),
              xsum([C.exr00 * C.pwe00[cc] * v("QE", cc) for cc in ce if P.theta[aa, cc] != 0] +
                   [C.exr00 * C.pwm00[cc] * v("QM", cc) for cc in cm if P.theta[aa, cc] != 0]), ("TRDGDPA", (aa,)))
    if not T0:
        wnow = xsum(P.tfptrdwt[t, t2] * VT(Y, "TRDGDP", t2) for t2 in C.t if P.tfptrdwt[t, t2] != 0)
        wlag = sum(P.tfptrdwt[tp, t2] * laglev(R, "TRDGDP", (), t2) for t2 in [x for x in C.t if P.tfptrdwt[tp, x] != 0])
        for aa in a:
            el = P.tfpelas[aa, "trdgdp", t]
            el2 = P.tfpelas[aa, "trdgdpa", t]
            ex = vl("ALPHAVA", aa) * (v("ALPHAVA2", aa) / vl("ALPHAVA2", aa)) * pw(wnow / wlag, el)
            if el2 != 0:
                wa = xsum(P.tfptrdwt[t, t2] * VT(Y, "TRDGDPA", t2, aa) for t2 in C.t if P.tfptrdwt[t, t2] != 0)
                wal = sum(P.tfptrdwt[tp, t2] * laglev(R, "TRDGDPA", (aa,), t2) for t2 in [x for x in C.t if P.tfptrdwt[tp, x] != 0])
                ex = ex * pw(wa / wal, el2)
            addeq(Y, "ALPHAVADEF", (aa,), v("ALPHAVA", aa), ex, ("ALPHAVA", (aa,)))
            addeq(Y, "ALPHAVA2DEF", (aa,), v("ALPHAVA2", aa),
                  vl("ALPHAVA2", aa) * (1 + v("CALTFPGT") * v("TFP01", aa) + P.alphavag[aa, t]), ("ALPHAVA2", (aa,)))
    for ff in f:
        for aa in a:
            if not (C.delta_va[ff, aa] != 0 or any(C.delta_va2[ff, fp, aa] != 0 for fp in f)):
                continue
            if (ff, aa) not in R.fpelasfa:
                continue
            ex = [P.fprdbar[ff, aa, t]]
            for s, e in R.fpelasfa[(ff, aa)]:
                if not (s in C.sdg and C.sdgval00[s] != 0 and P.fpelas[ff, aa, s, t] != 0):
                    continue
                ex.append(pw(v("SDGVAL", s) / C.sdgval00[s], P.fpelas[ff, aa, s, t]))
            addeq(Y, "FPRDDEF", (ff, aa), v("FPRD", ff, aa), xprod(ex), ("FPRD", (ff, aa)))
    addeq(Y, "GDPREALFCDEF", (), v("GDPREALFC"), xsum(C.pva00[aa] * v("QVA", aa) for aa in a))

    if C.sdgmodel:
        build_sdg_equations(Y)
    return Y


def build_sdg_equations(Y):
    R = Y.R
    C = R.C
    P = R.P
    t = Y.t
    tp = Y.tp
    T0 = tp == ""

    def v(n, *i):
        return V(Y, n, *i)

    def vl(n, *i):
        return VL(Y, n, *i)
    c, cedu, grd = C.c, C.cedu, C.grd
    for (x, g) in sorted(C.mchdins):
        cs = [cc for cc in c if (x, cc) in C.mchdc]
        if g == "govagg":
            addeq(Y, "QHDDEF", (x, g), v("QHD", x, g), xsum(v("QG", cc) for cc in cs), ("QHD", (x, g)))
        else:
            addeq(Y, "QHDDEF", (x, g), v("QHD", x, g), xsum(v("QQ", cc) - v("QG", cc) for cc in cs), ("QHD", (x, g)))
    for x in C.chd:
        addeq(Y, "QHDAGGDEF", (x,), v("QHDAGG", x), xsum(v("QHD", x, g) for g in ("govagg", "ngovagg") if (x, g) in C.mchdins),
              ("QHDAGG", (x,)))
    popt = v("POP", "total")
    if not T0 and C.mflabc:
        for cc in cedu:
            addeq(Y, "EDUQUALDEF", (cc,), v("EDUQUAL", cc),
                  (v("QHDAGG", cc) / C.qhdagg00[cc]) / (xsum(v("QENR", cc, g) for g in grd if (cc, g) in C.mcedugrd) / C.qenr00[cc]))
    hcons00 = xsum(C.pq00[cc] * v("QH", cc, x) for cc in c for x in C.hh if C.beta_m00[cc, x] != 0)
    addeq(Y, "QHPCDEF", (), v("QHPC"), hcons00 / popt, ("QHPC", ()))
    gne = xsum([C.pq00[cc] * v("QH", cc, x) for cc in c for x in C.h if C.beta_m00[cc, x] != 0] +
               [C.pq00[cc] * v("QG", cc) for cc in c for g in C.insgov if C.S(cc, g) != 0] +
               [C.pq00[cc] * v("QINV", cc, iv) for cc in c for iv in C.inv
                if any((ff, iv) in C.mfcapinv and P.capcomp[cc, ff, t] != 0 for ff in C.fcap)] +
               [C.pq00[cc] * P.qdstg[cc, t] for cc in c if P.qdstg[cc, t] != 0] +
               [V(Y, "NGOVPAYSCAL", "dstkngov") * C.pq00[cc] * P.qdstdng[cc, t] for cc in c if P.qdstdng[cc, t] != 0])
    addeq(Y, "GNEPCDEF", (), v("GNEPC"), gne / popt, ("GNEPC", ()))
    ageg1 = v("POP", "ageg1")
    if not T0:
        for (cc, g) in sorted(C.mcedugrd, key=lambda k: (C.cedu.els.index(k[0]), C.ordgrd[k[1]])):
            terms = []
            ismin = (cc, g) in C.mcedugrdmin
            if ismin and cc in C.cedup1:
                terms.append(v("SHREDU", "neting1", cc) * ageg1)
            if ismin:
                for cp in cedu:
                    if P.grdcont01[cc, cp] == 0:
                        continue
                    gmax = [gp for gp in grd if (cp, gp) in C.mcedugrdmax]
                    terms.append(vl("SHREDU", "grdcont", cc) * P.grdcont01[cc, cp] * vl("SHREDU", "prom", cp) * sum(vl("QENR", cp, gp) for gp in gmax))
            if ismin and cc in C.cedup1 and P.shrneting1lag[tp] != 0:
                terms.append(P.shrneting1lag[tp] * (v("SHREDU", "neting1", cc) / laglev(R, "SHREDU", ("neting1", cc), C.tmin)) *
                             (1 - vl("SHREDU", "neting1", cc)) * vl("POP", "ageg1"))
            terms.append(P.qenrnewoth[cc, g, t])
            if ismin and cc in C.cedup1 and P.shrgrsing1[cc, g, t] != 0:
                terms.append((P.shrgrsing1[cc, g, t] - v("SHREDU", "neting1", cc)) * ageg1)
            terms.append(vl("SHREDU", "rep", cc) * vl("QENR", cc, g))
            for gp in grd:
                if (g, gp) not in C.mgrdgrd2:
                    continue
                terms.append(vl("SHREDU", "prom", cc) * vl("QENR", cc, gp))
            addeq(Y, "QENRDEF", (cc, g), v("QENR", cc, g), xsum(terms))
    for b in C.behavlog:
        for cc in cedu:
            if P.shredu0lev[b, cc, t] == 0:
                continue
            addeq(Y, "EDUCLOGIST", (b, cc), v("SHREDU", b, cc),
                  C.ext_edu[b, cc] + C.alpha_edu[b, cc] / (1 + xexp(C.gamma_edu[b, cc] + C.beta_edu[b, cc] * v("ZEDU", b, cc))))
            fac = [C.alpha_educe[b, cc]]

            def ph(x):
                return P.phi_edu[b, cc, x]
            if ph("edu-qual") != 0:
                fac.append(pw(v("EDUQUAL", cc), ph("edu-qual")))
            if ph("wage-prem") != 0:
                for k in sorted(C.mwageprem):
                    if k[0] != cc:
                        continue
                    fac.append(pw((v("WF", k[1]) / C.wf00[k[1]]) / (v("WF", k[2]) / C.wf00[k[2]]), ph("wage-prem")))
            for s in C.sdg:
                if ph(s) != 0:
                    fac.append(pw(v("SDGVAL", s) / C.sdgval00[s], ph(s)))
            for ff in C.fcapgovinf2:
                if ph(ff) != 0:
                    fac.append(pw(xsum(v("QFINS", i, ff) for i in C.ins) / sum(C.qfins00[i, ff] for i in C.ins), ph(ff)))
            if ph("qhpc") != 0:
                fac.append(pw(v("QHPC") / C.qhpc00, ph("qhpc")))
            if ph("gnepc") != 0:
                fac.append(pw(v("GNEPC") / C.gnepc00, ph("gnepc")))
            addeq(Y, "EDUCCE", (b, cc), v("ZEDU", b, cc), xprod(fac), ("ZEDU", (b, cc)))
    for (b, cc) in sorted(C.mbehavresc):
        logs = [l for l in C.behavlog if (b, l) in C.mbehavres]
        den = sum(P.shredu0lev[bp, cc, t] if (b, bp) in C.mbehavres2 else 0.0 for bp in C.behav)
        addeq(Y, "EDUCRESID", (b, cc), v("SHREDU", b, cc),
              (1 - xsum(v("SHREDU", l, cc) for l in logs)) * P.shredu0lev[b, cc, t] / den)
    flab = C.flab
    if not T0:
        agelab = v("POP", "agelab")
        addeq(Y, "LABPARTRATDEF", (), v("LABPARTRAT") * (agelab - xsum(v("QENR", k[0], k[1]) for k in sorted(C.mcedugrdlab))),
              xsum(v("QFINS", i, ff) for i in C.ins for ff in flab if P.shif0[i, ff, t] != 0))
        agelabent = v("POP", "agelabent")
        for ff in flab:
            for i in C.ins:
                if not (P.shif0[i, ff, t] != 0 and ff not in C.fexog and C.mflabc):
                    continue
                tot = sum(P.shif0[ip, ff, t] for ip in C.ins)
                stk = (1 - P.depr[ff, tp] * v("QFLABADJ")) * sum(vl("QFINS", ip, ff) if P.shif0[ip, ff, tp] != 0 else 0.0 for ip in C.ins)
                terms = [stk]
                for cc in c:
                    if (ff, cc) not in C.mflabc:
                        continue
                    gmax = [g for g in grd if (cc, g) in C.mcedugrdmax]
                    if cc not in C.cedut:
                        for cp in cedu:
                            if P.demot01[cc, cp] == 0:
                                continue
                            terms.append(P.demot01[cc, cp] * P.shrlabent[cc, t] * vl("SHREDU", "grdexit", cp) *
                                         sum(vl("SHREDU", "prom", cc) * vl("QENR", cc, g) for g in gmax))
                    else:
                        terms.append(P.shrlabent[cc, t] * sum(vl("SHREDU", "prom", cc) * vl("QENR", cc, g) for g in gmax))
                    for cp in cedu:
                        if P.demot01[cc, cp] == 0:
                            continue
                        glab = [g for g in grd if (cp, g) in C.mcedugrdlab]
                        terms.append(P.demot01[cc, cp] * P.shrlabent[cp, t] * sum(vl("SHREDU", "dropout", cp) * vl("QENR", cp, g) for g in glab))
                if P.shrlabent2[ff, t] != 0:
                    terms.append(P.shrlabent2[ff, t] * (agelabent - xsum(v("QENR", k[0], k[1]) for k in sorted(C.mcedugrdlabent))))
                addeq(Y, "QFLABDEF", (i, ff), v("QFINS", i, ff) * tot, P.shif0[i, ff, t] * xsum(terms))
    for s in C.sdgstd:
        addeq(Y, "SDGSTDLOGIST", (s,), v("SDGVAL", s),
              C.ext_sdg[s] + C.alpha_sdg[s] / (1 + xexp(C.gamma_sdg[s] + C.beta_sdg[s] * v("ZSDG", s))))
        fac = [C.alpha_sdgce[s]]

        def ph(x):
            return P.phi_sdg[s, x]
        cond = any(ph(cs) != 0 and any((cs, cc) in C.mchdc for cc in c) for cs in C.csdg)
        for cs in C.csdg:
            if ph(cs) == 0:
                continue
            cs2 = [cc for cc in c if (cs, cc) in C.mchdc]
            if cond:
                num = xsum(v("QHDAGG", cc) for cc in cs2 if cc in C.chd) / v("POP", "total")
                den = sum(C.qhdagg00[cc] / (C.pop00["total"] * (1 + P.popadj[cc, t])) for cc in cs2)
                fac.append(pw(num / den, ph(cs)))
        for ff in C.fcapgovinf2:
            if ph(ff) != 0:
                fac.append(pw(xsum(v("QFINS", i, ff) for i in C.ins) / sum(C.qfins00[i, ff] for i in C.ins), ph(ff)))
        for sp in C.sdg:
            if ph(sp) != 0:
                fac.append(pw(v("SDGVAL", sp) / C.sdgval00[sp], ph(sp)))
        if ph("qhpc") != 0:
            fac.append(pw(v("QHPC") / C.qhpc00, ph("qhpc")))
        if ph("gnepc") != 0:
            fac.append(pw(v("GNEPC") / C.gnepc00, ph("gnepc")))
        addeq(Y, "SDGSTDCE", (s,), v("ZSDG", s), xprod(fac), ("ZSDG", (s,)))

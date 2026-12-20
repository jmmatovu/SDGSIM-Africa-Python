"""Run state, simulation parameters (par-defn-sim.inc), level parameters X0 (fixed values / initial values,
var-init-0.inc and the X0 parameters of mod.gms), and the closure: which variables are fixed in year t and at which
value (net effect of the .FX/.LO/.UP statements of mod.gms, macclos.inc, facclos.inc, par-defn-sim.inc)."""
from .calib import srow
from .gams import NS, Par


# LevStore: dict name -> dict key-tuple (index..., t) -> value
def lev(L, n, k):
    d = L.get(n)
    if d is None:
        return 0.0
    return d.get(k, 0.0)


def setlev(L, n, k, v):
    d = L.get(n)
    if d is None:
        d = {}
        L[n] = d
    d[k] = v


class Run:
    """A model run (calibration with fixed GDP, base with fixed TFP, or a scenario)."""

    def __init__(self, C, P, L0, L, gdpfix, rules, fuendog, fpelasfa, sim):
        self.C = C
        self.P = P
        self.L0 = L0
        self.L = L
        self.gdpfix = gdpfix
        self.rules = rules
        self.fuendog = fuendog
        self.fpelasfa = fpelasfa
        self.sim = sim
        self.yearmodels = {}


# ------------------------------------------------------------------ closure rules
def base_rules(C):
    """Closure rules of the base (data) extended over all years (diagnostics-clos.inc, template defaults)."""
    t = C.t
    tmin = C.tmin
    R = NS()

    def ext(P, items):
        Q = Par()
        for k, v in P.d.items():
            Q[k] = v
        for x in items:
            for tt in t:
                if Q[x + (tt,)] == 0:
                    Q[x + (tt,)] = Q[x + (tmin,)]
        return Q
    gc, sc, rc = Par(), Par(), Par()
    for tt in t:
        gc[tt] = C.govclos0[tt] if C.govclos0[tt] != 0 else C.govclos0[tmin]
        sc[tt] = C.siclos0[tt] if C.siclos0[tt] != 0 else C.siclos0[tmin]
        rc[tt] = C.rowclos0[tt] if C.rowclos0[tt] != 0 else C.rowclos0[tmin]
    if gc[tmin] in (7, 8, 9):
        gc[tmin] = 1

    def items(P):
        return list(dict.fromkeys(tuple(k[:-1]) for k in P.d))
    gsr = ext(C.govspndrule0, items(C.govspndrule0))
    for x in ("dkgovz", "qgz"):
        for tt in t:
            if not any(k[0] == x for k in C.govspndrule0.d):
                gsr[x, tt] = 1
    grr = ext(C.govrecrule0, items(C.govrecrule0))
    grr["tax-dom", tmin] = 1
    for tt in t:
        if gc[tt] != 1:
            continue
        for tx in list(C.taxdir) + list(C.taxcom) + list(C.taxact):
            grr[tx, tt] = 1
    ngr = ext(C.ngovpayrule0, items(C.ngovpayrule0))
    if not any(k[0] == "dstkngov" for k in C.ngovpayrule0.d):
        for tt in t:
            ngr["dstkngov", tt] = 1
    fc = ext(C.facclos0, items(C.facclos0))
    R.govclos, R.siclos, R.rowclos = gc, sc, rc
    R.govspndrule, R.govrecrule, R.ngovpayrule, R.facclos = gsr, grr, ngr, fc
    return R


# ------------------------------------------------------------------ level parameters (X0)
def setpath(L, n, P):
    d = L.setdefault(n, {})
    for k, v in P.d.items():
        d[k] = v


def setconst(L, n, k, v, t):
    d = L.setdefault(n, {})
    for tt in t:
        d[k + (tt,)] = v


def init_levels(C):
    """Level parameters X0 after calibration (var-init-0.inc and the X0 definitions of mod.gms)."""
    L = {}
    t = C.t

    def sc(n, k, v):
        setconst(L, n, k, v, t)
    for aa in C.a:
        sc("PA", (aa,), 1.0)
        sc("QA", (aa,), C.qa00[aa])
        sc("QVA", (aa,), C.qva00[aa])
        sc("QVA1", (aa,), C.qva00[aa])
        sc("PVA", (aa,), C.pva00[aa])
        sc("PINTA", (aa,), C.pinta00[aa])
        sc("QINTA", (aa,), C.qinta00[aa])
        sc("ALPHAVA", (aa,), C.alphava00[aa])
        sc("TRDGDPA", (aa,), C.trdgdpa00[aa])
        sc("GDPNOMASHR", (aa,), C.gdpnomashr00[aa])
        for cc in C.c:
            if C.qxac00[aa, cc] != 0:
                sc("QXAC", (aa, cc), C.qxac00[aa, cc])
                sc("PXAC", (aa, cc), 1.0)
            if C.qint00[cc, aa] != 0:
                sc("QINT", (cc, aa), C.qint00[cc, aa])
        for ff in C.f:
            if C.qf00[ff, aa] != 0:
                sc("QF", (ff, aa), C.qf00[ff, aa])
                sc("QFAGGTOP", (ff, aa), C.qf00[ff, aa])
            if C.wfdist00[ff, aa] != 0:
                sc("WFDIST", (ff, aa), C.wfdist00[ff, aa])
            if C.shropsurp00[ff, aa] != 0:
                sc("SHROPSURP", (ff, aa), C.shropsurp00[ff, aa])
            if (ff, aa) in C.fcapprvlowlim:
                sc("WFDISTCAP", (ff, aa), C.wfdist00[ff, aa])
    setpath(L, "ALPHAVA2", C.alphava20)
    setpath(L, "FPRD", C.fprdbar0)
    setpath(L, "TFP01", C.tfp010)
    for cc in C.c:
        for n, P in (("PDS", C.pds00), ("PE", C.pe00), ("PX", C.px00), ("PDD", C.pdd00), ("PM", C.pm00), ("PQ", C.pq00),
                     ("QX", C.qx00), ("QD", C.qd00), ("QE", C.qe00), ("QM", C.qm00), ("QQ", C.qq00), ("QT", C.qt00)):
            if P[cc] != 0:
                sc(n, (cc,), P[cc])
        for x in C.h:
            if C.qh00[cc, x] != 0:
                sc("QH", (cc, x), C.qh00[cc, x])
        for iv in C.inv:
            if C.qinv00[cc, iv] != 0:
                sc("QINV", (cc, iv), C.qinv00[cc, iv])
        sc("QGGRW", (cc,), 1e-6)
    setpath(L, "TQ", C.tq0)
    setpath(L, "PWM", C.pwm0)
    setpath(L, "PWE", C.pwe0)
    setpath(L, "QG", C.qg0)
    for ff in C.f:
        sc("WF", (ff,), C.wf00[ff])
        sc("WFRES", (ff,), C.wf00[ff])
        sc("YF", (ff,), C.yf00[ff])
        sc("QFSCAL", (ff,), 0.0 if ff in C.flab else 1.0)
        sc("QFGGRW", (ff,), 0.0)
        for i in C.ins:
            if C.yif00[i, ff] != 0:
                sc("YIF", (i, ff), C.yif00[i, ff])
    setpath(L, "UERAT", C.uerat0)
    setpath(L, "SHIF", C.shif0)
    setpath(L, "QFINS", C.qfins0)
    setpath(L, "QFCAPRED", C.qfcapred0)
    setpath(L, "DKINS", C.dkins0)
    setpath(L, "TRNSFR", C.trnsfr0)
    setpath(L, "TRNSFRPC", C.trnsfrpc0)
    setpath(L, "TRII", C.trii0)
    for k, v in C.pop0.d.items():
        if k[1] in t:
            setlev(L, "POP", (k[0], k[1]), v)
    for i in C.insdng:
        sc("YI", (i,), C.yi00[i])
        sc("TINS", (i,), C.tins00[i])
        sc("INSSAV", (i,), C.inssav00[i])
        sc("INVVAL", (i,), C.invval00[i])
    setpath(L, "MPS", C.mps0)
    for x in C.h:
        sc("EH", (x,), C.eh00[x])
    for ff in C.fcap:
        sc("PK", (ff,), C.pk00[ff])
        sc("DKNGGDP", (ff,), C.dknggdp00[ff])
        sc("DKNGABS", (ff,), C.dkngabs00[ff])
        for g in C.insgov:
            sc("DKGOV", (ff,), sum(C.dkins00[x, ff] for x in C.insgov))
    for n, v in (("CPI", 1.0), ("DPI", C.dpi00), ("EXR", 1.0), ("DMPS", 0.0), ("DTINS", 0.0), ("MPSADJ", 0.0), ("TINSADJ", 0.0),
                 ("TDOMSCAL", 0.0), ("POPSCAL", 1.0), ("YG", C.yg00), ("EG", C.eg00), ("GSAV", C.gsav00), ("FSAV", C.fsav00),
                 ("INVVALDNG", C.invvaldng00), ("GDPNOM", C.gdpnom00), ("ABSNOM", C.absnom00), ("GDPREAL", C.gdpreal00),
                 ("TRDGDP", C.trdgdp00), ("PVAAVG", C.pvaavg00), ("QHPC", C.qhpc00), ("GNEPC", C.gnepc00), ("WALRAS", 0.0),
                 ("QFLABADJ", 1.0), ("QFLABADJ2", 1.0), ("CALTFPGT", 0.001), ("GOVTRNSFRADJ", 0.0), ("GOVTRNSFRADJ2", 0.0)):
        sc(n, (), v)
    setpath(L, "DRF", C.drf0)
    setpath(L, "NDFG", C.ndfg0)
    setpath(L, "NFFG", C.nffg0)
    setpath(L, "NFFDNG", C.nffdng0)
    setpath(L, "GDPREALFC", C.gdprealfc0)
    setpath(L, "LABPARTRAT", C.labpartrat0t)
    for x in C.acgovrecscal:
        sc("GOVRECSCAL", (x,), 1.0)
    for x in C.acgovspndscal:
        sc("GOVSPNDSCAL", (x,), 1.0)
    for x in C.acngovpay:
        if C.ngovpay00[x] != 0:
            sc("NGOVPAYSCAL", (x,), 1.0)
    setpath(L, "GOVRECGDP", C.govrecgdp0)
    setpath(L, "GOVRECABS", C.govrecabs0)
    setpath(L, "GOVREC", C.govrec0)
    setpath(L, "GOVSPNDGDP", C.govspndgdp0)
    setpath(L, "GOVSPNDABS", C.govspndabs0)
    setpath(L, "GOVSPND", C.govspnd0)
    setpath(L, "NGOVPAYGDP", C.ngovpaygdp0)
    setpath(L, "NGOVPAYABS", C.ngovpayabs0)
    setpath(L, "NGOVPAY", C.ngovpay0)
    for (x, g) in C.mchdins:
        for tt in t:
            setlev(L, "QHD", (x, g, tt), C.qhd0[x, g, tt])
    setpath(L, "QHDAGG", C.qhdagg0)
    if C.sdgmodel:
        setpath(L, "QENR", C.qenr0)
        setpath(L, "EDUQUAL", C.eduqual0)
        setpath(L, "SHREDU", C.shredu0t)
        for k, v in C.shredu00.d.items():
            if k[0] in C.behavlog:
                sc("ZEDU", k, 1.0)
        for s in C.sdgstd:
            sc("ZSDG", (s,), 1.0)
        for s in C.sdg:
            if C.sdgval00[s] != 0:
                sc("SDGVAL", (s,), C.sdgval00[s])
    return L


# ------------------------------------------------------------------ simulation parameters (par-defn-sim.inc)
def base_params(C):
    """Simulation parameters of the base path (copies of the calibrated X0 parameters)."""
    P = NS()
    t = C.t
    P.tm = C.tm0.copy(); P.te = C.te0.copy(); P.tf = C.tf0.copy(); P.ta = C.ta0.copy()
    P.tinsbar = C.tinsbar0.copy(); P.tins01 = C.tins010.copy(); P.mps01 = C.mps010.copy(); P.mpsbar = C.mpsbar0.copy()
    P.rho_sav = C.rho_sav0.copy()
    P.alpha_sav = Par()
    for x in C.insdng:
        for tt in t:
            P.alpha_sav[x, tt] = C.alpha_sav00[x]
    P.icm = C.icm0.copy(); P.ice = C.ice0.copy(); P.icd = C.icd0.copy(); P.ica = C.ica0.copy()
    P.iva = C.iva0.copy(); P.inta = C.inta0.copy(); P.theta = C.theta0.copy(); P.capcomp = C.capcomp0.copy()
    P.alpha_q = C.alpha_q0.copy(); P.delta_q = C.delta_q0.copy()
    P.rho_t = C.rho_t0.copy(); P.delta_t = C.delta_t0.copy(); P.alpha_t = C.alpha_t0.copy()
    P.qdstg = C.qdstg0.copy(); P.qdstdng = C.qdstdng0.copy(); P.fdi = C.fdi0.copy(); P.gfcfshr = C.gfcfshr0.copy()
    P.shii = C.shii0.copy(); P.shif0 = C.shif0.copy()
    P.depr = C.depr0.copy(); P.qfinsadj = C.qfinsadj0.copy(); P.qfpc = C.qfpc0.copy(); P.qfhhtot = C.qfhhtot0.copy()
    P.qg01 = C.qg010.copy(); P.qggrwbar = Par(); P.qfggrwbar = Par()
    for k, v in C.govspndgrw0.d.items():
        if k[0] in C.c:
            P.qggrwbar[k] = v
        if k[0] in C.f:
            P.qfggrwbar[k] = v
    P.alphavag = C.alphavag0.copy()
    P.tfpelas = C.tfpelas0.copy(); P.tfptrdwt = C.tfptrdwt0.copy(); P.fprdbar = C.fprdbar0.copy(); P.fpelas = C.fpelas0.copy()
    P.phi_wf = C.phi_wf0.copy()
    P.phi_edu = C.phi_edu0.copy() if C.sdgmodel else Par()
    P.phi_sdg = C.phi_sdg0.copy() if C.sdgmodel else Par()
    P.popadj = Par()
    P.shrlabent = C.shrlabent0.copy(); P.shrlabent2 = C.shrlabent20.copy()
    P.qenrnewoth = C.qenrnewoth0.copy(); P.shrgrsing1 = Par(); P.shrneting1lag = Par()
    P.grdcont01 = C.grdcont010.copy(); P.demot01 = C.demot010.copy()
    P.td01 = C.td010.copy()
    P.govtrnsfr01 = Par()
    for x in C.hh:
        for tt in t:
            P.govtrnsfr01[x, tt] = 1
    P.mpk = Par()
    for k, v in C.mpk00.d.items():
        for tt in t:
            P.mpk[k + (tt,)] = v
    P.mtfp = C.mtfp0.copy(); P.mpcapgov = C.mpcapgov0.copy()
    P.qfins0base = C.qfins0.copy()
    P.qva10 = Par()
    for aa in C.a:
        for tt in t:
            P.qva10[aa, tt] = C.qva00[aa] * C.gdpindex[tt]
    P.tmscal = Par()
    for cc in C.c:
        if C.S("tax-imp", cc) == 0:
            continue
        for tt in t:
            P.tmscal[cc, tt] = 1
    P.beta_m = C.beta_m0.copy()
    P.shredu0lev = C.shredu0t.copy() if C.sdgmodel else Par()
    P.mps0lev = C.mps0.copy()
    P.govrecgdp0lev = C.govrecgdp0.copy(); P.govrecabs0lev = C.govrecabs0.copy()
    P.qfins0lev = C.qfins0.copy()
    P.tq = C.tq0.copy()
    return P


# ------------------------------------------------------------------ the closure
def _r(R, n, *k):
    return getattr(R.rules, n)[k]


def L0v(R, n, k, t):
    return lev(R.L0, n, k + (t,))


_FREE = {"PA", "QA", "PVA", "EH", "EG", "YG", "GSAV", "FSAV", "GDPNOM", "ABSNOM", "GDPREAL", "TRDGDP", "PVAAVG", "QHPC", "GNEPC",
         "INVVALDNG", "WALRAS", "WFRES", "QFAGGTOP", "GOVREC", "NGOVPAY", "DKNGGDP", "DKNGABS", "GDPNOMASHR", "ZEDU", "QQ_"}


def _simget(sim, name, key):
    d = sim.get(name)
    if d is None:
        return None
    return d.get(key)


def fixval(R, n, k, t):
    """Value at which variable n(k) is fixed in year t, or None if it is endogenous."""
    C = R.C
    P = R.P
    T0 = t == C.tmin
    S = C.S
    sim = R.sim
    fx = sim.get("fix")
    if fx is not None and (n, k, t) in fx:
        return fx[(n, k, t)]

    def x0():
        return lev(R.L0, n, k + (t,))
    if n in _FREE:
        return None
    if n in ("PDD", "PDS", "QD"):
        return None if k[0] in C.cd else 0.0
    if n == "PE" or n == "QE":
        return None if k[0] in C.ce else 0.0
    if n == "PM" or n == "QM":
        return None if k[0] in C.cm else 0.0
    if n == "QQ":
        return None if (k[0] in C.cd or k[0] in C.cm) else 0.0
    if n == "PQ":
        return None
    if n == "PX" or n == "QX":
        return None if (k[0] in C.cd or k[0] in C.ce) else 0.0
    if n == "PXAC" or n == "QXAC":
        return None if S(k[0], k[1]) != 0 else 0.0
    if n == "QT":
        return None if k[0] in C.ct else 0.0
    if n == "PWM":
        v = _simget(sim, "pwm", (k[0], t))
        return v if v is not None else x0()
    if n == "PWE":
        v = _simget(sim, "pwe", (k[0], t))
        return v if v is not None else x0()
    if n == "TQ":
        return P.tq[k[0], t]
    if n == "PINTA":
        return None if any(P.ica[cc, k[0], t] != 0 for cc in C.c) else 0.0
    if n == "QINTA":
        return None if any(S(cc, k[0]) != 0 for cc in C.c) else 0.0
    if n == "QINT":
        return None if (S(k[0], k[1]) != 0 and k[1] in C.a) else 0.0
    if n == "PK":
        if k[0] not in C.fcap:
            return 0.0
        if k[0] in C.fcapgov and not any(C.qfins0[g, k[0], t] != 0 for g in C.insgov):
            return 0.0
        return None
    if n == "QINV":
        return None if any((ff, k[1]) in C.mfcapinv and C.capcomp0[k[0], ff, t] != 0 for ff in C.fcap) else 0.0
    if n == "QH":
        return None if S(k[0], k[1]) != 0 else 0.0
    if n == "QVA" or n == "QVA1":
        return None if C.alphava00[k[0]] != 0 else 0.0
    if n == "ALPHAVA":
        if not any(C.delta_va[ff, k[0]] != 0 for ff in C.f):
            return 0.0
        if T0:
            return x0()
        return None
    if n == "ALPHAVA2":
        return x0() if T0 else None
    if n == "CALTFPGT":
        if T0:
            return 0.0
        if R.gdpfix:
            return None
        return sim.get("caltfpgt", {}).get(t, 0.0)
    if n == "TFP01":
        return x0()
    if n == "GDPREALFC":
        if not T0 and R.gdpfix:
            return x0()
        return None
    if n == "FPRD":
        ff, aa = k
        if not (C.delta_va[ff, aa] != 0 or any(C.delta_va2[ff, fp, aa] != 0 for fp in C.f)):
            return 0.0
        if ff in C.fagg and ff in C.flab:
            return 1.0
        if (ff, aa) in R.fpelasfa:
            return None
        return P.fprdbar[ff, aa, t]
    if n == "QF":
        ff, aa = k
        if not ((ff, aa) in C.mfa or any((ff, fp, aa) in C.mfa2 for fp in C.f) or (ff in C.fcapgov and S(ff, aa) != 0)):
            return 0.0
        return None
    if n == "WF":
        ff = k[0]
        if any(kk[1] == ff for kk in C.mfa2):
            return x0()
        if ff in C.fvanotvafn:
            return x0()
        if srow(S, ff) == 0:
            return 0.0
        return None
    if n == "WFDIST":
        ff, aa = k
        if (ff, aa) in C.fcapprvlowlim:
            return None
        if any((fp, ff, aa) in C.mfa2 for fp in C.f):
            return None
        if (ff in C.fvafn and S(ff, aa) != 0) or ff in C.fvanotvafn:
            return x0()
        return None
    if n == "WFDISTCAP":
        return L0v(R, "WFDISTCAP", k, t) if T0 else None
    if n == "SHROPSURP":
        return x0()
    if n == "UERAT":
        ff = k[0]
        fcl = _r(R, "facclos", ff, t)
        if fcl == 2:
            return None
        if fcl == 1:
            v = _simget(sim, "uerat", (ff, t))
            return v if v is not None else x0()
        return None
    if n == "YF":
        return 0.0 if srow(S, k[0]) == 0 else None
    if n == "SHIF":
        i, ff = k
        if P.shif0[i, ff, t] == 0:
            return 0.0
        if ff in C.fvanotvafn:
            return x0()
        return None
    if n == "SHIFADJ":
        return 0.0
    if n == "YIF":
        return 0.0 if P.shif0[k[0], k[1], t] == 0 else None
    if n == "YI":
        return None if k[0] in C.insd else 0.0
    if n == "TRII":
        i, x = k
        if S(i, x) == 0 or L0v(R, "TRNSFR", (i, x), t) != 0:
            return 0.0
        return None
    if n == "TINS":
        return 0.0 if P.tinsbar[k[0], t] == 0 else None
    if n == "MPS":
        return 0.0 if P.mps0lev[k[0], t] == 0 else None
    if n == "INSSAV":
        if k[0] not in C.insdng:
            return 0.0
        return 0.0 if C.inssav00[k[0]] == 0 else None
    if n == "INVVAL":
        if not (k[0] in C.insdng and C.invval00[k[0]] != 0):
            return 0.0
        return None
    if n == "QHA":
        return 0.0
    if n == "QG":
        if not any(S(k[0], g) != 0 for g in C.insgov):
            return 0.0
        if T0:
            return x0()
        return None
    if n == "QGGRW":
        if T0:
            return 0.0
        cc = k[0]
        if _r(R, "govspndrule", cc, t) == 1:
            v = _simget(sim, "qggrw", (cc, t))
            return v if v is not None else x0()
        return None
    if n == "QFGGRW":
        if T0:
            return 0.0
        if _r(R, "govspndrule", k[0], t) == 1:
            return x0()
        return None
    if n == "DKINS":
        i, ff = k
        if i in C.insgov:
            if ff in C.fcapgov:
                if T0:
                    return x0()
                if _r(R, "govspndrule", ff, t) == 6:
                    return x0()
                return None if C.dkins0[i, ff, t] != 0 else 0.0
            return x0()
        if i in C.insrow:
            if P.gfcfshr[ff, i, t] != 0:
                return None
            return x0()
        return None if C.dkins0[i, ff, t] != 0 else 0.0
    if n == "DKGOV":
        return x0()
    if n == "QFINS":
        i, ff = k
        if T0:
            return x0()
        if C.qfins0[i, ff, t] == 0 and not (i in C.insgov and ff in C.fcap):
            return 0.0
        if i in C.insgov and ff in C.fcap and C.qfins00[i, ff] == 0:
            return 0.0
        if ff in C.fexog and ff not in C.flab and i in C.insnh:
            return x0()
        return None
    if n == "QFCAPRED":
        i, ff = k
        if T0:
            return x0()
        if C.qfcapred0[i, ff, t] == 0 and not (i in C.insgov and ff in C.fcap):
            return 0.0
        return None
    if n == "QFSCAL":
        ff = k[0]
        if ff in C.fagg and ff in C.flab:
            return x0()
        if T0:
            return 1.0
        return None
    if n == "POP":
        x = k[0]
        v = _simget(sim, "pop", (x, t))
        if v is not None:
            return v
        if x in C.hh and not T0:
            return None
        return x0()
    if n == "POPSCAL":
        return 1.0 if T0 else None
    if n == "QFLABADJ" or n == "QFLABADJ2":
        return None if any(ff not in C.fexog for ff in C.flab) else 1.0
    if n == "LABPARTRAT":
        if not any(ff not in C.fexog for ff in C.flab):
            return None
        v = sim.get("labpartrat", {}).get(t) if "labpartrat" in sim else None
        return v if v is not None else x0()
    if n == "QENR":
        if (k[0], k[1]) not in C.mcedugrd:
            return 0.0
        return x0() if T0 else None
    if n == "SHREDU":
        return None
    if n == "EDUQUAL":
        if k[0] not in C.cedu:
            return 0.0
        if T0:
            return x0()
        if _r(R, "govspndrule", k[0], t) == 4:
            return x0()
        return None
    if n == "SDGVAL":
        return None if (k[0] in C.sdgstd or k[0] in C.prmngr) else 0.0
    if n == "ZSDG":
        return None if k[0] in C.sdgstd else 0.0
    if n == "QHD":
        return None if (k[0], k[1]) in C.mchdins else 0.0
    if n == "QHDAGG":
        return None if C.qhdagg0[k[0], t] != 0 else 0.0
    if n == "TRDGDPA":
        return None if C.trdgdpa00[k[0]] != 0 else 0.0
    if n == "TRNSFRPC":
        v = _simget(sim, "trnsfrpc", k + (t,))
        return v if v is not None else x0()
    gc = _r(R, "govclos", t)
    scl = _r(R, "siclos", t)
    rc = _r(R, "rowclos", t)
    if n == "GOVTRNSFRADJ":
        return None if gc == 8 else 0.0
    if n == "GOVTRNSFRADJ2":
        return None if gc == 9 else 0.0
    if n == "SIGMAF":
        return 0.0
    # ---------------- macro closures (macclos.inc)
    if n == "MPSADJ":
        return None if scl in (3, 5) else x0()
    if n == "DMPS":
        return None if scl in (2, 4) else x0()
    if n == "CPI":
        return x0() if rc == 1 else None
    if n == "DPI":
        return x0() if rc in (2, 4) else None
    if n == "EXR":
        return None if rc in (1, 2) else x0()
    if n == "DRF":
        return None if rc == 4 else x0()
    return govfix(R, n, k, t)


def govfix(R, n, k, t):
    """Government and non-government payment closures (macclos.inc)."""
    C = R.C
    T0 = t == C.tmin
    gc = _r(R, "govclos", t)
    scl = _r(R, "siclos", t)

    def grule(x):
        return _r(R, "govrecrule", x, t)

    def srule(x):
        return _r(R, "govspndrule", x, t)

    def nrule(x):
        return _r(R, "ngovpayrule", x, t)

    def x0():
        return lev(R.L0, n, k + (t,))
    sim = R.sim

    def simv():
        g = sim.get("gov")
        if g is not None:
            return g.get((n, k, t))
        return None
    if n == "TDOMSCAL":
        return None if gc == 1 else x0()
    if n == "TINSADJ":
        if gc == 3:
            return None
        if gc != 2 and any(grule(tx) == 3 for tx in C.taxdir):
            return None
        return x0()
    if n == "DTINS":
        if gc == 2:
            return None
        if gc != 3 and any(grule(tx) == 2 for tx in C.taxdir):
            return None
        return x0()
    if n == "NDFG":
        if gc == 6:
            return None
        if grule("ndfgov") in (2, 3):
            return None
        s = simv()
        return s if s is not None else x0()
    if n == "NFFG":
        if gc == 5:
            return None
        if gc != 5 and grule("nffgov") in (2, 3):
            return None
        return x0()
    if n == "NFFDNG":
        return x0()
    if n == "TRNSFR":
        a1, a2 = k
        if a1 in C.insgov and a2 in C.insrow:
            if gc == 4:
                return None
            if grule("trgovrow") in (2, 3):
                return None
            s = simv()
            return s if s is not None else x0()
        if a1 in C.insrow and a2 in C.insgov:
            if grule("trrowgov") in (2, 3):
                return None
            return x0()
        s = simv()
        return s if s is not None else x0()
    if n == "GOVRECSCAL":
        x = k[0]
        if x not in C.acgovrecscal:
            return None
        if x in C.tax:
            s = simv()
            if s is not None:
                return s
            if (x in C.taxact or x in C.taxcom) and gc != 1 and grule(x) in (2, 3):
                return None
            if (x in C.taxexp or x in C.taximp) and grule(x) in (2, 3):
                return None
            if gc == 10 and x in C.taximp:
                return None
            return x0()
        if x == "trgovngov":
            if grule(x) in (2, 3):
                return None
            return x0()
        return x0()
    if n == "GOVRECGDP" or n == "GOVRECABS":
        x = k[0]
        isgdp = n == "GOVRECGDP"
        free = False
        if x in C.tax or x == "tax-dom":
            if x in C.taxdir and gc in (2, 3):
                free = True
            elif x in C.taxdir:
                r = grule(x)
                free = r == 1 or (r in (2, 3) and not isgdp)
            if x == "tax-dom":
                free = True          # 'tax-dom' is not in the set tax: never fixed by macclos.inc
            if x in C.taxact or x in C.taxcom:
                r = grule(x)
                if r == 1 or gc == 1:
                    free = True
                elif r == 2:
                    free = not isgdp
                elif r == 3:
                    free = isgdp
            if x in C.taxexp or x in C.taximp:
                r = grule(x)
                free = r == 1 or (r == 2 and not isgdp) or (r == 3 and isgdp)
        elif x == "ndfgov":
            r = grule(x)
            free = gc == 6 or r == 1 or (r == 2 and not isgdp) or (r == 3 and isgdp)
        elif x == "nffgov":
            r = grule(x)
            free = gc == 5 or (gc != 5 and (r == 1 or (r == 2 and not isgdp) or (r == 3 and isgdp)))
        elif x == "trgovrow":
            r = grule(x)
            free = gc == 4 or (r == 1 or (r == 2 and not isgdp) or (r == 3 and isgdp))
        elif x == "trgovngov":
            r = grule(x)
            free = r == 1 or (r == 2 and not isgdp) or (r == 3 and isgdp)
        if free:
            return None
        s = simv()
        return s if s is not None else x0()
    if n == "GOVSPNDSCAL":
        x = k[0]
        if x not in C.acgovspndscal:
            return None
        r = srule(x)
        if r in (2, 3, 7) and not T0:
            return None
        return x0()
    if n in ("GOVSPNDGDP", "GOVSPNDABS", "GOVSPND"):
        x = k[0]
        r = srule(x)
        ty = 2 if n == "GOVSPNDGDP" else (3 if n == "GOVSPNDABS" else 7)
        eligible = x in C.c or x in C.fcapgovinf2 or x in C.acgovspndscal
        if eligible and r == ty:
            if n == "GOVSPND" and T0:
                return None
            s = simv()
            return s if s is not None else x0()
        return None
    if n == "NGOVPAYSCAL":
        x = k[0]
        if x not in C.acngovpay:
            return None
        if C.ngovpay00[x] == 0:
            return x0()
        if x not in C.acngovpayscal:
            return x0()
        r = nrule(x)
        if r in (2, 3, 4):
            return None
        return x0()
    if n == "NGOVPAYGDP" or n == "NGOVPAYABS":
        x = k[0]
        isgdp = n == "NGOVPAYGDP"
        fixed = False
        if x in ("dkngov", "dstkngov"):
            fixed = True
            if x == "dkngov":
                if scl == 1:
                    fixed = False
                if scl in (2, 3) and isgdp:
                    fixed = False
                if scl in (4, 5) and not isgdp:
                    fixed = False
        if x in C.acngovpayscal:
            r = nrule(x)
            if r == 1:
                fixed = False
            if r == 2:
                fixed = isgdp
            if r == 3:
                fixed = not isgdp
            if r == 4:
                fixed = False
        if not fixed:
            return None
        s = simv()
        return s if s is not None else x0()
    raise ValueError("closure: variable %s not handled" % n)


def bounds(R, n, k, t):
    """Bounds of an endogenous variable (only bounds that can bind: UERAT >= ueratmin, WFDISTCAP <= WFDIST00)."""
    if n == "UERAT":
        return (R.C.ueratmin[k[0], t], float("inf"))
    if n == "WFDISTCAP":
        return (float("-inf"), L0v(R, "WFDISTCAP", k, t))
    return (float("-inf"), float("inf"))


def startval(R, n, k, t):
    """Initial value of an endogenous variable: previous-year solution (var-init-t2.inc) or base level."""
    C = R.C
    tp = C.prev.get(t, "")
    if R.sim.get("start_L0", False):
        d0 = R.L0.get(n)
        if d0 is not None:
            v = d0.get(k + (t,))
            if v is not None:
                return v
    if tp != "":
        d = R.L.get(n)
        if d is not None:
            v = d.get(k + (tp,))
            if v is not None:
                return v
    v = L0v(R, n, k, t)
    if v == 0 and tp == "":
        v = L0v(R, n, k, C.tmin)
    return v


def laglev(R, n, k, tt):
    """Level of variable n(k) in year tt (solution of this run, otherwise the fixed value / level parameter)."""
    d = R.L.get(n)
    if d is not None:
        v = d.get(k + (tt,))
        if v is not None:
            return v
    fx = fixval(R, n, k, tt)
    if fx is not None:
        return fx
    return L0v(R, n, k, tt)

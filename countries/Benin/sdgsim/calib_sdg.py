"""SDG and education module calibration (mod.gms ~9300-10640): enrolment base data, labour-force entry, logistic
functions calibrated to the goals (LOGCALIBSDG, LOGCALIBEDU with logcalibclos = 2: the constant elasticities phi are
fixed and the logistic parameters alpha, beta, gamma solve the target conditions)."""
import math

from .calib import DataError
from .gams import Par, sprod


def calibrate_sdg(C):
    t, tmin = C.t, C.tmin
    c, cedu, grd = C.c, C.cedu, C.grd
    ordgrd = C.ordgrd
    pop00 = C.pop00
    QENR0 = Par()
    for cc in cedu:
        for g in grd:
            for tt in t:
                QENR0[cc, g, tt] = C.qenr00[cc] * C.shrenr00[cc, g]
    C.qenr0 = QENR0
    SHREDU0 = Par()
    for k, v in C.shredu0.d.items():
        if k[2] != tmin:
            continue
        for tt in t:
            SHREDU0[k[0], k[1], tt] = v
    C.shredu0t = SHREDU0
    SHREDU00 = Par({(k[0], k[1]): v for k, v in SHREDU0.d.items() if k[2] == tmin})
    C.shredu00 = SHREDU00
    ceduord = {x: i + 1 for i, x in enumerate(cedu)}
    ent = sorted(C.mcedugrdlabent)
    mcedugrdlab = set()
    if ent:
        oc = ceduord[ent[0][0]]
        og = ordgrd[ent[0][1]]
        for cc in cedu:
            for g in grd:
                if ceduord[cc] == oc and ordgrd[g] >= og and ordgrd[g] <= C.yrcyc[cc]:
                    mcedugrdlab.add((cc, g))
                elif ceduord[cc] > oc and ordgrd[g] <= C.yrcyc[cc]:
                    mcedugrdlab.add((cc, g))
    C.mcedugrdlab = mcedugrdlab
    flab = C.flab
    qfl = sum(sum(C.qfins00[i, ff] if C.shif00[i, ff] != 0 else 0.0 for ff in flab) for i in C.ins)
    if C.sdgmodel:
        C.labpartrat00 = qfl / (pop00["agelab"] - sum(QENR0[k[0], k[1], tmin] for k in mcedugrdlab))
    else:
        C.labpartrat00 = qfl / pop00["agelab"]
    LABPARTRAT0 = Par()
    for tt in t:
        v = C.labpartrat0[tt]
        LABPARTRAT0[tt] = C.labpartrat00 if v == 0 else C.labpartrat00 * v / C.labpartrat0[tmin]
    C.labpartrat0t = LABPARTRAT0
    for P, idx in ((C.shrlabent0, c), (C.shrlabent20, C.f)):
        for x in idx:
            for tt in t:
                if P[x, tt] == 0:
                    P[x, tt] = P[x, tmin]
    EDUQUAL0 = Par()
    for cc in cedu:
        v = 1.0
        EDUQUAL0[cc, tmin] = v
        for tt in C.tnotmin:
            v *= (1 + C.eduqualgrw[cc, tt])
            EDUQUAL0[cc, tt] = v
    C.eduqual0 = EDUQUAL0

    # ---------------- logistic functions
    behavlog = C.behavlog
    sdgscen = C.sdgscen
    sdgelas = C.sdgelas
    alpha_educe, phi_edu0 = Par(), Par()
    for b in behavlog:
        for cc in c:
            if SHREDU00[b, cc] != 0:
                alpha_educe[b, cc] = 1.0       # EDUQUAL00 = 1
    for k, v in sdgelas.d.items():
        if k[0] in C.behav:
            phi_edu0[k] = v
    C.alpha_educe = alpha_educe
    sdgkeyindic = C.sdgkeyindic
    SDGVAL00 = Par()
    for s in C.sdg:
        if sdgkeyindic[s, "baseyr"] != 0:
            SDGVAL00[s] = sdgkeyindic[s, "baseyr"]
    for s in C.sdg:
        if C.sdgmodel and s not in C.p0 and SDGVAL00[s] == 0:
            raise DataError("missing base-year value (sdgkeyindic) for SDG %s" % s)
    C.sdgval00 = SDGVAL00
    alpha_sdgce, phi_sdg0 = Par(), Par()
    for s in C.sdgstd:
        alpha_sdgce[s] = 1.0
    ext_sdg = C.ext_sdg0.copy()
    for s in C.watar:
        ext_sdg[s] = 100
    for s in C.sanar:
        ext_sdg[s] = 100
    for k, v in sdgelas.d.items():
        if k[0] in C.sdgstd and k[1] == "dummy":
            phi_sdg0[k[0], k[2]] = v
    ext_edu = Par()
    for cc in cedu:
        ext_edu["prom", cc] = 1
        ext_edu["grdcont", cc] = 1
    for cc in C.cedup1:
        ext_edu["neting1", cc] = 1
        ext_edu["grdcont", cc] = 0
    trgyr = {}
    for k in C.trgyrsdg:
        trgyr[(k[0], k[1])] = k[2]
    for k in sdgscen.d:
        if (k[0], k[1]) not in trgyr:
            raise DataError("missing target year (trgyrsdg) for %s, %s" % (k[0], k[1]))
    inflpt_edu, inflpt_sdg = Par(), Par()
    for b in behavlog:
        for cc in c:
            if SHREDU00[b, cc] != 0:
                inflpt_edu[b, cc] = 0.9
    for s in C.sdg:
        if any(k[0] == s for k in sdgscen.d):
            inflpt_sdg[s] = 1
    for s in C.u5mr:
        inflpt_sdg[s] = 1.1
    for s in C.matmr:
        inflpt_sdg[s] = 1.1
    for s in C.watar:
        inflpt_sdg[s] = 0.95
    for s in C.sanar:
        inflpt_sdg[s] = 0.95
    alpha_sdg, beta_sdg, gamma_sdg = Par(), Par(), Par()
    for s in C.sdgstd:
        trg = sdgscen[s, "dummy", "goal"]
        if trg == 0:
            raise DataError("missing goal (sdgscen) for SDG %s" % s)
        ty = trgyr.get((s, "dummy"), "")
        if ty not in C.t:
            raise DataError("target year %s for %s outside the simulation years" % (ty, s))
        acs = list(dict.fromkeys(k[1] for k in phi_sdg0.d if k[0] == s))
        ztrg = alpha_sdgce[s] * sprod(lambda ac: sdgscen[s, "dummy", ac] ** phi_sdg0[s, ac] if phi_sdg0[s, ac] != 0 else 1.0, acs)
        a_, b_, g_ = _logist_calib(SDGVAL00[s], ext_sdg[s], trg, inflpt_sdg[s], 1.0, ztrg)
        alpha_sdg[s] = a_
        beta_sdg[s] = b_
        gamma_sdg[s] = g_
    alpha_edu, beta_edu, gamma_edu = Par(), Par(), Par()
    for b in behavlog:
        for cc in cedu:
            if SHREDU00[b, cc] == 0:
                continue
            trg = sdgscen[b, cc, "goal"]
            if trg == 0:
                raise DataError("missing goal (sdgscen) for education %s, %s" % (b, cc))
            acs = list(dict.fromkeys(k[2] for k in phi_edu0.d if k[0] == b and k[1] == cc))
            ztrg = alpha_educe[b, cc] * sprod(lambda ac: sdgscen[b, cc, ac] ** phi_edu0[b, cc, ac] if phi_edu0[b, cc, ac] != 0 else 1.0, acs)
            a_, b2, g_ = _logist_calib(SHREDU00[b, cc], ext_edu[b, cc], trg, inflpt_edu[b, cc], 1.0, ztrg)
            alpha_edu[b, cc] = a_
            beta_edu[b, cc] = b2
            gamma_edu[b, cc] = g_
    C.alpha_sdg, C.beta_sdg, C.gamma_sdg = alpha_sdg, beta_sdg, gamma_sdg
    C.alpha_edu, C.beta_edu, C.gamma_edu = alpha_edu, beta_edu, gamma_edu
    C.phi_sdg0, C.phi_edu0, C.alpha_sdgce = phi_sdg0, phi_edu0, alpha_sdgce
    C.ext_sdg, C.ext_edu = ext_sdg, ext_edu
    C.inflpt_edu, C.inflpt_sdg = inflpt_edu, inflpt_sdg
    signadj = Par()
    for s in C.u5mr:
        signadj[s] = -1
    for s in C.matmr:
        signadj[s] = -1
    for s in C.watar:
        signadj[s] = 1
    for s in C.sanar:
        signadj[s] = 1
    C.signadj = signadj
    return C


def _logist_calib(v00, ext, trg, p, z00, ztrg):
    """Calibrate v = ext + alpha/(1+exp(gamma + beta*z)) to v00 at z00 and trg at ztrg, inflection gamma = -beta*p*z00
    (LOGCALIBSDG / LOGCALIBEDU with fixed phi). Damped Newton for beta from 1 (as PATH from BETA.L = 1)."""
    def A(b):
        return (v00 - ext) * (1 + math.exp(b * z00 * (1 - p)))

    def g(b):
        try:
            return ext + A(b) / (1 + math.exp(b * (ztrg - p * z00))) - trg
        except OverflowError:
            return float("nan")
    beta = 1.0
    for _ in range(200):
        h = 1e-7 * max(1.0, abs(beta))
        gv = g(beta)
        if abs(gv) < 1e-12 * max(1.0, abs(trg)):
            break
        d = (g(beta + h) - g(beta - h)) / (2 * h)
        step = -gv / d
        lam = 1.0
        while lam > 1e-8:
            bn = beta + lam * step
            gn = g(bn)
            if math.isfinite(gn) and abs(gn) < abs(gv):
                beta = bn
                break
            lam /= 2
        if lam <= 1e-8:
            raise DataError("logistic calibration did not converge (v00=%s, trg=%s)" % (v00, trg))
    if abs(g(beta)) > 1e-8 * max(1.0, abs(trg)):
        raise DataError("logistic calibration did not converge (v00=%s, trg=%s)" % (v00, trg))
    return A(beta), beta, -beta * p * z00

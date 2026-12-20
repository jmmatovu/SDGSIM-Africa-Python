"""Poverty and inequality: lognormal approach of reppov.gms (povmodule approach 2: povcalib.inc + lognorm.inc).
For each household group the base-year per-capita welfare (household consumption, welfareindex 1) is lognormal with
sigma from the Gini coefficient; the poverty line reproduces the base poverty rate; a synthetic survey of numobs
observations (quantile means) is scaled by the simulated growth of per-capita welfare of the group."""
import math

import numpy as np
from scipy.special import ndtr, ndtri

from .closure import lev


def Phi(x):
    """Standard normal CDF (GAMS ERRORF)."""
    return ndtr(x)


def Phiinv(p):
    """Inverse standard normal CDF."""
    return float(ndtri(p))


class PovCalib:
    def __init__(self, groups, tb, hpovcpi, Lbase):
        self.groups = groups      # h -> dict(sigma, mu, z, w, wpc0, pop0)
        self.tb = tb
        self.hpovcpi = hpovcpi
        self.Lbase = Lbase


def poverty_calib(C, L):
    """Poverty module calibration (base year) for a run: PovCalib or None if no poverty data."""
    pd = C.povdata
    if pd.isempty():
        return None
    hpov = [x for x in C.hh if pd[x, "p0"] != 0]
    if not hpov:
        return None
    tb = C.tmin
    if not C.tpovdata.isempty():
        tb = C.tpovdata.first()
    if tb not in C.t:
        tb = C.tmin
    slab = C.scaling0["qlab"]
    out = {}
    for h in hpov:
        gini = pd[h, "gini"]
        s = pd[h, "stddev"]
        if gini != 0:
            s = math.sqrt(2) * Phiinv((gini + 1) / 2)
        if s == 0:
            s = 0.9
        wpc = lev(L, "EH", (h, tb)) / lev(L, "POP", (h, tb))
        mu = math.log(wpc) - 0.5 * s ** 2
        z = math.exp(mu + s * Phiinv(pd[h, "p0"]))
        N = int(1000 if pd[h, "numobs"] == 0 else pd[h, "numobs"])
        lims = ndtri(np.arange(1, N) / N)                     # YSNLIM
        upper = np.append(ndtr(lims - s), 1.0)
        lower = np.insert(ndtr(lims - s), 0, 0.0)
        wobs = wpc * (upper - lower) * N
        wobs *= wpc / (wobs.sum() / N)
        out[h] = dict(sigma=s, mu=mu, z=z, w=wobs, wpc0=wpc, pop0=lev(L, "POP", (h, tb)) / slab)
    hpc = C.hh.first() if C.hpovcpi.isempty() else C.hpovcpi.first()
    return PovCalib(out, tb, hpc, L)


def cpih(C, L, h, t):
    """Household CPI (reploop.inc cpihx) of household h in year t."""
    tot = sum(C.S(cp, h) for cp in C.c)
    return sum((C.S(cc, h) / tot) * lev(L, "PQ", (cc, t)) for cc in C.c)


def poverty_indicators(C, L, PC, years):
    """Poverty indicators of a run: list of (household, year, indicator, value)."""
    rows = []
    if PC is None:
        return rows
    slab = C.scaling0["qlab"]
    for t in years:
        y = int(t)
        cpiratio = cpih(C, L, PC.hpovcpi, t) / cpih(C, PC.Lbase, PC.hpovcpi, PC.tb)
        allw, allp = [], []
        p0tot = p1tot = poptot = 0.0
        for h, g in PC.groups.items():
            wpc = lev(L, "EH", (h, t)) / lev(L, "POP", (h, t))
            w = g["w"] * (wpc / g["wpc0"])
            popt = lev(L, "POP", (h, t)) / slab
            pw = np.full(len(w), popt / len(w))
            z = g["z"] * cpiratio
            poor = w < z
            p0 = pw[poor].sum() / popt
            p1 = (pw[poor] * (1 - w[poor] / z)).sum() / popt
            rows.append((h, y, "p0", 100 * p0))
            rows.append((h, y, "p1", 100 * p1))
            rows.append((h, y, "gini", _gini(w, pw)))
            rows.append((h, y, "consumption_pc", wpc / cpiratio))
            allw.append(w)
            allp.append(pw)
            p0tot += p0 * popt
            p1tot += p1 * popt
            poptot += popt
        rows.append(("total", y, "p0", 100 * p0tot / poptot))
        rows.append(("total", y, "p1", 100 * p1tot / poptot))
        rows.append(("total", y, "gini", _gini(np.concatenate(allw), np.concatenate(allp))))
    return rows


def _gini(w, p):
    """Gini coefficient of weighted observations (reppov.gms ginirep)."""
    w = np.asarray(w, dtype=float)
    p = np.asarray(p, dtype=float)
    o = np.argsort(w, kind="stable")
    w = w[o]
    p = p[o]
    P = p.sum()
    m = (w * p).sum() / P
    cp = np.cumsum(p)
    cwp = np.cumsum(w * p)
    below = np.zeros(len(w))
    below[1:] = w[1:] * cp[:-1] - cwp[:-1]
    s = (p * below).sum()
    return 2 * s / (2 * P ** 2 * m)

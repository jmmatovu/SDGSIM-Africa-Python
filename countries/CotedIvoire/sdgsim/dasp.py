"""Distributive analysis (DASP) in Python: port of the R package daspr (version 0.1.0), itself a port of the Stata
package DASP of Abdelkrim Araar and Jean-Yves Duclos (PEP, World Bank, UNDP, Universite Laval).  Licence GPL-3.

All estimators give design-based standard errors (Taylor linearisation).  Needs numpy only.

Results: Table (rows, columns), Curve (grid x and series), Diff (difference curve with confidence band), Surface."""
import math

import numpy as np

NA = float("nan")


# ============================================================================================ containers
class Table:
    def __init__(self, rows, cols, index="", extra=None):
        self.rows, self.index, self.extra = [str(r) for r in rows], index, extra or {}
        self.cols = {k: [float(v) for v in vs] for k, vs in cols.items()}

    def get(self, row, col):
        return self.cols[col][self.rows.index(str(row))]


class Curve:
    def __init__(self, x, series, xlab, ylab, title, ref45=False, lb=None, ub=None, extra=None):
        self.x, self.series, self.xlab, self.ylab, self.title, self.ref45 = x, series, xlab, ylab, title, ref45
        self.lb, self.ub, self.extra = lb, ub, extra or {}


class Diff(Curve):
    """curve2 - curve1 with confidence band, conclusion of the dominance test and crossings"""


class Surface:
    def __init__(self, z1, z2, dif, se, conclusion):
        self.z1, self.z2, self.dif, self.se, self.conclusion = z1, z2, dif, se, conclusion


# ============================================================================================ distributions
def _betacf(a, b, x):
    tiny = 1e-300
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 500):
        m2 = 2 * m
        aa = m * (b - m) * x / ((a + m2 - 1) * (a + m2))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1))
        d = 1 + aa * d
        d = 1 / (d if abs(d) > tiny else tiny)
        c = 1 + aa / c
        c = c if abs(c) > tiny else tiny
        de = d * c
        h *= de
        if abs(de - 1) < 1e-15:
            break
    return h


def _pt_upper(t, df):
    """P(T > t), t >= 0"""
    x = df / (df + t * t)
    a, b = df / 2.0, 0.5
    if x >= 1:
        return 0.5
    ln = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1) / (a + b + 2):
        i = math.exp(ln) * _betacf(a, b, x) / a
    else:
        i = 1 - math.exp(ln) * _betacf(b, a, 1 - x) / b
    return 0.5 * i


_QT = {}


def qt(p, df):
    """Quantile of Student's t (p > 0.5)"""
    k = (p, df)
    if k not in _QT:
        lo, hi, q = 0.0, 1.0, 1 - p
        while _pt_upper(hi, df) > q:
            hi *= 2
        for _ in range(200):
            m = 0.5 * (lo + hi)
            if _pt_upper(m, df) > q:
                lo = m
            else:
                hi = m
            if hi - lo < 1e-14 * hi:
                break
        _QT[k] = 0.5 * (lo + hi)
    return _QT[k]


def qnorm(p):
    from statistics import NormalDist
    nd = NormalDist()
    return np.array([nd.inv_cdf(float(x)) for x in np.atleast_1d(p)])


# ============================================================================================ survey design
class Design:
    """Sampling weights, strata and primary sampling units (None: every record is its own unit in one stratum)"""

    def __init__(self, weight, strata=None, psu=None):
        self.weight = np.asarray(weight, dtype=float)
        self.n = len(self.weight)
        self.strata = None if strata is None else np.unique(np.asarray(strata), return_inverse=True)[1]
        self.psu = None if psu is None else np.unique(np.asarray(psu), return_inverse=True)[1]
        self._g = None

    def sub(self, i):
        d = Design.__new__(Design)
        d.weight = self.weight[i]
        d.n = len(d.weight)
        d.strata = None if self.strata is None else self.strata[i]
        d.psu = None if self.psu is None else self.psu[i]
        d._g = None
        return d

    def groups(self):
        """(unit of each record, stratum of each unit)"""
        if self._g is None:
            st = np.zeros(self.n, dtype=int) if self.strata is None else self.strata
            ps = np.arange(self.n) if self.psu is None else self.psu
            key = st.astype(np.int64) * (int(ps.max()) + 1 if self.n else 1) + ps
            u, inv = np.unique(key, return_inverse=True)
            first = np.zeros(len(u), dtype=int)
            first[inv] = st
            self._g = (inv, first)
        return self._g

    def df(self):
        if self.strata is None and self.psu is None:
            return max(self.n - 1, 1)
        s = self.groups()[1]
        return max(len(s) - len(np.unique(s)), 1)

    def cov(self, U):
        """Design covariance of the weighted totals of the columns of U (a number for a vector)"""
        c = U * (self.weight if U.ndim == 1 else self.weight[:, None])
        c = np.where(np.isfinite(c), c, 0.0)
        one = c.ndim == 1
        if one:
            c = c[:, None]
        K = c.shape[1]
        V = np.zeros((K, K))
        if self.strata is None and self.psu is None:
            parts = [c]
        else:
            inv, s = self.groups()
            tot = np.column_stack([np.bincount(inv, weights=c[:, k], minlength=len(s)) for k in range(K)])
            parts = [tot[s == h] for h in np.unique(s)]
        for t in parts:
            nh = len(t)
            if nh < 2:
                continue
            d = t - t.mean(axis=0)
            V += nh / (nh - 1) * (d.T @ d)
        return float(V[0, 0]) if one else V


def _arr(v, n, default=1.0):
    if v is None:
        return np.full(n, default)
    v = np.asarray(v, dtype=float)
    return np.full(n, float(v)) if v.ndim == 0 else v


def prep(y, weight=None, hsize=None, design=None, group=None, positive=False):
    """(y, hsize, design, group, kept records) without missing values"""
    y = np.asarray(y, dtype=float)
    n = len(y)
    if design is None:
        design = Design(_arr(weight, n))
    hs = _arr(hsize, n)
    keep = np.isfinite(y) & np.isfinite(design.weight) & np.isfinite(hs)
    if positive:
        keep &= y > 0
    g = None if group is None else np.asarray(group).astype(str)[keep]
    if keep.all():
        return y, hs, design, g, keep
    return y[keep], hs[keep], design.sub(keep), g, keep


def ratio_se(d, a, b):
    """Ratio of two weighted totals and its linearised standard error"""
    w = d.weight
    Ta, Tb = float((w * a).sum()), float((w * b).sum())
    if Tb == 0:
        return NA, NA
    R = Ta / Tb
    return R, math.sqrt(max(d.cov((a - R * b) / Tb), 0.0))


def means(d, Z):
    w = d.weight
    W = w.sum()
    m = (w[:, None] * Z).sum(axis=0) / W
    return m, d.cov((Z - m) / W)


def dvar(g, V):
    g = np.asarray(g, dtype=float)
    return float(g @ V @ g)


def _sq(v):
    return math.sqrt(v) if v >= 0 else (0.0 if v > -1e-18 else NA)


def fun_se(d, Z, g):
    """Delta method with a numeric gradient (svy: mean ... ; nlcom)"""
    m, V = means(d, Z)
    est = float(g(m))
    eps = np.maximum(np.abs(m) * 1e-6, 1e-8)
    gr = np.zeros(len(m))
    for k in range(len(m)):
        a, b = m.copy(), m.copy()
        a[k] += eps[k]
        b[k] -= eps[k]
        gr[k] = (g(a) - g(b)) / (2 * eps[k])
    return est, _sq(dvar(gr, V))


def ci(est, se, d, level=95):
    t = qt(1 - (100 - level) / 200.0, d.df())
    return est - t * se, est + t * se


def wq(y, w, p):
    """Weighted quantile: first y at which the cumulated population share reaches p"""
    o = np.argsort(y, kind="stable")
    cw = np.cumsum(w[o]) / w.sum()
    i = np.minimum(np.searchsorted(cw, np.atleast_1d(p), side="left"), len(y) - 1)
    r = y[o][i]
    return float(r[0]) if np.ndim(p) == 0 else r


def bandwidth(y, fw):
    """Silverman rule on min(IQR/1.34, sd)"""
    n, W = len(y), fw.sum()
    m = (fw * y).sum() / W
    sd = math.sqrt(((fw * n / W) * (y - m) ** 2).sum() / (n - 1))
    q = wq(y, fw, np.array([0.25, 0.75]))
    return 0.9 * min((q[1] - q[0]) / 1.34, sd) * n ** (-0.2)


def _kernel(y, h, x):
    return np.exp(-0.5 * ((x - y) / h) ** 2) / (h * math.sqrt(2 * math.pi))


def dens(y, fw, x, h=None):
    h = bandwidth(y, fw) if h is None else h
    return float((fw * _kernel(y, h, x)).sum() / fw.sum())


def gapn(y, z, a, nor=True):
    """Poverty gap term ((z - y)/z)^a (a = 0: 1 if poor)"""
    if a == 0:
        return (z > y).astype(float)
    g = np.where(z > y, z - y, 0.0)
    if nor:
        g = g / z
    return np.where(z > y, g ** a, 0.0)


def fgt0(y, fw, z, a, nor=True):
    return float((fw * gapn(y, z, a, nor)).sum() / fw.sum())


def _groups(g):
    return sorted(set(g.tolist()))


def _grouped(p, core, index, level=95, extra=()):
    """Table of an index for the groups and the population; core(hsize) -> (estimate, se, ...)"""
    _, hs, d, g, _ = p
    labs, res = [], []
    if g is not None:
        for k in _groups(g):
            labs.append(k)
            res.append(core(hs * (g == k)))
        labs.append("Population")
    else:
        labs.append(index)
    res.append(core(hs))
    cols = {"Estimate": [], "STE": [], "LB": [], "UB": []}
    for e in extra:
        cols[e] = []
    for r in res:
        lo, up = ci(r[0], r[1], d, level)
        for c, v in zip(cols, (r[0], r[1], lo, up) + tuple(r[2:])):
            cols[c].append(v)
    return Table(labs, cols, index)


# ============================================================================================ inequality
def _upper(v):
    """upper partial sums (from i to n)"""
    s = np.cumsum(v)
    out = np.empty(len(v))
    out[0] = s[-1]
    out[1:] = s[-1] - s[:-1]
    return out


def _alienation(v, fw):
    """Gini contributions of the sorted values v, and their weighted mean value mu"""
    W = fw.sum()
    smw, smwy = np.cumsum(fw), np.cumsum(v * fw)
    mu = smwy[-1] / W
    l1 = np.concatenate(([0.0], smwy[:-1]))
    return mu + v * ((2 * smw - fw) / W - 1) - (2 * l1 + fw * v) / W, mu


def _gini_parts(v, hs, fw):
    """v, hs, fw sorted by the ranking variable: (vec_a, xi, mu)"""
    W = fw.sum()
    ca, mu = _alienation(v, fw)
    xi = (fw * ca).sum() / W
    th = (_upper(fw * v) - _upper(fw) * v) * (2 / W)
    return np.where(hs == 0, 0.0, hs * (ca + (v - mu) + th - xi)), xi, mu


def gini_vec(y, hs, d, rank=None, typ="rel"):
    o = np.argsort(y if rank is None else rank, kind="stable")
    y2, h2, d2 = y[o], hs[o], d.sub(o)
    a, xi, mu = _gini_parts(y2, h2, h2 * d2.weight)
    b = 2 * h2 if typ == "abs" else 2 * h2 * y2
    est = xi / 2 if typ == "abs" else (xi / (2 * mu) if mu != 0 else NA)
    return float(est), ratio_se(d2, a, b)[1], a, b, o, d2


def igini(x, weight=None, hsize=None, group=None, rank=None, typ="rel", design=None, level=95):
    p = prep(x, weight, hsize, design, group)
    rk = None if rank is None else np.asarray(rank, dtype=float)[p[4]]
    nm = ("Absolute " if typ == "abs" else "") + ("Concentration" if rank is not None else "Gini")
    return _grouped(p, lambda h: gini_vec(p[0], h, p[2], rk, typ)[:2], nm, level)


def _atkinson(y, hs, d, e):
    if e != 1:
        m, V = means(d, np.column_stack([hs * y ** (1 - e), hs, hs * y]))
        a, b, c = m
        est = 1 - a ** (1 / (1 - e)) * b ** (1 + 1 / (e - 1)) / c
        g = [-(1 / (1 - e)) * a ** (1 / (1 - e) - 1) * b ** (1 + 1 / (e - 1)) / c,
             -(1 + 1 / (e - 1)) * a ** (1 / (1 - e)) * b ** (1 / (e - 1)) / c,
             a ** (1 / (1 - e)) * b ** (1 + 1 / (e - 1)) / c ** 2]
    else:
        m, V = means(d, np.column_stack([hs * np.log(y), hs, hs * y]))
        a, b, c = m
        x = math.exp(a / b)
        est = 1 - x * (b / c)
        g = [-x * (1 / b) * (b / c), x * (a / b ** 2) * (b / c) - x * (1 / c), x * (b / c ** 2)]
    return float(est), _sq(dvar(g, V))


def iatkinson(x, weight=None, hsize=None, group=None, epsilon=0.5, design=None, level=95):
    p = prep(x, weight, hsize, design, group, positive=True)
    return _grouped(p, lambda h: _atkinson(p[0], h, p[2], epsilon), "Atkinson", level)


def _entropy(y, hs, d, t):
    f = np.log(y) if t == 0 else y * np.log(y) if t == 1 else y ** t
    m, V = means(d, np.column_stack([hs * f, hs, hs * y]))
    a, b, c = m
    if t == 0:
        est, g = math.log(c / b) - a / b, [-1 / b, (a - b) / b ** 2, 1 / c]
    elif t == 1:
        est, g = a / c - math.log(c / b), [1 / c, 1 / b, -(a + c) / c ** 2]
    else:
        k = 1 / (t * (t - 1))
        est = k * ((a / b) / ((c / b) ** t) - 1)
        g = [k * b ** (t - 1) / c ** t, (1 / t) * a * b ** (t - 2) / c ** t, (1 / (1 - t)) * (a * b ** (t - 1)) / c ** (t + 1)]
    return float(est), _sq(dvar(g, V))


def ientropy(x, weight=None, hsize=None, group=None, theta=1, design=None, level=95):
    p = prep(x, weight, hsize, design, group, positive=True)
    return _grouped(p, lambda h: _entropy(p[0], h, p[2], theta), "Generalized entropy", level)


def icvar(x, weight=None, hsize=None, group=None, design=None, level=95):
    p = prep(x, weight, hsize, design, group)

    def core(h):
        m, V = means(p[2], np.column_stack([h * p[0] ** 2, h, h * p[0]]))
        a, b, c = m
        i = a * b / c ** 2 - 1
        return math.sqrt(i), 0.5 * i ** -0.5 * _sq(dvar([b / c ** 2, a / c ** 2, -2 * a * b / c ** 3], V))
    return _grouped(p, core, "Coefficient of variation", level)


# ============================================================================================ poverty
def _fgt(y, hs, d, pline, a, nor, opl, prop, perc, ede):
    fw = hs * d.weight
    if opl == "median":
        opl, perc = "quantile", 0.5
    if opl == "none":
        z = pline
    else:
        q = (fw * y).sum() / fw.sum() if opl == "mean" else wq(y, fw, perc)
        z = prop * q
        pp = dens(y, fw, z) if a == 0 else a * fgt0(y, fw, z, a - 1, False)
    est = fgt0(y, fw, z, a, nor)
    if opl == "none":
        se = ratio_se(d, hs * gapn(y, z, a, nor), hs)[1]
    else:
        num = hs * gapn(y, z, a, False)
        if opl == "mean":
            sn, hy = pp * hs * (prop * y - z), prop * hs * y
        else:
            i = (q > y) - perc
            fq = dens(y, fw, q)
            sn, hy = -pp * hs * prop * i / fq, -hs * prop * i / fq + hs * z
        Z = np.column_stack([num, sn, hy, hs])
        if nor and a != 0:
            se = fun_se(d, Z, lambda m: (m[0] / m[3] + m[1] / m[3]) / ((m[2] / m[3]) ** a))[1]
        else:
            se = fun_se(d, Z, lambda m: m[0] / m[3] + m[1] / m[3])[1]
    if ede and a != 0:
        se = (1 / a) * est ** (1 / a - 1) * se if est > 0 else NA
        est = est ** (1 / a)
    return est, se


def ifgt(x, pline=None, alpha=0, weight=None, hsize=None, group=None, typ="nor", opl="none", prop=0.5, perc=0.4,
         index="fgt", design=None, level=95):
    p = prep(x, weight, hsize, design, group)
    return _grouped(p, lambda h: _fgt(p[0], h, p[2], pline, alpha, typ == "nor", opl, prop, perc, index == "ede"),
                    "%s(alpha=%g)" % ("FGT-EDE" if index == "ede" else "FGT", alpha), level)


def iwatts(x, pline, weight=None, hsize=None, group=None, design=None, level=95):
    p = prep(x, weight, hsize, design, group, positive=True)
    v = np.where(pline > p[0], math.log(pline) - np.log(p[0]), 0.0)
    return _grouped(p, lambda h: ratio_se(p[2], h * v, h), "Watts", level)


def isst(x, pline, weight=None, hsize=None, group=None, design=None, level=95):
    p = prep(x, weight, hsize, design, group)
    y, d = p[0], p[2]
    o = np.argsort(y, kind="stable")
    d2 = d.sub(o)
    cg = np.where(pline > y[o], 1 - y[o] / pline, 0.0)

    def core(h):
        h2 = h[o]
        a = _gini_parts(cg, h2, h2 * d2.weight)[0]
        r, se = ratio_se(d2, a - 2 * h2 * cg, 2 * h2)          # (0 - mean) instead of (gap - mean), minus the gap
        return -r, se
    return _grouped(p, core, "Sen-Shorrocks-Thon", level)


# ============================================================================================ curves
def lorenz_ord(x, fw, rank, typ, p):
    o = np.argsort(x if rank is None else rank, kind="stable")
    y, w = x[o], fw[o]
    W = w.sum()
    if typ == "abs":
        y = y - (w * y).sum() / W
    cw, cy = np.cumsum(w) / W, np.cumsum(w * y)
    v = cy / cy[-1] if typ == "rel" else cy / W
    return np.interp(p, np.concatenate(([0.0], cw)), np.concatenate(([0.0], v)))


def _curve(x, weight, hsize, group, f):
    """series of f(values, weights, kept records) for all records or by group"""
    x = np.asarray(x, dtype=float)
    fw = _arr(weight, len(x)) * _arr(hsize, len(x))
    k = np.isfinite(x) & np.isfinite(fw)
    if group is None:
        return {"curve": f(x[k], fw[k], k)}
    g = np.asarray(group).astype(str)
    out = {}
    for s in _groups(g[k]):
        i = k & (g == s)
        out[s] = f(x[i], fw[i], i)
    return out


def clorenz(x, weight=None, hsize=None, group=None, rank=None, typ="rel", lo=0.0, hi=1.0, n=100):
    p = np.linspace(lo, hi, n + 1)
    s = _curve(x, weight, hsize, group, lambda y, w, k: lorenz_ord(y, w, None if rank is None else np.asarray(rank, dtype=float)[k], typ, p))
    yl = {"rel": "L(p)", "gen": "GL(p)", "abs": "AL(p)"}[typ]
    return Curve(p, s, "Percentiles (p)", yl.replace("L", "C") if rank is not None else yl,
                 "Concentration curve" if rank is not None else
                 {"rel": "Lorenz curve", "gen": "Generalized Lorenz curve", "abs": "Absolute Lorenz curve"}[typ], typ == "rel")


def _grid(x, lo, hi, n):
    return np.linspace(np.nanmin(x) if lo is None else lo, np.nanmax(x) if hi is None else hi, n + 1)


def cfgt(x, alpha=0, weight=None, hsize=None, group=None, typ="nor", lo=None, hi=None, n=100):
    z = _grid(x, lo, hi, n)
    s = _curve(x, weight, hsize, group, lambda y, w, k: np.array(
        [fgt0(y, w, zz, alpha, typ == "nor") if (zz != 0 or alpha == 0 or typ != "nor") else 0.0 for zz in z]))
    return Curve(z, s, "Poverty line (z)", "FGT(z, alpha=%g)" % alpha, "FGT curve (alpha = %g)" % alpha)


def ccdf(x, weight=None, hsize=None, group=None, lo=None, hi=None, n=100):
    c = cfgt(x, 0, weight, hsize, group, "abs", lo, hi, n)
    return Curve(c.x, c.series, "y", "F(y)", "CDF curve")


def cquantile(x, weight=None, hsize=None, group=None, typ="none", lo=0.0, hi=1.0, n=100):
    p = np.linspace(lo, hi, n + 1)

    def f(y, w, k):
        o = np.argsort(y, kind="stable")
        mu = (w * y).sum() / w.sum()
        q = y[o]
        q = q / mu if typ == "nor" else q - mu if typ == "abs" else q
        return np.interp(p, np.cumsum(w[o]) / w.sum(), q)
    return Curve(p, _curve(x, weight, hsize, group, f), "Percentiles (p)", {"none": "Q(p)", "nor": "Q(p)/mean", "abs": "Q(p) - mean"}[typ],
                 {"none": "Quantile curve", "nor": "Normalised quantile curve", "abs": "Absolute quantile curve"}[typ])


def cdensity(x, weight=None, hsize=None, group=None, lo=None, hi=None, n=100):
    z = _grid(x, lo, hi, n)

    def f(y, w, k):
        h = bandwidth(y, w)
        return np.array([dens(y, w, zz, h) for zz in z])
    return Curve(z, _curve(x, weight, hsize, group, f), "y", "f(y)", "Density curve")


# ============================================================================================ decompositions
def _gmeans(y, fw, g):
    m = np.empty(len(y))
    for k in _groups(g):
        i = g == k
        m[i] = (fw[i] * y[i]).sum() / fw[i].sum()
    return m


def _tab(rows, names, R, index):
    return Table(rows, {c: [r[j] for r in R] for j, c in enumerate(names)}, index)


def dfgt_group(x, group, pline, alpha=0, weight=None, hsize=None, design=None):
    _, hs, d, g, k = prep(x, weight, hsize, design, group)
    num = hs * gapn(np.asarray(x, dtype=float)[k], pline, alpha)
    rows, R = _groups(g), []
    for k in rows:
        i = (g == k).astype(float)
        r = ratio_se(d, num * i, num)
        R.append(ratio_se(d, num * i, hs * i) + ratio_se(d, hs * i, hs) + ratio_se(d, num * i, hs) + (100 * r[0], 100 * r[1]))
    t = ratio_se(d, num, hs)
    R.append(t + (1, 0) + t + (100, 0))
    return _tab(rows + ["Population"], ["FGT", "FGT_SE", "Pop.Share", "Share_SE", "Abs.Contr", "Abs_SE", "Rel.Contr%", "Rel_SE"], R,
                "FGT poverty by groups (alpha=%g)" % alpha)


def _entropy_bw(y, muk, hs, d, t):
    """standard errors of the within and the between component"""
    fw = hs * d.weight
    S = fw.sum()
    mu = (fw * y).sum() / S

    def wm(v):
        return (fw * v).sum() / S
    if t == 0:
        a = np.log(mu / muk) - (1 / muk) * (y - muk) + (1 / mu) * (y - mu)
        c = np.log(mu / y) + (1 / mu) * (y - mu)
    elif t == 1:
        g1, g2 = wm(-(1 / muk) * (y / mu)), wm(-(y / mu ** 2) * np.log(y / muk))
        g3 = wm(-(y / mu ** 2) * np.log(y / mu) - (1 / mu) * (y / mu))
        a = (y / mu) * np.log(y / muk) + g1 * (y - muk) + g2 * (y - mu)
        c = (y / mu) * np.log(y / mu) + g3 * (y - mu)
        return ratio_se(d, hs * a, hs)[1], ratio_se(d, hs * (c - a), hs)[1]
    else:
        cf = 1 / (t * (t - 1))
        g1 = t * muk ** (t - 1) / mu ** t
        g2, g3 = wm(-t * mu ** (-t - 1) * muk ** t), wm(-t * mu ** (-t - 1) * y ** t)
        a = cf * (muk ** t / mu ** t - 1 + g1 * (y - muk) + g2 * (y - mu))
        c = cf * (y ** t / mu ** t - 1 + g3 * (y - mu))
    return ratio_se(d, hs * (c - a), hs)[1], ratio_se(d, hs * a, hs)[1]


def dentropy_group(x, group, theta=0, weight=None, hsize=None, design=None):
    y, hs, d, g, _ = prep(x, weight, hsize, design, group, positive=True)
    t = theta
    f = np.log(y) if t == 0 else y * np.log(y) if t == 1 else y ** t
    tot = _entropy(y, hs, d, t)

    def fac(m):
        return 1.0 if t == 0 else ((m[0] / m[1]) / (m[3] / m[4])) ** t

    def gabs(m):
        k = m[0] / m[1]
        I = (math.log(k) - m[2] / m[1] if t == 0 else m[2] / m[0] - math.log(k) if t == 1 else
             1 / (t * (t - 1)) * ((m[2] / m[1]) * (m[1] / m[0]) ** t - 1))
        return I * (m[1] / m[4]) * fac(m)

    def gtot(m):
        mu = m[3] / m[4]
        return (math.log(mu) - m[5] / m[4] if t == 0 else m[5] / m[3] - math.log(mu) if t == 1 else
                1 / (t * (t - 1)) * ((m[5] / m[4]) * (m[4] / m[3]) ** t - 1))
    rows, R, ac, rc = _groups(g), [], 0.0, 0.0
    for k in rows:
        h = hs * (g == k)
        Z = np.column_stack([h * y, h, h * f, hs * y, hs, hs * f])
        a, r = fun_se(d, Z, gabs), fun_se(d, Z, lambda m: gabs(m) / gtot(m))
        ac += a[0]
        rc += r[0]
        R.append(_entropy(y, h, d, t) + ratio_se(d, h, hs) + fun_se(d, Z, fac) + a + (100 * r[0], 100 * r[1]))
    muk = _gmeans(y, hs * d.weight, g)
    b = _entropy(muk, hs, d, t)
    swit, sbet = _entropy_bw(y, muk, hs, d, t)
    R.append((NA, NA, NA, NA, NA, NA, ac, swit, 100 * rc, NA))
    R.append(b + (NA, NA, NA, NA, b[0], sbet, 100 * b[0] / tot[0], NA))
    R.append(tot + (1, 0, NA, NA) + tot + (100, 0))
    return _tab(rows + ["Within", "Between", "Population"], ["Entropy", "Ent_SE", "Pop.Share", "Share_SE", "(muk/mu)^t", "Fac_SE",
                                                             "Abs.Contr", "Abs_SE", "Rel.Contr%", "Rel_SE"], R,
                "Generalized entropy by groups (theta=%g)" % t)


def dgini_group(x, group, typ="rel", weight=None, hsize=None, design=None):
    y, hs, d, g, _ = prep(x, weight, hsize, design, group)
    G, Gs = gini_vec(y, hs, d, None, typ)[:2]
    rows, R, ac = _groups(g), [], 0.0
    for k in rows:
        h = hs * (g == k)
        e, s, va, _, o, d2 = gini_vec(y, h, d, None, typ)
        a = fun_se(d2, np.column_stack([va, h[o], hs[o], (hs * y)[o]]), lambda m: 0.5 * m[0] * m[1] / (m[2] * m[3]))
        ac += a[0]
        R.append((e, s) + ratio_se(d, h, hs) + ratio_se(d, h * y, hs * y) + a + (100 * a[0] / G, 100 * a[1] / G))
    b = gini_vec(_gmeans(y, hs * d.weight, g), hs, d, None, typ)[0]
    for v in (ac, b, G - b - ac):
        R.append((NA,) * 6 + (v, NA, 100 * v / G, NA))
    R.append((G, Gs, 1, 0, 1, 0, G, Gs, 100, 0))
    return _tab(rows + ["Within", "Between", "Overlap", "Population"], ["Gini", "Gini_SE", "Pop.Share", "Share_SE", "Inc.Share", "IncSh_SE",
                                                                       "Abs.Contr", "Abs_SE", "Rel.Contr%", "Rel_SE"], R, "Gini by groups")


def dgini_source(sources, weight=None, hsize=None, design=None):
    """sources: {name: vector}"""
    names, S = list(sources), [np.asarray(v, dtype=float) for v in sources.values()]
    tot = sum(S)
    _, hs, d, _, _ = prep(tot, weight, hsize, design)
    G, Gs = gini_vec(tot, hs, d)[:2]
    R = []
    for yk in S:
        c, cs, ca, cb, o, d2 = gini_vec(yk, hs, d, tot)
        k, ks, ka, kb, o2, _ = gini_vec(yk, hs, d)
        ia, ib = np.empty(len(yk)), np.empty(len(yk))
        ia[o2], ib[o2] = ka, kb
        r = fun_se(d2, np.column_stack([ca, cb, ia[o], ib[o]]), lambda m: (m[0] / m[1]) / (m[2] / m[3]))
        a = fun_se(d2, np.column_stack([(2 * hs * yk)[o], (2 * hs * tot)[o], ca, cb]), lambda m: (m[0] / m[1]) * (m[2] / m[3]))
        R.append(ratio_se(d, hs * yk, hs * tot) + (k, ks, c, cs) + r + a + (100 * a[0] / G, 100 * a[1] / G))
    R.append((1, 0, G, Gs, G, Gs, 1, 0, G, Gs, 100, 0))
    return _tab(names + ["Total"], ["Inc.Share", "IncSh_SE", "Own.Gini", "OwnG_SE", "Concentr", "Conc_SE", "Gini.Corr", "Corr_SE",
                                    "Abs.Contr", "Abs_SE", "Rel.Contr%", "Rel_SE"], R, "Gini by sources (Rao / Lerman-Yitzhaki)")


def _est_table(labs, R, d, level, index, extra=None):
    B = [ci(e, s, d, level) for e, s in R]
    c = {"Estimate": [r[0] for r in R], "STE": [r[1] for r in R], "LB": [b[0] for b in B], "UB": [b[1] for b in B]}
    c.update(extra or {})
    return Table(labs, c, index)


def dtcpov(X, pline, alpha, approach="jr", weight=None, hsize=None, design=None, level=95):
    """X: matrix records x periods"""
    X = np.asarray(X, dtype=float)
    T = X.shape[1]
    _, si, d, _, k = prep(X.sum(axis=1), weight, hsize, design)
    X = X[k]
    m = X.mean(axis=1)
    tga = sum(si * gapn(X[:, j], pline, alpha) for j in range(T))
    tg1 = sum(si * gapn(X[:, j], pline, 1) for j in range(T))
    nsi = si * T
    if approach == "jr":
        cga = si * gapn(m, pline, alpha)
        return _est_table(["Transient", "Chronic", "Total"],
                          [ratio_se(d, tga - T * cga, nsi), ratio_se(d, cga, si), ratio_se(d, tga, nsi)], d, level, "Transient / chronic FGT poverty")
    f = ratio_se(d, tga, nsi)
    tf = f[0] ** (1 / alpha)
    sf = f[1] * (1 / alpha) * f[0] ** (1 / alpha - 1) if f[0] > 0 else NA
    with np.errstate(divide="ignore", invalid="ignore"):
        th = si * ((tga / (T * si)) ** (1 / alpha) - tg1 / (T * si))
    th = np.where(np.isfinite(th), th, 0.0)
    sg = tg1 / T
    tr, ga = ratio_se(d, th, si), ratio_se(d, sg, si)
    Z = np.column_stack([tga, sg, th, nsi, si])
    c1 = fun_se(d, Z, lambda q: max(q[0] / q[3], 0) ** (1 / alpha) - q[2] / q[4])
    c2 = fun_se(d, Z, lambda q: max(q[0] / q[3], 0) ** (1 / alpha) - q[2] / q[4] - q[1] / q[4])
    return _est_table(["Gamma_1", "C_alpha", "Transient", "Chronic", "Total"],
                      [ga, (tf - tr[0] - ga[0], c2[1]), tr, (tf - tr[0], c1[1]), (tf, sf)], d, level, "Transient / chronic FGT poverty")


# ============================================================================================ dominance
def _two(x1, x2, w1, h1, w2, h2, group, d1, d2, r1=None, r2=None):
    """two distributions (y, hsize, design, rank) and True if they are two groups of one sample"""
    if x2 is not None:
        a, b = prep(x1, w1, h1, d1), prep(x2, w2, h2, d2)
        return (a[0], a[1], a[2], None if r1 is None else r1[a[4]]), (b[0], b[1], b[2], None if r2 is None else r2[b[4]]), False
    y, hs, d, g, k = prep(x1, w1, h1, d1, group)
    gs = _groups(g)
    if len(gs) != 2:
        raise ValueError("group must have exactly two distinct values")
    r = None if r1 is None else r1[k]
    return (y, hs * (g == gs[0]), d, r), (y, hs * (g == gs[1]), d, r), True


def _verdict(x, dif, kind):
    f = np.isfinite(dif)
    x, dif = x[f], dif[f]
    tol = max(1e-9, 1e-7 * np.abs(dif).max())
    pos, neg = bool((dif > tol).any()), bool((dif < -tol).any())
    s = np.where(np.abs(dif) <= tol, 0, np.sign(dif))
    cr = [float(x[i] - dif[i] * (x[i + 1] - x[i]) / (dif[i + 1] - dif[i])) for i in range(len(dif) - 1)
          if s[i] != 0 and s[i + 1] != 0 and s[i] != s[i + 1]]
    if not pos and not neg:
        c = "Identical distributions: no dominance." if kind == "pov" else "Identical curves: no dominance."
    elif not neg:
        c = ("Distribution 1 dominates distribution 2 (lower poverty over the range)." if kind == "pov" else
             "Curve 2 lies above curve 1: distribution 2 dominates (Lorenz).")
    elif not pos:
        c = ("Distribution 2 dominates distribution 1 (lower poverty over the range)." if kind == "pov" else
             "Curve 1 lies above curve 2: distribution 1 dominates (Lorenz).")
    else:
        c = "Curves cross: no dominance over the range."
    return c, cr


def _pvar(a, b, paired, u1, u2):
    return a[2].cov(u2 - u1) if paired else a[2].cov(u1) + b[2].cov(u2)


def _mkdiff(a, b, paired, x, e1, e2, se, level, kind, xlab, ylab, title):
    df = a[2].df() if paired else a[2].df() + b[2].df()
    dif = e2 - e1
    t = qt(1 - (100 - level) / 200.0, df)
    c, cr = _verdict(x, dif, kind)
    return Diff(x, {"Difference": dif}, xlab, ylab, title, False, dif - t * se, dif + t * se,
                {"curve1": e1, "curve2": e2, "se": se, "conclusion": c, "intersections": cr, "df": df})


def dompov(x1, x2=None, order=1, weight1=None, hsize1=None, weight2=None, hsize2=None, group=None, design1=None, design2=None,
           typ="nor", lo=None, hi=None, n=100, level=95):
    """Difference of two FGT curves of alpha = order - 1 (dicfgt) and the conclusion of the dominance test (dompov)"""
    al, nor = order - 1, typ == "nor"
    a, b, pa = _two(x1, x2, weight1, hsize1, weight2, hsize2, group, design1, design2)
    z = _grid(np.concatenate([a[0], b[0]]), lo, hi, n)
    T1, T2 = (a[2].weight * a[1]).sum(), (b[2].weight * b[1]).sum()
    e1, e2, se = np.zeros(len(z)), np.zeros(len(z)), np.zeros(len(z))
    for k, zz in enumerate(z):
        if zz == 0 and al != 0 and nor:
            continue
        n1, n2 = a[1] * gapn(a[0], zz, al, nor), b[1] * gapn(b[0], zz, al, nor)
        e1[k], e2[k] = (a[2].weight * n1).sum() / T1, (b[2].weight * n2).sum() / T2
        se[k] = math.sqrt(_pvar(a, b, pa, (n1 - e1[k] * a[1]) / T1, (n2 - e2[k] * b[1]) / T2))
    return _mkdiff(a, b, pa, z, e1, e2, se, level, "pov", "Poverty line (z)", "FGT2 - FGT1  (alpha = %g)" % al,
                   "Poverty dominance test (order s = %d)" % order)


def dicfgt(*a, **k):
    """Difference between two FGT curves (alpha instead of order)"""
    if "alpha" in k:
        k["order"] = k.pop("alpha") + 1
    return dompov(*a, **k)


def _kreg(x, y, fw, x0):
    """nonparametric regression E[y | x = x0]"""
    K = np.exp(-0.5 * ((x0 - x) / bandwidth(x, fw)) ** 2)
    return (fw * K * y).sum() / (fw * K).sum()


def _linf(t, p, typ):
    y, hs, d, rk = t
    fw = d.weight * hs
    if rk is None:
        q = wq(y, fw, p)
        inn = p * q + (y - q) * (y < q)
    else:
        qr = wq(rk, fw, p)
        e = _kreg(rk, y, fw, qr)
        inn = p * e + (y - e) * (rk < qr)
    num, den = hs * inn, hs if typ == "gen" else hs * y
    Tn, Td = (d.weight * num).sum(), (d.weight * den).sum()
    return (num - Tn / Td * den) / Td


def domineq(x1, x2=None, weight1=None, hsize1=None, weight2=None, hsize2=None, group=None, rank1=None, rank2=None,
            design1=None, design2=None, typ="rel", lo=0.0, hi=1.0, n=100, level=95):
    """Difference of two Lorenz or concentration curves (diclorenz) and the conclusion of the dominance test (domineq)"""
    a, b, pa = _two(x1, x2, weight1, hsize1, weight2, hsize2, group, design1, design2, rank1, rank2)
    p = np.linspace(lo, hi, n + 1)
    L1 = lorenz_ord(a[0], a[2].weight * a[1], a[3], typ, p)
    L2 = lorenz_ord(b[0], b[2].weight * b[1], b[3], typ, p)
    se = np.zeros(len(p))
    for k, q in enumerate(p):
        if 0 < q < 1:
            se[k] = math.sqrt(_pvar(a, b, pa, _linf(a, q, typ), _linf(b, q, typ)))
    return _mkdiff(a, b, pa, p, L1, L2, se, level, "ineq", "Percentile (p)", "GL2 - GL1" if typ == "gen" else "L2 - L1", "Lorenz dominance test")


diclorenz = domineq


def dombdpov(a1, b1, group, alpha1=0, alpha2=0, hsize=None, design=None, lo1=None, hi1=None, lo2=None, hi2=None, par1=20, par2=20):
    """Bidimensional poverty dominance of two groups of one sample (difference surface)"""
    g = np.asarray(group).astype(str)
    gs = _groups(g)
    hs, w = _arr(hsize, len(g)), design.weight
    h1, h2 = hs * (g == gs[0]), hs * (g == gs[1])
    z1, z2 = _grid(a1, lo1, hi1, par1), _grid(b1, lo2, hi2, par2)
    T1, T2 = (w * h1).sum(), (w * h2).sum()
    D, S = np.zeros((par1 + 1, par2 + 1)), np.zeros((par1 + 1, par2 + 1))
    for i, p in enumerate(z1):
        for j, q in enumerate(z2):
            f = ((p > a1) & (q > b1)).astype(float)
            if alpha1 or alpha2:
                f = np.where(f > 0, np.clip((p - a1) / p, 0, None) ** alpha1 * np.clip((q - b1) / q, 0, None) ** alpha2, 0.0)
            R1, R2 = (w * h1 * f).sum() / T1, (w * h2 * f).sum() / T2
            D[i, j] = R2 - R1
            S[i, j] = math.sqrt(design.cov((h2 * f - R2 * h2) / T2 - (h1 * f - R1 * h1) / T1))
    tol = max(1e-9, 1e-7 * np.abs(D).max())
    pos, neg = (D > tol).any(), (D < -tol).any()
    c = ("Identical surfaces: no bidimensional dominance." if not pos and not neg else
         "Distribution 1 dominates distribution 2 over the grid (lower bidim. poverty)." if not neg else
         "Distribution 2 dominates distribution 1 over the grid (lower bidim. poverty)." if not pos else
         "Surfaces intersect: no bidimensional dominance over the grid.")
    return Surface(z1, z2, D, S, c)


# ============================================================================================ polarization
def _oph(y, fw, al):
    """bandwidth of DASP for the polarization index"""
    k = fw != 0
    yy, ww = y[k], fw[k]
    n, W = len(yy), ww.sum()
    m = (ww * yy).sum() / W
    wn = ww * n / W
    d2 = (wn * (yy - m) ** 2).sum()
    sd, m2 = math.sqrt(d2 / (n - 1)), d2 / n
    sk = (wn * (yy - m) ** 3).sum() / n / m2 ** 1.5 if m2 > 0 else 0.0
    if not sk > 6:
        return 4.7 * n ** -0.5 * sd * al ** 0.1
    q = wq(yy, ww, np.array([0.25, 0.75]))
    ly = np.log(yy)
    lm = (ww * ly).sum() / W
    ls = math.sqrt((wn * (ly - lm) ** 2).sum() / (n - 1))
    return n ** -0.5 * (q[1] - q[0]) * (3.76 + 14.7 * ls) / ((1 + 1.09e-4 * ls) ** (7268 + 15323 * al))


def _der(y, hs, d, al):
    """Duclos-Esteban-Ray index, se, alienation, identification, correlation"""
    o = np.argsort(y, kind="stable")
    y, hs, d2 = y[o], hs[o], d.sub(o)
    fw = hs * d2.weight
    W = fw.sum()
    y = y / ((fw * y).sum() / W)
    aa = _alienation(y, fw)[0]
    mu = (fw * y).sum() / W
    n = len(y)
    if al == 0:
        fk = np.ones(n)
    else:
        h = _oph(y, fw, al)
        fk = np.empty(n)
        lo, hi = np.searchsorted(y, y - 9 * h), np.searchsorted(y, y + 9 * h, side="right")     # the kernel is < 3e-18 outside
        for i in range(n):
            s = slice(lo[i], hi[i])
            fk[i] = np.dot(fw[s], np.exp(-0.5 * ((y[i] - y[s]) / h) ** 2))
        fk = (fk / (h * math.sqrt(2 * math.pi) * W)) ** al
    alien, ident = (fw * aa).sum() / W / (2 * mu), fk.mean()
    ca = fk * aa
    te = (fw * ca).sum() / W
    pol = te / (2 * mu ** (1 - al))
    rho = pol / (alien * ident) - 1
    th = (_upper(fw * fk * y) - _upper(fw * fk) * y) * (2 / W)
    a = hs * ((1 + al) * ca + (y * ((fw * fk).sum() / W) - (fw * y * fk).sum() / W) + th - (1 + al) * te)
    m, V = means(d2, np.column_stack([np.where(hs == 0, 0.0, a), hs * y, hs]))
    s1, s2, s3 = m
    g = [1 / (s2 ** (1 - al) * s3 ** al), s1 * (al - 1) / (s2 ** (2 - al) * s3 ** al), -al * s1 / (s2 ** (1 - al) * s3 ** (al + 1))]
    return float(pol), _sq(dvar(g, V)) / 2, float(alien), float(ident), float(rho)


def ipola(x, alpha=0.5, weight=None, hsize=None, group=None, design=None, level=95):
    p = prep(x, weight, hsize, design, group)
    return _grouped(p, lambda h: _der(p[0], h, p[2], alpha)[:2], "Duclos-Esteban-Ray polarization", level)


def dipola(x, alpha=0.5, weight=None, hsize=None, group=None, design=None, level=95):
    p = prep(x, weight, hsize, design, group)
    return _grouped(p, lambda h: _der(p[0], h, p[2], alpha), "Duclos-Esteban-Ray polarization (decomposition)", level,
                    ("Alienation", "Identification", "Correlation"))


def ipolfw(x, weight=None, hsize=None, group=None, design=None, level=95):
    p = prep(x, weight, hsize, design, group)
    o = np.argsort(p[0], kind="stable")
    y, d2 = p[0][o], p[2].sub(o)

    def core(h):
        hs = h[o]
        fw = hs * d2.weight
        W = fw.sum()
        q = wq(y, fw, 0.5)
        fq = dens(y, fw, q)
        aa, mu = _alienation(y, fw)
        xi = (fw * aa).sum() / W
        th = (_upper(fw * y) - _upper(fw) * y) * (2 / W)
        a = hs * (2 * y - aa - (y - mu) - th + xi) - 4 * hs * (0.5 * q + (y - q) * (y < q))
        return ratio_se(d2, a, hs * q - hs * ((q > y) - 0.5) / fq)
    return _grouped(p, core, "Foster-Wolfson polarization", level)


# ============================================================================================ pro-poor growth
class _Pair:
    """two income vectors of the same records (one design, household size per period)"""

    def __init__(self, x1, x2, weight, hsize1, hsize2, design):
        n = len(x1)
        d = Design(_arr(weight, n)) if design is None else design
        h1, h2 = _arr(hsize1, n), _arr(hsize2, n)
        k = np.isfinite(x1) & np.isfinite(x2) & np.isfinite(d.weight) & np.isfinite(h1) & np.isfinite(h2)
        self.x1, self.x2, self.h1, self.h2, self.d = x1[k], x2[k], h1[k], h2[k], d.sub(k)
        self.f1, self.f2 = self.d.weight * self.h1, self.d.weight * self.h2
        self.S1, self.S2 = self.f1.sum(), self.f2.sum()
        self.m1, self.m2 = (self.f1 * self.x1).sum() / self.S1, (self.f2 * self.x2).sum() / self.S2

    def quantiles(self, p):
        self.b1, self.b2 = bandwidth(self.x1, self.f1), bandwidth(self.x2, self.f2)
        return wq(self.x1, self.f1, p), wq(self.x2, self.f2, p)

    def dual(self, pp, q1, q2, crv):
        x1, x2, h1, h2, S1, S2 = self.x1, self.x2, self.h1, self.h2, self.S1, self.S2
        f1, f2 = dens(x1, self.f1, q1, self.b1), dens(x2, self.f2, q2, self.b2)
        V = self.d.cov(np.column_stack([h1 * x1, h1, h1 * q1 - h1 * ((q1 > x1) - pp) / f1,
                                        h2 * x2, h2, h2 * q2 - h2 * ((q2 > x2) - pp) / f2]))
        e1, e2, b1, b2 = self.m1 * S1, self.m2 * S2, q1 * S1, q2 * S2
        if crv == 1:
            g, est = [0, b1 / S1 ** 2, -1 / S1, 0, -b2 / S2 ** 2, 1 / S2], q2 - q1
        elif crv == 2:
            g = [0, b2 / (b1 * S2), -b2 * S1 / (S2 * b1 ** 2), 0, -(b2 * S1) / (b1 * S2 ** 2), S1 / (S2 * b1)]
            est = q2 / q1 - 1
        else:
            g = [e2 * S1 / (S2 * e1 ** 2), b2 / (b1 * S2) - e2 / (e1 * S2), -b2 * S1 / (S2 * b1 ** 2), -S1 / (S2 * e1),
                 -(b2 * S1) / (b1 * S2 ** 2) + (e2 * S1) / (e1 * S2 ** 2), S1 / (S2 * b1)]
            est = q2 / q1 - self.m2 / self.m1
        return est, _sq(dvar(g, V))


def cpropoor(x1, x2, primal=True, alpha=0, app="abs", crv=1, cons=0.0, lo=None, hi=None, n=100, weight=None, hsize1=None,
             hsize2=None, design=None, level=95):
    """Pro-poor curves.  Primal: difference of the FGT curves (app abs or rel); dual: crv 1 = Q2 - Q1, 2 = Q2/Q1 - 1,
    3 = Q2/Q1 - mean2/mean1"""
    q = _Pair(np.asarray(x1, dtype=float), np.asarray(x2, dtype=float), weight, hsize1, hsize2, design)
    d = q.d
    t = qt(1 - (100 - level) / 200.0, d.df())
    est, se = np.zeros(n + 1), np.zeros(n + 1)
    if primal:
        nor = app == "rel" and alpha != 0
        lo = min(q.x1.min(), q.x2.min()) if lo is None else lo
        hi = max(np.quantile(q.x1, 0.99), np.quantile(q.x2, 0.99)) if hi is None else hi
        x = np.linspace(lo, hi, n + 1)
        for i, z in enumerate(x):
            z2 = (q.m2 / q.m1) * z if app == "rel" else z + cons
            n1 = 0 * q.h1 if nor and z == 0 else q.h1 * gapn(q.x1, z, alpha, nor)
            n2 = 0 * q.h2 if nor and z2 == 0 else q.h2 * gapn(q.x2, z2, alpha, nor)
            m, V = means(d, np.column_stack([n1, q.h1, n2, q.h2]))
            est[i] = m[2] / m[3] - m[0] / m[1]
            se[i] = _sq(dvar([-1 / m[1], m[0] / m[1] ** 2, 1 / m[3], -m[2] / m[3] ** 2], V))
        xl, tt = "Poverty line (z)", "%s pro-poor curve (order s=%d)" % ("Relative" if app == "rel" else "Absolute", alpha + 1)
    else:
        x = np.linspace(0.05 if lo is None else lo, 0.95 if hi is None else hi, n + 1)
        q1, q2 = q.quantiles(x)
        for i, p in enumerate(x):
            est[i], se[i] = q.dual(p, q1[i], q2[i], crv)
        xl, tt = "Percentiles (p)", "Dual pro-poor curve (crv=%d)" % crv
    return Diff(x, {"Difference": est}, xl, "Difference (2 - 1)", tt, False, est - t * se, est + t * se, {"pair": q, "se": se})


def gicur(x1, x2, weight=None, hsize1=None, hsize2=None, pline=None, design=None, lo=0.05, hi=0.95, n=100, level=95):
    """Growth incidence curve"""
    c = cpropoor(x1, x2, False, 0, "abs", 2, 0, lo, hi, n, weight, hsize1, hsize2, design, level)
    q, v = c.extra["pair"], c.series["Difference"]
    ex = {"mean_growth": q.m2 / q.m1 - 1, "se": c.extra["se"]}
    if pline is not None:
        s = c.x <= fgt0(q.x1, q.f1, pline, 0)
        ex["poor_growth"] = float(v[s].mean()) if s.any() else NA
    return Curve(c.x, {"growth": v}, "Percentiles (p)", "Growth rate  Q2(p)/Q1(p) - 1", "Growth incidence curve", False, c.lb, c.ub, ex)


def ipropoor(x1, x2, pline, alpha=0, typ="nor", weight=None, hsize1=None, hsize2=None, design=None, level=95):
    """Pro-poor growth indices: Ravallion-Chen, Kakwani-Pernia, poverty-equivalent growth rate"""
    q = _Pair(np.asarray(x1, dtype=float), np.asarray(x2, dtype=float), weight, hsize1, hsize2, design)
    y1, y2, h1, h2, d, mu1, mu2, pl, al = q.x1, q.x2, q.h1, q.h2, q.d, q.m1, q.m2, pline, alpha
    cpl, nor = mu1 / mu2 * pl, typ == "nor"
    if al == 0:
        de = dens(y1, np.ones(len(y1)), cpl)
        p1, p2 = pl / mu2 * de, -pl * mu1 / mu2 ** 2 * de
    elif not nor:
        s = gapn(y1, cpl, al - 1, False).mean()
        p1, p2 = al * pl / mu2 * s, -al * pl * mu1 / mu2 ** 2 * s
    else:
        t = (y1 / pl) * (mu2 / mu1)
        s = np.where(1 > t, np.where(1 > t, 1 - t, 1.0) ** (al - 1) * y1 / pl, 0.0).mean()
        p1, p2 = al * mu2 / mu1 ** 2 * s, -al / mu1 * s
    poor = pl > y1
    with np.errstate(divide="ignore", invalid="ignore"):
        w2 = np.where(poor, -h2 * (y2 / y1), 0.0)
    hy1, hy2 = h1 * y1, h2 * y2
    n1 = h1 * gapn(y1, pl, al, nor)
    n12 = h1 * gapn(y1, pl * mu1 / mu2, al, nor) + p1 * h1 * (y1 - mu1) + p2 * h2 * (y2 - mu2)
    n2 = h2 * gapn(y2, pl, al, nor)
    m, V = means(d, np.column_stack([np.where(poor, -h1, 0.0), h1, h1 * poor, hy1, w2, h2, hy2]))
    a1, a2, a3, a4, a5, a6, a7 = m
    if a3 == 0:
        e0 = e00 = s0 = s00 = NA
    else:
        e0 = (a1 / a2 - a5 / a6) / (a3 / a2)
        s0 = _sq(dvar([1 / a3, -a5 / (a3 * a6), -a1 / a3 ** 2 + (a2 * a5) / (a3 ** 2 * a6), 0, -a2 / (a3 * a6), (a2 * a5) / (a3 * a6 ** 2), 0], V))
        e00 = e0 - ((a2 * a7) / (a6 * a4) - 1)
        s00 = _sq(dvar([1 / a3, -a5 / (a3 * a6) - a7 / (a4 * a6), -a1 / a3 ** 2 + (a2 * a5) / (a3 ** 2 * a6), (a2 * a7) / (a4 ** 2 * a6),
                        -a2 / (a3 * a6), (a2 * a5) / (a3 * a6 ** 2) + (a2 * a7) / (a4 * a6 ** 2), -a2 / (a4 * a6)], V))
    m, V = means(d, np.column_stack([n1, h1, hy1, n12, n2, h2, hy2]))
    s1, s2, s5, s7, s3, s4, s6 = m
    A, B, C, D = s4 * s1 - s3 * s2, (s1 - s7) * s4, s6 * s2 - s5 * s4, s5 * s4
    A3, F = s4 * s7 - s3 * s2, C / D
    if abs(s1 - s7) <= 1e-9 * abs(s1):      # growth too small to change poverty: indices undefined
        E = E3 = t1 = t2 = t3 = NA
    else:
        E, E3 = A / B, A3 / B
        t1 = _sq(dvar([(s4 * B - A) / B ** 2, -s3 / B, 0, s4 * A / B ** 2, -s2 / B, (s1 * B - (s1 - s7) * A) / B ** 2, 0], V))
        t2 = _sq(dvar([F * ((s4 * B - A) / B ** 2), E * (s6 / D) - F * (s3 / B), -E * ((s4 * (D + C)) / D ** 2), F * (s4 * A / B ** 2),
                       -F * (s2 / B), -E * (s5 * (D + C) / D ** 2) + F * ((s1 * B - (s1 - s7) * A) / B ** 2), E * s2 / D], V))
        t3 = _sq(dvar([F * ((-s4 * A3) / B ** 2), E3 * (s6 / D) - F * (s3 / B), -E3 * ((s4 * (D + C)) / D ** 2),
                       F * (s4 * (B + A3) / B ** 2), -F * (s2 / B),
                       -E3 * (s5 * (D + C) / D ** 2) + F * ((s7 * B - (s1 - s7) * A3) / B ** 2), E3 * s2 / D], V))
    tg = _sq(dvar([0, s6 / D, -((s4 * (D + C)) / D ** 2), 0, 0, -(s5 * (D + C) / D ** 2), s2 / D], V))
    return _est_table(["Growth rate (g)", "Ravallion-Chen (2003)", "Ravallion-Chen - g", "Kakwani-Pernia (2000)", "PEGR", "PEGR - g"],
                      [(F, tg), (e0, s0), (e00, s00), (E, t1), (F * E, t2), (F * E3, t3)], d, level, "Pro-poor indices")


# ============================================================================================ targeting
def itargetg(x, group=None, pline=None, alpha=0, typ="lump", constam=1.0, prop=1.0, weight=None, hsize=None, design=None):
    """Marginal impact on poverty of a transfer to a group (lump: constam per person; prop: prop % of income)"""
    y, hst, d, g, _ = prep(x, weight, hsize, design, group)
    am = prop / 100 if typ == "prop" else constam

    def mk(mask):
        hs = hst * mask
        if alpha == 0:
            num = hs * (pline > y)
            s = hs > 0
            ni = -hs * _kernel(y, bandwidth(y[s], (d.weight * hs)[s]), pline)
            if typ == "prop":
                ni = ni * pline
        else:
            num = hs * gapn(y, pline, alpha)
            ni = -alpha / pline * hs * gapn(y, pline, alpha - 1)
            if typ == "prop":
                ni = alpha * num + pline * ni
        a, b = ratio_se(d, ni, hs), ratio_se(d, ni, hst)
        return ratio_se(d, hs, hst) + ratio_se(d, num, hs) + (a[0] * am, a[1] * am, b[0] * am, b[1] * am)
    gs = [] if g is None else _groups(g)
    return _tab(gs + ["Population"], ["Pop.share", "Pop.share.SE", "FGT", "FGT.SE", "Impact.group", "Impact.group.SE", "Impact.pop", "Impact.pop.SE"],
                [mk((g == k).astype(float)) for k in gs] + [mk(np.ones(len(y)))], "Targeting (poverty reduction)")


def _best(yt, fw, idx, al, pl, budget, part):
    """group and transfer with the largest poverty reduction per unit of transfer"""
    S = fw.sum()
    best, bg, bt = -np.inf, next(iter(idx)), 0.0
    for g, s in idx.items():
        yy, ww = yt[s], fw[s]
        sw = ww.sum()
        phi = sw / S
        poor = pl > yy
        if not poor.any():
            continue
        yp, wp = yy[poor], ww[poor]           # only the poor change the index
        mx = min(budget / phi, (pl - yp).max())
        if mx <= 0:
            continue
        ra = np.linspace(0, mx, part + 1)[1:]
        ft = np.empty(part)
        for j, r in enumerate(ra):
            if al == 0:
                rp = ((yp + r / phi) > pl).astype(float)
            elif al == 1:
                rp = np.minimum(r / phi, pl - yp) / pl
            else:
                rp = ((pl - yp) / pl) ** al - ((pl - np.minimum(yp + r / phi, pl)) / pl) ** al
            ft[j] = phi * (wp * rp).sum() / sw / r
        k = int(np.argmax(ft))
        if ft[k] > best:
            best, bg, bt = ft[k], g, ra[k]
    return bt, bg


def ogtpr(x, group, pline, alpha=0, trans=1.0, part=200, weight=None, hsize=None, design=None):
    """Optimal allocation of a budget (trans per person of the population) over groups"""
    y, hs, d, g, _ = prep(x, weight, hsize, design, group)
    fw = d.weight * hs
    gs = _groups(g)
    idx = {k: np.flatnonzero(g == k) for k in gs}
    phi = {k: fw[i].sum() / fw.sum() for k, i in idx.items()}
    cost = {k: 0.0 for k in gs}
    t, b = _best(y, fw, idx, alpha, pline, trans, part)
    cost[b] = min(t, trans)
    left, guard = trans - sum(cost.values()), 0
    while left > trans / 1e4 and guard < 1000:
        guard += 1
        yt = y.copy()
        for k, i in idx.items():
            yt[i] += cost[k] / phi[k]
        t, b = _best(yt, fw, idx, alpha, pline, left, max(2, int((left / trans) * part)) if alpha != 0 else part)
        if t == 0:
            break
        cost[b] += min(t, left)
        left = trans - sum(cost.values())
        if left <= trans / 1e4:
            cost[b] += left
            left = 0.0
    return Table(gs, {"FGT": [fgt0(y[idx[k]], fw[idx[k]], pline, alpha) for k in gs], "Pop.share": [100 * phi[k] for k in gs],
                      "Opt.transfer.pc": [cost[k] / phi[k] for k in gs], "Opt.transfer": [cost[k] for k in gs]},
                 "Optimal group targeting", {"used": trans - left})


# ============================================================================================ poverty elasticities
def efgt_growth(x, pline, alpha=0, group=None, weight=None, hsize=None, design=None, level=95):
    p = prep(x, weight, hsize, design, group)
    y, hst, d, _, _ = p

    def core(hs):
        if alpha == 0:
            s = hs > 0
            num = -hs * pline * _kernel(y, bandwidth(y[s], (d.weight * hs)[s]), pline)
        else:
            num = alpha * (hs * gapn(y, pline, alpha) - hs * gapn(y, pline, alpha - 1))
        w, V = means(d, np.column_stack([num, hs, hst * gapn(y, pline, alpha), hst]))
        a, b, c, e = w
        if c == 0:
            return NA, NA
        return float(a * e / (b * c)), _sq(dvar([e / (b * c), -a * e / (b ** 2 * c), -a * e / (c ** 2 * b), a / (b * c)], V))
    t = _grouped(p, core, "FGT growth elasticity", level)
    if group is None:
        t.rows = ["Population"]
    return t


def efgt_gini(x, pline, alpha=0, weight=None, hsize=None, design=None, level=95):
    p = prep(x, weight, hsize, design)
    y, _, d, _, _ = p

    def core(hs):
        fw = d.weight * hs
        o = np.argsort(y, kind="stable")
        v = np.empty(len(y))
        v[o] = _gini_parts(y[o], hs[o], fw[o])[0]
        if alpha == 0:
            w, V = means(d, np.column_stack([v, v, hs * _kernel(y, bandwidth(y, fw), pline), hs * (pline > y), hs * (y - pline), hs]))
            a, b, c, e, f, i = w
            if e == 0:
                return NA, NA
            g = [(1 / b) * (c / e) * (f / i), -(a / b ** 2) * (c / e) * (f / i), (a / b) * (1 / e) * (f / i),
                 -(a / b) * (c / e ** 2) * (f / i), (a / b) * (c / e) * (1 / i), -(a / b) * (c / e) * (f / i ** 2)]
            return float((a / b) * (c / e) * (f / i)), _sq(dvar(g, V))
        n1 = hs * gapn(y, pline, alpha)
        w, V = means(d, np.column_stack([v, v, n1, hs * gapn(y, pline, alpha - 1), n1, hs * (y - pline), hs * pline]))
        a, b, c, e, f, i, j = w
        if f == 0:
            return NA, NA
        u = c / f + (e / f) * (i / j)
        g = [(1 / b) * u, -(a / b ** 2) * u, (a / b) * (1 / f), (a / b) * ((1 / f) * (i / j)),
             -(a / b) * (c / f ** 2 + (e / f ** 2) * (i / j)), (a / b) * ((e / f) * (1 / j)), -(a / b) * ((e / f) * (i / j ** 2))]
        return float(alpha * (a / b) * u), alpha * _sq(dvar(g, V))
    return _grouped(p, core, "FGT inequality (Gini) elasticity", level)


def efgt_ineq(x, pline, alpha=0, perc=1.0, weight=None, hsize=None, design=None):
    y, hs, d, _, _ = prep(x, weight, hsize, design)
    fw = d.weight * hs
    mu, P = (fw * y).sum() / fw.sum(), fgt0(y, fw, pline, alpha)
    if P == 0:
        return Table(["Analytic", "Simulated"], {"Estimate": [NA, NA]}, "FGT inequality elasticity (approximations)")
    if alpha == 0:
        num = (mu - pline) * dens(y, fw, pline)
    else:
        num = alpha * (P + (mu / pline - 1) * fgt0(y, fw, pline, alpha - 1))
    sy = y + (perc / 100) * (y - mu)
    return Table(["Analytic", "Simulated"], {"Estimate": [num / P, (fgt0(sy, fw, pline, alpha) - P) / P / (perc / 100)]},
                 "FGT inequality elasticity (approximations)")


def _agini(y, fw, rank=None):
    """concentration coefficient from squared cumulated population shares"""
    o = np.argsort(-(y if rank is None else rank), kind="stable")
    v = np.cumsum(fw[o]) ** 2
    pp = np.diff(np.concatenate(([0.0], v))) / v[-1]
    return 1 - (pp * y[o]).sum() / ((fw * y).sum() / fw.sum())


def efgt_comp(sources, pline, alpha=0, prc=1.0, weight=None, hsize=None, design=None):
    """Poverty impact and elasticity of the inequality of the components (sources: {name: vector})"""
    names, S = list(sources), [np.asarray(v, dtype=float) for v in sources.values()]
    tot = sum(S)
    _, hs, d, _, _ = prep(tot, weight, hsize, design)
    fw = d.weight * hs
    W, K, prc = fw.sum(), len(S), prc / 100
    mu, P, I = (fw * tot).sum() / W, fgt0(tot, fw, pline, alpha), _agini(tot, fw)
    P1 = fgt0(tot, fw, pline, alpha - 1) if alpha else NA
    fz = dens(tot, fw, pline)
    sh, ip, ii, el, cons, csc = [], [], [], [], 0.0, 0.0
    g1 = gapn(tot, pline, alpha - 1) if alpha else None
    for x in S:
        mk = (fw * x).sum() / W
        if alpha == 0:
            e = _kreg(tot, x, fw, pline)
            cons -= fz * e * (1 - mu / (mk * K))
            t = fz * (mk - e) * prc
        else:
            cons += (fw * g1 * x / mk).sum() / W
            t = (fw * g1 * (mk - x) / pline).sum() / W * prc
        gk = _agini(x, fw, tot)
        csc += gk / K
        sh.append(mk / mu)
        ii.append(mk / mu * gk * prc)
        ip.append(t)
        el.append((t / P) / (ii[-1] / I) if P and ii[-1] else NA)
    if alpha == 0:
        tt, bs = fz * (mu - pline) * prc, cons * prc
    else:
        tt, bs = alpha * (P + P1 * (mu - pline) / pline) * prc, alpha * (P - P1 + mu / pline * cons / K) * prc
    th = (I - csc) * prc
    return Table(names + ["Within", "Between"], {"Income.share": sh + [NA, NA], "Impact.ineq": ii + [I * prc, th], "Impact.pov": ip + [tt, bs],
                                                 "Elasticity": el + [(tt / P) / prc if P else NA, (bs / P) / (th / I) if P and th else NA]},
                 "FGT elasticity components (sources)")


# ============================================================================================ progressivity and incidence
def iprog(x, ginc, index="kakwani", typ="tax", weight=None, hsize=None, group=None, design=None, level=95):
    """Progressivity of a tax or transfer x, ranked by the gross income ginc"""
    x, ginc = np.asarray(x, dtype=float), np.asarray(ginc, dtype=float)
    p = prep(x + 0 * ginc, weight, hsize, design, group)
    k, d = p[4], p[2]
    x, gi = x[k], ginc[k]
    if index == "kakwani":
        c1, c2 = (x, gi) if typ == "tax" else (gi, x)
    else:
        c1, c2 = gi, gi - x if typ == "tax" else gi + x
    o = np.argsort(gi, kind="stable")
    d2, c1, c2 = d.sub(o), c1[o], c2[o]

    def core(h):
        h2 = h[o]
        fw = h2 * d2.weight
        a, b = _gini_parts(c1, h2, fw)[0], _gini_parts(c2, h2, fw)[0]
        return fun_se(d2, np.column_stack([a, 2 * h2 * c1, b, 2 * h2 * c2]), lambda m: m[0] / m[1] - m[2] / m[3])
    return _grouped(p, core, "Kakwani" if index == "kakwani" else "Reynolds-Smolensky", level)


def cprog(x, rank, weight=None, hsize=None, typ="tax", appr="tr", n=100):
    fw = _arr(weight, len(x)) * _arr(hsize, len(x))
    p = np.linspace(0, 1, n + 1)
    if appr == "tr":
        a, b = (rank, x) if typ == "tax" else (x, rank)
    else:
        a, b = (rank - x if typ == "tax" else rank + x), rank
    v = lorenz_ord(a, fw, rank, "rel", p) - lorenz_ord(b, fw, rank, "rel", p)
    yl = {("tax", "tr"): "L_x(p) - C_t(p)", ("transfer", "tr"): "C_b(p) - L_x(p)", ("tax", "ir"): "C_{x-t}(p) - L_x(p)",
          ("transfer", "ir"): "C_{x+b}(p) - L_x(p)"}[(typ, appr)]
    return Curve(p, {"curve": v}, "Percentiles (p)", yl, "Progressivity curve")


def quant_groups(rank, fw, K):
    """quantile group 1..K of each record"""
    o = np.argsort(rank, kind="stable")
    out = np.empty(len(rank), dtype=int)
    out[o] = np.clip(np.ceil(np.cumsum(fw[o]) / fw.sum() * K), 1, K).astype(int)
    return out


def qlabels(K):
    return ["%s_%d" % ({4: "Quartile", 5: "Quintile", 10: "Decile"}.get(K, "Quant.group"), i) for i in range(1, K + 1)]


def bian(benefit, welfare, weight=None, hsize=None, partition=5, design=None, level=95):
    """Benefit incidence: shares of the quantile groups of welfare in the benefit"""
    b, wf = np.asarray(benefit, dtype=float), np.asarray(welfare, dtype=float)
    _, hs, d, _, k = prep(b + 0 * wf, weight, hsize, design)
    b, wf = b[k], wf[k]
    fw = hs * d.weight
    g = quant_groups(wf, fw, partition)
    M = [g == i for i in range(1, partition + 1)] + [np.ones(len(b), dtype=bool)]
    return _est_table(qlabels(partition) + ["Population"], [ratio_se(d, hs * b * m, hs * b) for m in M], d, level, "Benefit share",
                      {"Pop.share": [(fw * m).sum() / fw.sum() for m in M], "Mean.benefit": [(fw * b * m).sum() / (fw * m).sum() for m in M]})


def imbi(benefit, welfare, region, weight=None, hsize=None, partition=5, level=95):
    """Marginal benefit incidence (Lanjouw-Ravallion): regression of quantile means on regional means, weighted by population"""
    n = len(benefit)
    fw = _arr(weight, n) * _arr(hsize, n)
    reg = np.asarray(region).astype(str)
    rs = _groups(reg)
    Y, X, W = np.full((len(rs), partition), NA), np.zeros(len(rs)), np.zeros(len(rs))
    for i, r in enumerate(rs):
        k = reg == r
        f, b = fw[k], benefit[k]
        W[i], X[i] = f.sum(), (f * b).sum() / f.sum()
        g = quant_groups(welfare[k], f, partition)
        for q in range(1, partition + 1):
            m = g == q
            if m.any():
                Y[i, q - 1] = (f[m] * b[m]).sum() / f[m].sum()
    R = []
    for q in range(partition):
        k = np.isfinite(Y[:, q])
        x, y, w = X[k], Y[k, q], W[k]
        mx, my = (w * x).sum() / w.sum(), (w * y).sum() / w.sum()
        sxx = (w * (x - mx) ** 2).sum()
        if sxx <= 0 or len(x) < 3:
            R.append((NA, NA))
            continue
        bb = (w * (x - mx) * (y - my)).sum() / sxx
        e = y - my - bb * (x - mx)
        R.append((bb, math.sqrt((w * e ** 2).sum() / (len(x) - 2) / sxx)))
    t = qt(1 - (100 - level) / 200.0, max(len(rs) - 2, 1))
    return Table(qlabels(partition), {"Estimate": [r[0] for r in R], "STE": [r[1] for r in R], "LB": [r[0] - t * r[1] for r in R],
                                      "UB": [r[0] + t * r[1] for r in R]}, "Marginal benefit incidence")


def imean(x, weight=None, hsize=None, group=None, design=None, level=95):
    p = prep(x, weight, hsize, design, group)
    return _grouped(p, lambda h: ratio_se(p[2], h * p[0], h), "Mean", level)


def iprop(x, weight=None, hsize=None, design=None, level=95, values=None):
    """Population shares of the classes x"""
    x = np.asarray(x).astype(str)
    _, hs, d, _, _ = prep(np.zeros(len(x)), weight, hsize, design)
    vs = _groups(x) if values is None else values
    return _est_table(vs, [ratio_se(d, hs * (x == v), hs) for v in vs], d, level, "Proportion")


def quinsh(x, weight=None, hsize=None, partition=5, typ="share", design=None, level=95):
    """Income shares of the quantile groups (typ cum: cumulated)"""
    y, hs, d, _, _ = prep(x, weight, hsize, design)
    g = quant_groups(y, hs * d.weight, partition)
    R = [ratio_se(d, hs * y * ((g <= i) if typ == "cum" else (g == i)), hs * y) for i in range(1, partition + 1)]
    return _est_table(qlabels(partition), R, d, level, "Cumulative income share" if typ == "cum" else "Income share")


# ============================================================================================ multidimensional
def imdpov(dims, cutoffs, k=0.5, dweight=None, weight=None, hsize=None, group=None, design=None, level=95):
    """Alkire-Foster.  dims: {name: vector}.  The contributions of the dimensions to M0 are in extra['contrib'] (Table)."""
    names, X = list(dims), np.column_stack([np.asarray(v, dtype=float) for v in dims.values()])
    Dn = len(names)
    dw = np.ones(Dn) if dweight is None else np.asarray(dweight, dtype=float)
    _, hs0, d, g, kk = prep(X.sum(axis=1), weight, hsize, design, group)
    X, Z = X[kk], np.asarray(cutoffs, dtype=float)
    dep, gap = (X < Z).astype(float), np.maximum((Z - X) / Z, 0)
    wn = dw / dw.sum()
    c0, c1, c2 = dep @ wn, gap @ wn, gap ** 2 @ wn
    poor = (c0 * dw.sum() >= k - 1e-12).astype(float)

    def af(hs):
        return [ratio_se(d, hs * poor, hs), ratio_se(d, hs * c0 * poor, hs * poor)] + [ratio_se(d, hs * c * poor, hs) for c in (c0, c1, c2)]
    L = ["H (headcount)", "A (avg. deprivation share)", "M0 (adj. headcount)", "M1 (adj. gap)", "M2 (adj. severity)"]
    labs, R = [], []
    if g is not None:
        for s in _groups(g):
            labs += [s + ": " + x for x in L]
            R += af(hs0 * (g == s))
    labs += [("Population: " if g is not None else "") + x for x in L]
    R += af(hs0)
    t = _est_table(labs, R, d, level, "Alkire-Foster MDP")
    C = [ratio_se(d, hs0 * wn[j] * dep[:, j] * poor, hs0 * c0 * poor) for j in range(Dn)]
    t.extra["contrib"] = Table(names, {"Estimate": [100 * c[0] for c in C], "STE": [100 * c[1] for c in C]}, "Contribution to M0 (%)")
    return t


def imoda(dims, cutoffs, weight=None, hsize=None, design=None, level=95):
    """Multiple overlapping deprivations (MODA)"""
    names, X = list(dims), np.column_stack([np.asarray(v, dtype=float) for v in dims.values()])
    Dn = len(names)
    _, hs, d, _, k = prep(X.sum(axis=1), weight, hsize, design)
    dep = X[k] < np.asarray(cutoffs, dtype=float)
    n = dep.sum(axis=1)
    it = [("Deprived: " + names[j], dep[:, j]) for j in range(Dn)]
    it += [("Exactly %d dim(s)" % j, n == j) for j in range(Dn + 1)]
    it += [("At least %d dim(s)" % j, n >= j) for j in range(1, Dn + 1)]
    it += [("Union (>= 1 dim)", n >= 1), ("Intersection (all dims)", n >= Dn)]
    return _est_table([a for a, _ in it], [ratio_se(d, hs * i, hs) for _, i in it], d, level, "MODA overlapping deprivation")


def imdi(dims, lam=0.5, ishare=False, typ="rel", weight=None, hsize=None, group=None, design=None):
    """Multidimensional inequality index of Araar (2009)"""
    names, X = list(dims), [np.asarray(v, dtype=float) for v in dims.values()]
    tot, K = sum(X), len(X)
    _, hs, d, g, _ = prep(tot, weight, hsize, design, group)
    fw0 = hs * d.weight

    def one(x, fw, rank):
        c = _agini(x, fw, rank)
        return c * (fw * x).sum() / fw.sum() if typ == "abs" else c

    def core(fw):
        mt = (fw * tot).sum() / fw.sum()
        return [((fw * x).sum() / fw.sum() / mt if ishare else 1 / K) * (lam * one(x, fw, None) + (1 - lam) * one(x, fw, tot)) for x in X]
    gs = [] if g is None else _groups(g)
    C = core(fw0)
    t = Table(gs + ["Population"], {"Estimate": [sum(core(fw0 * (g == s))) for s in gs] + [sum(C)]}, "MDI")
    t.extra["contrib"] = Table(names, {"Estimate": [100 * c / sum(C) for c in C]}, "Contribution to the MDI (%)")
    return t


def ungroup(p, L, nobs=1000, adjust=True):
    """Individual incomes (mean 1) from cumulated population (p) and income (L) shares: lognormal + Shorrocks-Wan adjustment"""
    p, L = np.asarray(p, dtype=float), np.asarray(L, dtype=float)
    k = np.isfinite(p) & np.isfinite(L) & (p != 0) & (L > 0)
    o = np.argsort(p[k], kind="stable")
    p, L = p[k][o], L[k][o]
    p = p / 100 if p.max() > 1.5 else p
    L = L / 100 if L.max() > 1.5 else L
    L = L / L[-1]
    nc = len(p)
    per = np.arange(1, nobs + 1) * (1 / nobs)
    w = np.full(nobs, 1 / nobs)
    tm = np.diff(np.concatenate(([0.0], L))) / np.diff(np.concatenate(([0.0], p)))
    grp, g = np.empty(nobs, dtype=int), 0
    for i in range(nobs):
        if per[i] > p[g] and g < nc - 1:
            g += 1
        grp[i] = g
    y = np.exp(qnorm(per - 0.5 / nobs) * (qnorm(p[:-1]) - qnorm(L[:-1])).mean())
    y = y / ((w * y).sum() / w.sum())
    if adjust:
        gm = np.array([(w * y)[grp == i].sum() / w[grp == i].sum() for i in range(nc)])
        a = np.empty(nobs)
        b = y < gm[0]
        a[b] = tm[0] / gm[0] * y[b]
        for i in range(nc - 1):
            m = (y >= gm[i]) & (y < gm[i + 1])
            a[m] = tm[i] + (tm[i + 1] - tm[i]) / (gm[i + 1] - gm[i]) * (y[m] - gm[i])
        b = y >= gm[-1]
        a[b] = tm[-1] / gm[-1] * y[b]
        am = [(w * a)[grp == i].sum() / w[grp == i].sum() for i in range(nc)]
        ck = [0.0] + [0.5 * (a[grp == i - 1].max() + a[grp == i].min()) for i in range(1, nc)]
        y = np.empty(nobs)
        for i in range(nc):
            s = grp == i
            if tm[i] > am[i] and i < nc - 1:
                y[s] = ck[i + 1] - (ck[i + 1] - tm[i]) / (ck[i + 1] - am[i]) * (ck[i + 1] - a[s])
            else:
                y[s] = ck[i] + (tm[i] - ck[i]) / (am[i] - ck[i]) * (a[s] - ck[i])
        y = y / ((w * y).sum() / w.sum())
    return y, w / w.sum()

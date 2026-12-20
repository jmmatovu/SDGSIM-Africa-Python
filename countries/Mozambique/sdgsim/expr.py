"""Expression trees for the model equations and their compilation into a vectorised tape (numpy) that evaluates the
residuals and the exact sparse Jacobian.

Equations are written with operator overloading on Var/Expr objects (as JuMP expressions in the Julia version):
  Sum   = const + sum(coef_i * child_i)          (linear combinations stay flat)
  Mul   = a * b,  Div = a / b,  Pow = a ** e (constant e),  Exp = exp(a),  Log = log(a)
Numbers (Python floats) are constants; operations between numbers stay numbers.

Compilation (Tape): every equation is expanded into a tree (shared sub-expressions are duplicated), nodes are numbered
and grouped by height. Forward pass: values by height levels (vectorised per operation type). Reverse pass: the
adjoint of every node (derivative of its equation with respect to the node) by depth levels, adj(child) =
adj(parent) * local partial. Jacobian entries are the adjoints of the variable leaves (duplicates summed).
"""
import math

import numpy as np
import scipy.sparse as sp

SUM, MUL, DIV, POW, EXP, LOG, VAR = 0, 1, 2, 3, 4, 5, 6
_NUM = (int, float)


def isnum(x):
    return isinstance(x, _NUM)


class Expr:
    __slots__ = ()
    op = -1

    def __add__(self, o):
        return add(self, o)

    def __radd__(self, o):
        return add(o, self)

    def __sub__(self, o):
        return add(self, neg(o))

    def __rsub__(self, o):
        return add(o, neg(self))

    def __neg__(self):
        return neg(self)

    def __mul__(self, o):
        return mul(self, o)

    def __rmul__(self, o):
        return mul(o, self)

    def __truediv__(self, o):
        return div(self, o)

    def __rtruediv__(self, o):
        return div(o, self)

    def __pow__(self, e):
        return pw(self, e)


class Var(Expr):
    __slots__ = ("i",)
    op = VAR

    def __init__(self, i):
        self.i = i

    def __repr__(self):
        return "x[%d]" % self.i


class Sum(Expr):
    __slots__ = ("coefs", "terms", "const")
    op = SUM

    def __init__(self, coefs, terms, const=0.0):
        self.coefs = coefs
        self.terms = terms
        self.const = const


class Bin(Expr):
    __slots__ = ("a", "b", "op")

    def __init__(self, op, a, b):
        self.op = op
        self.a = a
        self.b = b


class Un(Expr):
    __slots__ = ("a", "e", "op")

    def __init__(self, op, a, e=0.0):
        self.op = op
        self.a = a
        self.e = e


def _as_sum(x):
    if isinstance(x, Sum):
        return x.coefs, x.terms, x.const
    return [1.0], [x], 0.0


def add(a, b):
    if isnum(a):
        if isnum(b):
            return a + b
        c, t, k = _as_sum(b)
        return Sum(list(c), list(t), k + a)
    if isnum(b):
        c, t, k = _as_sum(a)
        return Sum(list(c), list(t), k + b)
    c1, t1, k1 = _as_sum(a)
    c2, t2, k2 = _as_sum(b)
    return Sum(c1 + c2, t1 + t2, k1 + k2)


def neg(a):
    if isnum(a):
        return -a
    return scale(a, -1.0)


def scale(a, s):
    """s * a for a number s (JuMP keeps 0 * x as an expression)."""
    if isinstance(a, Sum):
        return Sum([s * c for c in a.coefs], list(a.terms), s * a.const)
    return Sum([s], [a], 0.0)


def mul(a, b):
    if isnum(a):
        if isnum(b):
            return a * b
        return b if a == 1 else scale(b, a)
    if isnum(b):
        return a if b == 1 else scale(a, b)
    return Bin(MUL, a, b)


def div(a, b):
    if isnum(b):
        if isnum(a):
            return a / b
        return scale(a, 1.0 / b)
    if isnum(a):
        return scale(Un(POW, b, -1.0), a)
    return Bin(DIV, a, b)


def pw(x, e):
    """Power with a constant exponent that keeps constants constant (pw of model.jl)."""
    if isnum(x):
        return x ** e
    if e == 1:
        return x
    if e == 0:
        return 1.0
    return Un(POW, x, float(e))


def xexp(x):
    return math.exp(x) if isnum(x) else Un(EXP, x)


def xlog(x):
    return math.log(x) if isnum(x) else Un(LOG, x)


def xsum(it):
    """Flat sum of terms (numbers and expressions); a number if there is no expression."""
    coefs, terms = [], []
    k = 0.0
    for x in it:
        if isnum(x):
            k += x
        elif isinstance(x, Sum):
            coefs.extend(x.coefs)
            terms.extend(x.terms)
            k += x.const
        else:
            coefs.append(1.0)
            terms.append(x)
    if not terms:
        return k
    return Sum(coefs, terms, k)


def xprod(it):
    r = 1.0
    for x in it:
        r = mul(r, x)
    return r


def evaluate(x, vals):
    """Value of an expression (recursive; for small checks)."""
    if isnum(x):
        return float(x)
    op = x.op
    if op == VAR:
        return vals[x.i]
    if op == SUM:
        return x.const + sum(c * evaluate(t, vals) for c, t in zip(x.coefs, x.terms))
    if op == MUL:
        return evaluate(x.a, vals) * evaluate(x.b, vals)
    if op == DIV:
        return evaluate(x.a, vals) / evaluate(x.b, vals)
    if op == POW:
        return evaluate(x.a, vals) ** x.e
    if op == EXP:
        return math.exp(evaluate(x.a, vals))
    if op == LOG:
        return math.log(evaluate(x.a, vals))
    raise ValueError(op)


class Tape:
    """Vectorised residual and Jacobian of a list of equations (expressions or numbers) in n variables."""

    def __init__(self, eqs, n):
        self.m = len(eqs)
        self.n = n
        op, kon, height, depth, eqof = [], [], [], [], []
        ep, ec, ecoef, epos = [], [], [], []          # edges: parent, child, coefficient, position
        roots = np.full(self.m, -1, dtype=np.int64)
        self.rconst = np.zeros(self.m)
        stack_limit = []

        def emit(x, d, e):
            # iterative post-order would be faster to write recursively; trees are shallow (< 100 levels)
            o = x.op
            i = len(op)
            op.append(o)
            depth.append(d)
            eqof.append(e)
            if o == VAR:
                kon.append(float(x.i))
                height.append(0)
                return i
            if o == SUM:
                kon.append(x.const)
                height.append(0)
                h = 0
                for c, t in zip(x.coefs, x.terms):
                    j = emit(t, d + 1, e)
                    ep.append(i); ec.append(j); ecoef.append(c); epos.append(0)
                    if height[j] + 1 > h:
                        h = height[j] + 1
                height[i] = h
                return i
            if o == MUL or o == DIV:
                kon.append(0.0)
                height.append(0)
                ja = emit(x.a, d + 1, e)
                jb = emit(x.b, d + 1, e)
                ep.append(i); ec.append(ja); ecoef.append(1.0); epos.append(0)
                ep.append(i); ec.append(jb); ecoef.append(1.0); epos.append(1)
                height[i] = max(height[ja], height[jb]) + 1
                return i
            kon.append(x.e)
            height.append(0)
            ja = emit(x.a, d + 1, e)
            ep.append(i); ec.append(ja); ecoef.append(1.0); epos.append(0)
            height[i] = height[ja] + 1
            return i

        for k, f in enumerate(eqs):
            if isnum(f):
                self.rconst[k] = f
                continue
            roots[k] = emit(f, 0, k)
        del stack_limit
        self.nn = len(op)
        op = np.array(op, dtype=np.int8)
        kon = np.array(kon, dtype=float)
        height = np.array(height, dtype=np.int64)
        depth = np.array(depth, dtype=np.int64)
        eqof = np.array(eqof, dtype=np.int64)
        ep = np.array(ep, dtype=np.int64)
        ec = np.array(ec, dtype=np.int64)
        ecoef = np.array(ecoef, dtype=float)
        epos = np.array(epos, dtype=np.int8)
        self.op, self.kon, self.roots = op, kon, roots
        self.ep, self.ec, self.ecoef, self.epos = ep, ec, ecoef, epos
        self.hasroot = roots >= 0
        # variable leaves
        leaf = np.nonzero(op == VAR)[0]
        self.leaf = leaf
        self.leafvar = kon[leaf].astype(np.int64)
        # forward plan by height
        self.fw = []
        H = int(height.max()) if self.nn else 0
        eop = op[ep] if len(ep) else np.zeros(0, dtype=np.int8)
        eh = height[ep] if len(ep) else np.zeros(0, dtype=np.int64)
        for h in range(1, H + 1):
            lv = []
            nodes = np.nonzero(height == h)[0]
            if len(nodes) == 0:
                continue
            ops_here = op[nodes]
            s = nodes[ops_here == SUM]
            if len(s):
                es = np.nonzero((eh == h) & (eop == SUM))[0]
                lv.append((SUM, s, ep[es], ec[es], ecoef[es]))
            for o in (MUL, DIV):
                nb = nodes[ops_here == o]
                if len(nb):
                    ea = np.nonzero((eh == h) & (eop == o) & (epos == 0))[0]
                    eb = np.nonzero((eh == h) & (eop == o) & (epos == 1))[0]
                    # edges are appended parent-ordered: sort by parent to align a and b
                    ea = ea[np.argsort(ep[ea], kind="stable")]
                    eb = eb[np.argsort(ep[eb], kind="stable")]
                    lv.append((o, ep[ea], ec[ea], ec[eb], None))
            for o in (POW, EXP, LOG):
                nu = nodes[ops_here == o]
                if len(nu):
                    eu = np.nonzero((eh == h) & (eop == o))[0]
                    eu = eu[np.argsort(ep[eu], kind="stable")]
                    lv.append((o, ep[eu], ec[eu], None, kon[ep[eu]]))
            self.fw.append(lv)
        # reverse plan by depth of the parent
        self.ed = depth[ep] if len(ep) else np.zeros(0, dtype=np.int64)
        D = int(self.ed.max()) + 1 if len(ep) else 0
        order = np.argsort(self.ed, kind="stable")
        self.rv = []
        if len(ep):
            bounds = np.searchsorted(self.ed[order], np.arange(D + 1))
            for d in range(D):
                idx = order[bounds[d]:bounds[d + 1]]
                if len(idx):
                    self.rv.append(idx)
        self.eop = eop
        # other child of binary edges (for partials)
        other = np.full(len(ep), -1, dtype=np.int64)
        for o in (MUL, DIV):
            ea = np.nonzero((eop == o) & (epos == 0))[0]
            eb = np.nonzero((eop == o) & (epos == 1))[0]
            ea = ea[np.argsort(ep[ea], kind="stable")]
            eb = eb[np.argsort(ep[eb], kind="stable")]
            other[ea] = ec[eb]
            other[eb] = ec[ea]
        self.other = other
        # Jacobian structure
        rows = eqof[leaf]
        cols = self.leafvar
        if len(leaf):
            key = rows * max(n, 1) + cols
            uk, inv = np.unique(key, return_inverse=True)
            self.jrow = (uk // max(n, 1)).astype(np.int64)
            self.jcol = (uk % max(n, 1)).astype(np.int64)
            self.jinv = inv
        else:
            self.jrow = self.jcol = self.jinv = np.zeros(0, dtype=np.int64)
        self.nnz = len(self.jrow)
        self.val = np.zeros(self.nn)

    def forward(self, x):
        v = self.val
        v[:] = 0.0
        if len(self.leaf):
            v[self.leaf] = x[self.leafvar]
        sumnodes = self.op == SUM
        v[sumnodes] = self.kon[sumnodes]
        with np.errstate(all="ignore"):
            for lv in self.fw:
                for o, a1, a2, a3, a4 in lv:
                    if o == SUM:
                        # a1: nodes, a2: edge parents, a3: edge children, a4: coefs
                        np.add.at(v, a2, a4 * v[a3])
                    elif o == MUL:
                        v[a1] = v[a2] * v[a3]
                    elif o == DIV:
                        v[a1] = v[a2] / v[a3]
                    elif o == POW:
                        v[a1] = np.power(v[a2], a4)
                    elif o == EXP:
                        v[a1] = np.exp(v[a2])
                    else:
                        v[a1] = np.log(v[a2])
        F = self.rconst.copy()
        F[self.hasroot] = v[self.roots[self.hasroot]]
        return F

    def residual(self, x):
        return self.forward(x)

    def jacobian(self, x, F=None):
        """Residual and Jacobian (CSR) at x."""
        F = self.forward(x)
        v = self.val
        ep, ec, eop = self.ep, self.ec, self.eop
        with np.errstate(all="ignore"):
            part = self.ecoef.copy()
            m = eop == MUL
            part[m] = v[self.other[m]]
            m0 = (eop == DIV) & (self.epos == 0)
            part[m0] = 1.0 / v[self.other[m0]]
            m1 = (eop == DIV) & (self.epos == 1)
            b = v[ec[m1]]
            part[m1] = -v[self.other[m1]] / (b * b)
            m = eop == POW
            e = self.kon[ep[m]]
            part[m] = e * np.power(v[ec[m]], e - 1.0)
            m = eop == EXP
            part[m] = v[ep[m]]
            m = eop == LOG
            part[m] = 1.0 / v[ec[m]]
            adj = np.zeros(self.nn)
            adj[self.roots[self.hasroot]] = 1.0
            for idx in self.rv:
                adj[ec[idx]] = adj[ep[idx]] * part[idx]
        data = np.bincount(self.jinv, weights=adj[self.leaf], minlength=self.nnz) if self.nnz else np.zeros(0)
        J = sp.csr_matrix((data, (self.jrow, self.jcol)), shape=(self.m, self.n))
        return F, J

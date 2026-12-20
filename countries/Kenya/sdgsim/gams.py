"""GAMS-like helpers: sparse parameters (missing = 0, assigning 0 deletes the record, EPS kept as a non-zero record),
ordered sets and a name space with attribute access (port of src/gams.jl)."""

EPS = 5e-324          # GAMS EPS: zero in arithmetic, non-zero in $-conditions (Julia nextfloat(0.0))


def _key(k):
    if isinstance(k, tuple):
        return k
    return (k,)


class Par:
    """Sparse GAMS parameter: dict tuple-key -> float."""
    __slots__ = ("d",)

    def __init__(self, d=None):
        self.d = {} if d is None else d

    def __getitem__(self, k):
        return self.d.get(_key(k), 0.0)

    def __setitem__(self, k, v):
        k = _key(k)
        if v == 0:
            self.d.pop(k, None)
        else:
            self.d[k] = float(v)

    def has(self, *k):
        return k in self.d

    def __contains__(self, k):
        return _key(k) in self.d

    def __len__(self):
        return len(self.d)

    def isempty(self):
        return not self.d

    def keys(self):
        return self.d.keys()

    def items(self):
        return self.d.items()

    def copy(self):
        return Par(dict(self.d))

    def __iter__(self):
        return iter(self.d.items())

    def __repr__(self):
        return "Par(%d records)" % len(self.d)


def total(p):
    return sum(p.d.values()) if p.d else 0.0


def recs(p, *pat):
    """records whose key matches the pattern (None = wildcard): list of (key, value)"""
    out = []
    for k, v in p.d.items():
        ok = True
        for i, x in enumerate(pat):
            if x is None:
                continue
            if k[i] != x:
                ok = False
                break
        if ok:
            out.append((k, v))
    return out


def clear(p, *pat):
    for k, _ in recs(p, *pat):
        del p.d[k]
    return p


class GSet:
    """Ordered GAMS set (one-dimensional)."""
    __slots__ = ("els", "mem")

    def __init__(self, v=()):
        u = []
        s = set()
        for x in v:
            x = str(x)
            if x not in s:
                s.add(x)
                u.append(x)
        self.els = u
        self.mem = s

    def __contains__(self, x):
        return x in self.mem

    def __iter__(self):
        return iter(self.els)

    def __len__(self):
        return len(self.els)

    def __getitem__(self, i):
        return self.els[i]

    def isempty(self):
        return not self.els

    def first(self):
        return self.els[0]

    def last(self):
        return self.els[-1]

    def collect(self):
        return list(self.els)

    def __repr__(self):
        return "GSet(" + ",".join(self.els) + ")"


def sub(parent, f):
    """set from a predicate over a parent set (keeps parent order)"""
    return GSet([x for x in parent if f(x)])


def ord_(s, x):
    try:
        return s.els.index(x) + 1
    except ValueError:
        return 0


def union_set(a, b):
    return GSet(list(a.els) + [x for x in b if x not in a])


def minus(a, b):
    return GSet([x for x in a if x not in b])


def inter(a, b):
    return GSet([x for x in a if x in b])


class NS:
    """Name space with attribute access: N.x (creates an empty Par on first access of an unknown name)."""

    def __getattr__(self, s):
        if s.startswith("__"):
            raise AttributeError(s)
        p = Par()
        self.__dict__[s] = p
        return p

    def has(self, s):
        return s in self.__dict__

    def names(self):
        return list(self.__dict__.keys())


def ssum(f, it):
    s = 0.0
    for x in it:
        s += f(x)
    return s


def sprod(f, it):
    s = 1.0
    for x in it:
        s *= f(x)
    return s


def smax(f, it, d=float("-inf")):
    s = d
    for x in it:
        s = max(s, f(x))
    return s

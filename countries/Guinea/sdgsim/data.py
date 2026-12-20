"""Reading the SDGSIM Studio input workbooks (equivalent of gdxxrw + $LOADDC in data1.gms); port of src/data.jl.
Layout: sheet Index lists every symbol (A type, B name, C range, D rdim, E cdim); one-dimensional sets are columns of
sheet Sets (elements from row 6), other symbols have their own sheet."""
import os
import re

import openpyxl
import pandas as pd

from .gams import EPS, GSet, Par

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(PKG_DIR, ".."))
_ROOT_DIR = [os.environ.get("SDGSIM_ROOT", "") or ROOT]


def set_root(p):
    _ROOT_DIR[0] = os.path.normpath(os.path.abspath(p))


def root_dir():
    return _ROOT_DIR[0]


class SDGData:
    """Input data of a country: sets (1-dim ordered), multi-dim sets (tuples) and parameters (sparse)."""

    def __init__(self, country, iso, dir, sets, msets, pars, order, uel):
        self.country = country
        self.iso = iso
        self.dir = dir
        self.sets = sets
        self.msets = msets
        self.pars = pars
        self.order = order
        self.uel = uel


def single_country_dir():
    """Folder of the single country, or None in the multi-country layout."""
    e = os.environ.get("SDGSIM_COUNTRY_DIR", "").strip().strip('"').rstrip("\\/")
    if e:
        return os.path.normpath(os.path.abspath(e))
    if os.path.isdir(os.path.join(root_dir(), "datasets")):
        return os.path.normpath(root_dir()).rstrip("\\/")
    return None


def country_dir(c=""):
    """Country base folder. Multi-country layout: ROOT/countries/<c>. Single-country mode: SDGSIM_COUNTRY_DIR or the
    parent folder of the package if it contains datasets/."""
    sc = single_country_dir()
    if sc is not None:
        if not (c == "" or c == os.path.basename(sc)):
            raise ValueError("single-country mode (%s): unknown country %s" % (os.path.basename(sc), c))
        return sc
    if c == "":
        raise ValueError("country name required")
    return os.path.join(root_dir(), "countries", c)


countrydir = country_dir


def datadir(c):
    return os.path.join(country_dir(c), "datasets")


def workbook_paths(c):
    d = datadir(c)
    if not os.path.isdir(d):
        raise FileNotFoundError("no datasets folder for country %s (%s)" % (c, d))
    fs = sorted(os.listdir(d))
    g = next((f for f in fs if f.lower().endswith("-general-data.xlsx") and not f.startswith("~")), None)
    s = next((f for f in fs if f.lower().endswith("-sdg-data.xlsx") and not f.startswith("~")), None)
    if g is None:
        raise FileNotFoundError("no <iso>-general-data.xlsx in %s" % d)
    iso = g.split("-")[0].lower()
    return dict(general=os.path.join(d, g), sdg=None if s is None else os.path.join(d, s), iso=iso)


# ---------------------------------------------------------------- cell helpers
def _lab(x):
    if x is None:
        return ""
    if isinstance(x, bool):
        return str(x).lower()
    if isinstance(x, float):
        return str(int(x)) if x.is_integer() else repr(x)
    if isinstance(x, int):
        return str(x)
    return str(x).strip().lower()


def _val(x):
    if x is None:
        return None
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return float(x)
    s = str(x).strip().lower()
    if s == "":
        return None
    if s == "eps":
        return EPS
    if s in ("inf", "+inf"):
        return float("inf")
    if s == "-inf":
        return float("-inf")
    if s in ("na", "undf"):
        return None
    try:
        return float(s)
    except ValueError:
        raise ValueError("non-numeric cell value '%s'" % x)


class _Sheet:
    """Cells of a sheet with Excel row/column numbering (1-based)."""

    def __init__(self, ws):
        self.rows = {}
        self.nrow = 0
        self.ncol = 0
        for row in ws.iter_rows():
            for cell in row:
                v = cell.value
                if v is None:
                    continue
                self.rows.setdefault(cell.row, {})[cell.column] = v
                self.nrow = max(self.nrow, cell.row)
                self.ncol = max(self.ncol, cell.column)

    def cell(self, r, c):
        return self.rows.get(r, {}).get(c)


def _parse_range(rng):
    sh, cells = rng.split("!")
    m = re.match(r"^([A-Z]+)(\d+)", cells.upper())
    col = 0
    for ch in m.group(1):
        col = col * 26 + (ord(ch) - ord("A") + 1)
    return sh.strip("'"), int(m.group(2)), col


def read_workbook(path, sets, msets, pars, order, uel):
    """Read one workbook into sets/msets/pars (adds to existing dicts)."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    cache = {}

    def getm(sh):
        if sh not in cache:
            cache[sh] = _Sheet(wb[sh])
        return cache[sh]
    uelset = set(uel)

    def adduel(x):
        if x != "" and x not in uelset:
            uel.append(x)
            uelset.add(x)
    ix = getm("Index")
    for r in range(2, ix.nrow + 1):
        typ = _lab(ix.cell(r, 1))
        if typ not in ("set", "par"):
            continue
        name = _lab(ix.cell(r, 2))
        rng = str(ix.cell(r, 3))
        rdim = int(_val(ix.cell(r, 4)) or 0.0)
        cdim = int(_val(ix.cell(r, 5)) or 0.0)
        sh, r0, c0 = _parse_range(rng)
        M = getm(sh)
        order.append(name)
        if typ == "set":
            if rdim + cdim == 1:
                els = []
                for i in range(r0, M.nrow + 1):
                    x = _lab(M.cell(i, c0))
                    if x == "":
                        continue
                    els.append(x)
                    adduel(x)
                sets[name] = GSet(els)
            else:
                tup = set()
                for i in range(r0, M.nrow + 1):
                    k = tuple(_lab(M.cell(i, c0 + j)) for j in range(rdim))
                    if any(x == "" for x in k):
                        continue
                    for x in k:
                        adduel(x)
                    tup.add(k)
                msets[name] = tup
        else:
            p = Par()
            if rdim == 0 and cdim == 0:
                v = _val(M.cell(r0, c0))
                if v is not None:
                    p.d[()] = v
            elif cdim == 0:
                for i in range(r0, M.nrow + 1):
                    k = tuple(_lab(M.cell(i, c0 + j)) for j in range(rdim))
                    if any(x == "" for x in k):
                        continue
                    v = _val(M.cell(i, c0 + rdim))
                    if v is None or v == 0:
                        continue
                    for x in k:
                        adduel(x)
                    p.d[k] = v
            else:   # cdim == 1: header row r0 (column labels from column c0+rdim), data rows from r0+1
                hdr = []
                for j in range(c0 + rdim, M.ncol + 1):
                    h = _lab(M.cell(r0, j))
                    if h == "":
                        continue
                    hdr.append((j, h))
                    adduel(h)
                for i in range(r0 + 1, M.nrow + 1):
                    k = tuple(_lab(M.cell(i, c0 + j)) for j in range(rdim))
                    if any(x == "" for x in k):
                        continue
                    for x in k:
                        adduel(x)
                    for j, h in hdr:
                        v = _val(M.cell(i, j))
                        if v is None or v == 0:
                            continue
                        p.d[k + (h,)] = v
            pars[name] = p
    wb.close()


_DCACHE = {}


def load_data(c):
    """Reads the two input workbooks of country c (all symbols of the Index sheets). Labels are lower case.
    Cached per session (keyed by the paths and modification times of the workbooks); treat the result as read-only."""
    p = workbook_paths(c)
    key = tuple((f, os.path.getmtime(f)) for f in (p["general"], p["sdg"]) if f is not None)
    if _DCACHE.get(c, (None,))[0] == key:
        return _DCACHE[c][1]
    D = _load_data(c, p)
    _DCACHE[c] = (key, D)
    return D


def _load_data(c, p):
    sets, msets, pars, order, uel = {}, {}, {}, [], []
    read_workbook(p["general"], sets, msets, pars, order, uel)
    if p["sdg"] is not None:
        read_workbook(p["sdg"], sets, msets, pars, order, uel)
    return SDGData(c, p["iso"], country_dir(c), sets, msets, pars, order, uel)


def getset(D, n):
    return D.sets.get(n, GSet())


def getmset(D, n):
    return D.msets.get(n, set())


def getpar(D, n):
    return D.pars[n].copy() if n in D.pars else Par()


def sam(c):
    """SAM of the country as a long DataFrame (row, col, value in US$ million)."""
    D = load_data(c)
    S = D.pars["sam"]
    items = sorted(S.d.items(), key=lambda x: x[0])
    return pd.DataFrame({"row": [k[0] for k, _ in items], "col": [k[1] for k, _ in items], "value": [v for _, v in items]})

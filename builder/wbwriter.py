"""Excel input-workbook writer in the SDGSIM Studio layout (Contents, Index, Sources, Sets, one sheet per symbol).
Copied from the Sierra Leone builder (build_sln_workbooks.WB); values that are assumptions are written in RED."""
import os
from collections import OrderedDict
import openpyxl
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

RED = Font(color="FFC00000", bold=False)
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    LOG.append(s)
    print(s, flush=True)


class Sym:
    def __init__(self, name, typ, dims, desc="", src="", assumed=False):
        self.name, self.typ, self.dims, self.desc, self.src = name, typ, dims, desc, src
        self.assumed = assumed
        self.recs = OrderedDict()
        self.red = set()

    def add(self, key, v=None, red=False):
        if not isinstance(key, tuple):
            key = (key,)
        self.recs[key] = v
        if red:
            self.red.add(key)


class WB:
    def __init__(self, title, country=""):
        self.title = title
        self.country = country
        self.syms = OrderedDict()

    def sym(self, name, typ, dims, desc, src, assumed=False):
        s = Sym(name, typ, dims, desc, src, assumed)
        self.syms[name] = s
        return s

    def write(self, path):
        wb = openpyxl.Workbook()
        con = wb.active
        con.title = "Contents"
        ix = wb.create_sheet("Index")
        so = wb.create_sheet("Sources")
        st = wb.create_sheet("Sets")
        ix.append(["", "", "", "rdim", "cdim", "values"])
        st["A1"] = "One-dimensional sets (one per column, elements from row 6)"
        st["A2"], st["A3"], st["A4"] = "set", "description", "domain"
        col = 1
        con["B1"] = "SDGSIM input data - %s (%s)" % (self.country, os.path.basename(path))
        con["B1"].font = Font(size=15, bold=True, color="FF1F3864")
        con["B2"] = ("Edit the data sheets, save, then use SDGSIM Studio > Data > Compile Excel data.  Values in RED are "
                     "ASSUMPTIONS / placeholders (template or illustrative values) to be replaced with country data.")
        con["B2"].font = Font(italic=True, color="FFC00000")
        con.append([])
        con.append(["", "#", "Symbol", "Type", "Dim", "Description", "Records", "Source / status", "Sheet"])
        for c in con[4]:
            c.font = Font(bold=True, color="FFFFFFFF")
            c.fill = PatternFill("solid", fgColor="FF1F3864")
        so.append(["Symbol", "Description", "Source", "Status"])
        for c in so[1]:
            c.font = Font(bold=True, color="FFFFFFFF")
            c.fill = PatternFill("solid", fgColor="FF1F3864")
        used = {"Contents", "Index", "Sources", "Sets"}
        for i, (nm, s) in enumerate(self.syms.items(), 1):
            d = len(s.dims)
            status = "ASSUMPTION - replace" if s.assumed else ("partly assumed (red cells)" if s.red else "data")
            if s.typ == "set" and d == 1:
                col += 1
                L = get_column_letter(col)
                st.cell(2, col, nm).font = Font(bold=True)
                st.cell(3, col, s.desc)
                st.cell(4, col, ",".join(s.dims))
                for j, k in enumerate(s.recs, 6):
                    c = st.cell(j, col, str(k[0]))
                    c.number_format = "@"
                    if s.assumed or k in s.red:
                        c.font = RED
                ix.append(["set", nm, "Sets!%s6:%s%d" % (L, L, 6 + len(s.recs) + 100), 1, 0, "NoData"])
                sheet = "Sets!" + L
            else:
                sh = nm[:31]
                while sh in used:
                    sh = sh[:29] + "_" + str(len(used))
                used.add(sh)
                ws = wb.create_sheet(sh)
                ws["A1"] = "%s(%s)" % (nm, ",".join(s.dims)) if d else nm
                ws["A1"].font = Font(bold=True, size=13, color="FF1F3864")
                ws["A2"] = s.desc
                ws["A3"] = "Source: " + s.src + ("   (RED = assumption / placeholder)" if (s.assumed or s.red) else "")
                ws["A3"].font = Font(size=8, color="FFC00000" if (s.assumed or s.red) else "FF595959")
                if s.typ == "set":
                    for j in range(d):
                        ws.cell(5, j + 1, s.dims[j]).font = Font(bold=True)
                    for r, k in enumerate(s.recs, 6):
                        for j in range(d):
                            c = ws.cell(r, j + 1, str(k[j]))
                            c.number_format = "@"
                            if s.assumed or k in s.red:
                                c.font = RED
                    ix.append(["set", nm, "%s!A6" % sh, d, 0, "NoData"])
                elif d == 0:
                    v = s.recs.get((), None)
                    c = ws.cell(5, 1, v)
                    if s.assumed:
                        c.font = RED
                    ix.append(["par", nm, "%s!A5" % sh, 0, 0])
                elif d == 1:
                    ws.cell(4, 1, s.dims[0]).font = Font(bold=True)
                    ws.cell(4, 2, "value").font = Font(bold=True)
                    for r, (k, v) in enumerate(s.recs.items(), 5):
                        c0 = ws.cell(r, 1, str(k[0]))
                        c0.number_format = "@"
                        c = ws.cell(r, 2, v)
                        if s.assumed or k in s.red:
                            c.font = RED
                    ix.append(["par", nm, "%s!A5" % sh, 1, 0])
                else:
                    rows, cols = OrderedDict(), OrderedDict()
                    for k in s.recs:
                        rows.setdefault(k[:-1], len(rows))
                        cols.setdefault(k[-1], len(cols))
                    if d == 2 and s.dims[0] == s.dims[1]:
                        # square matrix (e.g. the SAM): same accounts, same order in rows and columns
                        order = [r[0] for r in rows] + [c for c in cols if (c,) not in rows]
                        rows = OrderedDict(((a,), i) for i, a in enumerate(order))
                        cols = OrderedDict((a, i) for i, a in enumerate(order))
                    for j in range(d - 1):
                        ws.cell(5, j + 1, s.dims[j]).font = Font(bold=True)
                    for cl, ci in cols.items():
                        c = ws.cell(5, d + ci, str(cl))
                        c.number_format = "@"
                        c.font = Font(bold=True)
                    for rk, ri in rows.items():
                        for j in range(d - 1):
                            c = ws.cell(6 + ri, j + 1, str(rk[j]))
                            c.number_format = "@"
                    for k, v in s.recs.items():
                        c = ws.cell(6 + rows[k[:-1]], d + cols[k[-1]], v)
                        if s.assumed or k in s.red:
                            c.font = RED
                    ix.append(["par", nm, "%s!A5" % sh, d - 1, 1])
                sheet = sh
            con.append(["", i, nm, s.typ, d, s.desc, len(s.recs), status, sheet])
            if s.assumed or s.red:
                con.cell(con.max_row, 8).font = RED
            so.append([nm, s.desc, s.src, status])
            if s.assumed or s.red:
                so.cell(so.max_row, 4).font = RED
        for ws, widths in ((con, [2, 5, 18, 8, 5, 60, 9, 26, 14]), (so, [18, 60, 70, 26])):
            for j, w in enumerate(widths, 1):
                ws.column_dimensions[get_column_letter(j)].width = w
        ix.column_dimensions["C"].width = 22
        wb.save(path)
        log("written %s (%d symbols)" % (path, len(self.syms)))



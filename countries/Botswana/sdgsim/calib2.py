"""mod.gms: automated set definitions and parameter calibration (sections "SAM corrections and automated set
definitions" and "Parameter definitions"). Statement order follows mod.gms (translation of the GAMS code; the Julia
port calib2.jl was used as a translation aid)."""
from .calib import DataError, UnsupportedFeature, scol, setsam, settotals, srow
from .gams import EPS, GSet, Par, clear, inter, minus, ord_, recs, smax, ssum, sub, union_set


def _min_tmin(C):
    return C.t.first()


def calibrate_params(C):
    S = C.S

    def sam(i, j):
        return S.d.get((i, j), 0.0)
    a, c, f, ins, h = C.a, C.c, C.f, C.ins, C.h
    insgov, insrow, flab, fcap, fcapgov = C.insgov, C.insrow, C.flab, C.fcap, C.fcapgov
    capins, inv, dstk, tax = C.capins, C.inv, C.dstk, C.tax
    taximp, taxexp, taxcom, taxact = C.taximp, C.taxexp, C.taxcom, C.taxact
    tacd, tace, tacm = C.tacd, C.tace, C.tacm
    acnt = S.acc
    hh = C.h
    C.hh = hh

    # ---------------- time sets (data1.gms)
    t1, t2 = C.t1, C.t2
    t = t2
    C.t = t
    tmin = t.first()
    tnotmin = GSet(t.els[1:])
    C.tmin = tmin
    C.tnotmin = tnotmin
    C.tmin2 = t[1] if len(t) >= 2 else ""
    C.tmin3 = t[2] if len(t) >= 3 else ""
    prev = {t[i]: t[i - 1] for i in range(1, len(t))}
    C.prev = prev
    ordt1 = {x: i + 1 for i, x in enumerate(t1)}
    C.ordt1 = ordt1
    C.tsolnb = ordt1[t.last()] - ordt1[tmin]
    if C.tminrep.isempty():
        C.tminrep = GSet([tmin])
    if C.tmaxrep.isempty():
        C.tmaxrep = GSet([t.last()])

    # ---------------- SAM correction for exportables with negligible domestic sales
    for cc in c:
        x = sum(sam(aa, cc) for aa in a) - (sum(sam(cc, r) for r in insrow) - sum(sam(tx, cc) for tx in taxexp) -
                                            sum(sam(tx, cc) for tx in tace))
        if abs(x) < 1e-6 and any(sam(cc, r) != 0 for r in insrow):
            for r in insrow:
                setsam(S, cc, r, sum(sam(aa, cc) for aa in a) + sum(sam(tx, cc) for tx in taxexp) + sum(sam(tx, cc) for tx in tace))
    for x in acnt:
        setsam(S, x, x, 0.0)
    settotals(S)

    def ROW(x):
        return srow(S, x)

    def COL(x):
        return scol(S, x)

    # ---------------- institution and account sets
    C.insd = minus(ins, insrow)
    insdng = GSet(list(h))
    C.insdng = insdng
    insng = GSet(list(h) + list(insrow))
    C.insng = insng
    insnh = sub(ins, lambda x: x in insgov or x in insrow)
    C.insnh = insnh
    C.insdnh = sub(ins, lambda x: x in insgov)
    C.hurb = sub(h, lambda x: not C.hrur.isempty() and x not in C.hrur)
    taxdir = sub(tax, lambda tx: any(sam(tx, ff) != 0 for ff in f) or any(sam(tx, i) != 0 for i in ins))
    C.taxdir = taxdir
    capinsdng = sub(capins, lambda ci: any(sam(ci, i) != 0 for i in insdng))
    C.capinsdng = capinsdng
    capgov = sub(capins, lambda ci: any(sam(ci, i) != 0 for i in insgov))
    caprow = sub(capins, lambda ci: any(sam(ci, i) != 0 for i in insrow))
    C.capgov = capgov
    C.caprow = caprow
    C.mcapins = {(ci, i) for ci in capins for i in ins if sam(ci, i) != 0}
    mfcapinv = C.mfcapinv
    invprv = sub(inv, lambda iv: (any(sam(iv, ci) != 0 for ci in capinsdng) or any(sam(iv, ci) != 0 for ci in caprow)) and
                 not any((fg, iv) in mfcapinv for fg in fcapgov))
    C.invprv = invprv
    mactinv = C.mactinv
    for aa in a:
        for iv in invprv:
            if any((ff, iv) in mfcapinv and sam(ff, aa) != 0 for ff in f):
                mactinv.add((aa, iv))
    C.invgov = sub(inv, lambda iv: any(sam(iv, ci) != 0 for ci in capgov) and iv not in invprv)
    C.fcapngo = sub(fcap, lambda ff: ff not in fcapgov and not any(sam(ff, x) != 0 for x in acnt))
    if not C.fcapngo.isempty():
        raise UnsupportedFeature("NGO capital (fcapngo) is not ported")

    # factor sets
    fexog = sub(f, lambda ff: not (ff in flab or ff in fcap or any((fp, ff) in C.mfacnest for fp in f)))
    if C.sdgmodel:
        fexog = minus(fexog, flab)
    C.fexog = fexog
    C.fcapprv = minus(fcap, fcapgov)
    mx = smax(lambda fp: sum(sam(fp, aa) for aa in a), minus(fcap, fcapgov))
    fcapprv1 = sub(fcap, lambda ff: ff not in fcapgov and sum(sam(ff, aa) for aa in a) >= mx)
    C.fcapprv1 = fcapprv1
    mfcapgova = {(fg, aa) for fg in fcapgov for aa in a if any((fg, iv) in mfcapinv and (aa, iv) in mactinv for iv in inv)}
    C.mfcapgova = mfcapgova
    fvafn = sub(f, lambda ff: sum(sam(ff, aa) for aa in a) != 0 and ff not in fcapgov)
    C.fvafn = fvafn
    C.fvafncap = inter(fcap, fvafn)
    C.fvanotvafn = sub(f, lambda ff: sum(sam(ff, aa) for aa in a) != 0 and ff not in fvafn)
    mfcapgovc = {(fg, cc) for fg in fcapgov for cc in c if any((fg, aa) in mfcapgova and sam(aa, cc) != 0 for aa in a)}
    C.mfcapgovc = mfcapgovc
    fcapgovinf2 = C.fcapgovinf2
    C.fcapgovser = sub(fcapgov, lambda fg: fg not in fcapgovinf2)
    if not C.fcapgovser.isempty():
        raise UnsupportedFeature("government service capital outside fcapgovinf2 (DKGOVDEF1/2) is not ported")
    C.cinf = GSet([])
    C.cinf2 = sub(c, lambda cc: any((fg, cc) in mfcapgovc for fg in fcapgovinf2))

    # factor nest
    mfa2 = set()
    for ff in f:
        for fp in f:
            for aa in a:
                if sam(ff, aa) != 0 and (ff, fp) in C.mfacnest:
                    mfa2.add((ff, fp, aa))
    for _ in range(2):
        new = set()
        for ff in f:
            for fp in f:
                for aa in a:
                    if any((fpp, ff, aa) in mfa2 for fpp in f) and (ff, fp) in C.mfacnest:
                        new.add((ff, fp, aa))
        mfa2 |= new
    C.mfa2 = mfa2
    fagg = sub(f, lambda ff: any(k[1] == ff for k in mfa2))
    C.fagg = fagg
    mfagg = set()
    for ff in f:
        for fp in f:
            for aa in a:
                if (ff, fp, aa) in mfa2 or any((fg, fp, aa) in mfa2 and (ff, fg, aa) in mfa2 for fg in fagg):
                    mfagg.add((ff, fp, aa))
    C.mfagg = mfagg
    C.fdis = sub(f, lambda ff: sum(sam(ff, aa) for aa in a) != 0 and ff not in fcapgov)
    mfa = set()
    for ff in f:
        for aa in a:
            if sam(ff, aa) != 0 and not any((ff, fp, aa) in mfa2 for fp in f) and ff not in fcapgov:
                mfa.add((ff, aa))
    for ff in f:
        for aa in a:
            if (ff, aa) not in mfa and any((fp, ff, aa) in mfa2 for fp in f) and not any((ff, fp, aa) in mfa2 for fp in f):
                mfa.add((ff, aa))
    C.mfa = mfa
    C.faggtop = sub(f, lambda ff: any((ff, aa) in mfa for aa in a))

    # commodity sets
    cd = sub(c, lambda cc: sum(sam(aa, cc) for aa in a) - (sum(sam(cc, r) for r in insrow) - sum(sam(tx, cc) for tx in taxexp) -
                                                           sum(sam(tx, cc) for tx in tace)) > 1e-6)
    C.cd = cd
    ce = sub(c, lambda cc: any(sam(cc, r) != 0 for r in insrow) or cc in C.cencet)
    C.ce = ce
    C.cecet = sub(ce, lambda cc: cc not in C.cencet)
    C.cecet0 = C.cecet
    cm = sub(c, lambda cc: any(sam(r, cc) != 0 for r in insrow))
    C.cm = cm
    C.cmarm = cm
    C.ct = sub(c, lambda cc: any(sam(cc, x) != 0 for x in tacd) or any(sam(cc, x) != 0 for x in tace) or
               any(sam(cc, x) != 0 for x in tacm))

    # SDG sets
    mchdc = C.mchdc
    for cc in c:
        if any((cc, cp) in mchdc for cp in c):
            mchdc.add((cc, cc))
    sdgscen = C.sdgscen
    sdg = C.sdg
    C.sdgstd = sub(sdg, lambda s: len(recs(sdgscen, s, None, None)) > 0)
    msdgstd = {(s, cc) for s in sdg for cc in c if len(recs(sdgscen, s, None, cc)) > 0}
    C.msdgstd = msdgstd
    for cc in c:
        if not (any((cc, cp) in mchdc for cp in c) or any((cp, cc) in mchdc for cp in c)) and \
                (cc in C.cedu or any((s, cc) in msdgstd for s in sdg)):
            mchdc.add((cc, cc))
    C.csdg = sub(c, lambda cc: any((s, cc) in msdgstd for s in sdg))
    C.chd = GSet([k[0] for k in sorted(mchdc, key=lambda k: (ord_(c, k[0]), ord_(c, k[1])))])
    C.sdgsing = GSet([])
    C.msdgdual = set()
    C.cedunp1 = minus(C.cedu, C.cedup1)
    behav = GSet(["neting1", "prom", "grdcont", "grdexit", "rep", "dropout"])
    C.behav = behav
    C.behavlog = GSet(["prom", "grdcont", "neting1"])
    mbehavres = {("rep", "prom"), ("dropout", "prom"), ("grdexit", "grdcont")}
    C.mbehavres = mbehavres
    behavres = sub(behav, lambda b: any((b, bp) in mbehavres for bp in behav))
    C.behavres = behavres
    C.mbehavres2 = {(b, bp) for b in behavres for bp in behavres
                    if any((b, l) in mbehavres and (bp, l) in mbehavres for l in C.behavlog)}
    C.insngovagg = GSet(["ngovagg"])
    C.insgovagg = GSet(["govagg"])
    ceduord = {x: i + 1 for i, x in enumerate(C.cedu)}
    C.cedumax = GSet() if C.cedu.isempty() else GSet([C.cedu.last()])
    C.grdcont010 = Par()
    C.demot010 = Par()
    for x in C.cedu:
        for y in C.cedu:
            if ceduord[x] - ceduord[y] == 1:
                C.grdcont010[x, y] = 1
            if ceduord[y] - ceduord[x] == 1:
                C.demot010[x, y] = 1

    # education grade structure (data2.gms)
    grd = C.grd
    ordgrd = {x: i + 1 for i, x in enumerate(grd)}
    C.ordgrd = ordgrd
    mcedugrd = {(cc, g) for cc in C.cedu for g in grd if ordgrd[g] <= C.yrcyc[cc]}
    C.mcedugrd = mcedugrd
    C.mcedugrdmax = {(cc, g) for (cc, g) in mcedugrd if ordgrd[g] == max(ordgrd[gp] for (x, gp) in mcedugrd if x == cc)}
    C.mcedugrdmin = {(cc, g) for (cc, g) in mcedugrd if ordgrd[g] == min(ordgrd[gp] for (x, gp) in mcedugrd if x == cc)}
    C.mgrdgrd2 = {(g, gp) for g in grd for gp in grd if any((cc, g) in mcedugrd for cc in C.cedu) and ordgrd[g] - ordgrd[gp] == 1}
    C.total = GSet(["total"])
    shredu0 = C.shredu0
    C.mbehavresc = {(b, cc) for b in behavres for cc in c if shredu0[b, cc, tmin] != 0}

    # ---------------- rule-item sets (data1.gms)
    C.acngovpay = GSet(["trngovrow", "trfacrow", "nffngov", "fdiz", "trrowngov", "dkngov", "dstkngov"])
    C.acngovpayscal = GSet(["trngovrow", "trfacrow", "nffngov", "fdiz", "trrowngov", "dstkngov"])
    acgovspnd = GSet(["trngovgov", "trrowgov", "qgz", "dkgovz", "ktrngovgov", "subcomz"])
    C.acgovspndscal = GSet(["trngovgov", "trrowgov", "ktrngovgov", "subcomz"])
    C.acgovrec = union_set(GSet(["trgovngov", "trgovrow", "ndfgov", "nffgov", "tax-dom"]), tax)
    C.acgovrecscal = union_set(GSet(["trgovngov"]), tax)
    C.taxind = sub(tax, lambda tx: tx in taxexp or tx in taximp or tx in taxact or tx in taxcom)
    macgovdem = set()
    for cc in c:
        if any(sam(cc, g) != 0 for g in insgov):
            macgovdem.add((cc, cc))
    for ff in fcap:
        if any((ff, iv) in mfcapinv and any(sam(iv, cg) != 0 for cg in capgov) for iv in inv):
            macgovdem.add((ff, ff))
    for x in acgovspnd:
        macgovdem.add((x, x))
    C.macgovdem = macgovdem
    C.acgovspnd = GSet(list(acgovspnd) + [k[0] for k in sorted(macgovdem, key=lambda k: k[0]) if k[0] not in acgovspnd])

    # ---------------- GDP, gdpindex
    def s2(rows, cols):
        return sum(sum(sam(x, y) for y in cols) for x in rows)
    GDPNOM00 = (s2(c, h) + s2(a, h) + s2(c, insgov) + s2(c, inv) + s2(c, dstk) + s2(c, insrow) -
                sum(sum(sam(r, x) for r in insrow) for x in c))
    C.gdpnom00 = GDPNOM00
    gdpgrw = C.gdpgrw
    gdpindex = Par()
    gdpindex[tmin] = 1.0
    d0 = 1.0
    for tt in tnotmin:
        gdpindex[tt] = d0 * (1 + gdpgrw[tt])
        d0 = gdpindex[tt]
    C.gdpindex = gdpindex
    ABSNOM00 = s2(c, h) + s2(a, h) + s2(c, insgov) + s2(c, inv) + s2(c, dstk)
    C.absnom00 = ABSNOM00

    # ---------------- Frisch
    frisch = C.frisch
    pop0 = C.pop0
    if len(hh) == 1 and pop0[hh.first(), tmin] == 0:
        pop0[hh.first(), tmin] = pop0["total", tmin]
    for x in hh:
        if pop0[x, tmin] == 0:
            raise DataError("population data (pop0) missing for household %s in the base year" % x)
    if not any(frisch[x] != 0 for x in hh):
        md = C.miscdata
        if md["gdppcdol"] == 0:
            raise DataError("neither frisch nor miscdata('gdppcdol') provided")
        uscpi = {"1970": 38.8, "2010": 218.056, "2011": 224.939, "2012": 229.594, "2013": 232.957,
                 "2014": 236.736, "2015": 237.017, "2016": 240.007, "2017": 245.12, "2018": 251.107, "2019": 255.657}
        gdppcusd = (GDPNOM00 / pop0["total", tmin]) / md["exr00dol"]
        for x in hh:
            ypclcu = sum(sam(cc, x) for cc in c) / pop0[x, tmin]
            ypcusd = ypclcu / md["exr00dol"] * (GDPNOM00 / sum(sum(sam(cc, y) for y in hh) for cc in c)) * (md["gdppcdol"] / gdppcusd)
            ypc70 = ypcusd / (uscpi.get(tmin, 245.12) / uscpi["1970"])
            frisch[x] = -36 * ypc70 ** (-0.36)

    # diagnostics-data.inc fills
    for x in insdng:
        if C.savelas[x] == 0 and any(sam(ci, x) != 0 for ci in capins):
            C.savelas[x] = EPS
    for aa in a:
        for tt in tnotmin:
            if C.tfpexoggrw[aa, tt] == 0:
                C.tfpexoggrw[aa, tt] = C.miscdata["tfpexoggrw"]
    for cc in c:
        if not any(sam(cc, g) != 0 for g in insgov):
            continue
        b = C.govspndgrw0[cc, tmin]
        for tt in t:
            if C.govspndgrw0[cc, tt] == 0:
                C.govspndgrw0[cc, tt] = b if b != 0 else gdpgrw[tt]
    for ff in f:
        if not any((ff, iv) in mfcapinv and any(sam(iv, cg) != 0 for cg in capgov) for iv in inv):
            continue
        b = C.govspndgrw0[ff, tmin]
        for tt in t:
            if C.govspndgrw0[ff, tt] == 0:
                C.govspndgrw0[ff, tt] = b if b != 0 else gdpgrw[tt]
    netprfrat = Par()
    for ff in C.fvafncap:
        if sum(sam(ff, aa) for aa in a) != 0:
            netprfrat[ff] = C.miscdata["netprfrat"]
        if netprfrat[ff] < 0.01 or netprfrat[ff] > 0.99:
            raise DataError("miscdata('netprfrat') missing or outside [0.01,0.99]")
    C.netprfrat = netprfrat
    if C.miscdata["tfplagtrd"] == 0:
        raise DataError("missing value for miscdata('tfplagtrd')")
    if C.ngovpaygdp0["dstkngov", tmin] == 0:
        C.ngovpaygdp0["dstkngov", tmin] = sum(sum(sam(d, ci) for ci in capinsdng) for d in dstk) / GDPNOM00
    tradelas = C.tradelas
    for cc in c:
        if cc not in ce or (cc in ce and cc not in cd):
            tradelas[cc, "sigmat"] = 0
        if cc not in cm or (cc in cm and cc not in cd):
            tradelas[cc, "sigmaq"] = 0
    for aa in a:
        if COL(aa) == 0:
            C.prodelasva[aa] = 0
            clear(C.prodelasva2, None, aa)
    prodelasac = C.prodelasac
    for cc in c:
        prodelasac[cc] = 8.0                          # template: prodelasac(c) = 8
        if sum(sam(aa, cc) for aa in a) == 0:
            prodelasac[cc] = 0
    for k in list(C.leselas1.d):
        if sam(k[0], k[1]) == 0:
            del C.leselas1.d[k]
    for k in list(C.pwegrw.d):
        if k[0] not in ce:
            del C.pwegrw.d[k]
    for k in list(C.pwmgrw.d):
        if k[0] not in cm:
            del C.pwmgrw.d[k]

    # ---------------- prices and quantities
    EXR00 = 1.0
    C.exr00 = EXR00
    psup = 1.0
    PDS00, PE00, PX00, PXAC00, PA00 = Par(), Par(), Par(), Par(), Par()
    for cc in cd:
        PDS00[cc] = psup
    for cc in ce:
        PE00[cc] = psup
    for cc in c:
        if cc in cd or cc in ce:
            PX00[cc] = psup
    for aa in a:
        for cc in c:
            if sam(aa, cc) != 0:
                PXAC00[aa, cc] = psup
    for aa in a:
        PA00[aa] = 1.0
    QA00, QVA00, PVA00, QXAC00, QX00, QE00 = Par(), Par(), Par(), Par(), Par(), Par()
    for aa in a:
        QA00[aa] = COL(aa) / PA00[aa]
        QVA00[aa] = sum(sam(ff, aa) for ff in f)
        PVA00[aa] = 0.0 if QVA00[aa] == 0 else sum(sam(ff, aa) for ff in f) / QVA00[aa]
    iva0 = Par()
    for aa in a:
        for tt in t:
            iva0[aa, tt] = QVA00[aa] / QA00[aa]
    for aa in a:
        for cc in c:
            if sam(aa, cc) != 0:
                QXAC00[aa, cc] = sam(aa, cc) / PXAC00[aa, cc]
    for cc in c:
        x = sum(sam(aa, cc) for aa in a)
        if x != 0:
            QX00[cc] = x / PX00[cc]
        if any(sam(cc, r) != 0 for r in insrow):
            QE00[cc] = (sum(sam(cc, r) for r in insrow) - sum(sam(tx, cc) for tx in taxexp) - sum(sam(tx, cc) for tx in tace)) / PE00[cc]
    qegrw = C.qegrw
    for cc in c:
        for tt in tnotmin:
            if qegrw[cc, tt] == 0:
                qegrw[cc, tt] = qegrw[cc, C.tmin2]
    for cc in c:
        for tt in t:
            if qegrw[cc, tt] == 0 and any(sam(cc, r) != 0 for r in insrow):
                qegrw[cc, tt] = gdpgrw[tt]
    te00, te0 = Par(), Par()
    for cc in c:
        x = sum(sam(cc, r) for r in insrow)
        if x != 0:
            te00[cc] = sum(sam(tx, cc) for tx in taxexp) / x
        for tt in t:
            te0[cc, tt] = te00[cc]
    taxrate0 = C.taxrate0
    _taxrate_path(te0, taxrate0, taxexp, c, t, tmin)
    QD00, PDD00, PM00, QM00, PWM00, tm00, tm0 = Par(), Par(), Par(), Par(), Par(), Par(), Par()
    for cc in cd:
        QD00[cc] = QX00[cc] - QE00[cc]
    for cc in c:
        if QD00[cc] != 0:
            PDD00[cc] = (PDS00[cc] * QD00[cc] + sum(sam(x, cc) for x in tacd)) / QD00[cc]
    for cc in c:
        PM00[cc] = PDD00[cc]
        if QD00[cc] == 0:
            PM00[cc] = 1.0
    for cc in cm:
        QM00[cc] = (sum(sam(r, cc) for r in insrow) + sum(sam(tx, cc) for tx in taximp) + sum(sam(x, cc) for x in tacm)) / PM00[cc]
    for cc in c:
        if QM00[cc] != 0:
            PWM00[cc] = (sum(sam(r, cc) for r in insrow) / EXR00) / QM00[cc]
        x = sum(sam(r, cc) for r in insrow)
        if x != 0:
            tm00[cc] = sum(sam(tx, cc) for tx in taximp) / x
        for tt in t:
            tm0[cc, tt] = tm00[cc]
    _taxrate_path(tm0, taxrate0, taximp, c, t, tmin)
    QQ00, PQ00, tq00, tq0 = Par(), Par(), Par(), Par()
    for cc in c:
        if cc in cd or cc in cm:
            QQ00[cc] = QD00[cc] + QM00[cc]
        if QQ00[cc] != 0:
            PQ00[cc] = (ROW(cc) - sum(sam(cc, r) for r in insrow)) / QQ00[cc]
        if QQ00[cc] != 0:
            tq00[cc] = sum(sam(tx, cc) for tx in taxcom) / (PQ00[cc] * QQ00[cc])
        for tt in t:
            tq0[cc, tt] = tq00[cc]
    _taxrate_path(tq0, taxrate0, taxcom, c, t, tmin)
    # trade margins
    ct = C.ct
    icd0, ice0, icm0 = Par(), Par(), Par()
    for x in ct:
        shd = sum(sam(x, z) / COL(z) for z in tacd)
        she = sum(sam(x, z) / COL(z) for z in tace)
        shm = sum(sam(x, z) / COL(z) for z in tacm)
        for cc in c:
            for tt in t:
                if QD00[cc] != 0:
                    icd0[x, cc, tt] = (shd * sum(sam(z, cc) for z in tacd) / PQ00[x]) / QD00[cc]
                if QE00[cc] != 0:
                    ice0[x, cc, tt] = (she * sum(sam(z, cc) for z in tace) / PQ00[x]) / QE00[cc]
                if QM00[cc] != 0:
                    icm0[x, cc, tt] = (shm * sum(sam(z, cc) for z in tacm) / PQ00[x]) / QM00[cc]
    PWE00 = Par()
    for cc in c:
        if QE00[cc] != 0:
            PWE00[cc] = (PE00[cc] + sum(PQ00[x] * ice0[x, cc, tmin] for x in ct)) / ((1 - te0[cc, tmin]) * EXR00)
    PWM0, PWE0 = Par(), Par()
    for cc in c:
        d1 = PWM00[cc]
        PWM0[cc, tmin] = d1
        d2 = PWE00[cc]
        PWE0[cc, tmin] = d2
        for tt in tnotmin:
            d1 *= (1 + C.pwmgrw[cc, tt])
            PWM0[cc, tt] = d1
            d2 *= (1 + C.pwegrw[cc, tt])
            PWE0[cc, tt] = d2
    QE0 = Par()
    for cc in c:
        d1 = QE00[cc]
        QE0[cc, tmin] = d1
        for tt in tnotmin:
            d1 *= (1 + qegrw[cc, tt])
            QE0[cc, tt] = d1
    C.qebar0 = QE0.copy()
    # activity taxes
    ta00, ta0 = Par(), Par()
    for aa in a:
        ta00[aa] = sum(sam(tx, aa) for tx in taxact) / ROW(aa)
        for tt in t:
            ta0[aa, tt] = ta00[aa]
    _taxrate_path(ta0, taxrate0, taxact, a, t, tmin)
    theta0 = Par()
    for aa in a:
        for cc in c:
            if PXAC00[aa, cc] != 0:
                theta0[aa, cc] = ((sam(aa, cc) + sum(C.shrhome[aa, cc, x] * sam(aa, x) for x in h)) / PXAC00[aa, cc]) / QA00[aa]
    QINTA00, ica0, inta0, PINTA00 = Par(), Par(), Par(), Par()
    for aa in a:
        QINTA00[aa] = sum(sam(cc, aa) / PQ00[cc] if PQ00[cc] != 0 else 0.0 for cc in c)
        for cc in c:
            for tt in t:
                if QINTA00[aa] != 0 and PQ00[cc] != 0:
                    ica0[cc, aa, tt] = sam(cc, aa) / PQ00[cc] / QINTA00[aa]
        for tt in t:
            inta0[aa, tt] = QINTA00[aa] / QA00[aa]
        PINTA00[aa] = sum(ica0[cc, aa, tmin] * PQ00[cc] for cc in c)
    C.ica00 = Par({(k[0], k[1]): v for k, v in ica0.d.items() if k[2] == tmin})
    # price indices
    cwts, dwts = Par(), Par()
    totc = sum(sum(sam(cc, x) for x in h) for cc in c)
    for cc in c:
        for x in h:
            if sam(cc, x) != 0:
                cwts[cc, x] = sam(cc, x) / totc
    dden = sum(sum(sam(aa, cp) for aa in a) - (sum(sam(cp, r) for r in insrow) - sum(sam(z, cp) for z in tace)) for cp in c)
    for cc in c:
        dwts[cc] = (sum(sam(aa, cc) for aa in a) - (sum(sam(cc, r) for r in insrow) - sum(sam(z, cc) for z in tace))) / dden
    cpiind = sum(sum(cwts[cc, x] * PQ00[cc] for x in h) for cc in c)
    CPI00 = 1.0
    DPI00 = sum(dwts[cc] * PDS00[cc] for cc in cd)
    # elasticities
    md = C.miscdata
    for aa in a:
        if C.prodelasva[aa] == 0:
            C.prodelasva[aa] = md["prodelasva"]
    for ff in f:
        for aa in a:
            if C.prodelasva2[ff, aa] == 0 and any((fp, ff) in C.mfacnest for fp in f):
                C.prodelasva2[ff, aa] = md["prodelasva2"]
    for aa in a:
        if COL(aa) == 0:
            C.prodelasva[aa] = 0
    rho_q, rho_t0, rho_va, rho_va2, rho_ac = Par(), Par(), Par(), Par(), Par()
    for cc in c:
        if cc in cm and cc in cd:
            rho_q[cc] = 1 / tradelas[cc, "sigmaq"] - 1
        if cc in C.cecet and cc in cd:
            for tt in t:
                rho_t0[cc, tt] = 1 / tradelas[cc, "sigmat"] + 1
        if prodelasac[cc] != 0:
            rho_ac[cc] = 1 / prodelasac[cc] - 1
    for aa in a:
        rho_va[aa] = 1 / C.prodelasva[aa] - 1
    for ff in f:
        for aa in a:
            if any((fp, ff, aa) in mfa2 for fp in f):
                rho_va2[ff, aa] = 1 / C.prodelasva2[ff, aa] - 1
    delta_ac, alpha_ac = Par(), Par()
    for cc in c:
        if prodelasac[cc] == 0:
            continue
        den = sum(PXAC00[aa, cc] * QXAC00[aa, cc] ** (1 / prodelasac[cc]) if sam(aa, cc) != 0 else 0.0 for aa in a)
        for aa in a:
            if sam(aa, cc) != 0:
                delta_ac[aa, cc] = PXAC00[aa, cc] * QXAC00[aa, cc] ** (1 / prodelasac[cc]) / den
        if any(delta_ac[aa, cc] != 0 for aa in a):
            alpha_ac[cc] = QX00[cc] / (sum(delta_ac[aa, cc] * QXAC00[aa, cc] ** (-rho_ac[cc]) if delta_ac[aa, cc] != 0 else 0.0
                                           for aa in a)) ** (-1 / rho_ac[cc])

    # ---------------- depreciation, capital
    depr0 = Par()
    for ff in fcap:
        for tt in t:
            depr0[ff, tt] = C.deprcap[ff, tt]
    for ff in flab:
        for tt in t:
            depr0[ff, tt] = C.deprlab[ff, tt]
    for ff in f:
        for tt in t:
            if depr0[ff, tt] == 0:
                depr0[ff, tt] = depr0[ff, tmin]
    depr00 = Par({(k[0],): v for k, v in depr0.d.items() if k[1] == tmin})
    qfbase = C.qfbase
    for ff in fcap:
        g = sum(sam(ff, aa) for aa in a)
        if g == 0:
            continue
        qfbase[ff, "total"] = g / (netprfrat[ff] + depr00[ff])
    qf2base = Par()
    for ff in f:
        for x in acnt:
            if sam(ff, x) == 0:
                continue
            if qfbase[ff, x] == 0:
                if qfbase[ff, "total"] != 0:
                    qf2base[ff, x] = qfbase[ff, "total"] * sam(ff, x) / sum(sam(ff, y) for y in acnt)
                else:
                    qf2base[ff, x] = sam(ff, x)
    for k, v in qfbase.d.items():
        if k[1] == "total":
            continue
        qf2base[k] = v
    QF00 = Par()
    for ff in f:
        for aa in a:
            if qf2base[ff, aa] != 0:
                QF00[ff, aa] = qf2base[ff, aa]
    qfacgrw0 = C.qfacgrw0
    for ff in f:
        for tt in tnotmin:
            if qfacgrw0[ff, tt] == 0:
                qfacgrw0[ff, tt] = qfacgrw0[ff, C.tmin2]
    for ff in fcap:
        for tt in tnotmin:
            qfacgrw0[ff, tt] = gdpgrw[tt]
    QF0 = Par()
    for ff in f:
        for aa in a:
            d1 = QF00[ff, aa]
            QF0[ff, aa, tmin] = d1
            for tt in tnotmin:
                d1 *= (1 + qfacgrw0[ff, tt])
                QF0[ff, aa, tt] = d1
    for _ in range(3):
        for ff in f:
            for aa in a:
                for tt in t:
                    if QF0[ff, aa, tt] == 0:
                        QF0[ff, aa, tt] = sum(QF0[fp, aa, tt] if (fp, ff, aa) in mfa2 else 0.0 for fp in f)
    for ff in f:
        for aa in a:
            QF00[ff, aa] = QF0[ff, aa, tmin]
    QFS00 = Par()
    for ff in fvafn:
        QFS00[ff] = sum(QF00[ff, aa] for aa in a)
    # institutional shares in factor income
    shif00, shif0 = Par(), Par()
    for i in ins:
        for ff in f:
            d = ROW(ff) - sum(sam(tx, ff) for tx in taxdir)
            if ROW(ff) != 0 and d != 0:
                shif00[i, ff] = sam(i, ff) / d
    for i in ins:
        for ff in f:
            for tt in t:
                shif0[i, ff, tt] = shif00[i, ff]
    for ff in f:
        for tt in t:
            s = sum(shif0[i, ff, tt] for i in ins)
            if s == 0:
                continue
            for i in ins:
                if shif0[i, ff, tt] != 0:
                    shif0[i, ff, tt] = shif0[i, ff, tt] / s
    uerat00 = C.uerat00
    UERAT0 = Par()
    for ff in f:
        for tt in t:
            UERAT0[ff, tt] = uerat00[ff]
    QFINS00 = Par()
    for i in ins:
        for ff in f:
            if COL(ff) != 0 and ff in fvafn:
                QFINS00[i, ff] = shif00[i, ff] * QFS00[ff] / (1 - uerat00[ff])
    pop00 = Par()
    for k, v in pop0.d.items():
        if k[1] == tmin:
            pop00[k[0]] = v
    pop00["total"] = sum(pop00[x] for x in hh)
    QFINS0 = Par()
    for i in ins:
        for ff in f:
            if not (COL(ff) != 0 and ff in fvafn):
                continue
            v = QFINS00[i, ff]
            QFINS0[i, ff, tmin] = v
            for tt in tnotmin:
                v = v * (1 + qfacgrw0[ff, tt]) + (0.0 if ff in flab else C.qfinsadj0[i, ff, tt])
                QFINS0[i, ff, tt] = v
    if not C.sdgmodel:
        for tt in t:
            s0 = sum(sum(QFINS00[i, ff] for ff in flab) for i in ins)
            st = sum(sum(QFINS0[i, ff, tt] for ff in flab) for i in ins)
            for i in ins:
                for ff in flab:
                    QFINS0[i, ff, tt] = QFINS0[i, ff, tt] * (pop0["agelab", tt] * s0 / pop00["agelab"]) / st
    qfinslab0 = Par()
    for i in ins:
        for ff in flab:
            for tt in t:
                qfinslab0[i, ff, tt] = QFINS0[i, ff, tt]
    qfhhtot0 = Par()
    for ff in C.fexog:
        if ff in flab:
            continue
        v = sum(QFINS0[x, ff, tmin] for x in hh)
        qfhhtot0[ff, tmin] = v
        for tt in tnotmin:
            v *= (1 + qfacgrw0[ff, tt])
            qfhhtot0[ff, tt] = v
    # wages
    wfa, WF00 = Par(), Par()
    for ff in f:
        for aa in a:
            if QF00[ff, aa] != 0:
                wfa[ff, aa] = sam(ff, aa) / QF00[ff, aa]
    for ff in fagg:
        for aa in a:
            if QF00[ff, aa] != 0:
                wfa[ff, aa] = sum(sam(fp, aa) if (sam(fp, aa) != 0 and (fp, ff, aa) in mfagg) else 0.0 for fp in f) / QF00[ff, aa]
    for ff in f:
        s1 = sum(sam(ff, aa) for aa in a)
        s2_ = sum(QF00[ff, aa] for aa in a)
        if s1 != 0 and s2_ != 0:
            WF00[ff] = s1 / s2_
    for ff in fagg:
        WF00[ff] = sum(sam(k[0], k[2]) if k[1] == ff else 0.0 for k in mfagg) / sum(QF00[ff, aa] for aa in a)
    PVAAVG00 = sum(PVA00[aa] * QVA00[aa] for aa in a) / sum(QVA00[aa] for aa in a)
    phi_wf0 = Par()
    for ff in f:
        for x in ("qhpc", "pva", "erat", "uerat", "cpi"):
            if C.wfreselas[ff, x] != 0:
                phi_wf0[ff, x] = C.wfreselas[ff, x]
    for ff in flab:   # template (general-data2): wfreselas(flab,'qhpc'/'pva'/'erat') = 0
        if not any(sam(ff, x) != 0 for x in acnt):
            continue
        for x in ("qhpc", "pva", "erat"):
            phi_wf0[ff, x] = 0
    ueratmin = C.ueratmin
    for ff in f:
        for tt in t:
            if ueratmin[ff, tt] == 0:
                ueratmin[ff, tt] = ueratmin[ff, tmin]
    WFDIST00 = Par()
    for ff in f:
        for aa in a:
            if sam(ff, aa) != 0 and WF00[ff] != 0:
                WFDIST00[ff, aa] = wfa[ff, aa] / WF00[ff]
    for ff in fagg:
        for aa in a:
            if WF00[ff] != 0 and wfa[ff, aa] != 0:
                WFDIST00[ff, aa] = wfa[ff, aa] / WF00[ff]
    fcapprvlowlim = {(ff, aa) for ff in fvafn for aa in a if ff in fcapprv1 and QF00[ff, aa] != 0}
    C.fcapprvlowlim = fcapprvlowlim
    shropsurp00 = Par()
    for ff in f:
        for aa in a:
            if ff not in fvafn and sam(ff, aa) != 0:
                shropsurp00[ff, aa] = sam(ff, aa) / (PVA00[aa] * QVA00[aa])
    # CES value added
    delta_va = Par()
    for aa in a:
        den = sum(WFDIST00[fp, aa] * WF00[fp] * QF00[fp, aa] ** (1 + rho_va[aa]) if fp in fvafn else 0.0 for fp in f)
        for ff in f:
            if (ff, aa) not in mfa:
                continue
            delta_va[ff, aa] = WFDIST00[ff, aa] * WF00[ff] * QF00[ff, aa] ** (1 + rho_va[aa]) / den
    FPRD00 = Par()
    for (ff, aa) in mfa:
        FPRD00[ff, aa] = 1.0
    ALPHAVA00 = Par()
    for aa in a:
        s = sum(delta_va[ff, aa] * (FPRD00[ff, aa] * QF00[ff, aa]) ** (-rho_va[aa]) if delta_va[ff, aa] != 0 else 0.0 for ff in f)
        if s != 0:
            ALPHAVA00[aa] = QVA00[aa] / s ** (-1 / rho_va[aa])
    delta_va2, alpha_va200 = Par(), Par()
    for (ff, fp, aa) in mfa2:
        den = sum(WFDIST00[fpp, aa] * WF00[fpp] * QF00[fpp, aa] ** (1 + rho_va2[fp, aa]) if (fpp, fp, aa) in mfa2 else 0.0
                  for fpp in f)
        delta_va2[ff, fp, aa] = WFDIST00[ff, aa] * WF00[ff] * QF00[ff, aa] ** (1 + rho_va2[fp, aa]) / den
    for fp in f:
        for aa in a:
            if not any((ff, fp, aa) in mfa2 for ff in f):
                continue
            s = sum(delta_va2[ff, fp, aa] * QF00[ff, aa] ** (-rho_va2[fp, aa]) if (ff, fp, aa) in mfa2 else 0.0 for ff in f)
            alpha_va200[fp, aa] = QF00[fp, aa] / s ** (-1 / rho_va2[fp, aa])
    QINT00 = Par()
    for cc in c:
        for aa in a:
            if PQ00[cc] != 0 and sam(cc, aa) != 0:
                QINT00[cc, aa] = sam(cc, aa) / PQ00[cc]
    QT00 = Par()
    for x in ct:
        QT00[x] = (sum(sam(x, z) for z in tacd) + sum(sam(x, z) for z in tace) + sum(sam(x, z) for z in tacm)) / PQ00[x]
    delta_t0, alpha_t0 = Par(), Par()
    for cc in C.cecet:
        if cc not in cd:
            continue
        rt = rho_t0[cc, tmin]
        d = 1 / (1 + PDS00[cc] / PE00[cc] * (QE00[cc] / QD00[cc]) ** (rt - 1))
        for tt in t:
            delta_t0[cc, tt] = d
            r = rho_t0[cc, tt]
            alpha_t0[cc, tt] = QX00[cc] / (d * QE00[cc] ** r + (1 - d) * QD00[cc] ** r) ** (1 / r)
    delta_q0, alpha_q0 = Par(), Par()
    for cc in c:
        if not (cc in cm and cc in cd):
            continue
        pre = (PM00[cc] / PDD00[cc]) * (QM00[cc] / QD00[cc]) ** (1 + rho_q[cc])
        d = pre / (1 + pre)
        for tt in t:
            delta_q0[cc, tt] = d
            alpha_q0[cc, tt] = QQ00[cc] / (d * QM00[cc] ** (-rho_q[cc]) + (1 - d) * QD00[cc] ** (-rho_q[cc])) ** (-1 / rho_q[cc])
    qfpc0 = Par()
    for i in ins:
        for ff in C.fexog:
            for tt in t:
                if ff not in flab and pop00[i] != 0:
                    qfpc0[i, ff, tt] = QFINS00[i, ff] / pop00[i]
    # ---------------- incomes, transfers
    YI00, YF00, YIF00 = Par(), Par(), Par()
    for i in insdng:
        YI00[i] = ROW(i)
    for ff in f:
        YF00[ff] = sum(sam(ff, x) for x in acnt)
    for i in ins:
        for ff in f:
            YIF00[i, ff] = sam(i, ff)
    trnsfr00, trnsfrpc00 = Par(), Par()
    insdnh = C.insdnh
    for x in insdnh:
        for r in insrow:
            trnsfr00[x, r] = sam(x, r) / EXR00
    for x in hh:
        for r in insrow:
            trnsfrpc00[x, r] = sam(x, r) / (EXR00 * pop00[x])
    for ff in f:
        for r in insrow:
            trnsfr00[ff, r] = sam(ff, r) / EXR00
    for x in insdnh:
        for g in insgov:
            trnsfr00[x, g] = sam(x, g) / CPI00
    for r in insrow:
        for g in insgov:
            trnsfr00[r, g] = sam(r, g) / EXR00
    for x in hh:
        for g in insgov:
            trnsfrpc00[x, g] = sam(x, g) / (CPI00 * pop00[x])
    trgrw = Par()
    for g in insgov:
        for r in insrow:
            for tt in t:
                if sam(g, r) != 0:
                    trgrw[g, r, tt] = C.govrecgrw0["trgovrow", tt]
                if sam(r, g) != 0:
                    trgrw[r, g, tt] = C.govspndgrw0["trrowgov", tt]
    for g in insgov:
        for x in insdng:
            for tt in t:
                if sam(g, x) != 0 and trgrw[g, x, tt] == 0:
                    trgrw[g, x, tt] = C.govrecgrw0["trgovngov", tt]
    ngp = C.ngovpaygrw0
    for x in insdng:
        for r in insrow:
            for tt in t:
                if sam(x, r) != 0:
                    trgrw[x, r, tt] = ngp["trngovrow", x, r, tt]
                if sam(r, x) != 0:
                    trgrw[r, x, tt] = ngp["trrowngov", r, x, tt]
    for ff in f:
        for r in insrow:
            for tt in t:
                if sam(ff, r) != 0:
                    trgrw[ff, r, tt] = ngp["trfacrow", ff, r, tt]
    for x in hh:
        for r in insrow:
            for tt in tnotmin:
                if sam(x, r) != 0 and trgrw[x, r, tt] == 0:
                    trgrw[x, r, tt] = gdpgrw[tt] - (pop0["total", tt] / pop0["total", prev[tt]] - 1)
    for i in ins:
        for ip in ins:
            for tt in t:
                if trgrw[i, ip, tt] == 0 and sam(i, ip) != 0:
                    trgrw[i, ip, tt] = gdpgrw[tt]
    for ff in f:
        for r in insrow:
            for tt in t:
                if trgrw[ff, r, tt] == 0 and sam(ff, r) != 0:
                    trgrw[ff, r, tt] = gdpgrw[tt]
    TRNSFR0, TRNSFRPC0 = Par(), Par()
    for src, dst in ((trnsfr00, TRNSFR0), (trnsfrpc00, TRNSFRPC0)):
        for k, v in list(src.d.items()):
            x = v
            dst[k + (tmin,)] = x
            for tt in tnotmin:
                x *= (1 + trgrw[k + (tt,)])
                dst[k + (tt,)] = x
    tf0 = Par()
    for ff in f:
        for tt in t:
            if COL(ff) != 0:
                tf0[ff, tt] = sum(sam(tx, ff) for tx in taxdir) / COL(ff)
    _taxrate_path(tf0, taxrate0, taxdir, f, t, tmin)
    for ff in f:
        for tt in tnotmin:
            x = sum(taxrate0[tx, ff, tt] for tx in taxdir)
            if x != 0:
                tf0[ff, tt] = x
    TRII00 = Par()
    for i in ins:
        for x in insdng:
            TRII00[i, x] = sam(i, x)
    TRII0 = Par()
    for k, v in list(TRII00.d.items()):
        x = v
        TRII0[k + (tmin,)] = x
        for tt in tnotmin:
            x *= (1 + trgrw[k + (tt,)])
            TRII0[k + (tt,)] = x
    shii00, shii0 = Par(), Par()
    for i in ins:
        for x in insdng:
            if sam(i, x) == 0:
                continue
            shii00[i, x] = sam(i, x) / (COL(x) - sum(sam(tx, x) for tx in taxdir) - sum(sam(ci, x) for ci in capins))
    for k, v in shii00.d.items():
        for tt in t:
            shii0[k + (tt,)] = v
    # savings
    savcalib0 = Par()
    for i in insdng:
        savcalib0[i] = 2.0                                         # template
        if sum(sam(ci, i) for ci in capins) < 0:
            savcalib0[i] = 1.0
    mps0 = Par()
    for x in h:                                                   # template: mps0(h,t1)$(t2(t1) AND ORD(t1) EQ 1) = 0.24
        mps0[x, t1.first()] = 0.24
    MPS0, MPS00 = Par(), Par()
    for i in insdng:
        sav = sum(sam(ci, i) if (ci, i) in C.mcapins else 0.0 for ci in capins)
        dispy = COL(i) - sum(sam(tx, i) for tx in taxdir)
        if savcalib0[i] == 1:
            for tt in t:
                MPS0[i, tt] = mps0[i, tt] if mps0[i, tt] != 0 else mps0[i, tmin]
                if MPS0[i, tt] == 0:
                    MPS0[i, tt] = sav / dispy
            MPS00[i] = MPS0[i, tmin]
        elif savcalib0[i] == 2:
            MPS00[i] = sav / dispy
            for tt in t:
                MPS0[i, tt] = MPS00[i] * mps0[i, tt] / mps0[i, tmin] if (mps0[i, tt] != 0 and mps0[i, tmin] != 0) else MPS00[i]
    TINS00, tinsbar0 = Par(), Par()
    for i in insdng:
        x = sum(sam(tx, i) for tx in taxdir)
        if x != 0:
            TINS00[i] = x / COL(i)
        for tt in t:
            tinsbar0[i, tt] = TINS00[i]
    _taxrate_path(tinsbar0, taxrate0, taxdir, insdng, t, tmin)
    savtaxadj = C.savtaxadj
    mps010, tins010 = Par(), Par()
    if any(savtaxadj["mps", x] != 0 for x in h):
        for i in insdng:
            mps010[i] = savtaxadj["mps", i]
    if mps010.isempty():
        for i in insdng:
            if any(sam(ci, i) != 0 for ci in capins):
                mps010[i] = 1
    if any(savtaxadj["tins", x] != 0 for x in h):
        for i in insdng:
            tins010[i] = savtaxadj["tins", i]
    if tins010.isempty():
        for i in insdng:
            if any(sam(tx, i) != 0 for tx in taxdir):
                tins010[i] = 1
    rho_sav0 = Par()
    for i in ins:
        rho_sav0[i] = C.savelas[i]
    mpsbar0 = Par()
    for i in insdng:
        for tt in t:
            if not (pop00[i] != 0 and MPS0[i, tt] != 0):
                continue
            mpsbar0[i, tt] = MPS0[i, tt] / ((((1 - TINS00[i]) * YI00[i] / pop00[i]) ** C.savelas[i]))
    INSSAV00, alpha_sav00 = Par(), Par()
    for i in insdng:
        INSSAV00[i] = sum(sam(ci, i) if (ci, i) in C.mcapins else 0.0 for ci in capins)
        alpha_sav00[i] = (INSSAV00[i] / pop00[i] - MPS00[i] * (1 - TINS00[i]) * YI00[i] / pop00[i]) / CPI00
        if abs(alpha_sav00[i]) < 1e-12:
            alpha_sav00[i] = 0
    # household demand (LES)
    EH00, QH00 = Par(), Par()
    for x in h:
        EH00[x] = sum(sam(cc, x) for cc in c) + sum(sam(aa, x) for aa in a)
        for cc in c:
            if PQ00[cc] != 0 and sam(cc, x) != 0:
                QH00[cc, x] = sam(cc, x) / PQ00[cc]
    # government
    mcapins = C.mcapins
    YG00 = sum(COL(g) for g in insgov)
    EG00 = YG00 - sum(sum(sam(ci, g) if (ci, g) in mcapins else 0.0 for g in insgov) for ci in capins)
    QG00, QG0 = Par(), Par()
    for cc in c:
        if PQ00[cc] != 0:
            QG00[cc] = sum(sam(cc, g) / PQ00[cc] for g in insgov)
        v = QG00[cc]
        QG0[cc, tmin] = v
        for tt in tnotmin:
            v *= (1 + C.govspndgrw0[cc, tt])
            QG0[cc, tt] = v
    qg010 = Par()
    for cc in c:
        for tt in t:
            if any(sam(cc, g) != 0 for g in insgov):
                qg010[cc, cc, tt] = 1
    GSAV00 = sum(sum(sam(ci, g) if (ci, g) in mcapins else 0.0 for g in insgov) for ci in capins)
    # HD services
    mchdins = set()
    for x in C.chd:
        if sum(QG00[cc] if (x, cc) in mchdc else 0.0 for cc in c) != 0:
            mchdins.add((x, "govagg"))
        if sum(QQ00[cc] - QG00[cc] if (x, cc) in mchdc else 0.0 for cc in c) > 1e-6:
            mchdins.add((x, "ngovagg"))
    C.mchdins = mchdins
    chdces = GSet([])
    C.chdces = chdces
    C.chdprfsub = sub(C.chd, lambda x: x not in chdces)
    QHD0, QHDAGG0 = Par(), Par()
    for x in C.chd:
        for tt in t:
            QHD0[x, "govagg", tt] = sum(QG0[cc, tt] if (x, cc) in mchdc else 0.0 for cc in c)
            QHD0[x, "ngovagg", tt] = sum(QQ00[cc] * gdpindex[tt] - QG0[cc, tt] if (x, cc) in mchdc else 0.0 for cc in c)
            QHDAGG0[x, tt] = QHD0[x, "govagg", tt] + QHD0[x, "ngovagg", tt]
    QHDAGG00 = Par()
    for x in C.chd:
        QHDAGG00[x] = QHDAGG0[x, tmin]
    # LES calibration
    leselas1 = C.leselas1
    for cc in c:
        for x in h:
            if sam(cc, x) != 0 and leselas1[cc, x] == 0:
                raise DataError("missing leselas1 for %s, %s" % (cc, x))
    budshr = Par()
    for x in h:
        den = sum(sam(cp, x) for cp in c) + sum(sam(ap, x) for ap in a)
        for cc in c:
            if sam(cc, x) != 0:
                budshr[cc, x] = sam(cc, x) / den
        if any(sam(aa, x) != 0 for aa in a):
            raise UnsupportedFeature("home consumption (sam(a,h)) is not ported")
    for x in h:
        el = sum(budshr[cc, x] * leselas1[cc, x] for cc in c)
        if el == 0:
            continue
        for cc in c:
            if leselas1[cc, x] != 0:
                leselas1[cc, x] = leselas1[cc, x] / el
    beta_m00, beta_m0, gamma_m = Par(), Par(), Par()
    for cc in c:
        for x in h:
            beta_m00[cc, x] = budshr[cc, x] * leselas1[cc, x]
            for tt in t:
                beta_m0[cc, x, tt] = beta_m00[cc, x]
            if budshr[cc, x] != 0:
                gamma_m[cc, x] = (((sum(sam(cp, x) for cp in c) + sum(sam(ap, x) for ap in a)) / PQ00[cc]) *
                                  (budshr[cc, x] + beta_m00[cc, x] / frisch[x])) / pop00[x]
    for x in h:
        sub_ = sum(pop00[x] * gamma_m[cc, x] * PQ00[cc] for cc in c)
        fr2 = -EH00[x] / (EH00[x] - sub_)
        if abs(frisch[x] - fr2) > 1e-6:
            raise DataError("inconsistent LES parameters for %s (Frisch %s vs %s)" % (x, frisch[x], fr2))
    # investment
    QINV00, capcomp0 = Par(), Par()
    for cc in c:
        for iv in inv:
            if PQ00[cc] != 0 and sam(cc, iv) != 0:
                QINV00[cc, iv] = sam(cc, iv) / PQ00[cc]
    for ff in fcap:
        tot = 0.0
        for cc in c:
            v = sum(sam(cc, iv) / PQ00[cc] if ((ff, iv) in mfcapinv and PQ00[cc] != 0) else 0.0 for iv in inv)
            if v != 0:
                capcomp0[cc, ff, tmin] = v
                tot += v
        for cc in c:
            if capcomp0[cc, ff, tmin] == 0:
                continue
            v = capcomp0[cc, ff, tmin] / tot
            for tt in t:
                capcomp0[cc, ff, tt] = v
    PK00 = Par()
    for ff in fcap:
        PK00[ff] = sum(sum(capcomp0[cc, ff, tmin] * PQ00[cc] if (ff, iv) in mfcapinv else 0.0 for iv in inv) for cc in c)
    qdstg00, qdstdng00 = Par(), Par()
    for cc in c:
        if not (PQ00[cc] != 0 and any(sam(cc, d) != 0 for d in dstk)):
            continue
        qdstg00[cc] = sum((sam(cc, d) / sum(sam(cp, d) for cp in c)) *
                          sum(sam(d, ci) if any(sam(ci, g) != 0 for g in insgov) else 0.0 for ci in capins) / PQ00[cc] for d in dstk)
        qdstdng00[cc] = sum((sam(cc, d) / sum(sam(cp, d) for cp in c)) *
                            sum(sam(d, ci) if any(sam(ci, x) != 0 for x in insdng) else 0.0 for ci in capins) / PQ00[cc] for d in dstk)
    qdstg0, qdstdng0 = Par(), Par()
    for cc in c:
        for tt in t:
            qdstg0[cc, tt] = qdstg00[cc]
            qdstdng0[cc, tt] = qdstdng00[cc]
    # stock-change paths (diagnostics-data.inc, mod.gms): with ngovpayrule0('dstkngov') = 1 and no ngovpaygrw0 data, the
    # stock change of a non-government capital account falls by 100% in the 2nd year (then -1e-6 a year)
    t1l = list(C.t1)
    rr = {tt: C.ngovpayrule0["dstkngov", tt] for tt in t1l}
    if rr[t1l[0]] == 1:
        for tt in t1l:
            if rr[tt] == 0:
                rr[tt] = 1
    if not any(rr.values()) and any(k[1] in dstk and v != 0 for k, v in S.d.items()):
        rr = {tt: 1 for tt in t1l}
    grw = {}
    for (k0, k1, a_, tt), v in C.ngovpaygrw0.d.items():
        if k0 == "dstkngov" and k1 == "dstkngov" and v != 0:
            grw[a_, tt] = v
    for ci in capinsdng:
        if any(a_ == ci for a_, _ in grw) or not any(sam(d, ci) != 0 for d in dstk):
            continue
        if rr[t1l[1]] == 1:
            grw[ci, t1l[1]] = -1.0
            for tt in t1l[2:]:
                if tt in t and rr[tt] == 1:
                    grw[ci, tt] = -1.0e-6
    tset = set(t) - {tmin}
    for q0, q00 in ((qdstg0, qdstg00), (qdstdng0, qdstdng00)):
        dummy = {cc: q00[cc] for cc in c}
        for a_ in list(dict.fromkeys(k[0] for k in grw)):
            for tt in t1l:
                g_ = grw.get((a_, tt), 0.0)
                if tt in tset and rr[tt] == 1 and g_ != 0:
                    for cc in c:
                        q0[cc, tt] = dummy[cc] * (1 + g_)
                        dummy[cc] = q0[cc, tt]
    FSAV00 = sum(sum(sam(ci, r) if (ci, r) in mcapins else 0.0 for r in insrow) for ci in capins) / EXR00
    fdi00, fdi0 = Par(), Par()
    for r in insrow:
        fdi00[r] = sum(sum(sam(iv, cr) for cr in caprow) for iv in inv) / EXR00
    for r in insrow:
        fdi0[r, tmin] = fdi00[r]
    d0 = sum(fdi00[r] for r in insrow)
    for tt in tnotmin:
        for r in insrow:
            fdi0[r, tt] = d0 * (1 + ngp["fdiz", "fdiz", r, tt])
        d0 = sum(fdi0[r, tt] for r in insrow)
    NFFG00 = sum(sum(sum(sam(ci, cr) for cr in caprow) if (ci, g) in mcapins else 0.0 for g in insgov) for ci in capins) / EXR00
    NFFDNG00 = sum(sum(sam(ci, cr) for cr in caprow) for ci in capinsdng) / EXR00
    NDFG00 = sum(sum(sam(cg, ci) for ci in capinsdng) for cg in capgov)
    NFFG0, NFFDNG0, NDFG0 = Par(), Par(), Par()
    for tt in t:
        NFFG0[tt] = NFFG00
        NFFDNG0[tt] = NFFDNG00
        NDFG0[tt] = NDFG00
    nffggrw, nffdnggrw, ndfggrw2 = Par(), Par(), Par()
    for tt in t:
        if NFFG00 > 0:
            nffggrw[tt] = C.govrecgrw0["nffgov", tt]
        if NFFDNG00 > 0:
            nffdnggrw[tt] = sum(sum(ngp["nffngov", ci, r, tt] for r in insrow) for ci in capinsdng)
        if NDFG00 != 0:
            ndfggrw2[tt] = C.govrecgrw0["ndfgov", tt]
    for P, g, v0 in ((NFFG0, nffggrw, NFFG00), (NFFDNG0, nffdnggrw, NFFDNG00), (NDFG0, ndfggrw2, NDFG00)):
        if g.isempty():
            continue
        x = v0
        for tt in tnotmin:
            x *= (1 + g[tt])
            P[tt] = x
    DRF00 = 0.0
    DRF0 = Par()
    for k, v in C.drf0.d.items():
        DRF0[k] = v
    DRF0[tmin] = DRF00
    fsavalt = NFFG00 + NFFDNG00 + sum(fdi0[r, tmin] for r in insrow) - DRF0[tmin]
    if abs(fsavalt - FSAV00) > 1e-5:
        raise DataError("inconsistent foreign savings in the SAM (FSAV00 = %s, sum of financing = %s)" % (FSAV00, fsavalt))
    for i in ins:
        if MPS0[i, tmin] != 0 and i in insdng and i not in hh:
            rho_sav0[i] = EPS
    # investment shares
    gfcfshr0 = Par()

    def shrinvcapins(iv, ci):
        s = sum(sam(ivp, ci) for ivp in inv)
        return 0.0 if s == 0 else sam(iv, ci) / s
    for ff in fcap:
        for i in insng:
            v = sum(sum(shrinvcapins(iv, ci) if (ci, i) in mcapins else 0.0 for ci in capins) if (ff, iv) in mfcapinv else 0.0
                    for iv in inv)
            for tt in t:
                gfcfshr0[ff, i, tt] = v
    INVVALDNG00 = sum(sum(sam(iv, ci) for ci in capinsdng) for iv in inv)
    INVVAL00 = Par()
    totsavdng = sum(sum(sam(ci, x) for x in insdng) for ci in capins)
    for x in insdng:
        INVVAL00[x] = INVVALDNG00 * sum(sam(ci, x) for ci in capins) / totsavdng
    # domestic tax scaling indicators td01 (data1 + template + mod)
    td010 = Par()
    for tx in tax:
        for tt in t:
            if any((x in ins or x in f) and sam(tx, x) != 0 for x in acnt):
                for x in acnt:
                    td010[tx, x, tt] = 1
    for tx in list(taxcom) + list(taxact):
        for tt in t:
            if any(sam(tx, x) != 0 for x in acnt):
                for x in acnt:
                    td010[tx, x, tt] = 1
    for tt in t:
        td010["tax-dir", "h-rur", tt] = 1
        td010["tax-dir", "h-urb", tt] = 1   # template statements
    for k in list(td010.d):
        tx, x, tt = k
        if tx == "taxfac":
            del td010.d[k]
        elif tx in taxdir:
            if x not in ins or sam(tx, x) == 0 or x not in insdng:
                del td010.d[k]
        elif tx in taxcom:
            if x not in c or sam(tx, x) == 0:
                del td010.d[k]
        elif tx in taxact:
            if x not in a or sam(tx, x) == 0:
                del td010.d[k]
    for k in list(td010.d):
        if k[0] not in tax:
            del td010.d[k]
    GDPNOMASHR00 = Par()
    den = sum(PVA00[aa] * QVA00[aa] for aa in a)
    for aa in a:
        GDPNOMASHR00[aa] = PVA00[aa] * QVA00[aa] / den
    GDPREAL00 = GDPNOM00
    # government spending / receipts items
    GOVSPND00 = Par()
    for ff in fcap:
        GOVSPND00[ff] = sum(sum(sum(sam(iv, ci) if (ci, g) in mcapins else 0.0 for g in insgov) for ci in capins)
                            if (ff, iv) in mfcapinv else 0.0 for iv in inv)
    for cc in c:
        GOVSPND00[cc] = sum(sam(cc, g) for g in insgov)
    GOVSPND00["trngovgov"] = sum(sum(sam(x, g) for g in insgov) for x in insdng)
    GOVSPND00["trrowgov"] = sum(sum(sam(r, g) for g in insgov) for r in insrow)
    GOVSPND00["qgz"] = sum(sum(sam(cc, g) for g in insgov) for cc in c)
    GOVSPND00["dkgovz"] = sum(sum(sum(sam(iv, ci) if (ci, g) in mcapins else 0.0 for g in insgov) for ci in capins) for iv in inv)
    GOVSPND00["ktrngovgov"] = sum(sum(sam(ci, cg) for cg in capgov) for ci in capinsdng)
    GOVSPNDGDP00, GOVSPNDABS00 = Par(), Par()
    for k, v in GOVSPND00.d.items():
        GOVSPNDGDP00[k] = v / GDPNOM00
        GOVSPNDABS00[k] = v / ABSNOM00
    acgovspnd_all = list(dict.fromkeys([k[0] for k in GOVSPND00.d] + list(C.acgovspnd)))
    GOVSPND0, GOVSPNDGDP0, GOVSPNDABS0 = Par(), Par(), Par()
    for P, P00, dat in ((GOVSPND0, GOVSPND00, Par()), (GOVSPNDGDP0, GOVSPNDGDP00, C.govspndgdp0), (GOVSPNDABS0, GOVSPNDABS00, C.govspndabs0)):
        for k, v in dat.d.items():
            P[k] = v
        for x in acgovspnd_all:
            P[x, tmin] = P00[x]
            for tt in tnotmin:
                if P[x, tt] == 0 and P[x, tmin] != 0:
                    P[x, tt] = P00[x]
    GOVREC00 = Par()
    GOVREC00["trgovngov"] = sum(sum(sam(g, x) for x in insdng) for g in insgov)
    GOVREC00["trgovrow"] = sum(sum(sam(g, r) for r in insrow) for g in insgov)
    GOVREC00["ndfgov"] = sum(sum(sam(cg, ci) for ci in capinsdng) for cg in capgov)
    GOVREC00["nffgov"] = sum(sum(sam(cg, cr) for cr in caprow) for cg in capgov)
    for tx in tax:
        GOVREC00[tx] = sum(sam(tx, x) for x in acnt)
    GOVREC00["tax-dom"] = (sum(sum(sam(tx, x) for x in acnt) if (tx in taxdir or tx in taxact or tx in taxcom) else 0.0 for tx in tax) -
                           sum(sum(sam(tx, ff) for ff in f) for tx in taxdir))
    GOVREC0, GOVRECGDP00, GOVRECABS00, GOVRECGDP0, GOVRECABS0 = Par(), Par(), Par(), Par(), Par()
    for k, v in C.govrecgdp0.d.items():
        GOVRECGDP0[k] = v
    for k, v in C.govrecabs0.d.items():
        GOVRECABS0[k] = v
    for k, v in list(GOVREC00.d.items()):
        x = k[0]
        for tt in t:
            GOVREC0[x, tt] = v
        GOVRECGDP00[x] = v / GDPNOM00
        GOVRECABS00[x] = v / ABSNOM00
        GOVRECGDP0[x, tmin] = GOVRECGDP00[x]
        GOVRECABS0[x, tmin] = GOVRECABS00[x]
        for tt in tnotmin:
            if GOVRECGDP0[x, tt] == 0 and GOVRECGDP0[x, tmin] != 0:
                GOVRECGDP0[x, tt] = GOVRECGDP00[x]
            if GOVRECABS0[x, tt] == 0 and GOVRECABS0[x, tmin] != 0:
                GOVRECABS0[x, tt] = GOVRECABS00[x]
    DKNGABS00, DKNGGDP00 = Par(), Par()
    for ff in fcap:
        v = sum(sum(sam(iv, ci) if (ci in capinsdng or ci in caprow) else 0.0 for ci in capins) if (ff, iv) in mfcapinv else 0.0
                for iv in inv)
        DKNGABS00[ff] = v / ABSNOM00
        DKNGGDP00[ff] = v / GDPNOM00
    TRDGDP00 = sum(sum(sam(cc, r) + sam(r, cc) for r in insrow) for cc in c) / GDPREAL00
    TRDGDPA00 = Par()
    theta = theta0
    for aa in a:
        TRDGDPA00[aa] = sum(sum(sam(cc, r) + sam(r, cc) for r in insrow) if theta[aa, cc] != 0 else 0.0 for cc in c) / (PVA00[aa] * QVA00[aa])
    GDPREALFC00 = GDPNOM00 - sum(sum(sam(g, tx) for tx in C.taxind) for g in insgov)
    GDPREALFC0 = Par()
    x = GDPREALFC00
    GDPREALFC0[tmin] = x
    for tt in tnotmin:
        x *= (1 + gdpgrw[tt])
        GDPREALFC0[tt] = x
    # non-government payments
    NGOVPAY00 = Par()
    NGOVPAY00["trngovrow"] = sum(sum(sam(x, r) for r in insrow) for x in insdng)
    NGOVPAY00["trfacrow"] = sum(sum(sam(ff, r) for r in insrow) for ff in f)
    NGOVPAY00["nffngov"] = sum(sum(sam(ci, cr) for cr in caprow) for ci in capinsdng)
    NGOVPAY00["fdiz"] = sum(sum(sam(iv, cr) for cr in caprow) for iv in invprv)
    NGOVPAY00["trrowfac"] = sum(sum(sam(r, ff) for ff in f) for r in insrow)
    NGOVPAY00["trrowngov"] = sum(sum(sam(r, x) for x in insdng) for r in insrow)
    NGOVPAY00["dkngov"] = sum(sum(sam(iv, ci) for ci in capinsdng) for iv in inv)
    NGOVPAY00["dstkngov"] = sum(sum(sam(d, ci) for ci in capinsdng) for d in dstk)
    NGOVPAY00["gcf"] = NGOVPAY00["dkngov"] + NGOVPAY00["dstkngov"]
    NGOVPAY00["demgov"] = (sum(sum(sam(cc, g) for g in insgov) for cc in c) + sum(sum(sam(iv, cg) for cg in capgov) for iv in inv) +
                           sum(sum(sam(d, cg) for cg in capgov) for d in dstk))
    NGOVPAY00["trddef"] = sum(sum(sam(r, cc) - sam(cc, r) for r in insrow) for cc in c)
    NGOVPAY0, NGOVPAYABS00, NGOVPAYGDP00, NGOVPAYGDP0, NGOVPAYABS0 = Par(), Par(), Par(), Par(), Par()
    for k, v in C.ngovpaygdp0.d.items():
        NGOVPAYGDP0[k] = v
    for k, v in C.ngovpayabs0.d.items():
        NGOVPAYABS0[k] = v
    for k, v in NGOVPAY00.d.items():
        for tt in t:
            NGOVPAY0[k[0], tt] = v
    for x in C.acngovpay:
        NGOVPAYABS00[x] = NGOVPAY00[x] / ABSNOM00
        NGOVPAYGDP00[x] = NGOVPAY00[x] / GDPNOM00
    for x in [k[0] for k in NGOVPAY00.d]:
        NGOVPAYGDP0[x, tmin] = NGOVPAYGDP00[x]
        NGOVPAYABS0[x, tmin] = NGOVPAYABS00[x]
        for tt in tnotmin:
            if NGOVPAYGDP0[x, tt] == 0 and NGOVPAYGDP0[x, tmin] != 0:
                NGOVPAYGDP0[x, tt] = NGOVPAYGDP00[x]
            if NGOVPAYABS0[x, tt] == 0 and NGOVPAYABS0[x, tmin] != 0:
                NGOVPAYABS0[x, tt] = NGOVPAYABS00[x]
    qfinsadj0 = Par()
    # investment by institution, government capital stocks
    DKINS00 = Par()
    for ff in fcap:
        if PK00[ff] == 0:
            continue
        for g in insgov:
            DKINS00[g, ff] = sum(sum(sam(iv, cg) for cg in capgov) if (ff, iv) in mfcapinv else 0.0 for iv in inv) / PK00[ff]
        for r in insrow:
            DKINS00[r, ff] = sum(sum(sam(iv, cr) for cr in caprow) if (ff, iv) in mfcapinv else 0.0 for iv in inv) / PK00[ff]
        for x in insdng:
            DKINS00[x, ff] = (sum(sum(sam(iv, ci) for ci in capinsdng) if (ff, iv) in mfcapinv else 0.0 for iv in inv) *
                              sum(sam(ci, x) for ci in capinsdng) / sum(sum(sam(ci, y) for y in insdng) for ci in capinsdng)) / PK00[ff]
    DKINS0 = Par()
    for k, v in C.dkins0.d.items():
        DKINS0[k] = v * C.scaling0["sam"]
    for k, v in DKINS00.d.items():
        DKINS0[k + (tmin,)] = v
    for i in ins:
        for ff in C.fvafncap:
            for tt in t:
                DKINS0[i, ff, tt] = DKINS00[i, ff] * gdpindex[tt]
    # government capital stocks
    govcapstock = Par()
    govinv = C.govinv
    t11 = C.t11
    ordt11 = {x: i + 1 for i, x in enumerate(t11)}
    govsergrw = C.govsergrw
    for ff in fcapgov:
        govcapstock[ff] = 0
        if any(govinv[ff, x] != 0 for x in t11) and any((ff, cc) in mfcapgovc and govsergrw[cc] != 0 for cc in c):
            govcapstock[ff] = 1
        if any(C.govinvpim[ff, x] != 0 for x in t11):
            govcapstock[ff] = 2
        if C.govcapstk00[ff] != 0:
            govcapstock[ff] = 3
    for ff in fcapgov:
        if govcapstock[ff] != 1 and govcapstock[ff] == 0 and any(DKINS00[g, ff] != 0 for g in insgov):
            raise DataError("no data for the government capital stock %s (govinv0, govinvpim or govcapstk00)" % ff)
    for ff in fcapgov:
        if govcapstock[ff] != 1:
            continue
        yrs = [x for x in t11 if govinv[ff, x] != 0]
        mxo = max(ordt11[x] for x in yrs)
        mno = min(ordt11[x] for x in yrs)
        govcapnew = sum(govinv[ff, x] * (1 - depr00[ff]) ** (mxo - ordt11[x]) for x in yrs)
        shrnondepr = (1 - depr00[ff]) ** (1 + mxo - mno)

        def noyrsgovinv(cc):
            n = 0
            for fx in fcap:
                for iv in inv:
                    for aa in a:
                        if not ((fx, iv) in mfcapinv and (aa, iv) in mactinv and sam(aa, cc) != 0):
                            continue
                        n += sum(1 for x in t11 if govinv[fx, x] != 0)
            return n
        conrat = sum((1 + govsergrw[cc]) ** noyrsgovinv(cc) if ((ff, cc) in mfcapgovc and govsergrw[cc] != 0) else 0.0 for cc in c)
        prehist = govcapnew / (conrat - shrnondepr)
        if prehist < 0:
            raise DataError("negative pre-history government capital stock for %s" % ff)
        base = (prehist * shrnondepr + govcapnew) / PK00[ff]
        if base < 0:
            raise DataError("negative base-year government capital stock for %s" % ff)
        for g in insgov:
            if not any((ff, iv) in mfcapinv and any((ci, g) in mcapins and sam(iv, ci) != 0 for ci in capins) for iv in inv):
                continue
            QFINS00[g, ff] = base
    for ff in fcapgov:
        for g in insgov:
            if govcapstock[ff] == 3:
                QFINS00[g, ff] = C.govcapstk00[ff]
    for i in ins:
        for ff in fcapgov:
            v = QFINS00[i, ff]
            QFINS0[i, ff, tmin] = v
            if i not in insgov:
                continue
            for tt in tnotmin:
                v *= (1 + sum(C.govspndgrw0[cc, tt] if (ff, cc) in mfcapgovc else 0.0 for cc in c))
                QFINS0[i, ff, tt] = v
    for i in ins:
        for ff in fcapgov:
            DKINS0[i, ff, tmin] = DKINS00[i, ff]
            if i not in insgov:
                continue
            v = DKINS00[i, ff]
            for tt in tnotmin:
                if C.govspndgrw0[ff, tt] == 0:
                    continue
                v *= (1 + C.govspndgrw0[ff, tt])
                DKINS0[i, ff, tt] = v
    for g in insgov:
        for ff in fcapgov:
            for tt in tnotmin:
                if C.govspndgrw0[ff, tt] != 0:
                    continue
                DKINS0[g, ff, tt] = QFINS0[g, ff, tt] * (sum(C.govspndgrw0[cc, tt] if (ff, cc) in mfcapgovc else 0.0 for cc in c) + depr00[ff])
    shrdkgov0 = Par()
    for ff in fcapgovinf2:
        for tt in t:
            shrdkgov0[ff, tt] = 1
    DKGOV00 = Par()
    for ff in fcapgov:
        DKGOV00[ff] = sum(DKINS00[g, ff] for g in insgov) / shrdkgov0[ff, tmin]
    QFCAPRED0 = Par()
    for i in ins:
        for ff in fcap:
            for tt in t:
                QFCAPRED0[i, ff, tt] = (1 - depr0[ff, tt]) * QFINS0[i, ff, tt]
    C.fintrat = C.fintrat0.copy()
    # TFP and trade weights
    tfplagtrd = md["tfplagtrd"]
    tfptrdwt0 = Par()
    for x in t:
        for y in t1:
            d = ordt1[x] - ordt1[y]
            if d >= 0 and d <= tfplagtrd - 1:
                tfptrdwt0[x, y] = 1 / tfplagtrd
    for x in t:
        s = sum(tfptrdwt0[x, y] for y in t1)
        if s != 1:   # weights before the first year go to the first year (ORD(t1p) EQ 1)
            tfptrdwt0[x, t1.first()] = 1 - sum(0.0 if y == t1.first() else tfptrdwt0[x, y] for y in t1)
    for k in list(tfptrdwt0.d):
        if abs(tfptrdwt0.d[k]) < 1e-6:
            del tfptrdwt0.d[k]
    alphavag0 = Par()
    for aa in C.aprv:
        for tt in tnotmin:
            alphavag0[aa, tt] = C.tfpexoggrw[aa, tt]
    ALPHAVA20 = Par()
    for aa in a:
        ALPHAVA20[aa, tmin] = ALPHAVA00[aa]
    tfp010 = C.tfp010
    if not any(tfp010[aa, tmin] != 0 for aa in a):
        for aa in a:
            tfp010[aa, tmin] = 1.0 if aa in C.aprv else 0.0
    for aa in a:
        for tt in t:
            if tfp010[aa, tt] == 0:
                tfp010[aa, tt] = tfp010[aa, tmin]
    for i, tt in enumerate(t.els):
        if i == 0:
            continue
        for aa in a:
            ALPHAVA20[aa, tt] = ALPHAVA20[aa, t[i - 1]] * (1 + alphavag0[aa, t[i - 1]])
    tfpelas0 = Par()
    for aa in a:
        for tt in t:
            v = C.tfpelastrd0[aa, tt]
            if v == 0:
                v = C.tfpelastrd0[aa, tmin]
            tfpelas0[aa, "trdgdp", tt] = v
    mpcapgov0 = C.mpcapgov0
    mfcaptfp = {(ff, ff) for ff in fcap if mpcapgov0[ff] != 0}
    mtfp0 = Par()
    for k, v in C.mtfp0.d.items():
        if any((x, k[1]) in mfcaptfp for x in fcap):
            mtfp0[k] = v
    for ff in f:
        if (mpcapgov0[ff] != 0) != any(mtfp0[aa, ff] != 0 for aa in a):
            raise DataError("mpcapgov0 and mtfp0 must both be non-zero or both be zero for %s" % ff)
    sva = sum(sum(sam(ff, aa) for aa in a) for ff in f)
    mpk00 = Par()
    for aa in a:
        for ff in f:
            if not (mpcapgov0[ff] != 0 and mtfp0[aa, ff] != 0):
                continue
            mpk00[aa, ff] = mpcapgov0[ff] * (sum(sam(fp, aa) for fp in f) / sva) * mtfp0[aa, ff]
    for ff in f:
        s = sum(mpk00[aa, ff] for aa in a)
        if s == 0:
            continue
        for aa in a:
            if mpk00[aa, ff] != 0:
                mpk00[aa, ff] = mpk00[aa, ff] * mpcapgov0[ff] / s
    fpelas0 = Par()
    for k, v in C.fpelas00.d.items():   # fpelas00(sdg,f,a)
        for tt in t:
            fpelas0[k[1], k[2], k[0], tt] = v
    fprdbar0 = Par()
    for ff in f:
        for aa in a:
            if not (delta_va[ff, aa] != 0 or any(delta_va2[ff, fp, aa] != 0 for fp in f)):
                continue
            v = 1.0
            fprdbar0[ff, aa, tmin] = v
            for tt in tnotmin:
                v *= (1 + C.fprdbargrw[ff, aa, tt])
                fprdbar0[ff, aa, tt] = v
    QHPC00 = (sum(sum(sam(cc, x) for x in hh) for cc in c)) / pop00["total"]
    GNEPC00 = (sum(sum(PQ00[cc] * QH00[cc, x] for x in h) for cc in c) + sum(PQ00[cc] * QG00[cc] for cc in c) +
               sum(sum(PQ00[cc] * QINV00[cc, iv] for iv in inv) for cc in c) +
               sum(PQ00[cc] * qdstg00[cc] for cc in c) + sum(PQ00[cc] * qdstdng00[cc] for cc in c)) / pop00["total"]
    tva00, tva0 = Par(), Par()
    # ---------------- store
    store = dict(pds00=PDS00, pe00=PE00, px00=PX00, pxac00=PXAC00, pa00=PA00, qa00=QA00, qva00=QVA00, pva00=PVA00, iva0=iva0,
                 qxac00=QXAC00, qx00=QX00, qe00=QE00, qe0=QE0, te00=te00, te0=te0, qd00=QD00, pdd00=PDD00, pm00=PM00, qm00=QM00,
                 pwm00=PWM00, tm00=tm00, tm0=tm0, qq00=QQ00, pq00=PQ00, tq00=tq00, tq0=tq0, icd0=icd0, ice0=ice0, icm0=icm0,
                 pwe00=PWE00, pwm0=PWM0, pwe0=PWE0, ta00=ta00, ta0=ta0, tva00=tva00, tva0=tva0, theta0=theta0, qinta00=QINTA00,
                 ica0=ica0, inta0=inta0, pinta00=PINTA00, cwts=cwts, dwts=dwts, rho_q=rho_q, rho_t0=rho_t0, rho_va=rho_va,
                 rho_va2=rho_va2, rho_ac=rho_ac, delta_ac=delta_ac, alpha_ac=alpha_ac, depr0=depr0, depr00=depr00, qf00=QF00,
                 qf0=QF0, qfs00=QFS00, shif00=shif00, shif0=shif0, uerat0=UERAT0, qfins00=QFINS00, pop00=pop00, qfins0=QFINS0,
                 qfinslab0=qfinslab0, qfhhtot0=qfhhtot0, wf00=WF00, wfa=wfa, phi_wf0=phi_wf0, wfdist00=WFDIST00,
                 shropsurp00=shropsurp00, delta_va=delta_va, fprd00=FPRD00, alphava00=ALPHAVA00, delta_va2=delta_va2,
                 alpha_va200=alpha_va200, qint00=QINT00, qt00=QT00, delta_t0=delta_t0, alpha_t0=alpha_t0, delta_q0=delta_q0,
                 alpha_q0=alpha_q0, qfpc0=qfpc0, yi00=YI00, yf00=YF00, yif00=YIF00, trnsfr00=trnsfr00, trnsfrpc00=trnsfrpc00,
                 trnsfr0=TRNSFR0, trnsfrpc0=TRNSFRPC0, tf0=tf0, trii00=TRII00, trii0=TRII0, shii00=shii00, shii0=shii0, mps0=MPS0,
                 mps00=MPS00, tins00=TINS00, tinsbar0=tinsbar0, mps010=mps010, tins010=tins010, rho_sav0=rho_sav0,
                 mpsbar0=mpsbar0, inssav00=INSSAV00, alpha_sav00=alpha_sav00, eh00=EH00, qh00=QH00, qg00=QG00, qg0=QG0,
                 qg010=qg010, qhd0=QHD0, qhdagg0=QHDAGG0, qhdagg00=QHDAGG00, beta_m00=beta_m00, beta_m0=beta_m0,
                 gamma_m=gamma_m, budshr=budshr, qinv00=QINV00, capcomp0=capcomp0, pk00=PK00, qdstg00=qdstg00,
                 qdstdng00=qdstdng00, qdstg0=qdstg0, qdstdng0=qdstdng0, fdi00=fdi00, fdi0=fdi0, nffg0=NFFG0, nffdng0=NFFDNG0,
                 ndfg0=NDFG0, drf0=DRF0, gfcfshr0=gfcfshr0, invval00=INVVAL00, td010=td010, gdpnomashr00=GDPNOMASHR00,
                 govspnd00=GOVSPND00, govspndgdp00=GOVSPNDGDP00, govspndabs00=GOVSPNDABS00, govspnd0=GOVSPND0,
                 govspndgdp0=GOVSPNDGDP0, govspndabs0=GOVSPNDABS0, govrec00=GOVREC00, govrec0=GOVREC0,
                 govrecgdp00=GOVRECGDP00, govrecabs00=GOVRECABS00, govrecgdp0=GOVRECGDP0, govrecabs0=GOVRECABS0,
                 dkngabs00=DKNGABS00, dknggdp00=DKNGGDP00, trdgdpa00=TRDGDPA00, gdprealfc0=GDPREALFC0, ngovpay00=NGOVPAY00,
                 ngovpay0=NGOVPAY0, ngovpayabs00=NGOVPAYABS00, ngovpaygdp00=NGOVPAYGDP00, ngovpaygdp0=NGOVPAYGDP0,
                 ngovpayabs0=NGOVPAYABS0, qfinsadj0=qfinsadj0, dkins00=DKINS00, dkins0=DKINS0, shrdkgov0=shrdkgov0,
                 dkgov00=DKGOV00, qfcapred0=QFCAPRED0, tfptrdwt0=tfptrdwt0, alphavag0=alphavag0, alphava20=ALPHAVA20,
                 tfpelas0=tfpelas0, mtfp0=mtfp0, mpk00=mpk00, fpelas0=fpelas0, fprdbar0=fprdbar0, ueratmin=ueratmin,
                 tfp010=tfp010, govcapstock=govcapstock, mpcapgov0=mpcapgov0, trgrw=trgrw)
    for n, v in store.items():
        setattr(C, n, v)
    C.exr00 = EXR00
    C.cpi00 = CPI00
    C.dpi00 = DPI00
    C.cpiind = cpiind
    C.pvaavg00 = PVAAVG00
    C.eg00 = EG00
    C.yg00 = YG00
    C.gsav00 = GSAV00
    C.fsav00 = FSAV00
    C.nffg00 = NFFG00
    C.nffdng00 = NFFDNG00
    C.ndfg00 = NDFG00
    C.drf00 = DRF00
    C.invvaldng00 = INVVALDNG00
    C.gdpreal00 = GDPREAL00
    C.trdgdp00 = TRDGDP00
    C.gdprealfc00 = GDPREALFC00
    C.qhpc00 = QHPC00
    C.gnepc00 = GNEPC00
    C.absnom00 = ABSNOM00
    C.mfcaptfp = mfcaptfp
    return C


def _taxrate_path(x0, taxrate0, taxset, items, t, tmin):
    """Exogenous tax-rate paths (taxrate0 data relative to the base year): x0(i,t) = x0(i,tmin)*rate(t)/rate(tmin)."""
    for i in items:
        base = sum(taxrate0[tx, i, tmin] for tx in taxset)
        if base == 0:
            continue
        for tt in t:
            x0[i, tt] = x0[i, tmin] * sum(taxrate0[tx, i, tt] for tx in taxset) / base

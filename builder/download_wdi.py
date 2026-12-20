"""Bulk download of World Bank WDI indicators for all countries in countries.py (one API call per indicator).
Output: data/wdi/wdi_long.csv (iso3, indicator_code, year, value) and data/wdi/download_log.txt
Indicator lists = those of the Sierra Leone downloader (Education, Health, WASH, Population, Labour, Poverty-Macro)
plus fiscal/external items used for the SAM (remittances, grants, tax revenue)."""
import os, sys, time, re, json
import pandas as pd, requests
sys.path.insert(0, r"F:\CGE-MAMS\SDGSIM\SDGSIM-SierraLeone\data\online")
import download_sl_data as SL
from countries import COUNTRIES
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data", "wdi")
EXTRA = """BX.TRF.PWKR.CD.DT BX.TRF.PWKR.DT.GD.ZS DT.ODA.ODAT.CD GC.TAX.TOTL.GD.ZS GC.TAX.YPKG.ZS GC.TAX.GSRV.RV.ZS GC.TAX.IMPT.ZS
  GC.REV.GOTR.ZS GC.REV.SOCL.ZS GC.REV.XGRT.GD.ZS GC.XPN.TOTL.GD.ZS GC.XPN.TRFT.ZS GC.XPN.INTP.ZS GC.NLD.TOTL.GD.ZS
  NE.CON.PRVT.CD NE.CON.GOVT.CD NE.GDI.FTOT.CD NE.GDI.FPRV.ZS PA.NUS.ATLS NY.GDP.MKTP.CD SL.AGR.EMPL.ZS
  SE.XPD.PRIM.ZS SE.XPD.SECO.ZS SE.XPD.TERT.ZS SH.XPD.GHED.GD.ZS SE.XPD.TOTL.GD.ZS DT.DOD.DECT.GN.ZS GC.DOD.TOTL.GD.ZS"""
codes = []
for k, v in SL.WDI.items():
    codes += v.split()
codes += EXTRA.split()
codes = list(dict.fromkeys(codes))
isos = ";".join(v[0] for v in COUNTRIES.values())
rows, log = [], []
def fetch(code):
    url = f"https://api.worldbank.org/v2/country/{isos}/indicator/{code}"
    for i in range(4):
        try:
            r = requests.get(url, params={"format": "json", "per_page": 20000, "date": "1990:2025"}, timeout=120,
                             headers={"User-Agent": "Mozilla/5.0 (data-download-script)"})
            if r.status_code == 200:
                j = r.json()
                if len(j) < 2 or j[1] is None:
                    return []
                return [(d["countryiso3code"], code, int(d["date"]), d["value"]) for d in j[1] if d["value"] is not None]
        except Exception as e:
            last = str(e)[:100]
        time.sleep(3 * (i + 1))
    raise RuntimeError("failed")
from concurrent.futures import ThreadPoolExecutor
def job(c):
    try:
        return c, fetch(c), None
    except Exception as e:
        return c, [], str(e)
with ThreadPoolExecutor(6) as ex:
    for c, rr, err in ex.map(job, codes):
        rows += rr
        log.append(f"{c}: {len(rr)} values" + (f" ERROR {err}" if err else ""))
        print(log[-1], flush=True)
df = pd.DataFrame(rows, columns=["iso3", "indicator_code", "year", "value"])
df.to_csv(os.path.join(OUT, "wdi_long.csv"), index=False)
open(os.path.join(OUT, "download_log.txt"), "w").write(time.strftime("%Y-%m-%d %H:%M") + "\n" + "\n".join(log))
print("done", len(df), "values,", df.iso3.nunique(), "countries")

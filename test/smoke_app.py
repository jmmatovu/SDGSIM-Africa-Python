"""Smoke test of SDGSIM Studio against a running server: every page is rendered and every callback whose components are
on the page is fired through the Dash HTTP endpoint (/_dash-update-component), with outputs fed back into later rounds
(chained callbacks). Button callbacks are fired with n_clicks only where harmless (no jobs started).
    python test/smoke_app.py [--url http://127.0.0.1:8060] [--country Uganda]"""
import argparse
import json
import sys
import time
import urllib.request

PAGES = ["/", "/data", "/years", "/scenarios", "/designer", "/run", "/results", "/microsim", "/calibration", "/help"]
# buttons that would start jobs or change files are not clicked
NO_CLICK = {"home-calibrate", "run-start", "run-calibrate", "run-ms", "run-stop", "ms-start", "ms-save", "cal-start",
            "years-save", "years-reset", "scen-new", "scen-copy", "scen-rename", "scen-toggle", "scen-delete", "des-add",
            "des-remove", "mat-save"}
CLICK = {"mat-load"}
TABS = {"data-tab": ["info", "sam", "workbooks", "log"],
        "res-tab": ["dashboard", "macro", "meso", "gov", "sdg", "education", "poverty", "labour", "compare", "downloads"],
        "ms-tab": ["summary", "deciles", "gic", "labour", "income", "shocks"]}


def http(url, data=None):
    req = urllib.request.Request(url, data=None if data is None else json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.status, r.read().decode("utf-8", "replace")


def walk(node, props):
    """Collect id -> props of all components of a layout JSON tree."""
    if isinstance(node, list):
        for x in node:
            walk(x, props)
        return
    if not isinstance(node, dict):
        return
    p = node.get("props")
    if isinstance(p, dict):
        if "id" in p and isinstance(p["id"], str):
            props.setdefault(p["id"], {}).update({k: v for k, v in p.items() if k != "children"})
        for k, v in p.items():
            if isinstance(v, (dict, list)):
                walk(v, props)


def parse_ids(s):
    """'..a.b...c.d..' or 'a.b' -> list of (id, prop)."""
    s = s.strip(".")
    return [tuple(x.split(".", 1)) for x in s.split("...")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8060")
    ap.add_argument("--country", default="Uganda")
    a = ap.parse_args()
    base = a.url.rstrip("/")
    ok_all = True
    st, _ = http(base + "/health")
    print("health", st)
    _, lay = http(base + "/_dash-layout")
    _, deps = http(base + "/_dash-dependencies")
    deps = json.loads(deps)
    shell = {}
    walk(json.loads(lay), shell)
    for path in PAGES:
        t0 = time.time()
        props = {k: dict(v) for k, v in shell.items()}
        props["url"] = {"pathname": path, "search": ""}
        props.setdefault("country", {})["value"] = a.country
        # render the page through the router callback
        dep = next(d for d in deps if d["output"].startswith("page.children"))
        body = {"output": dep["output"], "outputs": {"id": "page", "property": "children"},
                "inputs": [{"id": "url", "property": "pathname", "value": path}], "changedPropIds": ["url.pathname"],
                "state": []}
        stc, txt = http(base + "/_dash-update-component", body)
        page = json.loads(txt)["response"]["page"]["children"]
        walk(page, props)
        nfire = nerr = 0
        errors = []
        tabvals = [(t, v) for t, vs in TABS.items() if t in props for v in vs] or [(None, None)]
        for tab, tv in tabvals:
            if tab:
                props[tab]["value"] = tv
            for rnd in range(3):
                for d in deps:
                    outs = parse_ids(d["output"])
                    if outs[0][0] in ("page",):
                        continue
                    ids = [i["id"] for i in d["inputs"]] + [s["id"] for s in d["state"]]
                    if not all(isinstance(i, str) and i in props for i in ids):
                        continue
                    if not all(o[0] in props for o in outs):
                        continue
                    clicks = [i for i in d["inputs"] if i["property"] == "n_clicks"]
                    if clicks and all(i["id"] in NO_CLICK for i in clicks) and len(clicks) == len(d["inputs"]):
                        continue
                    trig = next((i for i in d["inputs"] if i["property"] != "n_clicks"), None)
                    if trig is None:
                        trig = next((i for i in d["inputs"] if i["id"] in CLICK), None)
                        if trig is None:
                            continue
                        props[trig["id"]]["n_clicks"] = 1
                    payload = {"output": d["output"],
                               "outputs": [{"id": o[0], "property": o[1]} for o in outs] if d["output"].startswith("..")
                               else {"id": outs[0][0], "property": outs[0][1]},
                               "inputs": [{"id": i["id"], "property": i["property"],
                                           "value": props[i["id"]].get(i["property"])} for i in d["inputs"]],
                               "state": [{"id": s["id"], "property": s["property"],
                                          "value": props[s["id"]].get(s["property"])} for s in d["state"]],
                               "changedPropIds": ["%s.%s" % (trig["id"], trig["property"])]}
                    try:
                        stc, txt = http(base + "/_dash-update-component", payload)
                        nfire += 1
                        if stc == 200 and txt:
                            resp = json.loads(txt).get("response", {})
                            for cid, pv in resp.items():
                                props.setdefault(cid, {}).update(pv)
                                if "children" in pv:
                                    walk(pv["children"], props)
                    except urllib.error.HTTPError as e:
                        nerr += 1
                        errors.append("%s: HTTP %s %s" % (d["output"][:60], e.code, e.read().decode()[:300]))
                    except Exception as e:      # noqa: BLE001
                        nerr += 1
                        errors.append("%s: %s" % (d["output"][:60], e))
        ok_all &= nerr == 0
        print("%-13s callbacks fired %4d  errors %d  %.1f s" % (path, nfire, nerr, time.time() - t0), flush=True)
        for e in errors[:5]:
            print("    " + e)
    print("ALL OK" if ok_all else "ERRORS")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()

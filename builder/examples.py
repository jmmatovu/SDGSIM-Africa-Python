"""Example scenarios (the same set as in the SDGSIM-Africa Excel apps and the manuals).
    python builder/examples.py add [Country ...]      add the examples (inactive) to scenarios.json
    python builder/examples.py run [Country ...]      add them and run base + all examples (results/<run_id>)
Definitions: builder/examples.json. Items that do not exist in a country are dropped; a scenario without any remaining
shock is skipped. Existing scenarios with the same names are replaced, all other scenarios are kept."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import sdgsim as S  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples.json")


def example_scenarios(c, examples=EXAMPLES):
    """Example scenarios for country c (items filtered to the country's domains)."""
    cat = {x["id"]: x for x in S.shock_catalog()}
    with open(examples, encoding="utf-8") as f:
        ex = json.load(f)
    out = []
    for s in ex:
        shocks = []
        for x in s["shocks"]:
            p = str(x["param"])
            dom = cat[p]["domain"]
            want = [str(i) for i in x["items"]]
            have = set(S.domain_items(c, dom)) if dom else set()
            its = [i for i in want if i in have] if dom else []
            if want and not its:
                continue
            d = {"param": p, "items": its, "mode": str(x["mode"]), "value": x["value"], "from": x["from"], "to": x["to"]}
            if "profile" in x:
                d["profile"] = {str(k): v for k, v in x["profile"].items()}
            shocks.append(d)
        if not shocks:
            print("  %s: %s skipped (no items)" % (c, s["name"]))
            continue
        out.append({"name": str(s["name"]), "active": False, "description": "example: " + str(s["description"]),
                    "shocks": shocks})
    return out


def add_examples(c):
    """Add (or replace) the example scenarios in scenarios.json of country c; returns their names."""
    ex = example_scenarios(c)
    names = {s["name"] for s in ex}
    v = [s for s in S.scenarios(c) if s["name"] not in names] + ex
    S.save_scenarios(c, v)
    return [s["name"] for s in ex]


def main(args):
    cmd = args[0] if args else "add"
    cs = args[1:] or S.countries()
    for c in cs:
        try:
            nm = add_examples(c)
            print("%s: %d example scenarios added" % (c, len(nm)))
            if cmd == "run":
                t0 = time.time()
                rid = S.run(c, ["base"] + nm)
                print("%s: run %s finished in %.1f min" % (c, rid, (time.time() - t0) / 60))
        except Exception as e:      # noqa: BLE001
            print("%s: ERROR %s" % (c, e))
        sys.stdout.flush()


if __name__ == "__main__":
    main(sys.argv[1:])

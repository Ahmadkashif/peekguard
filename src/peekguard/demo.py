"""The demo: replay the held-out ASOS tests and write one page that works offline."""
from __future__ import annotations

import json
import math
from importlib.resources import files
from pathlib import Path

import numpy as np

from .cli import odds, replay, report
from .rules import planned_limits
from .study import THREE, real, schedule, series

SHOW = ("stop at the first p < 0.05", THREE, "0.05 divided by the number of looks", "p < 0.001 before the end, 0.05 at the end", "peekguard, planned end", "peekguard, no planned end")


def run(out: Path) -> int:
    tests = series("held out")
    result = real(tests)
    peek, safe = result[SHOW[0]], result["peekguard, planned end"]
    pack = []
    for (e, variant, metric), looks in tests.items():
        v, share = schedule(looks)
        r = replay(looks, looks[-1].day)
        limits = planned_limits(v, share)
        pack.append({"n": f"{e}/{variant}/{metric}", "d": [round(x.day, 1) for x in looks], "z": [round(x.z, 2) for x in looks], "l": [None if math.isinf(m) or m > 12 else round(float(m), 2) for m in limits], "p": r["first_p05"], "s": r["first_safe"], "f": bool(r["fooled"])})
    star = max((x for x in pack if x["f"] and len(x["d"]) >= 40 and 3 <= x["p"] <= len(x["d"]) / 3 and x["s"] is None), key=lambda x: -x["z"][-1] * np.sign(x["z"][x["p"]]))
    print(f"One of the ASOS tests, {star['n']}:\n")
    print(report(replay(tests[tuple(star["n"].split("/"))], star["d"][-1])))
    print(f"\n{len(tests)} held-out ASOS result series from {len({k[0] for k in tests})} experiments. How many early calls did not hold at the end:")
    for rule in SHOW:
        r = result[rule]
        print(f"  {rule:42} {r['not_held']:3} of {r['called']:3}   {100 * r['time']:.0f}% of the test time used")
    chance = {n: odds(n) for n in (1, 5, 20, 60)}
    print("\nFalse alarms on simulated tests with no difference (synthetic), by number of looks:")
    for n, o in chance.items():
        print(f"  {n:3} look{'s' if n > 1 else ' '}: " + ", ".join(f"{k} {100 * x:.1f}%" for k, x in o.items()))
    study = json.loads((files("peekguard") / "results.json").read_text())
    rows = ""
    for rule in SHOW:
        r, null, true = result[rule], study["no_difference"][rule], study["real_difference"][rule]
        ours = " class='ours'" if rule.startswith("peekguard") else ""
        rows += f"<tr{ours}><th scope='row'>{rule if ours or rule.startswith('p <') else rule[0].upper() + rule[1:]}</th><td data-h='False alarms'>{100 * null['called']:.1f}%</td><td data-h='Real differences found'>{100 * true['called']:.0f}%</td><td data-h='ASOS calls that did not hold'>{r['not_held']} of {r['called']}</td></tr>"
    rows = rows.replace("p < 0", "p &lt; 0")
    page = (files("peekguard") / "page.html").read_text(encoding="utf-8")
    fill = {"FOOLED": str(peek["not_held"]), "CALLED": str(peek["called"]), "OTHER": str(peek["other_side"]), "SERIES": str(len(tests)), "EXPERIMENTS": str(len({k[0] for k in tests})), "SAFEBAD": str(safe["not_held"]), "SAFECALLED": str(safe["called"]), "ROWS": rows,
            "STAR": star["n"], "TESTS": json.dumps(pack, separators=(",", ":"))}
    for k, v in fill.items():
        page = page.replace("{{" + k + "}}", v)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"\nWrote {out}")
    return 0

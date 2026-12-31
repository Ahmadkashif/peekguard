"""peekguard: replay an A/B test, see when an early stop would have fooled you, and get a safe stopping rule."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

from .data import BadTable, asos, read
from .rules import Look, clock, first, open_limits, p_value, peeking, planned_limits


def replay(looks: list[Look], end: float | None = None) -> dict:
    """Everything the report needs. `end` is the planned last day. Looks after it are left out."""
    late = [x for x in looks if end is not None and x.day > end + 1e-9]
    looks = [x for x in looks if x not in late]
    if not looks:
        raise BadTable(f"there is no look up to day {end:g}")
    v, z = clock(np.array([x.v for x in looks])), np.array([x.z for x in looks])
    limits = planned_limits(v, np.array([x.day / end for x in looks])) if end is not None else open_limits(v)
    peek, safe = first(z, peeking(v, None)), first(z, limits)
    last = len(looks) - 1
    return {"end": end, "left_out": len(late), "looks": [{"day": x.day, "difference": x.diff, "error": x.error, "z": x.z, "p": p_value(x.z), "limit_z": None if math.isinf(m) else float(m), "limit_p": 0.0 if math.isinf(m) else p_value(m)} for x, m in zip(looks, limits)],
            "first_p05": peek, "first_safe": safe, "finished": end is not None and looks[-1].day >= end - 1e-9,
            "fooled": peek is not None and peek != last and not (p_value(z[last]) < 0.05 and z[peek] * z[last] > 0), "smallest": min(min(x.count_c, x.count_t) for x in looks)}


def small(p: float) -> str:
    return "below 0.0001" if p < 0.0001 else f"{p:.4f}" if p < 0.01 else f"{p:.3f}"


def report(r: dict) -> str:
    looks, last = r["looks"], r["looks"][-1]
    lines = ["   day   difference         p   safe to stop when p is under"]
    show = range(len(looks)) if len(looks) <= 24 else sorted({*range(0, len(looks), math.ceil(len(looks) / 18)), len(looks) - 1, *(i for i in (r["first_p05"], r["first_safe"]) if i is not None)})
    for i in show:
        x = looks[i]
        mark = "  <- first p < 0.05" if i == r["first_p05"] else ""
        mark += "  <- first safe stop" if i == r["first_safe"] else ""
        lines.append(f"{x['day']:6g} {x['difference']:+12.5g} {x['p']:9.4f}   {small(x['limit_p'])}{mark}")
    side = lambda x: "higher" if x["difference"] > 0 else "lower"
    lines.append("")
    if r["first_p05"] is None:
        lines.append("p never went under 0.05, so there was no early stop to regret.")
    else:
        x = looks[r["first_p05"]]
        tail = f"At the last look, day {last['day']:g}, p is {small(last['p'])} and the new version is {side(last)}."
        lines.append(f"A peeker stops on day {x['day']:g} and says the new version is {side(x)} (p {small(x['p'])}). {tail}" + (" The early result did not hold." if r["fooled"] else "" if r["first_p05"] == len(looks) - 1 else " The early result held."))
    kind = f"for a test planned to end on day {r['end']:g}" if r["end"] is not None else "for a test with no planned end"
    if r["first_safe"] is not None:
        x = looks[r["first_safe"]]
        lines.append(f"Safe rule {kind}: STOP was allowed from day {x['day']:g}. The new version is {side(x)}.")
    elif r["finished"]:
        lines.append(f"Safe rule {kind}: the test is over and shows NO CLEAR DIFFERENCE. That does not prove there is none.")
    else:
        lines.append(f"Safe rule {kind}: KEEP GOING. Now p is {small(last['p'])}, and a stop needs it under {small(last['limit_p'])}.")
    if r["left_out"]:
        lines.append(f"{r['left_out']} looks after the planned end were left out. Adding time after the end breaks the rule.")
    if r["smallest"] < 100:
        lines.append("Some looks have fewer than 100 people on a side. The sums are rough there.")
    return "\n".join(lines)


def odds(looks: int, tests: int = 20000) -> dict[str, float]:
    """The chance of a false alarm with evenly spaced looks, from simulated tests with no difference."""
    v = np.arange(1, looks + 1.0)
    z = np.cumsum(np.random.default_rng(1).normal(size=(tests, looks)), 1) / np.sqrt(v)
    return {name: float((np.abs(z) >= limits).any(1).mean()) for name, limits in (("stop at the first p < 0.05", peeking(v, None)), ("safe rule, planned end", planned_limits(v, v / looks)), ("safe rule, no planned end", open_limits(v)))}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="peekguard", description=__doc__)
    sub = p.add_subparsers(dest="do", required=True)
    r = sub.add_parser("replay", help="replay a test look by look and say whether it is safe to stop")
    r.add_argument("file", nargs="?", type=Path, help="a .csv with one row per look and totals so far")
    r.add_argument("--asos", metavar="TEST", help="one of the ASOS tests in this repo instead, as experiment/variant/metric, such as 036afc/2/1")
    r.add_argument("--end", type=float, metavar="DAY", help="the last day you planned before the start. Without it, the rule for open-ended tests is used, which is stricter")
    r.add_argument("--json", action="store_true")
    o = sub.add_parser("odds", help="how often a test with no difference fools someone who looks N times")
    o.add_argument("looks", type=int)
    d = sub.add_parser("demo", help="replay the ASOS tests and write demo/index.html")
    d.add_argument("--out", type=Path, default=Path("demo/index.html"))
    a = p.parse_args(argv)
    try:
        if a.do == "replay":
            if (a.file is None) == (a.asos is None):
                raise BadTable("give a file or --asos, one of the two")
            if a.end is not None and not a.end > 0:
                raise BadTable("--end must be a day above zero")
            if a.asos:
                looks = asos().get(tuple(a.asos.split("/")))
                if looks is None:
                    raise BadTable(f"there is no ASOS test {a.asos}")
            else:
                looks = read(a.file)
            result = replay(looks, a.end)
            print(json.dumps(result, indent=1) if a.json else report(result))
            return 0
        if a.do == "odds":
            if not 1 <= a.looks <= 500:
                raise BadTable("give a number of looks from 1 to 500")
            print(f"A test with no real difference, looked at {a.looks} times (20,000 simulated tests):")
            for name, share in odds(a.looks).items():
                print(f"  {name:28} false alarm in {100 * share:4.1f}% of tests")
            return 0
    except (BadTable, OSError) as problem:
        print(f"peekguard: {problem}", file=sys.stderr)
        return 2
    from .demo import run
    return run(a.out)


if __name__ == "__main__":
    sys.exit(main())

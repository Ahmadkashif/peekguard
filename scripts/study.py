"""Run the whole study and save src/peekguard/results.json. About two minutes. Run it with --design first: that never touches the held-out half."""
import json
import sys
from pathlib import Path

import numpy as np

from peekguard.rules import OPEN_SCALE
from peekguard.study import choose_scale, people, real, series, simulated

rng = np.random.default_rng(98)
scales = choose_scale(rng)
print("real differences found, by scale:", {k: round(float(v), 4) for k, v in scales.items()})
if "--design" in sys.argv:
    print("design half, real tests:")
    for rule, r in real(series("design")).items():
        print(f"  {rule:42} called {r['called']:3}  not held {r['not_held']:3}  time {r['time']:.2f}")
    sys.exit()
test = series("held out")
out = {
    "scale": {"chosen": OPEN_SCALE, "found": scales},
    "held_out": {"experiments": len({k[0] for k in test}), "series": len(test), "looks": sum(map(len, test.values()))},
    "no_difference": simulated(rng, test, 0),
    "real_difference": simulated(rng, test, 2.8),
    "returning_people_no_difference": people(rng),
    "asos_held_out": real(test, rng, 2000),
    "asos_all": real(series()),
}
(Path(__file__).resolve().parents[1] / "src/peekguard/results.json").write_text(json.dumps(out, indent=1) + "\n")
for name in ("no_difference", "real_difference"):
    print(name)
    for rule, r in out[name].items():
        print(f"  {rule:42} called {r['called']:.3f}  wrong side {r['wrong_side']:.4f}  time {r['time']:.2f}")
print("returning people", {k: round(v, 3) for k, v in out["returning_people_no_difference"].items()})
for name in ("asos_held_out", "asos_all"):
    print(name)
    for rule, r in out[name].items():
        print(f"  {rule:42}", r)

"""How often each stopping rule is fooled: on simulated tests, where the truth is known, and on the ASOS tests."""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np

from .data import Key, asos, held_out
from .rules import RULES, Look, first, open_limits, three_in_a_row, clock

THREE = "three looks in a row with p < 0.05"
LEAST = 5  # looks a series needs to count


def series(part: str = "all") -> dict[Key, list[Look]]:
    return {k: s for k, s in asos().items() if len(s) >= LEAST and (part == "all" or held_out(k[0]) == (part == "held out"))}


def schedule(looks: list[Look]) -> tuple[np.ndarray, np.ndarray]:
    return clock(np.array([x.v for x in looks])), np.array([x.day / looks[-1].day for x in looks])


def simulate(rng, v: np.ndarray, end_z: float, n: int) -> np.ndarray:
    """z at every look for n made-up tests with these look times. end_z is the average z at the end: 0 is no difference."""
    steps = rng.normal(size=(n, len(v))) * np.sqrt(np.diff(v, prepend=0))
    return (np.cumsum(steps, 1) + end_z * v / np.sqrt(v[-1])) / np.sqrt(v)


def choose_scale(rng, scales=(0.5, 1, 2, 4, 8, 16, 32, 64, 128), n: int = 400) -> dict[int, float]:
    """On the design half's look times: how many real differences the open rule finds, for each scale."""
    found = Counter()
    todo = series("design")
    for looks in todo.values():
        v, _ = schedule(looks)
        z = np.abs(simulate(rng, v, 2.8, n))
        for s in scales:
            found[s] += (z >= open_limits(v, scale=s)).any(1).mean()
    return {s: found[s] / len(todo) for s in scales}


def simulated(rng, todo: dict[Key, list[Look]], end_z: float, n: int = 1000) -> dict[str, dict[str, float]]:
    """Per rule: the share of tests called, called for the wrong side, and the average share of the test that was run."""
    out = {r: np.zeros(3) for r in [*RULES, THREE]}
    for looks in todo.values():
        v, share = schedule(looks)
        z = simulate(rng, v, end_z, n)
        for rule in out:
            if rule == THREE:
                at = np.array([-1 if (i := three_in_a_row(row)) is None else i for row in z])
            else:
                hit = np.abs(z) >= RULES[rule](v, share)
                at = np.where(hit.any(1), hit.argmax(1), -1)
            called = at >= 0
            out[rule] += called.mean(), (called & (z[np.arange(n), at] < 0)).mean(), np.where(called, share[at], 1).mean()
    return {r: dict(zip(("called", "wrong_side", "time"), (x / len(todo)).tolist())) for r, x in out.items()}


def people(rng, tests: int = 2000, users: int = 2000, days: int = 30) -> dict[str, float]:
    """Synthetic. False alarms when people come back: some buy often, most don't, and each day adds to the same person's total."""
    z, v = np.empty((tests, days)), np.empty((tests, days))
    for t in range(tests):
        arrive = rng.integers(0, days, (2, users))
        rate = rng.gamma(0.3, 0.5, (2, users))
        buys = rng.poisson(rate[..., None] * (np.arange(days) >= arrive[..., None])).cumsum(2)
        for d in range(days):
            looks = [buys[a, arrive[a] <= d, d] for a in (0, 1)]
            c, x = looks
            look = Look(d + 1, len(c), len(x), c.mean(), x.mean(), c.var(), x.var())
            z[t, d], v[t, d] = look.z, look.v
    share = np.arange(1, days + 1) / days
    return {r: float(np.mean([first(z[t], f(clock(v[t]), share)) is not None for t in range(tests)])) for r, f in RULES.items()}


def calls(looks: list[Look]) -> dict[str, int | None]:
    v, share = schedule(looks)
    z = np.array([x.z for x in looks])
    return {**{r: first(z, f(v, share)) for r, f in RULES.items()}, THREE: three_in_a_row(z)}


def real(todo: dict[Key, list[Look]], rng=None, draws: int = 0) -> dict[str, dict]:
    """The real tests. An early call "holds" when the end of the test has p < 0.05 on the same side.

    The end is not the truth. It is only the best look there is.
    """
    per: dict[str, dict[str, Counter]] = {r: defaultdict(Counter) for r in [*RULES, THREE]}
    for (experiment, _, _), looks in todo.items():
        end = looks[-1].z
        sure = abs(end) >= 1.959964
        for rule, at in calls(looks).items():
            c = per[rule][experiment]
            c["series"] += 1
            c["end"] += sure
            if at is not None:
                holds = sure and looks[at].z * end > 0
                c["called"] += 1
                c["held"] += holds
                c["flipped"] += looks[at].z * end < 0
                c["time"] += looks[at].day / looks[-1].day
            else:
                c["time"] += 1
    out = {}
    for rule, groups in per.items():
        total = sum(groups.values(), Counter())
        out[rule] = {"series": total["series"], "called": total["called"], "held": total["held"], "not_held": total["called"] - total["held"], "other_side": total["flipped"], "at_the_end": total["end"], "time": total["time"] / total["series"]}
        if draws:
            names, shares = sorted(groups), []
            for _ in range(draws):
                pick = [groups[names[i]] for i in rng.integers(0, len(names), len(names))]
                called = sum(c["called"] for c in pick)
                if called:
                    shares.append(1 - sum(c["held"] for c in pick) / called)
            out[rule]["not_held_range"] = [float(q) for q in np.quantile(shares, [0.025, 0.975])]
    return out

"""Stopping rules for an A/B test that is looked at many times.

Everything works on two numbers per look. z is the difference between the two arms, in standard errors.
v is the variance of the difference between the two TOTALS (not the averages). v only grows while the test runs,
also when people come back and their numbers grow, so it is the test's own clock.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

N = NormalDist()
ALPHA = 0.05
OPEN_SCALE = 2.0  # chosen on simulated tests with the design half's look times, see scripts/study.py


@dataclass(frozen=True)
class Look:
    day: float
    count_c: float
    count_t: float
    mean_c: float
    mean_t: float
    variance_c: float
    variance_t: float

    @property
    def diff(self) -> float:
        return self.mean_t - self.mean_c

    @property
    def error(self) -> float:
        return math.sqrt(self.variance_c / self.count_c + self.variance_t / self.count_t)

    @property
    def z(self) -> float:
        return self.diff / self.error

    @property
    def v(self) -> float:
        people = self.count_c * self.count_t / (self.count_c + self.count_t)
        return (people * self.error) ** 2


def p_value(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


def clock(v: np.ndarray) -> np.ndarray:
    """v can wobble by a hair between looks. The clock never runs backwards."""
    return np.maximum.accumulate(np.asarray(v, float))


def spent(share: np.ndarray, alpha: float = ALPHA) -> np.ndarray:
    """How much of the false alarm budget may be used up by this share of the planned test: almost none early."""
    share = np.clip(np.asarray(share, float), 1e-9, 1)
    edge = N.inv_cdf(1 - alpha / 4)
    return np.array([2 * math.erfc(edge / math.sqrt(2 * s)) for s in share])


GRID, WIDTH = 150, 6  # steps for one standard error at the last look, and the reach on each side


def planned_limits(v: np.ndarray, share: np.ndarray, alpha: float = ALPHA) -> np.ndarray:
    """The z needed at each look so that all looks together give a false alarm with chance alpha.

    Lan and DeMets' spending method, with their O'Brien-Fleming type of budget. It follows the chance of every value of the running total, look by look,
    and leaves out the tests that were already stopped.
    """
    v = clock(v)
    x = np.arange(-GRID * WIDTH, GRID * WIDTH + 1) / GRID  # running total, in standard errors of the last look
    h, w = 1 / GRID, v / v[-1]
    budget, limits, used, density, last = spent(share, alpha), [], 0.0, None, 0.0
    for wi, b in zip(w, budget):
        step = max(wi - last, (1.2 * h) ** 2)  # a tiny step is made a little larger, which only makes the limit stricter
        last = wi
        k = np.arange(-min(len(x) // 2, math.ceil(8 * math.sqrt(step) / h)), min(len(x) // 2, math.ceil(8 * math.sqrt(step) / h)) + 1) * h
        kernel = np.exp(-k * k / (2 * step))
        kernel /= kernel.sum()
        density = np.interp(x, k, kernel, 0, 0) if density is None else np.convolve(density, kernel, "same")
        room = b - used
        if room < 1e-12:
            limits.append(math.inf)
            continue
        tail = np.cumsum(density[::-1])[: len(x) // 2 + 1]  # chance of being in the cells from the right end up to here
        i = int(np.searchsorted(tail, room / 2))
        before = tail[i - 1] if i else 0.0
        part = (room / 2 - before) / density[-1 - i] if density[-1 - i] > 0 else 0.0
        edge = x[-1 - i] + h / 2 - part * h  # inside cell i
        limits.append(edge / math.sqrt(max(wi, 1e-12)))
        for cells, one in ((slice(len(x) - i, None), -1 - i), (slice(0, i), i)):
            density[cells] = 0
            density[one] *= 1 - part
        used = b
    return np.array(limits)


def open_limits(v: np.ndarray, alpha: float = ALPHA, scale: float = OPEN_SCALE) -> np.ndarray:
    """The z needed at each look when the test has no planned end. It holds for any number of looks.

    Robbins' normal mixture. `scale` says where the limit is lowest, counted in sizes of the first look.
    """
    v = clock(v)
    r = v[0] * scale
    return np.sqrt((v + r) / v * np.log((v + r) / (r * alpha**2)))


def first(z: np.ndarray, limits: np.ndarray) -> int | None:
    """The first look at which |z| reaches the limit."""
    hit = np.abs(z) >= limits
    return int(np.argmax(hit)) if hit.any() else None


# The simple rules that people use, for comparison. Each gives the z needed at every look.

def peeking(v, share, alpha=ALPHA):
    return np.full(len(v), N.inv_cdf(1 - alpha / 2))


def waiting(v, share, alpha=ALPHA):
    out = np.full(len(v), math.inf)
    out[-1] = N.inv_cdf(1 - alpha / 2)
    return out


def strict_early(v, share, alpha=ALPHA):
    """p < 0.001 before the end, p < 0.05 at the end (Haybittle and Peto)."""
    out = np.full(len(v), N.inv_cdf(1 - 0.0005))
    out[-1] = N.inv_cdf(1 - alpha / 2)
    return out


def divided(v, share, alpha=ALPHA):
    """0.05 divided by the number of planned looks (Bonferroni)."""
    return np.full(len(v), N.inv_cdf(1 - alpha / 2 / len(v)))


RULES = {
    "stop at the first p < 0.05": peeking,
    "wait for the planned end": waiting,
    "p < 0.001 before the end, 0.05 at the end": strict_early,
    "0.05 divided by the number of looks": divided,
    "peekguard, planned end": lambda v, share, alpha=ALPHA: planned_limits(v, share, alpha),
    "peekguard, no planned end": lambda v, share, alpha=ALPHA: open_limits(v, alpha),
}


def three_in_a_row(z: np.ndarray, alpha: float = ALPHA) -> int | None:
    """A habit, not a limit: stop after three looks in a row with p < 0.05 on the same side."""
    edge = N.inv_cdf(1 - alpha / 2)
    side = np.where(np.abs(z) >= edge, np.sign(z), 0)
    for i in range(2, len(z)):
        if side[i] != 0 and side[i] == side[i - 1] == side[i - 2]:
            return i
    return None

"""Read test results: the ASOS experiments in this repo, or your own table."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
from collections import defaultdict
from importlib.resources import files
from pathlib import Path

from .rules import Look

FIELDS = ("count_c", "count_t", "mean_c", "mean_t", "variance_c", "variance_t")
Key = tuple[str, str, str]  # experiment, variant, metric


def asos() -> dict[Key, list[Look]]:
    """Every series, with looks that lack a number or have no spread left out."""
    text = gzip.decompress((files("peekguard") / "asos.csv.gz").read_bytes()).decode()
    out: dict[Key, list[Look]] = defaultdict(list)
    for r in csv.DictReader(io.StringIO(text)):
        if all(r[f] for f in FIELDS) and float(r["variance_c"]) + float(r["variance_t"]) > 0:
            out[r["experiment_id"], r["variant_id"], r["metric_id"]].append(Look(float(r["time_since_start"]), *(float(r[f]) for f in FIELDS)))
    return dict(out)


def held_out(experiment: str) -> bool:
    """Half of the experiments, picked by a hash of the name, were kept for the score."""
    return hashlib.sha256(experiment.encode()).digest()[0] % 2 == 1


class BadTable(Exception):
    pass


def read(path: Path) -> list[Look]:
    """A table with one row per look and totals so far. Either averages and variances, or people and conversions."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        heads = {(h or "").strip().lower(): h for h in rows.fieldnames or []}
        simple = ("count_c", "count_t", "conversions_c", "conversions_t")
        if "day" not in heads or not (all(h in heads for h in FIELDS) or all(h in heads for h in simple)):
            raise BadTable(f"{path}: needs the columns day, {', '.join(simple)}; or day, {', '.join(FIELDS)}")
        out: list[Look] = []
        for n, r in enumerate(rows, 2):
            try:
                get = lambda h: float(r[heads[h]])
                if all(h in heads for h in FIELDS):
                    look = Look(get("day"), *(get(h) for h in FIELDS))
                else:
                    nc, nt, xc, xt = (get(h) for h in simple)
                    if not (0 <= xc <= nc and 0 <= xt <= nt):
                        raise BadTable(f"{path}, line {n}: more conversions than people")
                    a, b = xc / nc, xt / nt
                    look = Look(get("day"), nc, nt, a, b, a * (1 - a), b * (1 - b))
            except (TypeError, ValueError, ZeroDivisionError):
                raise BadTable(f"{path}, line {n}: a number is missing or zero") from None
            if min(look.count_c, look.count_t) < 1 or min(look.variance_c, look.variance_t) < 0:
                raise BadTable(f"{path}, line {n}: counts must be 1 or more and variances can't be below zero")
            if out and look.day <= out[-1].day:
                raise BadTable(f"{path}, line {n}: the days must go up")
            if out and (look.count_c < out[-1].count_c or look.count_t < out[-1].count_t):
                raise BadTable(f"{path}, line {n}: the counts went down. The table needs totals so far, not the numbers of each day")
            if look.variance_c + look.variance_t == 0:
                continue  # nothing has happened yet
            out.append(look)
    if not out:
        raise BadTable(f"{path}: no look has any results yet")
    return out

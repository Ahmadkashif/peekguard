import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from peekguard.cli import main, odds, replay
from peekguard.data import BadTable, asos, held_out, read
from peekguard.rules import Look, clock, open_limits, p_value, peeking, planned_limits
from peekguard.study import people, real, series, simulate, simulated

ROOT = Path(__file__).resolve().parents[1]
RESULTS = json.loads((ROOT / "src/peekguard/results.json").read_text())


def table(tmp_path, text):
    f = tmp_path / "t.csv"
    f.write_text(text)
    return f


# 1. The limits are right

def test_limits_match_the_published_table():
    """Five even looks, 0.05 on two sides, Lan-DeMets O'Brien-Fleming: the values found in textbooks and other software."""
    v = np.arange(1, 6.0)
    assert planned_limits(v, v / 5) == pytest.approx([4.877, 3.357, 2.680, 2.290, 2.031], abs=0.003)


def test_one_look_is_the_ordinary_test():
    assert planned_limits(np.array([7.0]), np.array([1.0]))[0] == pytest.approx(1.96, abs=0.002)


@pytest.mark.parametrize("looks", [3, 20, 130])
def test_false_alarms_stay_at_five_percent_with_uneven_looks(looks):
    rng = np.random.default_rng(looks)
    v = np.cumsum(rng.exponential(size=looks) ** 2 + 1e-4)
    z = np.abs(simulate(rng, v, 0, 40000))
    planned = (z >= planned_limits(v, np.arange(1, looks + 1) / looks)).any(1).mean()
    assert 0.045 < planned < 0.054
    assert (z >= open_limits(v)).any(1).mean() < 0.05
    if looks > 3:
        assert (z >= peeking(v, None)).any(1).mean() > 0.2


def test_open_rule_holds_for_thousands_of_looks():
    rng = np.random.default_rng(3)
    v = np.geomspace(1, 1e6, 3000)
    assert (np.abs(simulate(rng, v, 0, 4000)) >= open_limits(v)).any(1).mean() < 0.06


def test_people_who_come_back_do_not_break_it():
    r = people(np.random.default_rng(5), tests=400, users=2000)
    assert r["stop at the first p < 0.05"] > 0.15
    assert r["peekguard, planned end"] < 0.075 and r["peekguard, no planned end"] < 0.05


def test_limit_does_not_change_when_later_looks_arrive():
    v = np.cumsum(np.linspace(1, 3, 30))
    share = np.arange(1, 31) / 30
    whole = planned_limits(v, share)
    for n in (12, 20, 29):
        assert planned_limits(v[:n], share[:n])[-1] == pytest.approx(whole[n - 1], abs=0.01)


# 2. Replaying one test

def test_replay_of_a_real_test_that_fools(capsys):
    assert main(["replay", "--asos", "530a76/1/3", "--end", "54"]) == 0
    out = capsys.readouterr().out
    assert "did not hold" in out and "NO CLEAR DIFFERENCE" in out


def test_conversions_and_averages_give_the_same(tmp_path):
    a = read(table(tmp_path, "day,count_c,count_t,conversions_c,conversions_t\n1,1000,1000,100,130\n2,2000,2000,200,215\n"))
    b = read(table(tmp_path, "day,count_c,count_t,mean_c,mean_t,variance_c,variance_t\n1,1000,1000,0.1,0.13,0.09,0.1131\n2,2000,2000,0.1,0.1075,0.09,0.09594375\n"))
    assert [x.z for x in a] == pytest.approx([x.z for x in b])
    r = replay(a, 10)
    assert r["first_p05"] == 0 and r["first_safe"] is None and r["fooled"] and not r["finished"]


def test_verdicts(tmp_path, capsys):
    f = table(tmp_path, "day,count_c,count_t,conversions_c,conversions_t\n1,1000,1000,100,130\n2,2000,2000,200,215\n")
    main(["replay", str(f), "--end", "10"])
    assert "KEEP GOING" in capsys.readouterr().out
    f = table(tmp_path, "day,count_c,count_t,conversions_c,conversions_t\n1,1000,1000,100,130\n5,5000,5000,500,800\n")
    main(["replay", str(f), "--end", "10"])
    assert "STOP was allowed from day 5" in capsys.readouterr().out
    main(["replay", str(f)])
    assert "no planned end: STOP was allowed from day 5" in capsys.readouterr().out


def test_looks_after_the_planned_end_do_not_count(tmp_path):
    f = table(tmp_path, "day,count_c,count_t,conversions_c,conversions_t\n5,5000,5000,500,510\n10,9000,9000,900,930\n20,90000,90000,9000,9900\n")
    r = replay(read(f), 10)
    assert r["left_out"] == 1 and r["first_safe"] is None and r["finished"]


# 3. Bad tables are refused, not guessed

@pytest.mark.parametrize("text,word", [
    ("date,a\n1,2\n", "needs the columns"),
    ("day,count_c,count_t,conversions_c,conversions_t\n", "no look"),
    ("day,count_c,count_t,conversions_c,conversions_t\n1,100,100,5,6\n2,90,120,5,6\n", "went down"),
    ("day,count_c,count_t,conversions_c,conversions_t\n2,100,100,5,6\n1,200,200,5,6\n", "days must go up"),
    ("day,count_c,count_t,conversions_c,conversions_t\n1,100,100,5,101\n", "more conversions"),
    ("day,count_c,count_t,conversions_c,conversions_t\n1,100,,5,6\n", "missing"),
    ("day,count_c,count_t,conversions_c,conversions_t\n1,0,10,0,6\n", "missing or zero"),
])
def test_bad_tables(tmp_path, text, word):
    with pytest.raises(BadTable, match=word):
        read(table(tmp_path, text))


def test_command_line_errors(tmp_path, capsys):
    assert main(["replay"]) == 2 and main(["replay", "--asos", "a/b/c"]) == 2 and main(["replay", str(tmp_path / "no.csv")]) == 2 and main(["odds", "0"]) == 2
    assert main(["odds", "14"]) == 0 and "21.4%" in capsys.readouterr().out


def test_a_clock_that_wobbles_never_runs_back():
    assert clock(np.array([1, 3, 2.9, 4])).tolist() == [1, 3, 3, 4]


def test_difference_and_p():
    x = Look(1, 100, 400, 1.0, 1.5, 4.0, 4.0)
    assert x.z == pytest.approx(0.5 / math.sqrt(0.05)) and p_value(1.959964) == pytest.approx(0.05, abs=1e-6)


# 4. The study

def test_data_and_split():
    assert len(asos()) == 381 and len(series()) == 354
    design, test = {k[0] for k in series("design")}, {k[0] for k in series("held out")}
    assert not design & test and all(map(held_out, test))


def test_published_real_results_come_from_this_code():
    test = series("held out")
    got = real(test)
    for rule, r in got.items():
        for k, x in r.items():
            assert RESULTS["asos_held_out"][rule][k] == pytest.approx(x), (rule, k)
    assert got["stop at the first p < 0.05"]["not_held"] == 71


def test_published_simulation_can_be_had_again():
    r = simulated(np.random.default_rng(1), series("held out"), 0, 200)
    for rule, x in r.items():
        assert x["called"] == pytest.approx(RESULTS["no_difference"][rule]["called"], abs=0.012), rule


# 5. The demo

def test_demo_page(tmp_path):
    assert main(["demo", "--out", str(tmp_path / "i.html")]) == 0
    page = (tmp_path / "i.html").read_text(encoding="utf-8")
    assert "{{" not in page.split("<script>")[0] and "CC BY 4.0" in page
    assert not re.search(r"(src|href)=[\"']?http|@import|fetch\(", page)
    assert odds(1)["stop at the first p < 0.05"] == pytest.approx(0.05, abs=0.005)

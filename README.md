# peekguard

If you check an A/B test every day and stop the moment it looks good, you often fool yourself. peekguard replays a test, shows when an early stop would have been wrong, and tells you when it is safe to stop.

![The demo page: 71 of 123 early results are gone by the end](demo/screenshot.png)

## Quick start

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv run peekguard demo                           # replays the real tests, writes demo/index.html
uv run peekguard replay mytest.csv --end 28     # planned to end on day 28
uv run peekguard replay mytest.csv              # no planned end
uv run peekguard odds 14                        # how often 14 looks fool you
```

```text
A peeker stops on day 6 and says the new version is lower (p 0.035). At the last look, day 54, p is 0.585 and the new version is higher. The early result did not hold.
Safe rule for a test planned to end on day 54: the test is over and shows NO CLEAR DIFFERENCE. That does not prove there is none.
```

The table has one row per look, with totals so far: `day, count_c, count_t, conversions_c, conversions_t`. `c` is the old version, `t` the new one. For amounts such as money, use `mean_c, mean_t, variance_c, variance_t` in place of the conversions.

## How it works

- **With a planned end** (`--end`): the whole test has a false alarm budget of 5%. Early looks may use almost none of it, later looks more. This is Lan and DeMets' spending method with their O'Brien-Fleming type of budget. The limit takes into account that each look shares its people with the looks before.
- **Without a planned end:** a stricter limit that holds however long you go on (Robbins' normal mixture).
- **The clock:** people come back, and their totals grow. So the sums use the variance of the running total, not the number of people.

There is no language model and no training. One number, the scale of the open-ended limit, was picked on the design half.

## Measured results

The 78 experiments were split in two by a hash of their names. 38 experiments with 197 result series (5 or more looks each) were kept aside and scored once. An earlier look at the plain "first p < 0.05" count had used all of them.

| Rule | False alarms, no difference (synthetic) | Real differences found (synthetic) | ASOS calls that did not hold |
|---|---|---|---|
| Stop at the first p < 0.05 | 31.5% | 90% | 71 of 123 |
| Three looks in a row with p < 0.05 | 18.2% | 84% | 32 of 79 |
| 0.05 divided by the number of looks | 1.1% | 40% | 18 of 48 |
| p < 0.001 before the end, 0.05 at the end | 5.7% | 80% | 17 of 70 |
| **peekguard, planned end** | **5.0%** | **77%** | **25 of 76** |
| **peekguard, no planned end** | **1.6%** | **47%** | **20 of 52** |

- **Synthetic columns:** 1,000 simulated tests for each of the 197 look schedules. The real difference is one that a single look at the end finds 80% of the time.
- **ASOS column:** a call holds when the last look has p < 0.05 on the same side. For the first rule the share that did not hold is 58%. Drawing the 38 experiments again and again gives 46% to 69%.
- **The simple 0.001 rule does about as well.** It finds slightly more, and fewer of its ASOS calls fail to hold. peekguard keeps to 5% (against 5.7%) and stops earlier when there is a real difference: after 76% of the planned time on average, against 85%. If you want a rule you can remember, use that one.
- **No planned end costs a lot.** It finds 47% of the differences. Plan an end if you can.
- **When people come back** (2,000 simulated tests with 30 daily looks, synthetic): 25.3% false alarms for the first p < 0.05, 3.2% with a planned end, 0.5% without.
- **The limits** match the published table for five even looks: 4.877, 3.357, 2.680, 2.290, 2.031.

Run it again with `uv run python scripts/study.py`. The numbers are in [`src/peekguard/results.json`](src/peekguard/results.json).

## Limits

- **The last look is not the truth.** Nobody knows which ASOS differences were real. An effect can also be real early and fade.
- A safe rule limits false alarms. It doesn't make the measured size right: results from early stops are too large on average.
- The ASOS file doesn't say how long each test was planned to run. The replay uses the last day in the file.
- Series from one experiment are related: up to four metrics, and sometimes several variants. 197 series are not 197 separate tests.
- Each metric is judged alone. If you watch four, you have four chances of a false alarm.
- Set `--end` before the test starts. If you move it after seeing results, the 5% no longer holds.
- The sums need a fair number of people: about 100 or more on each side, and more when few of them buy.

## Data source

ASOS Digital Experiments Dataset, https://osf.io/64jsb/, CC BY 4.0, by C. H. Bryan Liu, Ângelo Cardoso, Paul Couturier and Emma J. McCoy ("Datasets for Online Controlled Experiments", 2021, https://arxiv.org/abs/2111.10198). See [DATA_LICENSES.md](DATA_LICENSES.md). ASOS did not take part in this project.

Code: MIT.

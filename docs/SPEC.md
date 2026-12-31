# peekguard: what it must do

**For:** anyone who runs A/B tests and looks at the results before the end.

**Problem:** the usual p-value is right for one look at the planned end. Looking every day and stopping at the first p < 0.05 gives far more false alarms than 5%.

## Acceptance criteria

1. It gives a limit for every look that keeps false alarms at 5% over the whole test, with uneven looks, with a planned end or without one. The limits match a published table.
2. Given one test's running totals, it shows the day a peeker would stop, whether that result held at the last look, and the first safe day to stop or "keep going".
3. It refuses tables it can't trust: daily numbers instead of totals, days out of order, missing numbers.
4. It measures how often each rule is fooled on 78 real ASOS experiments and on simulated tests, next to simple rules. Half of the experiments are kept aside for the score.
5. `peekguard demo` runs offline in under 60 seconds and writes one page that works without a network.

## Out of scope

- Planning how long a test must run.
- Testing many metrics or variants at once. Each one is judged alone.
- Proving that two versions are equal.

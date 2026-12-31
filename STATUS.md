# Status

**Done.** Tests: `26 passed`. Demo: `uv run peekguard demo` (about 6 seconds, offline).

| Criterion | Evidence |
|---|---|
| 1. Right limits | `test_limits_match_the_published_table`, `test_false_alarms_stay_at_five_percent_with_uneven_looks`, `test_open_rule_holds_for_thousands_of_looks`, `test_people_who_come_back_do_not_break_it` |
| 2. One test | `test_replay_of_a_real_test_that_fools`, `test_verdicts`, `test_looks_after_the_planned_end_do_not_count` |
| 3. Bad tables | `test_bad_tables` (7 cases) |
| 4. Study | `src/peekguard/results.json`, `test_published_real_results_come_from_this_code`, `test_published_simulation_can_be_had_again` |
| 5. Demo | `test_demo_page` |

## Known gaps

- The simple rule "p < 0.001 before the end, 0.05 at the end" does about as well.
- The last look stands in for the truth on the real tests.
- No correction for many metrics.

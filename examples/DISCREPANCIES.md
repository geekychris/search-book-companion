# Discrepancies between the book and the examples

Places where running a listing's code on the book's stated inputs does not give the value the
book prints. The scripts print the actual value and do not assert the book's.

| File | Section | Book value | Actual value | Note |
|---|---|---|---|---|
| `examples/ch10-matching-graphs-standing/fellegi_sunter_decision.py` | Entity resolution > Thresholds, review bands, and asymmetric costs (listing comment and table, pair P1) | W = 15.35 | W = 15.3552, printed by the listing's `round(w, 2)` as 15.36 | The book appears to have added per-field weights that were already rounded. P(match) 0.995 and the decision "match" agree. |
| `examples/ch10-matching-graphs-standing/fellegi_sunter_decision.py` | Same section, table row P2 | W = −6.36 | W = −6.3515, rounds to −6.35 | Same cause. The decision "reject" agrees. |
| `examples/ch15-retrieval-experiments/paired_tests.py` | Statistical significance and power > Paired tests on per-query differences | mean of system B = 0.668 | 8.01 / 12 = 0.6675, printed as 0.667 (round-half-to-even on the binary float) | A rounding convention only. Every other stated value (t = 3.21, CI [0.023, 0.124], 74 of 4,096 sign assignments, bootstrap CI [0.029, 0.117]) matches. |
| `examples/appendix-c-postings-facets/leapfrog_conjunction.py` | Iterator mechanics > A rare part number against a common term (scaled segment) | 39 blocks decoded, 74 advance calls, 6 matches | 39 blocks decoded, 76 advance calls, 4 matches | Not an error in the book: its figures come from a seed-17 draw in a generator (`appE_common.scaled_case`) that is not published, and Python's `random.Random(17)` gives a different draw. The expected occupancy (38.4 of 469 blocks) matches and is asserted. The book's small worked example (`a17-004 AND valve` = {1, 3} after 2 advances) matches exactly. |

Book-internal inconsistency found while building the corpus (not an example output):

| Where | Book says | Also says | What the corpus does |
|---|---|---|---|
| `introduction.adoc` (D3) vs `ch01-corpus.adoc` (Shingling and resemblance) | SB-113 rev C "never uses the words _cold_ or _fail_" | The shingling example's rev C line is "replace the a17-004 heater seal before restart after cold soak below minus 20 c" | Follows the introduction. `examples/ch01-corpus/minhash.py` uses the chapter's two lines as given. |

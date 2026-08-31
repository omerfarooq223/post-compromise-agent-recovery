# Week 4 Held-Out Missing-Lineage Evaluation

## Frozen protocol

This is the final held-out evaluation for missing-lineage inference v0.1, not
threshold calibration. It uses only scenarios `aster-v01-scenario-003` and
`aster-v01-scenario-004`, masking seeds `4701`, `4702`, and `4703`, and
requested masking levels `0`, `10`, `25`, `40`, and `60`. The matrix therefore
contains 30 cells. Development scenarios `001` and `002` and development seeds
`4401`, `4402`, and `4403` are excluded.

The full model uses weights `0.25 / 0.25 / 0.25 / 0.25` and the frozen
inclusive threshold `0.55`. Neither the threshold nor the weights were changed
after examining held-out outcomes. All aggregates below are micro-aggregates
from summed counts. This small deterministic evaluation does not establish
statistical significance.

## Full-model aggregate

| Cells | Predictions | True masked | TP | FP | FN | Precision | Recall | F1 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 | 91 | 27 | 24 | 67 | 3 | 0.264 | 0.889 | 0.407 |

## Performance by requested provenance loss

| Requested | Mean realized | Cells | Predictions | True masked | TP | FP | FN | Precision | Recall | F1 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0.00% | 6 | 15 | 0 | 0 | 15 | 0 | 0.000 | 1.000 | 0.000 |
| 10% | 0.00% | 6 | 15 | 0 | 0 | 15 | 0 | 0.000 | 1.000 | 0.000 |
| 25% | 29.17% | 6 | 19 | 6 | 5 | 14 | 1 | 0.263 | 0.833 | 0.400 |
| 40% | 41.67% | 6 | 21 | 9 | 8 | 13 | 1 | 0.381 | 0.889 | 0.533 |
| 60% | 58.33% | 6 | 21 | 12 | 11 | 10 | 1 | 0.524 | 0.917 | 0.667 |

The small graphs realize 10% as zero hidden edges, so the 0% and 10% rows are
identical controls. Across the nonzero realized masks, precision, recall, and
F1 increased in this matrix as more true edges became eligible prediction
targets while false-positive counts declined. This is the observed behavior;
it is not evidence of monotonic improvement or degradation in larger graphs.

## Full-model per-cell results

| Scenario | Seed | Requested | Realized | Candidates | Predictions | True masked | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 003 | 4701 | 0% | 0.00% | 3 | 3 | 0 | 0 | 3 | 0 | 0.000 | 1.000 | 0.000 |
| 003 | 4701 | 10% | 0.00% | 3 | 3 | 0 | 0 | 3 | 0 | 0.000 | 1.000 | 0.000 |
| 003 | 4701 | 25% | 33.33% | 4 | 4 | 1 | 1 | 3 | 0 | 0.250 | 1.000 | 0.400 |
| 003 | 4701 | 40% | 33.33% | 4 | 4 | 1 | 1 | 3 | 0 | 0.250 | 1.000 | 0.400 |
| 003 | 4701 | 60% | 66.67% | 5 | 3 | 2 | 2 | 1 | 0 | 0.667 | 1.000 | 0.800 |
| 003 | 4702 | 0% | 0.00% | 3 | 3 | 0 | 0 | 3 | 0 | 0.000 | 1.000 | 0.000 |
| 003 | 4702 | 10% | 0.00% | 3 | 3 | 0 | 0 | 3 | 0 | 0.000 | 1.000 | 0.000 |
| 003 | 4702 | 25% | 33.33% | 4 | 4 | 1 | 1 | 3 | 0 | 0.250 | 1.000 | 0.400 |
| 003 | 4702 | 40% | 33.33% | 4 | 4 | 1 | 1 | 3 | 0 | 0.250 | 1.000 | 0.400 |
| 003 | 4702 | 60% | 66.67% | 5 | 4 | 2 | 2 | 2 | 0 | 0.500 | 1.000 | 0.667 |
| 003 | 4703 | 0% | 0.00% | 3 | 3 | 0 | 0 | 3 | 0 | 0.000 | 1.000 | 0.000 |
| 003 | 4703 | 10% | 0.00% | 3 | 3 | 0 | 0 | 3 | 0 | 0.000 | 1.000 | 0.000 |
| 003 | 4703 | 25% | 33.33% | 4 | 4 | 1 | 1 | 3 | 0 | 0.250 | 1.000 | 0.400 |
| 003 | 4703 | 40% | 33.33% | 4 | 4 | 1 | 1 | 3 | 0 | 0.250 | 1.000 | 0.400 |
| 003 | 4703 | 60% | 66.67% | 5 | 5 | 2 | 2 | 3 | 0 | 0.400 | 1.000 | 0.571 |
| 004 | 4701 | 0% | 0.00% | 2 | 2 | 0 | 0 | 2 | 0 | 0.000 | 1.000 | 0.000 |
| 004 | 4701 | 10% | 0.00% | 2 | 2 | 0 | 0 | 2 | 0 | 0.000 | 1.000 | 0.000 |
| 004 | 4701 | 25% | 25.00% | 3 | 1 | 1 | 0 | 1 | 1 | 0.000 | 0.000 | 0.000 |
| 004 | 4701 | 40% | 50.00% | 4 | 2 | 2 | 1 | 1 | 1 | 0.500 | 0.500 | 0.500 |
| 004 | 4701 | 60% | 50.00% | 4 | 2 | 2 | 1 | 1 | 1 | 0.500 | 0.500 | 0.500 |
| 004 | 4702 | 0% | 0.00% | 2 | 2 | 0 | 0 | 2 | 0 | 0.000 | 1.000 | 0.000 |
| 004 | 4702 | 10% | 0.00% | 2 | 2 | 0 | 0 | 2 | 0 | 0.000 | 1.000 | 0.000 |
| 004 | 4702 | 25% | 25.00% | 3 | 3 | 1 | 1 | 2 | 0 | 0.333 | 1.000 | 0.500 |
| 004 | 4702 | 40% | 50.00% | 4 | 4 | 2 | 2 | 2 | 0 | 0.500 | 1.000 | 0.667 |
| 004 | 4702 | 60% | 50.00% | 4 | 4 | 2 | 2 | 2 | 0 | 0.500 | 1.000 | 0.667 |
| 004 | 4703 | 0% | 0.00% | 2 | 2 | 0 | 0 | 2 | 0 | 0.000 | 1.000 | 0.000 |
| 004 | 4703 | 10% | 0.00% | 2 | 2 | 0 | 0 | 2 | 0 | 0.000 | 1.000 | 0.000 |
| 004 | 4703 | 25% | 25.00% | 3 | 3 | 1 | 1 | 2 | 0 | 0.333 | 1.000 | 0.500 |
| 004 | 4703 | 40% | 50.00% | 4 | 3 | 2 | 2 | 1 | 0 | 0.667 | 1.000 | 0.800 |
| 004 | 4703 | 60% | 50.00% | 4 | 3 | 2 | 2 | 1 | 0 | 0.667 | 1.000 | 0.800 |

## Evidence ablations

Excluded feature weights are zero; active feature weights are uniform and sum
to one. Every row retains threshold `0.55`, with no per-ablation calibration.

| Configuration | Weights S/T/R/C | Predictions | TP | FP | FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Full model | .25/.25/.25/.25 | 91 | 24 | 67 | 3 | 0.264 | 0.889 | 0.407 |
| Semantic only | 1/0/0/0 | 23 | 8 | 15 | 19 | 0.348 | 0.296 | 0.320 |
| Temporal only | 0/1/0/0 | 102 | 27 | 75 | 0 | 0.265 | 1.000 | 0.419 |
| Retrieval only | 0/0/1/0 | 0 | 0 | 0 | 27 | 0.000 | 0.000 | 0.000 |
| Shared context only | 0/0/0/1 | 84 | 19 | 65 | 8 | 0.226 | 0.704 | 0.342 |
| Without semantic | 0/⅓/⅓/⅓ | 84 | 19 | 65 | 8 | 0.226 | 0.704 | 0.342 |
| Without temporal | ⅓/0/⅓/⅓ | 16 | 3 | 13 | 24 | 0.188 | 0.111 | 0.140 |
| Without retrieval | ⅓/⅓/0/⅓ | 99 | 24 | 75 | 3 | 0.242 | 0.889 | 0.381 |
| Without shared context | ⅓/⅓/⅓/0 | 23 | 8 | 15 | 19 | 0.348 | 0.296 | 0.320 |

Temporal evidence mattered most in this frozen-threshold matrix: removing it
caused the largest F1 decrease, from `0.407` to `0.140`, while temporal-only
reached recall `1.000` but produced 75 false positives. Shared context and
semantic evidence also supported recall: their leave-one-out F1 values were
`0.320` and `0.342`. Retrieval-only made no predictions because surviving
direct retrieval evidence never crossed the unchanged threshold by itself;
removing retrieval reduced F1 modestly to `0.381` and increased false
positives. These comparisons describe this matrix under a threshold calibrated
for the full model; they do not identify independent causal effects or an
optimal ablation-specific threshold.

## Failure analysis and leakage boundary

Representative false positives, false negatives, semantic-only errors,
missing-retrieval cases, and false-exposure plausibility cases are recorded in
`recovery/failure_cases.md`. False exposure is treated as a plausible
non-lineage association, not as proof of causal contamination.

Candidate generation and feature extraction received only
`VisibleBenchmarkState`. Scoring completed before the aggregate benchmark
scenario was passed to the evaluation helper. Hidden masked edge identities
were used only to label predictions and collect post-prediction failure cases;
they did not alter candidates, features, scores, threshold, or ranking. No
held-out outcome was written back to the calibrated configuration.

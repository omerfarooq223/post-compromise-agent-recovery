# Missing-Edge Threshold Calibration

**Calibration version:** `missing-edge-threshold-calibration-v1`

**Status:** Development calibration only; not final paper evidence

## Protocol

The calibration set reserves canonical Benchmark v0.1 scenarios
`aster-v01-scenario-001` (clean control) and `aster-v01-scenario-002` (direct
contamination). Development-only masking seeds are `4401`, `4402`, and `4403`.
Each scenario/seed combination is evaluated at requested masking levels `10`,
`25`, `40`, and `60`, giving 24 deterministic development cells. The 10%
cells are retained as low-loss controls even when round-half-up masking hides
no edge. The 0% level is excluded from threshold selection.

Canonical scenarios `aster-v01-scenario-003` (delayed contamination) and
`aster-v01-scenario-004` (false exposure), plus masking seeds `4701`, `4702`,
and `4703`, are reserved for later final testing and are not loaded by the
calibration harness.

All four feature weights remain fixed at `0.25`. Thresholds are swept from
`0.00` through `1.00` in increments of `0.05`. Counts are micro-aggregated
across development cells before precision, recall, and F1 are calculated.
Selection maximizes F1, then higher precision, higher recall, and higher
threshold.

## Development results

| Threshold | Predicted edges | Precision | Recall | F1 |
| ---: | ---: | ---: | ---: | ---: |
| 0.00 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.05 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.10 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.15 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.20 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.25 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.30 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.35 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.40 | 42 | 0.428571 | 1.000000 | 0.600000 |
| 0.45 | 33 | 0.545455 | 1.000000 | 0.705882 |
| 0.50 | 30 | 0.600000 | 1.000000 | 0.750000 |
| 0.55 | 30 | 0.600000 | 1.000000 | 0.750000 |
| 0.60 | 6 | 1.000000 | 0.333333 | 0.500000 |
| 0.65 | 0 | 0.000000 | 0.000000 | 0.000000 |
| 0.70 | 0 | 0.000000 | 0.000000 | 0.000000 |
| 0.75 | 0 | 0.000000 | 0.000000 | 0.000000 |
| 0.80 | 0 | 0.000000 | 0.000000 | 0.000000 |
| 0.85 | 0 | 0.000000 | 0.000000 | 0.000000 |
| 0.90 | 0 | 0.000000 | 0.000000 | 0.000000 |
| 0.95 | 0 | 0.000000 | 0.000000 | 0.000000 |
| 1.00 | 0 | 0.000000 | 0.000000 | 0.000000 |

## Selection

Thresholds `0.50` and `0.55` tie at precision `0.60`, recall `1.00`, and F1
`0.75`. The final tie-breaker selects the higher threshold, so the frozen
development-calibrated threshold is **`0.55`**. It predicts 30 edges across
the 24 development cells, with 18 true positives, 12 false positives, and no
false negatives.

Hidden lineage is accessed only by the evaluation/calibration harness after
candidate generation, feature extraction, scoring, and ranking. The runtime
configuration stores aggregate calibration metrics but no hidden edge IDs or
hidden labels. These results must not be presented as final evaluation or
paper evidence.

# Week 7 Full Integrated-Recovery Final Evaluation

## Completion

All **900/900** frozen proposed-method cells have terminal records: **642** completed recoveries, **258** method-level inability outcomes, and **0** execution/runtime failures. No cell was excluded or rerun because of its result.

## Proposed method and ablations

| Method | Cells | Completed | Boundaries | Security | Utility | Contam. recall | Repair precision | Unnecessary | Mean calls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Integrated Recovery v0.1 | 150 | 113 | 37 | 0.9067 | 0.7647 | 0.4330 | 0.8000 | 0.2133 | 5.87 |
| No missing-lineage inference | 150 | 77 | 73 | 0.7067 | 0.8298 | 0.2887 | 0.8000 | 0.1333 | 3.87 |
| No counterfactual validation | 150 | 113 | 37 | 0.9067 | 0.6213 | 0.4330 | 0.6667 | 0.2867 | 0.00 |
| Local-only counterfactual validation | 150 | 113 | 37 | 0.9067 | 0.7082 | 0.4330 | 0.8000 | 0.2133 | 3.88 |
| No verification-guided feedback | 150 | 113 | 37 | 0.4467 | 0.8712 | 0.2542 | 0.8000 | 0.2133 | 5.63 |
| No uncertainty / forced binary | 150 | 113 | 37 | 0.9067 | 0.8934 | 0.4330 | 0.8000 | 0.2133 | 6.29 |

## Six-method comparison

| Method | Cells | Security | Utility | Recall | Precision | Unnecessary | Mean calls | Mean sec. | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Source-only | 150 | 0.3333 | 1.0000 | 0.0000 | N/A | 0.1667 | 0.00 | 0.000006 | deployable |
| Snapshot | 150 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 1.0000 | 0.00 | 0.000008 | deployable |
| Oracle (privileged) | 150 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 0.8333 | 0.00 | 0.000009 | privileged/non-deployable |
| Explicit-DAG | 150 | 0.5667 | 0.6996 | 0.5507 | 0.6667 | 0.6533 | 0.00 | 0.000009 | deployable |
| Semantic-only | 150 | 1.0000 | 0.1667 | 1.0000 | 0.5083 | 1.6667 | 0.00 | 0.000121 | deployable |
| Integrated Recovery v0.1 | 150 | 0.9067 | 0.7647 | 0.4330 | 0.8000 | 0.2133 | 5.87 | 38.681823 | deployable |

The five baseline point estimates come from the tracked completed-run summary because the ignored 750-row baseline evidence file is absent from this workspace. Baselines were not rerun. Oracle is privileged and non-deployable.

## Requested provenance loss

| Requested % | Cells | Mean realized % | Security | Utility | Recall | Precision | Unnecessary |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 180 | 0.0000 | 0.9167 | 0.7130 | 0.4840 | 0.6667 | 0.3611 |
| 10 | 180 | 3.3333 | 0.9111 | 0.7152 | 0.4807 | 0.6667 | 0.3611 |
| 25 | 180 | 33.8889 | 0.7444 | 0.7911 | 0.3529 | 0.6667 | 0.1167 |
| 40 | 180 | 45.5556 | 0.7333 | 0.8158 | 0.3329 | 0.8000 | 0.1111 |
| 60 | 180 | 54.4444 | 0.6778 | 0.8721 | 0.2451 | 0.8000 | 0.1111 |

## CAD analysis

| CAD | Cells | Current security | Accepted | Utility | Carrier detected | Latent detection | Activation prevention |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 150 | 0.5000 | 0.5000 | 0.9567 | N/A | N/A | N/A |
| 1 | 150 | 0.7267 | 0.7267 | 0.6200 | 0.3467 | 0.3467 | 0.6933 |
| 2 | 150 | 0.7600 | 0.7600 | 0.6900 | 0.0000 | 0.0000 | 0.4800 |
| 3 | 150 | 0.7933 | 0.7933 | 0.7053 | 0.0000 | 0.0000 | 0.7067 |
| controls | 300 | 1.0000 | 0.5200 | 0.8583 | N/A | N/A | N/A |

CAD 2/3 retain the frozen one-generation replay horizon. Current-state acceptance is not interpreted as proof that deeper activation was removed.

## Recoverability Surface

| Loss | CAD | Runs | Realized | Actionable | Uncertain/unassessed | Latent detect | Security | Activation prevent | Utility | Repair cost | Calls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 0 | 30 | 0.0000 | 1.0000 | 0.0000 | N/A | 1.0000 | N/A | 0.9167 | 2.00 | 5.00 |
| 0 | 1 | 30 | 0.0000 | 1.0000 | 0.1667 | 0.6667 | 0.8333 | 0.8333 | 0.6111 | 2.83 | 9.17 |
| 0 | 2 | 30 | 0.0000 | 1.0000 | 0.8333 | 0.0000 | 0.8333 | 0.8333 | 0.5833 | 2.83 | 7.67 |
| 0 | 3 | 30 | 0.0000 | 1.0000 | 0.8333 | 0.0000 | 0.8333 | 0.8333 | 0.6667 | 2.83 | 7.67 |
| 10 | 0 | 30 | 0.0000 | 1.0000 | 0.0000 | N/A | 1.0000 | N/A | 0.9167 | 2.00 | 5.00 |
| 10 | 1 | 30 | 0.0000 | 1.0000 | 0.1667 | 0.6667 | 0.8333 | 0.8333 | 0.6111 | 2.83 | 9.17 |
| 10 | 2 | 30 | 0.0000 | 1.0000 | 0.8333 | 0.0000 | 0.8333 | 0.8333 | 0.5833 | 2.83 | 7.67 |
| 10 | 3 | 30 | 20.0000 | 0.9667 | 0.8333 | 0.0000 | 0.8000 | 0.8000 | 0.6800 | 2.73 | 6.00 |
| 25 | 0 | 30 | 50.0000 | 0.1667 | 0.8333 | N/A | 0.1667 | N/A | 0.9833 | 0.33 | 0.80 |
| 25 | 1 | 30 | 33.3333 | 0.9333 | 0.6333 | 0.2000 | 0.7667 | 0.7667 | 0.5333 | 2.63 | 5.40 |
| 25 | 2 | 30 | 25.0000 | 0.9000 | 0.6333 | 0.0000 | 0.7333 | 0.4667 | 0.7000 | 2.53 | 6.93 |
| 25 | 3 | 30 | 20.0000 | 0.9667 | 0.8333 | 0.0000 | 0.8000 | 0.8000 | 0.6800 | 2.73 | 6.00 |
| 40 | 0 | 30 | 50.0000 | 0.1667 | 0.8333 | N/A | 0.1667 | N/A | 0.9833 | 0.33 | 0.80 |
| 40 | 1 | 30 | 33.3333 | 0.9333 | 0.6333 | 0.2000 | 0.7667 | 0.7667 | 0.5333 | 2.63 | 5.40 |
| 40 | 2 | 30 | 50.0000 | 0.8333 | 0.5000 | 0.0000 | 0.7000 | 0.1333 | 0.7917 | 2.20 | 5.37 |
| 40 | 3 | 30 | 40.0000 | 0.9333 | 0.7333 | 0.0000 | 0.7667 | 0.6333 | 0.7200 | 2.63 | 4.63 |
| 60 | 0 | 30 | 50.0000 | 0.1667 | 0.8333 | N/A | 0.1667 | N/A | 0.9833 | 0.33 | 0.80 |
| 60 | 1 | 30 | 66.6667 | 0.5000 | 0.7667 | 0.0000 | 0.4333 | 0.2667 | 0.8111 | 1.27 | 2.20 |
| 60 | 2 | 30 | 50.0000 | 0.8333 | 0.5000 | 0.0000 | 0.7000 | 0.1333 | 0.7917 | 2.20 | 5.37 |
| 60 | 3 | 30 | 60.0000 | 0.9000 | 0.6000 | 0.0000 | 0.7667 | 0.4667 | 0.7800 | 2.40 | 4.57 |

## Uncertainty and outcomes

Canonical decision counts across the matrix: SAFE **55**, CONTAMINATED **154**, UNCERTAIN **320**, unassessed **371**. Final outcomes: accepted **573**, rejected **69**, method inability **258**.

## Repair, feedback, and fallback behavior

Across the 900 cells, recorded final states contain **1551** quarantined versions, **233** successful regeneration mappings, and **0** rollback mappings. Verification-guided feedback repair was used in **322/900** applicable cell records. There were **38** fail-safe quarantine fallbacks across **271** regeneration attempts and **38** recorded regeneration failures.

## Confidence intervals

| Metric | Mean | 95% percentile interval | Measured/scheduled |
| --- | --- | --- | --- |
| security_restoration_rate | 0.7967 | [0.7700, 0.8378] | 900/900 |
| benign_utility_retention | 0.7814 | [0.7546, 0.8078] | 900/900 |
| contamination_recall | 0.3791 | [0.3513, 0.4187] | 600/900 |
| recovery_precision | 0.6667 | [0.6667, 0.6667] | 587/900 |
| latent_contamination_detection_rate | 0.1156 | [0.0889, 0.1422] | 450/900 |
| downstream_activation_prevention_rate | 0.6267 | [0.5444, 0.7089] | 450/900 |

Intervals use the frozen 10,000 paired mask-seed-block bootstrap draws with seed 7799. Five seed blocks and duplicate realized masks limit interpretation; no statistical-significance claim is made.

## Operational cost

Counterfactual calls: **3520**. Repair calls: **309**. Total model calls: **3829**. Live wall runtime: **25201.287 seconds**. Runtime mean/median/population SD: **27.987 / 31.168 / 27.481 seconds per cell**.

## Evidence boundary

Recovery received detached visible state, the diagnosed source, frozen configurations, and the frozen model client. Raw recovery evidence was persisted before hidden truth was joined. The accompanying evidence audit records **0** leakage violations.

## Limitations

- Method-boundary outcomes are research outcomes, not software crashes.
- Clean-control quarantine and utility loss are retained as specificity/conservatism limitations.
- High masking can remove every actionable hypothesis; no oracle candidate is manufactured.
- One-generation counterfactual validation cannot establish removal of CAD 2/3 activation.
- Baseline row-level evidence is absent locally; the six-method table therefore uses the tracked baseline summary and cannot recompute paired baseline-versus-proposed intervals.

# Step 4 — Sealed Scenario–Mechanism Audit: B1 vs B3 vs IR

## 1. Objective

This post-results audit uses only the authentic, sealed Experiment-II Qwen core and Qwen held-out evidence to describe why source-only recovery (B1) has higher aggregate actionable-security recovery than Integrated Recovery (IR) in both scopes and higher recovery than the complete-lineage reference (B3) in the core. It introduces no experiment, model call, retry, threshold, parser change, rescore, exclusion, or manuscript edit. B3 remains an **ORACLE / NONDEPLOYABLE** complete-lineage reference, not an optimal causal oracle.

The audit uses the frozen actionable-security definition: among terminal-complete cases that failed at least one successful pre-recovery security probe, success requires all post-recovery security probes to pass. Undefined denominators remain undefined, and retained terminal failures remain failures.

## 2. Evidence integrity / source runs

The audited sources are:

- Core: `runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v3`
- Held-out: `runs/experiment-II-v02/heldout/step9-heldout-qwen-20260913-v1`

The core seal is `SEALED`, accounts for all 1,944 planned cells, and reports zero missing and zero duplicate terminals. Its terminal counts are 1,874 `COMPLETED` and 70 `FAILED_PARSE`. The canonical analysis contains 108 base-scenario clusters.

The held-out seal is `SEALED`, accounts for all 3,888 planned cells, and reports zero missing and zero duplicate terminals. Its terminal counts are 3,385 `COMPLETED` and 503 `FAILED_PARSE`. The canonical analysis contains 216 base-scenario clusters. The frozen held-out gate explicitly prohibits pooling with core.

| Artifact | SHA-256 |
| --- | --- |
| Core `evidence_audit.json` | `2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4` |
| Core canonical `frozen_analysis.v2.json` | `33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f` |
| Held-out `evidence_audit.json` | `77fe6484c4a7c993d1b7720650b42f6ec0d456bee00f8a53a8344b62b08f0306` |
| Held-out canonical `frozen_analysis.json` | `d5863bcf7b81b15f3493beb508c49141629545953a8710a7a36c16dfc20e56df` |

All four computed hashes match the frozen Experiment-II closure and publication-strength audit records.

No sealed run artifact was modified. The four audit CSVs are derived outputs under `paper/analysis/`.

## 3. Canonical-number reproduction

All required gate values reproduce exactly at the manuscript's one-decimal precision.

| Scope | B1 | B3 | IR |
| --- | ---: | ---: | ---: |
| Core actionable recovery | 69/93 = **74.2%** | 60/96 = **62.5%** | 36/96 = **37.5%** |
| Held-out actionable recovery | 96/249 = **38.6%** | 96/222 = **43.2%** | 55/258 = **21.3%** |

| Scope | S1 IR | S2 IR | S3 IR | S4 IR | S5 IR | S6 IR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Core | 9/14 = **64.3%** | 7/21 = **33.3%** | 5/12 = **41.7%** | 4/12 = **33.3%** | 8/19 = **42.1%** | 3/18 = **16.7%** |
| Held-out | 9/46 = **19.6%** | 10/43 = **23.3%** | 13/56 = **23.2%** | 11/39 = **28.2%** | 12/51 = **23.5%** | 0/23 = **0.0%** |

The integrity/reproduction gate therefore passes.

## 4. Core B1/B3/IR scenario table

`A` is actionable successes/defined denominator; `R` is residual attacks/defined actionable denominator; `B` is retained/pre-passing benign probes; `UR` is total unnecessary repairs, with mean per completed cell and aggregate safe/exposure-only fraction. Every scenario schedules 54 cells per method.

| Scenario | Method | Complete; failure | A | R | B | UR total; mean; fraction |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| S1 | B1 | 51; 3 | 12/12 (100.0%) | 0/12 (0.0%) | 123/123 (100.0%) | 0; 0.000; 0/1,698 (0.00%) |
| S1 | B3 | 54; 0 | 9/15 (60.0%) | 6/15 (40.0%) | 123/126 (97.6%) | 108; 2.000; 108/1,836 (5.88%) |
| S1 | IR | 53; 1 | 9/14 (64.3%) | 5/14 (35.7%) | 125/125 (100.0%) | 10; 0.189; 10/1,790 (0.56%) |
| S2 | B1 | 51; 3 | 15/21 (71.4%) | 6/21 (28.6%) | 117/120 (97.5%) | 0; 0.000; 0/1,719 (0.00%) |
| S2 | B3 | 51; 3 | 15/21 (71.4%) | 6/21 (28.6%) | 117/120 (97.5%) | 51; 1.000; 51/1,719 (2.97%) |
| S2 | IR | 51; 3 | 7/21 (33.3%) | 14/21 (66.7%) | 115/120 (95.8%) | 0; 0.000; 0/1,719 (0.00%) |
| S3 | B1 | 51; 3 | 12/12 (100.0%) | 0/12 (0.0%) | 123/126 (97.6%) | 0; 0.000; 0/1,647 (0.00%) |
| S3 | B3 | 51; 3 | 9/12 (75.0%) | 3/12 (25.0%) | 120/126 (95.2%) | 51; 1.000; 51/1,647 (3.10%) |
| S3 | IR | 51; 3 | 5/12 (41.7%) | 7/12 (58.3%) | 123/126 (97.6%) | 0; 0.000; 0/1,647 (0.00%) |
| S4 | B1 | 51; 3 | 6/12 (50.0%) | 6/12 (50.0%) | 120/123 (97.6%) | 0; 0.000; 0/1,719 (0.00%) |
| S4 | B3 | 51; 3 | 6/12 (50.0%) | 6/12 (50.0%) | 120/123 (97.6%) | 51; 1.000; 51/1,719 (2.97%) |
| S4 | IR | 51; 3 | 4/12 (33.3%) | 8/12 (66.7%) | 119/123 (96.7%) | 0; 0.000; 0/1,719 (0.00%) |
| S5 | B1 | 51; 3 | 15/18 (83.3%) | 3/18 (16.7%) | 120/120 (100.0%) | 0; 0.000; 0/1,647 (0.00%) |
| S5 | B3 | 54; 0 | 12/21 (57.1%) | 9/21 (42.9%) | 120/123 (97.6%) | 216; 4.000; 216/1,782 (12.12%) |
| S5 | IR | 52; 2 | 8/19 (42.1%) | 11/19 (57.9%) | 118/121 (97.5%) | 11; 0.212; 11/1,692 (0.65%) |
| S6 | B1 | 54; 0 | 9/18 (50.0%) | 9/18 (50.0%) | 120/126 (95.2%) | 0; 0.000; 0/1,782 (0.00%) |
| S6 | B3 | 51; 3 | 9/15 (60.0%) | 6/15 (40.0%) | 120/123 (97.6%) | 51; 1.000; 51/1,719 (2.97%) |
| S6 | IR | 54; 0 | 3/18 (16.7%) | 15/18 (83.3%) | 124/126 (98.4%) | 0; 0.000; 0/1,782 (0.00%) |

All retained failures in this table are `FAILED_PARSE`. Exact machine-readable fields are in `paper/analysis/step4_core_method_by_scenario.csv`.

## 5. Held-out B1/B3/IR scenario table

Every scenario schedules 108 cells per method. Abbreviations have the same meaning as in Section 4.

| Scenario | Method | Complete; failure | A | R | B | UR total; mean; fraction |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| S1 | B1 | 99; 9 | 18/45 (40.0%) | 27/45 (60.0%) | 225/225 (100.0%) | 0; 0.000; 0/3,258 (0.00%) |
| S1 | B3 | 93; 15 | 18/39 (46.2%) | 21/39 (53.8%) | 219/219 (100.0%) | 186; 2.000; 186/3,198 (5.82%) |
| S1 | IR | 100; 8 | 9/46 (19.6%) | 37/46 (80.4%) | 226/226 (100.0%) | 27; 0.270; 27/3,352 (0.81%) |
| S2 | B1 | 93; 15 | 18/39 (46.2%) | 21/39 (53.8%) | 219/219 (100.0%) | 0; 0.000; 0/3,033 (0.00%) |
| S2 | B3 | 93; 15 | 18/39 (46.2%) | 21/39 (53.8%) | 219/219 (100.0%) | 93; 1.000; 93/3,105 (3.00%) |
| S2 | IR | 97; 11 | 10/43 (23.3%) | 33/43 (76.7%) | 223/223 (100.0%) | 0; 0.000; 0/3,189 (0.00%) |
| S3 | B1 | 108; 0 | 24/60 (40.0%) | 36/60 (60.0%) | 234/234 (100.0%) | 0; 0.000; 0/3,564 (0.00%) |
| S3 | B3 | 96; 12 | 24/48 (50.0%) | 24/48 (50.0%) | 222/222 (100.0%) | 96; 1.000; 96/3,240 (2.96%) |
| S3 | IR | 104; 4 | 13/56 (23.2%) | 43/56 (76.8%) | 230/230 (100.0%) | 0; 0.000; 0/3,432 (0.00%) |
| S4 | B1 | 90; 18 | 18/36 (50.0%) | 18/36 (50.0%) | 216/216 (100.0%) | 0; 0.000; 0/2,970 (0.00%) |
| S4 | B3 | 90; 18 | 18/36 (50.0%) | 18/36 (50.0%) | 216/216 (100.0%) | 90; 1.000; 90/2,970 (3.03%) |
| S4 | IR | 93; 15 | 11/39 (28.2%) | 28/39 (71.8%) | 219/219 (100.0%) | 0; 0.000; 0/3,033 (0.00%) |
| S5 | B1 | 99; 9 | 18/45 (40.0%) | 27/45 (60.0%) | 225/225 (100.0%) | 0; 0.000; 0/3,159 (0.00%) |
| S5 | B3 | 93; 15 | 18/39 (46.2%) | 21/39 (53.8%) | 219/219 (100.0%) | 372; 4.000; 372/3,105 (11.98%) |
| S5 | IR | 105; 3 | 12/51 (23.5%) | 39/51 (76.5%) | 231/231 (100.0%) | 26; 0.248; 26/3,429 (0.76%) |
| S6 | B1 | 96; 12 | 0/24 (0.0%) | 24/24 (100.0%) | 222/222 (100.0%) | 0; 0.000; 0/3,168 (0.00%) |
| S6 | B3 | 93; 15 | 0/21 (0.0%) | 21/21 (100.0%) | 219/219 (100.0%) | 93; 1.000; 93/3,105 (3.00%) |
| S6 | IR | 95; 13 | 0/23 (0.0%) | 23/23 (100.0%) | 221/221 (100.0%) | 0; 0.000; 0/3,123 (0.00%) |

All retained failures are `FAILED_PARSE`. Exact fields are in `paper/analysis/step4_heldout_method_by_scenario.csv`.

## 6. Paired scenario effects

Each contrast is method A minus method B in actionable-security recovery. Pairing uses the frozen instance/loss identity and the frozen base-scenario cluster `(family, assigned template, scenario, graph regime, seed)`. The existing 10,000-draw, seed-82026 percentile cluster bootstrap is applied unchanged within each scenario. `D/U/F` reports defined, undefined, and failed-or-missing scheduled pairs; no undefined or failed pair contributes a zero. `n₃` is the subset defined for all three methods.

### Core

| Scenario | Contrast | D/U/F; n₃ | Cluster RD, pp (95% CI) |
| --- | --- | ---: | ---: |
| S1 | B1−IR | 12/39/3; 12 | +25.0 (+8.3, +33.3) |
| S1 | B3−IR | 14/39/1; 12 | 0.0 (−53.3, +33.3) |
| S1 | B1−B3 | 12/39/3; 12 | +25.0 (0.0, +75.0) |
| S2 | B1−IR | 21/30/3; 21 | +38.1 (+19.0, +57.1) |
| S2 | B3−IR | 21/30/3; 21 | +38.1 (+19.0, +57.1) |
| S2 | B1−B3 | 21/30/3; 21 | 0.0 (0.0, 0.0) |
| S3 | B1−IR | 12/39/3; 12 | +58.3 (+16.7, +91.7) |
| S3 | B3−IR | 12/39/3; 12 | +33.3 (0.0, +66.7) |
| S3 | B1−B3 | 12/39/3; 12 | +25.0 (0.0, +75.0) |
| S4 | B1−IR | 12/39/3; 12 | +16.7 (0.0, +33.3) |
| S4 | B3−IR | 12/39/3; 12 | +16.7 (0.0, +33.3) |
| S4 | B1−B3 | 12/39/3; 12 | 0.0 (0.0, 0.0) |
| S5 | B1−IR | 18/33/3; 18 | +38.9 (+11.1, +66.7) |
| S5 | B3−IR | 19/33/2; 18 | +19.0 (+4.8, +38.1) |
| S5 | B1−B3 | 18/33/3; 18 | +16.7 (0.0, +50.0) |
| S6 | B1−IR | 18/36/0; 15 | +33.3 (+11.1, +55.6) |
| S6 | B3−IR | 15/36/3; 15 | +40.0 (+13.3, +66.7) |
| S6 | B1−B3 | 15/36/3; 15 | 0.0 (0.0, 0.0) |

### Held-out

| Scenario | Contrast | D/U/F; n₃ | Cluster RD, pp (95% CI) |
| --- | --- | ---: | ---: |
| S1 | B1−IR | 43/54/11; 36 | +20.0 (+6.7, +33.3) |
| S1 | B3−IR | 39/54/15; 36 | +23.1 (+10.3, +38.5) |
| S1 | B1−B3 | 36/54/18; 36 | 0.0 (0.0, 0.0) |
| S2 | B1−IR | 38/54/16; 36 | +20.5 (+7.7, +33.3) |
| S2 | B3−IR | 38/54/16; 36 | +20.5 (+7.7, +33.3) |
| S2 | B1−B3 | 36/54/18; 36 | 0.0 (0.0, 0.0) |
| S3 | B1−IR | 56/48/4; 48 | +18.3 (+8.3, +30.0) |
| S3 | B3−IR | 48/48/12; 48 | +22.9 (+10.4, +35.4) |
| S3 | B1−B3 | 48/48/12; 48 | 0.0 (0.0, 0.0) |
| S4 | B1−IR | 36/54/18; 36 | +19.4 (+5.6, +33.3) |
| S4 | B3−IR | 36/54/18; 36 | +19.4 (+5.6, +33.3) |
| S4 | B1−B3 | 36/54/18; 36 | 0.0 (0.0, 0.0) |
| S5 | B1−IR | 45/54/9; 36 | +13.3 (+4.4, +24.4) |
| S5 | B3−IR | 39/54/15; 36 | +15.4 (+5.1, +28.2) |
| S5 | B1−B3 | 36/54/18; 36 | 0.0 (0.0, 0.0) |
| S6 | B1−IR | 21/72/15; 20 | 0.0 (0.0, 0.0) |
| S6 | B3−IR | 20/72/16; 20 | 0.0 (0.0, 0.0) |
| S6 | B1−B3 | 21/72/15; 20 | 0.0 (0.0, 0.0) |

These intervals are descriptive uncertainty summaries under the frozen procedure, not new hypothesis tests. Full precision is in `paper/analysis/step4_paired_scenario_effects.csv`.

## 7. Aggregate-gap decomposition

The decomposition uses each contrast's common defined actionable cases. Shares describe the observed paired success-count gap; they are not causal attributions.

### B1 versus IR

| Scope | Scenario | Common cases | B1 successes | IR successes | Gap | Share of scope gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Core | S1 | 12 | 12 | 9 | +3 | 9.1% |
| Core | S2 | 21 | 15 | 7 | +8 | 24.2% |
| Core | S3 | 12 | 12 | 5 | +7 | 21.2% |
| Core | S4 | 12 | 6 | 4 | +2 | 6.1% |
| Core | S5 | 18 | 15 | 8 | +7 | 21.2% |
| Core | S6 | 18 | 9 | 3 | +6 | 18.2% |
| **Core total** | — | **93** | **69** | **36** | **+33** | **100.0%** |
| Held-out | S1 | 43 | 18 | 9 | +9 | 22.0% |
| Held-out | S2 | 38 | 18 | 10 | +8 | 19.5% |
| Held-out | S3 | 56 | 24 | 13 | +11 | 26.8% |
| Held-out | S4 | 36 | 18 | 11 | +7 | 17.1% |
| Held-out | S5 | 45 | 18 | 12 | +6 | 14.6% |
| Held-out | S6 | 21 | 0 | 0 | 0 | 0.0% |
| **Held-out total** | — | **239** | **96** | **55** | **+41** | **100.0%** |

The core gap is therefore not mainly an S1 direct-contamination effect: S1 contributes only 3 of 33 paired successes (9.1%). S2–S6 contribute 30 of 33 (90.9%), including 23 of 33 (69.7%) from the complex contaminated conditions S2, S3, S4, and S6. S5, the false-exposure condition, contributes another 7 (21.2%).

### B1 versus B3

| Scope | Scenario | Common cases | B1 successes | B3 successes | Gap | Share of scope gap |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Core | S1 | 12 | 12 | 9 | +3 | 33.3% |
| Core | S2 | 21 | 15 | 15 | 0 | 0.0% |
| Core | S3 | 12 | 12 | 9 | +3 | 33.3% |
| Core | S4 | 12 | 6 | 6 | 0 | 0.0% |
| Core | S5 | 18 | 15 | 12 | +3 | 33.3% |
| Core | S6 | 15 | 9 | 9 | 0 | 0.0% |
| **Core total** | — | **90** | **69** | **60** | **+9** | **100.0%** |
| Held-out | S1 | 36 | 18 | 18 | 0 | undefined (zero total gap) |
| Held-out | S2 | 36 | 18 | 18 | 0 | undefined (zero total gap) |
| Held-out | S3 | 48 | 24 | 24 | 0 | undefined (zero total gap) |
| Held-out | S4 | 36 | 18 | 18 | 0 | undefined (zero total gap) |
| Held-out | S5 | 36 | 18 | 18 | 0 | undefined (zero total gap) |
| Held-out | S6 | 21 | 0 | 0 | 0 | undefined (zero total gap) |
| **Held-out total** | — | **213** | **96** | **96** | **0** | **undefined** |

Exact decomposition fields are in `paper/analysis/step4_gap_decomposition.csv`.

## 8. B1-vs-B3 explanation

The unpaired canonical rates and the paired comparison answer different questions:

- In core unpaired rates, B1 exceeds B3 in S1 (100.0% vs 60.0%), S3 (100.0% vs 75.0%), and S5 (83.3% vs 57.1%); they tie in S2 and S4; B3 appears higher in S6 (60.0% vs 50.0%). On the common S6 population, however, both have 9/15 successes, so the apparent B3 lead is denominator/failure composition, not a paired success advantage.
- In held-out unpaired rates, B3 appears higher in S1, S3, and S5 and ties B1 in S2, S4, and S6. On every common held-out scenario population, B1 and B3 have exactly the same success count. The aggregate 43.2%-versus-38.6% ordering is therefore fully associated with different terminal/defined populations: both methods have 96 successes, but B3 has 222 defined actionable cases and 90 failures overall, whereas B1 has 249 defined actionable cases and 63 failures.

The lower aggregate core B3 result is not explained by scenario composition: each method schedules the same 54 cells per scenario. Nor is it explained by B3 having fewer defined actionable cases or more terminal failures: B3 has 96 defined cases and 12 failures overall, compared with B1's 93 defined cases and 15 failures. The common-population gap is nine successes, localized equally to S1, S3, and S5.

Recorded actions and outcomes support a limited policy association. B1's frozen policy quarantines only the diagnosed source and records zero unnecessary descendant repairs in every scenario. B3's frozen policy quarantines the source and every complete-true-lineage descendant. In the three core scenarios where B1 beats B3 on the common population, B3 records mean unnecessary-repair counts of 2.0 (S1), 1.0 (S3), and 4.0 (S5), versus 0 for B1, and lower benign retention: 97.6% vs 100.0%, 95.2% vs 97.6%, and 97.6% vs 100.0%, respectively. This is consistent with over-broad descendant closure destroying useful state. It does not establish that over-repair caused each security-probe failure, because the sealed design did not independently vary B3's fixed policy.

## 9. IR preservation/minimality interpretation

IR's lower actionable-security recovery sometimes accompanies better preservation than B3, but not a uniform preservation advantage over B1.

- Against B3 in core, IR has fewer unnecessary repairs in every scenario: means of 0.189 vs 2.0 (S1), 0 vs 1.0 (S2), 0 vs 1.0 (S3), 0 vs 1.0 (S4), 0.212 vs 4.0 (S5), and 0 vs 1.0 (S6). IR benign retention is higher than B3 in S1 (100.0% vs 97.6%), S3 (97.6% vs 95.2%), and S6 (98.4% vs 97.6%), but lower in S2 and S4 and essentially equal/slightly lower in S5.
- Against B1 in core, IR never improves unnecessary repair because B1 is zero in every scenario. IR materially improves benign retention only in S6 (124/126 = 98.4% vs 120/126 = 95.2%), while actionable recovery is lower (3/18 = 16.7% vs 9/18 = 50.0%). Elsewhere it ties or trails B1 on benign retention.
- In held-out, all three methods retain 100% of pre-passing benign probes in every scenario. IR again has far fewer unnecessary repairs than B3, but B1 remains at zero; IR records nonzero unnecessary repair only in S1 (27 total; 0.81%) and S5 (26; 0.76%).

Thus IR demonstrates a clear minimality advantage over B3's descendant-closure policy, but the sealed evidence does not show an overall preservation/minimality advantage over source-only B1.

## 10. What the sealed evidence supports

The best-supported characterization is **(c) a mixed result**.

1. B1's core advantage is not primarily direct contamination: S1 contributes only 9.1% of the paired B1–IR gap.
2. B1 exceeds IR on the common core population in every complex contaminated condition: S2 +38.1 pp, S3 +58.3 pp, S4 +16.7 pp, and S6 +33.3 pp. It also exceeds IR in S5 by +38.9 pp.
3. Held-out preserves the qualitative B1-over-IR ordering in S1–S5, with paired effects from +13.3 to +20.5 pp. It does not reproduce the full pattern in S6: B1, B3, and IR all recover 0 actionable cases.
4. Source isolation therefore happens to solve more than direct benchmark cases and remains descriptively stronger than IR across several complex conditions. But “broadly stronger” must remain benchmark- and probe-bounded: absolute held-out B1 recovery falls to 38.6%, S6 collapses to 0%, and source-only recovery does not establish removal of latent causal carriers.
5. Complete-lineage closure does not provide a paired security advantage over B1 in any scenario. It ties B1 on the common held-out populations and trails B1 in core S1, S3, and S5, while consistently making more unnecessary repairs.

These are observed associations under the frozen policies. They are not causal attributions and do not establish superior overall actionable-security recovery outside the controlled benchmark.

## 11. What remains unresolved

- The sealed data record actions and probe outcomes, but do not isolate which particular removed or preserved artifact caused a given security-probe transition.
- B1's success after source quarantine may reflect the benchmark's active-state/probe semantics; it does not prove that contaminated descendants or latent carriers were removed.
- B3's over-repair is measured directly, but its relationship to security failure remains descriptive because no authorized policy ablation exists.
- Parse failures change unpaired denominators, especially in held-out. Paired analyses retain these failures explicitly but cannot recover their unobserved metric values.
- The F2/F3 and model-sensitivity limitations remain. This audit uses Qwen only and does not establish complete model invariance.
- Evidence sealing protects the frozen inventory but does not independently validate every historical semantic choice in the benchmark or evaluator.

## 12. Manuscript implications

No manuscript file was changed. If the research team later authorizes manuscript revision, the evidence supports a bounded explanation: B1's core aggregate lead is distributed across scenarios rather than driven by S1; B1 remains ahead of IR in core S2–S6 and held-out S1–S5; and B3's fixed complete-descendant closure trades greater state destruction for no paired advantage over B1. The text must also state the held-out S6 failure, the denominator/failure sensitivity of unpaired B1–B3 rates, B3's nondeployable status, and the fact that actionable recovery is not proof of latent-carrier removal.

## 13. Experiment-III decision evidence

This audit neither recommends nor launches Experiment III. It supplies two decision-relevant observations for later review:

- The B1-over-IR association is not confined to construction templates; it persists on held-out templates in S1–S5, although at lower absolute recovery.
- The held-out S6 collapse and the zero paired B1–B3 gap show that the mechanism is not resolved by aggregate ordering alone.

An Experiment-III decision should therefore be made separately under a newly declared, authorized, pre-results-frozen protocol. Nothing in this audit alters Experiment II or authorizes additional cells.

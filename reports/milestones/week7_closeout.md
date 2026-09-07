# Week 7 Closeout

**Date:** 2026-09-06  
**Protocol:** Final Evaluation v0.1  
**Decision:** `WEEK 7 DECISION: COMPLETE — APPROVED TO BEGIN WEEK 8`

## Evidence completion

- Baseline reproduction: 750/750 deterministic non-LLM cells, 750 successful, zero failures, 750 row fingerprints, 3.739 seconds wall time. It is stored separately and is not represented as the missing original row file.
- Baseline equality: 99/99 tracked aggregate checks matched at reported precision across completion counts, main metrics, requested/realized provenance loss, and CAD summaries. Status: `BASELINE REPRODUCTION: VERIFIED`.
- Proposed matrix: 900/900 terminal records; 642 completed recoveries; 258 method boundaries; zero infrastructure failures; 573 accepted; 69 rejected.
- Evidence separation: 900 recovery outputs persisted before hidden-truth joins; zero leakage violations in the canonical-v2 audit.
- Cost: 3,829 live model calls and 25,201.287 seconds (7.000 hours) for the completed proposed matrix. The baseline reproduction made zero model calls.

## Main comparison

Integrated Recovery v0.1 achieved 0.9067 current security restoration, 0.7647 benign utility retention, 0.4330 contamination recall, 0.8000 recovery precision, and 0.2133 mean unnecessary repair. Source-only preserved utility (1.0000) but restored security in only 0.3333 of cells. Snapshot, privileged Oracle, and Semantic-only restored current security in 1.0000 of cells while retaining 0.3806, 0.3806, and 0.1667 utility. Explicit-DAG produced 0.5667 security and 0.6996 utility. The result supports a trade-off claim, not universal dominance.

Oracle is privileged and non-deployable.

## Ablations

All six frozen variants contain exactly 150 cells. Full, no-counterfactual, local-only, and forced-binary variants each reached 0.9067 current security; no-inference reached 0.7067; no-feedback reached 0.4467. Utility ranged from 0.6213 without counterfactual validation to 0.8934 under forced binary. Removing inference increased method boundaries from 37 to 73. Local-only validation preserved current security but detected no registered latent carrier. Removing feedback eliminated recorded activation prevention and exposed the role of the final verification-guided repair pass.

## Provenance loss

For Integrated Recovery, requested loss 0/10/25/40/60% realized 0.00/3.33/33.89/45.56/54.44% on average. Current security was 1.000/1.000/0.867/0.867/0.800; actionability was 1.000/1.000/0.633/0.600/0.533. The uncertainty-or-unassessed rate rose from 0.500 at requested 0/10% to 0.800 at 25% and 0.767 at 40/60%. Explicit-DAG security fell from 1.000 at requested 0% to 0.333 at requested 25%–60%.

The small-graph masking effect is material: requested 10% frequently realizes 0%, so requested levels are not treated as realized exposure loss.

## CAD and Recoverability Surface

Integrated Recovery current security for CAD 0/1/2/3 was 0.520/0.920/1.000/1.000. Latent-carrier detection for CAD 1/2/3 was 0.560/0/0; future activation prevention was 0.880/0.600/0.880. Thus CAD-2/3 current security cannot be interpreted as successful identification of the registered carrier.

The complete 20-group requested-loss × CAD surface contains 30 proposed-variant runs per group. It supports descriptive regions rather than a sharp cutoff:

- comparatively reliable current-security cells at 0/10% requested loss, while CAD-2/3 causal identification remains horizon-limited;
- degradation at higher loss, especially where actionability falls;
- evidence-limited CAD-0 cells at 25%–60% and horizon-limited CAD-2/3 carrier identification at every loss.

## Confidence intervals

For Integrated Recovery, frozen 10,000-draw mask-seed-block bootstrap intervals (seed 7799) were: security 0.9067 [0.8733, 0.9533], utility 0.7647 [0.7320, 0.7960], contamination recall 0.4330 [0.4050, 0.4763], precision 0.8000 [0.8000, 0.8000], latent detection 0.1867 [0.1333, 0.2400], and activation prevention 0.7867 [0.6800, 0.8800]. Five mask blocks and duplicate masks limit interpretation. These are descriptive intervals, not significance tests.

## Failure and specificity boundaries

Overlapping descriptive counts are: 258 no-actionable-hypothesis boundaries; 750 inference false-positive cells; 90 clean-control over-repair cells; 75 local-only causal misses; 300 CAD-horizon-exceeded cells; 38 regeneration failures and 38 fallback quarantines; 455 utility-loss cells; 183 residual-unsafe cells; 69 verification rejections; zero counterfactual-invalid cells; zero infrastructure failures.

Inference false positives do not automatically imply final failure because later stages can filter or contain them. Likewise, current acceptance does not imply deep latent-carrier identification.

Across 150 clean controls, 90 changed at least one clean identity (0.600), security maintenance was 1.000, and mean utility retention was 0.7533. There were zero SAFE decisions, 74 UNCERTAIN decisions, and 76 unassessed cells; the source anchor and target were each quarantined in 90 cells. This conservative specificity cost remains an explicit limitation.

## Reproducibility package

- Six machine-readable CSV tables plus a canonical analysis JSON under `paper/tables/`.
- Five figures under `paper/figures/`, each in PDF, SVG, and PNG.
- Deterministic reproduction, analysis, and figure-generation scripts in `eval/`.
- Separate baseline reproduction evidence under `runs/week7-final-baselines-reproduction/`.
- Canonical proposed evidence remains the three `canonical.v2` files; older aggregates are not used for this analysis.

## Limitations

- Controlled synthetic Aster Lab task family and representative P5/P1 probes only.
- Five mask-seed blocks, duplicate visible inputs, and no confirmatory significance test.
- One-generation counterfactual horizon cannot identify CAD-2/3 carriers.
- Clean diagnosis convention induces conservative source isolation and over-repair.
- Baseline raw evidence is a verified reproduction, not the missing original file; microsecond baseline runtimes are environment-sensitive.
- CAD extension changes trace length/content as well as depth, so it does not isolate depth causally.
- No formal causal proof, global repair minimality, production-readiness, or cross-domain generalization claim.

## Week-7 definition of done

| Criterion from execution plan | Status | Evidence |
| --- | --- | --- |
| Main results table is complete | PASS | Six-method comparison generated from verified machine evidence |
| At least one robustness/ablation figure is complete | PASS | Five figures generated; Figure E contains six frozen variants |
| Every result can be reproduced from manifests | PASS | Canonical-v2 evidence locked; missing baseline rows repaired by separate audited reproduction |

**Count: PASS 3 / PENDING 0 / FAIL 0.**

## Remaining Week-8 work

- Complete the full-text novelty/literature audit, especially CAD terminology and closest recovery systems.
- Write and revise the manuscript from the locked evidence package.
- Integrate figures/tables and complete citation, limitation, ethics, and reproducibility checks.
- Do not begin product/Agent Recovery Lab development until the research manuscript workflow authorizes it.

There are no Week-7 evidence blockers to beginning Week 8.

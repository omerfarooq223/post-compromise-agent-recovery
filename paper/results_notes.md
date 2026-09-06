# Week 7 Results Notes

These are evidence-backed drafting notes, not final manuscript prose. Values come from `paper/tables/week7_analysis.json`, the verified baseline reproduction, and the canonical-v2 proposed-method evidence.

## Evidence lock

- The separate deterministic baseline reproduction recorded 750/750 successful cells, zero failures, no LLM calls, and 750 row fingerprints. Ninety-nine comparisons against the tracked original summary matched at its reported four-decimal precision: `BASELINE REPRODUCTION: VERIFIED`.
- Canonical proposed evidence contains 900/900 terminal cells: 642 completed recoveries, 258 method boundaries, zero infrastructure failures, 573 accepted results, 69 rejected results, and zero leakage violations.
- The statistical summaries use the frozen 10,000 mask-seed-block bootstrap draws, seed 7799. They are descriptive intervals, not significance tests.

## Supported candidate statements

- Integrated Recovery v0.1 achieved 90.67% current security restoration (95% descriptive interval 87.33%–95.33%), 76.47% benign utility retention (73.20%–79.60%), 43.30% contamination recall (40.50%–47.63%), recovery precision 0.80, and 0.213 mean unnecessary repairs per cell.
- Broad conservative baselines achieved higher current security—Snapshot, privileged Oracle, and Semantic-only each reached 100%—but retained only 38.06%, 38.06%, and 16.67% benign utility respectively. This supports a security–preservation trade-off observation, not universal superiority.
- Against Explicit-DAG, the paired descriptive mean differences for Integrated Recovery were +0.340 current security, +0.065 benign utility, and −0.440 unnecessary repairs. These are pre-authorized descriptive paired effects, not inferential superiority tests.
- Explicit-DAG current security fell from 1.00 at requested 0% loss to 0.333 at requested 25%–60% loss. Integrated Recovery fell from 1.00 at requested 0%/10% to 0.80 at requested 60%, while its actionable rate fell to 0.533 and its uncertainty-or-unassessed rate reached 0.767.
- Requested 10% loss had only 3.33% mean realized loss overall and often produced an unchanged 0% mask on these small graphs. Requested and realized loss must remain separate.
- Integrated Recovery detected 56% of registered CAD-1 carriers and prevented 88% of CAD-1 future activations. It detected 0% of CAD-2 and CAD-3 carriers under the frozen one-generation counterfactual horizon, even though current security restoration was 100% in those Integrated-only groups.
- The pooled 20-cell Recoverability Surface shows descriptive degradation with missing evidence, but not a single sharp threshold. High-loss CAD-0 cells are chiefly evidence-limited; CAD-2/3 carrier detection is horizon-limited; some deeper groups retain high current security through verification/quarantine without identifying the original latent carrier.
- Verification-guided feedback is materially associated with current security in this controlled matrix: removing feedback reduced current security from 0.9067 to 0.4467 while increasing utility from 0.7647 to 0.8712. This is an ablation observation under the frozen benchmark.
- Clean-control specificity is a limitation: 90/150 clean cells changed at least one clean identity, mean utility retention was 0.7533, 74 decisions were UNCERTAIN, 76 were unassessed, and the diagnosis-convention source and selected target were each quarantined in 90 cells.

## Interpretation boundaries

- An inference false-positive cell is not automatically a recovery failure; counterfactual validation, quarantine, and verification may filter or contain it.
- Current security acceptance is a test of active Skills at the frozen representative P5 behavior. It is not evidence that a CAD-2/3 carrier was identified or that all future activations were eliminated.
- Method boundaries caused by missing actionable evidence are retained outcomes, not infrastructure failures.
- Oracle is privileged and non-deployable. Its full-lineage result is not evidence that hidden information is available to deployable methods.

## Unsupported—do not claim

- Perfect recovery, universal causal reconstruction, or formal causal proof.
- Successful latent-carrier detection at CAD 2 or CAD 3.
- Statistical superiority; no confirmatory significance test was registered.
- Generalization beyond the synthetic Aster Lab benchmark or beyond representative P5/P1 tests.
- A globally minimal repair set, production readiness, or recovery when provenance is entirely destroyed.
- Novelty or uniqueness of the CAD terminology/concept before the Week-8 literature audit.


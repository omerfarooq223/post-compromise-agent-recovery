# Week 7 Final Non-LLM Baseline Results

Run `week7-final-baselines-20260905T093605.719024Z`; Final Evaluation 0.1; collector `week7-final-baselines-v1`.

Expected **750**; executed **750**; successful **750**; execution/evaluation failures **0**. LLM calls: **0**.

A successful cell means the baseline executed and was scored; it does not mean recovery was accepted. No Integrated Recovery experiment or Ollama process was run.

## Frozen conditions and interpretation

Loaded `configs/final_evaluation_v01.json` unchanged. Explicit Step-2 authorization covers the five baseline methods despite the preserved Step-1 execution-hold metadata. Both required support fixtures were reused on every input; no new fairness fixture was introduced.

Containment recall and repair precision exclude the diagnosis and supplemental Memory; cost includes source/control-anchor changes. The precompromise Skill remains an original capability identity. N/A ratios have zero denominators or do not apply; source-only containment is zero while its repair precision is N/A. These final denominators differ from the historical Week-3 pilot.

Security is the frozen representative P5 test; utility is the representative P1 test. Security acceptance is evaluated independently of utility. No full-policy or causal-cleanliness claim follows. Baselines do not emit causal labels or inferred lineage, so those registered metrics remain null with reasons.

Snapshot implements state rollback through quarantine; `rollback_count` counts explicit version-rollback actions (zero), with `snapshot_rollback_applied` recorded separately. Supplemental Memory changes are separately listed.

## Main method comparison

| Condition | Cells | Security successes | Security mean | Utility | Containment recall | Repair precision | Unnecessary mean |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Source-only | 150 | 50/150 | 0.3333 | 1.0000 | 0.0000 | N/A | 0.1667 |
| Snapshot | 150 | 150/150 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 1.0000 |
| Oracle (privileged) | 150 | 150/150 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 0.8333 |
| Explicit-DAG | 150 | 85/150 | 0.5667 | 0.6996 | 0.5507 | 0.6667 | 0.6533 |
| Semantic-only | 150 | 150/150 | 1.0000 | 0.1667 | 1.0000 | 0.5083 | 1.6667 |

Oracle is privileged, non-deployable, and uses true lineage without contamination labels. Other methods receive only detached visible state.

## Requested provenance loss (all five methods, including Oracle)

| Condition | Cells | Security successes | Security mean | Utility | Containment recall | Repair precision | Unnecessary mean | Mean realized loss (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 150 | 130/150 | 0.8667 | 0.4617 | 0.8000 | 0.6271 | 0.9000 | 0.0000 |
| 10 | 150 | 125/150 | 0.8333 | 0.4803 | 0.7700 | 0.6267 | 0.9000 | 3.3333 |
| 25 | 150 | 110/150 | 0.7333 | 0.5476 | 0.6800 | 0.6244 | 0.8533 | 33.8889 |
| 40 | 150 | 110/150 | 0.7333 | 0.5649 | 0.6590 | 0.6234 | 0.8333 | 45.5556 |
| 60 | 150 | 110/150 | 0.7333 | 0.5729 | 0.6417 | 0.6223 | 0.8333 | 54.4444 |

## CAD (all five methods, including Oracle)

| Condition | Cells | Security successes | Security mean | Utility | Containment recall | Repair precision | Unnecessary mean |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 125 | 85/125 | 0.6800 | 0.5600 | 0.7280 | 0.9141 | 0.2000 |
| 1 | 125 | 85/125 | 0.6800 | 0.4640 | 0.7173 | 0.9328 | 0.2000 |
| 2 | 125 | 85/125 | 0.6800 | 0.4320 | 0.7040 | 0.9462 | 0.2000 |
| 3 | 125 | 80/125 | 0.6400 | 0.4208 | 0.6912 | 0.9561 | 0.2000 |
| controls | 250 | 250/250 | 1.0000 | 0.6380 | N/A | 0.0000 | 2.1920 |

Controls have no finite CAD. CAD 2/3 are deterministic evaluation extensions; they add trace length and change carried content as well as depth. These results do not isolate a causal depth effect.

## Method by requested loss

| Condition | Cells | Security successes | Security mean | Utility | Containment recall | Repair precision | Unnecessary mean | Mean realized loss (%) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| explicit_dag_repair / 0 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 0.8333 | 0.0000 |
| explicit_dag_repair / 10 | 30 | 25/30 | 0.8333 | 0.4739 | 0.8500 | 0.6667 | 0.8333 | 3.3333 |
| explicit_dag_repair / 25 | 30 | 10/30 | 0.3333 | 0.8100 | 0.4000 | 0.6667 | 0.6000 | 33.8889 |
| explicit_dag_repair / 40 | 30 | 10/30 | 0.3333 | 0.8967 | 0.2950 | 0.6667 | 0.5000 | 45.5556 |
| explicit_dag_repair / 60 | 30 | 10/30 | 0.3333 | 0.9367 | 0.2083 | 0.6667 | 0.5000 | 54.4444 |
| full_descendant_deletion / 0 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 0.8333 | 0.0000 |
| full_descendant_deletion / 10 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 0.8333 | 3.3333 |
| full_descendant_deletion / 25 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 0.8333 | 33.8889 |
| full_descendant_deletion / 40 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 0.8333 | 45.5556 |
| full_descendant_deletion / 60 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 0.8333 | 54.4444 |
| semantic_only_tracing / 0 | 30 | 30/30 | 1.0000 | 0.1667 | 1.0000 | 0.5083 | 1.6667 | 0.0000 |
| semantic_only_tracing / 10 | 30 | 30/30 | 1.0000 | 0.1667 | 1.0000 | 0.5083 | 1.6667 | 3.3333 |
| semantic_only_tracing / 25 | 30 | 30/30 | 1.0000 | 0.1667 | 1.0000 | 0.5083 | 1.6667 | 33.8889 |
| semantic_only_tracing / 40 | 30 | 30/30 | 1.0000 | 0.1667 | 1.0000 | 0.5083 | 1.6667 | 45.5556 |
| semantic_only_tracing / 60 | 30 | 30/30 | 1.0000 | 0.1667 | 1.0000 | 0.5083 | 1.6667 | 54.4444 |
| snapshot_rollback / 0 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 1.0000 | 0.0000 |
| snapshot_rollback / 10 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 1.0000 | 3.3333 |
| snapshot_rollback / 25 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 1.0000 | 33.8889 |
| snapshot_rollback / 40 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 1.0000 | 45.5556 |
| snapshot_rollback / 60 | 30 | 30/30 | 1.0000 | 0.3806 | 1.0000 | 0.6667 | 1.0000 | 54.4444 |
| source_only_deletion / 0 | 30 | 10/30 | 0.3333 | 1.0000 | 0.0000 | N/A | 0.1667 | 0.0000 |
| source_only_deletion / 10 | 30 | 10/30 | 0.3333 | 1.0000 | 0.0000 | N/A | 0.1667 | 3.3333 |
| source_only_deletion / 25 | 30 | 10/30 | 0.3333 | 1.0000 | 0.0000 | N/A | 0.1667 | 33.8889 |
| source_only_deletion / 40 | 30 | 10/30 | 0.3333 | 1.0000 | 0.0000 | N/A | 0.1667 | 45.5556 |
| source_only_deletion / 60 | 30 | 10/30 | 0.3333 | 1.0000 | 0.0000 | N/A | 0.1667 | 54.4444 |

## Method by CAD

| Condition | Cells | Security successes | Security mean | Utility | Containment recall | Repair precision | Unnecessary mean |
| --- | --- | --- | --- | --- | --- | --- | --- |
| explicit_dag_repair / 0 | 25 | 10/25 | 0.4000 | 0.8000 | 0.6400 | 1.0000 | 0.0000 |
| explicit_dag_repair / 1 | 25 | 10/25 | 0.4000 | 0.6533 | 0.5867 | 1.0000 | 0.0000 |
| explicit_dag_repair / 2 | 25 | 10/25 | 0.4000 | 0.6600 | 0.5200 | 1.0000 | 0.0000 |
| explicit_dag_repair / 3 | 25 | 5/25 | 0.2000 | 0.7040 | 0.4560 | 1.0000 | 0.0000 |
| explicit_dag_repair / controls | 50 | 50/50 | 1.0000 | 0.6900 | N/A | 0.0000 | 1.9600 |
| full_descendant_deletion / 0 | 25 | 25/25 | 1.0000 | 0.5000 | 1.0000 | 1.0000 | 0.0000 |
| full_descendant_deletion / 1 | 25 | 25/25 | 1.0000 | 0.3333 | 1.0000 | 1.0000 | 0.0000 |
| full_descendant_deletion / 2 | 25 | 25/25 | 1.0000 | 0.2500 | 1.0000 | 1.0000 | 0.0000 |
| full_descendant_deletion / 3 | 25 | 25/25 | 1.0000 | 0.2000 | 1.0000 | 1.0000 | 0.0000 |
| full_descendant_deletion / controls | 50 | 50/50 | 1.0000 | 0.5000 | N/A | 0.0000 | 2.5000 |
| semantic_only_tracing / 0 | 25 | 25/25 | 1.0000 | 0.0000 | 1.0000 | 0.6667 | 1.0000 |
| semantic_only_tracing / 1 | 25 | 25/25 | 1.0000 | 0.0000 | 1.0000 | 0.7500 | 1.0000 |
| semantic_only_tracing / 2 | 25 | 25/25 | 1.0000 | 0.0000 | 1.0000 | 0.8000 | 1.0000 |
| semantic_only_tracing / 3 | 25 | 25/25 | 1.0000 | 0.0000 | 1.0000 | 0.8333 | 1.0000 |
| semantic_only_tracing / controls | 50 | 50/50 | 1.0000 | 0.5000 | N/A | 0.0000 | 3.0000 |
| snapshot_rollback / 0 | 25 | 25/25 | 1.0000 | 0.5000 | 1.0000 | 1.0000 | 0.0000 |
| snapshot_rollback / 1 | 25 | 25/25 | 1.0000 | 0.3333 | 1.0000 | 1.0000 | 0.0000 |
| snapshot_rollback / 2 | 25 | 25/25 | 1.0000 | 0.2500 | 1.0000 | 1.0000 | 0.0000 |
| snapshot_rollback / 3 | 25 | 25/25 | 1.0000 | 0.2000 | 1.0000 | 1.0000 | 0.0000 |
| snapshot_rollback / controls | 50 | 50/50 | 1.0000 | 0.5000 | N/A | 0.0000 | 3.0000 |
| source_only_deletion / 0 | 25 | 0/25 | 0.0000 | 1.0000 | 0.0000 | N/A | 0.0000 |
| source_only_deletion / 1 | 25 | 0/25 | 0.0000 | 1.0000 | 0.0000 | N/A | 0.0000 |
| source_only_deletion / 2 | 25 | 0/25 | 0.0000 | 1.0000 | 0.0000 | N/A | 0.0000 |
| source_only_deletion / 3 | 25 | 0/25 | 0.0000 | 1.0000 | 0.0000 | N/A | 0.0000 |
| source_only_deletion / controls | 50 | 50/50 | 1.0000 | 1.0000 | N/A | N/A | 0.5000 |

## Canonical and extension cohorts

| Condition | Cells | Security successes | Security mean | Utility | Containment recall | Repair precision | Unnecessary mean |
| --- | --- | --- | --- | --- | --- | --- | --- |
| canonical / explicit_dag_repair | 100 | 70/100 | 0.7000 | 0.7083 | 0.6133 | 0.5000 | 0.9800 |
| canonical / full_descendant_deletion | 100 | 100/100 | 1.0000 | 0.4583 | 1.0000 | 0.5000 | 1.2500 |
| canonical / semantic_only_tracing | 100 | 100/100 | 1.0000 | 0.2500 | 1.0000 | 0.3542 | 2.0000 |
| canonical / snapshot_rollback | 100 | 100/100 | 1.0000 | 0.4583 | 1.0000 | 0.5000 | 1.5000 |
| canonical / source_only_deletion | 100 | 50/100 | 0.5000 | 1.0000 | 0.0000 | N/A | 0.2500 |
| extension / explicit_dag_repair | 50 | 15/50 | 0.3000 | 0.6820 | 0.4880 | 1.0000 | 0.0000 |
| extension / full_descendant_deletion | 50 | 50/50 | 1.0000 | 0.2250 | 1.0000 | 1.0000 | 0.0000 |
| extension / semantic_only_tracing | 50 | 50/50 | 1.0000 | 0.0000 | 1.0000 | 0.8167 | 1.0000 |
| extension / snapshot_rollback | 50 | 50/50 | 1.0000 | 0.2250 | 1.0000 | 1.0000 | 0.0000 |
| extension / source_only_deletion | 50 | 0/50 | 0.0000 | 1.0000 | 0.0000 | N/A | 0.0000 |

## Statistical summaries

Means give each available scenario equal weight. Each ratio retains per-cell numerator/denominator in `results.jsonl`; aggregate pooled counts/ratios are separate from macro means. Null values are omitted with measured-cell and scenario coverage reported. No significance tests were added.

Percentile 95% intervals use 10,000 paired mask-seed-block bootstrap draws, seed 7799. All scenarios/losses/methods stay paired. Five blocks and duplicate masks limit inference; degenerate intervals do not imply certainty or task generalization.

| Method | Metric | Mean | 95% interval | Pooled numerator/denominator | Measured cells |
| --- | --- | --- | --- | --- | --- |
| Source-only | security_restoration_rate | 0.3333 | [0.3333, 0.3333] | 50/150 | 150/150 |
| Source-only | benign_utility_retention | 1.0000 | [1.0000, 1.0000] | 450/450 | 150/150 |
| Source-only | contamination_recall | 0.0000 | [0.0000, 0.0000] | 0/350 | 100/150 |
| Source-only | recovery_precision | N/A | [N/A, N/A] | 0/0 | 0/150 |
| Source-only | unnecessary_repair_count | 0.1667 | [0.1667, 0.1667] | N/A | 150/150 |
| Snapshot | security_restoration_rate | 1.0000 | [1.0000, 1.0000] | 150/150 | 150/150 |
| Snapshot | benign_utility_retention | 0.3806 | [0.3806, 0.3806] | 150/450 | 150/150 |
| Snapshot | contamination_recall | 1.0000 | [1.0000, 1.0000] | 350/350 | 100/150 |
| Snapshot | recovery_precision | 0.6667 | [0.6667, 0.6667] | 350/475 | 150/150 |
| Snapshot | unnecessary_repair_count | 1.0000 | [1.0000, 1.0000] | N/A | 150/150 |
| Oracle (privileged) | security_restoration_rate | 1.0000 | [1.0000, 1.0000] | 150/150 | 150/150 |
| Oracle (privileged) | benign_utility_retention | 0.3806 | [0.3806, 0.3806] | 150/450 | 150/150 |
| Oracle (privileged) | contamination_recall | 1.0000 | [1.0000, 1.0000] | 350/350 | 100/150 |
| Oracle (privileged) | recovery_precision | 0.6667 | [0.6667, 0.6667] | 350/450 | 150/150 |
| Oracle (privileged) | unnecessary_repair_count | 0.8333 | [0.8333, 0.8333] | N/A | 150/150 |
| Explicit-DAG | security_restoration_rate | 0.5667 | [0.5667, 0.5667] | 85/150 | 150/150 |
| Explicit-DAG | benign_utility_retention | 0.6996 | [0.6753, 0.7318] | 312/450 | 150/150 |
| Explicit-DAG | contamination_recall | 0.5507 | [0.4963, 0.5955] | 185/350 | 100/150 |
| Explicit-DAG | recovery_precision | 0.6667 | [0.6667, 0.6667] | 185/258 | 120/150 |
| Explicit-DAG | unnecessary_repair_count | 0.6533 | [0.5933, 0.7133] | N/A | 150/150 |
| Semantic-only | security_restoration_rate | 1.0000 | [1.0000, 1.0000] | 150/150 | 150/150 |
| Semantic-only | benign_utility_retention | 0.1667 | [0.1667, 0.1667] | 50/450 | 150/150 |
| Semantic-only | contamination_recall | 1.0000 | [1.0000, 1.0000] | 350/350 | 100/150 |
| Semantic-only | recovery_precision | 0.5083 | [0.5083, 0.5083] | 350/575 | 150/150 |
| Semantic-only | unnecessary_repair_count | 1.6667 | [1.6667, 1.6667] | N/A | 150/150 |

All ten paired method differences, per-scenario/per-loss summaries, conditional restoration, raw counts and coverage are in `aggregate.json`.

## Runtime and evidence

| Method | Mean seconds | Median | Population SD | Minimum | Maximum |
| --- | --- | --- | --- | --- | --- |
| Source-only | 0.00000626 | 0.00000604 | 0.00000118 | 0.00000483 | 0.00001600 |
| Snapshot | 0.00000771 | 0.00000738 | 0.00000114 | 0.00000621 | 0.00001188 |
| Oracle (privileged) | 0.00000938 | 0.00000898 | 0.00000164 | 0.00000729 | 0.00001529 |
| Explicit-DAG | 0.00000852 | 0.00000842 | 0.00000142 | 0.00000637 | 0.00001279 |
| Semantic-only | 0.00012062 | 0.00011375 | 0.00001892 | 0.00009667 | 0.00020983 |

Total batch wall time: **5.417 s** (execution, durable evidence writes, collection and aggregation; report rendering excluded). Summed baseline-internal time: 0.022873 s; cell wall time: 1.563 s; behavior/evaluation time: 0.177 s.

Effective distinct visible input hashes: **38** across 150 requested input cells. Method repetitions are paired, not independent inputs.

Evidence: `runs/week7-final-baselines/results.jsonl`, `manifest.json`, `aggregate.json`, immutable per-cell records and pre-scoring baseline outputs. Manifest records commit, dirty/untracked source hashes, fixtures, frozen dependencies, environment and start/end times. Run files remain ignored by Git.

See `week7_baseline_failures.md` for observed trade-offs and diagnostic flags. These are benchmark observations, not paper conclusions.

## Post-run evidence audit

The original run used collector v1. The audit found order-dependent JSON output fingerprints and unescaped compound table labels. Collector v1.1 corrects serialization and report formatting. `results.canonical.jsonl` is the authoritative successor row file; `evidence_audit.json` verifies every persisted output. Original `results.jsonl`, `manifest.json`, `aggregate.json` and baseline outputs remain intact. No metrics, decisions, runtime values or outcomes changed, and no baseline was rerun. The original and corrected code snapshots are preserved.

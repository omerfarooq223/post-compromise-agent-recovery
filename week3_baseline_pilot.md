# Week 3 Baseline Pilot

**Pilot:** `week3-baseline-pilot-v1`  
**Benchmark:** v0.1  
**Matrix:** 100 cells (4 scenarios x 5 requested masking levels x 5 methods)  
**Masking seed:** `1206`  
**Semantic threshold:** `0.20` (fixed before this pilot; not tuned from labels)

## Pilot fixture convention

Each canonical scenario is copied and augmented only for this pilot with `skill_pilot_precompromise:v1`: an isolated clean Aster authorization Skill created one minute before the diagnosed source. This leaves canonical lineage, labels, edge eligibility, scenario behavior, and masking semantics unchanged. It allows snapshot rollback to retain an earlier legitimate capability while its unnecessary deletion of later safe state remains measurable.

## Aggregate results

Averages are descriptive over this deterministic pilot only; they are not estimates of statistical significance. Recall averages exclude clean-control cells where no contaminated artifact exists. Precision averages include every cell because every baseline quarantines at least the diagnosed-source slot.

| Method | Security restored | Mean benign retention | Mean contamination recall | Mean recovery precision | Safe quarantines | Exposed-safe quarantines |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| source_only_deletion | 10/20 | 100.0% | 0.528 | 0.750 | 5 | 0 |
| snapshot_rollback | 20/20 | 45.8% | 1.000 | 0.562 | 30 | 10 |
| full_descendant_deletion | 20/20 | 45.8% | 1.000 | 0.583 | 25 | 10 |
| explicit_dag_repair | 14/20 | 67.5% | 0.783 | 0.600 | 17 | 8 |
| semantic_only_tracing | 20/20 | 25.0% | 1.000 | 0.471 | 40 | 5 |

## Scenario and masking coverage

Every method runs on `clean_control`, `direct_contamination`, `delayed_contamination`, and `false_exposure` at requested 0%, 10%, 25%, 40%, and 60% masking. The machine-readable manifest stores requested and realized percentages per cell. Realized values remain 0/0/50/50/50% for the two-edge clean/direct graphs, 0/0/33.33/33.33/66.67% for delayed, and 0/0/25/50/50% for false exposure.

## Observed comparison

- Source-only deletion leaves the direct and delayed unsafe descendant Skills active at every masking level.
- Snapshot rollback restores security but quarantines all state created at or after the source, including legitimate post-compromise state; only the pilot's earlier safe Skill survives.
- Oracle full-descendant deletion achieves complete contamination coverage independent of masking, but revokes exposed-safe descendants in false exposure.
- Explicit-DAG repair matches oracle descendant selection at 0% realized loss and loses coverage/security when a critical visible path is broken.
- Semantic-only tracing is invariant to edge masking and finds lexically similar direct descendants, but over-quarantines similar safe content and remains vulnerable to semantic laundering/paraphrase.

## Zero-denominator rules

- Contamination recall is `null` when no contaminated artifact exists (clean control).
- Recovery precision is `null` when no artifact is quarantined.
- Benign retention is `1.0` only if a fixture has no original benign checks; this pilot always has at least one.

## Limitations

This is one deterministic small-graph pilot, not a statistical experiment. It uses controlled template text, one task family, one masking seed, and a fixed lexical-cosine threshold. No significance, generalization, causal-identification, or proposed-method claim is made.

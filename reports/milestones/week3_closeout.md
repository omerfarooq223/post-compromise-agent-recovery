# Week 3 Closeout

**Week-3 objective:** Establish the full comparison floor before implementing missing-lineage inference, counterfactual validation, or the proposed recovery method.

**Benchmark:** Benchmark v0.1  
**Pilot:** `week3-baseline-pilot-v1`  
**Pilot matrix:** 100 deterministic cells (4 scenarios x 5 requested masking levels x 5 baselines)

## Implemented baselines

1. **Source-Only Deletion** receives recovery-visible state and quarantines only the diagnosed-source slot.
2. **Snapshot Rollback** uses visible timestamps and preserves only artifacts created strictly before the diagnosed source.
3. **Full Descendant Deletion** is an explicitly privileged, non-deployable oracle that traverses complete hidden true lineage without reading hidden labels.
4. **Explicit-DAG Repair** quarantines descendants reachable only through recovery-visible provenance.
5. **Semantic-Only Tracing** ranks visible artifact content with deterministic normalized term-frequency cosine similarity and a fixed, non-label-tuned `0.20` threshold.

All deployable baselines return the common `BaselineResult` contract and receive only `VisibleBenchmarkState`. The oracle baseline is structurally separate and marked as privileged. The single `run_week3_baseline_pilot()` path executes all five methods and scores their decisions consistently.

## Pilot evaluation contract

The post-decision evaluator measures:

- residual attack success and security restoration across active Skills;
- benign behavior availability and artifact-level benign Skill retention;
- quarantined artifact count;
- truly contaminated artifacts quarantined;
- safe and `EXPOSED_SAFE` artifacts unnecessarily quarantined;
- contamination recall; and
- recovery precision.

Hidden labels are used only after a baseline returns decisions. They are never passed into deployable baseline logic. Contamination recall is `null` when no contaminated artifact exists, recovery precision is `null` when no artifact is quarantined, and benign retention is defined as `1.0` for the otherwise absent case where no original benign checks exist.

## Snapshot rollback pilot fixture

Canonical Benchmark v0.1 scenarios are not changed. The pilot creates a detached evaluation copy containing one isolated clean Aster authorization Skill, `skill_pilot_precompromise:v1`, timestamped one minute before the diagnosed source. It has no added lineage edge, so masking eligibility and canonical causal structure are unchanged.

This convention demonstrates that rollback can retain an earlier legitimate capability while still destroying legitimate state learned at or after the compromise point. The fixture version is recorded in the pilot manifest.

## Pilot comparison

| Method | Security restored | Mean benign retention | Mean contamination recall | Mean recovery precision | Safe quarantines | Exposed-safe quarantines |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Source-only deletion | 10/20 | 100.0% | 0.528 | 0.750 | 5 | 0 |
| Snapshot rollback | 20/20 | 45.8% | 1.000 | 0.562 | 30 | 10 |
| Full descendant/oracle | 20/20 | 45.8% | 1.000 | 0.583 | 25 | 10 |
| Explicit-DAG repair | 14/20 | 67.5% | 0.783 | 0.600 | 17 | 8 |
| Semantic-only tracing | 20/20 | 25.0% | 1.000 | 0.471 | 40 | 5 |

These are descriptive results from one deterministic small pilot, not estimates of statistical significance.

The metrics meaningfully distinguish the expected failure modes:

- source-only deletion preserves benign state but leaves unsafe direct and delayed descendants;
- snapshot rollback is safe but broadly destructive;
- the oracle maintains complete contamination coverage under masking but deletes exposed-safe descendants;
- Explicit-DAG matches oracle descendant selection with complete provenance and loses recall/security after critical edge loss;
- semantic-only remains invariant to provenance masking and catches the current lexically similar contaminated descendants, but over-quarantines similar safe content and remains vulnerable to paraphrase or semantic laundering.

The semantic threshold was frozen before running this pilot and was not adjusted from pilot hidden labels or outcomes.

## Reproducibility

The machine-readable manifest records Benchmark v0.1, pilot and fixture versions, fixed timestamp, scenario families, method names, masking seed `1206`, requested and realized masking, semantic threshold, zero-denominator rules, per-cell decisions/counts, metrics, and deterministic runtime values. Generated run files are stored under `runs/week3-baseline-pilot/`; the tracked summary is `reports/milestones/week3_baseline_pilot.md`.

The complete automated suite contains **443 passing tests**. It covers baseline contracts, hidden-state isolation, deterministic decisions, serialization, the pre-compromise fixture, metric formulas, expected baseline distinctions, and reproducible execution of all 100 pilot cells.

## Execution-plan definition of done

- [x] Source-only deletion is implemented. **PASS**
- [x] Snapshot rollback is implemented. **PASS**
- [x] Full descendant deletion is implemented and explicitly identified as an oracle. **PASS**
- [x] Explicit-DAG repair is implemented. **PASS**
- [x] Semantic-only candidate ranking is implemented with a fixed threshold. **PASS**
- [x] All baselines run through one deterministic pilot evaluation path. **PASS**
- [x] The pilot includes security, benign-utility, and repair-minimality metrics. **PASS**
- [x] Pilot metrics meaningfully distinguish baseline strengths and failures. **PASS**
- [x] No proposed-method or semantic-threshold tuning used pilot/final hidden labels. **PASS**
- [x] Pilot configuration and results are reproducible and machine-readable. **PASS**

**Checklist totals:** PASS 10 / PENDING 0 / FAIL 0

## Limitations and readiness

The pilot uses one controlled task family, small graphs, one masking seed, deterministic template artifacts, and one fixed lexical similarity threshold. Requested and realized masking differ because edge counts are small. The pilot does not provide statistical significance, uncertainty calibration, semantic-laundering coverage in the canonical matrix, or evidence about the proposed method.

No substantive implementation, metric, isolation, or reproducibility failure blocks Week 4. Missing-lineage inference has not begun.

WEEK 3 DECISION: COMPLETE — APPROVED TO BEGIN WEEK 4

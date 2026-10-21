# Experimental Phase Closure

**Status:** `EXPERIMENTAL_PHASE_COMPLETE_READY_FOR_MANUSCRIPT`  
**Closure date:** 17 September 2026  
**Scope:** formal closure of experimentation for the current research manuscript.

## Completed frozen evidence

| Evidence item | Status | Closure basis |
|---|---|---|
| Experiment I / Benchmark v0.1 | historical frozen evidence | authentic Week-7 evidence and its existing freeze |
| Experiment-II Qwen core | complete, sealed, analyzed | 1,944 cells; Qwen seal `2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4` |
| Experiment-II Gemma robustness | complete, sealed, analyzed | 324 IR cells; Gemma seal `78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903` |
| Experiment-II Qwen held-out generalization | complete, sealed, analyzed | 3,888 cells; held-out seal `77fe6484c4a7c993d1b7720650b42f6ec0d456bee00f8a53a8344b62b08f0306` |
| Experiment-I SENS-I | complete descriptive sensitivity evidence | authentic cached candidate-feature evidence; no model calls |

All six Experiment-II canonical seals/analysis artifacts have been reverified
at this closure. The total authorized Experiment-II evidence is 6,156 research
cells. No historical evidence, evidence seal, canonical analysis, benchmark
semantics, or manuscript content is altered by this document.

## Non-executed reservations

- **EXT1: NOT EXECUTED.** No external/prior-work baseline currently satisfies
  both the reproducibility and fairness gates. PGSR requires a complete,
  replayable runtime-provenance substrate; MemoRepair is a complete-provenance
  descriptive reference without a qualified reproducible implementation.
- **Experiment III: NOT EXECUTED.** No mature independently sourced realistic
  workload currently provides enough incremental validity to justify another
  synthetic experiment before manuscript completion.
- **Tertiary model: NOT EXECUTED.** Its marginal value is lower than completing
  the manuscript after the Qwen/Gemma robustness evidence. It is not a remedy
  for model sensitivity in the frozen results.

No further experiment is required for the current research manuscript. A future
study must have a separately declared protocol and may not retroactively tune,
reinterpret, or alter Experiment II.

## Final evidence-level interpretation

### Strongly supported

- Incomplete provenance materially reduces recoverability.
- Zero-candidate cases are a concrete recovery boundary.
- IR is highly conservative, with very high benign retention and very low
  unnecessary repair in the held-out cohort.
- Provenance-loss degradation is reproducible across core and held-out evidence.
- Model/runtime behavior materially affects outcomes.

### Partially supported

- held-out template generalization;
- cross-model structural robustness; and
- transfer beyond authorization tasks.

### Unsupported or contradicted

- IR provides superior overall actionable-security recovery;
- IR reliably reconstructs hidden lineage;
- complete model invariance;
- strong F3 actionable-recovery efficacy; and
- CAD-2/CAD-3 recovery claims from Experiment II.

## Novelty and closest-work boundary

The manuscript must not claim novelty for late revocation, counterfactual
as-if-never-seen recovery, selective replay, or preservation of unaffected
state. Its defensible contribution is controlled evidence about
post-compromise recovery under incomplete provenance: durable Experience →
Memory → Skill dependencies can be missing; visible exposure differs from causal
contamination; surviving evidence may yield no candidate lineage; and selective
repair must balance security against preservation under lineage uncertainty.

PGSR is closest conceptual prior work but not a fair direct baseline here because
it assumes complete runtime provenance and replay state. MemoRepair is a
complete-provenance descriptive reference. B3 is an internal
`ORACLE / NONDEPLOYABLE` complete-lineage reference and is not a reproduction of
either prior method.

## Manuscript guardrails

Use Experiment II as the main empirical contribution; distinguish Experiment I;
separate core, Gemma, and held-out findings; do not pool core/held-out estimates;
label B3 oracle/nondeployable; report parse/model failures, F2/F3 limitations,
model sensitivity, and the evidence-sealing limitation; and avoid unsupported
superiority language. The next phase is manuscript reconstruction only.


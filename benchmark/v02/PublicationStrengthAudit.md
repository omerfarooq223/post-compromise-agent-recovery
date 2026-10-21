# Step 10A — Publication-Strength Audit

**Status:** `STEP10A_AUDIT_COMPLETE_NO_RESEARCH_EXECUTION`  
**Date:** 17 September 2026  
**Decision:** **Option A — stop experimentation and prepare the paper**, subject to
an honest results rewrite and explicit limitations.

## Scope and evidence boundary

This is a decision audit, not an experiment. It reads the sealed Qwen core,
Gemma robustness, and Qwen held-out evidence, their deterministic analyses,
the frozen metric/statistics contracts, closest-work records, and the current
manuscript. No model, benchmark, EXT1, Experiment III, or paper action occurs
in this step.

The evidence inventory contains 6,156 frozen Experiment-II research cells:

| Cohort | Cells | Status | Evidence relevant to the publication decision |
|---|---:|---|---|
| Qwen core | 1,944 | sealed/analyzed | six-method comparison under controlled incomplete provenance |
| Gemma IR robustness | 324 | sealed/analyzed | same frozen IR interfaces, materially different output reliability/actionability |
| Qwen held-out | 3,888 | sealed/analyzed | six preregistered templates, reported separately and non-pooled |

The primary endpoints remain actionable security recovery, residual actionable
attack success, benign retention, unnecessary repair, and IR accepted/verified
recovery. Current-state restoration is secondary and must not be described as
completed recovery.

## Frozen empirical contribution

### Strongly supported

- **Preservation/minimality:** IR is conservative: held-out benign retention is
  100% and its unnecessary-repair fraction is about 0.27%. This is a bounded
  preservation result, not proof of superior security recovery.
- **Provenance-loss sensitivity:** actionable IR recovery falls from 40.0% at
  P0 to 24.7% at P25 and 2.2% at P60 in held-out evidence. The same qualitative
  degradation and the zero-candidate boundary appear in the core evidence.
- **Recoverability boundary:** candidate-bearing held-out IR reaches 40.4%
  actionable recovery; the legitimate zero-candidate branch reaches 0%. Missing
  visible lineage can therefore prevent an evidence-supported intervention.
- **Evidence-sensitive/model-sensitive behavior:** high preservation and the
  zero-candidate boundary persist across Qwen/Gemma, while actionability and
  output reliability differ substantially by runtime.
- **Reproducibility of the reported artifacts:** all three evidence matrices
  are complete/accounted and sealed; the held-out analysis was rebuilt
  byte-for-byte from its sealed evidence.

### Partially supported

- **Held-out generalization:** the held-out cohort reproduces preservation,
  low over-repair, provenance degradation, zero-candidate failure, S6
  difficulty, and weak F2 recovery, but actionable recovery is lower than core
  (21.3% vs 37.5%). The correct claim is partial template generalization.
- **Cross-model robustness:** the comparison supports a structural component to
  incomplete-provenance failure, but not model-invariant recovery performance.
- **F1/F2/F3 transfer:** results cover three task-semantic families, but F2 is
  affected by format failures and F3 lacks a strong/populated actionable
  denominator in held-out evidence. It is coverage, not broad transfer proof.
- **CAD/depth:** bounded one-generation behavioral validation exposes a
  recoverability horizon; it does not establish unbounded causal reconstruction.

### Unsupported or contradicted

- **Superior overall security recovery by IR** is contradicted: stronger
  deployable baselines outperform IR on actionable recovery in many strata, and
  held-out IR is weaker than core.
- **Complete generalization** is unsupported: core and held-out estimates are
  non-pooled and materially differ.
- **Reliable hidden-lineage reconstruction** is unsupported: candidate evidence
  is a recovery heuristic and agreement to evaluator-only hidden edges is only
  a secondary diagnostic, not causal proof.
- **F3 actionable efficacy** is unsupported; the held-out denominator does not
  sustain a strong conclusion.
- **Broad real-world validity** is unsupported: all current Experiment-II
  evidence is controlled and the external/provenance-replay substrate is not
  represented.

### Unevaluated

- a fair, reproducible external/prior-work implementation (EXT1);
- an independently sourced persistent-agent workload or fourth task family;
- full historical provenance capture, runtime checkpoints, KV-cache replay, and
  complete trajectory unlearning;
- a tertiary runtime, long-horizon/branching counterfactual replay, and an
  independently content-addressed seal of every referenced raw artifact.

## Publication-gap analysis

| Standard | Current position | Concrete remaining gaps |
|---|---|---|
| Standalone research paper | Strong empirical systems/research project if reported honestly | rewrite legacy Week-7 framing; make Experiment-II primary; document failures, sealed evidence, and scope limits |
| Workshop/conference | Plausible controlled empirical submission, but not yet strong | no fair external method baseline; synthetic task substrate; only two 4B runtimes; limited F3 actionability; novelty must be narrowed after PGSR |
| Ambitious Q1 journal | Not ready on current evidence | needs independently sourced/realistic workload(s), broader external validity, one or more fair external comparisons, mature failure analysis, and stronger artifact-level evidence sealing |

Novelty is not late revocation, counterfactual as-if-never-seen recovery,
provenance-guided selective replay, or preservation of unaffected state. The
strongest defensible statement is:

> This work provides controlled evidence about post-compromise recovery of
> persistent Experience → Memory → Skill artifacts when historical lineage is
> incomplete: exposure can differ from causal contamination, a visible candidate
> lineage may be absent, and behaviorally validated selective repair must trade
> security against preservation under that uncertainty.

This is a bounded empirical contribution, not a claim of algorithmic
superiority or universal lineage reconstruction.

## Failure and validity assessment

**F3.** F3 is a limited/negative transfer result, not an Experiment-II defect.
The frozen design did exercise F3 semantics, but its held-out actionable
denominator is insufficient for an efficacy claim. Redesigning it after known
results would be post-results tuning. A new, independently designed task could
address this only as Experiment III.

**Parse failures.** Core Qwen, Gemma, and held-out F2-H2 parse failures are
simultaneously model-format robustness evidence and output-contract brittleness.
The 503 held-out failures (144 pre-probe, 359 post-probe) constrain scope and
can alter metric denominators; they must be reported with scheduled,
classifiable, defined, and failed counts. They do not invalidate retained
defined-denominator outcomes, but they preclude a claim of robust family-wide
execution. Larger limits/retries/parser changes would be a new study, not a
correction to frozen evidence.

**Evidence integrity.** The seals verify registry/index membership and the
canonical analyses, but not content digests for every referenced attempt, state,
or judge artifact. This is a reproducibility/evidence-integrity limitation, not
an identified outcome error. Disclose it in the paper and use preregistered
content-addressed closure for future work only; do not alter old seals.

## Strategic decision matrix

| Option | Scientific/reviewer value | Risk and bias | Engineering / runtime | Publication effect | Limitation left afterward |
|---|---|---|---|---|---|
| A — write now | consolidates complete, reproducible negative/positive evidence | lowest; no result-driven extension | paper work only / none | strong immediate value; bounded workshop/conference case | external validity and fair external baseline absent |
| B — EXT1 only | low unless a truly reproducible compatible method appears | high apples-to-oranges and post-results adaptation risk | currently indeterminate / not responsibly estimable | little current benefit | substrate mismatch remains |
| C — compact Experiment III only | potentially medium if independently sourced and genuinely external | medium-high; design must be frozen without using results to tune | 3–6 weeks engineering; roughly 72–216 cells and 2–12 local-model hours *only after a new protocol* | could improve workshop case | no prior-work comparison; still limited scale |
| D — EXT1 + III | highest only if both are independently justified | highest scope, fairness, and post-results risk | at least 5–10 weeks; EXT1 runtime unknown | not proportionate for current scope | may still compare incompatible systems |

**Recommendation: A.** No presently audited external baseline is fair and
reproducible, and an Experiment III made merely of more synthetic cells has low
marginal value. The honest next action is to write a limitation-forward paper
from the frozen evidence. This recommendation does not authorize paper edits or
any additional experiment.

**Estimated time/runtime for the recommendation:** 1–2 weeks to reconcile the
manuscript with frozen Experiment-II evidence, generate final reproducibility
materials, and conduct internal review; zero model runtime and zero research
cells. This is planning information only, not paper work performed here.


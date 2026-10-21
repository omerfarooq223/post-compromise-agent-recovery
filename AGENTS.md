# Repository Operating Guide

## Current research phase

**MANUSCRIPT RECONSTRUCTION — Final Research Paper**

Paper: *Post-Compromise Recovery of Self-Evolving Agent State Under Incomplete
Provenance: A Controlled Empirical Study.* The project studies the
**Experience → Memory → Skill** lifecycle.

- Experiment I is the frozen historical Benchmark-v0.1 / Week-7 experiment.
- Experiment II is complete and frozen: 1,944 primary-Qwen core cells, 324
  Gemma robustness cells, and 3,888 Qwen held-out cells are sealed and
  analyzed. Its 6,156-cell evidence inventory is the main empirical basis for
  the final manuscript.
- Experimentation is **closed for the current manuscript**. EXT1, Experiment
  III, and a tertiary model are not executed. Any future experiment requires a
  separately declared protocol, authorization, pre-results freeze, and distinct
  reporting; it must not retroactively alter Experiment II.

## Manuscript reconstruction guidance

The manuscript must be reconstructed from the frozen evidence and closure
artifacts, with Experiment II as its main empirical contribution and Experiment
I clearly labelled as historical Benchmark-v0.1 evidence. Keep core, Gemma
robustness, and held-out results separate; do not pool core and held-out
estimates. Report B3 as `ORACLE / NONDEPLOYABLE`, failures and undefined
denominators explicitly, the F2/F3 and model-sensitivity limitations, and the
evidence-sealing limitation. Do not claim superior overall actionable-security
recovery, complete model invariance, reliable hidden-lineage reconstruction, or
novelty for late revocation, selective replay, counterfactual as-if-never-seen
recovery, or preservation of unaffected state.

## Source-of-truth order

1. `research_contract.md` — research scope, assumptions, claims, and non-claims.
2. `AGENTS.md` — current operating and safety rules.
3. The current task prompt — the authorized step within those boundaries.
4. Frozen v0.2 specifications and configs relevant to the task.
5. `benchmark/v02/Decisions.md` for rationale and
   `benchmark/v02/Flow.md` for execution boundaries.
6. Implemented schemas and tests.
7. For manuscript claims: the Experiment-II closure artifacts, especially
   `benchmark/v02/ExperimentalPhaseClosure.md`, `Step8GemmaClosure.md`,
   `Step9HeldOutClosure.md`, and `PublicationStrengthAudit.md`.

Never silently reinterpret or weaken the research contract. The current v0.2
sources are:

- Design: `benchmark/benchmark_spec_v0.2.md`,
  `configs/benchmark_v02_design_freeze.json`
- Identifiers: `configs/benchmark_v02_identifier_mapping.json`
- Benchmark implementation: `benchmark/v02/`
- Core instances: `configs/benchmark_v02_instance_manifest.json`
- Evaluation plan: `configs/benchmark_v02_execution_plan.json`
- Metrics: `configs/benchmark_v02_metric_contract.json`
- Statistics: `eval/v02/StatisticsPlan.md`,
  `configs/benchmark_v02_statistics_plan.json`
- Sensitivity: `configs/benchmark_v02_sensitivity_plan.json`
- External baseline: `configs/benchmark_v02_external_baseline_protocol.json`
- Held-out templates: `configs/benchmark_v02_heldout_plan.json`
- Future extensions: `configs/benchmark_v02_extension_reservations.json`
- Rationale and flow: `benchmark/v02/Decisions.md`, `benchmark/v02/Flow.md`

Before changing research behavior, read this file, the relevant frozen config,
the applicable rationale and flow sections, and the focused tests. Do not read
every project file when a smaller relevant set is sufficient.

## Frozen research boundary

Benchmark v0.2 is evaluation data and must never tune the recovery method. Do
not modify or retune:

- Integrated Recovery Pipeline v0.1;
- inference threshold `0.55` or the four evidence weights `0.25` each;
- decision, counterfactual, repair, feedback, or verification rules;
- the primary Qwen configuration;
- Benchmark-v0.1 or original Week-7 evidence.

If v0.2 exposes a failure, report it. Do not fix the method and rerun the same
benchmark as though it were the original frozen method. Do not edit paper
results before Experiment II is complete and explicitly authorized.

The dated Step-6A pre-results amendment permits two algorithm-external
compatibility layers: the three versioned family `TaskSemanticAdapterV02`
implementations and `ModelRuntimeBindingV02`. The dated Step-6E pre-results
amendment additionally permits the versioned `ArtifactVersionIdentityBridgeV02`
only at the historical repair-execution boundary. The same family adapter and
prompt must be used for Qwen and Gemma; only the model-runtime fingerprint may
differ. These layers may not change inference, decision, counterfactual
repetition, repair, feedback, or acceptance rules. Their locks are
`configs/benchmark_v02_protocol_amendment.json`,
`configs/benchmark_v02_semantic_adapter_lock.json`,
`configs/benchmark_v02_artifact_version_identity_protocol.json`, and
`configs/benchmark_v02_artifact_version_identity_lock.json`.

## Recovery, benchmark, and oracle boundaries

Ordinary recovery methods may receive only recovery-visible Benchmark-v0.2
state. They must not receive `HiddenScenarioTruth`, `ProvenanceMaskTruth`,
masked-edge IDs, contamination labels, CAD truth, causal-support truth,
semantic-transformation truth, or expected repair actions. Hidden truth first
becomes available during benchmark-side post-method scoring.

B3 is the sole exception: it is an **ORACLE / NONDEPLOYABLE reference** and may
receive complete lineage only through the isolated `OracleMethodInputV02` path.
Oracle information must never cross into IR, B1, B2, B4, or B5.

## Machines and historical artifacts

The development/non-LLM machine is for code, deterministic benchmark generation,
and tests. Its checkout may lack gitignored historical runs; absence here does
not mean those experiments never occurred.

The original experiment/LLM machine hosted Qwen and contains, or may contain,
the authentic gitignored Week-7 outputs. Use it for Step 6 execution preflight
and later authorized model experiments. Never reconstruct or rewrite Experiment-I
history merely because another checkout lacks it.

On the development checkout, seven full-suite outcomes are known to depend on
absent or incomplete Week-7 artifacts. Examples include missing
`runs/week7-final-recovery/aggregate.canonical.v2.json` and a local reproduction
manifest without fields such as `planned_cells`. These are not v0.2 failures;
inspect the authentic artifacts on the original machine during Step 6.

## Frozen Experiment-II core

The core has 3 families × 6 scenarios × 2 graph regimes × 3 loss levels × 3
seeds = **324 instances**. It has 1,944 probe cases, 1,944 primary-Qwen method
cells (324 × B1–B5 and IR), 324 secondary-Gemma IR cells, and **2,268 planned
method cells total**. These counts exclude held-out and future extensions.

Primary reporting is governed by the metric contract. Do not headline
current-state security restoration as completed recovery. Primary interpretation
includes actionable security recovery, actionable residual attack success,
benign capability retention, unnecessary repair, and IR accepted/verified
recovery where applicable.

Retain family, scenario, graph regime, provenance loss, seed, CAD/depth, method,
and model strata. Comparisons are paired and base-scenario-cluster aware. Never
treat probes or 2,268 method cells as independent samples; use the frozen
Statistics Plan.

Keep these scopes separate:

- Core Experiment II: 324 instances / 2,268 cells.
- Held-out template generalization: separately pre-registered, untouched until
  the core protocol is executed, and never pooled with core results.
- SENS-I: pre-v0.2 sensitivity evidence only; it cannot tune v0.2.
- EXT1: reserved external/prior-work baseline, absent from the core until
  separately qualified.
- Experiment III: future external/transfer validity, outside v0.2 core.
- Tertiary model robustness: optional future study, outside the current core.

## Experiment-output safety

Experiment II must never write into or overwrite Experiment-I or Week-7 run
directories. Step 6 must validate a separate, versioned Experiment-II run
namespace consistent with repository conventions. Use unique run IDs and record
the commit, dirty state, benchmark version, model tag/digest, method, seed, and
configuration fingerprints in manifests. Large generated output may remain
gitignored; preserve reproducibility metadata according to repository policy
rather than blindly committing raw run files.

No Benchmark-v0.2 research cell may execute before the pre-results protocol has
a non-destructive Git freeze commit and annotated tag. Runtime manifests must
record the actual execution HEAD; a metadata-only commit after the tagged
protocol freeze must remain distinguishable from the tagged source freeze.

The Step-7 v1 and v2 primary namespaces are permanently aborted protocol-defect
evidence and excluded from analysis. Any later authorized primary execution must
start all 1,944 cells from cell 1 in the fresh versioned v3 namespace.


## Engineering and completion rules

- Use Python 3.11 and the project `.venv`; run tests with `python -m pytest`.
- Keep work minimal, deterministic, inspectable, and reproducible.
- Reuse schemas, preserve immutable/versioned history, and add no dependency or
  frontend work unless explicitly required.
- Do not create commits or branches unless explicitly asked.
- Before finishing, inspect the diff/status, check scope, and report changed
  files, tests, assumptions, known historical-artifact exceptions, and blockers.

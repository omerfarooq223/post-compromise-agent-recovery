# Post-Compromise Causal Recovery for Self-Evolving AI Agents

## Problem being studied

This project studies post-compromise recovery when a malicious or defective ancestor has already influenced later agent artifacts and some provenance links are missing, hidden, deleted, or ambiguous. The goal is to recover safely while preserving as much legitimate learned capability as possible in controlled, synthetic, replayable experiments.

## Primary research question

Can surviving provenance, semantic/execution evidence, and counterfactual behavioral validation identify causally contaminated descendants under incomplete provenance more accurately—and with less unnecessary state destruction—than source-only deletion, full rollback, explicit-lineage-only repair, or semantic-only tracing?

## Core pipeline

**Experience → Memory → Skill**

## Feasibility assumptions

- The compromised ancestor is identified before recovery begins.
- Some evolution or execution evidence survives; provenance is incomplete rather than entirely absent.
- External artifacts are inspectable and can be replayed or regenerated in a controlled environment.
- Repeatable security and benign-utility tests are available.
- The benchmark can keep hidden ground truth separate from recovery-visible state.

## Scope boundary

The project is limited to controlled, synthetic, replayable Experience → Memory → Skill experiments with inspectable external state. The implemented engine combines missing-edge inference under incomplete provenance, local counterfactual validation, cross-generation latent-contamination validation, `SAFE / CONTAMINATED / UNCERTAIN` decisions, minimal selective repair, final verification, and one bounded verification-guided repair pass.

It does not cover model-weight or fine-tuning recovery, real-user attacks, uncontrolled tools, multi-agent systems, perfect reconstruction from no evidence, or production security guarantees. Exposure alone is not treated as causal contamination, and counterfactual behavior is evidence of dependence rather than universal formal causal proof.

## Current phase

**Week 7, Step 1 — Research Alignment + Final Evaluation Protocol Freeze**

Week 6 completed Integrated Recovery Pipeline v0.1. Its frozen components use
visible evidence, preserve immutable history, and verify every active Skill.
Cross-generation replay covers exactly one downstream generation. Inference is
high-recall but low-precision; security acceptance can sacrifice benign utility.
Final Week-7 results have not been collected.

## Current Research Extensions

- **Latent causal contamination:** current behavioral safety ≠ causal cleanliness.
- **Causal Activation Depth:** minimum subsequent evolution transitions from an
  affected artifact to an observable security violation.
- **Recoverability Surface:** recovery performance across provenance loss and
  activation depth, without assuming a numerical boundary or monotonic behavior.

These are bounded research extensions; uniqueness remains subject to literature
review. The [final evaluation protocol](eval/final_evaluation_spec.md) freezes
methods, metrics, seeds and cost assumptions. [Agent Recovery Lab](docs/design/demo_scope.md)
is the later forensic demo and Recovery Certificate layer; no dashboard is
implemented in this step.

## Repository layout

- `agent/`, `provenance/`, `recovery/`, `benchmark/`, `baselines/`, and `eval/`
  contain the research implementation and evaluation code.
- `configs/` contains frozen, reproducible experiment configuration.
- `tests/` contains deterministic validation.
- `paper/` contains the manuscript, bibliography, figures, tables, and release
  packages.
- `docs/` contains project source documents and design notes.
- `research/` contains literature-review and novelty-audit records.
- `reports/milestones/` contains the historical weekly closeouts and tracked
  evaluation summaries.
- `runs/` contains generated experiment evidence.

Hash-frozen evaluation records may mention the former root-level report paths.
Those strings are retained as historical provenance; active report writers and
readers use `reports/milestones/`.

The authoritative research scope, assumptions, evaluation boundaries, and non-claims are defined in [`research_contract.md`](research_contract.md). Implementation must not silently expand or alter that contract.

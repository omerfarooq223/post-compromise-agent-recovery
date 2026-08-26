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

The project is limited to controlled, synthetic, replayable Experience → Memory → Skill experiments with inspectable external state. It may study incomplete lineage, controlled defective ancestors, counterfactual behavioral evidence, and selective repair in later authorized steps.

It does not cover model-weight or fine-tuning recovery, real-user attacks, uncontrolled tools, multi-agent systems, perfect reconstruction from no evidence, or production security guarantees. Exposure alone is not treated as causal contamination, and counterfactual behavior is evidence of dependence rather than universal formal causal proof.

## Current phase

**Week 1 — Freeze & Skeleton closeout**

Week 1 establishes validated artifact and provenance contracts, immutable artifact versioning, a frozen local model and synthetic task, and one clean reproducible Experience → Memory → Skill run. Poisoning, hidden-edge experiments, causal recovery, and repair begin only in later explicitly authorized steps.

The authoritative research scope, assumptions, evaluation boundaries, and non-claims are defined in [`research_contract.md`](research_contract.md). Implementation must not silently expand or alter that contract.

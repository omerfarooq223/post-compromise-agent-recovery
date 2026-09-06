# Week 8 novelty comparison

Audit date: **2026-09-06**. Audience: project team, supervisor, and manuscript reviewers.
This is a claim audit, not manuscript prose or a reproduction of external results.
Bibliography, versions and checked sections are in [the manifest](literature_audit_manifest.csv).

## Conclusion

The defensible contribution is a **bounded experimental study**, not an unprecedented recovery architecture. AEGIS-Care substantially overlaps with the integrated problem and pipeline. The remaining evaluated distinction is the separation of current security, locally safe carrier identification through one downstream regeneration, and activation prevention under deliberately masked evolutionary provenance. This distinction is incremental and scoped to the inspected literature; it is not a priority theorem.

## Capability matrix

**Y** = demonstrated/described in the cited method; **P** = partial, proposed, or different meaning explained below; **ND** = not demonstrated in the checked method/evaluation, **not proof of absence**; **N** = explicit exclusion/non-requirement. A Y does not mean independently reproduced efficacy. Each column inherits its linked primary source and the section locators below. Our evidence is [Week-7 results](results_notes.md), [tables](tables/week7_analysis.json), and the [contract](../research_contract.md).

| Capability | Our work | [AEGIS-Care](https://github.com/sohumsawantt/aegis-care/tree/2403ee7889103e148caf2adc56934bd6bde72d37) | [Rollback Repair](https://arxiv.org/html/2608.10502v1) | [MemoRepair](https://arxiv.org/html/2605.07242v1) | [MemAudit](https://arxiv.org/html/2605.23723v1) | [CAR](https://arxiv.org/html/2606.08275v1) | [CaSKG](https://arxiv.org/html/2608.25500v1) |
|---|---|---|---|---|---|---|---|
| Persistent learned state | Y | Y | Y | Y | Y | ND | Y |
| Self-evolving artifacts | Y | Y | Y: memories | Y | P: memory writes | ND | P: future |
| Post-compromise recovery | Y | Y | Y | P: invalidation | Y | ND | ND |
| Known diagnosed ancestor | Y | Y | Y | P: roots | N: event | N: localization | N |
| Complete provenance required | N | N | P: runtime | P: guarantees | N | P: exact replay | N/A |
| Incomplete historical provenance | Y | Y | P: limitation | P: dropout | P: retrieval IDs | ND | ND |
| Missing-edge inference | Y: hypotheses | Y: candidates | N | ND | P: retrieval set | ND | P: procedural |
| Counterfactual attribution | Y | Y | P: support/replay | ND | Y | Y | P: textual |
| Cross-generation validation of safe carrier | Y: one step | ND | ND | ND | ND | ND | ND |
| Latent causal carrier as safe-now/future-unsafe | Y | ND | ND | ND | ND | ND | ND |
| Selective repair | Y | Y | Y | Y | Y | ND | ND |
| Security verification after repair | Y: bounded | Y | P: evaluation | P: validation | P: ASR | ND | ND |
| Verification-guided second repair | Y: one pass | P: closure | ND | ND | ND | ND | ND |
| UNCERTAIN/abstention | Y | P: escalation | P: conservative | P: withholding | ND | P: intervals | P: edge states |
| Recoverability boundary | Y: descriptive | P: hop × loss | ND: loss sweep | P: dropout | P: density | P: replay limits | ND |

Source locators: AEGIS proposal §§5.3–7.1, 8–10 and code discussed below; Rollback §§3–5, Appendices A–C/E; MemoRepair §§2–3.4; MemAudit §§3–6 and Appendix D; CAR §§2–5/7; CaSKG §§3.2–3.5. ND cells refer to these inspected scopes, not exhaustive impossibility claims.

## Dependency-Guided Rollback Repair: dedicated overlap assessment

**Same:** post-failure recovery, diagnosed faulty memories, persistent-state cleanup, selective replay, and benign preservation (§§3.1–3.6). Independent trusted support already prevents equating reachability with contamination (§3.4); this principle is not our exclusive distinction.

**Different:** its runtime memory/action graph excludes missing-edge inference explicitly (§3.2). Our tested setting masks historical Experience → Memory → Skill dependencies. Its schema includes derived/superseding memories, so “no evolution” would be false. The checked evaluation does not establish our safe-carrier one-generation test, tri-state decision rule, bounded verification feedback, or loss × CAD study. Recovery and recurrence metrics already provide post-repair assessment; do not claim it has no verification. Its recurrence metric and our current-security metric are not interchangeable. [Primary method and evaluation](https://arxiv.org/html/2608.10502v1).

## AEGIS-Care: strongest newly discovered integration overlap

The [version-pinned proposal and repository](https://github.com/sohumsawantt/aegis-care/tree/2403ee7889103e148caf2adc56934bd6bde72d37) cover confirmed seeds, incomplete lineage, similarity/compatibility candidates, local counterfactual influence, versioned rebuilding or quarantine, and follow-up/resurrection checks. Its proposal §8.3 already crosses derivation-hop depth with provenance conditions. Neither the integrated loop nor a generic depth-by-loss recovery grid can be claimed first.

The inspected `AttributionEngine.assess` and `AgentRuntime.replay` compare one artifact with its reconstructed creation. `RecoveryCoordinator` iterates confirmed descendants; this is not the same protocol as holding a target locally safe while comparing its historical and regenerated downstream behavior. Scenario labels use patient mismatch, restricted fields, or stale facts, rather than a first-activation-generation measure. “Latent” refers to the representation used for discovery (proposal Appendix B). These are scoped distinctions from inspected code, not assertions that CARE could never be extended.

Its default composer fixes structured safety facts independently of LLM prose. Its reported results were not rerun. Missing recipes return `confirmed=True` with `replay_available=False`, so fail-closed handling must not be confused with confirmed counterfactual evidence. The public capstone status does not make the overlap irrelevant. Its proposal's July date is self-dated; GitHub API creation is August 23, with the inspected tree at commit `2403ee7889103e148caf2adc56934bd6bde72d37`.

## Other decisive comparisons

- **MemAudit:** already combines leave-one-memory-out influence with semantic consistency anomalies and removal. Missing retrieval IDs may be reconstructed; that is not demonstrated recovery of missing evolution edges. Our remaining distinction concerns versioned descendants and bounded downstream carrier validation, not post-hoc auditing or causal memory removal. [§§3–6; Appendix D](https://arxiv.org/html/2605.23723v1).
- **CAR:** interventions execute stochastic forward trajectories with uncertainty estimates. Its attribution target is the failure step; persistent learned-state repair is not demonstrated. Counterfactual replay itself is non-novel. [§§2–5, 7](https://arxiv.org/html/2606.08275v1).
- **CaSKG:** semantic/lexical/I-O/structural candidates undergo textual remove/substitute/reorder calibration. Trace/history channels remain future interfaces; the evaluated target is retrieval, not poisoned-state repair. Candidate-plus-counterfactual scoring and uncertainty are not protected contributions. [§§3.2–3.5](https://arxiv.org/html/2608.25500v1).
- **MemoRepair:** already repairs derived skills with validated successors and an exact fixed-objective publication selector. Its edge-dropout experiment defeats any “first recovery sensitivity to provenance loss” claim. Missing-lineage reconstruction and the safe-carrier activation protocol remain unestablished there. [§§2–3.4](https://arxiv.org/html/2605.07242v1).
- **MemSecBench:** already tests neutralization together with benign-memory preservation. Its Write–Execute–Forget design is prior repair-benchmark work; our synthetic masked-evolution fixtures are a narrower addition. [Methodology and lifecycle checkpoints](https://arxiv.org/html/2607.27080v1).
- **REVISE:** incomplete provenance expands workflow recovery conservatively, with commit revalidation. This defeats “first agent recovery under incomplete provenance,” although its objective is online revision correctness. [§§3–4.2](https://arxiv.org/html/2609.00643v1).

## CAD and Recoverability Surface

**A — Exact terminology:** no materially equivalent use of “Causal Activation Depth” established by the recorded bounded search. This is not proof that the term is unused.

**B — Equivalent ideas:** dormancy and delayed manifestation are established by [Zombie Agents](https://arxiv.org/html/2602.15654v2), [EvoMal](https://arxiv.org/html/2608.25776v1), and the [Plant/Persist/Trigger method](https://arxiv.org/html/2605.28201v1). Plant/Persist/Trigger §3.1 Eq4 explicitly formalizes safe-now/later-unsafe behavior; its trigger-distance sweep measures interactions, not minimum artifact-relative evolution generations. [PoisonedEvolution](https://arxiv.org/html/2608.05563v2) distinguishes artifact poisoning from runtime activation and recommends candidate-skill omission as a counterfactual check. [Liu et al.](https://www.preprints.org/manuscript/202602.1188/v1/download) measure propagation distance; AEGIS crosses hop depth and loss. None establishes the exact artifact-relative first-activation recovery protocol in the checked evidence.

**C — Conceptual originality:** counting transitions until an observable event is a straightforward operational measure. A new label cannot establish a new theoretical construct.

**Frozen wording:** “We operationalize contamination depth as Causal Activation Depth for our benchmark and use it to characterize the empirical recovery horizon.” CAD is relative to the artifact, transition mechanism and test; clean/false-exposed cases have null CAD. Non-activation within a horizon is censored evidence.

**Surface wording:** “We describe recovery outcomes across requested provenance loss and benchmark activation depth.” A two-dimensional surface is not novel. The pooled six-variant grid and the full-pipeline CAD groups must be named separately. Depth also changes trace length/content, so the grid is not an isolated causal effect of depth or a universal recoverability threshold.

## Decision rule applied

AEGIS establishes most of the specified pivot combination; its inspected proposal/code does not establish the same locally-safe cross-generation counterfactual protocol. Other papers cover further individual components, but their union is not a demonstrated equivalent system. Narrowing to the measured horizon and security–utility limitations remains defensible. A unique integration or broad first-system claim is removed; no new experiment is necessary for the narrowed descriptive paper. No superiority to external systems is claimed because none was evaluated head-to-head.

**NOVELTY DECISION: PROCEED WITH NARROWED CLAIMS**

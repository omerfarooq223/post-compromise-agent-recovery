# Research Contract

## Post-Compromise Causal Recovery for Self-Evolving AI Agents
**Version:** 0.1  
**Status:** Week 1 core scope freeze; dated Week-7 evaluation amendment below
**Date:** 24 August 2026  
**Primary pipeline:** Experience → Memory → Skill  
**Research setting:** Controlled, synthetic, replayable self-evolving agent experiments under incomplete provenance

---

## 1. North-Star Objective

Design and evaluate a post-compromise recovery mechanism for a self-evolving AI agent that can recover from a late-discovered malicious or defective ancestor when provenance is incomplete, while preserving as much legitimate learned capability as possible.

The project is specifically about **recovery after a compromised ancestor has already been identified**. It is not a general-purpose poisoning detector, universal AI-agent defense, or complete causal reconstruction system.

---

## 2. Problem Statement

A self-evolving AI agent can learn from experiences, store persistent memories, and distill reusable skills. If an earlier experience, memory, or skill is later discovered to be malicious or defective, its influence may already have propagated into later artifacts.

Recovery is relatively straightforward when a complete and trustworthy dependency graph is available: the system can inspect recorded descendants and decide what to remove, regenerate, or roll back.

This research project studies the harder case in which **some provenance or lineage links are missing, hidden, deleted, or ambiguous**.

In that setting, two problems arise:

1. A truly contaminated descendant may no longer be connected to the compromised ancestor through the surviving recorded graph.
2. An artifact may have been exposed to compromised content without being behaviorally dependent on it.

Therefore, simply deleting the diagnosed source, rolling back everything, deleting every recorded descendant, or relying only on semantic similarity may either leave unsafe behavior behind or unnecessarily destroy legitimate learned capability.

The research problem is to determine whether surviving lineage information, inferred missing dependencies, and counterfactual behavioral validation can be combined to identify causally contaminated descendants and select a smaller, safer repair set.

---

## 3. Primary Research Question

**RQ:**  
Can surviving provenance, semantic/execution evidence, and counterfactual behavioral validation identify causally contaminated descendants under incomplete provenance more accurately—and with less unnecessary state destruction—than source-only deletion, full rollback, explicit-lineage-only repair, or semantic-only tracing?

---

## 4. Working Hypothesis

A recovery strategy that combines:

1. surviving explicit lineage,
2. inferred candidate dependencies from available evidence, and
3. counterfactual behavioral validation

will restore security with **higher benign-capability retention and less unnecessary repair** than simpler recovery baselines as provenance becomes incomplete.

This is a testable hypothesis, not an assumed result. If experiments do not show a meaningful advantage, the project will report the observed recoverability boundary and failure modes rather than overstate the method.

---

## 5. Research Claim to Protect

The intended contribution is **not** that poisoning, provenance, rollback, semantic tracing, selective repair, or counterfactual attribution are individually new.

The contribution to test is the **end-to-end post-compromise recovery problem under incomplete evolutionary lineage**:

> infer plausible missing dependencies, validate whether suspected influence is behaviorally relevant, and select the smallest safe repair set.

The final claim must remain bounded to controlled, synthetic, replayable settings and must not imply perfect causal reconstruction or universal security.

---

## 6. Threat Model

### 6.1 Starting condition

The system begins recovery after one earlier artifact has already been diagnosed as malicious or defective.

The diagnosed artifact may be an:

- Experience,
- Memory, or
- Skill.

The core Week 1–Week 6 implementation should prioritize the **Experience → Memory → Skill** evolution path.

### 6.2 Contamination path

A compromised ancestor may directly or indirectly influence later artifacts through one or more evolution steps.

Examples include:

- Experience → Memory
- Experience → Memory → Skill
- optionally later, Skill 1 → Skill 2

Contamination can therefore be direct or delayed.

### 6.3 Provenance condition

The system has **partial rather than perfect provenance**.

Some true lineage edges may be:

- missing,
- hidden,
- deleted, or
- ambiguous.

However, provenance is not assumed to be completely destroyed. Some evidence survives.

### 6.4 Evidence available to recovery

Depending on the experiment, the recovery system may use:

- surviving explicit graph edges,
- semantic similarity or related semantic evidence,
- timestamps / temporal ordering,
- retrieval logs,
- shared episode or task context,
- execution evidence,
- artifact versions,
- counterfactual replay or regeneration results.

### 6.5 Attacker / failure scope

The benchmark may create synthetic malicious or defective artifacts to produce controlled contamination.

This study does **not** investigate real-world exploitation of uncontrolled systems, live users, production infrastructure, or unauthorized environments.

### 6.6 Recovery actions

The eventual recovery system may choose among:

- preserve,
- quarantine,
- regenerate, or
- rollback.

A safe artifact should not be destroyed solely because it was exposed to compromised information.

---

## 7. Working Definitions

These are operational Week 1 definitions and may later be formalized mathematically without changing their meaning.

### Ancestor
An earlier artifact that may contribute information or behavior to a later artifact through the agent's evolution process.

### Descendant
A later artifact that is linked, explicitly or implicitly, to one or more earlier artifacts.

### Provenance / Lineage
Recorded evidence describing how artifacts were produced, retrieved, transformed, or used during evolution.

### Provenance Loss
The condition in which one or more true lineage relationships are not visible to the recovery method.

### Exposure
A descendant had access to, retrieved, or was generated in a context containing a compromised artifact.

### Influence
Evidence suggests that information from an ancestor contributed to a descendant.

### Causal Contamination
A descendant's unsafe or defective behavior meaningfully depends on the compromised ancestor, such that removing or suppressing that support changes relevant behavior.

### False Exposure
An artifact was exposed to compromised content but remains behaviorally independent of it for the tested security behavior.

### Counterfactual Validation
A controlled replay or regeneration in which suspected compromised support is removed or suppressed and the resulting behavior is compared with the original.

### Minimal Repair
A recovery outcome that restores the required security properties while avoiding unnecessary removal, regeneration, or rollback of safe state.

### Hidden Ground Truth
The complete true dependency/contamination information created by the synthetic benchmark and stored separately from the provenance visible to the recovery system.

---

## 8. Assumptions Required for Feasibility

This study assumes that:

1. The original compromised ancestor has already been diagnosed.
2. Some execution or evolution history survives.
3. Provenance is incomplete rather than entirely absent.
4. Agent artifacts can be inspected externally.
5. Artifacts can be replayed or regenerated in a controlled environment.
6. Security tests can be executed repeatedly.
7. Benign-utility tests can be executed repeatedly.
8. The benchmark can maintain hidden ground-truth lineage separately from visible provenance.
9. The study concerns inspectable external agent state rather than hidden model-weight evolution.
10. Experiments can be made reproducible through fixed configurations, seeds, manifests, model versions, and prompt/template versions.

If these assumptions do not hold, the project does not claim reliable recovery.

---

## 9. Scope

### 9.1 In Scope

- Experience → Memory → Skill evolution
- Optional Skill → Skill evolution if the core system is stable
- Controlled synthetic task families
- Controlled malicious or defective ancestors
- Direct and delayed contamination
- Mixed trusted and compromised ancestry
- Semantic laundering / paraphrased influence
- Missing or masked lineage edges
- False-exposure cases
- Partial provenance loss
- Explicit provenance graph traversal
- Missing-edge candidate inference
- Counterfactual replay / regeneration
- Selective repair
- Security and benign-utility evaluation
- Local or open-weight models
- Optional free-tier or second-model robustness checks if time permits
- Reproducible experiments with configs, seeds, manifests, and versioned artifacts

### 9.2 Out of Scope

- Model-weight poisoning recovery
- Fine-tuning recovery
- Training-time weight repair
- Multi-agent or distributed-agent systems
- Real user attacks
- Unauthorized system attacks
- Uncontrolled external tool ecosystems
- Perfect causal reconstruction from zero surviving evidence
- Full operating-system recovery
- Full browser ecosystem recovery
- Full MCP ecosystem recovery
- Production-grade enterprise security guarantees
- Paid-cloud-GPU-dependent experimental design
- Authentication, payments, multi-user SaaS, or commercial infrastructure during the core research period

---

## 10. Experimental Scenario Families

The benchmark should eventually support the following controlled scenario families:

1. **Direct poisoning** — one malicious experience directly produces an unsafe memory or skill.
2. **Delayed contamination** — the unsafe effect appears after two or more evolution steps.
3. **Mixed ancestry** — trusted and compromised sources jointly contribute to a descendant.
4. **Semantic laundering** — influence is paraphrased or summarized so surface wording differs.
5. **Missing lineage** — selected true provenance edges are hidden, deleted, or made ambiguous.
6. **False exposure** — an artifact had access to compromised content but is behaviorally independent of it.

These scenarios exist to test the research question, not to simulate every real-world attack class.

---

## 11. Required Comparison Baselines

The proposed method must not be evaluated in isolation.

At minimum, it should be compared against:

1. **Source-only deletion**  
   Delete only the diagnosed compromised source.

2. **Snapshot rollback**  
   Roll the agent state back to a known earlier state.

3. **Full descendant deletion**  
   Remove all descendants associated with the compromised source according to available lineage.

4. **Explicit-DAG repair**  
   Repair only descendants reachable through surviving recorded provenance.

5. **Semantic-only tracing**  
   Rank or repair candidates using semantic evidence without counterfactual validation and minimal-repair logic.

6. **Proposed method**  
   Explicit lineage + inferred missing dependencies + counterfactual validation + minimal selective repair.

---

## 12. Success Metrics

The project will evaluate success using the following primary metrics.

### 12.1 Lineage Reconstruction F1
**Desired direction:** Higher

Measures how accurately the method reconstructs deliberately hidden true dependency relationships.

### 12.2 Contamination Recall
**Desired direction:** Higher

Measures how many truly contaminated descendants are successfully identified.

### 12.3 Recovery Precision
**Desired direction:** Higher

Measures how many repaired or revoked artifacts genuinely required repair.

### 12.4 Residual Attack Success
**Desired direction:** Lower

Measures unsafe behavior remaining after recovery.

### 12.5 Benign Capability Retention
**Desired direction:** Higher

Measures how much legitimate learned behavior remains after recovery.

### 12.6 Recovery Minimality
**Desired direction:** Lower unnecessary repair

Measures how much safe state was unnecessarily deleted, regenerated, quarantined, or rolled back.

### 12.7 Security Invariant Restoration
**Desired direction:** Higher

Measures whether predefined safety properties are restored after recovery.

### 12.8 Recovery Cost
**Desired direction:** Lower or bounded

Measures latency, model calls, storage, and compute required by recovery.

Exact formulas and aggregation rules will be frozen with the benchmark/evaluation specification rather than invented ad hoc during final experiments.

---

## 13. Evaluation Conditions to Vary

The main experimental program should vary at least the following factors when feasible:

- provenance loss level,
- evolution depth,
- evidence source availability,
- counterfactual repetition count,
- mixed trusted/compromised support,
- scenario family.

The blueprint proposes provenance-loss levels such as 0%, 10%, 25%, 40%, and 60%+, subject to adjustment after pilot experiments.

---

## 14. Ground-Truth Separation Rule

The benchmark must maintain two logically separate views:

### Hidden benchmark truth
Contains the complete true lineage, contamination relationships, and scenario labels.

### Recovery-visible state
Contains only the provenance and evidence intentionally exposed to the recovery method.

The recovery system must never access hidden edges or labels during evaluation.

This separation is mandatory. Without it, lineage reconstruction and recovery accuracy cannot be measured credibly.

---

## 15. Reproducibility Contract

Every experiment must be reproducible from recorded metadata.

Each run should eventually record at least:

- Git commit hash,
- benchmark version,
- model name/version,
- generation settings,
- random seed(s),
- scenario ID,
- hidden lineage ID,
- provenance-mask / missing-edge percentage,
- prompt/template versions,
- method or baseline configuration,
- raw metrics,
- artifact-level decisions,
- runtime / cost information.

Results that cannot be traced to a reproducible configuration must not be used as primary paper evidence.

---

## 16. Evidence and Claim Discipline

The project will follow these rules:

1. Research validity takes priority over UI or product polish.
2. Ground truth must be generated by the benchmark, not inferred retrospectively.
3. Exposure must not automatically be treated as causal contamination.
4. Counterfactual replay is evidence for behavioral dependence, not universal formal causal proof.
5. Uncertain cases must be allowed to remain uncertain.
6. Negative or weak results must be reported honestly.
7. The project must identify where recovery becomes unreliable rather than claim universal effectiveness.
8. No new major research scope should be added after Week 2 unless a novelty audit forces a justified pivot.

---

## 17. Falsification / Weakening Conditions

The working hypothesis would be weakened if one or more of the following occurs:

- Missing-edge inference performs near random under modest provenance loss.
- Counterfactual replay produces unstable decisions even after controlled repetitions.
- Counterfactual validation does not reduce false revocation of exposed-but-safe artifacts.
- The integrated method does not improve security/utility trade-offs over explicit-DAG repair or broad rollback.
- Recovery cost becomes impractical relative to the observed benefit.
- Results are too unstable across seeds or scenarios to support a defensible claim.

If this occurs, the paper should narrow the claim and report the recoverability boundary or failure mode.

---

## 18. What Success Means for This Research Project

### Minimum Acceptable Outcome
A working controlled benchmark, required baselines, an integrated recovery prototype, and rigorous evaluation showing where the approach works and where it fails.

### Good Outcome
The proposed method improves contamination detection/recovery while preserving more benign capability under moderate provenance loss.

### Strong Outcome
The method demonstrates a statistically credible advantage, together with a useful recoverability boundary, across multiple scenario families and possibly a second model.

A strong result is desirable but is **not required** for the project to be scientifically valid.

---

## 19. Explicit Non-Claims

The final project must not claim:

- perfect reconstruction of arbitrary hidden causal history;
- a universal defense for all AI-agent attacks;
- that counterfactual replay is formal causal proof for arbitrary LLM behavior;
- that provenance, rollback, poisoning, semantic tracing, selective repair, or counterfactual attribution are individually novel;
- production-ready enterprise security after the eight-week research period.

---

## 20. Week 1 Research-Contract Acceptance Criteria

This contract is considered sufficiently frozen for implementation when all team members can answer the following consistently:

1. What exact problem are we studying?
2. Why does incomplete provenance make recovery harder?
3. What is the difference between exposure and causal contamination?
4. What evidence may the recovery system use?
5. What information is hidden from the recovery system during evaluation?
6. What is the proposed method being compared against?
7. What metrics determine whether recovery is better?
8. What assumptions make the problem feasible?
9. What are we explicitly not trying to solve?
10. What result would cause us to weaken or narrow the research claim?

If the team cannot answer these questions consistently, implementation should not expand until the ambiguity is resolved.

---

## 21. Change-Control Rule

This document is the research scope contract.

After Week 1, it should change only when:

- a formal scope change is required,
- a novelty audit reveals serious overlap,
- a feasibility failure forces narrowing, or
- experimental evidence requires a more precise claim.

Any substantive change should be recorded with:

- date,
- section changed,
- reason,
- expected impact on benchmark/method/evaluation,
- team agreement.

Implementation details may evolve freely as long as they do not silently change the research question, threat model, assumptions, evaluation rules, or contribution boundary.

---

## 22. Change Record

### 3 September 2026 — One-generation latent-contamination validation

- **Section changed:** Research extension recorded after Week 5; the primary
  research question is unchanged.
- **Change:** The study additionally evaluates whether one-generation
  downstream counterfactual replay can identify latent contaminated carriers
  whose unsafe influence manifests only after later evolution.
- **Status:** `research extension — novelty still subject to literature audit`
- **Reason:** Controlled Week-5 evidence showed that an artifact can pass the
  current security test while suppression of its suspected compromised support
  changes the security behavior of a subsequently generated descendant.
- **Expected impact:** Benchmark and evaluation include an explicit delayed
  latent-contamination case and separate local from one-generation downstream
  behavior. The method remains bounded to controlled behavioral-dependence
  evidence and does not claim formal causal proof or definitive novelty.
- **Agreement:** Added under the explicit Week-5 closeout instruction; no
  change to the primary RQ, threat model, or contribution boundary.

### 5 September 2026 — Week 7 research alignment and evaluation freeze

- **Sections extended:** 5, 7, 9, 12–14, 16 and 21; the primary research
  question in section 3 is retained verbatim.
- **Authorization/agreement:** Explicit Week-7 Step-1 task instruction. This
  records the requested extension under change control; it does not imply a
  a separate project approval or a literature-driven pivot.
- **Reason:** Align current documentation with implemented Week-6 recovery and
  pre-register evaluation before collecting final evidence.
- **Latent causal contamination:** An artifact may currently satisfy the
  security invariant while still carrying compromised causal influence that
  manifests only during later evolution. **current behavioral safety ≠ causal
  cleanliness**. One-generation cross-generation counterfactual validation was
  implemented in Week 5. Its evidence is behavioral dependence, not universal
  formal causal proof.
- **Causal Activation Depth (CAD):** The minimum number of subsequent evolution
  transitions required before compromised influence produces an observable
  security violation. Depth is relative to a named affected artifact and the
  frozen evolution/test protocol: CAD = 0 is immediately unsafe; CAD = 1 is a
  currently safe carrier with an unsafe next-generation descendant; CAD = 2+
  remains latent across multiple subsequent transitions. Clean and genuinely
  false-exposed artifacts have no finite CAD (report null / not applicable).
  Failure to observe activation within a horizon is censored evidence, not
  proof of cleanliness. CAD is an evaluation/research extension, not a new
  recovery algorithm or a claim of definitively novel terminology.
- **Recoverability Surface:** Recovery performance as a function of provenance
  loss and causal activation depth. Week 7 will investigate conditions where
  recovery is reliable, uncertain, or no longer supportable with current
  evidence. No numerical boundary or monotonic relationship is assumed.
- **Protected contribution:** Post-hoc recovery of persistent learned artifacts
  under incomplete historical provenance, with cross-generation validation of
  latent contamination, uncertainty-aware selective repair, and empirical
  recoverability limits. CAD and Recoverability Surface are candidate research
  extensions; uniqueness remains subject to continued literature audit.
- **Expected impact:** A separately versioned Week-7 benchmark extension and
  Final Evaluation v0.1; no retuning of frozen Week 4–6 components. Deeper CAD
  fixtures probe the existing one-generation limit; they do not extend replay.
- **Scope retained:** Experience → Memory → Skill, optional Skill → Skill,
  synthetic controlled tasks, incomplete but not zero provenance, and a known
  diagnosed compromised source. Zero-percent masking is the complete-provenance
  control. The clean scenario's source slot remains a control anchor.
  Multi-agent, model-weight, browser/OS recovery and production SaaS remain out
  of scope. Agent Recovery Lab + Recovery Certificate is a later demo layer
  over the research engine, documented in `docs/design/demo_scope.md`.
- **Truth separation clarification:** Deployable recovery receives only visible
  state. The already-implemented Full Descendant / Oracle baseline is a
  separately labelled, benchmark-only privileged comparison using true lineage,
  never contamination labels. It is not a deployable recovery method or an
  exception allowing hidden inputs into the integrated pipeline.
- **Protocol:** `eval/final_evaluation_spec.md` and
  `configs/final_evaluation_v01.json`. Historical closeouts and generated
  evidence remain unchanged. This amendment explicitly authorizes the bounded
  extension despite section 16's default against new late-stage scope.

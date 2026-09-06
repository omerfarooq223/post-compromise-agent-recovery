# Week 7 Novelty Audit

**Audit date:** 2026-09-05. **Overall direction:** CONTINUE.
**Novelty risk:** MEDIUM-HIGH. **Pivot required:** NO.
**Claim narrowing required:** YES.

## Week 7 empirical evidence update (2026-09-06)

The completed frozen evaluation now supplies controlled evidence for four empirical contribution components. Integrated Recovery v0.1 was evaluated with five deterministic baselines, five registered ablations, five requested provenance-loss levels, and CAD 0–3. A separate 750-cell non-LLM baseline reproduction matched 99 tracked aggregate checks; the canonical proposed matrix contains 900 terminal rows with zero recorded leakage violations.

- **Incomplete-provenance recovery:** supported within the synthetic benchmark. Integrated Recovery retained 0.80 current-security restoration at requested 60% loss, although actionability fell to 0.533 and uncertainty/unassessed outcomes rose to 0.767.
- **Security/utility selective-repair trade-off:** supported descriptively. Integrated Recovery reached 0.9067 current security and 0.7647 utility, compared with 1.0 security but 0.3806/0.3806/0.1667 utility for Snapshot/privileged Oracle/Semantic-only. This does not establish universal or statistical superiority.
- **Latent CAD-1 validation:** supported within the registered one-generation horizon. Integrated Recovery detected 0.56 of CAD-1 carriers and prevented 0.88 of registered CAD-1 activations.
- **Recoverability boundary across provenance loss × CAD:** supported descriptively. The complete 20-group surface exposes both evidence-limited high-loss cells and a horizon limit: CAD-2/3 carrier detection is 0 despite some high current-security outcomes.

These results establish empirical evidence for the bounded integrated-recovery problem, not uniqueness of its components. The novelty risk remains **MEDIUM-HIGH**, and the CAD terminology/concept remains **unproven as unique** pending the final Week-8 full-text literature audit. No new literature search was performed in this engineering closeout.

## Protected contribution

Post-hoc recovery of persistent learned artifacts under incomplete historical
provenance, with cross-generation validation of latent contamination,
uncertainty-aware selective repair, and empirical recoverability limits.

This is a contribution to test, not an established advantage. Keep the primary
research question and synthetic Experience → Memory → Skill setting unchanged.
Week 4 inference was high-recall/low-precision and did not beat temporal-only
F1; Week 6 security acceptance sometimes required capability loss. Neither
finding supports a stronger claim merely because the pipeline is integrated.

- **Causal Activation Depth:** candidate research extension.
- **Recoverability Surface:** candidate research extension.
- **Novelty status:** not yet claimed as unique until literature audit.

Do not claim novelty from semantic candidate generation alone, provenance
graphs alone, counterfactual replay alone, selective rollback alone, memory
poisoning alone, propagation, post-hoc auditing or benign-state preservation.
Counterfactual evidence establishes tested behavioral dependence, not universal
formal causal proof. Current behavioral safety does not establish cleanliness.

## Closest-work review and evidence boundary

The local matrix previously had only a header; no locally verified rows were
available. This audit checked seven primary arXiv abstracts. `closest_work.csv`
now distinguishes objective, provenance assumptions, instrumentation, candidate
inference, counterfactual and cross-generation validation, latent influence,
repair, uncertainty, benchmark, forensic orientation, contribution and gap.
Bibliography/abstract verification does not establish every capability or its
absence: unresolved comparisons explicitly remain `verification_pending`.

- [Dependency-guided rollback](https://arxiv.org/abs/2608.10502v1) has strong
  overlap in diagnosed-memory recovery and preservation. Its abstract describes
  runtime provenance; completeness and robustness to missing history need a
  full-text audit before claiming a distinction.
- [HANSARD](https://arxiv.org/abs/2608.22512) addresses forensic readiness,
  witnessing and graded post-incident attribution. Its multi-agent scope is
  outside our implementation, but forensic framing alone is not novel.
- [MemMark](https://arxiv.org/abs/2605.25002v4) embeds attribution signals before
  snapshot verification. Do not confuse watermark payload recovery with repair
  of compromised state or infer that our method works with zero provenance.
- [CaSKG](https://arxiv.org/abs/2608.25500) combines candidate graphs and textual
  counterfactual calibration for retrieval. That combination alone cannot
  protect our contribution.
- [Causal Agent Replay](https://arxiv.org/abs/2606.08275) intervenes on recorded
  trajectory steps and measures forward outcomes, including confidence
  intervals. Replay and attribution alone are insufficient novelty claims.
- [MemAudit](https://arxiv.org/abs/2605.23723v1) combines counterfactual memory
  influence and consistency-graph anomalies after harmful behavior. It is a
  close auditing comparison, not the different MEMAUDIT memory-writing paper.
- [EVOMAL](https://arxiv.org/abs/2608.25776) studies malicious skill copying that
  persists after planted skills are removed. Persistence and evolutionary
  poisoning are therefore insufficient contribution claims by themselves.

These are initial source-backed overlap assessments, not a systematic novelty
clearance. Full-text checks of historical-provenance loss, multi-generation
latent safety, uncertainty and repair minimality remain pending. Continue the
bounded evaluation without retuning; repeat the literature audit before locking
paper claims. Do not represent unmentioned abstract capabilities as absent.

## Historical context

The 2026-08-26 Week-1 audit recorded CONTINUE, MEDIUM-HIGH risk, no pivot and
required narrowing, without verified literature rows. That conclusion is
retained as context; historical closeout files are unchanged.

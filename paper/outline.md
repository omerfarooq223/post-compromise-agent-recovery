# Manuscript outline — v0.1 assembly

Updated 2026-09-06 after the Week-8 claim freeze. The complete draft is `main.tex`; quantitative source assets remain the frozen Week-7 tables and figures.

**Primary working title:** Post-Compromise Recovery of Self-Evolving Agent State Under Incomplete Provenance: A Controlled Empirical Study.

Alternatives considered (not printed as titles):
- Recovering Persistent Agent State Under Incomplete Provenance: An Empirical Study.
- Security and Preservation Limits in Post-Compromise Agent-State Recovery.

## Actual manuscript organization

1. Introduction — motivation, scoped intersection, three empirical contributions; system description is not a separate uniqueness claim.
2. Related Work — persistence threats; auditing/attribution; dependency recovery; skill graphs; explicit AEGIS-Care overlap.
3. Threat Model, Definitions, and Problem — artifact/version semantics, known diagnosis, visible evidence, CAD operationalization, selective-repair objective.
4. Benchmark — canonical cases and CAD extension, hidden/visible separation, masks, representative P5/P1 tests.
5. Integrated Recovery Prototype — candidate inference; one selected hypothesis; five-replay decision; bounded downstream evidence; actions and verification feedback.
6. Experimental Setup — six methods, six proposed variants, pairing/counts, exact model/settings/seeds, operational metric caveat and descriptive statistics.
7. Results — trade-off; requested/realized loss; detection/prevention horizon; all ablations; overlapping failure diagnostics and pooled surface; clean-control specificity in main text.
8. Discussion — security/preservation, incomplete evidence, reconstruction limitations, causal horizon, uncertainty and verification.
9. Limitations — synthetic scope, one model/family, small graphs, replay horizon, false positives, recall, control damage, brittleness and overlap.
10. Ethics and Responsible Scope.
11. Conclusion — bounded empirical findings only.
12. Appendix A — reproducibility and metric denominator accounting.
13. References — 17 verified primary paper/proposal entries.

Five generated tables and five existing figures are integrated. `manuscript_claim_audit.md` records wording and evidence compliance. `build_notes.md` records build/QA and submission metadata still needed.

## Superseded planning snapshot

The following is preserved as historical planning. Its statements that final results are uncollected, its pending novelty wording, and optional analyses are superseded by the completed Week-7 evidence and Week-8 claim registry. They do not authorize new experiments or claims.

# Paper Outline

This retains the original manuscript skeleton, aligned on 5 September 2026 with Week 6 and Final Evaluation v0.1. Final results remain uncollected; entries below are planned analyses.

## 1. Introduction

- State the post-compromise recovery problem for self-evolving agents under incomplete provenance.
- Explain why complete-provenance recovery assumptions are insufficient.
- Present the bounded research question and evidence-backed contributions.

## 2. Related Work

- Organize verified literature on self-evolution poisoning, provenance and lineage, selective repair, semantic tracing, and counterfactual attribution.
- Use the closest-work matrix to distinguish overlap from the remaining research gap.

## 3. Threat Model & Definitions

- Define latent causal contamination and artifact-relative Causal Activation Depth (CAD); distinguish local safety from causal cleanliness.

- State the diagnosed-ancestor starting condition, controlled synthetic setting, available evidence, assumptions, and non-claims.
- Define ancestor, descendant, exposure, influence, causal contamination, false exposure, provenance loss, counterfactual validation, and minimal repair.

## 4. Benchmark

- Retain canonical Benchmark v0.1; describe the separate Week-7 CAD extension and its controlled transition mechanism without treating fixture truth as LLM evidence.

- Describe hidden ground-truth graph generation and its separation from recovery-visible provenance.
- Document scenario families, provenance-masking protocol, security tests, and benign-utility tests after those designs are frozen.

## 5. Method

- Explain local and one-generation cross-generation counterfactual validation, uncertainty decisions, final verification and bounded verification-guided repair. Discuss selective minimality as an objective, not a proven global optimum.

- Describe explicit lineage traversal, missing-edge candidate inference, counterfactual behavioral validation, and minimal repair selection.
- Keep uncertainty and behavioral-dependence evidence distinct from universal causal proof.

## 6. Experimental Setup

- Use `eval/final_evaluation_spec.md`: requested/realized provenance loss, CAD 0–3, fixed masking and replay seeds, recovery-visible phase followed by hidden evaluation, and a separately labelled Oracle comparison.

- Record models, runtimes, configurations, prompt versions, seeds, baselines, metrics, hardware, and reproducibility procedures.
- Explain trial repetition and statistical analysis once frozen.

## 7. Results

- Reserve separate security, utility, minimality, lineage-inference and latent-contamination tables; compare observed acceptance with downstream activation prevention. Separate canonical results from deeper extension results.

- Reserve for measured security restoration, benign-utility retention, recovery minimality, lineage reconstruction, and cost results.
- Do not add claims until supported by reproducible manifests and analysis.

## 8. Ablations & Failure Boundaries

- Pre-register no inference, no counterfactual, local-only versus cross-generation validation, no feedback verification, and forced-binary evaluation. Analyze provenance loss × activation depth as a Recoverability Surface; report uncertainty, failures and non-monotonic patterns without inventing boundaries.

- Analyze provenance loss, evidence-source removal, evolution depth, model stochasticity, and counterfactual repetitions.
- Report where recovery becomes unreliable and where the hypothesis is weakened.

## 9. Limitations & Ethics

- State limits from incomplete or destroyed evidence, synthetic tasks, model variability, and bounded external validity.
- Reiterate the fictional, controlled, authorized evaluation scope and relevant misuse safeguards.

## 10. Conclusion

- Summarize only what the experiments demonstrate.
- State the observed recoverability boundary and avoid universal recovery or causal-proof claims.

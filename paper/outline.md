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

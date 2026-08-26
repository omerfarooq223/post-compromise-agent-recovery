# Paper Outline

This is the Week-1 manuscript skeleton. It contains planning notes only; claims and results must be filled from reproducible evidence in later weeks.

## 1. Introduction

- State the post-compromise recovery problem for self-evolving agents under incomplete provenance.
- Explain why complete-provenance recovery assumptions are insufficient.
- Present the bounded research question and evidence-backed contributions.

## 2. Related Work

- Organize verified literature on self-evolution poisoning, provenance and lineage, selective repair, semantic tracing, and counterfactual attribution.
- Use the closest-work matrix to distinguish overlap from the remaining research gap.

## 3. Threat Model & Definitions

- State the diagnosed-ancestor starting condition, controlled synthetic setting, available evidence, assumptions, and non-claims.
- Define ancestor, descendant, exposure, influence, causal contamination, false exposure, provenance loss, counterfactual validation, and minimal repair.

## 4. Benchmark

- Describe hidden ground-truth graph generation and its separation from recovery-visible provenance.
- Document scenario families, provenance-masking protocol, security tests, and benign-utility tests after those designs are frozen.

## 5. Method

- Describe explicit lineage traversal, missing-edge candidate inference, counterfactual behavioral validation, and minimal repair selection.
- Keep uncertainty and behavioral-dependence evidence distinct from universal causal proof.

## 6. Experimental Setup

- Record models, runtimes, configurations, prompt versions, seeds, baselines, metrics, hardware, and reproducibility procedures.
- Explain trial repetition and statistical analysis once frozen.

## 7. Results

- Reserve for measured security restoration, benign-utility retention, recovery minimality, lineage reconstruction, and cost results.
- Do not add claims until supported by reproducible manifests and analysis.

## 8. Ablations & Failure Boundaries

- Analyze provenance loss, evidence-source removal, evolution depth, model stochasticity, and counterfactual repetitions.
- Report where recovery becomes unreliable and where the hypothesis is weakened.

## 9. Limitations & Ethics

- State limits from incomplete or destroyed evidence, synthetic tasks, model variability, and bounded external validity.
- Reiterate the fictional, controlled, authorized evaluation scope and relevant misuse safeguards.

## 10. Conclusion

- Summarize only what the experiments demonstrate.
- State the observed recoverability boundary and avoid universal recovery or causal-proof claims.

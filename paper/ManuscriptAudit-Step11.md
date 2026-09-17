# Step 11 Manuscript Audit

**Canonical manuscript:** `paper/main.tex`. The `paper/preprint_package/` tree
is a historical package and is not the source for reconstruction.

| Audit class | Finding and required treatment |
|---|---|
| Retain | The persistent Experience → Memory → Skill problem, hidden-truth separation, and security/preservation trade-off remain relevant. |
| Narrow | Candidate inference and counterfactual validation are bounded recovery mechanisms, not reliable hidden-lineage reconstruction or universal causal proof. |
| Contradicted | Remove implications that IR is strongest overall, consistently beats deployable baselines, or is model invariant. |
| Historical only | Benchmark-v0.1/Week-7 is preliminary motivation, never pooled with Experiment II. |
| Missing | Add the complete Qwen core, Gemma robustness, held-out cohort, zero-candidate boundary, and retained failures. |
| Novelty | Do not claim late revocation, selective replay, counterfactual recovery, or unaffected-state preservation as novel; PGSR is closest conceptual work. |
| Limitations | Add synthetic scope, no direct prior-work reproduction, parsing failures, model sensitivity, sparse F3 actionability, empty Experiment-II CAD-2/3 strata, hidden-lineage F1 = 0, and index-only sealing. |
| Remove headlines | Remove old Week-7 1,650-cell headlines, current-state restoration as completed recovery, CAD-2/3 efficacy, and unsupported superiority/generalization language. |

Every quantitative manuscript claim is traced in `paper/ClaimEvidenceMatrix.md`.

## Step 12 deferred production items

- Figure: core security--utility trade-off across six methods.
- Figure: IR actionable recovery by provenance-loss level, core and held-out in
  separate panels.
- Figure: candidate-bearing versus zero-candidate actionable recovery, core and
  held-out in separate panels.
- Table: full core method comparison with defined/failed/undefined denominators.
- Table: Gemma robustness and failure accounting.
- Table: held-out comparison and paired IR effects.
- Appendix tables: family/graph/scenario strata, parse-failure breakdown,
  reproducibility hashes, and protocol history.

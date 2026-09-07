# Week 4 Closeout: Missing-Lineage Inference v0.1

## Objective

Week 4 reconstructed plausible missing provenance dependencies from surviving,
recovery-visible evidence. It produced directional candidate edges with
transparent evidence, deterministic scoring and ranking, a development-only
calibrated threshold, and a held-out reliability evaluation. It did not infer
causal contamination, make recovery decisions, or perform counterfactual
validation.

## Frozen Inference v0.1

`recovery.INFERENCE_VERSION` is `"0.1"`. The following configuration is frozen
and must not be changed using held-out observations:

- Features: semantic, temporal, retrieval, and shared context.
- Weights: `0.25 / 0.25 / 0.25 / 0.25`.
- Inclusive candidate threshold: `0.55`.
- Candidate generation: every recovery-visible directional pair whose parent
  is strictly earlier, is not a self-edge or visible edge, and does not create
  an obvious visible-graph cycle.
- Candidate ID: directional SHA-256 over the visible parent and child version
  IDs using `candidate-edge-sha256-v1`.
- Ranking: combined score descending, then candidate ID ascending.
- Output: individual feature values, evidence explanations, combined score,
  and deterministic rank remain visible.

Candidate generation and feature extraction are deterministic and use no live
LLM calls.

## Completed work

### Candidate generation and evidence

The canonical generator enumerates every eligible missing-edge hypothesis from
`VisibleBenchmarkState`. It extracts normalized term-frequency cosine
similarity, temporal decay, direct visible retrieval evidence, and shared
episode/task evidence. Hidden lineage, labels, and masking metadata are not
recovery-facing inputs.

### Scoring and ranking

The scorer uses the frozen equal-weight linear formula. It retains all feature
values and explanations, ranks by score with a stable candidate-ID tie-breaker,
and applies threshold `0.55` only when forming plausible predictions.

### Calibration

Threshold calibration used development scenarios `001` and `002`, seeds
`4401`, `4402`, and `4403`, and requested masks `10`, `25`, `40`, and `60`.
The deterministic grid was `0.00` to `1.00` in `0.05` increments. Selection
maximized micro-F1, then precision, recall, and threshold. Equal weights stayed
fixed. Scenarios `003` and `004` and seeds `4701`-`4703` remained excluded.

### Held-out evaluation and ablations

The held-out matrix used scenarios `003` and `004`, seeds `4701`, `4702`, and
`4703`, and requested masks `0`, `10`, `25`, `40`, and `60`: 30 full-model
cells. Requested and realized masking were recorded separately. All
single-feature and leave-one-out ablations retained threshold `0.55`; no
ablation was recalibrated.

| Model | Precision | Recall | F1 |
|---|---:|---:|---:|
| Full model | 0.264 | 0.889 | 0.407 |
| Semantic only | 0.348 | 0.296 | 0.320 |
| Temporal only | 0.265 | 1.000 | 0.419 |

The combined model beats semantic-only on held-out F1, but it does not
outperform temporal-only. Consequently, there is currently no evidence that
all four evidence sources jointly provide the best lineage reconstruction.
Inference v0.1 is high-recall but low-precision. Candidate over-generation is
the principal limitation, and retrieval evidence is weak in the current
synthetic benchmark. These findings must remain explicit in later paper
claims.

### Failure cases

Representative false positives, false negatives, semantic-dominance errors,
missing-retrieval cases, and plausible non-lineage relationships from the
false-exposure scenario are preserved in `recovery/failure_cases.md`. Difficult
cases were not removed or used to retune the system. Plausible exposure or
influence is not treated as causal contamination.

## Leakage protections

Recovery-facing candidate generation and feature extraction accept only
`VisibleBenchmarkState`. Scoring receives completed candidate features without
hidden truth. Development hidden lineage was used only by calibration after
predictions existed. Held-out hidden lineage was used only for evaluation and
failure labeling after predictions were frozen. It did not alter candidates,
features, scores, ranking, weights, or threshold.

## Preliminary recoverability boundary

Inference quality depends strongly on surviving evidence. Requested masking
does not always equal realized masking on small graphs; in this benchmark, the
requested 10% cells realized 0% loss. Precision and recall vary with realized
provenance loss. The present benchmark does not justify a universal
provenance-loss cutoff or a numeric confidence boundary. Uncertainty and
recoverability must remain empirical questions for later integrated
experiments.

## Research limitations

- The held-out set contains only two small deterministic scenarios and three
  seeds; it does not support claims of statistical significance.
- Low precision means inference candidates cannot be treated as established
  lineage or causal contamination.
- Temporal evidence is unusually strong in the current synthetic timing
  structure and slightly outperforms the combined model by itself.
- Retrieval evidence is sparse after masking and contributes weakly in this
  benchmark.
- The results do not establish a universal provenance-loss boundary or
  generalize beyond the controlled synthetic setting.
- Counterfactual behavioral-dependence evidence and recovery decisions remain
  unimplemented and unevaluated.

## Execution-plan checklist

| Requirement | Status | Evidence |
|---|---|---|
| Edge features defined | PASS | Four normalized, interpretable visible-evidence features |
| Candidate generation implemented | PASS | Deterministic directional eligibility and cycle checks |
| Interpretable scoring implemented | PASS | Frozen equal-weight linear score |
| Threshold calibrated on development scenarios only | PASS | Development-only deterministic sweep selected `0.55` |
| Lineage precision/recall/F1 measured | PASS | Held-out P/R/F1 reported per cell and in aggregate |
| Increasing provenance-loss conditions evaluated | PASS | Requested 0%, 10%, 25%, 40%, and 60% with realized loss recorded |
| Evidence ablation completed | PASS | Four single-feature and four leave-one-out configurations |
| Failure cases preserved | PASS | Five representative diagnostic categories retained |
| Held-out set not used for tuning | PASS | Frozen weights and threshold remained unchanged |
| Inference output contains evidence and ranking | PASS | Features, explanations, combined score, and rank retained |

Checklist totals: **PASS 10 / PENDING 0 / FAIL 0**.

## Week-4 decision gate

The execution-plan gate asks whether missing dependencies can be recovered
better than trivial or semantic-only baselines.

**Decision: CONTINUE WITH CAUTION.**

Inference v0.1 is clearly better than semantic-only on held-out F1, and recall
`0.889` is strong enough to supply candidate descendants to Week-5
counterfactual validation. Precision remains weak, however, and temporal-only
slightly outperforms the combined model. Week 5 should test whether
counterfactual validation can filter false-positive candidates by separating
plausible exposure or influence from genuine behavioral dependence. Inference
must not be retuned on the held-out results before that test.

`WEEK 4 DECISION: COMPLETE — CONTINUE WITH CAUTION TO WEEK 5`

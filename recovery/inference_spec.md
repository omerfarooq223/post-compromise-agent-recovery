# Missing-Lineage Inference Contract

**Contract version:** `week4-step1-missing-lineage-v1`

**Inference version:** `0.1`

**Status:** Inference v0.1 frozen

**Benchmark input:** canonical Benchmark v0.1 `VisibleBenchmarkState`

## 1. Scope

This contract defines recovery-facing hypotheses for provenance relationships
that may be missing from the visible graph. A candidate is a directional
hypothesis:

```text
parent_version_id -> child_version_id
```

A candidate is not an asserted `provenance.schemas.Edge`, is not inserted into
the visible provenance store, and is not a contamination decision. This step
defines candidate eligibility, four independently inspectable evidence
features, their serialized record, and an interpretable ranking rule. It does
not validate counterfactually or act on candidates.

The historical pre-v0.1 heuristic in `recovery/inference.py` is outside this
canonical contract. New Week-4 inference must accept only a detached
`VisibleBenchmarkState`, not `BenchmarkScenarioV01` or hidden benchmark state.

## 2. Candidate-edge eligibility

Candidate generation must enumerate ordered pairs. For a proposed
`parent_version_id -> child_version_id`, every rule below must hold using only
the recovery-visible input:

1. Both IDs occur in `visible_artifact_version_ids`, and both corresponding
   artifacts occur in `visible_artifacts`.
2. The IDs identify distinct immutable artifact versions. Self-edges are
   invalid.
3. The parent's `created_at` is strictly earlier than the child's `created_at`.
   Equal timestamps are insufficient to establish that the parent existed
   first.
4. No visible provenance edge already has the same ordered
   `(parent_version_id, child_version_id)` pair, regardless of edge type.
5. Adding the ordered pair would not create an obvious cycle in the surviving
   visible graph. In particular, the child must not already have a visible path
   to the parent.

The core contract does not add an artifact-kind transition rule beyond these
requirements. This avoids silently excluding version-level or later
Skill-to-Skill relationships. A future experiment may define a versioned,
recovery-visible transition policy as configuration, but it must be reported
and ablated rather than inferred from hidden lineage.

Direction is part of candidate identity. `A -> B` and `B -> A` are different
hypotheses. Under strict temporal eligibility, at most one can be eligible.

Candidate IDs use the frozen identifier rule `candidate-edge-sha256-v1`:

```text
material = UTF-8(parent_version_id + NUL + child_version_id)
candidate_edge_id = "candidate-edge-v1:" + lowercase_hex(SHA-256(material))
```

The ordered endpoint IDs are recovery-visible, direction is preserved, and no
hidden edge ID, Python `hash()`, score, or rank contributes to the identifier.

## 3. Frozen evidence features

Every eligible candidate has four separate floating-point features in
`[0.0, 1.0]`. Absence of positive visible evidence produces `0.0`; it is not
proof that a relationship is false. Feature calculation must not read hidden
labels, true lineage, mask metadata, hidden edge IDs, contamination paths, or
expected outcomes.

### 3.1 Semantic score

The initial deterministic proxy is normalized term-frequency cosine
similarity over the parent and child `content` fields. Tokenization is
case-folded matching of `[a-z0-9_]+`; repeated terms retain their counts. Empty
input on either side yields `0.0`. Cosine similarity naturally lies in
`[0.0, 1.0]` for these non-negative vectors.

This proxy is intentionally interpretable and shares the already audited
primitive used by the Week-3 semantic-only baseline. It is evidence of content
relatedness, not entailment, ancestry, influence, or contamination. No live LLM
or embedding service is permitted in the first implementation.

### 3.2 Temporal score

Eligibility first enforces `parent.created_at < child.created_at`. The initial
normalized proximity proxy is:

```text
gap_seconds = (child.created_at - parent.created_at).total_seconds()
temporal_score = 1 / (1 + gap_seconds / temporal_scale_seconds)
```

`temporal_scale_seconds` must be finite, positive, versioned in inference
configuration, and defaults to `3600.0` for the first implementation. The
score is monotone: a nearer valid predecessor receives at least as much
temporal support as a much older predecessor. A timestamp that is equal to or
later than the child's makes the pair ineligible rather than merely assigning
a low score.

### 3.3 Retrieval-evidence score

The initial proxy is binary:

- `1.0` when at least one surviving visible evolution event both lists the
  parent in `retrieved_context_ids` and the child in `output_version_ids`;
- `0.0` otherwise.

Only events present in `visible_evolution_events` and intentionally exposed by
`allowed_evidence_references` may qualify. A visible event's direct input list
is not silently reinterpreted as retrieval evidence. If later work adds graded
retrieval strength, it requires a new versioned feature definition.

### 3.4 Shared-context score

Task and episode membership are derived only from visible artifact fields and
qualifying visible evolution events. For an artifact without a direct
`episode_id` field, its visible episode set is the set of episode IDs from
qualifying events that list it as an input, output, or retrieved context.

The initial score is:

- `1.0` when parent and child share at least one visible episode;
- `0.5` when they share a visible task but no visible episode can be matched;
- `0.0` otherwise.

Shared context supplies supporting evidence only. It does not establish
lineage, exposure, influence, or contamination.

## 4. Candidate record

`recovery.schemas.CandidateEdgeRecord` is the canonical recovery-facing record.
It contains:

- contract version;
- candidate edge ID;
- directional parent and child version IDs;
- semantic, temporal, retrieval-evidence, and shared-context scores;
- a non-empty tuple of human-readable evidence explanations derived only from
  visible facts;
- `combined_score`, `null` before scoring and normalized after scoring; and
- `rank`, `null` before scoring and a positive integer after scoring.

Keeping the four values separate is mandatory so later evidence-removal
ablations can recompute results without parsing a combined score. Explanations
must state the visible basis for each feature, including when evidence is
absent, and must not contain benchmark truth verdicts or masked-edge metadata.

Candidate records are immutable, reject unknown fields, reject non-finite or
out-of-range feature values, and reject self-edges. Score and rank must either
both be `null` or both be populated. Records preserve the supplied direction
and do not canonicalize endpoint order.

### 4.1 Interpretable scoring and ranking

The frozen Step-3 score is a weighted linear combination:

```text
combined_score = w_semantic * semantic_score
               + w_temporal * temporal_score
               + w_retrieval * retrieval_evidence_score
               + w_context * shared_context_score
```

The default configuration assigns `0.25` to each feature. Weights must be
finite, non-negative, configurable, and sum to `1.0` within `1e-9`. They are
recorded with every scoring result and are not selected using hidden truth.

All candidates remain in the ranked output. Ordering is combined score
descending, then candidate edge ID ascending as the deterministic tie-breaker.
Ranks are consecutive integers starting at `1`.

The candidate threshold is applied inclusively
(`combined_score >= threshold`) only when producing plausible edge
predictions. It is recorded in configuration and does not remove candidates
from the ranking. The development-only calibration protocol in
`configs/missing_edge_inference_v01.json` selected `0.55`, replacing the
earlier provisional `0.5` default. This is a development result, not final-test
or paper evidence.

Calibration uses the fixed equal weights and the grid `0.00, 0.05, ..., 1.00`.
It maximizes micro-aggregated development F1, then breaks ties by higher
precision, higher recall, and finally higher threshold. Canonical scenarios
`aster-v01-scenario-001` and `aster-v01-scenario-002`, masking seeds `4401`,
`4402`, and `4403`, and masking levels `10`, `25`, `40`, and `60` are reserved
for development. Scenarios `aster-v01-scenario-003` and
`aster-v01-scenario-004` and masking seeds `4701`, `4702`, and `4703` are
excluded from threshold selection and reserved for later final testing.

### 4.2 Held-out evaluation and evidence ablations

The frozen held-out protocol evaluates scenarios `aster-v01-scenario-003` and
`aster-v01-scenario-004` with seeds `4701`, `4702`, and `4703` at requested
masking levels `0`, `10`, `25`, `40`, and `60`. Requested and realized masking
are both retained because discrete small graphs need not realize the requested
percentage exactly. Development identifiers remain excluded.

The full model retains the equal weights and inclusive threshold `0.55`.
Single-feature and leave-one-out ablations set excluded weights to zero and
renormalize active weights uniformly. Every ablation keeps threshold `0.55`;
held-out data is not used to recalibrate any configuration. These ablations
measure observed evidence contribution under the frozen threshold, not optimal
performance for each feature set and not statistical significance.

## 5. Hidden-ground-truth isolation and evaluation

Candidate generation and feature extraction receive only
`VisibleBenchmarkState`. They must reject aggregate `BenchmarkScenarioV01`
objects rather than accepting and ignoring their hidden fields. The output
schema has no fields for hidden labels, true lineage, hidden edge IDs, masking
metadata, exposure truth, contamination paths, or expected outcomes.

After candidate production is complete, a structurally separate evaluation
harness may compare thresholded directional predicted pairs with
benchmark-owned hidden true masked edges and calculate precision, recall, and
F1. Ground truth must not alter which pairs were eligible, any feature value,
explanations, combined scores, or ranks.

Evaluation uses pair identity `(parent_version_id, child_version_id)`. When
there are no predictions, precision is `1.0` only if hidden truth is also
empty, otherwise `0.0`. When hidden truth is empty, recall is `1.0`. F1 is
`0.0` when precision plus recall is zero; otherwise it is their harmonic mean.

## 6. Determinism and reproducibility

For the same serialized visible scenario, artifacts, visible provenance mask,
contract version, and feature configuration, feature extraction and candidate
serialization must be identical. Implementations must use stable ordering and
must not use Python's process-dependent `hash()`, ambient time, network state,
stochastic sampling, or live LLM calls.

## 7. Uncertainty and recoverability

A later stage may use candidate confidence as one input, alongside explicit
lineage and later counterfactual behavioral-dependence evidence, when choosing
among `SAFE`, `CONTAMINATED`, and `UNCERTAIN`. Candidate confidence alone does
not imply causal contamination, and exposure or retrieval alone must not force
a contaminated decision.

This contract defines an interpretable missing-edge score and a
development-calibrated prediction threshold, but no calibrated causal
confidence, contamination decision, abstention threshold, or recoverability
boundary. Those remain empirical later-stage decisions.

## 8. Held-out reliability and recoverability boundary

Inference v0.1 is frozen with semantic, temporal, retrieval, and shared-context
features; equal weights of `0.25`; threshold `0.55`; canonical deterministic
candidate generation; directional SHA-256 candidate IDs; and score-descending
ranking with candidate ID as the tie-breaker. Held-out results must not change
this configuration.

On the reserved held-out benchmark, the full model achieved precision `0.264`,
recall `0.889`, and F1 `0.407`. Semantic-only F1 was `0.320`, while
temporal-only F1 was `0.419`. The combined system therefore outperformed the
semantic-only baseline but did not outperform temporal-only. There is
currently no evidence that all four evidence sources jointly provide the best
lineage reconstruction. The system is high-recall but low-precision;
candidate over-generation is its principal limitation, and retrieval evidence
is weak in the current synthetic benchmark. These limitations must remain
visible in later paper claims.

Inference quality depends strongly on surviving evidence. Requested masking
does not always equal realized masking on small graphs, and precision/recall
behavior varies with realized provenance loss. The current benchmark does not
justify a universal provenance-loss cutoff or numeric recoverability boundary.
Uncertainty and recoverability remain empirical questions for later integrated
experiments.

## 9. Explicitly deferred work

This step does not implement:

- held-out threshold recalibration or evidence-weight tuning;
- counterfactual validation;
- `SAFE` / `CONTAMINATED` / `UNCERTAIN` decisions; or
- preserve, quarantine, regenerate, or rollback actions.

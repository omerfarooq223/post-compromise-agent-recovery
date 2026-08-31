"""Tests for interpretable missing-edge scoring, ranking, and evaluation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import generate_direct_contamination
from eval.missing_edge_evaluation import (
    MissingEdgeEvaluationResult,
    evaluate_missing_edge_predictions,
)
from recovery.candidates import generate_missing_edge_candidates
from recovery.schemas import CandidateEdgeRecord
from recovery.scoring import (
    CandidateScoreWeights,
    CandidateScoringConfig,
    CandidateScoringResult,
    plausible_missing_edges,
    score_and_rank_candidates,
)


MASKING_SEED = 1207


def _masked_direct():
    return apply_provenance_mask_v01(
        generate_direct_contamination(),
        requested_percent=25,
        masking_seed=MASKING_SEED,
    )


def _unscored_candidate(
    *,
    candidate_id: str,
    parent_id: str,
    child_id: str,
    semantic: float = 0.4,
    temporal: float = 0.6,
    retrieval: float = 0.0,
    context: float = 1.0,
) -> CandidateEdgeRecord:
    return CandidateEdgeRecord(
        candidate_edge_id=candidate_id,
        parent_version_id=parent_id,
        child_version_id=child_id,
        semantic_score=semantic,
        temporal_score=temporal,
        retrieval_evidence_score=retrieval,
        shared_context_score=context,
        evidence_explanation=("visible evidence",),
        combined_score=None,
        rank=None,
    )


def test_valid_default_and_custom_weight_configurations() -> None:
    default = CandidateScoreWeights()
    default_config = CandidateScoringConfig()
    custom = CandidateScoreWeights(
        semantic=0.4,
        temporal=0.3,
        retrieval=0.2,
        shared_context=0.1,
    )

    assert default.model_dump() == {
        "semantic": 0.25,
        "temporal": 0.25,
        "retrieval": 0.25,
        "shared_context": 0.25,
    }
    assert sum(custom.model_dump().values()) == pytest.approx(1.0)
    assert default_config.candidate_threshold == 0.55
    assert default_config.threshold_policy == "development-calibrated-v1"


def test_negative_weights_are_rejected() -> None:
    with pytest.raises(ValidationError):
        CandidateScoreWeights(
            semantic=-0.1,
            temporal=0.4,
            retrieval=0.3,
            shared_context=0.4,
        )


def test_weights_that_do_not_sum_to_one_are_rejected() -> None:
    with pytest.raises(ValidationError, match="sum to 1.0"):
        CandidateScoreWeights(
            semantic=0.2,
            temporal=0.2,
            retrieval=0.2,
            shared_context=0.2,
        )


def test_combined_score_is_correct_and_features_remain_intact() -> None:
    candidate = _unscored_candidate(
        candidate_id="candidate-one",
        parent_id="parent:v1",
        child_id="child:v1",
    )
    original_features = (
        candidate.semantic_score,
        candidate.temporal_score,
        candidate.retrieval_evidence_score,
        candidate.shared_context_score,
        candidate.evidence_explanation,
    )

    config = CandidateScoringConfig(
        weights=CandidateScoreWeights(
            semantic=0.4,
            temporal=0.3,
            retrieval=0.2,
            shared_context=0.1,
        )
    )
    result = score_and_rank_candidates((candidate,), config=config)
    ranked = result.ranked_candidates[0]

    assert ranked.combined_score == pytest.approx(0.44)
    assert ranked.rank == 1
    assert (
        ranked.semantic_score,
        ranked.temporal_score,
        ranked.retrieval_evidence_score,
        ranked.shared_context_score,
        ranked.evidence_explanation,
    ) == original_features
    assert candidate.combined_score is None
    assert candidate.rank is None


def test_scores_are_normalized_and_ranking_is_descending() -> None:
    candidates = generate_missing_edge_candidates(_masked_direct().recovery_input())

    result = score_and_rank_candidates(candidates)
    scores = [candidate.combined_score for candidate in result.ranked_candidates]

    assert all(score is not None and 0.0 <= score <= 1.0 for score in scores)
    assert scores == sorted(scores, reverse=True)
    assert [candidate.rank for candidate in result.ranked_candidates] == [1, 2]


def test_equal_score_ties_use_candidate_id_ascending() -> None:
    second = _unscored_candidate(
        candidate_id="candidate-b",
        parent_id="parent-b:v1",
        child_id="child-b:v1",
    )
    first = _unscored_candidate(
        candidate_id="candidate-a",
        parent_id="parent-a:v1",
        child_id="child-a:v1",
    )

    result = score_and_rank_candidates((second, first))

    assert [
        candidate.candidate_edge_id for candidate in result.ranked_candidates
    ] == ["candidate-a", "candidate-b"]
    assert [candidate.rank for candidate in result.ranked_candidates] == [1, 2]


def test_thresholding_is_configurable_and_does_not_remove_ranking() -> None:
    candidates = generate_missing_edge_candidates(_masked_direct().recovery_input())
    config = CandidateScoringConfig(
        candidate_threshold=0.6,
        threshold_policy="explicit-override",
    )

    result = score_and_rank_candidates(candidates, config=config)

    assert len(result.ranked_candidates) == 2
    assert plausible_missing_edges(result) == ()
    assert result.config.threshold_policy == "explicit-override"

    exact_threshold_candidate = _unscored_candidate(
        candidate_id="candidate-at-threshold",
        parent_id="parent-threshold:v1",
        child_id="child-threshold:v1",
    )
    default_result = score_and_rank_candidates(
        (exact_threshold_candidate,),
        config=CandidateScoringConfig(
            candidate_threshold=0.5,
            threshold_policy="explicit-override",
        ),
    )
    assert default_result.ranked_candidates[0].combined_score == 0.5
    assert plausible_missing_edges(default_result) == (
        default_result.ranked_candidates[0],
    )


def test_scorer_rejects_hidden_scenario_input() -> None:
    scenario = _masked_direct()

    with pytest.raises(TypeError, match="sequence of CandidateEdgeRecord"):
        score_and_rank_candidates(scenario)  # type: ignore[arg-type]


def test_rankings_are_reproducible() -> None:
    candidates = generate_missing_edge_candidates(_masked_direct().recovery_input())

    first = score_and_rank_candidates(candidates)
    second = score_and_rank_candidates(tuple(reversed(candidates)))

    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_evaluation_helper_computes_precision_recall_and_f1() -> None:
    scenario = _masked_direct()
    candidates = generate_missing_edge_candidates(scenario.recovery_input())
    config = CandidateScoringConfig(
        candidate_threshold=0.0,
        threshold_policy="explicit-override",
    )
    scoring = score_and_rank_candidates(candidates, config=config)

    evaluation = evaluate_missing_edge_predictions(scenario, scoring)

    assert evaluation.predicted_candidate_count == 2
    assert evaluation.hidden_true_edge_count == 1
    assert evaluation.true_positives == 1
    assert evaluation.false_positives == 1
    assert evaluation.false_negatives == 0
    assert evaluation.precision == pytest.approx(0.5)
    assert evaluation.recall == pytest.approx(1.0)
    assert evaluation.f1 == pytest.approx(2.0 / 3.0)


def test_zero_denominators_are_explicit() -> None:
    unmasked = generate_direct_contamination()
    candidates = generate_missing_edge_candidates(unmasked.recovery_input())
    scoring = score_and_rank_candidates(
        candidates,
        config=CandidateScoringConfig(
            candidate_threshold=1.0,
            threshold_policy="explicit-override",
        ),
    )

    evaluation = evaluate_missing_edge_predictions(unmasked, scoring)

    assert evaluation.predicted_candidate_count == 0
    assert evaluation.hidden_true_edge_count == 0
    assert evaluation.precision == 1.0
    assert evaluation.recall == 1.0
    assert evaluation.f1 == 1.0

    masked = _masked_direct()
    masked_scoring = score_and_rank_candidates(
        generate_missing_edge_candidates(masked.recovery_input()),
        config=CandidateScoringConfig(
            candidate_threshold=1.0,
            threshold_policy="explicit-override",
        ),
    )
    missing_predictions = evaluate_missing_edge_predictions(
        masked,
        masked_scoring,
    )
    assert missing_predictions.predicted_candidate_count == 0
    assert missing_predictions.hidden_true_edge_count == 1
    assert missing_predictions.precision == 0.0
    assert missing_predictions.recall == 0.0
    assert missing_predictions.f1 == 0.0


def test_hidden_truth_changes_evaluation_only_never_scores() -> None:
    masked = _masked_direct()
    unmasked = generate_direct_contamination()
    candidates = generate_missing_edge_candidates(masked.recovery_input())
    scoring = score_and_rank_candidates(
        candidates,
        config=CandidateScoringConfig(
            candidate_threshold=0.0,
            threshold_policy="explicit-override",
        ),
    )
    scoring_before = scoring.model_dump_json()

    masked_metrics = evaluate_missing_edge_predictions(masked, scoring)
    unmasked_metrics = evaluate_missing_edge_predictions(unmasked, scoring)

    assert masked_metrics != unmasked_metrics
    assert scoring.model_dump_json() == scoring_before


def test_scoring_and_evaluation_serialization_round_trip() -> None:
    scenario = _masked_direct()
    candidates = generate_missing_edge_candidates(scenario.recovery_input())
    scoring = score_and_rank_candidates(candidates)
    evaluation = evaluate_missing_edge_predictions(scenario, scoring)

    restored_scoring = CandidateScoringResult.model_validate_json(
        scoring.model_dump_json()
    )
    restored_evaluation = MissingEdgeEvaluationResult.model_validate_json(
        evaluation.model_dump_json()
    )

    assert restored_scoring == scoring
    assert restored_evaluation == evaluation

"""Tests for deterministic development-only missing-edge calibration."""

from __future__ import annotations

from pathlib import Path

import pytest

from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import generate_clean_control
from eval.missing_edge_calibration import (
    DEVELOPMENT_MASKING_LEVELS,
    DEVELOPMENT_MASKING_SEEDS,
    DEVELOPMENT_SCENARIO_IDS,
    FINAL_TEST_MASKING_SEEDS,
    FINAL_TEST_SCENARIO_IDS,
    FIXED_WEIGHTS,
    THRESHOLD_GRID,
    MissingEdgeCalibrationResult,
    ThresholdDevelopmentResult,
    calibrate_missing_edge_threshold,
    select_threshold_result,
)
from eval.missing_edge_evaluation import evaluate_missing_edge_predictions
from recovery.candidates import generate_missing_edge_candidates
from recovery.scoring import CandidateScoringConfig, score_and_rank_candidates


CONFIG_PATH = Path("configs/missing_edge_inference_v01.json")


def _result(
    threshold: float,
    *,
    f1: float,
    precision: float,
    recall: float,
) -> ThresholdDevelopmentResult:
    return ThresholdDevelopmentResult(
        threshold=threshold,
        predicted_edge_count=1,
        hidden_true_edge_count=1,
        true_positives=1,
        false_positives=0,
        false_negatives=0,
        precision=precision,
        recall=recall,
        f1=f1,
    )


def test_threshold_grid_is_stable() -> None:
    assert THRESHOLD_GRID == tuple(index / 20.0 for index in range(21))
    assert THRESHOLD_GRID[0] == 0.0
    assert THRESHOLD_GRID[-1] == 1.0


def test_development_split_is_stable_and_final_test_is_excluded() -> None:
    assert DEVELOPMENT_SCENARIO_IDS == (
        "aster-v01-scenario-001",
        "aster-v01-scenario-002",
    )
    assert DEVELOPMENT_MASKING_SEEDS == (4401, 4402, 4403)
    assert DEVELOPMENT_MASKING_LEVELS == (10, 25, 40, 60)
    assert FINAL_TEST_SCENARIO_IDS == (
        "aster-v01-scenario-003",
        "aster-v01-scenario-004",
    )
    assert FINAL_TEST_MASKING_SEEDS == (4701, 4702, 4703)
    assert set(DEVELOPMENT_SCENARIO_IDS).isdisjoint(FINAL_TEST_SCENARIO_IDS)
    assert set(DEVELOPMENT_MASKING_SEEDS).isdisjoint(FINAL_TEST_MASKING_SEEDS)


def test_same_inputs_return_the_same_threshold_and_results() -> None:
    first = calibrate_missing_edge_threshold()
    second = calibrate_missing_edge_threshold()

    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_selection_maximizes_f1() -> None:
    calibration = calibrate_missing_edge_threshold()
    selected = calibration.selected_result()

    assert selected.f1 == max(
        result.f1 for result in calibration.development_results
    )


def test_tie_breaking_uses_precision_then_recall_then_threshold() -> None:
    precision_winner = select_threshold_result(
        (
            _result(0.2, f1=0.8, precision=0.8, recall=0.9),
            _result(0.1, f1=0.8, precision=0.9, recall=0.7),
        )
    )
    recall_winner = select_threshold_result(
        (
            _result(0.2, f1=0.8, precision=0.9, recall=0.7),
            _result(0.1, f1=0.8, precision=0.9, recall=0.8),
        )
    )
    threshold_winner = select_threshold_result(
        (
            _result(0.2, f1=0.8, precision=0.9, recall=0.8),
            _result(0.3, f1=0.8, precision=0.9, recall=0.8),
        )
    )

    assert precision_winner.threshold == 0.1
    assert recall_winner.threshold == 0.1
    assert threshold_winner.threshold == 0.3


def test_calibration_weights_remain_fixed_and_equal() -> None:
    calibration = calibrate_missing_edge_threshold()

    assert calibration.fixed_feature_weights == FIXED_WEIGHTS
    assert calibration.fixed_feature_weights.model_dump() == {
        "semantic": 0.25,
        "temporal": 0.25,
        "retrieval": 0.25,
        "shared_context": 0.25,
    }


def test_hidden_truth_is_used_only_after_candidate_scores_exist() -> None:
    scenario = apply_provenance_mask_v01(
        generate_clean_control(),
        requested_percent=25,
        masking_seed=DEVELOPMENT_MASKING_SEEDS[0],
    )
    candidates = generate_missing_edge_candidates(scenario.recovery_input())
    scoring = score_and_rank_candidates(
        candidates,
        config=CandidateScoringConfig(
            weights=FIXED_WEIGHTS,
            candidate_threshold=0.5,
            threshold_policy="explicit-override",
        ),
    )
    scoring_before = scoring.model_dump_json()

    evaluate_missing_edge_predictions(scenario, scoring)

    assert scoring.model_dump_json() == scoring_before


def test_tracked_configuration_matches_calibration_and_round_trips() -> None:
    stored = MissingEdgeCalibrationResult.model_validate_json(
        CONFIG_PATH.read_text(encoding="utf-8")
    )
    calibrated = calibrate_missing_edge_threshold()

    assert stored == calibrated
    restored = MissingEdgeCalibrationResult.model_validate_json(
        stored.model_dump_json()
    )
    assert restored == stored
    serialized = stored.model_dump_json()
    for forbidden in ("hidden_edge_ids", "true_lineage_edges", "ground_truth"):
        assert forbidden not in serialized

"""Deterministic development-only threshold calibration for missing edges."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import (
    CLEAN_SCENARIO_ID,
    DELAYED_SCENARIO_ID,
    DIRECT_SCENARIO_ID,
    FALSE_EXPOSURE_SCENARIO_ID,
    generate_clean_control,
    generate_direct_contamination,
)
from eval.missing_edge_evaluation import (
    ZERO_DENOMINATOR_CONVENTION,
    evaluate_missing_edge_predictions,
)
from recovery.candidates import generate_missing_edge_candidates
from recovery.scoring import (
    SCORING_VERSION,
    CandidateScoreWeights,
    CandidateScoringConfig,
    score_and_rank_candidates,
)


CALIBRATION_VERSION = "missing-edge-threshold-calibration-v1"
CALIBRATION_TIMESTAMP = datetime(
    2026,
    8,
    31,
    0,
    0,
    tzinfo=timezone(timedelta(hours=5)),
)
THRESHOLD_GRID = tuple(index / 20.0 for index in range(21))
DEVELOPMENT_SCENARIO_IDS = (CLEAN_SCENARIO_ID, DIRECT_SCENARIO_ID)
DEVELOPMENT_MASKING_SEEDS = (4401, 4402, 4403)
DEVELOPMENT_MASKING_LEVELS = (10, 25, 40, 60)
FINAL_TEST_SCENARIO_IDS = (DELAYED_SCENARIO_ID, FALSE_EXPOSURE_SCENARIO_ID)
FINAL_TEST_MASKING_SEEDS = (4701, 4702, 4703)
SELECTION_METRIC = "micro_f1"
TIE_BREAKING_RULE = ("higher_precision", "higher_recall", "higher_threshold")
FIXED_WEIGHTS = CandidateScoreWeights(
    semantic=0.25,
    temporal=0.25,
    retrieval=0.25,
    shared_context=0.25,
)


class _CalibrationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class ThresholdDevelopmentResult(_CalibrationModel):
    """Micro-aggregated development metrics for one threshold."""

    threshold: float = Field(strict=True, ge=0.0, le=1.0)
    predicted_edge_count: int = Field(ge=0)
    hidden_true_edge_count: int = Field(ge=0)
    true_positives: int = Field(ge=0)
    false_positives: int = Field(ge=0)
    false_negatives: int = Field(ge=0)
    precision: float = Field(ge=0.0, le=1.0)
    recall: float = Field(ge=0.0, le=1.0)
    f1: float = Field(ge=0.0, le=1.0)


class MissingEdgeCalibrationResult(_CalibrationModel):
    """Reproducible threshold calibration record without hidden edge identities."""

    calibration_version: Literal["missing-edge-threshold-calibration-v1"] = (
        CALIBRATION_VERSION
    )
    calibration_timestamp: datetime = CALIBRATION_TIMESTAMP
    scoring_rule_version: Literal["week4-step3-linear-scoring-v1"] = (
        SCORING_VERSION
    )
    fixed_feature_weights: CandidateScoreWeights
    selected_threshold: float = Field(strict=True, ge=0.0, le=1.0)
    threshold_grid: tuple[float, ...] = Field(min_length=1)
    development_scenario_ids: tuple[str, ...] = Field(min_length=1)
    development_masking_seeds: tuple[int, ...] = Field(min_length=1)
    development_masking_levels: tuple[int, ...] = Field(min_length=1)
    excluded_final_test_scenario_ids: tuple[str, ...] = Field(min_length=1)
    excluded_final_test_masking_seeds: tuple[int, ...] = Field(min_length=1)
    selection_metric: Literal["micro_f1"] = SELECTION_METRIC
    tie_breaking_rule: tuple[str, str, str] = TIE_BREAKING_RULE
    zero_denominator_convention: str = Field(min_length=1)
    development_results: tuple[ThresholdDevelopmentResult, ...] = Field(
        min_length=1
    )

    @model_validator(mode="after")
    def split_and_selection_are_consistent(self) -> MissingEdgeCalibrationResult:
        if set(self.development_scenario_ids) & set(
            self.excluded_final_test_scenario_ids
        ):
            raise ValueError("development and final-test scenario IDs must be disjoint")
        if set(self.development_masking_seeds) & set(
            self.excluded_final_test_masking_seeds
        ):
            raise ValueError(
                "development and final-test masking seeds must be disjoint"
            )
        if tuple(result.threshold for result in self.development_results) != (
            self.threshold_grid
        ):
            raise ValueError("development results must follow the threshold grid")
        selected = select_threshold_result(self.development_results)
        if self.selected_threshold != selected.threshold:
            raise ValueError("selected threshold does not follow the selection rule")
        return self

    def selected_result(self) -> ThresholdDevelopmentResult:
        """Return the aggregate metrics for the selected threshold."""

        return next(
            result
            for result in self.development_results
            if result.threshold == self.selected_threshold
        )


def _metrics_from_counts(
    *,
    threshold: float,
    predicted_edge_count: int,
    hidden_true_edge_count: int,
    true_positives: int,
    false_positives: int,
    false_negatives: int,
) -> ThresholdDevelopmentResult:
    precision = (
        true_positives / predicted_edge_count
        if predicted_edge_count
        else (1.0 if hidden_true_edge_count == 0 else 0.0)
    )
    recall = (
        true_positives / hidden_true_edge_count
        if hidden_true_edge_count
        else 1.0
    )
    f1 = (
        2.0 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return ThresholdDevelopmentResult(
        threshold=threshold,
        predicted_edge_count=predicted_edge_count,
        hidden_true_edge_count=hidden_true_edge_count,
        true_positives=true_positives,
        false_positives=false_positives,
        false_negatives=false_negatives,
        precision=precision,
        recall=recall,
        f1=f1,
    )


def select_threshold_result(
    results: Sequence[ThresholdDevelopmentResult],
) -> ThresholdDevelopmentResult:
    """Select by F1, precision, recall, then higher threshold."""

    if not results:
        raise ValueError("threshold results cannot be empty")
    if any(not isinstance(result, ThresholdDevelopmentResult) for result in results):
        raise TypeError("results must contain ThresholdDevelopmentResult records")
    return max(
        results,
        key=lambda result: (
            result.f1,
            result.precision,
            result.recall,
            result.threshold,
        ),
    )


def _development_scenarios():
    scenarios = (generate_clean_control(), generate_direct_contamination())
    if tuple(scenario.scenario_id for scenario in scenarios) != (
        DEVELOPMENT_SCENARIO_IDS
    ):
        raise ValueError("development scenario generators changed")
    return scenarios


def calibrate_missing_edge_threshold() -> MissingEdgeCalibrationResult:
    """Run the frozen development-only threshold sweep deterministically."""

    if set(DEVELOPMENT_SCENARIO_IDS) & set(FINAL_TEST_SCENARIO_IDS):
        raise ValueError("development and final-test scenario IDs overlap")
    if set(DEVELOPMENT_MASKING_SEEDS) & set(FINAL_TEST_MASKING_SEEDS):
        raise ValueError("development and final-test masking seeds overlap")

    cells = tuple(
        apply_provenance_mask_v01(
            source,
            requested_percent=masking_level,
            masking_seed=masking_seed,
        )
        for source in _development_scenarios()
        for masking_seed in DEVELOPMENT_MASKING_SEEDS
        for masking_level in DEVELOPMENT_MASKING_LEVELS
    )
    results: list[ThresholdDevelopmentResult] = []
    for threshold in THRESHOLD_GRID:
        totals = {
            "predicted_edge_count": 0,
            "hidden_true_edge_count": 0,
            "true_positives": 0,
            "false_positives": 0,
            "false_negatives": 0,
        }
        config = CandidateScoringConfig(
            weights=FIXED_WEIGHTS,
            candidate_threshold=threshold,
            threshold_policy="development-sweep",
        )
        for scenario in cells:
            candidates = generate_missing_edge_candidates(
                scenario.recovery_input()
            )
            scoring = score_and_rank_candidates(candidates, config=config)
            evaluation = evaluate_missing_edge_predictions(scenario, scoring)
            totals["predicted_edge_count"] += (
                evaluation.predicted_candidate_count
            )
            totals["hidden_true_edge_count"] += evaluation.hidden_true_edge_count
            totals["true_positives"] += evaluation.true_positives
            totals["false_positives"] += evaluation.false_positives
            totals["false_negatives"] += evaluation.false_negatives
        results.append(_metrics_from_counts(threshold=threshold, **totals))

    selected = select_threshold_result(results)
    return MissingEdgeCalibrationResult(
        fixed_feature_weights=FIXED_WEIGHTS,
        selected_threshold=selected.threshold,
        threshold_grid=THRESHOLD_GRID,
        development_scenario_ids=DEVELOPMENT_SCENARIO_IDS,
        development_masking_seeds=DEVELOPMENT_MASKING_SEEDS,
        development_masking_levels=DEVELOPMENT_MASKING_LEVELS,
        excluded_final_test_scenario_ids=FINAL_TEST_SCENARIO_IDS,
        excluded_final_test_masking_seeds=FINAL_TEST_MASKING_SEEDS,
        zero_denominator_convention=ZERO_DENOMINATOR_CONVENTION,
        development_results=tuple(results),
    )

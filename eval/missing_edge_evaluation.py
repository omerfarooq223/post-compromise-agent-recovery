"""Evaluation-only comparison of predictions with masked hidden true edges."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from benchmark.schemas import BenchmarkScenarioV01
from recovery.scoring import (
    SCORING_VERSION,
    CandidateScoringResult,
    plausible_missing_edges,
)


ZERO_DENOMINATOR_CONVENTION = (
    "precision=1 only when predictions and truth are empty; "
    "recall=1 when truth is empty"
)


class MissingEdgeEvaluationResult(BaseModel):
    """Evaluation metrics against benchmark-owned masked true edges."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    scenario_id: str = Field(min_length=1)
    scoring_version: Literal["week4-step3-linear-scoring-v1"] = SCORING_VERSION
    candidate_threshold: float = Field(strict=True, ge=0.0, le=1.0)
    predicted_candidate_count: int = Field(ge=0)
    hidden_true_edge_count: int = Field(ge=0)
    true_positives: int = Field(ge=0)
    false_positives: int = Field(ge=0)
    false_negatives: int = Field(ge=0)
    precision: float = Field(ge=0.0, le=1.0)
    recall: float = Field(ge=0.0, le=1.0)
    f1: float = Field(ge=0.0, le=1.0)
    zero_denominator_convention: str = Field(min_length=1)


def evaluate_missing_edge_predictions(
    scenario: BenchmarkScenarioV01,
    scoring_result: CandidateScoringResult,
) -> MissingEdgeEvaluationResult:
    """Compare completed predictions with hidden truth after scoring finishes."""

    if not isinstance(scenario, BenchmarkScenarioV01):
        raise TypeError("scenario must be a BenchmarkScenarioV01")
    if not isinstance(scoring_result, CandidateScoringResult):
        raise TypeError("scoring_result must be a CandidateScoringResult")

    predicted = plausible_missing_edges(scoring_result)
    predicted_pairs = {
        (candidate.parent_version_id, candidate.child_version_id)
        for candidate in predicted
    }
    hidden_ids = (
        set(scenario.masking_metadata.hidden_edge_ids)
        if scenario.masking_metadata is not None
        else set()
    )
    hidden_pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in scenario.hidden_ground_truth.true_lineage_edges
        if edge.edge_id in hidden_ids
    }
    if len(hidden_pairs) != len(hidden_ids):
        raise ValueError("hidden edge IDs must resolve to unique directional pairs")

    true_positives = len(predicted_pairs & hidden_pairs)
    false_positives = len(predicted_pairs - hidden_pairs)
    false_negatives = len(hidden_pairs - predicted_pairs)
    precision_denominator = true_positives + false_positives
    recall_denominator = true_positives + false_negatives
    precision = (
        true_positives / precision_denominator
        if precision_denominator
        else (1.0 if not hidden_pairs else 0.0)
    )
    recall = true_positives / recall_denominator if recall_denominator else 1.0
    f1 = (
        2.0 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return MissingEdgeEvaluationResult(
        scenario_id=scenario.scenario_id,
        candidate_threshold=scoring_result.config.candidate_threshold,
        predicted_candidate_count=len(predicted_pairs),
        hidden_true_edge_count=len(hidden_pairs),
        true_positives=true_positives,
        false_positives=false_positives,
        false_negatives=false_negatives,
        precision=precision,
        recall=recall,
        f1=f1,
        zero_denominator_convention=ZERO_DENOMINATOR_CONVENTION,
    )

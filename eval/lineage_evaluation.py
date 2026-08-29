"""Ground-truth evaluation kept separate from visible-only edge inference."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Literal, Sequence

from pydantic import BaseModel, ConfigDict, Field

from benchmark.masking import apply_provenance_mask
from benchmark.schemas import BenchmarkScenario, MaskingLevel
from provenance.schemas import EdgeType
from recovery.inference import (
    MissingLineageCandidate,
    infer_missing_lineage_candidates,
)


DEFAULT_LEVELS: tuple[MaskingLevel, ...] = (0, 20, 40, 60)
EMPTY_SET_CONVENTION = (
    "precision=recall=F1=1.0 when predictions and hidden truth are both empty"
)


class _EvaluationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EdgeIdentity(_EvaluationModel):
    """The fields shared by a candidate and a true provenance edge."""

    source_version_id: str = Field(min_length=1)
    target_version_id: str = Field(min_length=1)
    edge_type: EdgeType


class LineageLevelResult(_EvaluationModel):
    """Candidate-edge metrics for one masked view of a scenario."""

    requested_masking_percent: int = Field(ge=0, le=100)
    realized_masking_percent: float = Field(ge=0, le=100)
    eligible_edge_count: int = Field(ge=0)
    realized_hidden_edge_count: int = Field(ge=0)
    predicted_candidate_count: int = Field(ge=0)
    true_positives: int = Field(ge=0)
    false_positives: int = Field(ge=0)
    false_negatives: int = Field(ge=0)
    precision: float = Field(ge=0, le=1)
    recall: float = Field(ge=0, le=1)
    f1: float = Field(ge=0, le=1)
    hidden_true_edges: tuple[EdgeIdentity, ...]
    predicted_candidates: tuple[MissingLineageCandidate, ...]


class LineageEvaluationRun(_EvaluationModel):
    """Deterministic machine-readable record for the four-level evaluation."""

    schema_version: Literal["week2-day6-lineage-evaluation-v1"]
    run_id: str = Field(min_length=1)
    evaluation_only_ground_truth_access: Literal[True]
    benchmark_version: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    scenario_seed: int
    inference_method: Literal["visible-interpretable-heuristic-v1"]
    empty_set_convention: str = Field(min_length=1)
    results: tuple[LineageLevelResult, ...] = Field(min_length=1)


def _edge_identity(
    source_version_id: str,
    target_version_id: str,
    edge_type: EdgeType,
) -> EdgeIdentity:
    return EdgeIdentity(
        source_version_id=source_version_id,
        target_version_id=target_version_id,
        edge_type=edge_type,
    )


def _identity_key(identity: EdgeIdentity) -> tuple[str, str, EdgeType]:
    return (
        identity.source_version_id,
        identity.target_version_id,
        identity.edge_type,
    )


def evaluate_lineage_candidates(
    scenario: BenchmarkScenario,
    candidates: Sequence[MissingLineageCandidate],
) -> LineageLevelResult:
    """Score visible-only hypotheses against benchmark-only hidden true edges."""

    if not isinstance(scenario, BenchmarkScenario):
        raise TypeError("evaluation requires a BenchmarkScenario")
    hidden_ids = set(scenario.ground_truth.provenance_mask.hidden_edge_ids)
    hidden_true_edges = tuple(
        sorted(
            (
                _edge_identity(
                    edge.parent_version_id,
                    edge.child_version_id,
                    edge.edge_type,
                )
                for edge in scenario.ground_truth.true_lineage
                if edge.edge_id in hidden_ids
            ),
            key=_identity_key,
        )
    )
    if len(hidden_true_edges) != len(hidden_ids):
        raise ValueError("hidden edge record does not resolve against true lineage")

    predicted = tuple(candidates)
    predicted_identities = tuple(
        _edge_identity(
            candidate.source_version_id,
            candidate.target_version_id,
            candidate.predicted_edge_type,
        )
        for candidate in predicted
    )
    predicted_keys = {_identity_key(identity) for identity in predicted_identities}
    if len(predicted_keys) != len(predicted_identities):
        raise ValueError("candidate predictions must be unique")
    hidden_keys = {_identity_key(identity) for identity in hidden_true_edges}

    true_positives = len(predicted_keys & hidden_keys)
    false_positives = len(predicted_keys - hidden_keys)
    false_negatives = len(hidden_keys - predicted_keys)
    precision_denominator = true_positives + false_positives
    recall_denominator = true_positives + false_negatives
    precision = (
        true_positives / precision_denominator
        if precision_denominator
        else (1.0 if not hidden_keys else 0.0)
    )
    recall = true_positives / recall_denominator if recall_denominator else 1.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    mask = scenario.ground_truth.provenance_mask
    return LineageLevelResult(
        requested_masking_percent=mask.config.requested_percent,
        realized_masking_percent=mask.realized_percent or 0.0,
        eligible_edge_count=mask.eligible_true_edge_count,
        realized_hidden_edge_count=len(hidden_true_edges),
        predicted_candidate_count=len(predicted),
        true_positives=true_positives,
        false_positives=false_positives,
        false_negatives=false_negatives,
        precision=precision,
        recall=recall,
        f1=f1,
        hidden_true_edges=hidden_true_edges,
        predicted_candidates=predicted,
    )


def evaluate_masked_scenario(scenario: BenchmarkScenario) -> LineageLevelResult:
    """Run inference on a detached visible view, then evaluate separately."""

    candidates = infer_missing_lineage_candidates(scenario.recovery_input())
    return evaluate_lineage_candidates(scenario, candidates)


def evaluate_masking_levels(
    source: BenchmarkScenario,
    levels: Iterable[MaskingLevel] = DEFAULT_LEVELS,
) -> LineageEvaluationRun:
    """Evaluate one source scenario under each requested deterministic mask."""

    results = tuple(
        evaluate_masked_scenario(apply_provenance_mask(source, level).scenario)
        for level in levels
    )
    return LineageEvaluationRun(
        schema_version="week2-day6-lineage-evaluation-v1",
        run_id="week2-day6-day3-lineage-evaluation-001",
        evaluation_only_ground_truth_access=True,
        benchmark_version=source.metadata.benchmark_version,
        scenario_id=source.metadata.scenario_id,
        scenario_seed=source.metadata.random_seed,
        inference_method="visible-interpretable-heuristic-v1",
        empty_set_convention=EMPTY_SET_CONVENTION,
        results=results,
    )


def save_lineage_evaluation(
    result: LineageEvaluationRun,
    output_path: Path,
) -> Path:
    """Write a stable JSON evaluation record and return its location."""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(result.model_dump(mode="json"), indent=2, sort_keys=True)
    output_path.write_text(f"{payload}\n", encoding="utf-8")
    return output_path

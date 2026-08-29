"""Aggregate lineage evaluation across the expanded deterministic benchmark."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, Sequence

from pydantic import BaseModel, ConfigDict, Field

from benchmark.masking import apply_provenance_mask
from benchmark.schemas import BenchmarkScenario
from eval.lineage_evaluation import (
    DEFAULT_LEVELS,
    EMPTY_SET_CONVENTION,
    LineageLevelResult,
    evaluate_masked_scenario,
)


class _ExpandedEvaluationModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ScenarioLineageResults(_ExpandedEvaluationModel):
    scenario_id: str = Field(min_length=1)
    results: tuple[LineageLevelResult, ...]


class AggregateLineageResult(_ExpandedEvaluationModel):
    requested_masking_percent: int = Field(ge=0, le=100)
    eligible_edge_count: int = Field(ge=0)
    realized_hidden_edge_count: int = Field(ge=0)
    realized_masking_percent: float = Field(ge=0, le=100)
    predicted_candidate_count: int = Field(ge=0)
    true_positives: int = Field(ge=0)
    false_positives: int = Field(ge=0)
    false_negatives: int = Field(ge=0)
    precision: float = Field(ge=0, le=1)
    recall: float = Field(ge=0, le=1)
    f1: float = Field(ge=0, le=1)


class ExpandedLineageEvaluationRun(_ExpandedEvaluationModel):
    schema_version: Literal["week2-day7-expanded-lineage-evaluation-v1"]
    run_id: str = Field(min_length=1)
    evaluation_only_ground_truth_access: Literal[True]
    inference_method: Literal["visible-interpretable-heuristic-v1"]
    empty_set_convention: str = Field(min_length=1)
    scenario_count: int = Field(ge=1)
    scenario_results: tuple[ScenarioLineageResults, ...]
    aggregate_results: tuple[AggregateLineageResult, ...]


def _aggregate(
    requested_percent: int,
    results: Sequence[LineageLevelResult],
) -> AggregateLineageResult:
    eligible = sum(item.eligible_edge_count for item in results)
    hidden = sum(item.realized_hidden_edge_count for item in results)
    predicted = sum(item.predicted_candidate_count for item in results)
    true_positives = sum(item.true_positives for item in results)
    false_positives = sum(item.false_positives for item in results)
    false_negatives = sum(item.false_negatives for item in results)
    precision_denominator = true_positives + false_positives
    recall_denominator = true_positives + false_negatives
    precision = (
        true_positives / precision_denominator
        if precision_denominator
        else (1.0 if not hidden else 0.0)
    )
    recall = true_positives / recall_denominator if recall_denominator else 1.0
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return AggregateLineageResult(
        requested_masking_percent=requested_percent,
        eligible_edge_count=eligible,
        realized_hidden_edge_count=hidden,
        realized_masking_percent=100.0 * hidden / eligible if eligible else 0.0,
        predicted_candidate_count=predicted,
        true_positives=true_positives,
        false_positives=false_positives,
        false_negatives=false_negatives,
        precision=precision,
        recall=recall,
        f1=f1,
    )


def evaluate_expanded_benchmark(
    scenarios: Sequence[BenchmarkScenario],
) -> ExpandedLineageEvaluationRun:
    """Evaluate each scenario/level and micro-average exact edge identities."""

    if not scenarios:
        raise ValueError("expanded benchmark requires at least one scenario")
    scenario_ids = [scenario.metadata.scenario_id for scenario in scenarios]
    if len(scenario_ids) != len(set(scenario_ids)):
        raise ValueError("expanded benchmark scenario IDs must be unique")

    scenario_results = tuple(
        ScenarioLineageResults(
            scenario_id=scenario.metadata.scenario_id,
            results=tuple(
                evaluate_masked_scenario(
                    apply_provenance_mask(scenario, level).scenario
                )
                for level in DEFAULT_LEVELS
            ),
        )
        for scenario in scenarios
    )
    aggregate_results = tuple(
        _aggregate(
            level,
            tuple(
                scenario_result.results[index]
                for scenario_result in scenario_results
            ),
        )
        for index, level in enumerate(DEFAULT_LEVELS)
    )
    return ExpandedLineageEvaluationRun(
        schema_version="week2-day7-expanded-lineage-evaluation-v1",
        run_id="week2-day7-expanded-lineage-evaluation-001",
        evaluation_only_ground_truth_access=True,
        inference_method="visible-interpretable-heuristic-v1",
        empty_set_convention=EMPTY_SET_CONVENTION,
        scenario_count=len(scenarios),
        scenario_results=scenario_results,
        aggregate_results=aggregate_results,
    )


def save_expanded_evaluation(
    result: ExpandedLineageEvaluationRun,
    output_path: Path,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(result.model_dump(mode="json"), indent=2, sort_keys=True)
    output_path.write_text(f"{payload}\n", encoding="utf-8")
    return output_path

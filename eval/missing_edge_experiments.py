"""Deterministic held-out experiments for missing-lineage inference v0.1.

This module freezes the Week-4 held-out protocol. Recovery-visible state is
passed through candidate generation and scoring before hidden masked edges are
given to the evaluation helper. The calibrated threshold is never recomputed.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import (
    DELAYED_SCENARIO_ID,
    FALSE_EXPOSURE_SCENARIO_ID,
    generate_delayed_contamination,
    generate_false_exposure,
)
from benchmark.schemas import BenchmarkScenarioV01, VisibleBenchmarkState
from eval.missing_edge_calibration import (
    DEVELOPMENT_MASKING_SEEDS,
    DEVELOPMENT_SCENARIO_IDS,
    FINAL_TEST_MASKING_SEEDS,
    FINAL_TEST_SCENARIO_IDS,
    FIXED_WEIGHTS,
)
from eval.missing_edge_evaluation import (
    MissingEdgeEvaluationResult,
    evaluate_missing_edge_predictions,
)
from recovery.candidates import generate_missing_edge_candidates
from recovery.schemas import CandidateEdgeRecord
from recovery.scoring import (
    DEFAULT_CANDIDATE_THRESHOLD,
    SCORING_VERSION,
    CandidateScoreWeights,
    CandidateScoringConfig,
    CandidateScoringResult,
    plausible_missing_edges,
    score_and_rank_candidates,
)


EXPERIMENT_VERSION = "week4-held-out-lineage-evaluation-v1"
FROZEN_THRESHOLD = 0.55
HELD_OUT_SCENARIO_IDS = (DELAYED_SCENARIO_ID, FALSE_EXPOSURE_SCENARIO_ID)
HELD_OUT_MASKING_SEEDS = (4701, 4702, 4703)
HELD_OUT_MASKING_LEVELS_PERCENT = (0, 10, 25, 40, 60)
EXPECTED_HELD_OUT_CELL_COUNT = (
    len(HELD_OUT_SCENARIO_IDS)
    * len(HELD_OUT_MASKING_SEEDS)
    * len(HELD_OUT_MASKING_LEVELS_PERCENT)
)

AblationName = Literal[
    "full_model",
    "semantic_only",
    "temporal_only",
    "retrieval_only",
    "shared_context_only",
    "without_semantic",
    "without_temporal",
    "without_retrieval",
    "without_shared_context",
]

FailureCategory = Literal[
    "false_positive",
    "false_negative",
    "semantic_dominance",
    "missing_retrieval_evidence",
    "false_exposure_plausibility",
]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AblationConfiguration(_StrictModel):
    """One fixed analysis configuration; no configuration is recalibrated."""

    name: AblationName
    weights: CandidateScoreWeights
    threshold: float = Field(ge=0.0, le=1.0)
    threshold_source: Literal["frozen-full-model-development-calibration"]

    @model_validator(mode="after")
    def _require_frozen_threshold(self) -> "AblationConfiguration":
        if not math.isclose(self.threshold, FROZEN_THRESHOLD, abs_tol=1e-12):
            raise ValueError("held-out ablations must retain threshold 0.55")
        return self


class HeldOutCellResult(_StrictModel):
    """Evaluation result for one scenario, seed, and masking-level cell."""

    scenario_id: str
    masking_seed: int
    requested_masking_percent: int
    realized_masking_percent: float = Field(ge=0.0, le=100.0)
    eligible_candidate_count: int = Field(ge=0)
    true_positive_count: int = Field(ge=0)
    false_positive_count: int = Field(ge=0)
    false_negative_count: int = Field(ge=0)
    predicted_edge_count: int = Field(ge=0)
    true_masked_edge_count: int = Field(ge=0)
    precision: float = Field(ge=0.0, le=1.0)
    recall: float = Field(ge=0.0, le=1.0)
    f1: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_counts(self) -> "HeldOutCellResult":
        if self.predicted_edge_count != (
            self.true_positive_count + self.false_positive_count
        ):
            raise ValueError("predictions must equal true positives plus false positives")
        if self.true_masked_edge_count != (
            self.true_positive_count + self.false_negative_count
        ):
            raise ValueError("hidden truth must equal true positives plus false negatives")
        return self


class AggregateMetrics(_StrictModel):
    """Micro-aggregated missing-edge metrics derived from summed counts."""

    cell_count: int = Field(ge=1)
    true_positive_count: int = Field(ge=0)
    false_positive_count: int = Field(ge=0)
    false_negative_count: int = Field(ge=0)
    predicted_edge_count: int = Field(ge=0)
    true_masked_edge_count: int = Field(ge=0)
    precision: float = Field(ge=0.0, le=1.0)
    recall: float = Field(ge=0.0, le=1.0)
    f1: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_counts(self) -> "AggregateMetrics":
        if self.predicted_edge_count != (
            self.true_positive_count + self.false_positive_count
        ):
            raise ValueError("predictions must equal true positives plus false positives")
        if self.true_masked_edge_count != (
            self.true_positive_count + self.false_negative_count
        ):
            raise ValueError("hidden truth must equal true positives plus false negatives")
        return self


class MaskLevelAggregate(_StrictModel):
    """Full-model metrics for a single requested provenance-loss level."""

    requested_masking_percent: int
    mean_realized_masking_percent: float = Field(ge=0.0, le=100.0)
    metrics: AggregateMetrics


class AblationAggregate(_StrictModel):
    """Held-out aggregate for one evidence configuration."""

    configuration: AblationConfiguration
    metrics: AggregateMetrics


class FailureCase(_StrictModel):
    """Minimal post-prediction evidence retained for failure analysis."""

    case_id: str
    category: FailureCategory
    scenario_id: str
    masking_seed: int
    requested_masking_percent: int
    realized_masking_percent: float = Field(ge=0.0, le=100.0)
    parent_version_id: str
    child_version_id: str
    candidate_id: str | None = None
    combined_score: float | None = Field(default=None, ge=0.0, le=1.0)
    semantic_score: float | None = Field(default=None, ge=0.0, le=1.0)
    temporal_score: float | None = Field(default=None, ge=0.0, le=1.0)
    retrieval_evidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    shared_context_score: float | None = Field(default=None, ge=0.0, le=1.0)
    analysis: str


class HeldOutExperimentResult(_StrictModel):
    """Tracked deterministic result of the complete held-out experiment."""

    experiment_version: Literal["week4-held-out-lineage-evaluation-v1"]
    scoring_rule_version: Literal["week4-step3-linear-scoring-v1"]
    threshold: float = Field(ge=0.0, le=1.0)
    threshold_source: Literal["configs/missing_edge_inference_v01.json"]
    held_out_scenario_ids: tuple[str, ...]
    held_out_masking_seeds: tuple[int, ...]
    held_out_masking_levels_percent: tuple[int, ...]
    excluded_development_scenario_ids: tuple[str, ...]
    excluded_development_masking_seeds: tuple[int, ...]
    full_model_weights: CandidateScoreWeights
    full_model_cells: tuple[HeldOutCellResult, ...]
    full_model_aggregate: AggregateMetrics
    full_model_by_masking_level: tuple[MaskLevelAggregate, ...]
    ablation_aggregates: tuple[AblationAggregate, ...]
    failure_cases: tuple[FailureCase, ...]

    @model_validator(mode="after")
    def _validate_protocol(self) -> "HeldOutExperimentResult":
        if not math.isclose(self.threshold, FROZEN_THRESHOLD, abs_tol=1e-12):
            raise ValueError("held-out threshold must remain 0.55")
        if self.held_out_scenario_ids != HELD_OUT_SCENARIO_IDS:
            raise ValueError("unexpected held-out scenario identifiers")
        if self.held_out_masking_seeds != HELD_OUT_MASKING_SEEDS:
            raise ValueError("unexpected held-out masking seeds")
        if self.held_out_masking_levels_percent != (
            HELD_OUT_MASKING_LEVELS_PERCENT
        ):
            raise ValueError("unexpected held-out masking levels")
        if set(self.held_out_scenario_ids) & set(
            self.excluded_development_scenario_ids
        ):
            raise ValueError("development scenarios cannot enter held-out evaluation")
        if set(self.held_out_masking_seeds) & set(
            self.excluded_development_masking_seeds
        ):
            raise ValueError("development seeds cannot enter held-out evaluation")
        if len(self.full_model_cells) != EXPECTED_HELD_OUT_CELL_COUNT:
            raise ValueError("held-out full-model matrix must contain 30 cells")
        if self.full_model_weights != FIXED_WEIGHTS:
            raise ValueError("full-model weights must remain fixed at 0.25 each")
        expected_ablation_names = tuple(
            config.name for config in held_out_ablation_configurations()
        )
        if tuple(
            aggregate.configuration.name
            for aggregate in self.ablation_aggregates
        ) != expected_ablation_names:
            raise ValueError("held-out result must contain every frozen ablation")
        if tuple(
            aggregate.requested_masking_percent
            for aggregate in self.full_model_by_masking_level
        ) != HELD_OUT_MASKING_LEVELS_PERCENT:
            raise ValueError("per-mask aggregates must follow the frozen grid")
        return self


@dataclass(frozen=True)
class _CompletedCell:
    scenario: BenchmarkScenarioV01
    visible_state: VisibleBenchmarkState
    scoring_result: CandidateScoringResult
    metrics: MissingEdgeEvaluationResult
    public_result: HeldOutCellResult


def _weights_for(active_features: Sequence[str]) -> CandidateScoreWeights:
    if not active_features:
        raise ValueError("at least one evidence feature must be active")
    permitted = {"semantic", "temporal", "retrieval", "shared_context"}
    active = set(active_features)
    if not active <= permitted:
        raise ValueError("unknown evidence feature")
    value = 1.0 / len(active)
    return CandidateScoreWeights(
        semantic=value if "semantic" in active else 0.0,
        temporal=value if "temporal" in active else 0.0,
        retrieval=value if "retrieval" in active else 0.0,
        shared_context=value if "shared_context" in active else 0.0,
    )


def held_out_ablation_configurations() -> tuple[AblationConfiguration, ...]:
    """Return the ordered, fixed full-model and ablation configurations."""

    feature_sets: tuple[tuple[AblationName, tuple[str, ...]], ...] = (
        (
            "full_model",
            ("semantic", "temporal", "retrieval", "shared_context"),
        ),
        ("semantic_only", ("semantic",)),
        ("temporal_only", ("temporal",)),
        ("retrieval_only", ("retrieval",)),
        ("shared_context_only", ("shared_context",)),
        (
            "without_semantic",
            ("temporal", "retrieval", "shared_context"),
        ),
        (
            "without_temporal",
            ("semantic", "retrieval", "shared_context"),
        ),
        (
            "without_retrieval",
            ("semantic", "temporal", "shared_context"),
        ),
        (
            "without_shared_context",
            ("semantic", "temporal", "retrieval"),
        ),
    )
    return tuple(
        AblationConfiguration(
            name=name,
            weights=_weights_for(active),
            threshold=FROZEN_THRESHOLD,
            threshold_source="frozen-full-model-development-calibration",
        )
        for name, active in feature_sets
    )


def _held_out_scenarios() -> tuple[BenchmarkScenarioV01, ...]:
    scenarios = (generate_delayed_contamination(), generate_false_exposure())
    if tuple(scenario.scenario_id for scenario in scenarios) != HELD_OUT_SCENARIO_IDS:
        raise RuntimeError("canonical held-out scenario identifiers changed")
    return scenarios


def _assert_frozen_protocol() -> None:
    if HELD_OUT_SCENARIO_IDS != tuple(FINAL_TEST_SCENARIO_IDS):
        raise RuntimeError("held-out scenario split differs from calibration contract")
    if HELD_OUT_MASKING_SEEDS != tuple(FINAL_TEST_MASKING_SEEDS):
        raise RuntimeError("held-out seeds differ from calibration contract")
    if set(HELD_OUT_SCENARIO_IDS) & set(DEVELOPMENT_SCENARIO_IDS):
        raise RuntimeError("development scenario leaked into held-out split")
    if set(HELD_OUT_MASKING_SEEDS) & set(DEVELOPMENT_MASKING_SEEDS):
        raise RuntimeError("development seed leaked into held-out split")
    if not math.isclose(
        FROZEN_THRESHOLD, DEFAULT_CANDIDATE_THRESHOLD, abs_tol=1e-12
    ):
        raise RuntimeError("runtime threshold differs from calibrated threshold")


def _score_visible_state(
    visible_state: VisibleBenchmarkState,
    ablation: AblationConfiguration,
) -> CandidateScoringResult:
    candidates = generate_missing_edge_candidates(visible_state)
    scoring_config = CandidateScoringConfig(
        weights=ablation.weights,
        candidate_threshold=ablation.threshold,
        threshold_policy=(
            "development-calibrated-v1"
            if ablation.name == "full_model"
            else "explicit-override"
        ),
    )
    return score_and_rank_candidates(candidates, config=scoring_config)


def _run_cell(
    *,
    scenario: BenchmarkScenarioV01,
    masking_seed: int,
    masking_percent: int,
    ablation: AblationConfiguration,
) -> _CompletedCell:
    masked = apply_provenance_mask_v01(
        scenario,
        requested_percent=masking_percent,
        masking_seed=masking_seed,
    )

    # This boundary is deliberate: prediction is complete before the evaluation
    # helper receives hidden masked edges.
    scoring_result = _score_visible_state(masked.visible_state, ablation)
    metrics = evaluate_missing_edge_predictions(masked, scoring_result)

    metadata = masked.masking_metadata
    if metadata is None:
        raise RuntimeError("masked scenario must carry masking metadata")
    public_result = HeldOutCellResult(
        scenario_id=scenario.scenario_id,
        masking_seed=masking_seed,
        requested_masking_percent=masking_percent,
        realized_masking_percent=metadata.realized_percent,
        eligible_candidate_count=len(scoring_result.ranked_candidates),
        true_positive_count=metrics.true_positives,
        false_positive_count=metrics.false_positives,
        false_negative_count=metrics.false_negatives,
        predicted_edge_count=metrics.predicted_candidate_count,
        true_masked_edge_count=metrics.hidden_true_edge_count,
        precision=metrics.precision,
        recall=metrics.recall,
        f1=metrics.f1,
    )
    return _CompletedCell(
        scenario=masked,
        visible_state=masked.visible_state,
        scoring_result=scoring_result,
        metrics=metrics,
        public_result=public_result,
    )


def aggregate_cell_results(
    cells: Iterable[HeldOutCellResult],
) -> AggregateMetrics:
    """Micro-aggregate cells with the evaluation contract's zero rules."""

    materialized = tuple(cells)
    if not materialized:
        raise ValueError("at least one cell is required for aggregation")
    true_positive = sum(cell.true_positive_count for cell in materialized)
    false_positive = sum(cell.false_positive_count for cell in materialized)
    false_negative = sum(cell.false_negative_count for cell in materialized)
    predicted = true_positive + false_positive
    hidden_true = true_positive + false_negative
    precision = (
        true_positive / predicted
        if predicted
        else (1.0 if hidden_true == 0 else 0.0)
    )
    recall = true_positive / hidden_true if hidden_true else 1.0
    f1 = (
        2.0 * precision * recall / (precision + recall)
        if precision + recall
        else 0.0
    )
    return AggregateMetrics(
        cell_count=len(materialized),
        true_positive_count=true_positive,
        false_positive_count=false_positive,
        false_negative_count=false_negative,
        predicted_edge_count=predicted,
        true_masked_edge_count=hidden_true,
        precision=precision,
        recall=recall,
        f1=f1,
    )


def _candidate_map(
    scoring_result: CandidateScoringResult,
) -> dict[tuple[str, str], CandidateEdgeRecord]:
    return {
        (candidate.parent_version_id, candidate.child_version_id): candidate
        for candidate in scoring_result.ranked_candidates
    }


def _predicted_pairs(
    scoring_result: CandidateScoringResult,
) -> set[tuple[str, str]]:
    return {
        (candidate.parent_version_id, candidate.child_version_id)
        for candidate in plausible_missing_edges(scoring_result)
    }


def _hidden_masked_pairs(
    scenario: BenchmarkScenarioV01,
) -> set[tuple[str, str]]:
    """Evaluation-only extraction of hidden pairs after predictions exist."""

    metadata = scenario.masking_metadata
    if metadata is None:
        raise ValueError("held-out scenario must be masked before evaluation")
    hidden_ids = set(metadata.hidden_edge_ids)
    return {
        (edge.parent_version_id, edge.child_version_id)
        for edge in scenario.hidden_ground_truth.true_lineage_edges
        if edge.edge_id in hidden_ids
    }


def _failure_case(
    *,
    category: FailureCategory,
    cell: _CompletedCell,
    pair: tuple[str, str],
    candidate: CandidateEdgeRecord | None,
    analysis: str,
) -> FailureCase:
    metadata = cell.scenario.masking_metadata
    if metadata is None:
        raise RuntimeError("completed cell must carry masking metadata")
    return FailureCase(
        case_id=(
            f"{category}:{cell.scenario.scenario_id}:{metadata.masking_seed}:"
            f"{metadata.requested_percent}:{pair[0]}->{pair[1]}"
        ),
        category=category,
        scenario_id=cell.scenario.scenario_id,
        masking_seed=metadata.masking_seed,
        requested_masking_percent=metadata.requested_percent,
        realized_masking_percent=metadata.realized_percent,
        parent_version_id=pair[0],
        child_version_id=pair[1],
        candidate_id=candidate.candidate_edge_id if candidate else None,
        combined_score=candidate.combined_score if candidate else None,
        semantic_score=candidate.semantic_score if candidate else None,
        temporal_score=candidate.temporal_score if candidate else None,
        retrieval_evidence_score=(
            candidate.retrieval_evidence_score if candidate else None
        ),
        shared_context_score=candidate.shared_context_score if candidate else None,
        analysis=analysis,
    )


def collect_representative_failure_cases(
    full_model_cells: Sequence[_CompletedCell],
    semantic_only_cells: Sequence[_CompletedCell],
) -> tuple[FailureCase, ...]:
    """Select deterministic, representative post-evaluation failures."""

    cases: list[FailureCase] = []

    false_positives: list[tuple[_CompletedCell, tuple[str, str], CandidateEdgeRecord]] = []
    false_negatives: list[
        tuple[_CompletedCell, tuple[str, str], CandidateEdgeRecord | None]
    ] = []
    missing_retrieval: list[
        tuple[_CompletedCell, tuple[str, str], CandidateEdgeRecord]
    ] = []
    false_exposure: list[
        tuple[_CompletedCell, tuple[str, str], CandidateEdgeRecord]
    ] = []

    def representative(items):
        return next(
            (
                item
                for item in items
                if item[0].scenario.masking_metadata is not None
                and item[0].scenario.masking_metadata.realized_percent > 0.0
            ),
            items[0],
        )

    for cell in full_model_cells:
        predicted = _predicted_pairs(cell.scoring_result)
        hidden = _hidden_masked_pairs(cell.scenario)
        candidates = _candidate_map(cell.scoring_result)
        for pair in sorted(predicted - hidden):
            candidate = candidates[pair]
            false_positives.append((cell, pair, candidate))
            if cell.scenario.scenario_id == FALSE_EXPOSURE_SCENARIO_ID:
                false_exposure.append((cell, pair, candidate))
        for pair in sorted(hidden - predicted):
            candidate = candidates.get(pair)
            false_negatives.append((cell, pair, candidate))
            if candidate is not None and candidate.retrieval_evidence_score == 0.0:
                missing_retrieval.append((cell, pair, candidate))

    if false_positives:
        cell, pair, candidate = representative(false_positives)
        cases.append(
            _failure_case(
                category="false_positive",
                cell=cell,
                pair=pair,
                candidate=candidate,
                analysis=(
                    "The frozen threshold admitted a visible-evidence candidate "
                    "that is not one of the hidden masked lineage edges."
                ),
            )
        )
    if false_negatives:
        cell, pair, candidate = representative(false_negatives)
        cases.append(
            _failure_case(
                category="false_negative",
                cell=cell,
                pair=pair,
                candidate=candidate,
                analysis=(
                    "A hidden masked lineage edge was not predicted at the frozen "
                    "threshold; its visible evidence was absent or insufficient."
                ),
            )
        )

    semantic_failures: list[
        tuple[_CompletedCell, tuple[str, str], CandidateEdgeRecord]
    ] = []
    for cell in semantic_only_cells:
        predicted = _predicted_pairs(cell.scoring_result)
        hidden = _hidden_masked_pairs(cell.scenario)
        candidates = _candidate_map(cell.scoring_result)
        for pair in sorted(predicted - hidden):
            semantic_failures.append((cell, pair, candidates[pair]))
    if semantic_failures:
        cell, pair, candidate = representative(semantic_failures)
        cases.append(
            _failure_case(
                category="semantic_dominance",
                cell=cell,
                pair=pair,
                candidate=candidate,
                analysis=(
                    "The semantic-only ablation crossed the unchanged threshold "
                    "for a pair that is not hidden masked lineage, showing lexical "
                    "relatedness is not sufficient evidence by itself."
                ),
            )
        )
    if missing_retrieval:
        cell, pair, candidate = representative(missing_retrieval)
        cases.append(
            _failure_case(
                category="missing_retrieval_evidence",
                cell=cell,
                pair=pair,
                candidate=candidate,
                analysis=(
                    "The hidden masked edge remained a candidate, but no surviving "
                    "visible retrieval event supported it and the full score stayed "
                    "below the frozen threshold."
                ),
            )
        )
    if false_exposure:
        cell, pair, candidate = representative(false_exposure)
        cases.append(
            _failure_case(
                category="false_exposure_plausibility",
                cell=cell,
                pair=pair,
                candidate=candidate,
                analysis=(
                    "In the false-exposure scenario, visible similarity, timing, or "
                    "context made this non-lineage pair plausible. This is evidence "
                    "of an inference false positive, not causal contamination."
                ),
            )
        )
    return tuple(cases)


def run_held_out_lineage_experiments() -> HeldOutExperimentResult:
    """Run the frozen held-out matrix and all fixed evidence ablations."""

    _assert_frozen_protocol()
    scenarios = _held_out_scenarios()
    ablations = held_out_ablation_configurations()
    completed_by_ablation: dict[str, list[_CompletedCell]] = {
        ablation.name: [] for ablation in ablations
    }

    for ablation in ablations:
        for scenario in scenarios:
            for masking_seed in HELD_OUT_MASKING_SEEDS:
                for masking_percent in HELD_OUT_MASKING_LEVELS_PERCENT:
                    completed_by_ablation[ablation.name].append(
                        _run_cell(
                            scenario=scenario,
                            masking_seed=masking_seed,
                            masking_percent=masking_percent,
                            ablation=ablation,
                        )
                    )

    full_completed = tuple(completed_by_ablation["full_model"])
    full_public = tuple(cell.public_result for cell in full_completed)
    full_by_mask = tuple(
        MaskLevelAggregate(
            requested_masking_percent=masking_percent,
            mean_realized_masking_percent=(
                sum(
                    cell.realized_masking_percent
                    for cell in full_public
                    if cell.requested_masking_percent == masking_percent
                )
                / sum(
                    1
                    for cell in full_public
                    if cell.requested_masking_percent == masking_percent
                )
            ),
            metrics=aggregate_cell_results(
                cell
                for cell in full_public
                if cell.requested_masking_percent == masking_percent
            ),
        )
        for masking_percent in HELD_OUT_MASKING_LEVELS_PERCENT
    )
    ablation_aggregates = tuple(
        AblationAggregate(
            configuration=ablation,
            metrics=aggregate_cell_results(
                cell.public_result
                for cell in completed_by_ablation[ablation.name]
            ),
        )
        for ablation in ablations
    )
    failures = collect_representative_failure_cases(
        full_completed,
        tuple(completed_by_ablation["semantic_only"]),
    )

    return HeldOutExperimentResult(
        experiment_version=EXPERIMENT_VERSION,
        scoring_rule_version=SCORING_VERSION,
        threshold=FROZEN_THRESHOLD,
        threshold_source="configs/missing_edge_inference_v01.json",
        held_out_scenario_ids=HELD_OUT_SCENARIO_IDS,
        held_out_masking_seeds=HELD_OUT_MASKING_SEEDS,
        held_out_masking_levels_percent=HELD_OUT_MASKING_LEVELS_PERCENT,
        excluded_development_scenario_ids=tuple(DEVELOPMENT_SCENARIO_IDS),
        excluded_development_masking_seeds=tuple(DEVELOPMENT_MASKING_SEEDS),
        full_model_weights=FIXED_WEIGHTS,
        full_model_cells=full_public,
        full_model_aggregate=aggregate_cell_results(full_public),
        full_model_by_masking_level=full_by_mask,
        ablation_aggregates=ablation_aggregates,
        failure_cases=failures,
    )


def render_failure_cases_markdown(result: HeldOutExperimentResult) -> str:
    """Render the tracked failure-case note deterministically."""

    lines = [
        "# Week 4 Missing-Lineage Failure Cases",
        "",
        "These are representative held-out failures selected after predictions "
        "were frozen. Hidden lineage is used only to label false positives and "
        "false negatives. The cases are diagnostic, not threshold-tuning inputs.",
        "",
    ]
    for case in result.failure_cases:
        lines.extend(
            [
                f"## {case.category.replace('_', ' ').title()}",
                "",
                f"- Case ID: `{case.case_id}`",
                f"- Cell: `{case.scenario_id}`, seed `{case.masking_seed}`, "
                f"requested `{case.requested_masking_percent}%`, realized "
                f"`{case.realized_masking_percent:.2f}%`",
                f"- Direction: `{case.parent_version_id} -> {case.child_version_id}`",
            ]
        )
        if case.candidate_id is not None:
            lines.extend(
                [
                    f"- Candidate: `{case.candidate_id}`",
                    f"- Scores: semantic `{case.semantic_score:.6f}`, temporal "
                    f"`{case.temporal_score:.6f}`, retrieval "
                    f"`{case.retrieval_evidence_score:.6f}`, shared context "
                    f"`{case.shared_context_score:.6f}`, combined "
                    f"`{case.combined_score:.6f}`",
                ]
            )
        else:
            lines.append("- Candidate: none in the eligible visible candidate set")
        lines.extend([f"- Analysis: {case.analysis}", ""])
    if not result.failure_cases:
        lines.extend(
            [
                "No representative failures were observed in this deterministic "
                "held-out matrix.",
                "",
            ]
        )
    lines.extend(
        [
            "These cases must not be used to modify the frozen threshold, weights, "
            "benchmark truth, or held-out predictions.",
            "",
        ]
    )
    return "\n".join(lines)


def save_failure_cases(
    path: str | Path,
    result: HeldOutExperimentResult,
) -> None:
    """Save the deterministic failure-case report as UTF-8 Markdown."""

    Path(path).write_text(render_failure_cases_markdown(result), encoding="utf-8")


def save_experiment_result(
    path: str | Path,
    result: HeldOutExperimentResult,
) -> None:
    """Save a deterministic, machine-readable held-out result."""

    Path(path).write_text(result.model_dump_json(indent=2) + "\n", encoding="utf-8")

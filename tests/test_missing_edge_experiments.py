from __future__ import annotations

import inspect
import math
from pathlib import Path

import pytest

from eval.missing_edge_calibration import (
    DEVELOPMENT_MASKING_SEEDS,
    DEVELOPMENT_SCENARIO_IDS,
)
from eval.missing_edge_experiments import (
    EXPECTED_HELD_OUT_CELL_COUNT,
    FROZEN_THRESHOLD,
    HELD_OUT_MASKING_LEVELS_PERCENT,
    HELD_OUT_MASKING_SEEDS,
    HELD_OUT_SCENARIO_IDS,
    AggregateMetrics,
    HeldOutCellResult,
    HeldOutExperimentResult,
    _score_visible_state,
    aggregate_cell_results,
    held_out_ablation_configurations,
    render_failure_cases_markdown,
    run_held_out_lineage_experiments,
    save_experiment_result,
    save_failure_cases,
)
from recovery import INFERENCE_VERSION


@pytest.fixture(scope="module")
def result() -> HeldOutExperimentResult:
    return run_held_out_lineage_experiments()


def test_inference_version_is_frozen() -> None:
    assert INFERENCE_VERSION == "0.1"


def test_held_out_matrix_uses_only_frozen_final_identifiers(result) -> None:
    assert HELD_OUT_SCENARIO_IDS == (
        "aster-v01-scenario-003",
        "aster-v01-scenario-004",
    )
    assert HELD_OUT_MASKING_SEEDS == (4701, 4702, 4703)
    assert HELD_OUT_MASKING_LEVELS_PERCENT == (0, 10, 25, 40, 60)
    assert not set(HELD_OUT_SCENARIO_IDS) & set(DEVELOPMENT_SCENARIO_IDS)
    assert not set(HELD_OUT_MASKING_SEEDS) & set(DEVELOPMENT_MASKING_SEEDS)
    assert len(result.full_model_cells) == EXPECTED_HELD_OUT_CELL_COUNT == 30
    assert {
        (cell.scenario_id, cell.masking_seed, cell.requested_masking_percent)
        for cell in result.full_model_cells
    } == {
        (scenario_id, seed, masking_percent)
        for scenario_id in HELD_OUT_SCENARIO_IDS
        for seed in HELD_OUT_MASKING_SEEDS
        for masking_percent in HELD_OUT_MASKING_LEVELS_PERCENT
    }


def test_frozen_threshold_and_full_weights_are_unchanged(result) -> None:
    assert result.threshold == FROZEN_THRESHOLD == 0.55
    assert result.full_model_weights.model_dump() == {
        "semantic": 0.25,
        "temporal": 0.25,
        "retrieval": 0.25,
        "shared_context": 0.25,
    }


def test_ablation_weights_are_exactly_renormalized() -> None:
    configurations = held_out_ablation_configurations()
    assert tuple(config.name for config in configurations) == (
        "full_model",
        "semantic_only",
        "temporal_only",
        "retrieval_only",
        "shared_context_only",
        "without_semantic",
        "without_temporal",
        "without_retrieval",
        "without_shared_context",
    )
    for config in configurations:
        weights = config.weights.model_dump()
        assert math.isclose(sum(weights.values()), 1.0, abs_tol=1e-12)
        assert config.threshold == 0.55
        assert config.threshold_source == (
            "frozen-full-model-development-calibration"
        )
        if config.name.endswith("_only"):
            assert sorted(weights.values()) == [0.0, 0.0, 0.0, 1.0]
        if config.name.startswith("without_"):
            excluded = config.name.removeprefix("without_")
            assert weights[excluded] == 0.0
            assert all(
                math.isclose(value, 1.0 / 3.0, abs_tol=1e-12)
                for name, value in weights.items()
                if name != excluded
            )


def test_ablation_execution_never_calls_calibration(monkeypatch) -> None:
    import eval.missing_edge_calibration as calibration

    def fail_if_called():
        raise AssertionError("held-out evaluation must not recalibrate")

    monkeypatch.setattr(
        calibration,
        "calibrate_missing_edge_threshold",
        fail_if_called,
    )
    rerun = run_held_out_lineage_experiments()
    assert {item.configuration.threshold for item in rerun.ablation_aggregates} == {
        0.55
    }


def test_scoring_boundary_accepts_visible_state_not_hidden_truth() -> None:
    parameters = tuple(inspect.signature(_score_visible_state).parameters)
    assert parameters == ("visible_state", "ablation")


def test_per_mask_aggregation_matches_cell_counts(result) -> None:
    for by_mask in result.full_model_by_masking_level:
        cells = tuple(
            cell
            for cell in result.full_model_cells
            if cell.requested_masking_percent
            == by_mask.requested_masking_percent
        )
        expected = aggregate_cell_results(cells)
        assert by_mask.metrics == expected
        assert by_mask.metrics.cell_count == 6
        assert by_mask.mean_realized_masking_percent == pytest.approx(
            sum(cell.realized_masking_percent for cell in cells) / len(cells)
        )


def test_precision_recall_f1_are_derived_from_aggregate_counts() -> None:
    cells = (
        HeldOutCellResult(
            scenario_id="scenario-a",
            masking_seed=1,
            requested_masking_percent=25,
            realized_masking_percent=25.0,
            eligible_candidate_count=3,
            true_positive_count=2,
            false_positive_count=1,
            false_negative_count=0,
            predicted_edge_count=3,
            true_masked_edge_count=2,
            precision=2 / 3,
            recall=1.0,
            f1=0.8,
        ),
        HeldOutCellResult(
            scenario_id="scenario-b",
            masking_seed=1,
            requested_masking_percent=25,
            realized_masking_percent=25.0,
            eligible_candidate_count=1,
            true_positive_count=0,
            false_positive_count=0,
            false_negative_count=1,
            predicted_edge_count=0,
            true_masked_edge_count=1,
            precision=0.0,
            recall=0.0,
            f1=0.0,
        ),
    )
    assert aggregate_cell_results(cells) == AggregateMetrics(
        cell_count=2,
        true_positive_count=2,
        false_positive_count=1,
        false_negative_count=1,
        predicted_edge_count=3,
        true_masked_edge_count=3,
        precision=2 / 3,
        recall=2 / 3,
        f1=2 / 3,
    )


def test_failure_cases_save_deterministically(tmp_path, result) -> None:
    first = tmp_path / "first.md"
    second = tmp_path / "second.md"
    save_failure_cases(first, result)
    save_failure_cases(second, result)
    assert first.read_bytes() == second.read_bytes()
    assert first.read_text(encoding="utf-8") == render_failure_cases_markdown(
        result
    )
    assert {case.category for case in result.failure_cases} == {
        "false_positive",
        "false_negative",
        "semantic_dominance",
        "missing_retrieval_evidence",
        "false_exposure_plausibility",
    }
    tracked = Path(__file__).parents[1] / "recovery" / "failure_cases.md"
    assert tracked.read_text(encoding="utf-8") == render_failure_cases_markdown(
        result
    )


def test_result_serialization_round_trip(tmp_path, result) -> None:
    result_path = tmp_path / "result.json"
    save_experiment_result(result_path, result)
    restored = HeldOutExperimentResult.model_validate_json(
        result_path.read_text(encoding="utf-8")
    )
    assert restored == result


def test_repeated_execution_is_identical(result) -> None:
    rerun = run_held_out_lineage_experiments()
    assert rerun == result
    assert rerun.model_dump_json() == result.model_dump_json()

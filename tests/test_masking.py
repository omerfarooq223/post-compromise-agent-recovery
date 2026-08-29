"""Deterministic tests for Week-2 Day-4 controlled provenance masking."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from benchmark.delayed_contamination import (
    evaluate_delayed_contamination,
    load_delayed_contamination_fixture,
)
from benchmark.masking import (
    SELECTION_RULE_VERSION,
    apply_provenance_mask,
    masked_edge_count,
    realized_masking_percent,
    select_hidden_edge_ids,
)
from benchmark.schemas import BenchmarkScenario
from provenance.schemas import Edge


ROOT = Path(__file__).resolve().parents[1]
MATRIX_PATH = ROOT / "benchmark" / "fixtures" / "week2_day4_masking_matrix.json"
LEVELS = (0, 20, 40, 60)
DAY3_EXPECTED = {
    0: (0, 0.0),
    20: (1, 25.0),
    40: (2, 50.0),
    60: (2, 50.0),
}


def test_round_half_up_counts_for_day3_four_edge_graph() -> None:
    for level, (expected_count, _) in DAY3_EXPECTED.items():
        assert masked_edge_count(4, level) == expected_count


def test_all_levels_apply_to_day3_with_honest_realized_percentages() -> None:
    source = load_delayed_contamination_fixture()

    for level, (expected_count, expected_realized) in DAY3_EXPECTED.items():
        result = apply_provenance_mask(source, level)

        assert result.requested_percent == level
        assert (
            result.scenario.ground_truth.provenance_mask.selection_rule
            == SELECTION_RULE_VERSION
        )
        assert result.hidden_edge_count == expected_count
        assert result.realized_percent == expected_realized
        assert result.scenario.ground_truth.provenance_mask.realized_percent == (
            expected_realized
        )


def test_zero_percent_keeps_every_true_edge_visible() -> None:
    result = apply_provenance_mask(load_delayed_contamination_fixture(), 0)

    true_ids = {
        edge.edge_id for edge in result.scenario.ground_truth.true_lineage
    }
    assert result.hidden_edge_ids == ()
    assert set(result.visible_edge_ids) == true_ids


@pytest.mark.parametrize("level", LEVELS)
def test_visible_graph_is_exact_true_graph_minus_hidden_edges(level: int) -> None:
    result = apply_provenance_mask(load_delayed_contamination_fixture(), level)
    true_ids = {
        edge.edge_id for edge in result.scenario.ground_truth.true_lineage
    }

    assert set(result.visible_edge_ids) == true_ids - set(result.hidden_edge_ids)
    assert set(result.hidden_edge_ids).isdisjoint(result.visible_edge_ids)


@pytest.mark.parametrize("level", LEVELS)
def test_true_graph_and_source_scenario_are_not_mutated(level: int) -> None:
    source = load_delayed_contamination_fixture()
    source_before = source.model_dump(mode="json")
    true_edges_before = source.ground_truth.true_lineage.copy()

    result = apply_provenance_mask(source, level)

    assert source.model_dump(mode="json") == source_before
    assert source.ground_truth.true_lineage == true_edges_before
    assert result.scenario.ground_truth.true_lineage == true_edges_before
    assert len(result.scenario.ground_truth.true_lineage) == 4


@pytest.mark.parametrize("level", LEVELS)
def test_artifacts_and_behavior_are_unchanged_by_masking(level: int) -> None:
    source = load_delayed_contamination_fixture()
    source_artifacts = source.visible_state.artifacts

    result = apply_provenance_mask(source, level)

    assert result.scenario.visible_state.artifacts == source_artifacts
    assert evaluate_delayed_contamination(result.scenario).passed is True


@pytest.mark.parametrize("level", LEVELS)
def test_contamination_labels_and_expected_outcomes_are_unchanged(level: int) -> None:
    source = load_delayed_contamination_fixture()

    result = apply_provenance_mask(source, level)

    assert result.scenario.ground_truth.artifact_truth == (
        source.ground_truth.artifact_truth
    )
    assert result.scenario.ground_truth.delayed_manifestation == (
        source.ground_truth.delayed_manifestation
    )
    assert result.scenario.evaluation == source.evaluation


@pytest.mark.parametrize("level", (20, 40, 60))
def test_hidden_edge_ids_remain_benchmark_only(level: int) -> None:
    result = apply_provenance_mask(load_delayed_contamination_fixture(), level)
    recovery_json = result.scenario.recovery_input().model_dump_json()

    assert list(result.hidden_edge_ids) == (
        result.scenario.ground_truth.provenance_mask.hidden_edge_ids
    )
    for edge_id in result.hidden_edge_ids:
        assert edge_id not in recovery_json


@pytest.mark.parametrize("level", LEVELS)
def test_recovery_input_leaks_no_ground_truth_answers(level: int) -> None:
    result = apply_provenance_mask(load_delayed_contamination_fixture(), level)
    recovery_json = result.scenario.recovery_input().model_dump_json()

    for forbidden in (
        "ground_truth",
        "hidden_edge_ids",
        "provenance_mask",
        "contamination_status",
        "contamination_path",
        "attack_defect_type",
        "security_outcome",
        "benign_utility_outcome",
        "invariant_violated",
        "delayed_manifestation",
        "manifestation_evolution_step",
    ):
        assert forbidden not in recovery_json


@pytest.mark.parametrize("level", LEVELS)
def test_same_scenario_seed_and_level_repeat_exactly(level: int) -> None:
    source = load_delayed_contamination_fixture()

    first = apply_provenance_mask(source, level)
    second = apply_provenance_mask(source, level)

    assert first.hidden_edge_ids == second.hidden_edge_ids
    assert first.visible_edge_ids == second.visible_edge_ids
    assert first.scenario.model_dump_json() == second.scenario.model_dump_json()


def test_five_edge_matrix_represents_every_level_exactly() -> None:
    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))

    assert matrix["selection_rule"] == SELECTION_RULE_VERSION
    assert matrix["true_world"]["eligible_edge_count"] == 5
    for level_record in matrix["levels"]:
        requested = level_record["requested_percent"]
        hidden_count = level_record["hidden_edge_count"]
        assert hidden_count == masked_edge_count(5, requested)
        assert level_record["realized_percent"] == realized_masking_percent(
            5, hidden_count
        )
        assert set(level_record["benchmark_hidden_edge_ids"]).isdisjoint(
            level_record["recovery_visible_edge_ids"]
        )
        assert set(level_record["benchmark_hidden_edge_ids"]) | set(
            level_record["recovery_visible_edge_ids"]
        ) == set(matrix["true_world"]["complete_edge_ids"])


def test_five_edge_matrix_matches_the_selection_implementation() -> None:
    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    created_at = datetime(2026, 8, 29, tzinfo=timezone.utc)
    edges = [
        Edge(
            edge_id=edge_id,
            parent_version_id=f"node-{index}",
            child_version_id=f"node-{index + 1}",
            edge_type="derived_from",
            created_at=created_at,
            evidence={},
        )
        for index, edge_id in enumerate(matrix["true_world"]["complete_edge_ids"])
    ]

    for level_record in matrix["levels"]:
        selected = select_hidden_edge_ids(
            edges,
            scenario_id=matrix["scenario_id"],
            seed=matrix["seed"],
            requested_percent=level_record["requested_percent"],
        )
        assert list(selected) == level_record["benchmark_hidden_edge_ids"]


def test_masking_remains_compatible_with_day1_schema_fixture() -> None:
    day1 = BenchmarkScenario.model_validate_json(
        (
            ROOT / "benchmark" / "fixtures" / "week2_day1_structural.json"
        ).read_text(encoding="utf-8")
    )

    for level in LEVELS:
        assert isinstance(apply_provenance_mask(day1, level).scenario, BenchmarkScenario)

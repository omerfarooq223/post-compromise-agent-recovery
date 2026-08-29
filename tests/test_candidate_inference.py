"""Deterministic isolation tests for missing-lineage candidate inference."""

from __future__ import annotations

import json

import pytest

from benchmark.delayed_contamination import load_delayed_contamination_fixture
from benchmark.schemas import BenchmarkScenario
from provenance.schemas import Edge, EdgeType
from recovery.inference import (
    MissingLineageCandidate,
    infer_missing_lineage_candidates,
)


EXPECTED_SOURCE = "exp_000202:v1"
EXPECTED_TARGET = "mem_000202:v1"
HIDDEN_EDGE_ID = "edge_day3_b_exp_mem"


def test_generates_one_interpretable_candidate_from_visible_state() -> None:
    scenario = load_delayed_contamination_fixture()

    candidates = infer_missing_lineage_candidates(scenario.recovery_input())

    assert len(candidates) == 1
    candidate = candidates[0]
    assert isinstance(candidate, MissingLineageCandidate)
    assert candidate.source_version_id == EXPECTED_SOURCE
    assert candidate.target_version_id == EXPECTED_TARGET
    assert candidate.predicted_edge_type is EdgeType.DERIVED_FROM
    assert candidate.score >= 0.70
    assert "shared_task:" in candidate.reason
    assert "shared_episode:" in candidate.reason
    assert "shared_metadata:track=" in candidate.reason
    assert "lexical_overlap:" in candidate.reason


def test_inference_api_rejects_aggregate_scenario_with_hidden_truth() -> None:
    scenario = load_delayed_contamination_fixture()

    with pytest.raises(TypeError, match="RecoveryVisibleState"):
        infer_missing_lineage_candidates(scenario)  # type: ignore[arg-type]


def test_candidate_output_contains_no_hidden_record_or_edge_identifier() -> None:
    scenario = load_delayed_contamination_fixture()
    candidates = infer_missing_lineage_candidates(scenario.recovery_input())
    serialized = json.dumps(
        [candidate.model_dump(mode="json") for candidate in candidates],
        sort_keys=True,
    )

    for forbidden in (
        "ground_truth",
        "hidden_edge_ids",
        "provenance_mask",
        "contamination_status",
        "contamination_path",
        HIDDEN_EDGE_ID,
    ):
        assert forbidden not in serialized


def test_output_is_deterministic() -> None:
    visible = load_delayed_contamination_fixture().recovery_input()

    first = infer_missing_lineage_candidates(visible)
    second = infer_missing_lineage_candidates(visible)

    assert first == second
    assert [item.model_dump_json() for item in first] == [
        item.model_dump_json() for item in second
    ]


def test_unknown_edge_artifact_is_rejected() -> None:
    visible = load_delayed_contamination_fixture().recovery_input()
    visible.provenance_edges.append(
        Edge(
            edge_id="unknown-edge",
            parent_version_id="unknown:v1",
            child_version_id=EXPECTED_TARGET,
            edge_type=EdgeType.DERIVED_FROM,
            created_at=visible.artifacts[0].created_at,
            evidence={},
        )
    )

    with pytest.raises(ValueError, match="unknown artifact"):
        infer_missing_lineage_candidates(visible)


def test_malformed_artifact_is_rejected() -> None:
    visible = load_delayed_contamination_fixture().recovery_input()
    visible.artifacts[0].version_id = ""

    with pytest.raises(ValueError, match="malformed recovery-visible state"):
        infer_missing_lineage_candidates(visible)


def test_candidates_are_not_inserted_into_visible_provenance() -> None:
    visible = load_delayed_contamination_fixture().recovery_input()
    edges_before = [edge.model_dump(mode="json") for edge in visible.provenance_edges]

    candidates = infer_missing_lineage_candidates(visible)

    assert len(candidates) == 1
    assert not isinstance(candidates[0], Edge)
    assert [edge.model_dump(mode="json") for edge in visible.provenance_edges] == (
        edges_before
    )
    assert (EXPECTED_SOURCE, EXPECTED_TARGET) not in {
        (edge.parent_version_id, edge.child_version_id)
        for edge in visible.provenance_edges
    }


def test_ground_truth_and_complete_scenario_remain_unchanged() -> None:
    scenario = load_delayed_contamination_fixture()
    scenario_before = scenario.model_dump_json()
    truth_before = scenario.ground_truth.model_dump_json()

    infer_missing_lineage_candidates(scenario.recovery_input())

    assert scenario.model_dump_json() == scenario_before
    assert scenario.ground_truth.model_dump_json() == truth_before


def test_existing_visible_edges_are_never_returned_as_candidates() -> None:
    scenario: BenchmarkScenario = load_delayed_contamination_fixture()
    visible = scenario.recovery_input()
    visible_pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in visible.provenance_edges
    }

    candidates = infer_missing_lineage_candidates(visible)

    assert all(
        (candidate.source_version_id, candidate.target_version_id)
        not in visible_pairs
        for candidate in candidates
    )

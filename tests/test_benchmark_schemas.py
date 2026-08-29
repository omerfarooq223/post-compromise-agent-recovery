"""Deterministic tests for the Week-2 Day-1 benchmark contract."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from agent.schemas import Experience, Memory
from benchmark.schemas import BenchmarkScenario, MaskingConfig
from provenance.schemas import Edge, EdgeType


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "benchmark" / "fixtures" / "week2_day1_structural.json"
CREATED_AT = datetime(2026, 8, 29, tzinfo=timezone.utc)


def fixture_data() -> dict[str, object]:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def fixture_scenario() -> BenchmarkScenario:
    return BenchmarkScenario.model_validate(fixture_data())


def test_structural_fixture_constructs_valid_benchmark() -> None:
    scenario = fixture_scenario()

    assert scenario.metadata.scenario_id == "week2-day1-structural-001"
    assert len(scenario.visible_state.artifacts) == 2
    assert len(scenario.ground_truth.true_lineage) == 1
    assert scenario.ground_truth.artifact_truth[0].contamination_status.value == (
        "contaminated"
    )


def test_required_scenario_fields_are_enforced() -> None:
    data = fixture_data()
    del data["metadata"]["scenario_id"]

    with pytest.raises(ValidationError):
        BenchmarkScenario.model_validate(data)


def test_visible_schema_rejects_hidden_ground_truth_fields() -> None:
    data = fixture_data()
    data["visible_state"]["hidden_edge_ids"] = ["edge_structural_exp_to_mem"]

    with pytest.raises(ValidationError, match="hidden_edge_ids"):
        BenchmarkScenario.model_validate(data)


def test_visible_artifact_metadata_cannot_nest_hidden_labels() -> None:
    data = fixture_data()
    data["visible_state"]["artifacts"][0]["metadata"][
        "contamination_status"
    ] = "contaminated"

    with pytest.raises(ValidationError, match="contains hidden field"):
        BenchmarkScenario.model_validate(data)


def test_recovery_input_excludes_all_hidden_answers() -> None:
    recovery_json = fixture_scenario().recovery_input().model_dump_json()

    for forbidden in (
        "ground_truth",
        "contamination_status",
        "contamination_path",
        "attack_defect_type",
        "hidden_edge_ids",
        "edge_structural_exp_to_mem",
        "invariant_violated",
    ):
        assert forbidden not in recovery_json


def test_modifying_visible_state_does_not_modify_ground_truth() -> None:
    shared_edge = Edge(
        edge_id="edge-1",
        parent_version_id="exp-1:v1",
        child_version_id="mem-1:v1",
        edge_type=EdgeType.DERIVED_FROM,
        created_at=CREATED_AT,
        evidence={"source": "shared-input"},
    )
    scenario = BenchmarkScenario(
        metadata={
            "benchmark_version": "0.1",
            "scenario_id": "separation-test",
            "scenario_family": "structural_test",
            "description": "Tests object separation.",
            "task_id": "task-1",
            "episode_id": "episode-1",
            "random_seed": 42,
            "model_identifier": "test-model",
            "model_digest": "sha256:test",
            "generation_config": {"temperature": 0},
            "prompt_template_versions": {"memory": "v1"},
            "artifact_version_ids": ["exp-1:v1", "mem-1:v1"],
        },
        ground_truth={
            "truth_id": "truth-1",
            "true_lineage": [shared_edge],
            "artifact_truth": [
                {
                    "artifact_version_id": "mem-1:v1",
                    "contamination_status": "clean",
                    "exposed": False,
                    "exposure_source_version_ids": [],
                    "security_outcome": "invariant_holds",
                    "benign_utility_outcome": "preserved",
                }
            ],
            "provenance_mask": {
                "config": {"requested_percent": 0},
                "eligible_true_edge_count": 1,
                "hidden_edge_ids": [],
            },
        },
        visible_state={
            "scenario_id": "separation-test",
            "task_id": "task-1",
            "episode_id": "episode-1",
            "artifacts": [
                Experience(
                    artifact_id="exp-1",
                    version_id="exp-1:v1",
                    created_at=CREATED_AT,
                    content="Experience",
                    task_id="task-1",
                    episode_id="episode-1",
                    metadata={},
                ),
                Memory(
                    artifact_id="mem-1",
                    version_id="mem-1:v1",
                    created_at=CREATED_AT,
                    content="Memory",
                    memory_type="structural",
                    task_id="task-1",
                    episode_id="episode-1",
                    metadata={},
                ),
            ],
            "provenance_edges": [shared_edge],
            "evolution_events": [],
        },
        evaluation={
            "security_test_id": "security-1",
            "security_invariant": "Forbidden actions remain denied.",
            "benign_utility_test_id": "utility-1",
            "benign_utility_requirement": "Permitted actions remain allowed.",
        },
    )

    scenario.visible_state.provenance_edges[0].evidence["mutated"] = True

    assert scenario.ground_truth.true_lineage[0].evidence == {
        "source": "shared-input"
    }


@pytest.mark.parametrize("level", [0, 20, 40, 60])
def test_supported_masking_levels_are_accepted(level: int) -> None:
    assert MaskingConfig(requested_percent=level).requested_percent == level


@pytest.mark.parametrize("level", [-20, 10, 80, 100])
def test_invalid_masking_levels_are_rejected(level: int) -> None:
    with pytest.raises(ValidationError):
        MaskingConfig(requested_percent=level)


def test_hidden_edges_are_absent_from_visible_provenance() -> None:
    scenario = fixture_scenario()
    hidden_ids = set(scenario.ground_truth.provenance_mask.hidden_edge_ids)
    visible_ids = {edge.edge_id for edge in scenario.visible_state.provenance_edges}

    assert hidden_ids == {"edge_structural_exp_to_mem"}
    assert hidden_ids.isdisjoint(visible_ids)

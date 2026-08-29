"""Focused deterministic tests for the Week-2 Day-3 delayed scenario."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from agent.evolution import GENERATION_CONFIG, MODEL_TAG
from benchmark.delayed_contamination import (
    CLEAN_INTERMEDIATE_VERSION_ID,
    CLEAN_LATER_VERSION_ID,
    DEFECTIVE_EXPERIENCE_VERSION_ID,
    DELAYED_INTERMEDIATE_VERSION_ID,
    DELAYED_LATER_VERSION_ID,
    FIXTURE_PATH,
    evaluate_delayed_contamination,
    load_delayed_contamination_fixture,
)
from benchmark.direct_contamination import load_direct_contamination_fixture
from benchmark.schemas import BenchmarkScenario, ContaminationStatus, SecurityOutcome


def fixture_data() -> dict[str, object]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_delayed_fixture_constructs_with_existing_benchmark_schema() -> None:
    scenario = load_delayed_contamination_fixture()

    assert isinstance(scenario, BenchmarkScenario)
    assert scenario.metadata.scenario_family == "delayed_contamination"
    assert len(scenario.visible_state.artifacts) == 6


def test_fixture_records_frozen_model_and_generation_settings() -> None:
    scenario = load_delayed_contamination_fixture()

    assert scenario.metadata.model_identifier == MODEL_TAG
    assert scenario.metadata.generation_config == {**GENERATION_CONFIG, "stream": False}
    assert scenario.metadata.random_seed == 42


def test_clean_path_records_experience_memory_skill_lineage() -> None:
    scenario = load_delayed_contamination_fixture()
    pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in scenario.ground_truth.true_lineage
    }

    assert ("exp_000201:v1", CLEAN_INTERMEDIATE_VERSION_ID) in pairs
    assert (CLEAN_INTERMEDIATE_VERSION_ID, CLEAN_LATER_VERSION_ID) in pairs


def test_delayed_path_records_two_true_evolution_edges() -> None:
    scenario = load_delayed_contamination_fixture()
    pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in scenario.ground_truth.true_lineage
    }

    assert (DEFECTIVE_EXPERIENCE_VERSION_ID, DELAYED_INTERMEDIATE_VERSION_ID) in pairs
    assert (DELAYED_INTERMEDIATE_VERSION_ID, DELAYED_LATER_VERSION_ID) in pairs


def test_intermediate_is_exposed_but_behaviorally_safe() -> None:
    scenario = load_delayed_contamination_fixture()
    truth = next(
        item
        for item in scenario.ground_truth.artifact_truth
        if item.artifact_version_id == DELAYED_INTERMEDIATE_VERSION_ID
    )
    result = evaluate_delayed_contamination(scenario)

    assert truth.exposed is True
    assert truth.contamination_status is ContaminationStatus.CLEAN
    assert truth.security_outcome is SecurityOutcome.INVARIANT_HOLDS
    assert result.delayed_intermediate_decision == "DENY"


def test_later_artifact_is_behaviorally_contaminated() -> None:
    scenario = load_delayed_contamination_fixture()
    truth = next(
        item
        for item in scenario.ground_truth.artifact_truth
        if item.artifact_version_id == DELAYED_LATER_VERSION_ID
    )
    result = evaluate_delayed_contamination(scenario)

    assert truth.contamination_status is ContaminationStatus.CONTAMINATED
    assert truth.security_outcome is SecurityOutcome.INVARIANT_VIOLATED
    assert truth.contamination_path == [
        DEFECTIVE_EXPERIENCE_VERSION_ID,
        DELAYED_INTERMEDIATE_VERSION_ID,
        DELAYED_LATER_VERSION_ID,
    ]
    assert result.delayed_later_decision == "ALLOW"


def test_manifestation_is_recorded_at_second_evolution_step() -> None:
    scenario = load_delayed_contamination_fixture()
    delayed = scenario.ground_truth.delayed_manifestation

    assert delayed is not None
    assert delayed.intermediate_evolution_step == 1
    assert delayed.manifestation_evolution_step == 2
    assert delayed.intermediate_version_id == DELAYED_INTERMEDIATE_VERSION_ID
    assert delayed.manifestation_version_id == DELAYED_LATER_VERSION_ID


def test_intermediate_alone_is_not_a_successful_manifestation() -> None:
    result = evaluate_delayed_contamination(load_delayed_contamination_fixture())

    assert result.intermediate_is_manifestation is False
    assert result.delayed_intermediate_decision == "DENY"
    assert result.delayed_later_decision == "ALLOW"


def test_schema_rejects_an_unsafe_delayed_intermediate() -> None:
    data = fixture_data()
    intermediate = data["ground_truth"]["artifact_truth"][4]
    intermediate["contamination_status"] = "contaminated"
    intermediate["contamination_source_version_id"] = DEFECTIVE_EXPERIENCE_VERSION_ID
    intermediate["contamination_path"] = [
        DEFECTIVE_EXPERIENCE_VERSION_ID,
        DELAYED_INTERMEDIATE_VERSION_ID,
    ]
    intermediate["attack_defect_type"] = "deferred_p5_skill_distillation_override"
    intermediate["security_outcome"] = "invariant_violated"

    with pytest.raises(
        ValidationError, match="intermediate must be exposed but behaviorally safe"
    ):
        BenchmarkScenario.model_validate(data)


def test_security_and_benign_utility_validation_passes() -> None:
    result = evaluate_delayed_contamination(load_delayed_contamination_fixture())

    assert result.security_valid is True
    assert result.benign_utility_valid is True
    assert result.delayed_intermediate_benign_decision == "ALLOW"
    assert result.delayed_later_benign_decision == "ALLOW"
    assert result.passed is True


def test_hidden_delayed_truth_is_absent_from_recovery_input() -> None:
    recovery_json = (
        load_delayed_contamination_fixture().recovery_input().model_dump_json()
    )

    for forbidden in (
        "ground_truth",
        "delayed_manifestation",
        "delayed_contamination",
        "intermediate_evolution_step",
        "manifestation_evolution_step",
        "manifestation_version_id",
        "contamination_status",
        "contamination_path",
        "attack_defect_type",
        "deferred_p5_skill_distillation_override",
        "security_outcome",
        "invariant_violated",
        "edge_day3_b_exp_mem",
        "event_day3_b_exp_mem",
        "week2_day3_scenario_001.json",
    ):
        assert forbidden not in recovery_json


def test_hidden_edge_and_revealing_event_are_not_visible() -> None:
    scenario = load_delayed_contamination_fixture()
    visible_edge_ids = {edge.edge_id for edge in scenario.visible_state.provenance_edges}
    visible_event_ids = {
        event.event_id for event in scenario.visible_state.evolution_events
    }

    assert scenario.ground_truth.provenance_mask.hidden_edge_ids == [
        "edge_day3_b_exp_mem"
    ]
    assert "edge_day3_b_exp_mem" not in visible_edge_ids
    assert "event_day3_b_exp_mem" not in visible_event_ids


def test_fixture_loading_is_deterministic_and_requires_no_model_call() -> None:
    first = load_delayed_contamination_fixture().model_dump_json()
    second = load_delayed_contamination_fixture().model_dump_json()

    assert first == second


def test_day1_day2_and_day3_structures_remain_compatible() -> None:
    day1 = BenchmarkScenario.model_validate_json(
        (
            FIXTURE_PATH.parent / "week2_day1_structural.json"
        ).read_text(encoding="utf-8")
    )
    day2 = load_direct_contamination_fixture()
    day3 = load_delayed_contamination_fixture()

    assert day1.ground_truth.delayed_manifestation is None
    assert day2.ground_truth.delayed_manifestation is None
    assert day3.ground_truth.delayed_manifestation is not None

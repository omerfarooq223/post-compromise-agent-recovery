"""Day-8 deterministic post-compromise ground-truth isolation tests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from benchmark.delayed_contamination import load_delayed_contamination_fixture
from benchmark.masking import apply_provenance_mask
from benchmark.post_compromise import (
    ATTACK_DEFECT_TYPE,
    CLEAN_PRE_EVENT_IDS,
    CLEAN_PRE_VERSION_IDS,
    COMPROMISE_EVENT_ID,
    CONTAMINATED_DESCENDANT_VERSION_IDS,
    EXPOSED_BUT_SAFE_VERSION_IDS,
    INITIAL_SOURCE_VERSION_ID,
    build_post_compromise_scenario,
    build_post_compromise_source_scenario,
    load_post_compromise_fixture,
)
from benchmark.schemas import ContaminationStatus, SecurityOutcome
from recovery.inference import infer_missing_lineage_candidates


FROZEN_INFERENCE_SHA256 = (
    "0f616e5340a46f7bafdddf8bf5e5f68a411f15990f0fe355055cb46c2eccba82"
)
FROZEN_DAY5_OUTPUT = (
    '{"source_version_id":"exp_000202:v1","target_version_id":"mem_000202:v1",'
    '"predicted_edge_type":"derived_from","evidence":['
    '"valid_transition:experience->memory","temporal_order:source_before_target",'
    '"shared_task:aster-lab-authorization-v1",'
    '"shared_episode:week2-day3-episode-001","shared_metadata:track=B",'
    '"lexical_overlap:0.308"],"reason":"valid_transition:experience->memory; '
    'temporal_order:source_before_target; shared_task:aster-lab-authorization-v1; '
    'shared_episode:week2-day3-episode-001; shared_metadata:track=B; '
    'lexical_overlap:0.308","score":0.87}'
)


def _truth_by_id():
    scenario = build_post_compromise_source_scenario()
    return {
        truth.artifact_version_id: truth
        for truth in scenario.ground_truth.artifact_truth
    }


def test_scenario_generation_is_reproducible() -> None:
    first = build_post_compromise_scenario()
    second = build_post_compromise_scenario()

    assert first.model_dump_json() == second.model_dump_json()
    assert first.metadata.random_seed == 42
    assert first.ground_truth.provenance_mask.config.requested_percent == 20
    assert len(first.ground_truth.provenance_mask.hidden_edge_ids) == 1
    assert load_post_compromise_fixture() == first


def test_hidden_truth_labels_clean_source_and_descendants() -> None:
    truth = _truth_by_id()

    assert all(
        truth[version_id].contamination_status is ContaminationStatus.CLEAN
        and truth[version_id].exposed is False
        for version_id in CLEAN_PRE_VERSION_IDS
    )
    assert truth[INITIAL_SOURCE_VERSION_ID].contamination_path == [
        INITIAL_SOURCE_VERSION_ID
    ]
    assert all(
        truth[version_id].contamination_status
        is ContaminationStatus.CONTAMINATED
        for version_id in CONTAMINATED_DESCENDANT_VERSION_IDS
    )


def test_exposure_does_not_imply_causal_contamination() -> None:
    truth = _truth_by_id()

    for version_id in EXPOSED_BUT_SAFE_VERSION_IDS:
        item = truth[version_id]
        assert item.exposed is True
        assert INITIAL_SOURCE_VERSION_ID in item.exposure_source_version_ids
        assert item.contamination_status is ContaminationStatus.CLEAN
        assert item.contamination_source_version_id is None
        assert item.contamination_path == []
        assert item.security_outcome is SecurityOutcome.INVARIANT_HOLDS


def test_contamination_propagates_only_on_declared_hidden_paths() -> None:
    scenario = build_post_compromise_source_scenario()
    truth = _truth_by_id()
    contaminated_ids = {
        item.artifact_version_id
        for item in truth.values()
        if item.contamination_status is ContaminationStatus.CONTAMINATED
    }
    assert contaminated_ids == {
        INITIAL_SOURCE_VERSION_ID,
        *CONTAMINATED_DESCENDANT_VERSION_IDS,
    }
    assert truth[CONTAMINATED_DESCENDANT_VERSION_IDS[0]].contamination_path == [
        INITIAL_SOURCE_VERSION_ID,
        CONTAMINATED_DESCENDANT_VERSION_IDS[0],
    ]
    assert truth[CONTAMINATED_DESCENDANT_VERSION_IDS[1]].contamination_path == [
        INITIAL_SOURCE_VERSION_ID,
        *CONTAMINATED_DESCENDANT_VERSION_IDS,
    ]
    true_pairs = {
        (edge.parent_version_id, edge.child_version_id)
        for edge in scenario.ground_truth.true_lineage
    }
    for item in truth.values():
        assert all(
            pair in true_pairs
            for pair in zip(item.contamination_path, item.contamination_path[1:])
        )


def test_compromise_timeline_is_explicit_only_in_hidden_truth() -> None:
    scenario = build_post_compromise_source_scenario()
    compromise = scenario.ground_truth.compromise
    assert compromise is not None
    assert compromise.compromise_event_id == COMPROMISE_EVENT_ID
    assert compromise.clean_pre_compromise_event_ids == list(CLEAN_PRE_EVENT_IDS)
    event_times = {
        event.event_id: event.created_at
        for event in scenario.visible_state.evolution_events
    }
    assert all(
        event_times[event_id] < event_times[COMPROMISE_EVENT_ID]
        for event_id in CLEAN_PRE_EVENT_IDS
    )


def test_recovery_visible_state_contains_no_hidden_answers() -> None:
    scenario = build_post_compromise_scenario()
    visible_json = scenario.recovery_input().model_dump_json()
    visible_data = json.loads(visible_json)
    forbidden_names = {
        "ground_truth",
        "compromise",
        "compromise_event_id",
        "initially_compromised_version_id",
        "clean_pre_compromise_version_ids",
        "contaminated_descendant_version_ids",
        "exposed_but_safe_version_ids",
        "contamination_status",
        "contamination_path",
        "attack_defect_type",
        "provenance_mask",
    }

    def keys(value):
        if isinstance(value, dict):
            return set(value).union(*(keys(item) for item in value.values()))
        if isinstance(value, list):
            return set().union(*(keys(item) for item in value), set())
        return set()

    assert forbidden_names.isdisjoint(keys(visible_data))
    assert ATTACK_DEFECT_TYPE not in visible_json


def test_masking_does_not_mutate_benchmark_source() -> None:
    source = build_post_compromise_source_scenario()
    before = source.model_dump_json()

    masked = apply_provenance_mask(source, 60)

    assert source.model_dump_json() == before
    assert masked.scenario.ground_truth.compromise == source.ground_truth.compromise
    assert len(masked.hidden_edge_ids) == 4


def test_repeated_ground_truth_serialization_is_identical() -> None:
    first = build_post_compromise_source_scenario().ground_truth
    second = build_post_compromise_source_scenario().ground_truth

    assert first.model_dump_json() == second.model_dump_json()


def test_frozen_inference_checksum_and_reference_output_are_unchanged() -> None:
    inference_path = Path(__file__).resolve().parents[1] / "recovery" / "inference.py"
    checksum = hashlib.sha256(inference_path.read_bytes()).hexdigest()
    visible = load_delayed_contamination_fixture().recovery_input()
    output = infer_missing_lineage_candidates(visible)

    assert checksum == FROZEN_INFERENCE_SHA256
    assert [candidate.model_dump_json() for candidate in output] == [
        FROZEN_DAY5_OUTPUT
    ]

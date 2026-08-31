"""Deterministic tests for Benchmark Contract v0.1 provenance masking."""

from __future__ import annotations

import pytest

from benchmark.masking import (
    CANONICAL_MASK_PERCENTAGES_V01,
    apply_provenance_mask_v01,
    masked_edge_count_v01,
)
from benchmark.scenarios import (
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from benchmark.schemas import BenchmarkScenarioV01


def test_zero_percent_changes_no_recovery_visible_state() -> None:
    source = generate_direct_contamination()

    masked = apply_provenance_mask_v01(
        source,
        requested_percent=0,
        masking_seed=101,
    )

    assert masked.visible_state == source.visible_state
    assert masked.hidden_ground_truth == source.hidden_ground_truth
    assert masked.masking_metadata is not None
    assert masked.masking_metadata.hidden_edge_count == 0
    assert masked.masking_metadata.realized_percent == 0.0


@pytest.mark.parametrize("percentage", CANONICAL_MASK_PERCENTAGES_V01)
def test_canonical_masking_levels_are_accepted(percentage: int) -> None:
    masked = apply_provenance_mask_v01(
        generate_false_exposure(),
        requested_percent=percentage,
        masking_seed=102,
    )

    assert masked.masking_metadata is not None
    assert masked.masking_metadata.requested_percent == percentage


@pytest.mark.parametrize("percentage", [-1, 101, 10.5, True])
def test_invalid_masking_percentages_are_rejected(percentage) -> None:
    with pytest.raises(ValueError):
        apply_provenance_mask_v01(
            generate_direct_contamination(),
            requested_percent=percentage,
            masking_seed=103,
        )


def test_additional_integer_percentage_uses_same_rounding_rule() -> None:
    assert masked_edge_count_v01(3, 50) == 2
    assert masked_edge_count_v01(4, 33) == 1


@pytest.mark.parametrize(
    "generator",
    [
        generate_direct_contamination,
        generate_delayed_contamination,
        generate_false_exposure,
    ],
)
def test_masking_never_changes_hidden_truth_or_artifacts(generator) -> None:
    source = generator()
    original_truth_json = source.hidden_ground_truth.model_dump_json()
    original_artifacts_json = source.visible_state.visible_artifacts

    masked = apply_provenance_mask_v01(
        source,
        requested_percent=60,
        masking_seed=104,
    )

    assert masked.hidden_ground_truth.model_dump_json() == original_truth_json
    assert masked.visible_state.visible_artifacts == original_artifacts_json
    assert source.masking_metadata is None


@pytest.mark.parametrize(
    "generator",
    [
        generate_direct_contamination,
        generate_delayed_contamination,
        generate_false_exposure,
    ],
)
def test_visible_edges_are_true_edge_subset_and_no_edges_are_invented(generator) -> None:
    source = generator()
    masked = apply_provenance_mask_v01(
        source,
        requested_percent=40,
        masking_seed=105,
    )
    true_by_id = {
        edge.edge_id: edge for edge in source.hidden_ground_truth.true_lineage_edges
    }

    for edge in masked.visible_state.visible_provenance_edges:
        assert edge.edge_id in true_by_id
        assert edge == true_by_id[edge.edge_id]


def test_same_scenario_seed_and_percentage_is_identical() -> None:
    source = generate_false_exposure()

    first = apply_provenance_mask_v01(
        source,
        requested_percent=60,
        masking_seed=106,
    )
    second = apply_provenance_mask_v01(
        source,
        requested_percent=60,
        masking_seed=106,
    )

    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_different_seeds_can_select_different_edges() -> None:
    source = generate_false_exposure()

    first = apply_provenance_mask_v01(
        source,
        requested_percent=25,
        masking_seed=1,
    )
    second = apply_provenance_mask_v01(
        source,
        requested_percent=25,
        masking_seed=2,
    )

    assert first.masking_metadata is not None
    assert second.masking_metadata is not None
    assert first.masking_metadata.hidden_edge_ids != (
        second.masking_metadata.hidden_edge_ids
    )


def test_requested_and_realized_percentages_are_recorded_separately() -> None:
    masked = apply_provenance_mask_v01(
        generate_direct_contamination(),
        requested_percent=25,
        masking_seed=107,
    )
    metadata = masked.masking_metadata

    assert metadata is not None
    assert metadata.requested_percent == 25
    assert metadata.eligible_edge_count == 2
    assert metadata.hidden_edge_count == 1
    assert metadata.realized_percent == 50.0


def test_hidden_edge_identities_and_labels_do_not_leak_to_recovery_input() -> None:
    masked = apply_provenance_mask_v01(
        generate_false_exposure(),
        requested_percent=60,
        masking_seed=108,
    )
    metadata = masked.masking_metadata
    assert metadata is not None
    recovery_json = masked.recovery_input().model_dump_json()

    for edge_id in metadata.hidden_edge_ids:
        assert edge_id not in recovery_json
    for forbidden in (
        "masking_metadata",
        "hidden_edge_ids",
        "requested_percent",
        "realized_percent",
        "ground_truth_label",
        "CONTAMINATED",
        "EXPOSED_SAFE",
    ):
        assert forbidden not in recovery_json


def test_events_that_directly_reveal_hidden_edges_are_not_visible() -> None:
    masked = apply_provenance_mask_v01(
        generate_delayed_contamination(),
        requested_percent=60,
        masking_seed=109,
    )
    metadata = masked.masking_metadata
    assert metadata is not None
    hidden_ids = set(metadata.hidden_edge_ids)
    hidden_event_ids = {
        edge.evidence["event_id"]
        for edge in masked.hidden_ground_truth.true_lineage_edges
        if edge.edge_id in hidden_ids
    }
    visible_event_ids = {
        event.event_id for event in masked.visible_state.visible_evolution_events
    }

    assert hidden_event_ids.isdisjoint(visible_event_ids)


@pytest.mark.parametrize(
    "generator",
    [
        generate_direct_contamination,
        generate_delayed_contamination,
        generate_false_exposure,
    ],
)
def test_masking_supported_scenario_families_preserves_diagnosed_source(
    generator,
) -> None:
    source = generator()

    masked = apply_provenance_mask_v01(
        source,
        requested_percent=40,
        masking_seed=110,
    )

    assert (
        masked.visible_state.diagnosed_compromised_source_version_id
        == source.visible_state.diagnosed_compromised_source_version_id
    )


def test_masked_scenario_serialization_round_trip() -> None:
    masked = apply_provenance_mask_v01(
        generate_false_exposure(),
        requested_percent=40,
        masking_seed=111,
    )

    restored = BenchmarkScenarioV01.model_validate_json(masked.model_dump_json())

    assert restored == masked

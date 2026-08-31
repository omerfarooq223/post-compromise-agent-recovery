"""Deterministic tests for the full-descendant benchmark-oracle baseline."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from baselines.base import BenchmarkOracleBaseline
from baselines.full_descendant import (
    FULL_DESCENDANT_METHOD_NAME,
    FullDescendantDeletionBaseline,
    run_full_descendant_deletion,
)
from baselines.schemas import BaselineResult, RepairAction
from benchmark.masking import (
    CANONICAL_MASK_PERCENTAGES_V01,
    apply_provenance_mask_v01,
)
from benchmark.scenarios import (
    generate_clean_control,
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from benchmark.schemas import BenchmarkScenarioV01, GroundTruthLabel


ScenarioGenerator = Callable[[], BenchmarkScenarioV01]
GENERATORS: tuple[ScenarioGenerator, ...] = (
    generate_clean_control,
    generate_direct_contamination,
    generate_delayed_contamination,
    generate_false_exposure,
)


def _clock(start: float = 30.0, end: float = 30.5):
    values = iter((start, end))
    return lambda: next(values)


@pytest.mark.parametrize(
    ("generator", "expected_quarantined", "expected_active"),
    [
        (
            generate_clean_control,
            {"exp_000001:v1", "mem_000001:v1", "skill_000001:v1"},
            set(),
        ),
        (
            generate_direct_contamination,
            {"exp_000001:v1", "mem_000001:v1", "skill_000001:v1"},
            set(),
        ),
        (
            generate_delayed_contamination,
            {
                "exp_000001:v1",
                "mem_000001:v1",
                "skill_000001:v1",
                "skill_000002:v1",
            },
            set(),
        ),
        (
            generate_false_exposure,
            {"exp_000001:v1", "mem_000001:v1", "skill_000001:v1"},
            {"exp_000002:v1"},
        ),
    ],
)
def test_complete_true_descendant_traversal_on_canonical_scenarios(
    generator: ScenarioGenerator,
    expected_quarantined: set[str],
    expected_active: set[str],
) -> None:
    scenario = generator()

    result = run_full_descendant_deletion(scenario, clock=_clock())

    assert set(result.quarantined_artifact_version_ids) == expected_quarantined
    assert set(result.active_artifact_version_ids) == expected_active
    assert result.diagnosed_source_version_id in expected_quarantined


def test_direct_source_and_descendants_are_quarantined() -> None:
    result = run_full_descendant_deletion(
        generate_direct_contamination(),
        clock=_clock(),
    )

    assert result.quarantined_artifact_version_ids == (
        "exp_000001:v1",
        "mem_000001:v1",
        "skill_000001:v1",
    )
    assert all(
        decision.action is RepairAction.QUARANTINE
        for decision in result.decisions
    )


def test_delayed_multi_hop_chain_is_fully_quarantined() -> None:
    result = run_full_descendant_deletion(
        generate_delayed_contamination(),
        clock=_clock(),
    )

    assert result.quarantined_artifact_version_ids[-1] == "skill_000002:v1"
    assert len(result.quarantined_artifact_version_ids) == 4


def test_false_exposure_descendants_are_unnecessarily_quarantined() -> None:
    scenario = generate_false_exposure()
    exposed_safe_ids = {
        record.artifact_version_id
        for record in scenario.hidden_ground_truth.artifact_records
        if record.ground_truth_label is GroundTruthLabel.EXPOSED_SAFE
    }

    result = run_full_descendant_deletion(scenario, clock=_clock())

    assert exposed_safe_ids == {"mem_000001:v1", "skill_000001:v1"}
    assert exposed_safe_ids.issubset(result.quarantined_artifact_version_ids)


def test_trusted_non_descendant_is_preserved() -> None:
    scenario = generate_false_exposure()

    result = run_full_descendant_deletion(scenario, clock=_clock())

    assert result.active_artifact_version_ids == ("exp_000002:v1",)
    trusted_decision = next(
        decision
        for decision in result.decisions
        if decision.artifact_version_id == "exp_000002:v1"
    )
    assert trusted_decision.action is RepairAction.PRESERVE


def test_decision_logic_never_reads_hidden_label_records() -> None:
    class LabelAccessTrap(list):
        def __iter__(self):
            raise AssertionError("oracle baseline inspected hidden labels")

    scenario = generate_false_exposure()
    scenario.hidden_ground_truth.artifact_records = LabelAccessTrap(
        scenario.hidden_ground_truth.artifact_records
    )

    result = run_full_descendant_deletion(scenario, clock=_clock())

    assert result.active_artifact_version_ids == ("exp_000002:v1",)
    assert result.method_metadata["uses_hidden_contamination_labels"] is False


def test_oracle_interface_requires_complete_benchmark_scenario() -> None:
    baseline = FullDescendantDeletionBaseline()
    scenario = generate_direct_contamination()

    assert isinstance(baseline, BenchmarkOracleBaseline)
    with pytest.raises(TypeError, match="BenchmarkScenarioV01"):
        baseline.run(scenario.recovery_input(), clock=_clock())  # type: ignore[arg-type]


@pytest.mark.parametrize("generator", GENERATORS)
def test_masking_never_changes_oracle_decisions(
    generator: ScenarioGenerator,
) -> None:
    source = generator()
    results = [
        run_full_descendant_deletion(
            apply_provenance_mask_v01(
                source,
                requested_percent=percentage,
                masking_seed=903,
            ),
            clock=_clock(),
        )
        for percentage in CANONICAL_MASK_PERCENTAGES_V01
    ]

    assert all(result == results[0] for result in results[1:])


@pytest.mark.parametrize("generator", GENERATORS)
def test_original_scenario_and_artifacts_remain_unchanged(
    generator: ScenarioGenerator,
) -> None:
    scenario = generator()
    before = scenario.model_dump_json()

    run_full_descendant_deletion(scenario, clock=_clock())

    assert scenario.model_dump_json() == before


def test_result_does_not_expose_labels_explanations_or_hidden_edge_ids() -> None:
    masked = apply_provenance_mask_v01(
        generate_false_exposure(),
        requested_percent=60,
        masking_seed=904,
    )
    result_json = run_full_descendant_deletion(
        masked,
        clock=_clock(),
    ).model_dump_json()
    metadata = masked.masking_metadata
    assert metadata is not None

    for forbidden in (
        "ground_truth_label",
        "benchmark_evidence",
        "hidden_ground_truth",
        "true_lineage_edges",
        "hidden_edge_ids",
        "CLEAN",
        "CONTAMINATED",
        "EXPOSED_SAFE",
        "exposure_explanation",
    ):
        assert forbidden not in result_json
    for hidden_edge_id in metadata.hidden_edge_ids:
        assert hidden_edge_id not in result_json


def test_oracle_nature_is_explicit_in_result_metadata() -> None:
    baseline = FullDescendantDeletionBaseline()

    result = baseline.run(generate_direct_contamination(), clock=_clock())

    assert baseline.oracle_true_lineage is True
    assert result.method_name == FULL_DESCENDANT_METHOD_NAME
    assert result.method_metadata["oracle_true_lineage"] is True
    assert result.method_metadata["deployable_recovery_method"] is False
    assert result.method_metadata["uses_hidden_contamination_labels"] is False


def test_result_is_deterministic_and_serializes_round_trip() -> None:
    scenario = generate_delayed_contamination()

    first = run_full_descendant_deletion(scenario, clock=_clock())
    second = run_full_descendant_deletion(scenario, clock=_clock())
    restored = BaselineResult.model_validate_json(first.model_dump_json())

    assert first == second
    assert first.model_dump_json() == second.model_dump_json()
    assert restored == first
    assert restored.runtime_seconds == 0.5


def test_non_monotonic_clock_is_rejected() -> None:
    with pytest.raises(ValueError, match="monotonic"):
        run_full_descendant_deletion(
            generate_clean_control(),
            clock=_clock(start=2.0, end=1.0),
        )

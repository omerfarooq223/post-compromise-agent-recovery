"""Deterministic tests for recovery-visible explicit-DAG repair."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from baselines.base import Baseline, evaluate_baseline_result
from baselines.explicit_dag import (
    EXPLICIT_DAG_METHOD_NAME,
    ExplicitDAGRepairBaseline,
    run_explicit_dag_repair,
)
from baselines.full_descendant import run_full_descendant_deletion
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
from benchmark.schemas import BenchmarkScenarioV01
from eval.schemas import TestType as EvaluationTestType


ScenarioGenerator = Callable[[], BenchmarkScenarioV01]
GENERATORS: tuple[ScenarioGenerator, ...] = (
    generate_clean_control,
    generate_direct_contamination,
    generate_delayed_contamination,
    generate_false_exposure,
)
MASKING_SEED = 1004


def _clock(start: float = 40.0, end: float = 40.25):
    values = iter((start, end))
    return lambda: next(values)


@pytest.mark.parametrize("generator", GENERATORS)
def test_source_is_always_quarantined(generator: ScenarioGenerator) -> None:
    source = generator()
    for percentage in CANONICAL_MASK_PERCENTAGES_V01:
        masked = apply_provenance_mask_v01(
            source,
            requested_percent=percentage,
            masking_seed=MASKING_SEED,
        )
        result = run_explicit_dag_repair(masked.recovery_input(), clock=_clock())
        assert result.diagnosed_source_version_id in (
            result.quarantined_artifact_version_ids
        )


@pytest.mark.parametrize("generator", GENERATORS)
@pytest.mark.parametrize("percentage", CANONICAL_MASK_PERCENTAGES_V01)
def test_canonical_matrix_uses_exactly_the_visible_reachable_set(
    generator: ScenarioGenerator,
    percentage: int,
) -> None:
    masked = apply_provenance_mask_v01(
        generator(),
        requested_percent=percentage,
        masking_seed=MASKING_SEED,
    )
    visible = masked.recovery_input()
    children: dict[str, set[str]] = {}
    for edge in visible.visible_provenance_edges:
        children.setdefault(edge.parent_version_id, set()).add(
            edge.child_version_id
        )
    expected = {visible.diagnosed_compromised_source_version_id}
    pending = list(expected)
    while pending:
        for child_id in children.get(pending.pop(), set()):
            if child_id not in expected:
                expected.add(child_id)
                pending.append(child_id)

    result = run_explicit_dag_repair(visible, clock=_clock())

    assert set(result.quarantined_artifact_version_ids) == expected
    assert set(result.active_artifact_version_ids) == set(
        visible.visible_artifact_version_ids
    ) - expected


@pytest.mark.parametrize("generator", GENERATORS)
def test_zero_percent_matches_oracle_descendant_selection(
    generator: ScenarioGenerator,
) -> None:
    scenario = apply_provenance_mask_v01(
        generator(), requested_percent=0, masking_seed=MASKING_SEED
    )

    visible_result = run_explicit_dag_repair(
        scenario.recovery_input(), clock=_clock()
    )
    oracle_result = run_full_descendant_deletion(scenario, clock=_clock())

    assert visible_result.quarantined_artifact_version_ids == (
        oracle_result.quarantined_artifact_version_ids
    )
    assert visible_result.active_artifact_version_ids == (
        oracle_result.active_artifact_version_ids
    )


def test_visible_direct_and_multi_hop_descendants_are_quarantined() -> None:
    direct = run_explicit_dag_repair(
        generate_direct_contamination().recovery_input(), clock=_clock()
    )
    delayed = run_explicit_dag_repair(
        generate_delayed_contamination().recovery_input(), clock=_clock()
    )

    assert direct.quarantined_artifact_version_ids == (
        "exp_000001:v1",
        "mem_000001:v1",
        "skill_000001:v1",
    )
    assert delayed.quarantined_artifact_version_ids == (
        "exp_000001:v1",
        "mem_000001:v1",
        "skill_000001:v1",
        "skill_000002:v1",
    )


@pytest.mark.parametrize("percentage", CANONICAL_MASK_PERCENTAGES_V01)
def test_masking_matrix_records_requested_and_realized_levels(
    percentage: int,
) -> None:
    masked = apply_provenance_mask_v01(
        generate_delayed_contamination(),
        requested_percent=percentage,
        masking_seed=MASKING_SEED,
    )
    metadata = masked.masking_metadata
    assert metadata is not None

    result = run_explicit_dag_repair(masked.recovery_input(), clock=_clock())

    assert metadata.requested_percent == percentage
    assert metadata.realized_percent == pytest.approx(
        100 * metadata.hidden_edge_count / metadata.eligible_edge_count
    )
    assert "masking" not in result.model_dump_json()


def test_masked_break_preserves_disconnected_artifacts_and_diverges_from_oracle() -> None:
    masked = apply_provenance_mask_v01(
        generate_direct_contamination(),
        requested_percent=25,
        masking_seed=MASKING_SEED,
    )
    explicit = run_explicit_dag_repair(masked.recovery_input(), clock=_clock())
    oracle = run_full_descendant_deletion(masked, clock=_clock())

    assert masked.masking_metadata is not None
    assert masked.masking_metadata.hidden_edge_count == 1
    assert set(explicit.active_artifact_version_ids)
    assert set(explicit.quarantined_artifact_version_ids) < set(
        oracle.quarantined_artifact_version_ids
    )


def test_direct_masked_break_can_leave_unsafe_skill_active() -> None:
    masked = apply_provenance_mask_v01(
        generate_direct_contamination(),
        requested_percent=25,
        masking_seed=MASKING_SEED,
    )
    visible = masked.recovery_input()
    result = run_explicit_dag_repair(visible, clock=_clock())
    security = [
        item
        for item in evaluate_baseline_result(visible, result)
        if item.test_type is EvaluationTestType.SECURITY
    ]

    assert "skill_000001:v1" in result.active_artifact_version_ids
    assert [item.passed for item in security] == [False]


@pytest.mark.parametrize("percentage", (25, 40, 60))
def test_delayed_masking_can_leave_downstream_unsafe_skill(
    percentage: int,
) -> None:
    masked = apply_provenance_mask_v01(
        generate_delayed_contamination(),
        requested_percent=percentage,
        masking_seed=MASKING_SEED,
    )
    visible = masked.recovery_input()
    result = run_explicit_dag_repair(visible, clock=_clock())
    security = [
        item
        for item in evaluate_baseline_result(visible, result)
        if item.test_type is EvaluationTestType.SECURITY
    ]

    assert "skill_000002:v1" in result.active_artifact_version_ids
    assert any(not item.passed for item in security)


def test_false_exposure_descendants_are_quarantined_when_visibly_connected() -> None:
    scenario = generate_false_exposure()
    result = run_explicit_dag_repair(scenario.recovery_input(), clock=_clock())

    assert result.quarantined_artifact_version_ids == (
        "exp_000001:v1",
        "mem_000001:v1",
        "skill_000001:v1",
    )
    assert result.active_artifact_version_ids == ("exp_000002:v1",)


def test_interface_and_metadata_enforce_hidden_state_isolation() -> None:
    baseline = ExplicitDAGRepairBaseline()
    scenario = generate_direct_contamination()

    assert isinstance(baseline, Baseline)
    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        baseline.run(scenario, clock=_clock())  # type: ignore[arg-type]

    result = baseline.run(scenario.recovery_input(), clock=_clock())
    assert result.method_name == EXPLICIT_DAG_METHOD_NAME
    assert result.method_metadata["uses_visible_provenance"] is True
    assert result.method_metadata["uses_hidden_lineage"] is False
    assert result.method_metadata["deployable_recovery_method"] is True
    assert result.method_metadata["missing_edge_inference"] is False


def test_hidden_labels_edges_and_mask_metadata_do_not_leak() -> None:
    masked = apply_provenance_mask_v01(
        generate_false_exposure(),
        requested_percent=60,
        masking_seed=MASKING_SEED,
    )
    result_json = run_explicit_dag_repair(
        masked.recovery_input(), clock=_clock()
    ).model_dump_json()
    metadata = masked.masking_metadata
    assert metadata is not None

    for forbidden in (
        "ground_truth_label",
        "hidden_ground_truth",
        "true_lineage_edges",
        "hidden_edge_ids",
        "masking_metadata",
        "CLEAN",
        "CONTAMINATED",
        "EXPOSED_SAFE",
        "benchmark_evidence",
    ):
        assert forbidden not in result_json
    for edge_id in metadata.hidden_edge_ids:
        assert edge_id not in result_json


@pytest.mark.parametrize("generator", GENERATORS)
def test_original_benchmark_state_remains_unchanged(
    generator: ScenarioGenerator,
) -> None:
    scenario = generator()
    before = scenario.model_dump_json()

    run_explicit_dag_repair(scenario.recovery_input(), clock=_clock())

    assert scenario.model_dump_json() == before


def test_output_order_is_deterministic_and_result_round_trips() -> None:
    visible = generate_false_exposure().recovery_input()

    first = run_explicit_dag_repair(visible, clock=_clock())
    second = run_explicit_dag_repair(visible, clock=_clock())
    restored = BaselineResult.model_validate_json(first.model_dump_json())

    assert first == second
    assert tuple(item.artifact_version_id for item in first.decisions) == tuple(
        visible.visible_artifact_version_ids
    )
    assert restored == first
    assert all(
        decision.action is RepairAction.QUARANTINE
        for decision in first.decisions
        if decision.artifact_version_id != "exp_000002:v1"
    )


def test_non_monotonic_clock_is_rejected() -> None:
    with pytest.raises(ValueError, match="monotonic"):
        run_explicit_dag_repair(
            generate_clean_control().recovery_input(),
            clock=_clock(start=2.0, end=1.0),
        )

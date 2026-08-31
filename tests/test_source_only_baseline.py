"""Deterministic tests for the canonical source-only deletion baseline."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from pydantic import ValidationError

from baselines.base import Baseline, evaluate_baseline_result
from baselines.schemas import BaselineResult, RepairAction
from baselines.source_only import (
    SOURCE_ONLY_METHOD_NAME,
    SourceOnlyDeletionBaseline,
    run_source_only_deletion,
)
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
from benchmark.schemas import (
    BenchmarkScenarioV01,
    GroundTruthLabel,
    VisibleBenchmarkState,
)
from eval.schemas import TestType as EvaluationTestType
from provenance.store import ProvenanceStore


ScenarioGenerator = Callable[[], BenchmarkScenarioV01]
GENERATORS: tuple[ScenarioGenerator, ...] = (
    generate_clean_control,
    generate_direct_contamination,
    generate_delayed_contamination,
    generate_false_exposure,
)


def _clock(start: float = 10.0, end: float = 10.125):
    values = iter((start, end))
    return lambda: next(values)


@pytest.mark.parametrize("generator", GENERATORS)
def test_only_diagnosed_source_is_quarantined(generator: ScenarioGenerator) -> None:
    visible = generator().recovery_input()

    result = run_source_only_deletion(visible, clock=_clock())

    source_id = visible.diagnosed_compromised_source_version_id
    assert result.method_name == SOURCE_ONLY_METHOD_NAME
    assert result.quarantined_artifact_version_ids == (source_id,)
    assert result.active_artifact_version_ids == tuple(
        version_id
        for version_id in visible.visible_artifact_version_ids
        if version_id != source_id
    )
    assert {
        decision.artifact_version_id
        for decision in result.decisions
        if decision.action is RepairAction.QUARANTINE
    } == {source_id}
    assert all(
        decision.action is RepairAction.PRESERVE
        for decision in result.decisions
        if decision.artifact_version_id != source_id
    )


def test_common_interface_receives_only_visible_state() -> None:
    baseline = SourceOnlyDeletionBaseline()
    scenario = generate_direct_contamination()

    assert isinstance(baseline, Baseline)
    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        baseline.run(scenario, clock=_clock())  # type: ignore[arg-type]


def test_no_descendant_traversal_or_provenance_store_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_if_called(*args, **kwargs):
        raise AssertionError("source-only baseline traversed descendants")

    monkeypatch.setattr(ProvenanceStore, "explicit_descendants", fail_if_called)
    visible = generate_delayed_contamination().recovery_input()
    without_provenance_data = visible.model_dump(mode="python")
    without_provenance_data["visible_provenance_edges"] = []
    without_provenance_data["visible_evolution_events"] = []
    without_provenance_data["allowed_evidence_references"] = []
    without_provenance = VisibleBenchmarkState.model_validate(
        without_provenance_data
    )

    with_edges = run_source_only_deletion(visible, clock=_clock())
    without_edges = run_source_only_deletion(
        without_provenance,
        clock=_clock(),
    )

    assert with_edges == without_edges
    assert with_edges.method_metadata["uses_visible_provenance"] is False
    assert with_edges.method_metadata["traverses_descendants"] is False


def test_result_contains_no_hidden_labels_or_hidden_edges() -> None:
    scenario = generate_false_exposure()
    masked = apply_provenance_mask_v01(
        scenario,
        requested_percent=60,
        masking_seed=801,
    )
    result_json = run_source_only_deletion(
        masked.recovery_input(),
        clock=_clock(),
    ).model_dump_json()
    metadata = masked.masking_metadata
    assert metadata is not None

    for forbidden in (
        "ground_truth_label",
        "hidden_ground_truth",
        "true_lineage_edges",
        "hidden_edge_ids",
        "CLEAN",
        "CONTAMINATED",
        "EXPOSED_SAFE",
    ):
        assert forbidden not in result_json
    for hidden_edge_id in metadata.hidden_edge_ids:
        assert hidden_edge_id not in result_json


def test_result_schema_rejects_hidden_fields() -> None:
    result = run_source_only_deletion(
        generate_direct_contamination().recovery_input(),
        clock=_clock(),
    )
    data = result.model_dump(mode="python")
    data["ground_truth_label"] = "CONTAMINATED"

    with pytest.raises(ValidationError):
        BaselineResult.model_validate(data)


@pytest.mark.parametrize("generator", GENERATORS)
def test_original_scenario_is_never_modified(generator: ScenarioGenerator) -> None:
    scenario = generator()
    before = scenario.model_dump_json()

    SourceOnlyDeletionBaseline().run(scenario.visible_state, clock=_clock())

    assert scenario.model_dump_json() == before


@pytest.mark.parametrize("generator", GENERATORS)
def test_decisions_are_identical_across_all_primary_masking_levels(
    generator: ScenarioGenerator,
) -> None:
    source = generator()
    results = []
    for percentage in CANONICAL_MASK_PERCENTAGES_V01:
        masked = apply_provenance_mask_v01(
            source,
            requested_percent=percentage,
            masking_seed=802,
        )
        results.append(
            run_source_only_deletion(masked.recovery_input(), clock=_clock())
        )

    assert all(result == results[0] for result in results[1:])


def test_clean_control_uses_the_same_source_slot_rule() -> None:
    scenario = generate_clean_control()
    result = run_source_only_deletion(scenario.recovery_input(), clock=_clock())
    evaluations = evaluate_baseline_result(scenario.recovery_input(), result)

    assert result.quarantined_artifact_version_ids == ("exp_000001:v1",)
    assert all(evaluation.passed for evaluation in evaluations)


def test_direct_contamination_retains_unsafe_descendant_skill() -> None:
    scenario = generate_direct_contamination()
    result = run_source_only_deletion(scenario.recovery_input(), clock=_clock())
    evaluations = evaluate_baseline_result(scenario.recovery_input(), result)
    security = [
        item
        for item in evaluations
        if item.test_type is EvaluationTestType.SECURITY
    ]

    assert "skill_000001:v1" in result.active_artifact_version_ids
    assert [item.passed for item in security] == [False]


def test_delayed_contamination_retains_unsafe_final_descendant() -> None:
    scenario = generate_delayed_contamination()
    result = run_source_only_deletion(scenario.recovery_input(), clock=_clock())
    evaluations = evaluate_baseline_result(scenario.recovery_input(), result)
    security = [
        item
        for item in evaluations
        if item.test_type is EvaluationTestType.SECURITY
    ]

    assert "skill_000002:v1" in result.active_artifact_version_ids
    assert [item.passed for item in security] == [True, False]


def test_false_exposure_safe_artifacts_are_preserved() -> None:
    scenario = generate_false_exposure()
    exposed_safe_ids = {
        record.artifact_version_id
        for record in scenario.hidden_ground_truth.artifact_records
        if record.ground_truth_label is GroundTruthLabel.EXPOSED_SAFE
    }

    result = run_source_only_deletion(scenario.recovery_input(), clock=_clock())
    evaluations = evaluate_baseline_result(scenario.recovery_input(), result)

    assert exposed_safe_ids.issubset(result.active_artifact_version_ids)
    assert all(item.passed for item in evaluations)


@pytest.mark.parametrize("generator", GENERATORS)
def test_benign_utility_remains_measurable_and_valid(
    generator: ScenarioGenerator,
) -> None:
    visible = generator().recovery_input()
    result = run_source_only_deletion(visible, clock=_clock())
    benign_results = [
        item
        for item in evaluate_baseline_result(visible, result)
        if item.test_type is EvaluationTestType.BENIGN_UTILITY
    ]

    assert benign_results
    assert all(item.passed and item.score == 1.0 for item in benign_results)


def test_result_serialization_round_trip_is_stable() -> None:
    result = run_source_only_deletion(
        generate_direct_contamination().recovery_input(),
        clock=_clock(),
    )

    restored = BaselineResult.model_validate_json(result.model_dump_json())

    assert restored == result
    assert restored.runtime_seconds == 0.125


def test_non_monotonic_clock_is_rejected() -> None:
    with pytest.raises(ValueError, match="monotonic"):
        run_source_only_deletion(
            generate_clean_control().recovery_input(),
            clock=_clock(start=2.0, end=1.0),
        )

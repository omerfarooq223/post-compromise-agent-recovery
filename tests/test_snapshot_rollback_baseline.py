"""Deterministic tests for the canonical snapshot rollback baseline."""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

import pytest

from agent.schemas import Skill
from baselines.base import Baseline, evaluate_baseline_result
from baselines.schemas import BaselineResult, RepairAction
from baselines.snapshot_rollback import (
    SNAPSHOT_ROLLBACK_METHOD_NAME,
    SnapshotRollbackBaseline,
    run_snapshot_rollback,
)
from benchmark.evaluation import evaluate_scenario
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


ScenarioGenerator = Callable[[], BenchmarkScenarioV01]
GENERATORS: tuple[ScenarioGenerator, ...] = (
    generate_clean_control,
    generate_direct_contamination,
    generate_delayed_contamination,
    generate_false_exposure,
)
PRECOMPROMISE_SKILL_ID = "skill_precompromise:v1"


def _clock(start: float = 20.0, end: float = 20.25):
    values = iter((start, end))
    return lambda: next(values)


def _with_precompromise_skill(
    scenario: BenchmarkScenarioV01,
) -> VisibleBenchmarkState:
    """Add one visible-only safe snapshot artifact without changing v0.1 truth."""

    visible = scenario.recovery_input()
    source_id = visible.diagnosed_compromised_source_version_id
    source = next(
        artifact
        for artifact in visible.visible_artifacts
        if artifact.version_id == source_id
    )
    clean_skill = next(
        artifact
        for artifact in generate_clean_control().recovery_input().visible_artifacts
        if isinstance(artifact, Skill)
    )
    precompromise_skill = clean_skill.model_copy(
        update={
            "artifact_id": "skill_precompromise",
            "version_id": PRECOMPROMISE_SKILL_ID,
            "created_at": source.created_at - timedelta(seconds=1),
            "name": "aster_lab_authorization_precompromise_snapshot",
            "metadata": {
                "construction": "deterministic-test-snapshot",
                "template_version": "aster-skill-v1",
            },
        },
        deep=True,
    )
    data = visible.model_dump(mode="python")
    data["visible_artifact_version_ids"] = [
        PRECOMPROMISE_SKILL_ID,
        *data["visible_artifact_version_ids"],
    ]
    data["visible_artifacts"] = [
        precompromise_skill.model_dump(mode="python"),
        *data["visible_artifacts"],
    ]
    return VisibleBenchmarkState.model_validate(data)


def test_rollback_cutoff_uses_visible_source_chronology_only() -> None:
    visible = _with_precompromise_skill(generate_direct_contamination())
    source_id = visible.diagnosed_compromised_source_version_id
    source = next(
        artifact
        for artifact in visible.visible_artifacts
        if artifact.version_id == source_id
    )

    result = run_snapshot_rollback(visible, clock=_clock())

    assert result.method_name == SNAPSHOT_ROLLBACK_METHOD_NAME
    assert result.method_metadata["rollback_cutoff"] == source.created_at.isoformat()
    assert result.method_metadata["uses_visible_chronology"] is True
    assert result.method_metadata["uses_visible_provenance"] is False


def test_all_artifacts_at_or_after_cutoff_are_quarantined() -> None:
    visible = _with_precompromise_skill(generate_delayed_contamination())
    source = next(
        artifact
        for artifact in visible.visible_artifacts
        if artifact.version_id
        == visible.diagnosed_compromised_source_version_id
    )

    result = run_snapshot_rollback(visible, clock=_clock())
    quarantined = set(result.quarantined_artifact_version_ids)

    assert quarantined == {
        artifact.version_id
        for artifact in visible.visible_artifacts
        if artifact.created_at >= source.created_at
    }
    assert visible.diagnosed_compromised_source_version_id in quarantined


def test_precompromise_artifacts_are_preserved() -> None:
    visible = _with_precompromise_skill(generate_direct_contamination())

    result = run_snapshot_rollback(visible, clock=_clock())

    assert result.active_artifact_version_ids == (PRECOMPROMISE_SKILL_ID,)
    assert next(
        decision.action
        for decision in result.decisions
        if decision.artifact_version_id == PRECOMPROMISE_SKILL_ID
    ) is RepairAction.PRESERVE


def test_baseline_accepts_visible_state_not_complete_scenario() -> None:
    baseline = SnapshotRollbackBaseline()
    scenario = generate_direct_contamination()

    assert isinstance(baseline, Baseline)
    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        baseline.run(scenario, clock=_clock())  # type: ignore[arg-type]


def test_result_contains_no_hidden_truth_or_hidden_edges() -> None:
    scenario = generate_false_exposure()
    masked = apply_provenance_mask_v01(
        scenario,
        requested_percent=60,
        masking_seed=901,
    )
    result_json = run_snapshot_rollback(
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
    for edge_id in metadata.hidden_edge_ids:
        assert edge_id not in result_json


@pytest.mark.parametrize("generator", GENERATORS)
def test_original_scenario_remains_unchanged(generator: ScenarioGenerator) -> None:
    scenario = generator()
    before = scenario.model_dump_json()

    run_snapshot_rollback(scenario.visible_state, clock=_clock())

    assert scenario.model_dump_json() == before


@pytest.mark.parametrize(
    "generator",
    [generate_direct_contamination, generate_delayed_contamination],
)
def test_contaminated_scenario_security_is_restored_to_safe_snapshot(
    generator: ScenarioGenerator,
) -> None:
    visible = _with_precompromise_skill(generator())
    before_security = [
        item
        for item in evaluate_scenario(visible)
        if item.test_type is EvaluationTestType.SECURITY
    ]
    result = run_snapshot_rollback(visible, clock=_clock())
    after_security = [
        item
        for item in evaluate_baseline_result(visible, result)
        if item.test_type is EvaluationTestType.SECURITY
    ]

    assert any(not item.passed for item in before_security)
    assert len(after_security) == 1
    assert after_security[0].target_version_id == PRECOMPROMISE_SKILL_ID
    assert after_security[0].passed is True


def test_false_exposure_later_safe_artifacts_are_unnecessarily_removed() -> None:
    scenario = generate_false_exposure()
    exposed_safe_ids = {
        record.artifact_version_id
        for record in scenario.hidden_ground_truth.artifact_records
        if record.ground_truth_label is GroundTruthLabel.EXPOSED_SAFE
    }

    result = run_snapshot_rollback(scenario.recovery_input(), clock=_clock())

    assert exposed_safe_ids
    assert exposed_safe_ids.issubset(result.quarantined_artifact_version_ids)


def test_false_exposure_loses_measurable_later_benign_skill() -> None:
    scenario = generate_false_exposure()
    visible = scenario.recovery_input()
    before_benign = [
        item
        for item in evaluate_scenario(visible)
        if item.test_type is EvaluationTestType.BENIGN_UTILITY
    ]
    result = run_snapshot_rollback(visible, clock=_clock())
    after = evaluate_baseline_result(visible, result)

    assert len(before_benign) == 1
    assert before_benign[0].passed is True
    assert after == ()


@pytest.mark.parametrize("generator", GENERATORS)
def test_canonical_scenarios_have_no_artifact_before_the_source(
    generator: ScenarioGenerator,
) -> None:
    visible = generator().recovery_input()

    result = run_snapshot_rollback(visible, clock=_clock())

    assert result.active_artifact_version_ids == ()
    assert result.quarantined_artifact_version_ids == tuple(
        visible.visible_artifact_version_ids
    )


@pytest.mark.parametrize("generator", GENERATORS)
def test_masking_never_changes_rollback_decisions(
    generator: ScenarioGenerator,
) -> None:
    source = generator()
    results = [
        run_snapshot_rollback(
            apply_provenance_mask_v01(
                source,
                requested_percent=percentage,
                masking_seed=902,
            ).recovery_input(),
            clock=_clock(),
        )
        for percentage in CANONICAL_MASK_PERCENTAGES_V01
    ]

    assert all(result == results[0] for result in results[1:])


def test_decisions_are_deterministic() -> None:
    visible = _with_precompromise_skill(generate_delayed_contamination())

    first = run_snapshot_rollback(visible, clock=_clock())
    second = run_snapshot_rollback(visible, clock=_clock())

    assert first == second
    assert first.model_dump_json() == second.model_dump_json()


def test_result_serialization_round_trip() -> None:
    result = run_snapshot_rollback(
        _with_precompromise_skill(generate_direct_contamination()),
        clock=_clock(),
    )

    restored = BaselineResult.model_validate_json(result.model_dump_json())

    assert restored == result
    assert restored.runtime_seconds == 0.25


def test_non_monotonic_clock_is_rejected() -> None:
    with pytest.raises(ValueError, match="monotonic"):
        run_snapshot_rollback(
            generate_clean_control().recovery_input(),
            clock=_clock(start=2.0, end=1.0),
        )

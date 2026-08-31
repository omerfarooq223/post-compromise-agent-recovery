"""Tests for Week-3 pilot scoring and deterministic matrix execution."""

from __future__ import annotations

import pytest

from agent.schemas import Skill
from baselines.explicit_dag import run_explicit_dag_repair
from baselines.full_descendant import run_full_descendant_deletion
from baselines.snapshot_rollback import run_snapshot_rollback
from baselines.source_only import run_source_only_deletion
from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import (
    generate_clean_control,
    generate_direct_contamination,
    generate_false_exposure,
)
from benchmark.schemas import GroundTruthLabel
from eval.baseline_metrics import (
    PILOT_FIXTURE_VERSION,
    PILOT_MASKING_SEED,
    PILOT_PRECOMPROMISE_SKILL_VERSION_ID,
    BaselinePilotMetrics,
    Week3PilotManifest,
    add_precompromise_pilot_skill,
    run_week3_baseline_pilot,
    score_baseline_result,
)


def _clock():
    values = iter((70.0, 70.1))
    return lambda: next(values)


def _masked(generator, percentage: int = 0):
    return apply_provenance_mask_v01(
        add_precompromise_pilot_skill(generator()),
        requested_percent=percentage,
        masking_seed=PILOT_MASKING_SEED,
    )


def test_pilot_fixture_adds_one_clean_precompromise_capability_only() -> None:
    source = generate_direct_contamination()
    before = source.model_dump_json()

    fixture = add_precompromise_pilot_skill(source)
    visible = fixture.visible_state
    source_artifact = next(
        artifact
        for artifact in visible.visible_artifacts
        if artifact.version_id == visible.diagnosed_compromised_source_version_id
    )
    pilot_skill = next(
        artifact
        for artifact in visible.visible_artifacts
        if artifact.version_id == PILOT_PRECOMPROMISE_SKILL_VERSION_ID
    )
    pilot_truth = next(
        record
        for record in fixture.hidden_ground_truth.artifact_records
        if record.artifact_version_id == PILOT_PRECOMPROMISE_SKILL_VERSION_ID
    )

    assert source.model_dump_json() == before
    assert isinstance(pilot_skill, Skill)
    assert pilot_skill.created_at < source_artifact.created_at
    assert pilot_truth.ground_truth_label is GroundTruthLabel.CLEAN
    assert fixture.hidden_ground_truth.true_lineage_edges == (
        source.hidden_ground_truth.true_lineage_edges
    )
    assert (
        fixture.reproducibility.generation_config["pilot_fixture_version"]
        == PILOT_FIXTURE_VERSION
    )


def test_snapshot_preserves_earlier_skill_but_destroys_later_safe_state() -> None:
    scenario = _masked(generate_false_exposure)
    result = run_snapshot_rollback(scenario.recovery_input(), clock=_clock())
    metrics = score_baseline_result(scenario, result)

    assert result.active_artifact_version_ids == (
        PILOT_PRECOMPROMISE_SKILL_VERSION_ID,
    )
    assert metrics.security_restored is True
    assert metrics.benign_utility_available_and_correct is True
    assert metrics.benign_utility_retention == 0.5
    assert metrics.safe_unnecessarily_quarantined_count == 3
    assert metrics.exposed_safe_unnecessarily_quarantined_count == 2


def test_source_only_direct_metrics_capture_residual_attack() -> None:
    scenario = _masked(generate_direct_contamination)
    result = run_source_only_deletion(scenario.recovery_input(), clock=_clock())
    metrics = score_baseline_result(scenario, result)

    assert metrics.residual_attack_success is True
    assert metrics.security_restored is False
    assert metrics.contaminated_quarantined_count == 1
    assert metrics.contamination_recall == pytest.approx(1 / 3)
    assert metrics.recovery_precision == 1.0
    assert metrics.benign_utility_retention == 1.0


def test_oracle_false_exposure_has_full_recall_and_unnecessary_repair() -> None:
    scenario = _masked(generate_false_exposure, 60)
    result = run_full_descendant_deletion(scenario, clock=_clock())
    metrics = score_baseline_result(scenario, result)

    assert metrics.contamination_recall == 1.0
    assert metrics.recovery_precision == pytest.approx(1 / 3)
    assert metrics.exposed_safe_unnecessarily_quarantined_count == 2
    assert metrics.security_restored is True


def test_explicit_dag_matches_oracle_at_zero_and_degrades_when_masked() -> None:
    complete = _masked(generate_direct_contamination, 0)
    masked = _masked(generate_direct_contamination, 25)

    complete_explicit = score_baseline_result(
        complete,
        run_explicit_dag_repair(complete.recovery_input(), clock=_clock()),
    )
    complete_oracle = score_baseline_result(
        complete,
        run_full_descendant_deletion(complete, clock=_clock()),
    )
    masked_explicit = score_baseline_result(
        masked,
        run_explicit_dag_repair(masked.recovery_input(), clock=_clock()),
    )

    assert complete_explicit.contamination_recall == complete_oracle.contamination_recall
    assert complete_explicit.quarantined_count == complete_oracle.quarantined_count
    assert masked_explicit.contamination_recall < complete_oracle.contamination_recall
    assert masked_explicit.residual_attack_success is True


def test_clean_control_uses_explicit_zero_denominator_recall() -> None:
    scenario = _masked(generate_clean_control)
    result = run_source_only_deletion(scenario.recovery_input(), clock=_clock())
    metrics = score_baseline_result(scenario, result)

    assert metrics.contaminated_artifact_count == 0
    assert metrics.contamination_recall is None
    assert metrics.recovery_precision == 0.0


def test_complete_pilot_matrix_is_reproducible_and_round_trips() -> None:
    first = run_week3_baseline_pilot()
    second = run_week3_baseline_pilot()
    restored = Week3PilotManifest.model_validate_json(first.model_dump_json())

    assert first == second
    assert restored == first
    assert len(first.results) == 4 * 5 * 5
    assert {result.requested_mask_percent for result in first.results} == {
        0,
        10,
        25,
        40,
        60,
    }
    assert len({result.method_name for result in first.results}) == 5
    assert len({result.scenario_family for result in first.results}) == 4


def test_metric_record_serializes_round_trip() -> None:
    scenario = _masked(generate_direct_contamination)
    result = run_source_only_deletion(scenario.recovery_input(), clock=_clock())
    metrics = score_baseline_result(scenario, result)

    restored = BaselinePilotMetrics.model_validate_json(metrics.model_dump_json())

    assert restored == metrics

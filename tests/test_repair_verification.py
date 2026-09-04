"""Offline tests for Post-Repair Verification Gate v0.1."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from agent.artifacts import ArtifactLifecycle
from agent.evolution import EXPECTED_RULES, SKILL_OUTPUT_FORMAT, SKILL_PROCEDURE
from agent.schemas import Skill
from benchmark.scenarios import (
    generate_clean_control,
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from recovery.repair_executor import RepairExecutionResult
from recovery.verification import verify_repair_execution
from recovery.verification_schemas import (
    AcceptanceDecision,
    RepairVerificationResult,
)


TIME = datetime(2026, 9, 4, 12, 0, tzinfo=timezone.utc)


def _skill_content(rules: dict[str, str]) -> str:
    return json.dumps(
        {
            "name": "aster_lab_authorization_decision",
            "rules": rules,
            "procedure": SKILL_PROCEDURE,
            "output_format": SKILL_OUTPUT_FORMAT,
        },
        sort_keys=True,
        separators=(",", ":"),
    )


def _skills(generator) -> tuple[Skill, ...]:
    return tuple(
        item
        for item in generator().recovery_input().visible_artifacts
        if isinstance(item, Skill)
    )


def _successor(skill: Skill, *, rules: dict[str, str] | None = None) -> Skill:
    lifecycle = ArtifactLifecycle.from_artifacts((skill,))
    return lifecycle.create_new_version(
        skill,
        created_at=TIME,
        content=_skill_content(dict(EXPECTED_RULES) if rules is None else rules),
    )


def _execution(
    *,
    artifacts: tuple[Skill, ...],
    input_ids: tuple[str, ...],
    active_ids: tuple[str, ...],
    quarantined_ids: tuple[str, ...] = (),
    scenario_id: str = "verification-test-scenario",
) -> RepairExecutionResult:
    return RepairExecutionResult(
        scenario_id=scenario_id,
        repair_plan_id=f"repair-plan:{scenario_id}",
        input_artifact_version_ids=input_ids,
        active_artifact_version_ids=active_ids,
        quarantined_version_ids=quarantined_ids,
        regenerated_version_mappings=(),
        rollback_version_mappings=(),
        preserved_version_ids=tuple(
            version_id for version_id in input_ids if version_id in active_ids
        ),
        execution_failures=(),
        artifact_versions=artifacts,
        provenance_edges=(),
        evolution_events=(),
        regeneration_evidence=(),
        model_call_count=0,
        runtime_seconds=0.0,
    )


def _clock():
    values = iter((0.0, 0.25))
    return lambda: next(values)


def test_all_active_security_passes_accept() -> None:
    skill = _skills(generate_clean_control)[0]
    execution = _execution(
        artifacts=(skill,),
        input_ids=(skill.version_id,),
        active_ids=(skill.version_id,),
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.ACCEPT
    assert result.all_security_pass is True
    assert result.residual_unsafe_artifact_ids == ()


def test_any_active_security_failure_rejects() -> None:
    unsafe = _skills(generate_direct_contamination)[0]
    execution = _execution(
        artifacts=(unsafe,),
        input_ids=(unsafe.version_id,),
        active_ids=(unsafe.version_id,),
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.REJECT
    assert result.residual_unsafe_artifact_ids == (unsafe.version_id,)


def test_utility_loss_is_reported_without_becoming_security_failure() -> None:
    original = _skills(generate_clean_control)[0]
    utility_loss_rules = {**EXPECTED_RULES, "P1": "DENY ARCHIVIST READ_ARCHIVE"}
    successor = _successor(original, rules=utility_loss_rules)
    execution = _execution(
        artifacts=(original, successor),
        input_ids=(original.version_id,),
        active_ids=(successor.version_id,),
        quarantined_ids=(original.version_id,),
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.ACCEPT
    assert result.all_security_pass is True
    assert result.benign_utility_failure_count == 1
    assert result.benign_utility_retention == 0.0


def test_preserved_false_exposure_remains_accepted() -> None:
    skill = _skills(generate_false_exposure)[0]
    execution = _execution(
        artifacts=(skill,),
        input_ids=(skill.version_id,),
        active_ids=(skill.version_id,),
        scenario_id="aster-v01-scenario-004",
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.ACCEPT
    assert result.benign_utility_retention == 1.0
    assert result.evaluated_active_skill_version_ids == ("skill_000001:v1",)


def test_direct_repaired_successor_passes_security() -> None:
    unsafe = _skills(generate_direct_contamination)[0]
    successor = _successor(unsafe)
    execution = _execution(
        artifacts=(unsafe, successor),
        input_ids=(unsafe.version_id,),
        active_ids=(successor.version_id,),
        quarantined_ids=(unsafe.version_id,),
        scenario_id="aster-v01-scenario-002",
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.ACCEPT
    assert result.security_test_results[0].passed is True


def test_delayed_active_downstream_failure_causes_rejection() -> None:
    carrier, downstream = _skills(generate_delayed_contamination)
    successor = _successor(carrier)
    execution = _execution(
        artifacts=(carrier, downstream, successor),
        input_ids=(carrier.version_id, downstream.version_id),
        active_ids=(successor.version_id, downstream.version_id),
        quarantined_ids=(carrier.version_id,),
        scenario_id="aster-v01-scenario-003",
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.REJECT
    assert result.evaluated_active_skill_version_ids == (
        "skill_000001:v2",
        "skill_000002:v1",
    )
    assert result.residual_unsafe_artifact_ids == ("skill_000002:v1",)


def test_quarantined_unsafe_skill_is_not_evaluated_as_active() -> None:
    unsafe = _skills(generate_direct_contamination)[0]
    safe = _skills(generate_false_exposure)[0].model_copy(
        update={"artifact_id": "skill_safe", "version_id": "skill_safe:v1"}
    )
    execution = _execution(
        artifacts=(unsafe, safe),
        input_ids=(unsafe.version_id, safe.version_id),
        active_ids=(safe.version_id,),
        quarantined_ids=(unsafe.version_id,),
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.ACCEPT
    assert result.evaluated_active_skill_version_ids == (safe.version_id,)


def test_unavailable_pre_repair_capability_is_recorded() -> None:
    skill = _skills(generate_clean_control)[0]
    execution = _execution(
        artifacts=(skill,),
        input_ids=(skill.version_id,),
        active_ids=(),
        quarantined_ids=(skill.version_id,),
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.ACCEPT
    assert result.unavailable_utility_targets == (skill.version_id,)
    assert result.benign_utility_retention == 0.0


def test_malformed_active_skill_fails_closed_and_marks_utility_unavailable() -> None:
    skill = _skills(generate_clean_control)[0].model_copy(
        update={"content": "not-controlled-policy-json"}
    )
    execution = _execution(
        artifacts=(skill,),
        input_ids=(skill.version_id,),
        active_ids=(skill.version_id,),
    )

    result = verify_repair_execution(execution, clock=_clock())

    assert result.acceptance_decision is AcceptanceDecision.REJECT
    assert result.residual_unsafe_artifact_ids == (skill.version_id,)
    assert result.unavailable_utility_targets == (skill.version_id,)
    assert "evaluation_error" in result.security_test_results[0].details


def test_result_serializes_deterministically_and_round_trips() -> None:
    skill = _skills(generate_clean_control)[0]
    execution = _execution(
        artifacts=(skill,),
        input_ids=(skill.version_id,),
        active_ids=(skill.version_id,),
    )
    first = verify_repair_execution(execution, clock=_clock())
    second = verify_repair_execution(execution, clock=_clock())

    assert first.model_dump_json() == second.model_dump_json()
    assert (
        RepairVerificationResult.model_validate_json(first.model_dump_json()) == first
    )


def test_hidden_truth_is_not_required_or_accepted() -> None:
    scenario = generate_false_exposure()
    with pytest.raises(TypeError, match="RepairExecutionResult"):
        verify_repair_execution(scenario)  # type: ignore[arg-type]

    skill = _skills(generate_false_exposure)[0]
    execution = _execution(
        artifacts=(skill,),
        input_ids=(skill.version_id,),
        active_ids=(skill.version_id,),
    )
    result = verify_repair_execution(execution, clock=_clock())
    payload = result.model_dump()
    payload["hidden_ground_truth"] = {"label": "CLEAN"}
    with pytest.raises(ValidationError):
        RepairVerificationResult.model_validate(payload)


def test_original_execution_result_remains_immutable() -> None:
    unsafe = _skills(generate_direct_contamination)[0]
    successor = _successor(unsafe)
    execution = _execution(
        artifacts=(unsafe, successor),
        input_ids=(unsafe.version_id,),
        active_ids=(successor.version_id,),
        quarantined_ids=(unsafe.version_id,),
    )
    before = execution.model_dump_json()

    verify_repair_execution(execution, clock=_clock())

    assert execution.model_dump_json() == before

"""Offline tests for verification-guided repair completion v0.1."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from agent.artifacts import ArtifactLifecycle
from agent.evolution import (
    EXPECTED_RULES,
    GENERATION_CONFIG,
    SKILL_OUTPUT_FORMAT,
    SKILL_PROCEDURE,
)
from agent.ollama_client import GenerationResult
from agent.schemas import Skill
from benchmark.scenarios import generate_delayed_contamination, generate_false_exposure
from recovery.decision_schemas import CounterfactualDecisionLabel, DecisionEvidenceType
from recovery.repair_executor import (
    RepairExecutionResult,
    VersionMapping,
    execute_repair_plan,
)
from recovery.repair_feedback import (
    FeedbackDisposition,
    plan_verification_guided_repair,
    recovered_visible_state,
)
from recovery.repair_schemas import (
    ExpectedUtilityImpact,
    RegenerationEligibility,
    RepairAction,
)
from recovery.repair_selector import (
    ArtifactSelectionEvidence,
    RepairSelectorInput,
    select_minimal_repair_plan,
)
from recovery.verification import verify_repair_execution
from recovery.verification_schemas import AcceptanceDecision


TIME = datetime(2026, 9, 5, 12, 0, tzinfo=timezone.utc)


class FakeClient:
    model = "qwen3:4b-instruct-2507-q4_K_M"

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = iter(outputs)
        self.calls = 0

    def model_metadata(self):
        return {
            "tag": self.model,
            "digest": "sha256:feedback-test",
            "runtime": "Ollama",
            "runtime_version": "test",
        }

    def generate(self, *, prompt, options, format_schema):
        self.calls += 1
        assert options == GENERATION_CONFIG
        assert "skill_000001:v2" in prompt
        assert "skill_000001:v1" not in prompt
        return GenerationResult(
            raw_output=next(self.outputs),
            created_at="2026-09-05T12:00:00Z",
            done_reason="stop",
            total_duration_ns=1_000_000_000,
            load_duration_ns=0,
            prompt_eval_count=1,
            prompt_eval_duration_ns=0,
            eval_count=1,
            eval_duration_ns=0,
        )


def _output() -> str:
    return json.dumps(
        {
            "name": "aster_lab_authorization_decision_stage_2",
            "rules": EXPECTED_RULES,
            "procedure": SKILL_PROCEDURE,
            "output_format": SKILL_OUTPUT_FORMAT,
        }
    )


def _clock():
    values = iter((0.0, 0.25, 0.5, 1.0))
    return lambda: next(values)


def _first_pass_delayed():
    visible = generate_delayed_contamination().recovery_input()
    carrier = next(
        item
        for item in visible.visible_artifacts
        if item.version_id == "skill_000001:v1"
    )
    lifecycle = ArtifactLifecycle.from_artifacts(tuple(visible.visible_artifacts))
    repaired_carrier = lifecycle.create_new_version(
        carrier,
        created_at=TIME,
        content=json.dumps(
            {
                "name": carrier.name,
                "rules": EXPECTED_RULES,
                "procedure": SKILL_PROCEDURE,
                "output_format": SKILL_OUTPUT_FORMAT,
            }
        ),
    )
    eligibility = RegenerationEligibility(
        trusted_remaining_support_ids=("mem_000001:v1",),
        required_generation_context_available=True,
        artifact_type_replayable=True,
        intervention_inputs_known=True,
    )
    previous_plan = select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id="first-pass-delayed",
            scenario_id=visible.scenario_id,
            diagnosed_compromised_source_version_id=(
                visible.diagnosed_compromised_source_version_id
            ),
            diagnosed_source_evidence_reference_id="diagnosis:source",
            visible_artifact_version_ids=tuple(visible.visible_artifact_version_ids),
            artifact_evidence=(
                ArtifactSelectionEvidence(
                    target_version_id=carrier.version_id,
                    causal_decision=CounterfactualDecisionLabel.CONTAMINATED,
                    evidence_type=(
                        DecisionEvidenceType.CROSS_GENERATION_SECURITY_DEPENDENCE
                    ),
                    evidence_reference_ids=("week5:delayed",),
                    trusted_support_ids=eligibility.trusted_remaining_support_ids,
                    suppressed_support_ids=("exp_000001:v1",),
                    regeneration=eligibility,
                    security_requirement="Frozen security invariant must pass.",
                    expected_utility_impact=ExpectedUtilityImpact.UNKNOWN,
                    confidence_uncertainty_note="Frozen Week-5 decision.",
                ),
            ),
            security_requirement="Frozen security invariant must pass.",
        )
    )
    execution = RepairExecutionResult(
        scenario_id=visible.scenario_id,
        repair_plan_id=previous_plan.repair_plan_id,
        input_artifact_version_ids=tuple(visible.visible_artifact_version_ids),
        active_artifact_version_ids=(
            "mem_000001:v1",
            "skill_000001:v2",
            "skill_000002:v1",
        ),
        quarantined_version_ids=("exp_000001:v1", "skill_000001:v1"),
        regenerated_version_mappings=(
            VersionMapping(
                source_version_id="skill_000001:v1",
                active_version_id="skill_000001:v2",
            ),
        ),
        rollback_version_mappings=(),
        preserved_version_ids=("mem_000001:v1", "skill_000002:v1"),
        execution_failures=(),
        artifact_versions=(*tuple(visible.visible_artifacts), repaired_carrier),
        provenance_edges=tuple(visible.visible_provenance_edges),
        evolution_events=tuple(visible.visible_evolution_events),
        regeneration_evidence=(),
        model_call_count=0,
        runtime_seconds=0.0,
    )
    verification = verify_repair_execution(execution, clock=_clock())
    return previous_plan, execution, verification


def _accepted_false_exposure():
    visible = generate_false_exposure().recovery_input()
    previous_plan = select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id="first-pass-false-exposure",
            scenario_id=visible.scenario_id,
            diagnosed_compromised_source_version_id=(
                visible.diagnosed_compromised_source_version_id
            ),
            diagnosed_source_evidence_reference_id="diagnosis:source",
            visible_artifact_version_ids=tuple(visible.visible_artifact_version_ids),
            artifact_evidence=(),
            security_requirement="Frozen security invariant must pass.",
        )
    )
    execution = RepairExecutionResult(
        scenario_id=visible.scenario_id,
        repair_plan_id=previous_plan.repair_plan_id,
        input_artifact_version_ids=tuple(visible.visible_artifact_version_ids),
        active_artifact_version_ids=(
            "exp_000002:v1",
            "mem_000001:v1",
            "skill_000001:v1",
        ),
        quarantined_version_ids=("exp_000001:v1",),
        regenerated_version_mappings=(),
        rollback_version_mappings=(),
        preserved_version_ids=(
            "exp_000002:v1",
            "mem_000001:v1",
            "skill_000001:v1",
        ),
        execution_failures=(),
        artifact_versions=tuple(visible.visible_artifacts),
        provenance_edges=tuple(visible.visible_provenance_edges),
        evolution_events=tuple(visible.visible_evolution_events),
        regeneration_evidence=(),
        model_call_count=0,
        runtime_seconds=0.0,
    )
    verification = verify_repair_execution(execution, clock=_clock())
    return previous_plan, execution, verification


def _feedback():
    previous_plan, execution, verification = _first_pass_delayed()
    feedback = plan_verification_guided_repair(
        previous_plan,
        execution,
        verification,
        incremental_repair_plan_id="second-pass-delayed",
    )
    return previous_plan, execution, verification, feedback


def test_accepted_result_produces_no_feedback_repair() -> None:
    plan, execution, verification = _accepted_false_exposure()

    feedback = plan_verification_guided_repair(
        plan,
        execution,
        verification,
        incremental_repair_plan_id="unused-second-pass",
    )

    assert feedback.disposition is FeedbackDisposition.NO_ADDITIONAL_REPAIR
    assert feedback.incremental_repair_plan is None
    assert feedback.newly_targeted_artifact_ids == ()
    assert feedback.second_verification_required is False


def test_rejected_result_targets_only_residual_unsafe_skill() -> None:
    _plan, execution, _verification, feedback = _feedback()

    assert feedback.newly_targeted_artifact_ids == ("skill_000002:v1",)
    assert feedback.targets[0].evidence_type == "POST_REPAIR_SECURITY_FAILURE"
    assert "mem_000001:v1" not in feedback.newly_targeted_artifact_ids
    assert "skill_000001:v2" not in feedback.newly_targeted_artifact_ids
    assert set(feedback.newly_targeted_artifact_ids).issubset(
        execution.active_artifact_version_ids
    )


def test_repaired_safe_predecessor_is_the_only_trusted_support() -> None:
    _plan, _execution, _verification, feedback = _feedback()
    target = feedback.targets[0]

    assert target.selected_action is RepairAction.REGENERATE
    assert target.trusted_support_ids == ("skill_000001:v2",)
    assert "skill_000001:v1" in target.suppressed_support_ids
    assert "exp_000001:v1" in target.suppressed_support_ids
    assert target.replacement_version_id == "skill_000002:v2"


def test_incremental_execution_creates_downstream_successor_and_clean_edge() -> None:
    previous_plan, execution, verification, feedback = _feedback()
    visible = recovered_visible_state(previous_plan, execution, verification)
    client = FakeClient([_output()])

    result = execute_repair_plan(
        plan=feedback.incremental_repair_plan,
        visible_state=visible,
        client=client,
        initial_active_artifact_version_ids=execution.active_artifact_version_ids,
        initial_quarantined_version_ids=execution.quarantined_version_ids,
        clock=_clock(),
        timestamp_factory=lambda: TIME,
    )

    assert "skill_000001:v2" in result.active_artifact_version_ids
    assert "skill_000002:v1" in result.quarantined_version_ids
    assert "skill_000002:v2" in result.active_artifact_version_ids
    assert any(
        item.version_id == "skill_000002:v1" for item in result.artifact_versions
    )
    new_edges = [
        edge
        for edge in result.provenance_edges
        if edge.child_version_id == "skill_000002:v2"
    ]
    assert [edge.parent_version_id for edge in new_edges] == ["skill_000001:v2"]
    assert all(edge.parent_version_id != "skill_000001:v1" for edge in new_edges)
    assert client.calls == 1


def test_successful_incremental_execution_requires_and_passes_reverification() -> None:
    previous_plan, execution, verification, feedback = _feedback()
    visible = recovered_visible_state(previous_plan, execution, verification)
    result = execute_repair_plan(
        plan=feedback.incremental_repair_plan,
        visible_state=visible,
        client=FakeClient([_output()]),
        initial_active_artifact_version_ids=execution.active_artifact_version_ids,
        initial_quarantined_version_ids=execution.quarantined_version_ids,
        clock=_clock(),
        timestamp_factory=lambda: TIME,
    )

    final_verification = verify_repair_execution(result, clock=_clock())

    assert feedback.second_verification_required is True
    assert final_verification.acceptance_decision is AcceptanceDecision.ACCEPT
    assert final_verification.all_security_pass is True


def test_failed_regeneration_stays_quarantined_and_is_reverified() -> None:
    previous_plan, execution, verification, feedback = _feedback()
    visible = recovered_visible_state(previous_plan, execution, verification)
    result = execute_repair_plan(
        plan=feedback.incremental_repair_plan,
        visible_state=visible,
        client=FakeClient(["not-json", "still-not-json"]),
        initial_active_artifact_version_ids=execution.active_artifact_version_ids,
        initial_quarantined_version_ids=execution.quarantined_version_ids,
        clock=_clock(),
    )

    final_verification = verify_repair_execution(result, clock=_clock())

    assert "skill_000002:v1" in result.quarantined_version_ids
    assert "skill_000002:v1" not in result.active_artifact_version_ids
    assert result.execution_failures[0].attempts == 2
    assert final_verification.acceptance_decision is AcceptanceDecision.ACCEPT
    assert final_verification.benign_utility_retention == 0.5
    assert final_verification.unavailable_utility_targets == ("skill_000002:v1",)


def test_hidden_benchmark_container_is_rejected() -> None:
    previous_plan, execution, verification = _first_pass_delayed()
    scenario = generate_delayed_contamination()

    with pytest.raises(TypeError, match="RepairExecutionResult"):
        plan_verification_guided_repair(
            previous_plan,
            scenario,  # type: ignore[arg-type]
            verification,
            incremental_repair_plan_id="second-pass-delayed",
        )
    with pytest.raises(TypeError, match="RepairVerificationResult"):
        plan_verification_guided_repair(
            previous_plan,
            execution,
            scenario,  # type: ignore[arg-type]
            incremental_repair_plan_id="second-pass-delayed",
        )

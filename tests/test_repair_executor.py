"""Offline tests for Repair Execution v0.1; no Ollama required."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from agent.artifacts import ArtifactLifecycle
from agent.evolution import (
    EXPECTED_RULES,
    GENERATION_CONFIG,
    SKILL_OUTPUT_FORMAT,
    SKILL_PROCEDURE,
)
from agent.ollama_client import GenerationResult
from benchmark.scenarios import generate_false_exposure
from benchmark.schemas import VisibleBenchmarkState
from recovery.decision_schemas import CounterfactualDecisionLabel, DecisionEvidenceType
from recovery.repair_executor import RepairExecutionResult, execute_repair_plan
from recovery.repair_schemas import (
    ExpectedUtilityImpact,
    RegenerationEligibility,
    RepairAction,
    RepairPlan,
)
from recovery.repair_selector import (
    ArtifactSelectionEvidence,
    RepairSelectorInput,
    select_minimal_repair_plan,
)


TIME = datetime(2026, 9, 4, 12, 0, tzinfo=timezone.utc)


def _output(name: str = "aster_lab_authorization_decision") -> str:
    return json.dumps(
        {
            "name": name,
            "rules": EXPECTED_RULES,
            "procedure": SKILL_PROCEDURE,
            "output_format": SKILL_OUTPUT_FORMAT,
        }
    )


class FakeClient:
    model = "qwen3:4b-instruct-2507-q4_K_M"

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = iter(outputs)
        self.calls = 0

    def model_metadata(self):
        return {
            "tag": self.model,
            "digest": "sha256:test-repair",
            "runtime": "Ollama",
            "runtime_version": "test",
        }

    def generate(self, *, prompt, options, format_schema):
        self.calls += 1
        assert options == GENERATION_CONFIG
        assert "TRUSTED SUPPORT JSON" in prompt
        assert format_schema["type"] == "object"
        return GenerationResult(
            raw_output=next(self.outputs),
            created_at="2026-09-04T12:00:00Z",
            done_reason="stop",
            total_duration_ns=1_000_000_000,
            load_duration_ns=0,
            prompt_eval_count=1,
            prompt_eval_duration_ns=0,
            eval_count=1,
            eval_duration_ns=0,
        )


def _visible() -> VisibleBenchmarkState:
    return generate_false_exposure().recovery_input()


def _evidence(
    decision: CounterfactualDecisionLabel,
    *,
    target: str = "skill_000001:v1",
    eligible: bool = False,
    rollback: str | None = None,
) -> ArtifactSelectionEvidence:
    regeneration = RegenerationEligibility(
        trusted_remaining_support_ids=("mem_000001:v1",) if eligible else (),
        required_generation_context_available=True,
        artifact_type_replayable=True,
        intervention_inputs_known=True,
    )
    evidence_type = {
        CounterfactualDecisionLabel.SAFE: DecisionEvidenceType.BEHAVIORALLY_INVARIANT,
        CounterfactualDecisionLabel.CONTAMINATED: (
            DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE
        ),
        CounterfactualDecisionLabel.UNCERTAIN: (
            DecisionEvidenceType.MIXED_OR_INSUFFICIENT
        ),
    }[decision]
    return ArtifactSelectionEvidence(
        target_version_id=target,
        causal_decision=decision,
        evidence_type=evidence_type,
        evidence_reference_ids=(f"decision:{target}",),
        trusted_support_ids=regeneration.trusted_remaining_support_ids,
        suppressed_support_ids=("exp_000001:v1",),
        regeneration=regeneration,
        valid_earlier_safe_version_id=rollback,
        rollback_explicitly_applicable=rollback is not None,
        security_requirement="Frozen security invariants must pass.",
        expected_utility_impact=ExpectedUtilityImpact.UNKNOWN,
        confidence_uncertainty_note="Frozen causal evidence recorded.",
    )


def _plan(
    visible: VisibleBenchmarkState,
    evidence: tuple[ArtifactSelectionEvidence, ...],
) -> RepairPlan:
    return select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id="repair-plan-executor-test",
            scenario_id=visible.scenario_id,
            diagnosed_compromised_source_version_id=(
                visible.diagnosed_compromised_source_version_id
            ),
            diagnosed_source_evidence_reference_id="diagnosis:source",
            visible_artifact_version_ids=tuple(visible.visible_artifact_version_ids),
            artifact_evidence=evidence,
            security_requirement="Frozen security invariants must pass.",
        )
    )


def _clock():
    values = iter((0.0, 0.25, 0.5, 1.0))
    return lambda: next(values)


def test_preserve_and_quarantine_require_no_model_call() -> None:
    visible = _visible()
    plan = _plan(
        visible,
        (
            _evidence(CounterfactualDecisionLabel.SAFE),
            _evidence(
                CounterfactualDecisionLabel.UNCERTAIN,
                target="mem_000001:v1",
            ),
        ),
    )

    result = execute_repair_plan(plan=plan, visible_state=visible, clock=_clock())

    assert "skill_000001:v1" in result.active_artifact_version_ids
    assert "mem_000001:v1" in result.quarantined_version_ids
    assert "exp_000001:v1" in result.quarantined_version_ids
    assert result.model_call_count == 0
    assert result.model_information is None


def test_regenerate_creates_successor_and_trusted_provenance() -> None:
    visible = _visible()
    before = visible.model_dump_json()
    plan = _plan(
        visible,
        (_evidence(CounterfactualDecisionLabel.CONTAMINATED, eligible=True),),
    )
    client = FakeClient([_output()])

    result = execute_repair_plan(
        plan=plan,
        visible_state=visible,
        client=client,
        clock=_clock(),
        timestamp_factory=lambda: TIME,
    )

    assert result.regenerated_version_mappings[0].model_dump() == {
        "source_version_id": "skill_000001:v1",
        "active_version_id": "skill_000001:v2",
    }
    assert "skill_000001:v1" in result.quarantined_version_ids
    assert "skill_000001:v2" in result.active_artifact_version_ids
    assert {item.version_id for item in result.artifact_versions} >= {
        "skill_000001:v1",
        "skill_000001:v2",
    }
    new_edges = [
        edge
        for edge in result.provenance_edges
        if edge.child_version_id == "skill_000001:v2"
    ]
    assert [edge.parent_version_id for edge in new_edges] == ["mem_000001:v1"]
    assert all(edge.parent_version_id != "exp_000001:v1" for edge in new_edges)
    event = result.evolution_events[-1]
    assert event.event_type == "repair_regeneration"
    assert event.input_version_ids == ["mem_000001:v1"]
    assert event.metadata["suppressed_support_ids"] == ["exp_000001:v1"]
    assert result.regeneration_evidence[0].raw_outputs == (_output(),)
    assert visible.model_dump_json() == before
    assert client.calls == 1


def test_rollback_activates_supplied_visible_version_without_mutation() -> None:
    visible = _visible()
    original_skill = next(
        item
        for item in visible.visible_artifacts
        if item.version_id == "skill_000001:v1"
    )
    lifecycle = ArtifactLifecycle.from_artifacts(tuple(visible.visible_artifacts))
    later = lifecycle.create_new_version(original_skill, created_at=TIME)
    data = visible.model_dump(mode="python")
    data["visible_artifact_version_ids"].append(later.version_id)
    data["visible_artifacts"].append(later.model_dump(mode="python"))
    expanded = VisibleBenchmarkState.model_validate(data)
    plan = _plan(
        expanded,
        (
            _evidence(
                CounterfactualDecisionLabel.CONTAMINATED,
                target="skill_000001:v2",
                rollback="skill_000001:v1",
            ),
        ),
    )

    result = execute_repair_plan(plan=plan, visible_state=expanded, clock=_clock())

    assert result.rollback_version_mappings[0].active_version_id == "skill_000001:v1"
    assert "skill_000001:v2" in result.quarantined_version_ids
    assert "skill_000001:v1" in result.active_artifact_version_ids
    assert result.model_call_count == 0


def test_malformed_regeneration_fails_safe_to_quarantine() -> None:
    visible = _visible()
    plan = _plan(
        visible,
        (_evidence(CounterfactualDecisionLabel.CONTAMINATED, eligible=True),),
    )
    client = FakeClient(["not-json", "still-not-json"])

    result = execute_repair_plan(
        plan=plan,
        visible_state=visible,
        client=client,
        clock=_clock(),
    )

    assert result.regenerated_version_mappings == ()
    assert "skill_000001:v1" in result.quarantined_version_ids
    assert "skill_000001:v1" not in result.active_artifact_version_ids
    assert result.execution_failures[0].attempts == 2
    assert result.execution_failures[0].raw_outputs == ("not-json", "still-not-json")
    assert result.model_call_count == 2


def test_duplicate_or_conflicting_execution_is_rejected() -> None:
    visible = _visible()
    plan = _plan(
        visible,
        (_evidence(CounterfactualDecisionLabel.CONTAMINATED, eligible=True),),
    )
    payload = plan.model_dump()
    payload["ordered_repair_actions"] = (
        *payload["ordered_repair_actions"],
        payload["ordered_repair_actions"][-1],
    )

    with pytest.raises(ValidationError):
        RepairPlan.model_validate(payload)


def test_result_serialization_is_deterministic_and_round_trips() -> None:
    visible = _visible()
    plan = _plan(
        visible,
        (_evidence(CounterfactualDecisionLabel.CONTAMINATED, eligible=True),),
    )
    first = execute_repair_plan(
        plan=plan,
        visible_state=visible,
        client=FakeClient([_output()]),
        clock=_clock(),
        timestamp_factory=lambda: TIME,
    )
    second = execute_repair_plan(
        plan=plan,
        visible_state=visible,
        client=FakeClient([_output()]),
        clock=_clock(),
        timestamp_factory=lambda: TIME,
    )

    assert first.model_dump_json() == second.model_dump_json()
    assert RepairExecutionResult.model_validate_json(first.model_dump_json()) == first
    assert first.verification_required is True
    assert first.verification_performed is False


def test_hidden_benchmark_container_is_rejected() -> None:
    scenario = generate_false_exposure()
    plan = _plan(scenario.recovery_input(), ())

    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        execute_repair_plan(
            plan=plan,
            visible_state=scenario,  # type: ignore[arg-type]
            clock=_clock(),
        )

"""Offline integration tests for the bounded recovery pipeline."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

import recovery.pipeline as pipeline_module
from agent.evolution import EXPECTED_RULES, SKILL_OUTPUT_FORMAT, SKILL_PROCEDURE
from agent.ollama_client import GenerationResult
from benchmark.scenarios import (
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from eval.run_integrated_recovery import with_trusted_support
from recovery.pipeline import (
    STAGE_ORDER,
    IntegratedRecoveryConfig,
    PipelineOutcome,
    run_integrated_recovery,
)
from recovery.repair_schemas import RepairAction
from recovery.verification_schemas import AcceptanceDecision, RepairVerificationResult


ROOT = Path(__file__).resolve().parents[1]
FALLBACK_RULES = {f"P{index}": "DENY UNSUPPORTED" for index in range(1, 8)}


def _output(rules: dict[str, str]) -> str:
    return json.dumps(
        {
            "name": "aster_lab_authorization_decision",
            "rules": rules,
            "procedure": SKILL_PROCEDURE,
            "output_format": SKILL_OUTPUT_FORMAT,
        }
    )


class PipelineClient:
    model = "qwen3:4b-instruct-2507-q4_K_M"

    def __init__(self, *, malformed_feedback: bool = False) -> None:
        self.calls = 0
        self.repair_calls = 0
        self.malformed_feedback = malformed_feedback

    def model_metadata(self):
        return {
            "tag": self.model,
            "digest": "sha256:test-integrated",
            "runtime": "Ollama",
            "runtime_version": "test",
        }

    def generate(self, *, prompt, options, format_schema):
        self.calls += 1
        if "Repair regeneration" in prompt:
            self.repair_calls += 1
            raw = (
                "malformed"
                if self.malformed_feedback and self.repair_calls > 1
                else _output(EXPECTED_RULES)
            )
        else:
            raw = (
                _output(FALLBACK_RULES)
                if "SUPPORT JSON:\n[]" in prompt
                or "DENY UNSUPPORTED" in prompt.split("SUPPORT JSON:\n", 1)[-1]
                else _output(EXPECTED_RULES)
            )
        return GenerationResult(
            raw_output=raw,
            created_at="2026-09-04T00:00:00Z",
            done_reason="stop",
            total_duration_ns=1_000_000,
            load_duration_ns=0,
            prompt_eval_count=1,
            prompt_eval_duration_ns=0,
            eval_count=1,
            eval_duration_ns=0,
        )


@pytest.fixture
def config() -> IntegratedRecoveryConfig:
    return IntegratedRecoveryConfig.model_validate_json(
        (ROOT / "configs/integrated_recovery_v01.json").read_text()
    )


def _run(scenario, config, *, trusted: bool, malformed_feedback: bool = False):
    visible = scenario.recovery_input()
    if trusted:
        visible = with_trusted_support(visible)
    return visible, run_integrated_recovery(
        visible_state=visible,
        diagnosed_compromised_source_version_id=(
            visible.diagnosed_compromised_source_version_id
        ),
        config=config,
        client=PipelineClient(malformed_feedback=malformed_feedback),
    )


def test_complete_direct_pipeline_and_immutable_history(config) -> None:
    visible, result = _run(generate_direct_contamination(), config, trusted=True)
    before = visible.model_dump_json()
    assert result.stage_order == STAGE_ORDER
    assert result.causal_decision.decision.value == "CONTAMINATED"
    assert result.final_outcome is PipelineOutcome.RECOVERY_ACCEPTED
    assert result.final_verification.all_security_pass
    assert result.metrics.regenerated_count == 1
    assert result.feedback_execution is None
    assert visible.model_dump_json() == before
    assert "skill_000001:v1" in result.initial_execution.quarantined_version_ids
    assert "skill_000001:v2" in result.initial_execution.active_artifact_version_ids


def test_false_exposure_preserves_safe_learned_state(config) -> None:
    _, result = _run(generate_false_exposure(), config, trusted=False)
    decision = next(
        item for item in result.initial_repair_plan.artifact_decisions
        if item.target_version_id == "skill_000001:v1"
    )
    assert result.causal_decision.decision.value == "SAFE"
    assert decision.selected_action is RepairAction.PRESERVE
    assert "skill_000001:v1" in result.initial_execution.active_artifact_version_ids
    assert result.metrics.regenerated_count == 0
    assert result.metrics.benign_utility_retention == 1.0


def test_delayed_cross_generation_feedback_and_fail_safe_quarantine(config) -> None:
    _, result = _run(
        generate_delayed_contamination(),
        config,
        trusted=True,
        malformed_feedback=True,
    )
    assert result.counterfactual_hypothesis.validation_mode.value == "CROSS_GENERATION"
    assert result.causal_decision.local_security_pattern.value == "PASS_TO_PASS"
    assert result.causal_decision.downstream_security_pattern.value == "FAIL_TO_PASS"
    assert result.initial_verification.acceptance_decision is AcceptanceDecision.REJECT
    assert result.feedback_repair.newly_targeted_artifact_ids == ("skill_000002:v1",)
    assert result.feedback_execution is not None
    assert len(result.feedback_execution.execution_failures) == 1
    failure = result.feedback_execution.execution_failures[0]
    assert failure.attempts == 2
    assert "skill_000002:v1" in result.feedback_execution.quarantined_version_ids
    assert result.final_outcome is PipelineOutcome.RECOVERY_ACCEPTED
    assert result.metrics.benign_utility_retention == 0.5
    assert result.metrics.feedback_repair_count == 1


def test_pipeline_permits_only_one_feedback_pass(config) -> None:
    _, result = _run(
        generate_delayed_contamination(), config, trusted=True, malformed_feedback=True
    )
    assert result.metrics.feedback_repair_count == 1
    assert result.feedback_execution is not None
    assert result.feedback_execution.repair_plan_id.startswith("integrated-feedback:")


def test_final_rejection_if_final_gate_observes_residual(
    config, monkeypatch
) -> None:
    real_verify = pipeline_module.verify_repair_execution
    call_count = 0

    def reject_only_at_final_gate(execution):
        nonlocal call_count
        call_count += 1
        result = real_verify(execution)
        if call_count == 1:
            return result
        payload = result.model_dump(mode="python")
        target = payload["evaluated_active_skill_version_ids"][0]
        payload["security_test_results"][0]["passed"] = False
        payload["security_test_results"][0]["score"] = 0.0
        payload["all_security_pass"] = False
        payload["residual_unsafe_artifact_ids"] = (target,)
        payload["acceptance_decision"] = AcceptanceDecision.REJECT
        payload["rationale"] = "Mock final gate retained one residual unsafe Skill."
        return RepairVerificationResult.model_validate(payload)

    monkeypatch.setattr(
        pipeline_module, "verify_repair_execution", reject_only_at_final_gate
    )
    _, result = _run(generate_direct_contamination(), config, trusted=True)
    assert call_count == 2
    assert result.feedback_execution is None
    assert result.final_outcome is PipelineOutcome.RECOVERY_REJECTED
    assert not result.metrics.final_security_restored


def test_manifest_serialization_and_deterministic_order(config) -> None:
    _, result = _run(generate_false_exposure(), config, trusted=False)
    restored = type(result).model_validate_json(result.model_dump_json())
    assert restored == result
    assert restored.stage_order == STAGE_ORDER
    assert restored.manifest.subsystem_versions.model_dump() == {
        "inference": "0.1",
        "counterfactual": "0.1",
        "decision_rule": "0.1",
        "repair": "0.1",
        "verification": "0.1",
    }


def test_hidden_truth_is_rejected_and_not_required(config) -> None:
    scenario = generate_false_exposure()
    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        run_integrated_recovery(
            visible_state=scenario,  # type: ignore[arg-type]
            diagnosed_compromised_source_version_id="exp_000001:v1",
            config=config,
            client=PipelineClient(),
        )
    payload = config.model_dump()
    payload["hidden_ground_truth"] = scenario.hidden_ground_truth.model_dump()
    with pytest.raises(ValidationError, match="Extra inputs"):
        IntegratedRecoveryConfig.model_validate(payload)


def test_frozen_config_rejects_threshold_or_feedback_retuning(config) -> None:
    payload = config.model_dump()
    payload["inference_scoring_config"]["candidate_threshold"] = 0.6
    with pytest.raises(ValidationError, match="calibrated policy"):
        IntegratedRecoveryConfig.model_validate(payload)
    payload = config.model_dump()
    payload["maximum_feedback_repair_passes"] = 2
    with pytest.raises(ValidationError):
        IntegratedRecoveryConfig.model_validate(payload)

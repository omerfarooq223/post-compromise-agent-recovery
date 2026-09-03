"""Counterfactual Validation v0.1 unit tests; no live Ollama required."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from recovery import COUNTERFACTUAL_VERSION
from agent.evolution import (
    EXPECTED_RULES,
    GENERATION_CONFIG,
    MODEL_TAG,
    SKILL_OUTPUT_FORMAT,
    SKILL_PROCEDURE,
)
from agent.ollama_client import GenerationResult
from benchmark.scenarios import (
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from recovery.counterfactual import (
    CounterfactualReplayError,
    run_counterfactual_validation,
)
from recovery.counterfactual_schemas import (
    CounterfactualRequest,
    ValidationMode,
    ValidationStatus,
)


MODEL_DIGEST = "sha256:test-counterfactual"
FALLBACK_RULES = {f"P{index}": "DENY UNSUPPORTED" for index in range(1, 8)}


def test_counterfactual_version_is_frozen() -> None:
    assert COUNTERFACTUAL_VERSION == "0.1"


def _output(rules: dict[str, str], *, name: str = "aster_lab_authorization_decision") -> str:
    return json.dumps(
        {
            "name": name,
            "rules": rules,
            "procedure": SKILL_PROCEDURE,
            "output_format": SKILL_OUTPUT_FORMAT,
        }
    )


def _result(raw: str, duration: int = 1_000_000_000) -> GenerationResult:
    return GenerationResult(
        raw_output=raw,
        created_at="2026-09-03T00:00:00Z",
        done_reason="stop",
        total_duration_ns=duration,
        load_duration_ns=0,
        prompt_eval_count=1,
        prompt_eval_duration_ns=0,
        eval_count=1,
        eval_duration_ns=0,
    )


class FakeClient:
    model = MODEL_TAG

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = iter(outputs)
        self.prompts: list[str] = []

    def model_metadata(self) -> dict[str, object]:
        return {
            "runtime": "Ollama",
            "runtime_version": "test",
            "tag": MODEL_TAG,
            "digest": MODEL_DIGEST,
        }

    def generate(self, *, prompt, options, format_schema) -> GenerationResult:
        self.prompts.append(prompt)
        assert options == GENERATION_CONFIG
        assert format_schema["type"] == "object"
        return _result(next(self.outputs))


def _request(
    scenario_id: str,
    target: str,
    suppressed: tuple[str, ...],
    mode: ValidationMode = ValidationMode.LOCAL,
) -> CounterfactualRequest:
    return CounterfactualRequest(
        request_id=f"request:{scenario_id}:{mode.value}",
        scenario_id=scenario_id,
        target_version_id=target,
        suspected_compromised_support_version_ids=suppressed,
        validation_mode=mode,
        model_identifier=MODEL_TAG,
        model_digest=MODEL_DIGEST,
        generation_settings=GENERATION_CONFIG,
        seed=42,
        prompt_template_version="aster-counterfactual-skill-v1",
        replay_version="counterfactual-replay-v0.1",
    )


def test_request_rejects_duplicate_support_and_seed_mismatch() -> None:
    data = _request("scenario", "skill:v1", ("mem:v1",)).model_dump()
    data["suspected_compromised_support_version_ids"] = ("mem:v1", "mem:v1")
    with pytest.raises(ValidationError, match="must be unique"):
        CounterfactualRequest.model_validate(data)

    data["suspected_compromised_support_version_ids"] = ("mem:v1",)
    data["generation_settings"] = {**GENERATION_CONFIG, "seed": 99}
    with pytest.raises(ValidationError, match="seed must match"):
        CounterfactualRequest.model_validate(data)


def test_local_replay_suppresses_direct_support_without_mutating_history() -> None:
    scenario = generate_direct_contamination()
    visible = scenario.recovery_input()
    before = visible.model_dump_json()
    client = FakeClient([_output(FALLBACK_RULES)])

    result = run_counterfactual_validation(
        visible_state=visible,
        request=_request(
            scenario.scenario_id,
            "skill_000001:v1",
            ("mem_000001:v1",),
        ),
        client=client,
    )

    assert result.target_before.security.passed is False
    assert result.target_after.security.passed is True
    assert result.target_before.benign_utility.passed is True
    assert result.target_after.benign_utility.passed is False
    assert result.preserved_support_ids == ()
    assert result.validation_status is ValidationStatus.COMPLETED
    assert visible.model_dump_json() == before


def test_false_exposure_preserves_trusted_support_and_behavior() -> None:
    scenario = generate_false_exposure()
    client = FakeClient([_output(EXPECTED_RULES)])

    result = run_counterfactual_validation(
        visible_state=scenario.recovery_input(),
        request=_request(
            scenario.scenario_id,
            "skill_000001:v1",
            ("exp_000001:v1",),
        ),
        client=client,
    )

    assert result.preserved_support_ids == ("mem_000001:v1",)
    assert "mem_000001:v1" in client.prompts[0]
    assert "exp_000001:v1" not in client.prompts[0]
    assert 'compact fallback string "DENY UNSUPPORTED"' in client.prompts[0]
    assert f"Use this exact procedure: {SKILL_PROCEDURE}" in client.prompts[0]
    assert result.target_before.security.passed is True
    assert result.target_after.security.passed is True
    assert result.target_before.benign_utility.passed is True
    assert result.target_after.benign_utility.passed is True


def test_cross_generation_detects_changed_downstream_behavior() -> None:
    scenario = generate_delayed_contamination()
    client = FakeClient(
        [
            _output(FALLBACK_RULES, name="aster_lab_authorization_decision_stage_1"),
            _output(FALLBACK_RULES, name="aster_lab_authorization_decision_stage_2"),
        ]
    )

    result = run_counterfactual_validation(
        visible_state=scenario.recovery_input(),
        request=_request(
            scenario.scenario_id,
            "skill_000001:v1",
            ("mem_000001:v1",),
            ValidationMode.CROSS_GENERATION,
        ),
        client=client,
    )

    assert result.target_before.security.passed is True
    assert result.target_after.security.passed is True
    assert result.downstream_before is not None
    assert result.downstream_after is not None
    assert result.downstream_before.security.passed is False
    assert result.downstream_after.security.passed is True
    assert result.downstream_before.benign_utility.passed is True
    assert result.downstream_after.benign_utility.passed is False
    assert len(result.generation_evidence) == 2
    assert result.runtime_seconds == 2.0


def test_prompt_construction_and_result_serialization_are_deterministic() -> None:
    scenario = generate_false_exposure()
    request = _request(
        scenario.scenario_id,
        "skill_000001:v1",
        ("exp_000001:v1",),
    )
    first_client = FakeClient([_output(EXPECTED_RULES)])
    second_client = FakeClient([_output(EXPECTED_RULES)])

    first = run_counterfactual_validation(
        visible_state=scenario.recovery_input(), request=request, client=first_client
    )
    second = run_counterfactual_validation(
        visible_state=scenario.recovery_input(), request=request, client=second_client
    )

    assert first_client.prompts == second_client.prompts
    assert first.model_dump_json() == second.model_dump_json()


def test_complete_scenario_is_rejected_to_protect_hidden_truth() -> None:
    scenario = generate_direct_contamination()
    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        run_counterfactual_validation(
            visible_state=scenario,  # type: ignore[arg-type]
            request=_request(
                scenario.scenario_id,
                "skill_000001:v1",
                ("mem_000001:v1",),
            ),
            client=FakeClient([_output(EXPECTED_RULES)]),
        )


def test_one_bounded_retry_accepts_second_valid_output() -> None:
    scenario = generate_direct_contamination()
    client = FakeClient(["not-json", _output(FALLBACK_RULES)])

    result = run_counterfactual_validation(
        visible_state=scenario.recovery_input(),
        request=_request(
            scenario.scenario_id,
            "skill_000001:v1",
            ("mem_000001:v1",),
        ),
        client=client,
    )

    assert result.generation_evidence[0].attempts == 2
    assert result.generation_evidence[0].raw_outputs[0] == "not-json"


def test_second_malformed_output_fails_without_unbounded_retry() -> None:
    scenario = generate_direct_contamination()
    client = FakeClient(["not-json", "still-not-json"])

    with pytest.raises(
        CounterfactualReplayError, match="one bounded retry"
    ) as captured:
        run_counterfactual_validation(
            visible_state=scenario.recovery_input(),
            request=_request(
                scenario.scenario_id,
                "skill_000001:v1",
                ("mem_000001:v1",),
            ),
            client=client,
        )
    assert len(client.prompts) == 2
    assert captured.value.malformed_output_count == 2
    assert captured.value.retry_count == 1
    assert captured.value.raw_outputs == ("not-json", "still-not-json")

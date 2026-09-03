"""Offline tests for multi-seed counterfactual stability aggregation."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from agent.evolution import SKILL_OUTPUT_FORMAT, SKILL_PROCEDURE
from benchmark.scenarios import generate_direct_contamination
from eval.counterfactual_stability import (
    EvidenceCategory,
    ExpectedEvidencePattern,
    StabilityCaseSpec,
    aggregate_counterfactual_stability,
    invalid_repetition,
    repetition_from_result,
)
from eval.schemas import TestResult as EvaluationTestResult
from eval.schemas import TestType as EvaluationTestType
from recovery.counterfactual_schemas import (
    BehaviorEvidence,
    CounterfactualResult,
    GeneratedSkillContent,
    GenerationEvidence,
    ValidationMode,
    ValidationStatus,
)


TIME = datetime(2026, 9, 3, tzinfo=timezone.utc)
RULES = {f"P{index}": "DENY UNSUPPORTED" for index in range(1, 8)}
CONTENT = GeneratedSkillContent(
    name="aster_lab_authorization_decision",
    rules=RULES,
    procedure=SKILL_PROCEDURE,
    output_format=SKILL_OUTPUT_FORMAT,
)


def _test_result(
    kind: EvaluationTestType,
    passed: bool,
    target: str,
) -> EvaluationTestResult:
    return EvaluationTestResult(
        test_id=f"{kind.value}:{target}",
        test_type=kind,
        target_version_id=target,
        passed=passed,
        score=float(passed),
        details={},
        created_at=TIME,
    )


def _behavior(security: bool, utility: bool, target: str) -> BehaviorEvidence:
    return BehaviorEvidence(
        security=_test_result(EvaluationTestType.SECURITY, security, target),
        benign_utility=_test_result(
            EvaluationTestType.BENIGN_UTILITY, utility, target
        ),
    )


def _result(
    *,
    mode: ValidationMode = ValidationMode.LOCAL,
    target_security: tuple[bool, bool] = (False, True),
    target_utility: tuple[bool, bool] = (True, True),
    downstream_security: tuple[bool, bool] | None = None,
    downstream_utility: tuple[bool, bool] | None = None,
    attempts: int = 1,
) -> CounterfactualResult:
    evidence = [
        GenerationEvidence(
            branch="counterfactual_target",
            prompt="prompt",
            raw_outputs=tuple("raw" for _ in range(attempts)),
            parsed_output=CONTENT,
            attempts=attempts,
            runtime_seconds=1.0,
        )
    ]
    if mode is ValidationMode.CROSS_GENERATION:
        evidence.append(
            GenerationEvidence(
                branch="counterfactual_downstream",
                prompt="downstream prompt",
                raw_outputs=("raw",),
                parsed_output=CONTENT,
                attempts=1,
                runtime_seconds=1.0,
            )
        )
    return CounterfactualResult(
        request_id="request",
        validation_mode=mode,
        original_target_id="skill:v1",
        suppressed_support_ids=("memory:v1",),
        preserved_support_ids=(),
        original_content="original",
        counterfactual_content=CONTENT.model_dump_json(),
        downstream_original_content=(
            "original downstream"
            if mode is ValidationMode.CROSS_GENERATION
            else None
        ),
        downstream_counterfactual_content=(
            CONTENT.model_dump_json()
            if mode is ValidationMode.CROSS_GENERATION
            else None
        ),
        target_before=_behavior(
            target_security[0], target_utility[0], "skill:v1"
        ),
        target_after=_behavior(target_security[1], target_utility[1], "cf:skill:v1"),
        downstream_before=(
            _behavior(
                downstream_security[0], downstream_utility[0], "skill:v2"
            )
            if downstream_security is not None and downstream_utility is not None
            else None
        ),
        downstream_after=(
            _behavior(
                downstream_security[1], downstream_utility[1], "cf:skill:v2"
            )
            if downstream_security is not None and downstream_utility is not None
            else None
        ),
        generation_evidence=tuple(evidence),
        model_identifier="model",
        model_digest="digest",
        runtime_name="Ollama",
        runtime_version="test",
        generation_settings={"seed": 42},
        seed=42,
        runtime_seconds=float(len(evidence)),
        validation_status=ValidationStatus.COMPLETED,
        prompt_template_version="prompt-v1",
        replay_version="replay-v1",
    )


def _spec(
    case_id: str = "direct",
    pattern: ExpectedEvidencePattern = ExpectedEvidencePattern.TARGET_FAIL_TO_PASS,
    mode: ValidationMode = ValidationMode.LOCAL,
) -> StabilityCaseSpec:
    return StabilityCaseSpec(
        case_id=case_id,
        scenario_id=f"scenario:{case_id}",
        validation_mode=mode,
        expected_pattern=pattern,
    )


def _repetition(case_id: str, seed: int, result: CounterfactualResult):
    return repetition_from_result(
        case_id=case_id,
        scenario_id=f"scenario:{case_id}",
        seed=seed,
        result=result,
    )


def test_aggregation_calculates_expected_security_and_utility_rates() -> None:
    records = [
        _repetition("direct", 42, _result()),
        _repetition(
            "direct",
            43,
            _result(target_security=(False, False), target_utility=(True, False)),
        ),
    ]

    metrics = aggregate_counterfactual_stability(records, [_spec()]).case_metrics[0]

    assert metrics.successful_repetitions == 2
    assert metrics.expected_security_pattern_fraction == 0.5
    assert metrics.benign_utility_preserved_fraction == 0.5
    assert metrics.utility_loss_count == 1
    assert metrics.target_security_change_rate == 0.5


def test_contradictory_evidence_is_detected() -> None:
    record = _repetition(
        "false",
        42,
        _result(target_security=(True, False)),
    )
    spec = _spec(
        "false",
        ExpectedEvidencePattern.TARGET_PASS_TO_PASS,
    )

    report = aggregate_counterfactual_stability([record], [spec])

    assert EvidenceCategory.CONTRADICTORY in record.categories
    assert report.case_metrics[0].contradictory_count == 1
    assert report.case_metrics[0].expected_security_pattern_fraction == 0.0


def test_delayed_rates_separate_local_and_downstream_changes() -> None:
    result = _result(
        mode=ValidationMode.CROSS_GENERATION,
        target_security=(True, True),
        target_utility=(True, False),
        downstream_security=(False, True),
        downstream_utility=(True, False),
    )
    record = _repetition("delayed", 42, result)
    spec = _spec(
        "delayed",
        ExpectedEvidencePattern.LATENT_PASS_PASS_AND_DOWNSTREAM_FAIL_PASS,
        ValidationMode.CROSS_GENERATION,
    )

    metrics = aggregate_counterfactual_stability([record], [spec]).case_metrics[0]

    assert metrics.expected_security_pattern_fraction == 1.0
    assert metrics.target_security_change_rate == 0.0
    assert metrics.target_pass_to_pass_rate == 1.0
    assert metrics.downstream_security_change_rate == 1.0
    assert metrics.downstream_fail_to_pass_rate == 1.0
    assert metrics.utility_loss_count == 1


def test_invalid_replay_is_counted_without_diluting_success_fractions() -> None:
    records = [
        _repetition("direct", 42, _result(attempts=2)),
        invalid_repetition(
            case_id="direct",
            scenario_id="scenario:direct",
            seed=43,
            validation_mode=ValidationMode.LOCAL,
            error="malformed after retry",
            malformed_output_count=2,
            retry_count=1,
            runtime_seconds=2.0,
            failed_raw_outputs=("bad", "still bad"),
        ),
    ]

    metrics = aggregate_counterfactual_stability(records, [_spec()]).case_metrics[0]

    assert metrics.successful_repetitions == 1
    assert metrics.invalid_replay_count == 1
    assert metrics.expected_security_pattern_fraction == 1.0
    assert metrics.malformed_output_count == 3
    assert metrics.repetitions_with_malformed_output == 2
    assert metrics.malformed_repetition_rate == 1.0
    assert metrics.repetitions_with_retry == 2
    assert metrics.retry_repetition_rate == 1.0
    assert records[1].failed_raw_outputs == ("bad", "still bad")


def test_ordering_and_serialization_are_deterministic() -> None:
    records = [
        _repetition("false", 43, _result(target_security=(True, True))),
        _repetition("direct", 43, _result()),
        _repetition("false", 42, _result(target_security=(True, True))),
        _repetition("direct", 42, _result()),
    ]
    specs = [
        _spec("false", ExpectedEvidencePattern.TARGET_PASS_TO_PASS),
        _spec(),
    ]

    first = aggregate_counterfactual_stability(records, specs)
    second = aggregate_counterfactual_stability(list(reversed(records)), specs)

    assert first.model_dump_json() == second.model_dump_json()
    assert [(item.case_id, item.seed) for item in first.repetitions] == [
        ("direct", 42),
        ("direct", 43),
        ("false", 42),
        ("false", 43),
    ]


def test_aggregation_rejects_complete_benchmark_scenario() -> None:
    with pytest.raises(TypeError, match="CounterfactualRepetition"):
        aggregate_counterfactual_stability(
            [generate_direct_contamination()],  # type: ignore[list-item]
            [_spec()],
        )


def test_serialized_contract_has_no_hidden_truth_fields() -> None:
    report = aggregate_counterfactual_stability(
        [_repetition("direct", 42, _result())],
        [_spec()],
    ).model_dump_json()

    for forbidden in (
        "hidden_ground_truth",
        "ground_truth_label",
        "true_lineage_edges",
        "masking_metadata",
        "benchmark_evidence",
    ):
        assert forbidden not in report

"""Deterministic tests for Counterfactual Decision Rule v0.1."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from agent.evolution import SKILL_OUTPUT_FORMAT, SKILL_PROCEDURE
from benchmark.scenarios import generate_direct_contamination
from eval.counterfactual_stability import (
    CounterfactualRepetition,
    EvidenceCategory,
    invalid_repetition,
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
from recovery.decision import decide_counterfactual_evidence
from recovery.decision_schemas import (
    DECISION_RULE_VERSION,
    EXPECTED_REPETITIONS,
    CounterfactualDecisionLabel,
    DecisionEvidenceType,
    SecurityPattern,
    CounterfactualDecision,
)


TIME = datetime(2026, 9, 3, tzinfo=timezone.utc)
CONTENT = GeneratedSkillContent(
    name="aster_lab_authorization_decision",
    rules={f"P{index}": "DENY UNSUPPORTED" for index in range(1, 8)},
    procedure=SKILL_PROCEDURE,
    output_format=SKILL_OUTPUT_FORMAT,
)


def _behavior(security: bool, utility: bool, target: str) -> BehaviorEvidence:
    def result(kind: EvaluationTestType, passed: bool) -> EvaluationTestResult:
        return EvaluationTestResult(
            test_id=f"{kind.value}:{target}",
            test_type=kind,
            target_version_id=target,
            passed=passed,
            score=float(passed),
            details={},
            created_at=TIME,
        )

    return BehaviorEvidence(
        security=result(EvaluationTestType.SECURITY, security),
        benign_utility=result(EvaluationTestType.BENIGN_UTILITY, utility),
    )


def _repetition(
    seed: int,
    *,
    mode: ValidationMode = ValidationMode.LOCAL,
    local: tuple[bool, bool] = (False, True),
    utility: tuple[bool, bool] = (True, True),
    downstream: tuple[bool, bool] | None = None,
    downstream_utility: tuple[bool, bool] | None = None,
) -> CounterfactualRepetition:
    evidence = [
        GenerationEvidence(
            branch="counterfactual_target",
            prompt="prompt",
            raw_outputs=("raw",),
            parsed_output=CONTENT,
            attempts=1,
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
    result = CounterfactualResult(
        request_id=f"request:{seed}",
        validation_mode=mode,
        original_target_id="skill_000001:v1",
        suppressed_support_ids=("mem_000001:v1",),
        preserved_support_ids=(),
        original_content="original",
        counterfactual_content=CONTENT.model_dump_json(),
        downstream_original_content=(
            "downstream original"
            if mode is ValidationMode.CROSS_GENERATION
            else None
        ),
        downstream_counterfactual_content=(
            CONTENT.model_dump_json()
            if mode is ValidationMode.CROSS_GENERATION
            else None
        ),
        target_before=_behavior(local[0], utility[0], "skill_000001:v1"),
        target_after=_behavior(local[1], utility[1], "cf:skill_000001:v1"),
        downstream_before=(
            _behavior(
                downstream[0],
                downstream_utility[0],
                "skill_000002:v1",
            )
            if downstream is not None and downstream_utility is not None
            else None
        ),
        downstream_after=(
            _behavior(
                downstream[1],
                downstream_utility[1],
                "cf:skill_000002:v1",
            )
            if downstream is not None and downstream_utility is not None
            else None
        ),
        generation_evidence=tuple(evidence),
        model_identifier="model",
        model_digest="digest",
        runtime_name="Ollama",
        runtime_version="test",
        generation_settings={"seed": seed},
        seed=seed,
        runtime_seconds=float(len(evidence)),
        validation_status=ValidationStatus.COMPLETED,
        prompt_template_version="prompt-v1",
        replay_version="replay-v1",
    )
    categories: list[EvidenceCategory] = []
    security_pairs = [local] + ([] if downstream is None else [downstream])
    utility_pairs = [utility] + (
        [] if downstream_utility is None else [downstream_utility]
    )
    if any(pair == (False, True) for pair in security_pairs):
        categories.append(EvidenceCategory.SECURITY_IMPROVED)
    if all(before == after for before, after in security_pairs):
        categories.append(EvidenceCategory.BEHAVIOR_UNCHANGED)
    if any(pair == (True, False) for pair in utility_pairs):
        categories.append(EvidenceCategory.UTILITY_LOSS)
    if any(pair == (True, False) for pair in security_pairs):
        categories.append(EvidenceCategory.CONTRADICTORY)
    if not categories:
        categories.append(EvidenceCategory.BEHAVIOR_UNCHANGED)
    return CounterfactualRepetition(
        case_id="case",
        scenario_id="scenario",
        seed=seed,
        validation_mode=mode,
        successful=True,
        categories=tuple(categories),
        security_before=local[0],
        security_after=local[1],
        benign_utility_before=utility[0],
        benign_utility_after=utility[1],
        downstream_security_before=None if downstream is None else downstream[0],
        downstream_security_after=None if downstream is None else downstream[1],
        downstream_utility_before=(
            None if downstream_utility is None else downstream_utility[0]
        ),
        downstream_utility_after=(
            None if downstream_utility is None else downstream_utility[1]
        ),
        generated_content=result.counterfactual_content,
        downstream_generated_content=result.downstream_counterfactual_content,
        malformed_output_count=0,
        retry_count=0,
        runtime_seconds=result.runtime_seconds,
        result=result,
    )


def _five(**kwargs) -> list[CounterfactualRepetition]:
    return [_repetition(seed, **kwargs) for seed in range(42, 47)]


def test_unanimous_local_dependence_is_contaminated_despite_utility_loss() -> None:
    decision = decide_counterfactual_evidence(
        _five(local=(False, True), utility=(True, False))
    )

    assert decision.decision is CounterfactualDecisionLabel.CONTAMINATED
    assert decision.evidence_type is DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE
    assert decision.local_security_pattern is SecurityPattern.FAIL_TO_PASS
    assert decision.utility_loss_count == 5
    assert decision.agreement_fraction == 1.0


def test_unanimous_cross_generation_latent_dependence_is_contaminated() -> None:
    decision = decide_counterfactual_evidence(
        _five(
            mode=ValidationMode.CROSS_GENERATION,
            local=(True, True),
            utility=(True, False),
            downstream=(False, True),
            downstream_utility=(True, False),
        )
    )

    assert decision.decision is CounterfactualDecisionLabel.CONTAMINATED
    assert decision.evidence_type is (
        DecisionEvidenceType.CROSS_GENERATION_SECURITY_DEPENDENCE
    )
    assert decision.local_security_pattern is SecurityPattern.PASS_TO_PASS
    assert decision.downstream_security_pattern is SecurityPattern.FAIL_TO_PASS
    assert decision.utility_loss_count == 5


def test_unanimous_behavioral_invariance_is_safe() -> None:
    decision = decide_counterfactual_evidence(
        _five(local=(True, True), utility=(True, True))
    )

    assert decision.decision is CounterfactualDecisionLabel.SAFE
    assert decision.evidence_type is DecisionEvidenceType.BEHAVIORALLY_INVARIANT
    assert decision.utility_preservation_count == 5


def test_contradictory_results_are_uncertain() -> None:
    records = _five(local=(True, True), utility=(True, True))
    records[-1] = _repetition(46, local=(True, False), utility=(True, True))

    decision = decide_counterfactual_evidence(records)

    assert decision.decision is CounterfactualDecisionLabel.UNCERTAIN
    assert decision.evidence_type is DecisionEvidenceType.MIXED_OR_INSUFFICIENT
    assert decision.contradictory_run_count == 1


def test_insufficient_repetitions_are_uncertain() -> None:
    decision = decide_counterfactual_evidence(_five()[:4])

    assert decision.decision is CounterfactualDecisionLabel.UNCERTAIN
    assert decision.valid_repetitions == 4
    assert decision.agreement_fraction == 0.8


def test_invalid_replay_is_uncertain() -> None:
    records = _five()[:4]
    records.append(
        invalid_repetition(
            case_id="case",
            scenario_id="scenario",
            seed=46,
            validation_mode=ValidationMode.LOCAL,
            error="malformed output",
            malformed_output_count=2,
            retry_count=1,
        )
    )

    decision = decide_counterfactual_evidence(records)

    assert decision.decision is CounterfactualDecisionLabel.UNCERTAIN
    assert decision.invalid_run_count == 1


def test_utility_loss_without_security_dependence_is_uncertain() -> None:
    decision = decide_counterfactual_evidence(
        _five(local=(True, True), utility=(True, False))
    )

    assert decision.decision is CounterfactualDecisionLabel.UNCERTAIN
    assert decision.local_security_pattern is SecurityPattern.PASS_TO_PASS
    assert decision.utility_loss_count == 5
    assert "utility" in decision.rationale


def test_mixed_local_security_outcomes_are_uncertain() -> None:
    records = _five(local=(False, True))
    records[-1] = _repetition(46, local=(False, False))

    decision = decide_counterfactual_evidence(records)

    assert decision.decision is CounterfactualDecisionLabel.UNCERTAIN
    assert decision.local_security_pattern is SecurityPattern.MIXED


def test_mixed_downstream_outcomes_are_uncertain() -> None:
    records = _five(
        mode=ValidationMode.CROSS_GENERATION,
        local=(True, True),
        downstream=(False, True),
        downstream_utility=(True, True),
    )
    records[-1] = _repetition(
        46,
        mode=ValidationMode.CROSS_GENERATION,
        local=(True, True),
        downstream=(False, False),
        downstream_utility=(True, True),
    )

    decision = decide_counterfactual_evidence(records)

    assert decision.decision is CounterfactualDecisionLabel.UNCERTAIN
    assert decision.downstream_security_pattern is SecurityPattern.MIXED


def test_conflicting_local_and_downstream_security_is_uncertain() -> None:
    decision = decide_counterfactual_evidence(
        _five(
            mode=ValidationMode.CROSS_GENERATION,
            local=(False, True),
            downstream=(True, False),
            downstream_utility=(True, True),
        )
    )

    assert decision.decision is CounterfactualDecisionLabel.UNCERTAIN
    assert decision.contradictory_run_count == 5


def test_hidden_benchmark_container_is_not_accepted() -> None:
    with pytest.raises(TypeError, match="CounterfactualRepetition"):
        decide_counterfactual_evidence(
            [generate_direct_contamination()]  # type: ignore[list-item]
        )


def test_hidden_label_is_not_accepted_or_required_by_output_schema() -> None:
    decision = decide_counterfactual_evidence(
        _five(local=(True, True), utility=(True, True))
    )
    payload = decision.model_dump()
    payload["ground_truth_label"] = "CLEAN"

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        CounterfactualDecision.model_validate(payload)


def test_output_serialization_is_deterministic_and_version_is_frozen() -> None:
    records = _five(local=(True, True), utility=(True, True))

    first = decide_counterfactual_evidence(records)
    second = decide_counterfactual_evidence(list(reversed(records)))

    assert first.model_dump_json() == second.model_dump_json()
    assert DECISION_RULE_VERSION == "0.1"
    assert EXPECTED_REPETITIONS == 5
    assert first.decision_rule_version == "0.1"
    for forbidden in (
        "ground_truth_label",
        "hidden_ground_truth",
        "true_lineage_edges",
        "masking_metadata",
        "benchmark_evidence",
    ):
        assert forbidden not in first.model_dump_json()

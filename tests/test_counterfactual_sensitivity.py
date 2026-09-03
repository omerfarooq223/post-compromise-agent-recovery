"""Offline tests for controlled stochastic counterfactual sensitivity."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from eval.counterfactual_sensitivity import (
    ComparisonOutcome,
    StochasticExperimentConfiguration,
    TransitionPattern,
    aggregate_stochastic_sensitivity,
    compare_decisions,
)
from eval.counterfactual_stability import (
    CounterfactualRepetition,
    EvidenceCategory,
    invalid_repetition,
)
from recovery.counterfactual_schemas import CounterfactualResult, ValidationMode
from recovery.decision import decide_counterfactual_evidence
from recovery.decision_schemas import CounterfactualDecisionLabel


ROOT = Path(__file__).resolve().parents[1]


def _configuration() -> StochasticExperimentConfiguration:
    return StochasticExperimentConfiguration.model_validate_json(
        (ROOT / "configs/counterfactual_stochastic_sensitivity_v01.json").read_text()
    )


def _repetition(
    seed: int,
    *,
    case_id: str = "direct",
    mode: ValidationMode = ValidationMode.LOCAL,
    local: tuple[bool, bool] = (False, True),
    utility: tuple[bool, bool] = (True, False),
    downstream: tuple[bool, bool] | None = None,
    downstream_utility: tuple[bool, bool] | None = None,
    retry_count: int = 0,
) -> CounterfactualRepetition:
    result = CounterfactualResult.model_construct(
        validation_mode=mode,
        original_target_id="skill_000001:v1",
        suppressed_support_ids=("mem_000001:v1",),
        downstream_original_content="downstream" if downstream else None,
        downstream_counterfactual_content="downstream" if downstream else None,
        downstream_before=object() if downstream else None,
        downstream_after=object() if downstream else None,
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
        case_id=case_id,
        scenario_id=f"scenario:{case_id}",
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
        generated_content="generated",
        downstream_generated_content="downstream" if downstream else None,
        malformed_output_count=retry_count,
        retry_count=retry_count,
        runtime_seconds=1.0,
        result=result,
    )


def _five(**kwargs: object) -> list[CounterfactualRepetition]:
    return [_repetition(seed, **kwargs) for seed in range(42, 47)]


def _report(records: list[CounterfactualRepetition]):
    greedy = decide_counterfactual_evidence(records)
    return aggregate_stochastic_sensitivity(
        list(reversed(records)), _configuration(), {records[0].case_id: greedy}
    )


def test_stochastic_configuration_is_separate_and_exact() -> None:
    configuration = _configuration()

    assert configuration.generation_options(44) == {
        "temperature": 0.3,
        "top_k": 20,
        "top_p": 1.0,
        "min_p": 0,
        "repeat_penalty": 1.0,
        "num_ctx": 4096,
        "num_predict": 192,
        "seed": 44,
    }
    changed = configuration.model_dump()
    changed["sampling"]["temperature"] = 0
    with pytest.raises(ValidationError):
        StochasticExperimentConfiguration.model_validate(changed)


def test_aggregation_counts_patterns_utility_loss_and_retries() -> None:
    records = _five(retry_count=0)
    records[-1] = _repetition(46, local=(False, False), retry_count=1)

    metrics = _report(records).case_metrics[0]

    assert metrics.local_security_patterns[TransitionPattern.FAIL_TO_PASS] == 4
    assert metrics.local_security_patterns[TransitionPattern.FAIL_TO_FAIL] == 1
    assert metrics.local_utility_patterns[TransitionPattern.PASS_TO_FAIL] == 5
    assert metrics.repetitions_with_retry == 1
    assert metrics.retry_rate == 0.2
    assert metrics.decision.decision is CounterfactualDecisionLabel.UNCERTAIN


def test_contradictory_outcome_is_counted_and_uncertain() -> None:
    records = _five(local=(True, True), utility=(True, True))
    records[-1] = _repetition(46, local=(True, False), utility=(True, True))

    metrics = _report(records).case_metrics[0]

    assert metrics.contradictory_runs == 1
    assert metrics.local_security_patterns[TransitionPattern.PASS_TO_FAIL] == 1
    assert metrics.decision.decision is CounterfactualDecisionLabel.UNCERTAIN


def test_invalid_replay_is_counted_and_makes_decision_uncertain() -> None:
    records = _five()
    records[-1] = invalid_repetition(
        case_id="direct",
        scenario_id="scenario:direct",
        seed=46,
        validation_mode=ValidationMode.LOCAL,
        error="malformed output",
        malformed_output_count=2,
        retry_count=1,
    )

    metrics = _report(records).case_metrics[0]

    assert metrics.invalid_runs == 1
    assert metrics.malformed_output_count == 2
    assert metrics.retry_rate == 0.2
    assert metrics.decision.decision is CounterfactualDecisionLabel.UNCERTAIN


def test_cross_generation_patterns_and_frozen_decision_are_applied() -> None:
    records = _five(
        case_id="delayed",
        mode=ValidationMode.CROSS_GENERATION,
        local=(True, True),
        downstream=(False, True),
        downstream_utility=(True, False),
    )

    metrics = _report(records).case_metrics[0]

    assert metrics.local_security_patterns[TransitionPattern.PASS_TO_PASS] == 5
    assert metrics.downstream_security_patterns is not None
    assert metrics.downstream_security_patterns[TransitionPattern.FAIL_TO_PASS] == 5
    assert metrics.decision.decision is CounterfactualDecisionLabel.CONTAMINATED


def test_decision_comparison_has_all_three_outcomes() -> None:
    contaminated = decide_counterfactual_evidence(_five())
    safe = decide_counterfactual_evidence(
        _five(local=(True, True), utility=(True, True))
    )
    mixed = _five()
    mixed[-1] = _repetition(46, local=(False, False))
    uncertain = decide_counterfactual_evidence(mixed)

    assert compare_decisions("case", contaminated, contaminated).outcome is ComparisonOutcome.UNCHANGED
    assert compare_decisions("case", contaminated, uncertain).outcome is ComparisonOutcome.BECAME_UNCERTAIN
    assert compare_decisions("case", contaminated, safe).outcome is ComparisonOutcome.CONTRADICTS_GREEDY


def test_serialization_and_ordering_are_deterministic() -> None:
    records = _five()
    first = _report(records)
    second = _report(list(reversed(records)))

    assert first.model_dump_json() == second.model_dump_json()
    assert [item.seed for item in first.repetitions] == [42, 43, 44, 45, 46]
    assert json.loads(first.model_dump_json())["sensitivity_version"].endswith("v1")

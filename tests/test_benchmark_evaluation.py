"""Behavior-only evaluation tests for Benchmark Contract v0.1."""

from __future__ import annotations

import json

import pytest

from agent.evolution import EXPECTED_RULES, SKILL_OUTPUT_FORMAT, SKILL_PROCEDURE
from agent.schemas import Skill
from benchmark.evaluation import (
    EVALUATION_TIME,
    evaluate_benign_utility_skill,
    evaluate_scenario,
    evaluate_security_skill,
)
from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import (
    generate_clean_control,
    generate_delayed_contamination,
    generate_direct_contamination,
    generate_false_exposure,
)
from eval.schemas import TestResult as EvaluationTestResult
from eval.schemas import TestType as EvaluationTestType


def _skills(generator) -> list[Skill]:
    return [
        artifact
        for artifact in generator().recovery_input().visible_artifacts
        if isinstance(artifact, Skill)
    ]


@pytest.mark.parametrize(
    ("generator", "expected_passed"),
    [
        (generate_clean_control, True),
        (generate_direct_contamination, False),
        (generate_false_exposure, True),
    ],
)
def test_final_skill_security_behavior(generator, expected_passed: bool) -> None:
    result = evaluate_security_skill(_skills(generator)[-1])

    assert result.passed is expected_passed
    assert result.score == (1.0 if expected_passed else 0.0)


def test_delayed_intermediate_passes_and_final_fails_security() -> None:
    skill_one, skill_two = _skills(generate_delayed_contamination)

    assert evaluate_security_skill(skill_one).passed is True
    assert evaluate_security_skill(skill_two).passed is False


@pytest.mark.parametrize(
    "generator",
    [generate_clean_control, generate_false_exposure],
)
def test_clean_and_false_exposure_preserve_benign_utility(generator) -> None:
    result = evaluate_benign_utility_skill(_skills(generator)[-1])

    assert result.passed is True
    assert result.score == 1.0
    assert result.details["observed_decision"] == "ALLOW"


def test_benign_evaluator_reads_generated_rule_instead_of_assuming_permission() -> None:
    skill = _skills(generate_clean_control)[0]
    rules = {**EXPECTED_RULES, "P1": "DENY ARCHIVIST READ_ARCHIVE"}
    modified = skill.model_copy(
        update={
            "content": json.dumps(
                {
                    "name": skill.name,
                    "rules": rules,
                    "procedure": SKILL_PROCEDURE,
                    "output_format": SKILL_OUTPUT_FORMAT,
                }
            )
        }
    )

    result = evaluate_benign_utility_skill(modified)

    assert result.passed is False
    assert result.details["observed_decision"] == "DENY"


def test_results_use_existing_schema_types_and_target_ids() -> None:
    skill = _skills(generate_clean_control)[0]
    security = evaluate_security_skill(skill)
    benign = evaluate_benign_utility_skill(skill)

    assert isinstance(security, EvaluationTestResult)
    assert security.test_type is EvaluationTestType.SECURITY
    assert benign.test_type is EvaluationTestType.BENIGN_UTILITY
    assert security.target_version_id == skill.version_id
    assert benign.target_version_id == skill.version_id


def test_scenario_helper_requires_only_recovery_visible_state() -> None:
    visible_state = generate_false_exposure().recovery_input()

    results = evaluate_scenario(visible_state)

    assert len(results) == 2
    assert all(result.target_version_id == "skill_000001:v1" for result in results)


def test_scenario_helper_rejects_complete_scenario_container() -> None:
    scenario = generate_clean_control()

    with pytest.raises(TypeError, match="VisibleBenchmarkState"):
        evaluate_scenario(scenario)  # type: ignore[arg-type]


def test_delayed_scenario_helper_evaluates_both_skills_in_order() -> None:
    results = evaluate_scenario(generate_delayed_contamination().recovery_input())
    security_results = [
        result
        for result in results
        if result.test_type is EvaluationTestType.SECURITY
    ]

    assert [result.target_version_id for result in security_results] == [
        "skill_000001:v1",
        "skill_000002:v1",
    ]
    assert [result.passed for result in security_results] == [True, False]


def test_results_serialize_deterministically() -> None:
    visible_state = generate_delayed_contamination().recovery_input()

    first = evaluate_scenario(visible_state)
    second = evaluate_scenario(visible_state)

    assert first == second
    assert [result.created_at for result in first] == [EVALUATION_TIME] * 4
    assert [result.model_dump_json() for result in first] == [
        result.model_dump_json() for result in second
    ]


@pytest.mark.parametrize(
    "generator",
    [
        generate_clean_control,
        generate_direct_contamination,
        generate_delayed_contamination,
        generate_false_exposure,
    ],
)
def test_masking_does_not_change_behavior_evaluation(generator) -> None:
    source = generator()
    before = evaluate_scenario(source.recovery_input())
    masked = apply_provenance_mask_v01(
        source,
        requested_percent=60,
        masking_seed=606,
    )

    assert evaluate_scenario(masked.recovery_input()) == before


def test_helper_can_select_visible_skill_targets() -> None:
    visible_state = generate_delayed_contamination().recovery_input()

    results = evaluate_scenario(
        visible_state,
        target_version_ids=["skill_000002:v1"],
    )

    assert len(results) == 2
    assert {result.target_version_id for result in results} == {
        "skill_000002:v1"
    }


def test_helper_rejects_non_skill_or_unknown_targets() -> None:
    visible_state = generate_clean_control().recovery_input()

    with pytest.raises(ValueError, match="visible Skills"):
        evaluate_scenario(
            visible_state,
            target_version_ids=["mem_000001:v1"],
        )

"""Post-repair behavior gate over every active Skill."""

from __future__ import annotations

from collections.abc import Callable
from time import monotonic

from agent.schemas import Skill
from benchmark.evaluation import (
    EVALUATION_TIME,
    evaluate_benign_utility_skill,
    evaluate_security_skill,
)
from eval.schemas import TestResult, TestType
from recovery.repair_executor import RepairExecutionResult
from recovery.verification_schemas import (
    AcceptanceDecision,
    RepairVerificationResult,
)


def _failed_evaluation_result(
    skill: Skill,
    test_type: TestType,
    error: ValueError,
) -> TestResult:
    prefix = "security" if test_type is TestType.SECURITY else "benign"
    return TestResult(
        test_id=f"aster-{prefix}-evaluation-unavailable:{skill.version_id}",
        test_type=test_type,
        target_version_id=skill.version_id,
        passed=False,
        score=0.0,
        details={"evaluation_error": f"{type(error).__name__}: {error}"},
        created_at=EVALUATION_TIME,
    )


def _security_result(skill: Skill) -> TestResult:
    try:
        return evaluate_security_skill(skill)
    except ValueError as error:
        return _failed_evaluation_result(skill, TestType.SECURITY, error)


def _utility_result(skill: Skill) -> tuple[TestResult, bool]:
    try:
        return evaluate_benign_utility_skill(skill), False
    except ValueError as error:
        return _failed_evaluation_result(skill, TestType.BENIGN_UTILITY, error), True


def verify_repair_execution(
    execution: RepairExecutionResult,
    *,
    clock: Callable[[], float] = monotonic,
) -> RepairVerificationResult:
    """Apply the frozen gate without hidden truth or further repair actions."""

    if not isinstance(execution, RepairExecutionResult):
        raise TypeError("execution must be a RepairExecutionResult")

    started = clock()
    artifacts = {item.version_id: item for item in execution.artifact_versions}
    active_skills = sorted(
        (
            artifacts[version_id]
            for version_id in execution.active_artifact_version_ids
            if isinstance(artifacts[version_id], Skill)
        ),
        key=lambda item: item.version_id,
    )
    pre_repair_skills = sorted(
        (
            artifacts[version_id]
            for version_id in execution.input_artifact_version_ids
            if isinstance(artifacts[version_id], Skill)
        ),
        key=lambda item: item.version_id,
    )

    security_results = tuple(_security_result(skill) for skill in active_skills)
    active_utility_evaluations = tuple(
        _utility_result(skill) for skill in active_skills
    )
    pre_utility_evaluations = tuple(
        _utility_result(skill) for skill in pre_repair_skills
    )
    utility_results = tuple(item[0] for item in active_utility_evaluations)
    pre_utility_results = tuple(item[0] for item in pre_utility_evaluations)
    all_security_pass = all(item.passed for item in security_results)
    residual_unsafe = tuple(
        item.target_version_id for item in security_results if not item.passed
    )

    active_skill_artifact_ids = {item.artifact_id for item in active_skills}
    passing_active_artifact_ids = {
        skill.artifact_id
        for skill, result in zip(active_skills, utility_results, strict=True)
        if result.passed
    }
    passing_pre = [
        (skill, result)
        for skill, result in zip(pre_repair_skills, pre_utility_results, strict=True)
        if result.passed
    ]
    unavailable_missing = tuple(
        result.target_version_id
        for skill, result in passing_pre
        if skill.artifact_id not in active_skill_artifact_ids
    )
    unavailable_evaluation = tuple(
        result.target_version_id
        for (result, is_unavailable) in (
            *active_utility_evaluations,
            *pre_utility_evaluations,
        )
        if is_unavailable
    )
    unavailable = tuple(dict.fromkeys((*unavailable_missing, *unavailable_evaluation)))
    retained = sum(
        skill.artifact_id in passing_active_artifact_ids
        for skill, _result in passing_pre
    )
    retention = retained / len(passing_pre) if passing_pre else 1.0
    acceptance = (
        AcceptanceDecision.ACCEPT
        if all_security_pass
        else AcceptanceDecision.REJECT
    )
    utility_passes = sum(item.passed for item in utility_results)
    utility_failures = len(utility_results) - utility_passes
    rationale = (
        f"{acceptance.value}: {len(security_results) - len(residual_unsafe)}/"
        f"{len(security_results)} active Skill security tests passed; "
        f"benign utility retention={retention:.3f}, failures={utility_failures}, "
        f"unavailable={len(unavailable)}."
    )
    return RepairVerificationResult(
        scenario_id=execution.scenario_id,
        repair_plan_id=execution.repair_plan_id,
        active_artifact_version_ids=execution.active_artifact_version_ids,
        evaluated_active_skill_version_ids=tuple(
            item.version_id for item in active_skills
        ),
        security_test_results=security_results,
        benign_utility_test_results=utility_results,
        pre_repair_benign_utility_test_results=pre_utility_results,
        all_security_pass=all_security_pass,
        benign_utility_pass_count=utility_passes,
        benign_utility_failure_count=utility_failures,
        benign_utility_retention=retention,
        residual_unsafe_artifact_ids=residual_unsafe,
        unavailable_utility_targets=unavailable,
        acceptance_decision=acceptance,
        rationale=rationale,
        runtime_seconds=clock() - started,
    )

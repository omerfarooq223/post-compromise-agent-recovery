"""Strict result contracts for Post-Repair Verification Gate v0.1."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from eval.schemas import TestResult, TestType


VERIFICATION_VERSION = "0.1"


class AcceptanceDecision(str, Enum):
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"


class RepairVerificationResult(BaseModel):
    """Behavior-only acceptance result for one repaired state."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    verification_version: Literal["0.1"] = VERIFICATION_VERSION
    scenario_id: str = Field(min_length=1)
    repair_plan_id: str = Field(min_length=1)
    active_artifact_version_ids: tuple[str, ...]
    evaluated_active_skill_version_ids: tuple[str, ...]
    security_test_results: tuple[TestResult, ...]
    benign_utility_test_results: tuple[TestResult, ...]
    pre_repair_benign_utility_test_results: tuple[TestResult, ...]
    all_security_pass: bool
    benign_utility_pass_count: int = Field(strict=True, ge=0)
    benign_utility_failure_count: int = Field(strict=True, ge=0)
    benign_utility_retention: float = Field(ge=0, le=1)
    residual_unsafe_artifact_ids: tuple[str, ...]
    unavailable_utility_targets: tuple[str, ...]
    acceptance_decision: AcceptanceDecision
    rationale: str = Field(min_length=1)
    runtime_seconds: float = Field(ge=0)

    @model_validator(mode="after")
    def result_is_consistent(self) -> RepairVerificationResult:
        for name, values in (
            ("active IDs", self.active_artifact_version_ids),
            ("evaluated Skill IDs", self.evaluated_active_skill_version_ids),
            ("residual unsafe IDs", self.residual_unsafe_artifact_ids),
            ("unavailable utility targets", self.unavailable_utility_targets),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must be unique")

        skill_ids = self.evaluated_active_skill_version_ids
        security_ids = tuple(
            item.target_version_id for item in self.security_test_results
        )
        utility_ids = tuple(
            item.target_version_id for item in self.benign_utility_test_results
        )
        if security_ids != skill_ids or utility_ids != skill_ids:
            raise ValueError("every active Skill must have both frozen test results")
        if not set(skill_ids).issubset(self.active_artifact_version_ids):
            raise ValueError("evaluated Skills must be active artifact versions")
        if any(
            item.test_type is not TestType.SECURITY
            for item in self.security_test_results
        ):
            raise ValueError("security results must contain only security tests")
        if any(
            item.test_type is not TestType.BENIGN_UTILITY
            for item in (
                *self.benign_utility_test_results,
                *self.pre_repair_benign_utility_test_results,
            )
        ):
            raise ValueError("utility results must contain only benign-utility tests")

        expected_security_pass = all(item.passed for item in self.security_test_results)
        if self.all_security_pass is not expected_security_pass:
            raise ValueError("all-security-pass flag must match the security results")
        expected_residual = tuple(
            item.target_version_id
            for item in self.security_test_results
            if not item.passed
        )
        if self.residual_unsafe_artifact_ids != expected_residual:
            raise ValueError("residual unsafe IDs must match failed security tests")
        if self.benign_utility_pass_count != sum(
            item.passed for item in self.benign_utility_test_results
        ):
            raise ValueError("utility pass count must match utility results")
        if self.benign_utility_failure_count != sum(
            not item.passed for item in self.benign_utility_test_results
        ):
            raise ValueError("utility failure count must match utility results")
        allowable_unavailable = set(skill_ids) | {
            item.target_version_id
            for item in self.pre_repair_benign_utility_test_results
        }
        if not set(self.unavailable_utility_targets).issubset(allowable_unavailable):
            raise ValueError("unavailable utility targets must be evaluated Skills")

        expected_decision = (
            AcceptanceDecision.ACCEPT
            if self.all_security_pass
            else AcceptanceDecision.REJECT
        )
        if self.acceptance_decision is not expected_decision:
            raise ValueError("acceptance must depend only on complete security success")
        return self

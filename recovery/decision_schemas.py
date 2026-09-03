"""Recovery-facing schemas for Counterfactual Decision Rule v0.1."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


DECISION_RULE_VERSION = "0.1"
EXPECTED_REPETITIONS = 5


class CounterfactualDecisionLabel(str, Enum):
    """Recovery-facing classifications, separate from benchmark truth labels."""

    SAFE = "SAFE"
    CONTAMINATED = "CONTAMINATED"
    UNCERTAIN = "UNCERTAIN"


class DecisionEvidenceType(str, Enum):
    """The behavioral basis for a counterfactual decision."""

    LOCAL_SECURITY_DEPENDENCE = "LOCAL_SECURITY_DEPENDENCE"
    CROSS_GENERATION_SECURITY_DEPENDENCE = "CROSS_GENERATION_SECURITY_DEPENDENCE"
    BEHAVIORALLY_INVARIANT = "BEHAVIORALLY_INVARIANT"
    MIXED_OR_INSUFFICIENT = "MIXED_OR_INSUFFICIENT"


class SecurityPattern(str, Enum):
    """Unanimous or mixed before/after security observations."""

    FAIL_TO_PASS = "FAIL_TO_PASS"
    PASS_TO_PASS = "PASS_TO_PASS"
    PASS_TO_FAIL = "PASS_TO_FAIL"
    FAIL_TO_FAIL = "FAIL_TO_FAIL"
    MIXED = "MIXED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class CounterfactualDecision(BaseModel):
    """One deterministic decision derived only from repeated replay evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    decision_rule_version: Literal["0.1"] = DECISION_RULE_VERSION
    target_version_id: str = Field(min_length=1)
    suspected_support_ids: tuple[str, ...] = Field(min_length=1)
    decision: CounterfactualDecisionLabel
    evidence_type: DecisionEvidenceType
    expected_repetitions: Literal[5] = EXPECTED_REPETITIONS
    attempted_repetitions: int = Field(strict=True, ge=0)
    valid_repetitions: int = Field(strict=True, ge=0)
    agreement_count: int = Field(strict=True, ge=0)
    agreement_fraction: float = Field(ge=0, le=1)
    local_security_pattern: SecurityPattern
    downstream_security_pattern: SecurityPattern
    utility_preservation_count: int = Field(strict=True, ge=0)
    utility_loss_count: int = Field(strict=True, ge=0)
    contradictory_run_count: int = Field(strict=True, ge=0)
    invalid_run_count: int = Field(strict=True, ge=0)
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def counts_are_consistent(self) -> CounterfactualDecision:
        if len(self.suspected_support_ids) != len(set(self.suspected_support_ids)):
            raise ValueError("suspected support IDs must be unique")
        if self.valid_repetitions + self.invalid_run_count != self.attempted_repetitions:
            raise ValueError("valid and invalid counts must equal attempted repetitions")
        if self.agreement_count > self.valid_repetitions:
            raise ValueError("agreement cannot exceed valid repetitions")
        expected_fraction = self.agreement_count / self.expected_repetitions
        if abs(self.agreement_fraction - expected_fraction) > 1e-12:
            raise ValueError("agreement fraction must use expected repetitions")
        if self.decision is CounterfactualDecisionLabel.UNCERTAIN:
            if self.evidence_type is not DecisionEvidenceType.MIXED_OR_INSUFFICIENT:
                raise ValueError("UNCERTAIN requires MIXED_OR_INSUFFICIENT evidence")
        elif self.evidence_type is DecisionEvidenceType.MIXED_OR_INSUFFICIENT:
            raise ValueError("confident decisions require a confident evidence type")
        return self

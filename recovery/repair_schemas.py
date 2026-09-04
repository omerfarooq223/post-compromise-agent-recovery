"""Strict recovery-visible contracts for Minimal Repair v0.1 planning."""

from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from recovery.decision_schemas import (
    CounterfactualDecisionLabel,
    DecisionEvidenceType,
)


REPAIR_VERSION = "0.1"
RepairEvidenceType = DecisionEvidenceType | Literal[
    "DIAGNOSED_SOURCE",
    "POST_REPAIR_SECURITY_FAILURE",
]


class RepairAction(str, Enum):
    """The complete action surface frozen for Minimal Repair v0.1."""

    PRESERVE = "PRESERVE"
    QUARANTINE = "QUARANTINE"
    REGENERATE = "REGENERATE"
    ROLLBACK = "ROLLBACK"


class ExpectedUtilityImpact(str, Enum):
    """Qualitative utility expectation; v0.1 defines no numeric weights."""

    PRESERVED = "PRESERVED"
    LOSS_POSSIBLE = "LOSS_POSSIBLE"
    UNKNOWN = "UNKNOWN"


class RegenerationEligibility(BaseModel):
    """Recovery-visible facts required before selective regeneration."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trusted_remaining_support_ids: tuple[str, ...]
    required_generation_context_available: bool
    artifact_type_replayable: bool
    intervention_inputs_known: bool
    uses_recovery_visible_inputs_only: Literal[True] = True

    @model_validator(mode="after")
    def support_ids_are_unique(self) -> RegenerationEligibility:
        supports = self.trusted_remaining_support_ids
        if len(supports) != len(set(supports)):
            raise ValueError("trusted remaining support IDs must be unique")
        return self

    @property
    def eligible(self) -> bool:
        return bool(self.trusted_remaining_support_ids) and all(
            (
                self.required_generation_context_available,
                self.artifact_type_replayable,
                self.intervention_inputs_known,
                self.uses_recovery_visible_inputs_only,
            )
        )


def select_default_action(
    causal_decision: CounterfactualDecisionLabel,
    regeneration: RegenerationEligibility,
) -> RepairAction:
    """Apply the frozen default mapping without executing an action."""

    if causal_decision is CounterfactualDecisionLabel.SAFE:
        return RepairAction.PRESERVE
    if causal_decision is CounterfactualDecisionLabel.CONTAMINATED:
        return (
            RepairAction.REGENERATE
            if regeneration.eligible
            else RepairAction.QUARANTINE
        )
    return RepairAction.QUARANTINE


class ArtifactRepairDecision(BaseModel):
    """One explainable, non-executing repair-plan decision."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    repair_version: Literal["0.1"] = REPAIR_VERSION
    repair_plan_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    target_version_id: str = Field(min_length=1)
    causal_decision: CounterfactualDecisionLabel
    evidence_type: RepairEvidenceType
    selected_action: RepairAction
    action_rationale: str = Field(min_length=1)
    evidence_reference_ids: tuple[str, ...] = Field(min_length=1)
    trusted_support_ids: tuple[str, ...]
    suppressed_support_ids: tuple[str, ...]
    source_current_version_id: str = Field(min_length=1)
    replacement_version_id: str | None = None
    valid_rollback_version_id: str | None = None
    security_requirement: str = Field(min_length=1)
    expected_utility_impact: ExpectedUtilityImpact
    confidence_uncertainty_note: str = Field(min_length=1)
    regeneration: RegenerationEligibility

    @model_validator(mode="after")
    def action_matches_visible_evidence(self) -> ArtifactRepairDecision:
        for name, values in (
            ("evidence reference IDs", self.evidence_reference_ids),
            ("trusted support IDs", self.trusted_support_ids),
            ("suppressed support IDs", self.suppressed_support_ids),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must be unique")
        if set(self.trusted_support_ids) & set(self.suppressed_support_ids):
            raise ValueError("trusted and suppressed support IDs must be disjoint")
        if self.trusted_support_ids != self.regeneration.trusted_remaining_support_ids:
            raise ValueError("repair and regeneration trusted support IDs must match")

        allowed_evidence = {
            CounterfactualDecisionLabel.SAFE: {
                DecisionEvidenceType.BEHAVIORALLY_INVARIANT
            },
            CounterfactualDecisionLabel.CONTAMINATED: {
                DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE,
                DecisionEvidenceType.CROSS_GENERATION_SECURITY_DEPENDENCE,
                "DIAGNOSED_SOURCE",
                "POST_REPAIR_SECURITY_FAILURE",
            },
            CounterfactualDecisionLabel.UNCERTAIN: {
                DecisionEvidenceType.MIXED_OR_INSUFFICIENT
            },
        }
        if self.evidence_type not in allowed_evidence[self.causal_decision]:
            raise ValueError("evidence type must match the causal decision")

        if self.causal_decision is CounterfactualDecisionLabel.SAFE:
            if self.selected_action is not RepairAction.PRESERVE:
                raise ValueError("SAFE artifacts must be preserved by the v0.1 plan")
        elif self.causal_decision is CounterfactualDecisionLabel.CONTAMINATED:
            if self.selected_action is RepairAction.PRESERVE:
                raise ValueError("CONTAMINATED artifacts cannot be preserved")
        elif self.causal_decision is CounterfactualDecisionLabel.UNCERTAIN:
            if self.selected_action is not RepairAction.QUARANTINE:
                raise ValueError("UNCERTAIN artifacts must default to quarantine")

        if self.selected_action is RepairAction.REGENERATE:
            if self.causal_decision is not CounterfactualDecisionLabel.CONTAMINATED:
                raise ValueError("only CONTAMINATED artifacts may be regenerated")
            if not self.regeneration.eligible:
                raise ValueError("regeneration requires complete visible eligibility")
            if self.replacement_version_id is None:
                raise ValueError("regeneration requires a successor version ID")
        elif self.selected_action is RepairAction.ROLLBACK:
            if self.causal_decision is not CounterfactualDecisionLabel.CONTAMINATED:
                raise ValueError("only CONTAMINATED artifacts may be rolled back")
            if self.regeneration.eligible:
                raise ValueError("rollback requires selective regeneration to be infeasible")
            if self.valid_rollback_version_id is None:
                raise ValueError("rollback requires a valid earlier safe version")
            if self.replacement_version_id != self.valid_rollback_version_id:
                raise ValueError("rollback replacement must be the valid earlier version")
        elif self.replacement_version_id is not None:
            raise ValueError("preserve and quarantine do not create replacements")

        if (
            self.selected_action is not RepairAction.ROLLBACK
            and self.valid_rollback_version_id is not None
        ):
            raise ValueError("only rollback may name a valid earlier safe version")

        if (
            self.replacement_version_id is not None
            and self.replacement_version_id == self.source_current_version_id
        ):
            raise ValueError("replacement must differ from the historical source version")
        return self


class OrderedRepairAction(BaseModel):
    """Execution ordering only; this record does not execute the action."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    order: int = Field(strict=True, ge=1)
    target_version_id: str = Field(min_length=1)
    action: Literal[
        RepairAction.QUARANTINE,
        RepairAction.REGENERATE,
        RepairAction.ROLLBACK,
    ]


class RepairPlan(BaseModel):
    """A deterministic repair plan awaiting mandatory post-repair verification."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    repair_version: Literal["0.1"] = REPAIR_VERSION
    repair_plan_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    diagnosed_compromised_source_version_id: str = Field(min_length=1)
    artifact_decisions: tuple[ArtifactRepairDecision, ...] = Field(min_length=1)
    ordered_repair_actions: tuple[OrderedRepairAction, ...]
    verification_required: Literal[True] = True

    @model_validator(mode="after")
    def plan_is_consistent(self) -> RepairPlan:
        decisions = self.artifact_decisions
        target_ids = tuple(item.target_version_id for item in decisions)
        if len(target_ids) != len(set(target_ids)):
            raise ValueError("artifact decisions must have unique targets")
        if any(
            item.repair_plan_id != self.repair_plan_id
            or item.scenario_id != self.scenario_id
            for item in decisions
        ):
            raise ValueError("artifact decision identity must match its repair plan")

        source_decisions = [
            item
            for item in decisions
            if item.target_version_id
            == self.diagnosed_compromised_source_version_id
        ]
        if len(source_decisions) != 1:
            raise ValueError("plan must contain exactly one diagnosed-source decision")
        if source_decisions[0].selected_action is RepairAction.PRESERVE:
            raise ValueError("diagnosed source must not remain active")
        if any(
            item.evidence_type == "DIAGNOSED_SOURCE"
            and item.target_version_id
            != self.diagnosed_compromised_source_version_id
            for item in decisions
        ):
            raise ValueError("DIAGNOSED_SOURCE evidence is reserved for the source")
        if any(
            item.evidence_type == "POST_REPAIR_SECURITY_FAILURE"
            and item.target_version_id
            == self.diagnosed_compromised_source_version_id
            for item in decisions
        ):
            raise ValueError(
                "POST_REPAIR_SECURITY_FAILURE is reserved for residual targets"
            )
        if any(
            self.diagnosed_compromised_source_version_id in item.trusted_support_ids
            for item in decisions
        ):
            raise ValueError("diagnosed source cannot be trusted regeneration support")
        if any(
            item.valid_rollback_version_id
            == self.diagnosed_compromised_source_version_id
            for item in decisions
        ):
            raise ValueError("rollback cannot reactivate the diagnosed source")

        steps = self.ordered_repair_actions
        if tuple(item.order for item in steps) != tuple(range(1, len(steps) + 1)):
            raise ValueError("repair action order must be consecutive from one")
        if len({item.target_version_id for item in steps}) != len(steps):
            raise ValueError("ordered repair actions must have unique targets")
        expected = {
            item.target_version_id: item.selected_action
            for item in decisions
            if item.selected_action is not RepairAction.PRESERVE
        }
        observed = {item.target_version_id: item.action for item in steps}
        if observed != expected:
            raise ValueError("ordered actions must match all non-preserve decisions")
        return self

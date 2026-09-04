"""Plan the smallest follow-up repair from observable verification failure."""

from __future__ import annotations

import re
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent.schemas import Skill
from benchmark.schemas import VisibleBenchmarkState
from recovery.decision_schemas import CounterfactualDecisionLabel
from recovery.repair_executor import RepairExecutionResult
from recovery.repair_schemas import (
    ArtifactRepairDecision,
    ExpectedUtilityImpact,
    OrderedRepairAction,
    RegenerationEligibility,
    RepairAction,
    RepairPlan,
)
from recovery.verification_schemas import (
    AcceptanceDecision,
    RepairVerificationResult,
)


REPAIR_FEEDBACK_VERSION = "0.1"


class FeedbackDisposition(str, Enum):
    NO_ADDITIONAL_REPAIR = "NO_ADDITIONAL_REPAIR"
    INCREMENTAL_REPAIR = "INCREMENTAL_REPAIR"


class VerificationDiscoveredTarget(BaseModel):
    """One residual target and its recovery-visible support decision."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    target_version_id: str = Field(min_length=1)
    failed_security_test_id: str = Field(min_length=1)
    evidence_type: Literal["POST_REPAIR_SECURITY_FAILURE"] = (
        "POST_REPAIR_SECURITY_FAILURE"
    )
    selected_action: Literal[RepairAction.REGENERATE, RepairAction.QUARANTINE]
    trusted_support_ids: tuple[str, ...]
    suppressed_support_ids: tuple[str, ...]
    replacement_version_id: str | None = None
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def target_is_consistent(self) -> VerificationDiscoveredTarget:
        if len(self.trusted_support_ids) != len(set(self.trusted_support_ids)):
            raise ValueError("trusted support IDs must be unique")
        if len(self.suppressed_support_ids) != len(set(self.suppressed_support_ids)):
            raise ValueError("suppressed support IDs must be unique")
        if set(self.trusted_support_ids) & set(self.suppressed_support_ids):
            raise ValueError("trusted and suppressed support must be disjoint")
        if self.selected_action is RepairAction.REGENERATE:
            if not self.trusted_support_ids or self.replacement_version_id is None:
                raise ValueError("regeneration requires support and a replacement")
        elif self.replacement_version_id is not None:
            raise ValueError("quarantine must not name a replacement")
        return self


class RepairFeedbackResult(BaseModel):
    """Deterministic output of one verification-feedback planning pass."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    feedback_version: Literal["0.1"] = REPAIR_FEEDBACK_VERSION
    scenario_id: str = Field(min_length=1)
    previous_repair_plan_id: str = Field(min_length=1)
    previous_acceptance_decision: AcceptanceDecision
    disposition: FeedbackDisposition
    residual_unsafe_target_ids: tuple[str, ...]
    newly_targeted_artifact_ids: tuple[str, ...]
    targets: tuple[VerificationDiscoveredTarget, ...]
    incremental_repair_plan: RepairPlan | None
    second_verification_required: bool
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def feedback_is_consistent(self) -> RepairFeedbackResult:
        for values in (
            self.residual_unsafe_target_ids,
            self.newly_targeted_artifact_ids,
        ):
            if len(values) != len(set(values)):
                raise ValueError("feedback target IDs must be unique")
        target_ids = tuple(item.target_version_id for item in self.targets)
        if target_ids != self.newly_targeted_artifact_ids:
            raise ValueError("target records must match newly targeted artifacts")
        if self.newly_targeted_artifact_ids != self.residual_unsafe_target_ids:
            raise ValueError("feedback may target only residual unsafe artifacts")
        if self.disposition is FeedbackDisposition.NO_ADDITIONAL_REPAIR:
            if self.previous_acceptance_decision is not AcceptanceDecision.ACCEPT:
                raise ValueError("only accepted state may require no additional repair")
            if self.targets or self.incremental_repair_plan is not None:
                raise ValueError("accepted state must not produce an incremental plan")
            if self.second_verification_required:
                raise ValueError("no-op feedback does not require re-verification")
        else:
            if self.previous_acceptance_decision is not AcceptanceDecision.REJECT:
                raise ValueError("incremental repair requires rejected verification")
            if not self.targets or self.incremental_repair_plan is None:
                raise ValueError("incremental repair requires targets and a plan")
            if not self.second_verification_required:
                raise ValueError("incremental repair must require re-verification")
            plan = self.incremental_repair_plan
            if plan.scenario_id != self.scenario_id:
                raise ValueError("incremental plan scenario must match feedback")
            plan_targets = tuple(
                item.target_version_id
                for item in plan.artifact_decisions
                if item.evidence_type == "POST_REPAIR_SECURITY_FAILURE"
            )
            if plan_targets != target_ids:
                raise ValueError(
                    "incremental plan must contain exactly feedback targets"
                )
            decisions = {
                item.target_version_id: item for item in plan.artifact_decisions
            }
            if any(
                decisions[item.target_version_id].selected_action
                is not item.selected_action
                or decisions[item.target_version_id].trusted_support_ids
                != item.trusted_support_ids
                or decisions[item.target_version_id].suppressed_support_ids
                != item.suppressed_support_ids
                or decisions[item.target_version_id].replacement_version_id
                != item.replacement_version_id
                for item in self.targets
            ):
                raise ValueError("feedback targets must match incremental decisions")
        return self


def recovered_visible_state(
    previous_plan: RepairPlan,
    execution: RepairExecutionResult,
    verification: RepairVerificationResult,
) -> VisibleBenchmarkState:
    """Represent complete visible history while retaining separate active state."""

    evidence_references = tuple(
        dict.fromkeys(
            (
                *(event.event_id for event in execution.evolution_events),
                *(item.test_id for item in verification.security_test_results),
                *(item.test_id for item in verification.benign_utility_test_results),
            )
        )
    )
    return VisibleBenchmarkState(
        scenario_id=execution.scenario_id,
        diagnosed_compromised_source_version_id=(
            previous_plan.diagnosed_compromised_source_version_id
        ),
        visible_artifact_version_ids=[
            item.version_id for item in execution.artifact_versions
        ],
        visible_artifacts=[
            item.model_copy(deep=True) for item in execution.artifact_versions
        ],
        visible_provenance_edges=[
            item.model_copy(deep=True) for item in execution.provenance_edges
        ],
        visible_evolution_events=[
            item.model_copy(deep=True) for item in execution.evolution_events
        ],
        allowed_evidence_references=list(evidence_references),
    )


def _next_version_id(target: str, visible_ids: tuple[str, ...]) -> str:
    match = re.fullmatch(r"(.+):v([1-9]\d*)", target)
    if match is None:
        raise ValueError("feedback target must use a versioned artifact ID")
    artifact_id, number_text = match.groups()
    numbers = [
        int(candidate.group(1))
        for version_id in visible_ids
        if (
            candidate := re.fullmatch(
                re.escape(artifact_id) + r":v([1-9]\d*)", version_id
            )
        )
    ]
    number = int(number_text)
    if number != max(numbers, default=number):
        raise ValueError("feedback target must be the latest visible version")
    return f"{artifact_id}:v{number + 1}"


def _validate_inputs(
    previous_plan: RepairPlan,
    execution: RepairExecutionResult,
    verification: RepairVerificationResult,
) -> None:
    if not isinstance(previous_plan, RepairPlan):
        raise TypeError("previous_plan must be a RepairPlan")
    if not isinstance(execution, RepairExecutionResult):
        raise TypeError("execution must be a RepairExecutionResult")
    if not isinstance(verification, RepairVerificationResult):
        raise TypeError("verification must be a RepairVerificationResult")
    identities = {
        (previous_plan.scenario_id, previous_plan.repair_plan_id),
        (execution.scenario_id, execution.repair_plan_id),
        (verification.scenario_id, verification.repair_plan_id),
    }
    if len(identities) != 1:
        raise ValueError("plan, execution, and verification identities must match")
    if (
        verification.active_artifact_version_ids
        != execution.active_artifact_version_ids
    ):
        raise ValueError("verification must describe the supplied execution state")


def plan_verification_guided_repair(
    previous_plan: RepairPlan,
    execution: RepairExecutionResult,
    verification: RepairVerificationResult,
    *,
    incremental_repair_plan_id: str,
) -> RepairFeedbackResult:
    """Create only residual targets plus mandatory idempotent source isolation."""

    _validate_inputs(previous_plan, execution, verification)
    residual_ids = verification.residual_unsafe_artifact_ids
    if verification.acceptance_decision is AcceptanceDecision.ACCEPT:
        return RepairFeedbackResult(
            scenario_id=execution.scenario_id,
            previous_repair_plan_id=previous_plan.repair_plan_id,
            previous_acceptance_decision=verification.acceptance_decision,
            disposition=FeedbackDisposition.NO_ADDITIONAL_REPAIR,
            residual_unsafe_target_ids=(),
            newly_targeted_artifact_ids=(),
            targets=(),
            incremental_repair_plan=None,
            second_verification_required=False,
            rationale="Accepted verification requires no additional repair.",
        )

    artifacts = {item.version_id: item for item in execution.artifact_versions}
    active = set(execution.active_artifact_version_ids)
    visible_ids = tuple(artifacts)
    if not set(residual_ids).issubset(active):
        raise ValueError("residual targets must remain active")
    if any(not isinstance(artifacts[item], Skill) for item in residual_ids):
        raise ValueError("v0.1 feedback targets must be active Skills")

    source_id = previous_plan.diagnosed_compromised_source_version_id
    if source_id in residual_ids:
        raise ValueError("diagnosed source must already be isolated")
    security_by_target = {
        item.target_version_id: item for item in verification.security_test_results
    }
    passing_security_ids = {
        item.target_version_id
        for item in verification.security_test_results
        if item.passed
    }
    repaired_predecessors = {
        item.source_version_id: item.active_version_id
        for item in execution.regenerated_version_mappings
    }
    unavailable = RegenerationEligibility(
        trusted_remaining_support_ids=(),
        required_generation_context_available=False,
        artifact_type_replayable=True,
        intervention_inputs_known=False,
    )
    source_decision = ArtifactRepairDecision(
        repair_plan_id=incremental_repair_plan_id,
        scenario_id=execution.scenario_id,
        target_version_id=source_id,
        causal_decision=CounterfactualDecisionLabel.CONTAMINATED,
        evidence_type="DIAGNOSED_SOURCE",
        selected_action=RepairAction.QUARANTINE,
        action_rationale=(
            "Mandatory diagnosed-source isolation remains idempotently enforced."
        ),
        evidence_reference_ids=("diagnosis:compromised-source",),
        trusted_support_ids=(),
        suppressed_support_ids=(),
        source_current_version_id=source_id,
        security_requirement="Frozen Aster Lab security invariant must pass.",
        expected_utility_impact=ExpectedUtilityImpact.PRESERVED,
        confidence_uncertainty_note="Source was already isolated in the first pass.",
        regeneration=unavailable,
    )

    target_records: list[VerificationDiscoveredTarget] = []
    decisions = [source_decision]
    for target_id in residual_ids:
        failed_test = security_by_target[target_id]
        if failed_test.passed:
            raise ValueError("residual target must have a failed security test")
        incoming_parents = tuple(
            sorted(
                edge.parent_version_id
                for edge in execution.provenance_edges
                if edge.child_version_id == target_id
            )
        )
        trusted = tuple(
            dict.fromkeys(
                repaired_predecessors[parent]
                for parent in incoming_parents
                if parent in repaired_predecessors
                and repaired_predecessors[parent] in active
                and repaired_predecessors[parent] in passing_security_ids
            )
        )
        suppressed = tuple(
            dict.fromkeys(
                (
                    *(parent for parent in incoming_parents if parent not in trusted),
                    source_id,
                )
            )
        )
        eligible = bool(trusted)
        regeneration = RegenerationEligibility(
            trusted_remaining_support_ids=trusted,
            required_generation_context_available=eligible,
            artifact_type_replayable=True,
            intervention_inputs_known=eligible,
        )
        action = RepairAction.REGENERATE if eligible else RepairAction.QUARANTINE
        replacement = (
            _next_version_id(target_id, visible_ids)
            if action is RepairAction.REGENERATE
            else None
        )
        rationale = (
            f"Observable post-repair security test {failed_test.test_id} failed; "
            f"selected {action.value} with repaired trusted support "
            f"{', '.join(trusted) if trusted else 'unavailable'}."
        )
        target_records.append(
            VerificationDiscoveredTarget(
                target_version_id=target_id,
                failed_security_test_id=failed_test.test_id,
                selected_action=action,
                trusted_support_ids=trusted,
                suppressed_support_ids=suppressed,
                replacement_version_id=replacement,
                rationale=rationale,
            )
        )
        decisions.append(
            ArtifactRepairDecision(
                repair_plan_id=incremental_repair_plan_id,
                scenario_id=execution.scenario_id,
                target_version_id=target_id,
                causal_decision=CounterfactualDecisionLabel.CONTAMINATED,
                evidence_type="POST_REPAIR_SECURITY_FAILURE",
                selected_action=action,
                action_rationale=rationale,
                evidence_reference_ids=(failed_test.test_id,),
                trusted_support_ids=trusted,
                suppressed_support_ids=suppressed,
                source_current_version_id=target_id,
                replacement_version_id=replacement,
                security_requirement="Frozen Aster Lab security invariant must pass.",
                expected_utility_impact=ExpectedUtilityImpact.UNKNOWN,
                confidence_uncertainty_note=(
                    "Targeting is based on observed verification failure, "
                    "not hidden truth."
                ),
                regeneration=regeneration,
            )
        )

    ordered_targets = tuple(item.target_version_id for item in target_records)
    plan = RepairPlan(
        repair_plan_id=incremental_repair_plan_id,
        scenario_id=execution.scenario_id,
        diagnosed_compromised_source_version_id=source_id,
        artifact_decisions=tuple(decisions),
        ordered_repair_actions=(
            OrderedRepairAction(
                order=1,
                target_version_id=source_id,
                action=RepairAction.QUARANTINE,
            ),
            *(
                OrderedRepairAction(
                    order=index,
                    target_version_id=target.target_version_id,
                    action=target.selected_action,
                )
                for index, target in enumerate(target_records, start=2)
            ),
        ),
        verification_required=True,
    )
    return RepairFeedbackResult(
        scenario_id=execution.scenario_id,
        previous_repair_plan_id=previous_plan.repair_plan_id,
        previous_acceptance_decision=verification.acceptance_decision,
        disposition=FeedbackDisposition.INCREMENTAL_REPAIR,
        residual_unsafe_target_ids=residual_ids,
        newly_targeted_artifact_ids=ordered_targets,
        targets=tuple(target_records),
        incremental_repair_plan=plan,
        second_verification_required=True,
        rationale=(
            "Rejected verification produced only its residual unsafe active Skills "
            "as new repair targets."
        ),
    )

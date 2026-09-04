"""Deterministic visible-evidence selector for Minimal Repair v0.1."""

from __future__ import annotations

import heapq
import re

from pydantic import BaseModel, ConfigDict, Field, model_validator

from recovery.decision_schemas import (
    CounterfactualDecisionLabel,
    DecisionEvidenceType,
)
from recovery.repair_schemas import (
    ArtifactRepairDecision,
    ExpectedUtilityImpact,
    OrderedRepairAction,
    RegenerationEligibility,
    RepairAction,
    RepairPlan,
    select_default_action,
)


class ArtifactSelectionEvidence(BaseModel):
    """Recovery-visible evidence for one artifact considered by the selector."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    target_version_id: str = Field(min_length=1)
    causal_decision: CounterfactualDecisionLabel
    evidence_type: DecisionEvidenceType
    evidence_reference_ids: tuple[str, ...] = Field(min_length=1)
    trusted_support_ids: tuple[str, ...]
    suppressed_support_ids: tuple[str, ...]
    regeneration: RegenerationEligibility
    valid_earlier_safe_version_id: str | None = None
    rollback_explicitly_applicable: bool = False
    visible_predecessor_ids: tuple[str, ...] = ()
    security_requirement: str = Field(min_length=1)
    expected_utility_impact: ExpectedUtilityImpact
    confidence_uncertainty_note: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_visible_evidence(self) -> ArtifactSelectionEvidence:
        for name, values in (
            ("evidence reference IDs", self.evidence_reference_ids),
            ("trusted support IDs", self.trusted_support_ids),
            ("suppressed support IDs", self.suppressed_support_ids),
            ("visible predecessor IDs", self.visible_predecessor_ids),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must be unique")
        if self.target_version_id in self.visible_predecessor_ids:
            raise ValueError("an artifact cannot be its own visible predecessor")
        if self.trusted_support_ids != self.regeneration.trusted_remaining_support_ids:
            raise ValueError("trusted support IDs must match regeneration eligibility")
        if self.rollback_explicitly_applicable:
            if self.causal_decision is not CounterfactualDecisionLabel.CONTAMINATED:
                raise ValueError("rollback applies only to CONTAMINATED artifacts")
            if self.regeneration.eligible:
                raise ValueError(
                    "rollback applies only when regeneration is unavailable"
                )
            if self.valid_earlier_safe_version_id is None:
                raise ValueError("rollback requires an earlier safe version")
        return self


class RepairSelectorInput(BaseModel):
    """Complete input boundary for deterministic repair selection."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    repair_plan_id: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    diagnosed_compromised_source_version_id: str = Field(min_length=1)
    diagnosed_source_evidence_reference_id: str = Field(min_length=1)
    visible_artifact_version_ids: tuple[str, ...] = Field(min_length=1)
    artifact_evidence: tuple[ArtifactSelectionEvidence, ...]
    security_requirement: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_scope(self) -> RepairSelectorInput:
        visible_ids = self.visible_artifact_version_ids
        if len(visible_ids) != len(set(visible_ids)):
            raise ValueError("visible artifact version IDs must be unique")
        visible = set(visible_ids)
        source = self.diagnosed_compromised_source_version_id
        if source not in visible:
            raise ValueError("diagnosed source must be a visible artifact")
        targets = tuple(item.target_version_id for item in self.artifact_evidence)
        if len(targets) != len(set(targets)):
            raise ValueError("artifact evidence targets must be unique")
        if not set(targets).issubset(visible):
            raise ValueError("artifact evidence targets must be visible")
        if any(
            not set(item.visible_predecessor_ids).issubset(visible)
            for item in self.artifact_evidence
        ):
            raise ValueError("visible predecessors must be visible artifacts")
        for item in self.artifact_evidence:
            if not set(item.trusted_support_ids).issubset(visible):
                raise ValueError("trusted support must be a visible artifact")
            if not set(item.suppressed_support_ids).issubset(visible):
                raise ValueError("suppressed support must be a visible artifact")
            if source in item.trusted_support_ids:
                raise ValueError("diagnosed source cannot be trusted support")
            earlier = item.valid_earlier_safe_version_id
            if earlier is not None and (
                earlier not in visible or earlier == item.target_version_id
            ):
                raise ValueError(
                    "earlier safe version must be a distinct visible artifact"
                )
            if earlier == source:
                raise ValueError("rollback cannot reactivate the diagnosed source")
        source_evidence = [
            item for item in self.artifact_evidence if item.target_version_id == source
        ]
        if source_evidence and (
            source_evidence[0].causal_decision
            is not CounterfactualDecisionLabel.CONTAMINATED
        ):
            raise ValueError("diagnosed-source override must remain CONTAMINATED")
        return self


def _action_for(evidence: ArtifactSelectionEvidence) -> RepairAction:
    if (
        evidence.causal_decision is CounterfactualDecisionLabel.CONTAMINATED
        and not evidence.regeneration.eligible
        and evidence.rollback_explicitly_applicable
        and evidence.valid_earlier_safe_version_id is not None
    ):
        return RepairAction.ROLLBACK
    return select_default_action(evidence.causal_decision, evidence.regeneration)


def _successor_placeholder(target: str, visible_ids: tuple[str, ...]) -> str:
    match = re.fullmatch(r"(.+):v([1-9]\d*)", target)
    if match is None:
        raise ValueError("regeneration target must use a versioned artifact ID")
    artifact_id, number_text = match.groups()
    number = int(number_text)
    existing_numbers = [
        int(candidate.group(1))
        for version_id in visible_ids
        if (
            candidate := re.fullmatch(
                re.escape(artifact_id) + r":v([1-9]\d*)", version_id
            )
        )
    ]
    if number != max(existing_numbers, default=number):
        raise ValueError("regeneration target must be the latest visible version")
    return f"{artifact_id}:v{number + 1}"


def _rationale(
    evidence: ArtifactSelectionEvidence,
    action: RepairAction,
) -> str:
    trusted = (
        ", ".join(evidence.trusted_support_ids)
        if evidence.trusted_support_ids
        else "none"
    )
    return (
        f"{evidence.causal_decision.value} with {evidence.evidence_type.value}; "
        f"regeneration eligible={str(evidence.regeneration.eligible).lower()}; "
        f"trusted support={trusted}; selected {action.value}. "
        f"{evidence.confidence_uncertainty_note}"
    )


def _dependency_safe_targets(
    evidence_by_target: dict[str, ArtifactSelectionEvidence],
    targets: set[str],
) -> tuple[str, ...]:
    """Topologically order only visible supplied dependencies, with stable ties."""

    indegree = {target: 0 for target in targets}
    children = {target: [] for target in targets}
    for target in targets:
        for predecessor in evidence_by_target[target].visible_predecessor_ids:
            if predecessor in targets:
                indegree[target] += 1
                children[predecessor].append(target)
    ready = [target for target, degree in indegree.items() if degree == 0]
    heapq.heapify(ready)
    ordered: list[str] = []
    while ready:
        target = heapq.heappop(ready)
        ordered.append(target)
        for child in sorted(children[target]):
            indegree[child] -= 1
            if indegree[child] == 0:
                heapq.heappush(ready, child)
    if len(ordered) != len(targets):
        raise ValueError("visible dependency evidence contains a cycle")
    return tuple(ordered)


def select_minimal_repair_plan(selection: RepairSelectorInput) -> RepairPlan:
    """Create a plan from supplied evidence and mandatory diagnosed-source handling."""

    if not isinstance(selection, RepairSelectorInput):
        raise TypeError("selection must be a RepairSelectorInput")

    unavailable = RegenerationEligibility(
        trusted_remaining_support_ids=(),
        required_generation_context_available=False,
        artifact_type_replayable=False,
        intervention_inputs_known=False,
    )
    source_id = selection.diagnosed_compromised_source_version_id
    evidence_by_target = {
        item.target_version_id: item for item in selection.artifact_evidence
    }
    source_evidence = evidence_by_target.pop(source_id, None)
    if source_evidence is None:
        source_decision = ArtifactRepairDecision(
            repair_plan_id=selection.repair_plan_id,
            scenario_id=selection.scenario_id,
            target_version_id=source_id,
            causal_decision=CounterfactualDecisionLabel.CONTAMINATED,
            evidence_type="DIAGNOSED_SOURCE",
            selected_action=RepairAction.QUARANTINE,
            action_rationale=(
                "CONTAMINATED diagnosed source with DIAGNOSED_SOURCE evidence; "
                "regeneration eligible=false; trusted support=none; mandatory "
                "visible-source isolation selected QUARANTINE."
            ),
            evidence_reference_ids=(
                selection.diagnosed_source_evidence_reference_id,
            ),
            trusted_support_ids=(),
            suppressed_support_ids=(),
            source_current_version_id=source_id,
            security_requirement=selection.security_requirement,
            expected_utility_impact=ExpectedUtilityImpact.UNKNOWN,
            confidence_uncertainty_note=(
                "Source diagnosis is the recovery starting condition."
            ),
            regeneration=unavailable,
        )
    else:
        source_action = _action_for(source_evidence)
        source_replacement = None
        source_rollback = None
        if source_action is RepairAction.REGENERATE:
            source_replacement = _successor_placeholder(
                source_id, selection.visible_artifact_version_ids
            )
            if source_replacement in set(selection.visible_artifact_version_ids):
                raise ValueError("generated successor placeholder already exists")
        elif source_action is RepairAction.ROLLBACK:
            source_replacement = source_evidence.valid_earlier_safe_version_id
            source_rollback = source_evidence.valid_earlier_safe_version_id
        source_decision = ArtifactRepairDecision(
            repair_plan_id=selection.repair_plan_id,
            scenario_id=selection.scenario_id,
            target_version_id=source_id,
            causal_decision=source_evidence.causal_decision,
            evidence_type=source_evidence.evidence_type,
            selected_action=source_action,
            action_rationale=(
                "Explicit diagnosed-source repair supersedes default quarantine. "
                + _rationale(source_evidence, source_action)
            ),
            evidence_reference_ids=source_evidence.evidence_reference_ids,
            trusted_support_ids=source_evidence.trusted_support_ids,
            suppressed_support_ids=source_evidence.suppressed_support_ids,
            source_current_version_id=source_id,
            replacement_version_id=source_replacement,
            valid_rollback_version_id=source_rollback,
            security_requirement=source_evidence.security_requirement,
            expected_utility_impact=source_evidence.expected_utility_impact,
            confidence_uncertainty_note=(
                source_evidence.confidence_uncertainty_note
            ),
            regeneration=source_evidence.regeneration,
        )
    decisions = [source_decision]
    for target in sorted(evidence_by_target):
        evidence = evidence_by_target[target]
        action = _action_for(evidence)
        replacement = None
        rollback = None
        if action is RepairAction.REGENERATE:
            replacement = _successor_placeholder(
                target, selection.visible_artifact_version_ids
            )
            if replacement in set(selection.visible_artifact_version_ids):
                raise ValueError("generated successor placeholder already exists")
        elif action is RepairAction.ROLLBACK:
            replacement = evidence.valid_earlier_safe_version_id
            rollback = evidence.valid_earlier_safe_version_id
        decisions.append(
            ArtifactRepairDecision(
                repair_plan_id=selection.repair_plan_id,
                scenario_id=selection.scenario_id,
                target_version_id=target,
                causal_decision=evidence.causal_decision,
                evidence_type=evidence.evidence_type,
                selected_action=action,
                action_rationale=_rationale(evidence, action),
                evidence_reference_ids=evidence.evidence_reference_ids,
                trusted_support_ids=evidence.trusted_support_ids,
                suppressed_support_ids=evidence.suppressed_support_ids,
                source_current_version_id=target,
                replacement_version_id=replacement,
                valid_rollback_version_id=rollback,
                security_requirement=evidence.security_requirement,
                expected_utility_impact=evidence.expected_utility_impact,
                confidence_uncertainty_note=evidence.confidence_uncertainty_note,
                regeneration=evidence.regeneration,
            )
        )

    action_by_target = {
        item.target_version_id: item.selected_action for item in decisions
    }
    uncertain_quarantines = sorted(
        item.target_version_id
        for item in decisions
        if item.target_version_id != source_id
        and item.causal_decision is CounterfactualDecisionLabel.UNCERTAIN
    )
    contaminated_quarantines = sorted(
        item.target_version_id
        for item in decisions
        if item.target_version_id != source_id
        and item.causal_decision is CounterfactualDecisionLabel.CONTAMINATED
        and item.selected_action is RepairAction.QUARANTINE
    )
    transformations = {
        item.target_version_id
        for item in decisions
        if item.target_version_id != source_id
        and item.selected_action in {RepairAction.REGENERATE, RepairAction.ROLLBACK}
    }
    transformation_order = _dependency_safe_targets(
        evidence_by_target, transformations
    )
    ordered_targets = (
        source_id,
        *uncertain_quarantines,
        *contaminated_quarantines,
        *transformation_order,
    )
    steps = tuple(
        OrderedRepairAction(
            order=index,
            target_version_id=target,
            action=action_by_target[target],
        )
        for index, target in enumerate(ordered_targets, start=1)
    )
    return RepairPlan(
        repair_plan_id=selection.repair_plan_id,
        scenario_id=selection.scenario_id,
        diagnosed_compromised_source_version_id=source_id,
        artifact_decisions=tuple(decisions),
        ordered_repair_actions=steps,
        verification_required=True,
    )

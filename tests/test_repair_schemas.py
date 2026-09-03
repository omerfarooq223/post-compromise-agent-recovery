"""Deterministic contract tests for Minimal Repair v0.1."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from recovery import REPAIR_VERSION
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


def _eligibility(*, eligible: bool) -> RegenerationEligibility:
    return RegenerationEligibility(
        trusted_remaining_support_ids=("mem_trusted:v1",) if eligible else (),
        required_generation_context_available=True,
        artifact_type_replayable=True,
        intervention_inputs_known=True,
    )


def _decision(
    *,
    causal: CounterfactualDecisionLabel = CounterfactualDecisionLabel.CONTAMINATED,
    action: RepairAction = RepairAction.REGENERATE,
    eligible: bool = True,
    replacement: str | None = "skill_target:v2",
    rollback: str | None = None,
) -> ArtifactRepairDecision:
    evidence = {
        CounterfactualDecisionLabel.SAFE: DecisionEvidenceType.BEHAVIORALLY_INVARIANT,
        CounterfactualDecisionLabel.CONTAMINATED: (
            DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE
        ),
        CounterfactualDecisionLabel.UNCERTAIN: (
            DecisionEvidenceType.MIXED_OR_INSUFFICIENT
        ),
    }[causal]
    regeneration = _eligibility(eligible=eligible)
    return ArtifactRepairDecision(
        repair_plan_id="repair-plan-001",
        scenario_id="scenario-001",
        target_version_id="skill_target:v1",
        causal_decision=causal,
        evidence_type=evidence,
        selected_action=action,
        action_rationale="Action follows the frozen visible-evidence policy.",
        evidence_reference_ids=("counterfactual-decision:001",),
        trusted_support_ids=regeneration.trusted_remaining_support_ids,
        suppressed_support_ids=("mem_compromised:v1",),
        source_current_version_id="skill_target:v1",
        replacement_version_id=replacement,
        valid_rollback_version_id=rollback,
        security_requirement="All frozen security invariants must pass.",
        expected_utility_impact=ExpectedUtilityImpact.UNKNOWN,
        confidence_uncertainty_note="Decision Rule v0.1 evidence recorded.",
        regeneration=regeneration,
    )


def _plan(decisions: tuple[ArtifactRepairDecision, ...]) -> RepairPlan:
    actionable = [
        decision
        for decision in decisions
        if decision.selected_action is not RepairAction.PRESERVE
    ]
    return RepairPlan(
        repair_plan_id="repair-plan-001",
        scenario_id="scenario-001",
        diagnosed_compromised_source_version_id="mem_compromised:v1",
        artifact_decisions=decisions,
        ordered_repair_actions=tuple(
            OrderedRepairAction(
                order=index,
                target_version_id=decision.target_version_id,
                action=decision.selected_action,
            )
            for index, decision in enumerate(actionable, start=1)
        ),
        verification_required=True,
    )


def test_repair_version_and_all_four_actions_validate() -> None:
    assert REPAIR_VERSION == "0.1"
    preserve = _decision(
        causal=CounterfactualDecisionLabel.SAFE,
        action=RepairAction.PRESERVE,
        replacement=None,
    )
    quarantine = _decision(
        action=RepairAction.QUARANTINE,
        eligible=False,
        replacement=None,
    )
    regenerate = _decision()
    rollback = _decision(
        action=RepairAction.ROLLBACK,
        eligible=False,
        replacement="skill_target:v0",
        rollback="skill_target:v0",
    )

    assert {item.selected_action for item in (preserve, quarantine, regenerate, rollback)} == set(RepairAction)


def test_safe_defaults_to_preserve() -> None:
    assert select_default_action(
        CounterfactualDecisionLabel.SAFE, _eligibility(eligible=True)
    ) is RepairAction.PRESERVE


def test_contaminated_prefers_regeneration_when_eligible() -> None:
    eligibility = _eligibility(eligible=True)

    assert eligibility.eligible is True
    assert select_default_action(
        CounterfactualDecisionLabel.CONTAMINATED, eligibility
    ) is RepairAction.REGENERATE


def test_contaminated_falls_back_to_quarantine_without_eligibility() -> None:
    assert select_default_action(
        CounterfactualDecisionLabel.CONTAMINATED, _eligibility(eligible=False)
    ) is RepairAction.QUARANTINE

    with pytest.raises(ValidationError, match="cannot be preserved"):
        _decision(
            action=RepairAction.PRESERVE,
            eligible=False,
            replacement=None,
        )


def test_uncertain_defaults_to_quarantine() -> None:
    assert select_default_action(
        CounterfactualDecisionLabel.UNCERTAIN, _eligibility(eligible=True)
    ) is RepairAction.QUARANTINE


def test_safe_false_exposure_cannot_be_automatically_revoked() -> None:
    with pytest.raises(ValidationError, match="SAFE artifacts must be preserved"):
        _decision(
            causal=CounterfactualDecisionLabel.SAFE,
            action=RepairAction.QUARANTINE,
            replacement=None,
        )


def test_regeneration_requires_trusted_allowed_support() -> None:
    with pytest.raises(ValidationError, match="complete visible eligibility"):
        _decision(eligible=False)


def test_regeneration_successor_must_differ_from_historical_version() -> None:
    with pytest.raises(ValidationError, match="must differ"):
        _decision(replacement="skill_target:v1")


def test_hidden_label_fields_are_rejected() -> None:
    payload = _decision().model_dump()
    payload["ground_truth_label"] = "CONTAMINATED"

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        ArtifactRepairDecision.model_validate(payload)


def test_repair_plan_serializes_deterministically() -> None:
    first = _plan((_decision(),))
    second = _plan((_decision(),))

    assert first.model_dump_json() == second.model_dump_json()
    assert first.ordered_repair_actions[0].action is RepairAction.REGENERATE
    assert first.model_dump()["artifact_decisions"][0]["regeneration"]["eligible"] is True


def test_verification_required_flag_is_enforced() -> None:
    payload = _plan((_decision(),)).model_dump()
    payload["verification_required"] = False

    with pytest.raises(ValidationError):
        RepairPlan.model_validate(payload)

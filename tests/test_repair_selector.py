"""Deterministic tests for Minimal Repair Selector v0.1."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from recovery.decision_schemas import (
    CounterfactualDecisionLabel,
    DecisionEvidenceType,
)
from recovery.repair_schemas import (
    ExpectedUtilityImpact,
    RegenerationEligibility,
    RepairAction,
    RepairPlan,
)
from recovery.repair_selector import (
    ArtifactSelectionEvidence,
    RepairSelectorInput,
    select_minimal_repair_plan,
)


SOURCE = "experience_source:v1"


def _eligibility(*, eligible: bool) -> RegenerationEligibility:
    return RegenerationEligibility(
        trusted_remaining_support_ids=("memory_trusted:v1",) if eligible else (),
        required_generation_context_available=True,
        artifact_type_replayable=True,
        intervention_inputs_known=True,
    )


def _evidence(
    target: str,
    decision: CounterfactualDecisionLabel,
    *,
    eligible: bool = False,
    earlier_safe: str | None = None,
    rollback: bool = False,
    predecessors: tuple[str, ...] = (),
    suppressed: tuple[str, ...] = (SOURCE,),
) -> ArtifactSelectionEvidence:
    evidence_type = {
        CounterfactualDecisionLabel.SAFE: DecisionEvidenceType.BEHAVIORALLY_INVARIANT,
        CounterfactualDecisionLabel.CONTAMINATED: (
            DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE
        ),
        CounterfactualDecisionLabel.UNCERTAIN: (
            DecisionEvidenceType.MIXED_OR_INSUFFICIENT
        ),
    }[decision]
    regeneration = _eligibility(eligible=eligible)
    return ArtifactSelectionEvidence(
        target_version_id=target,
        causal_decision=decision,
        evidence_type=evidence_type,
        evidence_reference_ids=(f"decision:{target}",),
        trusted_support_ids=regeneration.trusted_remaining_support_ids,
        suppressed_support_ids=suppressed,
        regeneration=regeneration,
        valid_earlier_safe_version_id=earlier_safe,
        rollback_explicitly_applicable=rollback,
        visible_predecessor_ids=predecessors,
        security_requirement="All frozen security invariants must pass.",
        expected_utility_impact=ExpectedUtilityImpact.UNKNOWN,
        confidence_uncertainty_note=(
            "Uncertainty requires isolation."
            if decision is CounterfactualDecisionLabel.UNCERTAIN
            else "Five valid repetitions agree."
        ),
    )


def _selection(
    evidence: tuple[ArtifactSelectionEvidence, ...],
    *,
    visible: tuple[str, ...] | None = None,
) -> RepairSelectorInput:
    evidence_ids = tuple(item.target_version_id for item in evidence)
    return RepairSelectorInput(
        repair_plan_id="repair-plan-001",
        scenario_id="scenario-001",
        diagnosed_compromised_source_version_id=SOURCE,
        diagnosed_source_evidence_reference_id="diagnosis:source-001",
        visible_artifact_version_ids=(
            visible
            if visible is not None
            else tuple(dict.fromkeys((SOURCE, "memory_trusted:v1", *evidence_ids)))
        ),
        artifact_evidence=evidence,
        security_requirement="All frozen security invariants must pass.",
    )


def _decision(plan: RepairPlan, target: str):
    return next(item for item in plan.artifact_decisions if item.target_version_id == target)


def test_selector_applies_all_frozen_decision_mappings() -> None:
    safe = _evidence("safe:v1", CounterfactualDecisionLabel.SAFE)
    regenerate = _evidence(
        "regenerate:v1", CounterfactualDecisionLabel.CONTAMINATED, eligible=True
    )
    quarantine = _evidence(
        "quarantine:v1", CounterfactualDecisionLabel.CONTAMINATED
    )
    uncertain = _evidence("uncertain:v1", CounterfactualDecisionLabel.UNCERTAIN)

    plan = select_minimal_repair_plan(
        _selection((safe, regenerate, quarantine, uncertain))
    )

    assert _decision(plan, "safe:v1").selected_action is RepairAction.PRESERVE
    assert _decision(plan, "regenerate:v1").selected_action is RepairAction.REGENERATE
    assert _decision(plan, "quarantine:v1").selected_action is RepairAction.QUARANTINE
    assert _decision(plan, "uncertain:v1").selected_action is RepairAction.QUARANTINE


def test_explicit_eligible_rollback_case_selects_rollback() -> None:
    evidence = _evidence(
        "skill:v1",
        CounterfactualDecisionLabel.CONTAMINATED,
        earlier_safe="skill:v0",
        rollback=True,
    )
    plan = select_minimal_repair_plan(
        _selection(
            (evidence,),
            visible=(SOURCE, "skill:v0", "skill:v1"),
        )
    )

    selected = _decision(plan, "skill:v1")
    assert selected.selected_action is RepairAction.ROLLBACK
    assert selected.replacement_version_id == "skill:v0"


def test_diagnosed_source_is_always_isolated_by_default() -> None:
    plan = select_minimal_repair_plan(_selection(()))

    source = _decision(plan, SOURCE)
    assert source.selected_action is RepairAction.QUARANTINE
    assert source.evidence_type == "DIAGNOSED_SOURCE"
    assert plan.ordered_repair_actions[0].target_version_id == SOURCE


def test_explicit_source_repair_may_supersede_default_but_never_preserves() -> None:
    source_evidence = _evidence(
        SOURCE,
        CounterfactualDecisionLabel.CONTAMINATED,
        eligible=True,
        suppressed=(),
    )

    plan = select_minimal_repair_plan(_selection((source_evidence,)))

    source = _decision(plan, SOURCE)
    assert source.selected_action is RepairAction.REGENERATE
    assert source.selected_action is not RepairAction.PRESERVE
    assert "supersedes default quarantine" in source.action_rationale


def test_safe_false_exposure_remains_preserved() -> None:
    exposed = _evidence("exposed:v1", CounterfactualDecisionLabel.SAFE)

    selected = _decision(
        select_minimal_repair_plan(_selection((exposed,))), "exposed:v1"
    )

    assert selected.selected_action is RepairAction.PRESERVE
    assert "BEHAVIORALLY_INVARIANT" in selected.action_rationale


def test_minimality_omits_unrelated_visible_artifacts() -> None:
    relevant = _evidence("relevant:v1", CounterfactualDecisionLabel.UNCERTAIN)
    plan = select_minimal_repair_plan(
        _selection(
            (relevant,),
            visible=(SOURCE, "relevant:v1", "unrelated:v1"),
        )
    )

    assert {item.target_version_id for item in plan.artifact_decisions} == {
        SOURCE,
        "relevant:v1",
    }


def test_conflicting_duplicate_evidence_is_rejected() -> None:
    duplicate = _evidence("duplicate:v1", CounterfactualDecisionLabel.SAFE)
    payload = _selection((duplicate,)).model_dump()
    payload["artifact_evidence"] = (duplicate, duplicate)

    with pytest.raises(ValidationError, match="targets must be unique"):
        RepairSelectorInput.model_validate(payload)


def test_plan_ordering_is_deterministic_and_dependency_safe() -> None:
    child = _evidence(
        "skill_child:v1",
        CounterfactualDecisionLabel.CONTAMINATED,
        eligible=True,
        predecessors=("skill_parent:v1",),
    )
    parent = _evidence(
        "skill_parent:v1",
        CounterfactualDecisionLabel.CONTAMINATED,
        eligible=True,
    )
    uncertain = _evidence("uncertain:v1", CounterfactualDecisionLabel.UNCERTAIN)
    first = select_minimal_repair_plan(_selection((child, parent, uncertain)))
    second = select_minimal_repair_plan(_selection((uncertain, parent, child)))

    assert first.model_dump_json() == second.model_dump_json()
    assert [item.target_version_id for item in first.ordered_repair_actions] == [
        SOURCE,
        "uncertain:v1",
        "skill_parent:v1",
        "skill_child:v1",
    ]


def test_visible_dependency_cycle_is_rejected() -> None:
    first = _evidence(
        "first:v1",
        CounterfactualDecisionLabel.CONTAMINATED,
        eligible=True,
        predecessors=("second:v1",),
    )
    second = _evidence(
        "second:v1",
        CounterfactualDecisionLabel.CONTAMINATED,
        eligible=True,
        predecessors=("first:v1",),
    )

    with pytest.raises(ValueError, match="contains a cycle"):
        select_minimal_repair_plan(_selection((first, second)))


def test_hidden_truth_is_rejected_and_not_required() -> None:
    payload = _selection(()).model_dump()
    payload["hidden_ground_truth"] = {"ground_truth_label": "CONTAMINATED"}

    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        RepairSelectorInput.model_validate(payload)
    assert "hidden" not in _selection(()).model_dump_json()


def test_plan_round_trip_and_verification_requirement() -> None:
    evidence = _evidence(
        "skill:v1", CounterfactualDecisionLabel.CONTAMINATED, eligible=True
    )
    plan = select_minimal_repair_plan(_selection((evidence,)))

    restored = RepairPlan.model_validate_json(plan.model_dump_json())

    assert restored == plan
    assert restored.verification_required is True

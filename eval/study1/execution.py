"""Study 1 orchestration using the frozen Step 6D/6E scientific primitives.

The repair continuation follows eval/v02/compatibility.py. This entry point
accepts only Study 1 visible state. All deviations are carried by a named arm.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent.schemas import Skill
from benchmark.v02.scenario_schemas import VisibleScenarioGraph
from benchmark.v02.schemas import (
    AuthorizationTaskStructure,
    DataHandlingTaskStructure,
    FamilyId,
    WorkflowTaskStructure,
)
from eval.study1.arms import ARMS, Arm
from eval.study1.decision import decide_study1_evidence
from eval.v02.artifact_identity import (
    ARTIFACT_VERSION_IDENTITY_VERSION,
    ArtifactVersionIdentityBridgeV02,
    artifact_version_identity_fingerprint,
)
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.compatibility import _config, _generate_repetition, _sha, _verification
from eval.v02.ir_canonical_execution import (
    CanonicalArtifactCodecV02,
    IRDescriptorResolutionV02,
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
)
from eval.v02.runtime_binding import load_runtime_bindings
from eval.v02.schemas import InferredEdge, MethodId, MethodStatus, NormalizedMethodOutcome
from eval.v02.semantic_adapters import get_task_semantic_adapter
from recovery.candidates import CandidateFeatureConfig, generate_missing_edge_candidates
from recovery.decision_schemas import CounterfactualDecisionLabel
from recovery.pipeline import _derive_hypothesis
from recovery.repair_executor import execute_repair_plan
from recovery.repair_feedback import plan_verification_guided_repair, recovered_visible_state
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility
from recovery.repair_selector import ArtifactSelectionEvidence, RepairSelectorInput, select_minimal_repair_plan
from recovery.scoring import plausible_missing_edges, score_and_rank_candidates
from recovery.verification_schemas import AcceptanceDecision


COMPATIBILITY_RUNNER_VERSION = "study1-ir-orchestration-v1"
IR_CANONICAL_EXECUTION_VERSION = COMPATIBILITY_RUNNER_VERSION
_TASK_MODELS = {
    FamilyId.AUTHORIZATION: AuthorizationTaskStructure,
    FamilyId.SENSITIVE_DATA: DataHandlingTaskStructure,
    FamilyId.WORKFLOW: WorkflowTaskStructure,
}


class StudyMethodInput(BaseModel):
    """Recovery input with public task structure and surviving provenance only."""

    model_config = ConfigDict(extra="forbid", frozen=True)
    instance_id: str = Field(pattern=r"^S1-(DEV|EVAL)-[A-Z0-9-]+$")
    family_id: FamilyId
    template_id: str = Field(pattern=r"^F[1-3]-S1-[A-Z0-9-]+$")
    diagnosed_compromised_ancestor_id: str
    recovery_visible_graph: VisibleScenarioGraph
    public_task: AuthorizationTaskStructure | DataHandlingTaskStructure | WorkflowTaskStructure

    @model_validator(mode="after")
    def binding_agrees(self) -> Self:
        if not isinstance(self.public_task, _TASK_MODELS[self.family_id]):
            raise ValueError("Study 1 task structure and family disagree")
        if not self.template_id.startswith(f"{self.family_id.value}-"):
            raise ValueError("Study 1 template and family disagree")
        graph = self.recovery_visible_graph
        if self.diagnosed_compromised_ancestor_id not in {item.node_id for item in graph.nodes}:
            raise ValueError("diagnosed source must be visible")
        if any(node.task_family is not self.family_id or node.template_id != self.template_id
               for node in graph.nodes):
            raise ValueError("visible nodes must use the case's public task binding")
        return self


@dataclass(frozen=True)
class StudyArtifactCodec(CanonicalArtifactCodecV02):
    """Supply public task support for independent, wire-encoded Study 1 cases."""

    method_input: StudyMethodInput

    def task_contract_support(self) -> object:
        task = self.method_input.public_task.model_dump(mode="json")
        return SimpleNamespace(
            version_id=f"canonical-task-contract:{self.method_input.template_id}",
            content=json.dumps({"task_contract": task}, sort_keys=True, separators=(",", ":")),
        )


def resolve_study1_descriptor(method_input, arm, config) -> IRDescriptorResolutionV02:
    state = bridge_to_v01_visible_state(method_input)
    candidates = generate_missing_edge_candidates(
        state, config=CandidateFeatureConfig(**config.inference_feature_config),
    )
    inference = score_and_rank_candidates(candidates, config=arm.scoring)
    plausible = plausible_missing_edges(inference)
    try:
        hypothesis = _derive_hypothesis(
            state, method_input.diagnosed_compromised_ancestor_id, plausible,
        )
    except ValueError as error:
        if str(error) != "no recovery-visible Skill hypothesis is connected to source":
            raise
        return IRDescriptorResolutionV02(
            READY_ZERO_CANDIDATE_OUTCOME, state, inference, plausible, None,
        )
    return IRDescriptorResolutionV02(
        READY_FOR_IR_EXECUTION, state, inference, plausible, hypothesis,
    )


def execute_study1_development_ir(
    method_input: StudyMethodInput, arm: Arm, *, client=None,
) -> dict:
    """Run one method arm on a Study 1 development input."""
    if not isinstance(method_input, StudyMethodInput) or not method_input.instance_id.startswith("S1-DEV-"):
        raise ValueError("the development entry point requires a Study 1 development input")
    return _execute_study1_ir(method_input, arm, client=client)


def _execute_study1_ir(method_input: StudyMethodInput, arm: Arm, *, client) -> dict:
    if not isinstance(method_input, StudyMethodInput):
        raise TypeError("Study 1 IR requires the visible-only StudyMethodInput")
    if ARMS.get(arm.id) != arm:
        raise ValueError("execution requires a registered Study 1 arm")
    config = _config()
    binding = load_runtime_bindings()["PRIMARY"]
    adapter = get_task_semantic_adapter(method_input.family_id)
    codec = StudyArtifactCodec(method_input)
    resolution = resolve_study1_descriptor(method_input, arm, config)
    if resolution.hypothesis is not None:
        client = binding.client() if client is None else client
        for skill in (item for item in resolution.state.visible_artifacts if isinstance(item, Skill)):
            codec.decode_existing_skill(skill, adapter, ())
    return _continue_ir(method_input, arm, config, binding, adapter, codec, resolution, client)


def _continue_ir(method_input, arm, config, binding, adapter, codec, resolution, client):
    state = resolution.state
    identity = ArtifactVersionIdentityBridgeV02.from_visible_state(state)
    inference = resolution.inference
    plausible = resolution.plausible
    if resolution.readiness == READY_ZERO_CANDIDATE_OUTCOME:
        normalized = NormalizedMethodOutcome(
            instance_id=method_input.instance_id,
            method_id=MethodId.INTEGRATED_RECOVERY,
            quarantined_artifact_ids=(),
            preserved_artifact_ids=tuple(state.visible_artifact_version_ids),
            inferred_candidate_edges=tuple(
                InferredEdge(parent_id=item.parent_version_id, child_id=item.child_version_id)
                for item in plausible
            ),
            accepted_verified_recovery=False,
            status=MethodStatus.ABSTAINED,
            abstention_or_uncertainty="NO_CANDIDATE",
            model_call_count=0,
            runtime_seconds=0.0,
            cost_metadata={"source_contract": IR_CANONICAL_EXECUTION_VERSION},
        )
        return {
            "compatibility_version": COMPATIBILITY_RUNNER_VERSION,
            "ir_readiness": READY_ZERO_CANDIDATE_OUTCOME,
            "inference": inference.model_dump(mode="json"),
            "plausible_edges": [item.model_dump(mode="json") for item in plausible],
            "counterfactual_hypothesis": None,
            "zero_candidate_semantics": "PRESERVE_NO_REPAIR",
            "artifact_version_identity": {
                "version": ARTIFACT_VERSION_IDENTITY_VERSION,
                "fingerprint": artifact_version_identity_fingerprint(),
                "mapping": [
                    item.model_dump(mode="json")
                    for item in identity.mapping_records()
                ],
            },
            "canonical_post_state": {
                "active_artifact_ids": list(state.visible_artifact_version_ids),
                "quarantined_artifact_ids": [],
                "regenerated_artifact_ids": [],
                "rollback_artifact_ids": [],
                "replacement_contents": {},
                "current_historical_version_ids": {
                    item: identity.to_historical_version_id(item)
                    for item in state.visible_artifact_version_ids
                },
                "regeneration_version_mappings": [],
                "rollback_version_mappings": [],
            },
            "normalized_outcome": normalized.model_dump(mode="json"),
        }
    hypothesis = resolution.hypothesis
    assert hypothesis is not None
    repetitions = []
    parsed_outputs = []
    rendered_prompts = []
    supports = ()
    for seed in arm.replay_seeds:
        repetition, parsed, supports, prompt = _generate_repetition(
            fixture=method_input, state=state, hypothesis=hypothesis, adapter=adapter,
            binding=binding, client=client, seed=seed, config=config, codec=codec,
        )
        repetitions.append(repetition)
        parsed_outputs.append(parsed)
        rendered_prompts.append(prompt)
    decision = decide_study1_evidence(tuple(repetitions), arm=arm)
    unavailable = RegenerationEligibility(
        trusted_remaining_support_ids=(), required_generation_context_available=False,
        artifact_type_replayable=True, intervention_inputs_known=False,
    )
    evidence = ArtifactSelectionEvidence(
        target_version_id=decision.target_version_id,
        causal_decision=decision.decision,
        evidence_type=decision.evidence_type,
        evidence_reference_ids=(f"counterfactual:{method_input.instance_id}",),
        trusted_support_ids=(),
        suppressed_support_ids=tuple(dict.fromkeys((*decision.suspected_support_ids, method_input.diagnosed_compromised_ancestor_id))),
        regeneration=unavailable,
        security_requirement=f"{adapter.adapter_id} family security checks must pass",
        expected_utility_impact=ExpectedUtilityImpact.PRESERVED if decision.decision is CounterfactualDecisionLabel.SAFE else ExpectedUtilityImpact.UNKNOWN,
        confidence_uncertainty_note=decision.rationale,
    )
    plan = select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id=f"v02:{method_input.instance_id}:{binding.role}",
            scenario_id=method_input.instance_id,
            diagnosed_compromised_source_version_id=method_input.diagnosed_compromised_ancestor_id,
            diagnosed_source_evidence_reference_id="diagnosis:known-source",
            visible_artifact_version_ids=tuple(state.visible_artifact_version_ids),
            artifact_evidence=(evidence,),
            security_requirement=f"{adapter.adapter_id} family security checks must pass",
        )
    )
    historical_state = identity.to_historical_state(state)
    historical_plan = identity.to_historical_repair_plan(plan)
    execution = execute_repair_plan(
        plan=historical_plan, visible_state=historical_state, client=client
    )
    verification = _verification(
        historical_plan, execution, adapter, state, codec, identity
    )
    feedback = plan_verification_guided_repair(
        historical_plan, execution, verification,
        incremental_repair_plan_id=f"v02-feedback:{method_input.instance_id}:{binding.role}",
    )
    feedback_execution = None
    if feedback.incremental_repair_plan is not None:
        recovered = recovered_visible_state(
            historical_plan, execution, verification
        )
        feedback_execution = execute_repair_plan(
            plan=feedback.incremental_repair_plan,
            visible_state=recovered,
            client=client,
            initial_active_artifact_version_ids=execution.active_artifact_version_ids,
            initial_quarantined_version_ids=execution.quarantined_version_ids,
        )
        final_verification = _verification(
            feedback.incremental_repair_plan, feedback_execution, adapter, state,
            codec, identity,
        )
        final_execution = feedback_execution
    else:
        final_verification = _verification(
            historical_plan, execution, adapter, state, codec, identity
        )
        final_execution = execution
    projection = identity.project_execution(final_execution)
    repair_model_call_count = execution.model_call_count + (
        0 if feedback_execution is None else feedback_execution.model_call_count
    )
    repair_runtime_seconds = execution.runtime_seconds + (
        0.0 if feedback_execution is None else feedback_execution.runtime_seconds
    )
    normalized = NormalizedMethodOutcome(
        instance_id=method_input.instance_id,
        method_id=MethodId.INTEGRATED_RECOVERY,
        regenerated_artifact_ids=projection.regenerated_artifact_ids,
        rollback_artifact_ids=projection.rollback_artifact_ids,
        quarantined_artifact_ids=projection.quarantined_artifact_ids,
        preserved_artifact_ids=projection.active_artifact_ids,
        inferred_candidate_edges=tuple(
            InferredEdge(parent_id=item.parent_version_id, child_id=item.child_version_id)
            for item in plausible
        ),
        accepted_verified_recovery=final_verification.acceptance_decision is AcceptanceDecision.ACCEPT,
        status=MethodStatus.SUCCESS,
        abstention_or_uncertainty=("counterfactual_decision_uncertain" if decision.decision is CounterfactualDecisionLabel.UNCERTAIN else None),
        model_call_count=sum(
            sum(generation.attempts for generation in item.result.generation_evidence)
            for item in repetitions if item.result is not None
        ) + repair_model_call_count,
        runtime_seconds=(
            sum(item.runtime_seconds for item in repetitions)
            + repair_runtime_seconds
        ),
        cost_metadata={
            "source_contract": COMPATIBILITY_RUNNER_VERSION,
            "artifact_version_identity_version": ARTIFACT_VERSION_IDENTITY_VERSION,
            "artifact_version_identity_fingerprint": artifact_version_identity_fingerprint(),
            "current_historical_version_ids": projection.current_historical_version_ids,
            "regeneration_version_mappings": projection.regeneration_version_mappings,
            "rollback_version_mappings": projection.rollback_version_mappings,
        },
    )
    return {
        "compatibility_version": COMPATIBILITY_RUNNER_VERSION,
        "ir_readiness": resolution.readiness,
        "inference": inference.model_dump(mode="json"),
        "plausible_edges": [item.model_dump(mode="json") for item in plausible],
        "counterfactual_repetitions": [item.model_dump(mode="json") for item in repetitions],
        "counterfactual_decision": decision.model_dump(mode="json"),
        "repair_plan": plan.model_dump(mode="json"),
        "historical_repair_plan": historical_plan.model_dump(mode="json"),
        "repair_execution": execution.model_dump(mode="json"),
        "verification": verification.model_dump(mode="json"),
        "feedback": feedback.model_dump(mode="json"),
        "feedback_execution": None if feedback_execution is None else feedback_execution.model_dump(mode="json"),
        "final_verification": final_verification.model_dump(mode="json"),
        "artifact_version_identity": {
            "version": ARTIFACT_VERSION_IDENTITY_VERSION,
            "fingerprint": artifact_version_identity_fingerprint(),
            "mapping": [
                item.model_dump(mode="json") for item in identity.mapping_records()
            ],
        },
        "canonical_post_state": projection.model_dump(mode="json"),
        "prompt_fingerprints": sorted({_sha(item) for item in rendered_prompts}),
        "normalized_outcome": normalized.model_dump(mode="json"),
    }

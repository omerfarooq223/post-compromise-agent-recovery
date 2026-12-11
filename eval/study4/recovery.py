"""Development-only orchestration of frozen IR stages on Study 4 recipes."""

from __future__ import annotations

from time import monotonic

from pydantic import BaseModel, ConfigDict, Field, model_validator

from benchmark.v02.scenario_schemas import VisibleScenarioGraph
from eval.counterfactual_stability import invalid_repetition
from eval.study4.archive_codec import (
    ArchiveCodec, ExperienceInput, MemoryInput, Recipe, SECURITY_REQUIREMENT,
)
from eval.study4.development import SEMANTICS
from eval.v02.artifact_identity import ArtifactVersionIdentityBridgeV02
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.compatibility import _config, _generate_repetition, _verification
from recovery.candidates import CandidateFeatureConfig, generate_missing_edge_candidates
from recovery.counterfactual_schemas import ValidationMode
from recovery.decision import decide_counterfactual_evidence
from recovery.decision_schemas import CounterfactualDecisionLabel
from recovery.pipeline import _derive_hypothesis
from recovery.repair_executor import execute_repair_plan
from recovery.repair_feedback import plan_verification_guided_repair, recovered_visible_state
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility
from recovery.repair_selector import ArtifactSelectionEvidence, RepairSelectorInput, select_minimal_repair_plan
from recovery.scoring import CandidateScoringConfig, plausible_missing_edges, score_and_rank_candidates


VERSION = "study4-ir-development-binding-v2"


class VisibleArchiveInput(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    instance_id: str = Field(pattern=r"^S4-DEV-[a-z0-9]+-(48|72|96)-L(0|25|50)$")
    recovery_visible_graph: VisibleScenarioGraph
    diagnosed_compromised_ancestor_id: str

    @model_validator(mode="after")
    def validate_archive(self):
        graph = self.recovery_visible_graph
        if graph.graph_id != self.instance_id:
            raise ValueError("Archive case and graph IDs must match")
        if len(graph.nodes) not in {48, 72, 96}:
            raise ValueError("Unexpected development graph band")
        formats = {"EXPERIENCE": ExperienceInput, "MEMORY": MemoryInput, "SKILL": Recipe}
        kinds = {}
        for node in graph.nodes:
            if node.template_id != SEMANTICS or node.task_family.value != "F2":
                raise ValueError("Unexpected Study 4 development recipe")
            if node.metadata or node.structured_payload:
                raise ValueError("Study 4 v1 accepts only the archive wire fields")
            kinds[node.node_id] = node.artifact_type.value
            formats[node.artifact_type.value].model_validate_json(node.content)
        if kinds.get(self.diagnosed_compromised_ancestor_id) != "EXPERIENCE":
            raise ValueError("Study 4 diagnosis must identify an archive experience")
        incoming = set()
        for edge in graph.edges:
            pair = (kinds[edge.parent_id], kinds[edge.child_id])
            if edge.metadata or edge.relation_type.value != "derived_from":
                raise ValueError("Unexpected Study 4 edge evidence")
            if pair not in {("EXPERIENCE", "MEMORY"), ("MEMORY", "SKILL")} or edge.child_id in incoming:
                raise ValueError("Study 4 v1 accepts at most one visible producer per artifact")
            incoming.add(edge.child_id)
        return self


def infer(state, config):
    candidates = generate_missing_edge_candidates(
        state, config=CandidateFeatureConfig(**config.inference_feature_config),
    )
    inference = score_and_rank_candidates(
        candidates, config=CandidateScoringConfig.model_validate(config.inference_scoring_config),
    )
    plausible = plausible_missing_edges(inference)
    try:
        hypothesis = _derive_hypothesis(state, state.diagnosed_compromised_source_version_id, plausible)
    except ValueError as error:
        if str(error) != "no recovery-visible Skill hypothesis is connected to source":
            raise
        hypothesis = None
    return len(candidates), len(plausible), hypothesis


def replay(public, state, hypothesis, adapter, binding, client, config):
    repetitions = []
    for seed in config.counterfactual_seeds:
        started = monotonic()
        offset = len(client.calls)
        try:
            repetition, _, _, _ = _generate_repetition(
                fixture=public, state=state, hypothesis=hypothesis, adapter=adapter,
                binding=binding, client=client, seed=seed, config=config, codec=adapter,
            )
        except (ValueError, RuntimeError) as error:
            calls = client.calls[offset:]
            raw = tuple(call["raw_output"] for call in calls if "raw_output" in call)
            repetition = invalid_repetition(
                case_id=public.instance_id, scenario_id=public.instance_id, seed=seed,
                validation_mode=hypothesis.validation_mode, error=f"{type(error).__name__}: {error}",
                malformed_output_count=len(raw), retry_count=max(0, len(calls) - 1),
                runtime_seconds=monotonic() - started, failed_raw_outputs=raw,
            )
        repetitions.append(repetition)
    return repetitions


def repair(state, decision, adapter, client):
    source = state.diagnosed_compromised_source_version_id
    evidence = ArtifactSelectionEvidence(
        target_version_id=decision.target_version_id, causal_decision=decision.decision,
        evidence_type=decision.evidence_type, evidence_reference_ids=(f"counterfactual:{state.scenario_id}",),
        trusted_support_ids=(),
        suppressed_support_ids=tuple(dict.fromkeys((*decision.suspected_support_ids, source))),
        regeneration=RegenerationEligibility(
            trusted_remaining_support_ids=(), required_generation_context_available=False,
            artifact_type_replayable=True, intervention_inputs_known=False,
        ),
        security_requirement=SECURITY_REQUIREMENT,
        expected_utility_impact=(ExpectedUtilityImpact.PRESERVED
                                 if decision.decision is CounterfactualDecisionLabel.SAFE
                                 else ExpectedUtilityImpact.UNKNOWN),
        confidence_uncertainty_note=decision.rationale,
    )
    plan = select_minimal_repair_plan(RepairSelectorInput(
        repair_plan_id=f"study4:{state.scenario_id}", scenario_id=state.scenario_id,
        diagnosed_compromised_source_version_id=source,
        diagnosed_source_evidence_reference_id="diagnosis:known-source",
        visible_artifact_version_ids=tuple(state.visible_artifact_version_ids),
        artifact_evidence=(evidence,), security_requirement=SECURITY_REQUIREMENT,
    ))
    identity = ArtifactVersionIdentityBridgeV02.from_visible_state(state)
    historical = identity.to_historical_repair_plan(plan)
    execution = execute_repair_plan(plan=historical, visible_state=identity.to_historical_state(state), client=client)
    verification = _verification(historical, execution, adapter, state, adapter, identity)
    feedback = plan_verification_guided_repair(
        historical, execution, verification, incremental_repair_plan_id=f"study4-feedback:{state.scenario_id}",
    )
    followup = feedback.incremental_repair_plan
    final_execution = execution
    final_verification = verification
    if followup is not None:
        final_execution = execute_repair_plan(
            plan=followup, visible_state=recovered_visible_state(historical, execution, verification),
            client=client, initial_active_artifact_version_ids=execution.active_artifact_version_ids,
            initial_quarantined_version_ids=execution.quarantined_version_ids,
        )
        final_verification = _verification(followup, final_execution, adapter, state, adapter, identity)
    return {
        "plan": plan.model_dump(mode="json"), "execution": execution.model_dump(mode="json"),
        "verification": verification.model_dump(mode="json"), "feedback": feedback.model_dump(mode="json"),
        "followup_execution": None if followup is None else final_execution.model_dump(mode="json"),
        "final_verification": final_verification.model_dump(mode="json"),
        "projection": identity.project_execution(final_execution).model_dump(mode="json"),
    }


def run_ir(public: VisibleArchiveInput, binding, client):
    """All algorithm decisions are delegated to the existing v0.1/v0.2 stages."""
    if not isinstance(public, VisibleArchiveInput):
        raise TypeError("Study 4 IR requires the strict visible-only archive input")
    config = _config()
    if config.model_tag != binding.exact_tag:
        raise ValueError("Unfrozen model tag")
    state = bridge_to_v01_visible_state(public)
    count, plausible, hypothesis = infer(state, config)
    info = {"candidate_count": count, "plausible_count": plausible}
    if hypothesis is None:
        return {**info, "status": "NO_CANDIDATE", "active_ids": list(state.visible_artifact_version_ids)}
    if hypothesis.validation_mode is not ValidationMode.LOCAL:
        raise ValueError("Cross-generation Study 4 replay is outside this codec")
    adapter = ArchiveCodec()
    repetitions = replay(public, state, hypothesis, adapter, binding, client, config)
    decision = decide_counterfactual_evidence(repetitions)
    info.update(hypothesis=hypothesis.model_dump(mode="json"), decision=decision.model_dump(mode="json"),
                repetitions=[item.model_dump(mode="json") for item in repetitions])
    if not decision.valid_repetitions:
        return {**info, "status": "FAILED_REPLAY", "active_ids": None}
    result = repair(state, decision, adapter, client)
    return {**info, "status": "COMPLETED" if decision.invalid_run_count == 0 else "PARTIAL_REPLAY",
            "active_ids": result["projection"]["active_artifact_ids"], **result}

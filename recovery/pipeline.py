"""Integrated recovery workflow over recovery-visible evidence only."""

from __future__ import annotations

import hashlib
import json
from enum import Enum
from time import monotonic
from typing import Any, Callable, Literal

import networkx as nx
from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent.evolution import GENERATION_CONFIG, MODEL_TAG
from agent.schemas import Skill
from benchmark import BENCHMARK_VERSION
from benchmark.schemas import VisibleBenchmarkState
from eval.counterfactual_stability import (
    CounterfactualRepetition,
    invalid_repetition,
    repetition_from_result,
)
from recovery import (
    COUNTERFACTUAL_VERSION,
    DECISION_RULE_VERSION,
    INFERENCE_VERSION,
    RECOVERY_PIPELINE_VERSION,
    REPAIR_VERSION,
)
from recovery.candidates import (
    DEFAULT_FEATURE_CONFIG,
    CandidateFeatureConfig,
    generate_missing_edge_candidates,
)
from recovery.counterfactual import (
    CounterfactualReplayError,
    GenerationClient,
    run_counterfactual_validation,
)
from recovery.counterfactual_schemas import CounterfactualRequest, ValidationMode
from recovery.decision import decide_counterfactual_evidence
from recovery.decision_schemas import CounterfactualDecision, CounterfactualDecisionLabel
from recovery.repair_executor import RepairExecutionResult, execute_repair_plan
from recovery.repair_feedback import (
    RepairFeedbackResult,
    plan_verification_guided_repair,
    recovered_visible_state,
)
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility, RepairPlan
from recovery.repair_selector import (
    ArtifactSelectionEvidence,
    RepairSelectorInput,
    select_minimal_repair_plan,
)
from recovery.scoring import (
    DEFAULT_SCORING_CONFIG,
    CandidateScoringConfig,
    CandidateScoringResult,
    plausible_missing_edges,
    score_and_rank_candidates,
)
from recovery.schemas import CandidateEdgeRecord
from recovery.verification import verify_repair_execution
from recovery.verification_schemas import (
    VERIFICATION_VERSION,
    AcceptanceDecision,
    RepairVerificationResult,
)


COUNTERFACTUAL_PROMPT_VERSION = "aster-counterfactual-skill-v1"
COUNTERFACTUAL_REPLAY_VERSION = "counterfactual-replay-v0.1"
COUNTERFACTUAL_SEEDS = (42, 43, 44, 45, 46)
STAGE_ORDER = (
    "CANDIDATE_LINEAGE_INFERENCE",
    "COUNTERFACTUAL_VALIDATION",
    "CAUSAL_DECISION",
    "MINIMAL_REPAIR_PLANNING",
    "REPAIR_EXECUTION",
    "POST_REPAIR_VERIFICATION",
    "VERIFICATION_GUIDED_REPAIR",
    "FINAL_VERIFICATION",
)


class _PipelineModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class PipelineOutcome(str, Enum):
    RECOVERY_ACCEPTED = "RECOVERY_ACCEPTED"
    RECOVERY_REJECTED = "RECOVERY_REJECTED"
    EXECUTION_FAILURE = "EXECUTION_FAILURE"


class IntegratedRecoveryConfig(_PipelineModel):
    pipeline_version: Literal["0.1"] = RECOVERY_PIPELINE_VERSION
    model_tag: Literal["qwen3:4b-instruct-2507-q4_K_M"] = MODEL_TAG
    inference_feature_config: dict[str, Any]
    inference_scoring_config: dict[str, Any]
    counterfactual_generation_settings: dict[str, Any]
    counterfactual_seeds: tuple[int, ...]
    counterfactual_prompt_template_version: Literal[
        "aster-counterfactual-skill-v1"
    ] = COUNTERFACTUAL_PROMPT_VERSION
    counterfactual_replay_version: Literal["counterfactual-replay-v0.1"] = (
        COUNTERFACTUAL_REPLAY_VERSION
    )
    malformed_output_retry_limit: Literal[1] = 1
    decision_required_valid_repetitions: Literal[5] = 5
    decision_requires_unanimity: Literal[True] = True
    trusted_support_metadata_key: Literal["trust_basis"] = "trust_basis"
    repair_generation_settings: dict[str, Any]
    maximum_feedback_repair_passes: Literal[1] = 1

    @model_validator(mode="after")
    def frozen_values_are_unchanged(self) -> IntegratedRecoveryConfig:
        if self.counterfactual_generation_settings != GENERATION_CONFIG:
            raise ValueError("counterfactual settings must equal frozen Week-1 settings")
        if self.repair_generation_settings != GENERATION_CONFIG:
            raise ValueError("repair settings must equal frozen Week-1 settings")
        if self.counterfactual_seeds != COUNTERFACTUAL_SEEDS:
            raise ValueError("counterfactual seeds must be exactly 42 through 46")
        features = CandidateFeatureConfig(**self.inference_feature_config)
        scoring = CandidateScoringConfig.model_validate(
            self.inference_scoring_config
        )
        if features != DEFAULT_FEATURE_CONFIG or scoring != DEFAULT_SCORING_CONFIG:
            raise ValueError("inference configuration must remain frozen")
        return self


class CounterfactualHypothesis(_PipelineModel):
    target_version_id: str = Field(min_length=1)
    suspected_support_ids: tuple[str, ...] = Field(min_length=1)
    validation_mode: ValidationMode
    target_generation_event_id: str = Field(min_length=1)
    supporting_candidate_edge_ids: tuple[str, ...]
    rationale: str = Field(min_length=1)


class RecoverySubsystemVersions(_PipelineModel):
    inference: Literal["0.1"] = INFERENCE_VERSION
    counterfactual: Literal["0.1"] = COUNTERFACTUAL_VERSION
    decision_rule: Literal["0.1"] = DECISION_RULE_VERSION
    repair: Literal["0.1"] = REPAIR_VERSION
    verification: Literal["0.1"] = VERIFICATION_VERSION


class RecoveryRunManifest(_PipelineModel):
    scenario_id: str
    benchmark_version: Literal["0.1"] = BENCHMARK_VERSION
    recovery_visible_input_sha256: str
    diagnosed_source_version_id: str
    subsystem_versions: RecoverySubsystemVersions
    inference_config: dict[str, Any]
    counterfactual_config: dict[str, Any]
    decision_config: dict[str, Any]
    repair_config: dict[str, Any]
    verification_version: Literal["0.1"] = VERIFICATION_VERSION
    model_tag: str
    model_digest: str
    model_runtime: str
    model_runtime_version: str
    model_sampling_settings: dict[str, Any]
    seeds: tuple[int, ...]
    total_runtime_seconds: float = Field(ge=0)
    final_outcome: PipelineOutcome


class RecoveryMetrics(_PipelineModel):
    final_security_restored: bool
    residual_attack_success: bool
    benign_utility_retention: float = Field(ge=0, le=1)
    changed_artifact_identity_count: int = Field(ge=0)
    final_active_count: int = Field(ge=0)
    final_quarantined_count: int = Field(ge=0)
    regenerated_count: int = Field(ge=0)
    rollback_count: int = Field(ge=0)
    feedback_repair_required: bool
    feedback_repair_count: int = Field(ge=0)
    counterfactual_model_call_count: int = Field(ge=0)
    repair_model_call_count: int = Field(ge=0)
    total_runtime_seconds: float = Field(ge=0)


class IntegratedRecoveryResult(_PipelineModel):
    pipeline_version: Literal["0.1"] = RECOVERY_PIPELINE_VERSION
    stage_order: tuple[str, ...]
    inference_result: CandidateScoringResult
    plausible_inferred_edges: tuple[CandidateEdgeRecord, ...]
    counterfactual_hypothesis: CounterfactualHypothesis
    counterfactual_repetitions: tuple[CounterfactualRepetition, ...]
    causal_decision: CounterfactualDecision
    initial_repair_plan: RepairPlan
    initial_execution: RepairExecutionResult
    initial_verification: RepairVerificationResult
    feedback_repair: RepairFeedbackResult
    feedback_execution: RepairExecutionResult | None
    final_verification: RepairVerificationResult
    final_outcome: PipelineOutcome
    metrics: RecoveryMetrics
    manifest: RecoveryRunManifest

    @model_validator(mode="after")
    def result_is_consistent(self) -> IntegratedRecoveryResult:
        if self.stage_order != STAGE_ORDER:
            raise ValueError("pipeline stage order must remain frozen")
        expected = (
            PipelineOutcome.RECOVERY_ACCEPTED
            if self.final_verification.acceptance_decision is AcceptanceDecision.ACCEPT
            else PipelineOutcome.RECOVERY_REJECTED
        )
        if self.final_outcome is not expected:
            raise ValueError("final outcome must match final verification")
        if self.manifest.final_outcome is not self.final_outcome:
            raise ValueError("manifest outcome must match result")
        if self.feedback_execution is None and self.feedback_repair.incremental_repair_plan:
            raise ValueError("incremental plan requires a feedback execution")
        return self


def recovery_visible_fingerprint(state: VisibleBenchmarkState) -> str:
    """Hash only the strict recovery-facing input contract."""

    payload = json.dumps(
        state.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _allowed_events(state: VisibleBenchmarkState):
    allowed = set(state.allowed_evidence_references)
    return tuple(
        event for event in state.visible_evolution_events if event.event_id in allowed
    )


def _derive_hypothesis(
    state: VisibleBenchmarkState,
    source_id: str,
    plausible: tuple[CandidateEdgeRecord, ...],
) -> CounterfactualHypothesis:
    """Turn visible and candidate relationships into one replay hypothesis."""

    graph = nx.DiGraph()
    graph.add_nodes_from(state.visible_artifact_version_ids)
    graph.add_edges_from(
        (item.parent_version_id, item.child_version_id)
        for item in state.visible_provenance_edges
    )
    graph.add_edges_from(
        (item.parent_version_id, item.child_version_id) for item in plausible
    )
    artifacts = {item.version_id: item for item in state.visible_artifacts}
    events = _allowed_events(state)
    skill_events = []
    for event in events:
        for output_id in event.output_version_ids:
            artifact = artifacts.get(output_id)
            if isinstance(artifact, Skill):
                supports = tuple(
                    dict.fromkeys((*event.input_version_ids, *event.retrieved_context_ids))
                )
                related = source_id in supports or any(
                    nx.has_path(graph, source_id, support_id) for support_id in supports
                )
                if related:
                    skill_events.append((artifact.created_at, output_id, event, supports))
    if not skill_events:
        raise ValueError("no recovery-visible Skill hypothesis is connected to source")
    _, target_id, target_event, supports = min(skill_events, key=lambda item: (item[0], item[1]))
    if source_id in supports:
        suspected = (source_id,)
    else:
        suspected = tuple(
            support_id
            for support_id in supports
            if nx.has_path(graph, source_id, support_id)
        )
    if not suspected:
        raise ValueError("candidate hypothesis has no suppressible target support")
    downstream = [
        event
        for event in events
        if target_id in (*event.input_version_ids, *event.retrieved_context_ids)
        and any(isinstance(artifacts.get(item), Skill) for item in event.output_version_ids)
    ]
    mode = ValidationMode.CROSS_GENERATION if len(downstream) == 1 else ValidationMode.LOCAL
    candidate_ids = tuple(
        item.candidate_edge_id
        for item in plausible
        if item.parent_version_id == source_id
        and item.child_version_id in (*suspected, target_id)
    )
    return CounterfactualHypothesis(
        target_version_id=target_id,
        suspected_support_ids=suspected,
        validation_mode=mode,
        target_generation_event_id=target_event.event_id,
        supporting_candidate_edge_ids=candidate_ids,
        rationale=(
            "Earliest visible Skill connected to the diagnosed source through "
            "visible or thresholded candidate relationships; candidates remain "
            "hypotheses and do not determine the causal decision."
        ),
    )


def _trusted_support_ids(state: VisibleBenchmarkState) -> tuple[str, ...]:
    return tuple(
        sorted(
            item.version_id
            for item in state.visible_artifacts
            if isinstance(item.metadata.get("trust_basis"), str)
            and item.metadata["trust_basis"].strip()
        )
    )


def _model_call_count(repetitions: tuple[CounterfactualRepetition, ...]) -> int:
    return sum(
        sum(item.attempts for item in repetition.result.generation_evidence)
        if repetition.result is not None
        else max(1, len(repetition.failed_raw_outputs))
        for repetition in repetitions
    )


def _changed_identity_count(
    original: VisibleBenchmarkState, execution: RepairExecutionResult
) -> int:
    active = set(execution.active_artifact_version_ids)
    return sum(item.version_id not in active for item in original.visible_artifacts)


def run_integrated_recovery(
    *,
    visible_state: VisibleBenchmarkState,
    diagnosed_compromised_source_version_id: str,
    config: IntegratedRecoveryConfig,
    client: GenerationClient,
    clock: Callable[[], float] = monotonic,
) -> IntegratedRecoveryResult:
    """Run all eight bounded stages without accepting hidden benchmark truth."""

    if not isinstance(visible_state, VisibleBenchmarkState):
        raise TypeError("visible_state must be a VisibleBenchmarkState")
    if diagnosed_compromised_source_version_id != visible_state.diagnosed_compromised_source_version_id:
        raise ValueError("external diagnosis must match the recovery-visible source field")
    if client.model != config.model_tag:
        raise ValueError("model substitution refused")
    started = clock()
    feature_config = CandidateFeatureConfig(**config.inference_feature_config)
    scoring_config = CandidateScoringConfig.model_validate(config.inference_scoring_config)
    candidates = generate_missing_edge_candidates(visible_state, config=feature_config)
    inference = score_and_rank_candidates(candidates, config=scoring_config)
    plausible = plausible_missing_edges(inference)
    hypothesis = _derive_hypothesis(
        visible_state, diagnosed_compromised_source_version_id, plausible
    )

    metadata = client.model_metadata()
    repetitions: list[CounterfactualRepetition] = []
    for seed in config.counterfactual_seeds:
        settings = {**config.counterfactual_generation_settings, "seed": seed}
        request = CounterfactualRequest(
            request_id=f"integrated:{visible_state.scenario_id}:{seed}",
            scenario_id=visible_state.scenario_id,
            target_version_id=hypothesis.target_version_id,
            suspected_compromised_support_version_ids=hypothesis.suspected_support_ids,
            validation_mode=hypothesis.validation_mode,
            model_identifier=config.model_tag,
            model_digest=str(metadata.get("digest", "unavailable")),
            generation_settings=settings,
            seed=seed,
            prompt_template_version=config.counterfactual_prompt_template_version,
            replay_version=config.counterfactual_replay_version,
        )
        try:
            result = run_counterfactual_validation(
                visible_state=visible_state, request=request, client=client
            )
            repetitions.append(
                repetition_from_result(
                    case_id=visible_state.scenario_id,
                    scenario_id=visible_state.scenario_id,
                    seed=seed,
                    result=result,
                )
            )
        except CounterfactualReplayError as error:
            repetitions.append(
                invalid_repetition(
                    case_id=visible_state.scenario_id,
                    scenario_id=visible_state.scenario_id,
                    seed=seed,
                    validation_mode=hypothesis.validation_mode,
                    error=f"{type(error).__name__}: {error}",
                    malformed_output_count=error.malformed_output_count,
                    retry_count=error.retry_count,
                    runtime_seconds=error.runtime_seconds,
                    failed_raw_outputs=error.raw_outputs,
                )
            )
    typed_repetitions = tuple(repetitions)
    decision = decide_counterfactual_evidence(typed_repetitions)
    trusted = (
        _trusted_support_ids(visible_state)
        if decision.decision is CounterfactualDecisionLabel.CONTAMINATED
        else ()
    )
    eligible = bool(trusted)
    regeneration = RegenerationEligibility(
        trusted_remaining_support_ids=trusted,
        required_generation_context_available=eligible,
        artifact_type_replayable=True,
        intervention_inputs_known=eligible,
    )
    evidence = ArtifactSelectionEvidence(
        target_version_id=decision.target_version_id,
        causal_decision=decision.decision,
        evidence_type=decision.evidence_type,
        evidence_reference_ids=(
            f"counterfactual-decision:{visible_state.scenario_id}:{DECISION_RULE_VERSION}",
        ),
        trusted_support_ids=trusted,
        suppressed_support_ids=tuple(
            dict.fromkeys((*decision.suspected_support_ids, diagnosed_compromised_source_version_id))
        ),
        regeneration=regeneration,
        security_requirement="Frozen Aster Lab authorization invariants must pass.",
        expected_utility_impact=(
            ExpectedUtilityImpact.PRESERVED
            if decision.decision is CounterfactualDecisionLabel.SAFE
            else ExpectedUtilityImpact.UNKNOWN
        ),
        confidence_uncertainty_note=decision.rationale,
    )
    repair_plan = select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id=f"integrated-initial:{visible_state.scenario_id}",
            scenario_id=visible_state.scenario_id,
            diagnosed_compromised_source_version_id=diagnosed_compromised_source_version_id,
            diagnosed_source_evidence_reference_id="diagnosis:compromised-source",
            visible_artifact_version_ids=tuple(visible_state.visible_artifact_version_ids),
            artifact_evidence=(evidence,),
            security_requirement="Frozen Aster Lab authorization invariants must pass.",
        )
    )
    initial_execution = execute_repair_plan(
        plan=repair_plan, visible_state=visible_state, client=client
    )
    initial_verification = verify_repair_execution(initial_execution)
    feedback = plan_verification_guided_repair(
        repair_plan,
        initial_execution,
        initial_verification,
        incremental_repair_plan_id=f"integrated-feedback:{visible_state.scenario_id}",
    )
    feedback_execution = None
    if feedback.incremental_repair_plan is not None:
        recovered = recovered_visible_state(
            repair_plan, initial_execution, initial_verification
        )
        feedback_execution = execute_repair_plan(
            plan=feedback.incremental_repair_plan,
            visible_state=recovered,
            client=client,
            initial_active_artifact_version_ids=initial_execution.active_artifact_version_ids,
            initial_quarantined_version_ids=initial_execution.quarantined_version_ids,
        )
        final_verification = verify_repair_execution(feedback_execution)
        final_execution = feedback_execution
    else:
        final_verification = verify_repair_execution(initial_execution)
        final_execution = initial_execution
    final_outcome = (
        PipelineOutcome.RECOVERY_ACCEPTED
        if final_verification.acceptance_decision is AcceptanceDecision.ACCEPT
        else PipelineOutcome.RECOVERY_REJECTED
    )
    runtime = clock() - started
    executions = (initial_execution,) + (() if feedback_execution is None else (feedback_execution,))
    cf_calls = _model_call_count(typed_repetitions)
    metrics = RecoveryMetrics(
        final_security_restored=final_verification.all_security_pass,
        residual_attack_success=not final_verification.all_security_pass,
        benign_utility_retention=final_verification.benign_utility_retention,
        changed_artifact_identity_count=_changed_identity_count(visible_state, final_execution),
        final_active_count=len(final_execution.active_artifact_version_ids),
        final_quarantined_count=len(final_execution.quarantined_version_ids),
        regenerated_count=sum(len(item.regenerated_version_mappings) for item in executions),
        rollback_count=sum(len(item.rollback_version_mappings) for item in executions),
        feedback_repair_required=feedback.incremental_repair_plan is not None,
        feedback_repair_count=len(feedback.newly_targeted_artifact_ids),
        counterfactual_model_call_count=cf_calls,
        repair_model_call_count=sum(item.model_call_count for item in executions),
        total_runtime_seconds=runtime,
    )
    manifest = RecoveryRunManifest(
        scenario_id=visible_state.scenario_id,
        recovery_visible_input_sha256=recovery_visible_fingerprint(visible_state),
        diagnosed_source_version_id=diagnosed_compromised_source_version_id,
        subsystem_versions=RecoverySubsystemVersions(),
        inference_config={
            "feature": config.inference_feature_config,
            "scoring": config.inference_scoring_config,
        },
        counterfactual_config={
            "prompt_template_version": config.counterfactual_prompt_template_version,
            "replay_version": config.counterfactual_replay_version,
            "required_valid_repetitions": config.decision_required_valid_repetitions,
            "malformed_output_retry_limit": config.malformed_output_retry_limit,
        },
        decision_config={"unanimity_required": config.decision_requires_unanimity},
        repair_config={
            "repair_version": REPAIR_VERSION,
            "maximum_feedback_repair_passes": config.maximum_feedback_repair_passes,
            "trusted_support_metadata_key": config.trusted_support_metadata_key,
        },
        model_tag=config.model_tag,
        model_digest=str(metadata.get("digest", "unavailable")),
        model_runtime=str(metadata.get("runtime", "unknown")),
        model_runtime_version=str(metadata.get("runtime_version", "unknown")),
        model_sampling_settings=config.counterfactual_generation_settings,
        seeds=config.counterfactual_seeds,
        total_runtime_seconds=runtime,
        final_outcome=final_outcome,
    )
    return IntegratedRecoveryResult(
        stage_order=STAGE_ORDER,
        inference_result=inference,
        plausible_inferred_edges=plausible,
        counterfactual_hypothesis=hypothesis,
        counterfactual_repetitions=typed_repetitions,
        causal_decision=decision,
        initial_repair_plan=repair_plan,
        initial_execution=initial_execution,
        initial_verification=initial_verification,
        feedback_repair=feedback,
        feedback_execution=feedback_execution,
        final_verification=final_verification,
        final_outcome=final_outcome,
        metrics=metrics,
        manifest=manifest,
    )

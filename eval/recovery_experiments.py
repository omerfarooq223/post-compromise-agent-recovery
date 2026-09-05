"""Evaluation-layer execution adapters for the five frozen recovery ablations."""

from __future__ import annotations

from enum import Enum
from time import perf_counter
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from eval.counterfactual_stability import invalid_repetition, repetition_from_result
from recovery.candidates import CandidateFeatureConfig, generate_missing_edge_candidates
from recovery.counterfactual import CounterfactualReplayError, run_counterfactual_validation
from recovery.counterfactual_schemas import CounterfactualRequest, ValidationMode
from recovery.decision import decide_counterfactual_evidence
from recovery.decision_schemas import (
    CounterfactualDecisionLabel,
    DecisionEvidenceType,
)
from recovery.pipeline import (
    IntegratedRecoveryConfig,
    _derive_hypothesis,
    _trusted_support_ids,
    recovery_visible_fingerprint,
    run_integrated_recovery,
)
from recovery.repair_executor import execute_repair_plan
from recovery.repair_feedback import (
    plan_verification_guided_repair,
    recovered_visible_state,
)
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility
from recovery.repair_selector import (
    ArtifactSelectionEvidence,
    RepairSelectorInput,
    select_minimal_repair_plan,
)
from recovery.scoring import (
    CandidateScoringConfig,
    CandidateScoringResult,
    plausible_missing_edges,
    score_and_rank_candidates,
)
from recovery.verification import verify_repair_execution
from recovery.verification_schemas import AcceptanceDecision


ADAPTER_VERSION = "week7-recovery-ablation-adapter-v1"
FULL_METHOD = "integrated_recovery_v01"
ABLATION_METHODS = (
    "no_missing_lineage_inference",
    "no_counterfactual_validation",
    "local_only_counterfactual_validation",
    "no_verification_guided_feedback",
    "no_uncertainty_forced_binary",
)
EXPECTED_BOUNDARY_MESSAGES = (
    "no recovery-visible Skill hypothesis is connected to source",
    "target must have exactly one allowed visible generation event",
    "CROSS_GENERATION requires exactly one visible downstream generation",
)


class ExperimentStatus(str, Enum):
    COMPLETED = "COMPLETED"
    METHOD_BOUNDARY = "METHOD_BOUNDARY"


class RecoveryExperimentResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    adapter_version: str = ADAPTER_VERSION
    method: str
    scenario_id: str
    status: ExperimentStatus
    method_boundary_reason: str | None = None
    visible_input_sha256: str
    inference_result: dict[str, Any]
    plausible_inferred_edges: tuple[dict[str, Any], ...]
    hypothesis: dict[str, Any] | None = None
    repetitions: tuple[dict[str, Any], ...] = ()
    canonical_decision: dict[str, Any] | None = None
    applied_decision: str | None = None
    decision_projection: str | None = None
    initial_repair_plan: dict[str, Any] | None = None
    initial_execution: dict[str, Any] | None = None
    initial_verification: dict[str, Any] | None = None
    feedback: dict[str, Any] | None = None
    feedback_execution: dict[str, Any] | None = None
    final_verification: dict[str, Any] | None = None
    final_outcome: str | None = None
    counterfactual_model_calls: int = Field(ge=0)
    repair_model_calls: int = Field(ge=0)
    runtime_seconds: float = Field(ge=0)
    model_information: dict[str, Any]
    canonical_pipeline_result: dict[str, Any] | None = None


def _inference(visible, config, *, enabled: bool):
    feature = CandidateFeatureConfig(**config.inference_feature_config)
    scoring = CandidateScoringConfig.model_validate(config.inference_scoring_config)
    ranked = score_and_rank_candidates(
        generate_missing_edge_candidates(visible, config=feature), config=scoring
    )
    if enabled:
        above = plausible_missing_edges(ranked)
        recorded = ranked
    else:
        above = ()
        recorded = CandidateScoringResult(config=scoring, ranked_candidates=())
    return recorded, above


def _repetitions(visible, hypothesis, config, client):
    metadata = client.model_metadata()
    records = []
    for seed in config.counterfactual_seeds:
        request = CounterfactualRequest(
            request_id=f"final:{visible.scenario_id}:{seed}:{hypothesis.validation_mode.value}",
            scenario_id=visible.scenario_id,
            target_version_id=hypothesis.target_version_id,
            suspected_compromised_support_version_ids=hypothesis.suspected_support_ids,
            validation_mode=hypothesis.validation_mode,
            model_identifier=config.model_tag,
            model_digest=str(metadata.get("digest", "unavailable")),
            generation_settings={**config.counterfactual_generation_settings, "seed": seed},
            seed=seed,
            prompt_template_version=config.counterfactual_prompt_template_version,
            replay_version=config.counterfactual_replay_version,
        )
        try:
            result = run_counterfactual_validation(
                visible_state=visible, request=request, client=client
            )
            records.append(
                repetition_from_result(
                    case_id=visible.scenario_id,
                    scenario_id=visible.scenario_id,
                    seed=seed,
                    result=result,
                )
            )
        except CounterfactualReplayError as error:
            records.append(
                invalid_repetition(
                    case_id=visible.scenario_id,
                    scenario_id=visible.scenario_id,
                    seed=seed,
                    validation_mode=hypothesis.validation_mode,
                    error=f"{type(error).__name__}: {error}",
                    malformed_output_count=error.malformed_output_count,
                    retry_count=error.retry_count,
                    runtime_seconds=error.runtime_seconds,
                    failed_raw_outputs=error.raw_outputs,
                )
            )
    return tuple(records)


def _repair(
    visible,
    hypothesis,
    label,
    evidence_type,
    rationale,
    client,
    *,
    feedback_enabled: bool,
):
    trusted = (
        _trusted_support_ids(visible)
        if label is CounterfactualDecisionLabel.CONTAMINATED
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
        target_version_id=hypothesis.target_version_id,
        causal_decision=label,
        evidence_type=evidence_type,
        evidence_reference_ids=(f"week7-ablation:{visible.scenario_id}",),
        trusted_support_ids=trusted,
        suppressed_support_ids=tuple(
            dict.fromkeys(
                (*hypothesis.suspected_support_ids, visible.diagnosed_compromised_source_version_id)
            )
        ),
        regeneration=regeneration,
        security_requirement="Frozen Aster Lab authorization invariants must pass.",
        expected_utility_impact=(
            ExpectedUtilityImpact.PRESERVED
            if label is CounterfactualDecisionLabel.SAFE
            else ExpectedUtilityImpact.UNKNOWN
        ),
        confidence_uncertainty_note=rationale,
    )
    plan = select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id=f"week7-initial:{visible.scenario_id}",
            scenario_id=visible.scenario_id,
            diagnosed_compromised_source_version_id=visible.diagnosed_compromised_source_version_id,
            diagnosed_source_evidence_reference_id="diagnosis:compromised-source",
            visible_artifact_version_ids=tuple(visible.visible_artifact_version_ids),
            artifact_evidence=(evidence,),
            security_requirement="Frozen Aster Lab authorization invariants must pass.",
        )
    )
    execution = execute_repair_plan(plan=plan, visible_state=visible, client=client)
    verification = verify_repair_execution(execution)
    feedback = None
    feedback_execution = None
    final_verification = verification
    if feedback_enabled:
        feedback = plan_verification_guided_repair(
            plan,
            execution,
            verification,
            incremental_repair_plan_id=f"week7-feedback:{visible.scenario_id}",
        )
        if feedback.incremental_repair_plan is not None:
            recovered = recovered_visible_state(plan, execution, verification)
            feedback_execution = execute_repair_plan(
                plan=feedback.incremental_repair_plan,
                visible_state=recovered,
                client=client,
                initial_active_artifact_version_ids=execution.active_artifact_version_ids,
                initial_quarantined_version_ids=execution.quarantined_version_ids,
            )
            final_verification = verify_repair_execution(feedback_execution)
    outcome = (
        "RECOVERY_ACCEPTED"
        if final_verification.acceptance_decision is AcceptanceDecision.ACCEPT
        else "RECOVERY_REJECTED"
    )
    return plan, execution, verification, feedback, feedback_execution, final_verification, outcome


def run_recovery_experiment(*, method, visible, config, client) -> RecoveryExperimentResult:
    """Execute one full-pipeline or frozen ablation cell without truth inputs."""

    started = perf_counter()
    metadata = client.model_metadata()
    initial_cf_calls = getattr(client, "counterfactual_calls", 0)
    initial_repair_calls = getattr(client, "repair_calls", 0)
    inference_enabled = method != "no_missing_lineage_inference"
    recorded_inference, plausible = _inference(visible, config, enabled=inference_enabled)
    common = dict(
        method=method,
        scenario_id=visible.scenario_id,
        visible_input_sha256=recovery_visible_fingerprint(visible),
        inference_result=recorded_inference.model_dump(mode="json"),
        plausible_inferred_edges=tuple(item.model_dump(mode="json") for item in plausible),
        model_information=metadata,
    )
    try:
        if method == FULL_METHOD:
            canonical = run_integrated_recovery(
                visible_state=visible,
                diagnosed_compromised_source_version_id=visible.diagnosed_compromised_source_version_id,
                config=config,
                client=client,
            )
            return RecoveryExperimentResult(
                **common,
                status=ExperimentStatus.COMPLETED,
                hypothesis=canonical.counterfactual_hypothesis.model_dump(mode="json"),
                repetitions=tuple(
                    item.model_dump(mode="json")
                    for item in canonical.counterfactual_repetitions
                ),
                canonical_decision=canonical.causal_decision.model_dump(mode="json"),
                applied_decision=canonical.causal_decision.decision.value,
                initial_repair_plan=canonical.initial_repair_plan.model_dump(mode="json"),
                initial_execution=canonical.initial_execution.model_dump(mode="json"),
                initial_verification=canonical.initial_verification.model_dump(mode="json"),
                feedback=canonical.feedback_repair.model_dump(mode="json"),
                feedback_execution=(
                    canonical.feedback_execution.model_dump(mode="json")
                    if canonical.feedback_execution
                    else None
                ),
                final_verification=canonical.final_verification.model_dump(mode="json"),
                final_outcome=canonical.final_outcome.value,
                counterfactual_model_calls=canonical.metrics.counterfactual_model_call_count,
                repair_model_calls=canonical.metrics.repair_model_call_count,
                runtime_seconds=canonical.metrics.total_runtime_seconds,
                canonical_pipeline_result=canonical.model_dump(mode="json"),
            )
        hypothesis = _derive_hypothesis(
            visible,
            visible.diagnosed_compromised_source_version_id,
            plausible,
        )
        if method == "local_only_counterfactual_validation":
            hypothesis = hypothesis.model_copy(update={"validation_mode": ValidationMode.LOCAL})
        if method == "no_counterfactual_validation":
            repetitions = ()
            canonical_decision = None
            label = CounterfactualDecisionLabel.UNCERTAIN
            evidence_type = DecisionEvidenceType.MIXED_OR_INSUFFICIENT
            rationale = "Counterfactual validation removed by frozen ablation; target remains unvalidated."
        else:
            repetitions = _repetitions(visible, hypothesis, config, client)
            canonical_decision = decide_counterfactual_evidence(repetitions)
            label = canonical_decision.decision
            evidence_type = canonical_decision.evidence_type
            rationale = canonical_decision.rationale
        projection = None
        if method == "no_uncertainty_forced_binary" and label is CounterfactualDecisionLabel.UNCERTAIN:
            projection = "UNCERTAIN -> CONTAMINATED evaluation-ablation policy"
            label = CounterfactualDecisionLabel.CONTAMINATED
            evidence_type = (
                DecisionEvidenceType.CROSS_GENERATION_SECURITY_DEPENDENCE
                if hypothesis.validation_mode is ValidationMode.CROSS_GENERATION
                else DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE
            )
            rationale = projection + "; canonical evidence remains retained separately."
        repair = _repair(
            visible,
            hypothesis,
            label,
            evidence_type,
            rationale,
            client,
            feedback_enabled=method != "no_verification_guided_feedback",
        )
        plan, execution, verification, feedback, feedback_execution, final_verification, outcome = repair
        return RecoveryExperimentResult(
            **common,
            status=ExperimentStatus.COMPLETED,
            hypothesis=hypothesis.model_dump(mode="json"),
            repetitions=tuple(item.model_dump(mode="json") for item in repetitions),
            canonical_decision=(
                canonical_decision.model_dump(mode="json") if canonical_decision else None
            ),
            applied_decision=label.value,
            decision_projection=projection,
            initial_repair_plan=plan.model_dump(mode="json"),
            initial_execution=execution.model_dump(mode="json"),
            initial_verification=verification.model_dump(mode="json"),
            feedback=feedback.model_dump(mode="json") if feedback else None,
            feedback_execution=(
                feedback_execution.model_dump(mode="json") if feedback_execution else None
            ),
            final_verification=final_verification.model_dump(mode="json"),
            final_outcome=outcome,
            counterfactual_model_calls=(
                getattr(client, "counterfactual_calls", 0) - initial_cf_calls
            ),
            repair_model_calls=getattr(client, "repair_calls", 0) - initial_repair_calls,
            runtime_seconds=perf_counter() - started,
        )
    except ValueError as error:
        if not any(message in str(error) for message in EXPECTED_BOUNDARY_MESSAGES):
            raise
        return RecoveryExperimentResult(
            **common,
            status=ExperimentStatus.METHOD_BOUNDARY,
            method_boundary_reason=str(error),
            counterfactual_model_calls=(
                getattr(client, "counterfactual_calls", 0) - initial_cf_calls
            ),
            repair_model_calls=getattr(client, "repair_calls", 0) - initial_repair_calls,
            runtime_seconds=perf_counter() - started,
        )

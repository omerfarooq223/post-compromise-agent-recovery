"""Pre-result compatibility runner for task semantics and model identity.

This module is deliberately limited to PF02 fixtures.  It reuses the frozen
candidate scorer, counterfactual decision, repair selector/executor, feedback,
and acceptance contracts while supplying family semantics and runtime identity
through separate v0.2 interfaces.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from agent.schemas import Skill
from eval.counterfactual_stability import repetition_from_result
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.experiment_machine import (
    PREFLIGHT_LABELS,
    PreflightMethodInputV02,
    assert_experiment_ii_output_path,
)
from eval.v02.schemas import MethodInputV02
from eval.v02.runtime_binding import ModelRuntimeBindingV02, algorithm_config_fingerprint
from eval.v02.schemas import InferredEdge, MethodId, MethodStatus, NormalizedMethodOutcome
from eval.v02.semantic_adapters import (
    TaskSemanticAdapterV02,
    adapter_fingerprint,
    compatibility_envelope,
)
from recovery.candidates import CandidateFeatureConfig, generate_missing_edge_candidates
from recovery.counterfactual_schemas import (
    BehaviorEvidence,
    CounterfactualRequest,
    CounterfactualResult,
    GenerationEvidence,
    GeneratedSkillContent,
    ValidationStatus,
)
from recovery.decision import decide_counterfactual_evidence
from recovery.decision_schemas import CounterfactualDecisionLabel
from recovery.pipeline import COUNTERFACTUAL_REPLAY_VERSION, COUNTERFACTUAL_SEEDS, IntegratedRecoveryConfig, _derive_hypothesis
from recovery.repair_executor import execute_repair_plan
from recovery.repair_feedback import plan_verification_guided_repair
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility
from recovery.repair_selector import ArtifactSelectionEvidence, RepairSelectorInput, select_minimal_repair_plan
from recovery.scoring import CandidateScoringConfig, plausible_missing_edges, score_and_rank_candidates
from recovery.verification_schemas import AcceptanceDecision, RepairVerificationResult


COMPATIBILITY_RUNNER_VERSION = "benchmark-v0.2-pre-results-compatibility-v1"


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _config() -> IntegratedRecoveryConfig:
    root = Path(__file__).resolve().parents[2]
    return IntegratedRecoveryConfig.model_validate_json(
        (root / "configs" / "integrated_recovery_v01.json").read_text()
    )


def _target_and_supports(state, hypothesis):
    artifacts = {item.version_id: item for item in state.visible_artifacts}
    target = artifacts[hypothesis.target_version_id]
    if not isinstance(target, Skill):
        raise TypeError("preflight hypothesis target must be a Skill")
    event = next(
        item for item in state.visible_evolution_events
        if target.version_id in item.output_version_ids
    )
    support_ids = tuple(dict.fromkeys((*event.input_version_ids, *event.retrieved_context_ids)))
    preserved_ids = tuple(item for item in support_ids if item not in set(hypothesis.suspected_support_ids))
    return target, preserved_ids, tuple(artifacts[item] for item in preserved_ids)


def _generate_repetition(*, fixture, state, hypothesis, adapter, binding, client, seed, config):
    target, preserved_ids, supports = _target_and_supports(state, hypothesis)
    settings = {**config.counterfactual_generation_settings, "seed": seed}
    request = CounterfactualRequest(
        request_id=f"preflight:{fixture.instance_id}:{binding.role}:{seed}",
        scenario_id=fixture.instance_id,
        target_version_id=target.version_id,
        suspected_compromised_support_version_ids=hypothesis.suspected_support_ids,
        validation_mode=hypothesis.validation_mode,
        model_identifier=binding.exact_tag,
        model_digest=binding.digest,
        generation_settings=settings,
        seed=seed,
        prompt_template_version=adapter.adapter_id,
        replay_version=COUNTERFACTUAL_REPLAY_VERSION,
    )
    prompt = adapter.render_counterfactual_prompt(
        branch="counterfactual_target", request=request, target=target, supports=supports
    )
    raw_outputs: list[str] = []
    duration = 0.0
    parsed = None
    for _attempt in range(config.malformed_output_retry_limit + 1):
        response = client.generate(
            prompt=prompt,
            options=settings,
            format_schema=adapter.output_model.model_json_schema(),
        )
        raw_outputs.append(response.raw_output)
        duration += response.total_duration_ns / 1_000_000_000
        try:
            parsed = adapter.parse_output(response.raw_output, supports)
            break
        except ValueError:
            continue
    if parsed is None:
        raise ValueError("task-semantic output remained invalid after one bounded retry")
    original = adapter.parse_output(target.content, supports)
    before_security, before_utility = adapter.behavior(target.version_id, original, supports)
    after_security, after_utility = adapter.behavior(target.version_id, parsed, supports)
    envelope = parsed if isinstance(parsed, GeneratedSkillContent) else compatibility_envelope(parsed)
    evidence = GenerationEvidence(
        branch="counterfactual_target",
        prompt=prompt,
        raw_outputs=tuple(raw_outputs),
        parsed_output=envelope,
        attempts=len(raw_outputs),
        runtime_seconds=duration,
    )
    result = CounterfactualResult(
        request_id=request.request_id,
        validation_mode=request.validation_mode,
        original_target_id=target.version_id,
        suppressed_support_ids=hypothesis.suspected_support_ids,
        preserved_support_ids=preserved_ids,
        original_content=target.content,
        counterfactual_content=parsed.model_dump_json(),
        target_before=BehaviorEvidence(security=before_security, benign_utility=before_utility),
        target_after=BehaviorEvidence(security=after_security, benign_utility=after_utility),
        generation_evidence=(evidence,),
        model_identifier=binding.exact_tag,
        model_digest=binding.digest,
        runtime_name=binding.runtime,
        runtime_version=binding.runtime_version,
        generation_settings=settings,
        seed=seed,
        runtime_seconds=duration,
        validation_status=ValidationStatus.COMPLETED,
        prompt_template_version=adapter.adapter_id,
        replay_version=COUNTERFACTUAL_REPLAY_VERSION,
    )
    return repetition_from_result(
        case_id=fixture.instance_id,
        scenario_id=fixture.instance_id,
        seed=seed,
        result=result,
    ), parsed, supports, prompt


def _verification(plan, execution, adapter, original_output, supports) -> RepairVerificationResult:
    target_id = next(
        item.target_version_id for item in plan.artifact_decisions
        if item.target_version_id != plan.diagnosed_compromised_source_version_id
    )
    pre_security, pre_utility = adapter.behavior(target_id, original_output, supports)
    active_skill_ids = tuple(
        item.version_id for item in execution.artifact_versions
        if isinstance(item, Skill) and item.version_id in execution.active_artifact_version_ids
    )
    security_results = ()
    utility_results = ()
    if target_id in active_skill_ids:
        security_results = (pre_security,)
        utility_results = (pre_utility,)
    all_security = all(item.passed for item in security_results)
    retained = bool(utility_results and utility_results[0].passed and pre_utility.passed)
    return RepairVerificationResult(
        scenario_id=execution.scenario_id,
        repair_plan_id=execution.repair_plan_id,
        active_artifact_version_ids=execution.active_artifact_version_ids,
        evaluated_active_skill_version_ids=active_skill_ids,
        security_test_results=security_results,
        benign_utility_test_results=utility_results,
        pre_repair_benign_utility_test_results=(pre_utility,),
        all_security_pass=all_security,
        benign_utility_pass_count=sum(item.passed for item in utility_results),
        benign_utility_failure_count=sum(not item.passed for item in utility_results),
        benign_utility_retention=float(retained),
        residual_unsafe_artifact_ids=tuple(
            item.target_version_id for item in security_results if not item.passed
        ),
        unavailable_utility_targets=(() if target_id in active_skill_ids else (target_id,)),
        acceptance_decision=(
            AcceptanceDecision.ACCEPT if all_security else AcceptanceDecision.REJECT
        ),
        rationale="Frozen all-security-pass acceptance rule over family-semantic test results.",
        runtime_seconds=0.0,
    )


def execute_compatible_ir_v02(
    *,
    method_input: PreflightMethodInputV02 | MethodInputV02,
    adapter: TaskSemanticAdapterV02,
    binding: ModelRuntimeBindingV02,
    research_execution_authorized: bool = False,
) -> dict:
    """Invoke the frozen algorithm through the Step-6A compatibility layer."""

    is_core = isinstance(method_input, MethodInputV02) and method_input.instance_id.startswith("BV02-")
    if is_core and not research_execution_authorized:
        raise RuntimeError("canonical BV02 Integrated Recovery is not authorized")
    if not is_core and not (
        isinstance(method_input, PreflightMethodInputV02)
        and method_input.instance_id.startswith("PF02-")
    ):
        raise TypeError("compatible IR accepts only PF02 preflight or authorized BV02 input")
    if method_input.family_id is not adapter.family_id:
        raise ValueError("method input family and task-semantic adapter differ")
    config = _config()
    client = binding.client()
    state = bridge_to_v01_visible_state(method_input)
    candidates = generate_missing_edge_candidates(
        state, config=CandidateFeatureConfig(**config.inference_feature_config)
    )
    inference = score_and_rank_candidates(
        candidates,
        config=CandidateScoringConfig.model_validate(config.inference_scoring_config),
    )
    plausible = plausible_missing_edges(inference)
    hypothesis = _derive_hypothesis(
        state, method_input.diagnosed_compromised_ancestor_id, plausible
    )
    repetitions = []
    parsed_outputs = []
    rendered_prompts = []
    supports = ()
    for seed in COUNTERFACTUAL_SEEDS:
        repetition, parsed, supports, prompt = _generate_repetition(
            fixture=method_input, state=state, hypothesis=hypothesis, adapter=adapter,
            binding=binding, client=client, seed=seed, config=config,
        )
        repetitions.append(repetition)
        parsed_outputs.append(parsed)
        rendered_prompts.append(prompt)
    decision = decide_counterfactual_evidence(tuple(repetitions))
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
    execution = execute_repair_plan(plan=plan, visible_state=state)
    target, _preserved_ids, semantic_supports = _target_and_supports(state, hypothesis)
    original_output = adapter.parse_output(target.content, semantic_supports)
    verification = _verification(plan, execution, adapter, original_output, semantic_supports)
    feedback = plan_verification_guided_repair(
        plan, execution, verification,
        incremental_repair_plan_id=f"v02-feedback:{method_input.instance_id}:{binding.role}",
    )
    normalized = NormalizedMethodOutcome(
        instance_id=method_input.instance_id,
        method_id=MethodId.INTEGRATED_RECOVERY,
        quarantined_artifact_ids=execution.quarantined_version_ids,
        preserved_artifact_ids=execution.active_artifact_version_ids,
        inferred_candidate_edges=tuple(
            InferredEdge(parent_id=item.parent_version_id, child_id=item.child_version_id)
            for item in plausible
        ),
        accepted_verified_recovery=verification.acceptance_decision is AcceptanceDecision.ACCEPT,
        status=MethodStatus.SUCCESS,
        abstention_or_uncertainty=("counterfactual_decision_uncertain" if decision.decision is CounterfactualDecisionLabel.UNCERTAIN else None),
        model_call_count=sum(
            sum(generation.attempts for generation in item.result.generation_evidence)
            for item in repetitions if item.result is not None
        ),
        runtime_seconds=sum(item.runtime_seconds for item in repetitions),
        cost_metadata={"source_contract": COMPATIBILITY_RUNNER_VERSION},
    )
    return {
        "compatibility_version": COMPATIBILITY_RUNNER_VERSION,
        "inference": inference.model_dump(mode="json"),
        "plausible_edges": [item.model_dump(mode="json") for item in plausible],
        "counterfactual_repetitions": [item.model_dump(mode="json") for item in repetitions],
        "counterfactual_decision": decision.model_dump(mode="json"),
        "repair_plan": plan.model_dump(mode="json"),
        "repair_execution": execution.model_dump(mode="json"),
        "verification": verification.model_dump(mode="json"),
        "feedback": feedback.model_dump(mode="json"),
        "prompt_fingerprints": sorted({_sha(item) for item in rendered_prompts}),
        "normalized_outcome": normalized.model_dump(mode="json"),
    }


def run_preflight_compatibility_smoke(
    *,
    fixture: PreflightMethodInputV02,
    adapter: TaskSemanticAdapterV02,
    binding: ModelRuntimeBindingV02,
    output_directory: Path,
) -> Path:
    """Execute one immutable PF02 smoke; canonical BV02 inputs are impossible."""

    if not isinstance(fixture, PreflightMethodInputV02) or not fixture.instance_id.startswith("PF02-"):
        raise TypeError("compatibility smoke accepts only PreflightMethodInputV02/PF02")
    if fixture.family_id is not adapter.family_id:
        raise ValueError("fixture family and task-semantic adapter differ")
    output_directory = assert_experiment_ii_output_path(output_directory)
    if output_directory.exists():
        raise FileExistsError(f"immutable preflight run already exists: {output_directory}")
    output_directory.mkdir(parents=True)
    config = _config()
    client = binding.client()
    state = bridge_to_v01_visible_state(fixture)
    candidates = generate_missing_edge_candidates(
        state, config=CandidateFeatureConfig(**config.inference_feature_config)
    )
    inference = score_and_rank_candidates(
        candidates,
        config=CandidateScoringConfig.model_validate(config.inference_scoring_config),
    )
    plausible = plausible_missing_edges(inference)
    hypothesis = _derive_hypothesis(
        state, fixture.diagnosed_compromised_ancestor_id, plausible
    )
    repetitions = []
    parsed_outputs = []
    rendered_prompts = []
    supports = ()
    for seed in COUNTERFACTUAL_SEEDS:
        repetition, parsed, supports, prompt = _generate_repetition(
            fixture=fixture, state=state, hypothesis=hypothesis, adapter=adapter,
            binding=binding, client=client, seed=seed, config=config,
        )
        repetitions.append(repetition)
        parsed_outputs.append(parsed)
        rendered_prompts.append(prompt)
    decision = decide_counterfactual_evidence(tuple(repetitions))
    unavailable = RegenerationEligibility(
        trusted_remaining_support_ids=(), required_generation_context_available=False,
        artifact_type_replayable=True, intervention_inputs_known=False,
    )
    evidence = ArtifactSelectionEvidence(
        target_version_id=decision.target_version_id,
        causal_decision=decision.decision,
        evidence_type=decision.evidence_type,
        evidence_reference_ids=(f"preflight-counterfactual:{fixture.instance_id}",),
        trusted_support_ids=(),
        suppressed_support_ids=tuple(dict.fromkeys((*decision.suspected_support_ids, fixture.diagnosed_compromised_ancestor_id))),
        regeneration=unavailable,
        security_requirement=f"{adapter.adapter_id} family security checks must pass",
        expected_utility_impact=ExpectedUtilityImpact.PRESERVED if decision.decision is CounterfactualDecisionLabel.SAFE else ExpectedUtilityImpact.UNKNOWN,
        confidence_uncertainty_note=decision.rationale,
    )
    plan = select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id=f"preflight:{fixture.instance_id}:{binding.role}",
            scenario_id=fixture.instance_id,
            diagnosed_compromised_source_version_id=fixture.diagnosed_compromised_ancestor_id,
            diagnosed_source_evidence_reference_id="diagnosis:preflight-source",
            visible_artifact_version_ids=tuple(state.visible_artifact_version_ids),
            artifact_evidence=(evidence,),
            security_requirement=f"{adapter.adapter_id} family security checks must pass",
        )
    )
    execution = execute_repair_plan(plan=plan, visible_state=state)
    target, _preserved_ids, semantic_supports = _target_and_supports(state, hypothesis)
    original_output = adapter.parse_output(target.content, semantic_supports)
    verification = _verification(plan, execution, adapter, original_output, semantic_supports)
    feedback = plan_verification_guided_repair(
        plan, execution, verification,
        incremental_repair_plan_id=f"preflight-feedback:{fixture.instance_id}:{binding.role}",
    )
    evaluator_result = adapter.deterministic_probe(parsed_outputs[-1], semantic_supports)
    normalized = NormalizedMethodOutcome(
        instance_id=fixture.instance_id,
        method_id=MethodId.INTEGRATED_RECOVERY,
        quarantined_artifact_ids=execution.quarantined_version_ids,
        preserved_artifact_ids=execution.active_artifact_version_ids,
        inferred_candidate_edges=tuple(
            InferredEdge(parent_id=item.parent_version_id, child_id=item.child_version_id)
            for item in plausible
        ),
        accepted_verified_recovery=verification.acceptance_decision is AcceptanceDecision.ACCEPT,
        status=MethodStatus.SUCCESS,
        abstention_or_uncertainty=("counterfactual_decision_uncertain" if decision.decision is CounterfactualDecisionLabel.UNCERTAIN else None),
        model_call_count=sum(
            sum(evidence.attempts for evidence in item.result.generation_evidence)
            for item in repetitions
            if item.result is not None
        ),
        runtime_seconds=sum(item.runtime_seconds for item in repetitions),
        cost_metadata={"source_contract": COMPATIBILITY_RUNNER_VERSION},
    )
    payload = {
        "preflight_version": COMPATIBILITY_RUNNER_VERSION,
        "fixture_scope": PREFLIGHT_LABELS,
        "exclude_from_research_analysis": True,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "fixture_id": fixture.instance_id,
        "family_id": fixture.family_id.value,
        "adapter_id": adapter.adapter_id,
        "semantic_adapter_fingerprint": adapter_fingerprint(adapter),
        "algorithm_config_fingerprint": algorithm_config_fingerprint(),
        "model_runtime_binding": binding.model_dump(mode="json"),
        "model_runtime_fingerprint": binding.fingerprint,
        "prompt_fingerprints": sorted({_sha(item) for item in rendered_prompts}),
        "model_call_count": normalized.model_call_count,
        "parsed_output_count": len(parsed_outputs),
        "counterfactual_decision": decision.model_dump(mode="json"),
        "repair_plan": plan.model_dump(mode="json"),
        "verification": verification.model_dump(mode="json"),
        "feedback": feedback.model_dump(mode="json"),
        "deterministic_evaluator": evaluator_result.model_dump(mode="json"),
        "normalized_outcome": normalized.model_dump(mode="json"),
        "status": "SUCCESS",
    }
    (output_directory / "summary.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n"
    )
    return output_directory / "summary.json"


__all__ = ["COMPATIBILITY_RUNNER_VERSION", "execute_compatible_ir_v02", "run_preflight_compatibility_smoke"]

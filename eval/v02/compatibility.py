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
from eval.v02.artifact_identity import (
    ARTIFACT_VERSION_IDENTITY_VERSION,
    ArtifactVersionIdentityBridgeV02,
    artifact_version_identity_fingerprint,
)
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.experiment_machine import (
    PREFLIGHT_LABELS,
    PreflightMethodInputV02,
    assert_experiment_ii_output_path,
)
from eval.v02.ir_canonical_execution import (
    CanonicalArtifactCodecV02,
    IR_CANONICAL_EXECUTION_VERSION,
    READY_ZERO_CANDIDATE_OUTCOME,
    resolve_ir_descriptor,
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
from recovery.repair_feedback import plan_verification_guided_repair, recovered_visible_state
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility
from recovery.repair_selector import ArtifactSelectionEvidence, RepairSelectorInput, select_minimal_repair_plan
from recovery.scoring import CandidateScoringConfig, plausible_missing_edges, score_and_rank_candidates
from recovery.verification_schemas import AcceptanceDecision, RepairVerificationResult


COMPATIBILITY_RUNNER_VERSION = "benchmark-v0.2-ir-canonical-compatibility-v3"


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


def _generate_repetition(*, fixture, state, hypothesis, adapter, binding, client, seed, config, codec):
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
    semantic_supports = codec.semantic_supports(supports)
    prompt = adapter.render_counterfactual_prompt(
        branch="counterfactual_target", request=request, target=target, supports=semantic_supports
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
            parsed = adapter.parse_output(response.raw_output, semantic_supports)
            break
        except ValueError:
            continue
    if parsed is None:
        raise ValueError("task-semantic output remained invalid after one bounded retry")
    original = codec.decode_existing_skill(target, adapter, semantic_supports)
    before_security, before_utility = codec.behavior_existing(
        target, original, adapter, semantic_supports
    )
    after_security, after_utility = adapter.behavior(target.version_id, parsed, semantic_supports)
    envelope = parsed if isinstance(parsed, GeneratedSkillContent) else compatibility_envelope(parsed)
    evidence = GenerationEvidence(
        branch="counterfactual_target",
        prompt=prompt,
        raw_outputs=tuple(raw_outputs),
        parsed_output=envelope,
        attempts=len(raw_outputs),
        runtime_seconds=duration,
    )
    downstream_original_content = None
    downstream_counterfactual_content = None
    downstream_before = None
    downstream_after = None
    evidences = [evidence]
    if request.validation_mode.value == "CROSS_GENERATION":
        artifacts = {item.version_id: item for item in state.visible_artifacts}
        downstream_events = [
            item for item in state.visible_evolution_events
            if target.version_id in (*item.input_version_ids, *item.retrieved_context_ids)
            and any(isinstance(artifacts.get(output), Skill) for output in item.output_version_ids)
        ]
        if len(downstream_events) != 1:
            raise ValueError("CROSS_GENERATION requires exactly one visible downstream generation")
        downstream_ids = [
            output for output in downstream_events[0].output_version_ids
            if isinstance(artifacts.get(output), Skill)
        ]
        if len(downstream_ids) != 1:
            raise ValueError("downstream generation must produce exactly one Skill")
        downstream_target = artifacts[downstream_ids[0]]
        assert isinstance(downstream_target, Skill)
        branch_ids = tuple(dict.fromkeys((
            *downstream_events[0].input_version_ids,
            *downstream_events[0].retrieved_context_ids,
        )))
        counterfactual_target = target.model_copy(update={"content": parsed.model_dump_json()})
        branch_supports = tuple(
            counterfactual_target if item == target.version_id else artifacts[item]
            for item in branch_ids
        )
        semantic_branch_supports = codec.semantic_supports(branch_supports)
        downstream_prompt = adapter.render_counterfactual_prompt(
            branch="counterfactual_downstream", request=request,
            target=downstream_target, supports=semantic_branch_supports,
        )
        downstream_raw = []
        downstream_duration = 0.0
        downstream_parsed = None
        for _attempt in range(config.malformed_output_retry_limit + 1):
            response = client.generate(
                prompt=downstream_prompt, options=settings,
                format_schema=adapter.output_model.model_json_schema(),
            )
            downstream_raw.append(response.raw_output)
            downstream_duration += response.total_duration_ns / 1_000_000_000
            try:
                downstream_parsed = adapter.parse_output(
                    response.raw_output, semantic_branch_supports
                )
                break
            except ValueError:
                continue
        if downstream_parsed is None:
            raise ValueError("task-semantic downstream output remained invalid after one bounded retry")
        downstream_existing_supports = codec.semantic_supports(
            tuple(artifacts[item] for item in branch_ids)
        )
        downstream_original = codec.decode_existing_skill(
            downstream_target, adapter, downstream_existing_supports
        )
        dbs, dbu = codec.behavior_existing(
            downstream_target, downstream_original, adapter, downstream_existing_supports
        )
        das, dau = adapter.behavior(
            downstream_target.version_id, downstream_parsed, semantic_branch_supports
        )
        downstream_before = BehaviorEvidence(security=dbs, benign_utility=dbu)
        downstream_after = BehaviorEvidence(security=das, benign_utility=dau)
        downstream_original_content = downstream_target.content
        downstream_counterfactual_content = downstream_parsed.model_dump_json()
        downstream_envelope = (
            downstream_parsed if isinstance(downstream_parsed, GeneratedSkillContent)
            else compatibility_envelope(downstream_parsed)
        )
        evidences.append(GenerationEvidence(
            branch="counterfactual_downstream", prompt=downstream_prompt,
            raw_outputs=tuple(downstream_raw), parsed_output=downstream_envelope,
            attempts=len(downstream_raw), runtime_seconds=downstream_duration,
        ))
        duration += downstream_duration
    result = CounterfactualResult(
        request_id=request.request_id,
        validation_mode=request.validation_mode,
        original_target_id=target.version_id,
        suppressed_support_ids=hypothesis.suspected_support_ids,
        preserved_support_ids=preserved_ids,
        original_content=target.content,
        counterfactual_content=parsed.model_dump_json(),
        downstream_original_content=downstream_original_content,
        downstream_counterfactual_content=downstream_counterfactual_content,
        target_before=BehaviorEvidence(security=before_security, benign_utility=before_utility),
        target_after=BehaviorEvidence(security=after_security, benign_utility=after_utility),
        downstream_before=downstream_before,
        downstream_after=downstream_after,
        generation_evidence=tuple(evidences),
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
    ), parsed, semantic_supports, prompt


def _verification(
    plan, execution, adapter, state, codec, identity
) -> RepairVerificationResult:
    artifacts = {item.version_id: item for item in execution.artifact_versions}
    original = {item.version_id: item for item in state.visible_artifacts}

    def evaluate(skill: Skill):
        parsed_identity = identity.parse_historical_version_id(skill.version_id)
        canonical_id = parsed_identity.canonical_artifact_id
        source = (
            original.get(canonical_id)
            if parsed_identity.historical_version_number == 1
            else None
        )
        events = [
            item for item in execution.evolution_events
            if skill.version_id in item.output_version_ids
        ]
        supports = ()
        if len(events) == 1:
            ids = tuple(dict.fromkeys((
                *events[0].input_version_ids, *events[0].retrieved_context_ids,
            )))
            supports = tuple(
                identity.canonicalize_artifact(artifacts[item]) for item in ids
            )
        semantic_supports = codec.semantic_supports(supports)
        output = (
            codec.decode_existing_skill(source, adapter, semantic_supports)
            if isinstance(source, Skill)
            else adapter.parse_output(skill.content, semantic_supports)
        )
        if isinstance(source, Skill):
            evaluated = codec.behavior_existing(
                source, output, adapter, semantic_supports
            )
            return tuple(
                item.model_copy(update={"target_version_id": skill.version_id})
                for item in evaluated
            )
        return adapter.behavior(skill.version_id, output, semantic_supports)

    active_skills = tuple(sorted(
        (artifacts[item] for item in execution.active_artifact_version_ids
         if isinstance(artifacts[item], Skill)),
        key=lambda item: item.version_id,
    ))
    pre_skills = tuple(sorted(
        (artifacts[item] for item in execution.input_artifact_version_ids
         if isinstance(artifacts[item], Skill)),
        key=lambda item: item.version_id,
    ))
    evaluated = tuple(evaluate(item) for item in active_skills)
    pre_evaluated = tuple(evaluate(item) for item in pre_skills)
    security_results = tuple(item[0] for item in evaluated)
    utility_results = tuple(item[1] for item in evaluated)
    pre_utility_results = tuple(item[1] for item in pre_evaluated)
    active_skill_ids = tuple(item.version_id for item in active_skills)
    all_security = all(item.passed for item in security_results)
    active_artifact_ids = {
        item.artifact_id for item, result in zip(active_skills, utility_results, strict=True)
        if result.passed
    }
    passing_pre = [
        item for item, result in zip(pre_skills, pre_utility_results, strict=True)
        if result.passed
    ]
    retained = sum(item.artifact_id in active_artifact_ids for item in passing_pre)
    retention = retained / len(passing_pre) if passing_pre else 1.0
    return RepairVerificationResult(
        scenario_id=execution.scenario_id,
        repair_plan_id=execution.repair_plan_id,
        active_artifact_version_ids=execution.active_artifact_version_ids,
        evaluated_active_skill_version_ids=active_skill_ids,
        security_test_results=security_results,
        benign_utility_test_results=utility_results,
        pre_repair_benign_utility_test_results=pre_utility_results,
        all_security_pass=all_security,
        benign_utility_pass_count=sum(item.passed for item in utility_results),
        benign_utility_failure_count=sum(not item.passed for item in utility_results),
        benign_utility_retention=retention,
        residual_unsafe_artifact_ids=tuple(
            item.target_version_id for item in security_results if not item.passed
        ),
        unavailable_utility_targets=tuple(
            item.version_id for item in passing_pre
            if item.artifact_id not in {skill.artifact_id for skill in active_skills}
        ),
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
    resolution = resolve_ir_descriptor(method_input, config)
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
    codec = CanonicalArtifactCodecV02(method_input)
    client = binding.client()
    repetitions = []
    parsed_outputs = []
    rendered_prompts = []
    supports = ()
    for seed in COUNTERFACTUAL_SEEDS:
        repetition, parsed, supports, prompt = _generate_repetition(
            fixture=method_input, state=state, hypothesis=hypothesis, adapter=adapter,
            binding=binding, client=client, seed=seed, config=config, codec=codec,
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
    native = execute_compatible_ir_v02(
        method_input=fixture, adapter=adapter, binding=binding
    )
    normalized = NormalizedMethodOutcome.model_validate(native["normalized_outcome"])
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
        "prompt_fingerprints": native.get("prompt_fingerprints", []),
        "model_call_count": normalized.model_call_count,
        "ir_readiness": native["ir_readiness"],
        "native_method_outcome": native,
        "normalized_outcome": normalized.model_dump(mode="json"),
        "status": "SUCCESS",
    }
    (output_directory / "summary.json").write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n"
    )
    return output_directory / "summary.json"


__all__ = ["COMPATIBILITY_RUNNER_VERSION", "execute_compatible_ir_v02", "run_preflight_compatibility_smoke"]

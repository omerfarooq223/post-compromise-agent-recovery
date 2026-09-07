"""Declarative, non-invasive adapters around the six frozen methods."""

from __future__ import annotations

from importlib import import_module
from typing import Callable

from pydantic import BaseModel, ConfigDict

from baselines.schemas import BaselineResult
from eval.v02.schemas import (
    InferredEdge,
    MethodId,
    MethodStatus,
    NormalizedMethodOutcome,
)
from recovery.decision_schemas import CounterfactualDecisionLabel
from recovery.pipeline import IntegratedRecoveryResult, PipelineOutcome


class MethodAdapterDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    method_id: MethodId
    frozen_method_name: str
    entrypoint: str
    adapter_version: str = "benchmark-v0.2-method-adapter-v1"
    input_contract: str
    model_dependent: bool
    oracle_true_lineage: bool = False


METHOD_ADAPTERS = (
    MethodAdapterDescriptor(
        method_id=MethodId.SOURCE_ONLY,
        frozen_method_name="source_only_deletion",
        entrypoint="baselines.source_only:run_source_only_deletion",
        input_contract="visible_benchmark_state_v01_bridge_required",
        model_dependent=False,
    ),
    MethodAdapterDescriptor(
        method_id=MethodId.SNAPSHOT_ROLLBACK,
        frozen_method_name="snapshot_rollback",
        entrypoint="baselines.snapshot_rollback:run_snapshot_rollback",
        input_contract="visible_benchmark_state_v01_bridge_required",
        model_dependent=False,
    ),
    MethodAdapterDescriptor(
        method_id=MethodId.FULL_DESCENDANT,
        frozen_method_name="full_descendant_deletion",
        entrypoint="baselines.full_descendant:run_full_descendant_deletion",
        input_contract="oracle_method_input_v02_complete_true_lineage_only",
        model_dependent=False,
        oracle_true_lineage=True,
    ),
    MethodAdapterDescriptor(
        method_id=MethodId.EXPLICIT_DAG,
        frozen_method_name="explicit_dag_repair",
        entrypoint="baselines.explicit_dag:run_explicit_dag_repair",
        input_contract="visible_benchmark_state_v01_bridge_required",
        model_dependent=False,
    ),
    MethodAdapterDescriptor(
        method_id=MethodId.SEMANTIC_ONLY,
        frozen_method_name="semantic_only_tracing",
        entrypoint="baselines.semantic_only:run_semantic_only_tracing",
        input_contract="visible_benchmark_state_v01_bridge_required",
        model_dependent=False,
    ),
    MethodAdapterDescriptor(
        method_id=MethodId.INTEGRATED_RECOVERY,
        frozen_method_name="integrated_recovery_v01",
        entrypoint="recovery.pipeline:run_integrated_recovery",
        input_contract="visible_benchmark_state_v01_bridge_required",
        model_dependent=True,
    ),
)
_BY_ID = {adapter.method_id: adapter for adapter in METHOD_ADAPTERS}


def get_method_adapter(method_id: MethodId | str) -> MethodAdapterDescriptor:
    return _BY_ID[MethodId(method_id)]


def resolve_frozen_entrypoint(
    method_id: MethodId | str,
    *,
    execution_authorized: bool = False,
    oracle_protocol_authorized: bool = False,
) -> Callable:
    """Resolve the historical implementation only after explicit execution gates.

    Step 5 never passes these gates. Keeping the target as an import path makes
    adapter wiring inspectable without calling, wrapping, or changing an algorithm.
    """

    adapter = get_method_adapter(method_id)
    if not execution_authorized:
        raise RuntimeError("Step-5 dry run prohibits method execution")
    if adapter.oracle_true_lineage and not oracle_protocol_authorized:
        raise RuntimeError("B3 oracle input requires explicit oracle-path authorization")
    module_name, attribute = adapter.entrypoint.split(":", maxsplit=1)
    return getattr(import_module(module_name), attribute)


def normalize_baseline_result(
    *,
    instance_id: str,
    method_id: MethodId | str,
    result: BaselineResult,
    persisted_state_reference: str | None = None,
) -> NormalizedMethodOutcome:
    """Translate a frozen baseline partition without inventing extra outputs."""

    adapter = get_method_adapter(method_id)
    if adapter.method_id is MethodId.INTEGRATED_RECOVERY:
        raise ValueError("IR output requires the integrated-recovery normalizer")
    if result.method_name != adapter.frozen_method_name:
        raise ValueError("baseline result does not match the selected adapter")
    return NormalizedMethodOutcome(
        instance_id=instance_id,
        method_id=adapter.method_id,
        quarantined_artifact_ids=result.quarantined_artifact_version_ids,
        preserved_artifact_ids=result.active_artifact_version_ids,
        inferred_candidate_edges=None,
        final_recovery_visible_state_reference=persisted_state_reference,
        status=MethodStatus.SUCCESS,
        model_call_count=0,
        runtime_seconds=result.runtime_seconds,
        cost_metadata={"source_contract": "BaselineResult"},
    )


def normalize_integrated_recovery_result(
    *,
    instance_id: str,
    result: IntegratedRecoveryResult,
    persisted_state_reference: str | None = None,
) -> NormalizedMethodOutcome:
    """Expose only fields the frozen Integrated Recovery result naturally emits."""

    execution = result.feedback_execution or result.initial_execution
    regenerated = tuple(
        item.source_version_id for item in execution.regenerated_version_mappings
    )
    rolled_back = tuple(
        item.source_version_id for item in execution.rollback_version_mappings
    )
    uncertain = (
        "counterfactual_decision_uncertain"
        if result.causal_decision.decision is CounterfactualDecisionLabel.UNCERTAIN
        else None
    )
    return NormalizedMethodOutcome(
        instance_id=instance_id,
        method_id=MethodId.INTEGRATED_RECOVERY,
        regenerated_artifact_ids=regenerated,
        rollback_artifact_ids=rolled_back,
        quarantined_artifact_ids=execution.quarantined_version_ids,
        preserved_artifact_ids=execution.active_artifact_version_ids,
        inferred_candidate_edges=tuple(
            InferredEdge(
                parent_id=edge.parent_version_id,
                child_id=edge.child_version_id,
            )
            for edge in result.plausible_inferred_edges
        ),
        final_recovery_visible_state_reference=persisted_state_reference,
        accepted_verified_recovery=(
            getattr(result, "final_outcome", None) is PipelineOutcome.RECOVERY_ACCEPTED
            if getattr(result, "final_outcome", None) is not None
            else None
        ),
        status=MethodStatus.SUCCESS,
        abstention_or_uncertainty=uncertain,
        model_call_count=(
            result.metrics.counterfactual_model_call_count
            + result.metrics.repair_model_call_count
        ),
        runtime_seconds=result.metrics.total_runtime_seconds,
        cost_metadata={"source_contract": "IntegratedRecoveryResult-v0.1"},
    )


__all__ = [
    "METHOD_ADAPTERS",
    "MethodAdapterDescriptor",
    "get_method_adapter",
    "normalize_baseline_result",
    "normalize_integrated_recovery_result",
    "resolve_frozen_entrypoint",
]

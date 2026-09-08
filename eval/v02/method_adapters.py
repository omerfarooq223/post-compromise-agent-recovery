"""Declarative, non-invasive adapters around the six frozen methods."""

from __future__ import annotations

from importlib import import_module
import hashlib
from typing import Callable

from pydantic import BaseModel, ConfigDict

from baselines.schemas import BaselineResult
from benchmark.schemas import BenchmarkScenarioV01, HiddenGroundTruthV01
from eval.v02.bridge import BRIDGE_VERSION, bridge_to_v01_visible_state
from eval.v02.schemas import (
    InferredEdge,
    MethodId,
    MethodStatus,
    NormalizedMethodOutcome,
    OracleMethodInputV02,
)
from provenance.schemas import Edge, EdgeType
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
ORACLE_ADAPTER_VERSION = "benchmark-v0.2-b3-oracle-adapter-v1"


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


def invoke_b3_oracle(
    oracle_input: OracleMethodInputV02,
    *,
    execution_authorized: bool = False,
) -> BaselineResult:
    """Call B3's frozen typed entry point with complete lineage and no labels.

    The historical ``BenchmarkScenarioV01`` container normally requires causal
    label records and mask metadata even though B3 reads neither.  ``model_construct``
    is deliberately used here to build the smallest nominally typed envelope that
    the unchanged historical entry point accepts: detached visible state plus true
    lineage only.  No contamination label, CAD value, mask ID, or expected action is
    manufactured.
    """

    if not isinstance(oracle_input, OracleMethodInputV02):
        raise TypeError("B3 requires OracleMethodInputV02")
    entrypoint = resolve_frozen_entrypoint(
        MethodId.FULL_DESCENDANT,
        execution_authorized=execution_authorized,
        oracle_protocol_authorized=True,
    )
    detached = oracle_input.model_copy(deep=True)
    before = hashlib.sha256(
        detached.model_dump_json().encode("utf-8")
    ).hexdigest()
    visible_state = bridge_to_v01_visible_state(detached.visible_input)
    created_at = {
        artifact.version_id: artifact.created_at
        for artifact in visible_state.visible_artifacts
    }
    true_edges = [
        Edge(
            edge_id=edge.edge_id,
            parent_version_id=edge.parent_id,
            child_version_id=edge.child_id,
            edge_type=EdgeType(edge.relation_type.value),
            created_at=created_at[edge.child_id],
            evidence={
                "bridge_version": BRIDGE_VERSION,
                "oracle_adapter_version": ORACLE_ADAPTER_VERSION,
                "v02_visible_metadata": {
                    item.key: item.value for item in edge.metadata
                },
            },
        )
        for edge in detached.true_lineage_edges
    ]
    hidden = HiddenGroundTruthV01.model_construct(
        scenario_id=visible_state.scenario_id,
        artifact_records=[],
        true_lineage_edges=true_edges,
        diagnosed_compromised_source_version_id=(
            visible_state.diagnosed_compromised_source_version_id
        ),
    )
    scenario = BenchmarkScenarioV01.model_construct(
        scenario_id=visible_state.scenario_id,
        scenario_family=None,
        hidden_ground_truth=hidden,
        visible_state=visible_state,
        reproducibility=None,
        masking_metadata=None,
    )
    result = entrypoint(scenario)
    after = hashlib.sha256(
        detached.model_dump_json().encode("utf-8")
    ).hexdigest()
    if before != after:
        raise RuntimeError("B3 mutated its detached oracle input")
    return result


def invoke_ordinary_baseline(
    method_id: MethodId | str,
    method_input: object,
    *,
    execution_authorized: bool = False,
) -> BaselineResult:
    """Invoke B1/B2/B4/B5 while rejecting the oracle envelope by type."""

    selected = MethodId(method_id)
    if isinstance(method_input, OracleMethodInputV02):
        raise TypeError("ordinary methods cannot accept OracleMethodInputV02")
    if selected in {MethodId.FULL_DESCENDANT, MethodId.INTEGRATED_RECOVERY}:
        raise ValueError("selected method is not an ordinary deterministic baseline")
    entrypoint = resolve_frozen_entrypoint(
        selected, execution_authorized=execution_authorized
    )
    return entrypoint(bridge_to_v01_visible_state(method_input))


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
    "invoke_b3_oracle",
    "invoke_ordinary_baseline",
    "ORACLE_ADAPTER_VERSION",
    "resolve_frozen_entrypoint",
]

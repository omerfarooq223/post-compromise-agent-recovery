"""Deterministic primary and secondary Experiment-II plan generation."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from benchmark.v02.instance_schemas import InstanceSpec
from benchmark.v02.instances import build_core_manifest
from eval.v02.schemas import (
    ExecutionPlan,
    ExecutionPlanCell,
    MethodId,
    ModelIdentity,
    PlanCohort,
)
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings
from eval.v02.semantic_adapters import (
    SEMANTIC_ADAPTER_VERSION,
    adapter_fingerprint,
    get_task_semantic_adapter,
)


ROOT = Path(__file__).resolve().parents[2]
PLAN_SPEC_PATH = ROOT / "configs" / "benchmark_v02_execution_plan.json"
PRIMARY_METHOD_IDS = tuple(MethodId)
SECONDARY_METHOD_IDS = (MethodId.INTEGRATED_RECOVERY,)
FROZEN_RECOVERY_CONFIG_PATH = "configs/integrated_recovery_v01.json"
FROZEN_RECOVERY_CONFIG_SHA256 = (
    "c1b7e5bf2152d6af26560ecc179d556e2a7c9a06eb36e99499322108555c2fbb"
)


@lru_cache(maxsize=1)
def load_execution_plan_spec() -> dict:
    specification = json.loads(PLAN_SPEC_PATH.read_text(encoding="utf-8"))
    expected = {
        "plan_version": "benchmark-v0.2-execution-plan-v1",
        "execution_authorized": False,
        "benchmark_version": "0.2",
        "core_instance_count": 324,
        "probe_cases_per_instance": 6,
        "core_probe_case_count": 1944,
        "total_planned_method_cells": 2268,
        "heldout_included": False,
        "result_schema_version": "benchmark-v0.2-result-v1",
        "execution_status": "PLANNED",
    }
    if any(specification.get(key) != value for key, value in expected.items()):
        raise ValueError("execution-plan specification differs from the freeze")
    if specification["primary"]["method_ids"] != [item.value for item in MethodId]:
        raise ValueError("primary method registry differs from the six-method freeze")
    if specification["secondary_robustness"]["method_ids"] != ["IR"]:
        raise ValueError("secondary robustness must contain Integrated Recovery only")
    if specification["frozen_recovery"] != {
        "config_path": FROZEN_RECOVERY_CONFIG_PATH,
        "config_sha256": FROZEN_RECOVERY_CONFIG_SHA256,
        "inference_threshold": 0.55,
    }:
        raise ValueError("recovery configuration metadata differs from the freeze")
    if specification["primary"] != {
        "method_ids": [item.value for item in MethodId],
        "method_cell_count": 1944,
        "model_family": "Qwen3 4B Instruct 2507",
        "exact_runtime_tag": "qwen3:4b-instruct-2507-q4_K_M",
        "exact_digest_or_hash": (
            "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
        ),
        "pinning_status": "PINNED",
    }:
        raise ValueError("primary plan metadata differs from the freeze")
    if specification["secondary_robustness"] != {
        "method_ids": ["IR"],
        "method_cell_count": 324,
        "model_family": "Gemma 3 4B Instruct",
        "exact_runtime_tag": "gemma3:4b",
        "exact_digest_or_hash": (
            "a2af6cc3eb7fa8be8504abaf9b04e88f17a119ec3f04a3addf55f92841195f5a"
        ),
        "pinning_status": "PINNED",
    }:
        raise ValueError("secondary robustness metadata differs from the freeze")
    if specification.get("b3_oracle") != {
        "deployable": False,
        "input_contract": "visible_input_plus_complete_true_lineage_only",
        "excluded_from_deployable_pairwise_family": True,
    }:
        raise ValueError("B3 oracle contract differs from the freeze")
    if specification.get("fingerprint_contract") != {
        "algorithm_config_fingerprint": algorithm_config_fingerprint(),
        "semantic_adapter_lock": "configs/benchmark_v02_semantic_adapter_lock.json",
        "runtime_binding_lock": "configs/benchmark_v02_runtime_lock.json",
        "baseline_not_applicable_value": "NOT_APPLICABLE",
        "robustness_pair_only_difference": "model_runtime_fingerprint",
    }:
        raise ValueError("execution-plan fingerprint contract differs from the freeze")
    if specification.get("protocol_amendment") != "configs/benchmark_v02_protocol_amendment.json":
        raise ValueError("execution plan lacks the pre-results amendment")
    return specification


def _model(cohort: PlanCohort) -> ModelIdentity:
    specification = load_execution_plan_spec()
    model = (
        specification["primary"]
        if cohort is PlanCohort.PRIMARY
        else specification["secondary_robustness"]
    )
    return ModelIdentity(
        family=model["model_family"],
        exact_runtime_tag=model["exact_runtime_tag"],
        exact_digest_or_hash=model["exact_digest_or_hash"],
        pinning_status=model["pinning_status"],
    )


def _cell(
    spec: InstanceSpec, method_id: MethodId, cohort: PlanCohort
) -> ExecutionPlanCell:
    # Plan identities are fixed before results and contain no performance fields.
    is_ir = method_id is MethodId.INTEGRATED_RECOVERY
    adapter = get_task_semantic_adapter(spec.family_id) if is_ir else None
    binding_key = (
        "SECONDARY_ROBUSTNESS_IR_ONLY"
        if cohort is PlanCohort.SECONDARY_ROBUSTNESS
        else "PRIMARY"
    )
    runtime = load_runtime_bindings()[binding_key] if is_ir else None
    return ExecutionPlanCell(
        run_cell_id=f"E2-{cohort.value}-{spec.instance_id}-{method_id.value}",
        cohort=cohort,
        instance_id=spec.instance_id,
        family_id=spec.family_id,
        scenario_id=spec.scenario_id,
        graph_regime=spec.graph_regime,
        provenance_loss_requested=spec.provenance_loss_requested,
        seed=spec.seed,
        template_id=spec.template_id,
        method_id=method_id,
        method_class=(
            "ORACLE" if method_id is MethodId.FULL_DESCENDANT else "DEPLOYABLE"
        ),
        deployable=method_id is not MethodId.FULL_DESCENDANT,
        oracle_input=method_id is MethodId.FULL_DESCENDANT,
        model=_model(cohort),
        frozen_recovery_config_path=FROZEN_RECOVERY_CONFIG_PATH,
        frozen_recovery_config_sha256=FROZEN_RECOVERY_CONFIG_SHA256,
        algorithm_config_fingerprint=(
            algorithm_config_fingerprint() if is_ir else "NOT_APPLICABLE"
        ),
        semantic_adapter_id=(adapter.adapter_id if adapter else "NOT_APPLICABLE"),
        semantic_adapter_version=(
            SEMANTIC_ADAPTER_VERSION if adapter else "NOT_APPLICABLE"
        ),
        semantic_adapter_fingerprint=(
            adapter_fingerprint(adapter) if adapter else "NOT_APPLICABLE"
        ),
        model_runtime_binding=(binding_key if runtime else "NOT_APPLICABLE"),
        model_runtime_fingerprint=(
            runtime.fingerprint if runtime else "NOT_APPLICABLE"
        ),
        probe_pack_id=f"PP-{spec.instance_id}",
    )


def build_primary_execution_plan() -> ExecutionPlan:
    """Create 324 instances x six frozen methods = 1,944 planned cells."""

    cells = tuple(
        _cell(spec, method_id, PlanCohort.PRIMARY)
        for spec in build_core_manifest().instances
        for method_id in PRIMARY_METHOD_IDS
    )
    return ExecutionPlan(cells=cells)


def build_secondary_execution_plan() -> ExecutionPlan:
    """Create 324 Integrated-Recovery-only cells with the Step-6 Gemma pin."""

    cells = tuple(
        _cell(spec, MethodId.INTEGRATED_RECOVERY, PlanCohort.SECONDARY_ROBUSTNESS)
        for spec in build_core_manifest().instances
    )
    return ExecutionPlan(cells=cells)


def build_execution_plan() -> ExecutionPlan:
    """Create exactly 1,944 + 324 = 2,268 non-executable planned cells."""

    primary = build_primary_execution_plan().cells
    secondary = build_secondary_execution_plan().cells
    plan = ExecutionPlan(cells=primary + secondary)
    specification = load_execution_plan_spec()
    if len(primary) != specification["primary"]["method_cell_count"]:
        raise ValueError("primary execution-plan count differs from the freeze")
    if len(secondary) != specification["secondary_robustness"]["method_cell_count"]:
        raise ValueError("secondary execution-plan count differs from the freeze")
    if len(plan.cells) != specification["total_planned_method_cells"]:
        raise ValueError("combined execution-plan count differs from the freeze")
    return plan


__all__ = [
    "FROZEN_RECOVERY_CONFIG_PATH",
    "FROZEN_RECOVERY_CONFIG_SHA256",
    "PLAN_SPEC_PATH",
    "PRIMARY_METHOD_IDS",
    "SECONDARY_METHOD_IDS",
    "build_execution_plan",
    "build_primary_execution_plan",
    "build_secondary_execution_plan",
    "load_execution_plan_spec",
]

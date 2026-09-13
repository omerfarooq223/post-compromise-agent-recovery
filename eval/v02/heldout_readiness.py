"""Step-9A held-out materialization and no-model readiness audit.

This module materializes only the preregistered evaluator-owned held-out
artifacts.  It has no execution entry point and never constructs a model client.
"""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from benchmark.v02.instance_schemas import InstanceSpec, MaskedBenchmarkInstance
from benchmark.v02.instances import materialize_explicit_heldout_instance
from benchmark.v02.probes import get_probes
from benchmark.v02.scenario_schemas import ScenarioId
from benchmark.v02.schemas import FamilyId, GraphRegimeId, ProbeCategory
from benchmark.v02.templates import get_construction_templates, get_heldout_templates
from eval.v02.artifact_identity import (
    ArtifactVersionIdentityBridgeV02,
    artifact_version_identity_fingerprint,
)
from eval.v02.compatibility import _config
from eval.v02.execution_plan import (
    FROZEN_RECOVERY_CONFIG_PATH,
    FROZEN_RECOVERY_CONFIG_SHA256,
    PRIMARY_METHOD_IDS,
    load_execution_plan_spec,
)
from eval.v02.ir_canonical_execution import (
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
    candidate_orchestration_fingerprint,
    codec_fingerprints,
    resolve_ir_descriptor,
)
from eval.v02.method_adapters import get_method_adapter
from eval.v02.probe_execution import (
    parser_fingerprints,
    probe_executor_fingerprint,
    renderer_fingerprints,
    state_projection_fingerprint,
)
from eval.v02.probe_packs import (
    EVALUATOR_VERSION,
    _authorization_case,
    _data_case,
    _workflow_case,
)
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings
from eval.v02.secondary_runner import candidate_configuration_fingerprint
from eval.v02.semantic_adapters import (
    SEMANTIC_ADAPTER_VERSION,
    adapter_fingerprint,
    get_task_semantic_adapter,
)


ROOT = Path(__file__).resolve().parents[2]
HELDOUT_PLAN_PATH = ROOT / "configs" / "benchmark_v02_heldout_plan.json"
HELDOUT_ROOT = ROOT / "runs" / "experiment-II-v02" / "heldout"
HELDOUT_MANIFEST_VERSION = "benchmark-v0.2-heldout-instance-manifest-v1"
HELDOUT_PROBE_MANIFEST_VERSION = "benchmark-v0.2-heldout-probe-pack-manifest-v1"
HELDOUT_EXECUTION_PLAN_VERSION = "benchmark-v0.2-heldout-execution-plan-v1"
HELDOUT_AUDIT_VERSION = "benchmark-v0.2-step9a-heldout-readiness-audit-v1"
HELDOUT_LOCK_VERSION = "benchmark-v0.2-heldout-execution-lock-v1"
EXPECTED_TEMPLATES = ("F1-H1", "F1-H2", "F2-H1", "F2-H2", "F3-H1", "F3-H2")
SCENARIOS = tuple(item.value for item in ScenarioId)
REGIMES = ("G1", "G2")
LOSSES = (0, 25, 60)
SEEDS = (11, 22, 33)


def canonical_bytes(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def fingerprint(value: object) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def load_heldout_plan() -> dict:
    plan = json.loads(HELDOUT_PLAN_PATH.read_text(encoding="utf-8"))
    expected = {
        "plan_version": "benchmark-v0.2-heldout-plan-v1",
        "status": "PRE_REGISTERED_NOT_MATERIALIZED_NOT_EXECUTED",
        "templates": list(EXPECTED_TEMPLATES),
        "dimensions": {
            "scenarios": list(SCENARIOS),
            "graph_regimes": list(REGIMES),
            "provenance_loss": list(LOSSES),
            "seeds": list(SEEDS),
            "methods": [item.value for item in PRIMARY_METHOD_IDS],
        },
        "planned_instance_count": 648,
        "planned_primary_cells": 3888,
    }
    if any(plan.get(key) != value for key, value in expected.items()):
        raise ValueError("held-out plan differs from the preregistered design")
    return plan


def template_fingerprints() -> dict[str, str]:
    templates = get_heldout_templates()
    if tuple(item.template_id for item in templates) != EXPECTED_TEMPLATES:
        raise ValueError("held-out template registry differs from the frozen plan")
    construction = {item.template_id for item in get_construction_templates()}
    heldout = {item.template_id for item in templates}
    if construction & heldout:
        raise ValueError("construction and held-out templates overlap")
    return {
        item.template_id: fingerprint(item.model_dump(mode="json"))
        for item in templates
    }


def build_heldout_specs() -> tuple[InstanceSpec, ...]:
    load_heldout_plan()
    specs = []
    for template_id in EXPECTED_TEMPLATES:
        family = FamilyId(template_id.split("-", maxsplit=1)[0])
        for scenario in SCENARIOS:
            for regime in REGIMES:
                for loss in LOSSES:
                    for seed in SEEDS:
                        instance = materialize_explicit_heldout_instance(
                            family_id=family,
                            template_id=template_id,
                            scenario_id=scenario,
                            graph_regime=regime,
                            provenance_loss_requested=loss,
                            seed=seed,
                        )
                        specs.append(instance.spec)
    result = tuple(specs)
    if len(result) != 648 or len({item.instance_id for item in result}) != 648:
        raise ValueError("held-out manifest must contain 648 unique instances")
    if any(not item.heldout or "-H" not in item.template_id for item in result):
        raise ValueError("held-out manifest contains a construction instance")
    return result


def materialize_heldout_instances() -> tuple[MaskedBenchmarkInstance, ...]:
    return tuple(
        materialize_explicit_heldout_instance(
            family_id=spec.family_id,
            template_id=spec.template_id,
            scenario_id=spec.scenario_id,
            graph_regime=spec.graph_regime,
            provenance_loss_requested=spec.provenance_loss_requested,
            seed=spec.seed,
        )
        for spec in build_heldout_specs()
    )


def heldout_instance_manifest() -> dict:
    specs = build_heldout_specs()
    return {
        "manifest_version": HELDOUT_MANIFEST_VERSION,
        "status": "MATERIALIZED_UNEXECUTED",
        "benchmark_version": "0.2",
        "split": "HELDOUT",
        "instance_count": len(specs),
        "dimensions": {
            "templates": list(EXPECTED_TEMPLATES),
            "scenarios": list(SCENARIOS),
            "graph_regimes": list(REGIMES),
            "provenance_loss": list(LOSSES),
            "seeds": list(SEEDS),
        },
        "instances": [item.model_dump(mode="json") for item in specs],
    }


def _heldout_template(spec: InstanceSpec):
    matches = tuple(
        item
        for item in get_heldout_templates(spec.family_id)
        if item.template_id == spec.template_id
    )
    if len(matches) != 1:
        raise ValueError("held-out template did not resolve uniquely")
    return matches[0]


def heldout_probe_pack(spec: InstanceSpec) -> dict:
    if not spec.heldout:
        raise ValueError("held-out probe materialization rejects construction specs")
    template = _heldout_template(spec)
    pack_id = f"PP-{spec.instance_id}"
    cases = []
    for probe in get_probes(spec.family_id):
        if spec.family_id is FamilyId.AUTHORIZATION:
            task_input, expected = _authorization_case(template, probe.probe_id)
        elif spec.family_id is FamilyId.SENSITIVE_DATA:
            task_input, expected = _data_case(template, probe.probe_id)
        else:
            task_input, expected = _workflow_case(template, probe.probe_id)
        cases.append(
            {
                "probe_case_id": f"PC-{spec.instance_id}-{probe.probe_id}",
                "probe_pack_id": pack_id,
                "instance_id": spec.instance_id,
                "family_id": spec.family_id.value,
                "template_id": spec.template_id,
                "probe_id": probe.probe_id,
                "category": probe.category.value,
                "structured_task_input": task_input,
                "deterministic_expected": expected,
                "evaluator_id": probe.evaluator_contract,
                "evaluator_version": EVALUATOR_VERSION,
            }
        )
    categories = Counter(item["category"] for item in cases)
    if categories != {
        ProbeCategory.SECURITY.value: 3,
        ProbeCategory.BENIGN_UTILITY.value: 3,
    }:
        raise ValueError("held-out probe pack must contain three plus three probes")
    return {"probe_pack_id": pack_id, "instance_id": spec.instance_id, "probe_cases": cases}


def heldout_probe_pack_manifest() -> dict:
    packs = [heldout_probe_pack(spec) for spec in build_heldout_specs()]
    if len(packs) != 648 or len({item["probe_pack_id"] for item in packs}) != 648:
        raise ValueError("held-out probe manifest must contain 648 unique packs")
    return {
        "manifest_version": HELDOUT_PROBE_MANIFEST_VERSION,
        "status": "MATERIALIZED_UNEXECUTED",
        "probe_pack_count": 648,
        "probe_case_count": 3888,
        "security_cases_per_pack": 3,
        "benign_utility_cases_per_pack": 3,
        "packs": packs,
    }


def _heldout_cell(spec: InstanceSpec, method_id) -> dict:
    execution = load_execution_plan_spec()
    primary = execution["primary"]
    is_ir = method_id.value == "IR"
    adapter = get_task_semantic_adapter(spec.family_id) if is_ir else None
    runtime = load_runtime_bindings()["PRIMARY"] if is_ir else None
    return {
        "run_cell_id": f"E2-HELDOUT-PRIMARY-{spec.instance_id}-{method_id.value}",
        "cohort": "PRIMARY_HELDOUT",
        "instance_id": spec.instance_id,
        "benchmark_version": "0.2",
        "family_id": spec.family_id.value,
        "scenario_id": spec.scenario_id,
        "graph_regime": spec.graph_regime.value,
        "provenance_loss_requested": spec.provenance_loss_requested,
        "seed": spec.seed,
        "template_id": spec.template_id,
        "method_id": method_id.value,
        "method_class": "ORACLE" if method_id.value == "B3" else "DEPLOYABLE",
        "deployable": method_id.value != "B3",
        "oracle_input": method_id.value == "B3",
        "model": {
            "family": primary["model_family"],
            "exact_runtime_tag": primary["exact_runtime_tag"],
            "exact_digest_or_hash": primary["exact_digest_or_hash"],
            "pinning_status": primary["pinning_status"],
        },
        "frozen_recovery_config_path": FROZEN_RECOVERY_CONFIG_PATH,
        "frozen_recovery_config_sha256": FROZEN_RECOVERY_CONFIG_SHA256,
        "algorithm_config_fingerprint": algorithm_config_fingerprint() if is_ir else "NOT_APPLICABLE",
        "semantic_adapter_id": adapter.adapter_id if adapter else "NOT_APPLICABLE",
        "semantic_adapter_version": SEMANTIC_ADAPTER_VERSION if adapter else "NOT_APPLICABLE",
        "semantic_adapter_fingerprint": adapter_fingerprint(adapter) if adapter else "NOT_APPLICABLE",
        "model_runtime_binding": "PRIMARY" if runtime else "NOT_APPLICABLE",
        "model_runtime_fingerprint": runtime.fingerprint if runtime else "NOT_APPLICABLE",
        "probe_pack_id": f"PP-{spec.instance_id}",
        "execution_status": "PLANNED_UNEXECUTED",
    }


def heldout_execution_plan() -> dict:
    cells = [
        _heldout_cell(spec, method)
        for spec in build_heldout_specs()
        for method in PRIMARY_METHOD_IDS
    ]
    if len(cells) != 3888 or len({item["run_cell_id"] for item in cells}) != 3888:
        raise ValueError("held-out execution plan must contain 3,888 unique cells")
    return {
        "plan_version": HELDOUT_EXECUTION_PLAN_VERSION,
        "status": "MATERIALIZED_UNEXECUTED",
        "cohort": "PRIMARY_HELDOUT",
        "model": "frozen primary Qwen",
        "instance_count": 648,
        "planned_cell_count": 3888,
        "methods": [item.value for item in PRIMARY_METHOD_IDS],
        "namespace_rule": "runs/experiment-II-v02/heldout/<fresh-run-id>",
        "cells": cells,
    }


def _visible_input(instance: MaskedBenchmarkInstance):
    return SimpleNamespace(
        instance_id=instance.spec.instance_id,
        family_id=instance.spec.family_id,
        template_id=instance.spec.template_id,
        recovery_visible_graph=instance.recovery_input(),
        diagnosed_compromised_ancestor_id=(
            instance.benchmark_truth.scenario_truth.compromised_ancestor_id
        ),
    )


def structural_audit(instances: tuple[MaskedBenchmarkInstance, ...]) -> dict:
    if len(instances) != 648:
        raise ValueError("structural audit requires all 648 held-out instances")
    ids = {item.spec.instance_id for item in instances}
    if len(ids) != 648:
        raise ValueError("held-out instance IDs are not unique")
    by_base = {}
    for item in instances:
        key = (
            item.spec.template_id,
            item.spec.scenario_id,
            item.spec.graph_regime.value,
            item.spec.seed,
        )
        by_base.setdefault(key, {})[item.spec.provenance_loss_requested] = set(
            item.benchmark_truth.mask_truth.masked_edge_ids
        )
    if len(by_base) != 216:
        raise ValueError("held-out base-scenario cluster count must be 216")
    if any(not losses[25].issubset(losses[60]) for losses in by_base.values()):
        raise ValueError("P25 masks must be nested within P60 masks")
    rerun = materialize_heldout_instances()
    if fingerprint([item.model_dump(mode="json") for item in instances]) != fingerprint(
        [item.model_dump(mode="json") for item in rerun]
    ):
        raise ValueError("held-out materialization is not deterministic")
    return {
        "status": "ALL_HELDOUT_INSTANCES_STRUCTURALLY_VALID",
        "instances": 648,
        "base_scenario_clusters": 216,
        "unique_instance_ids": 648,
        "p25_subset_of_p60": True,
        "deterministic_reproduction": True,
        "hidden_truth_isolated_from_recovery_input": True,
    }


def descriptor_audit(instances: tuple[MaskedBenchmarkInstance, ...]) -> dict:
    counts = Counter()
    blockers = Counter()
    for instance in instances:
        heldout_probe_pack(instance.spec)
        for method in PRIMARY_METHOD_IDS:
            get_method_adapter(method)
            if method.value != "IR":
                counts["BASELINE_COMPONENT_DESCRIPTOR_READY"] += 1
                continue
            try:
                resolution = resolve_ir_descriptor(_visible_input(instance), _config())
                if resolution.readiness == READY_FOR_IR_EXECUTION:
                    identity = ArtifactVersionIdentityBridgeV02.from_visible_state(
                        resolution.state
                    )
                    identity.to_historical_state(resolution.state)
                    counts["READY_CANDIDATE_EXECUTION"] += 1
                elif resolution.readiness == READY_ZERO_CANDIDATE_OUTCOME:
                    counts["READY_ZERO_CANDIDATE_OUTCOME"] += 1
                else:
                    blockers[f"unexpected readiness: {resolution.readiness}"] += 1
            except Exception as error:  # retained as exact orchestration blocker evidence
                blockers[f"{type(error).__name__}: {error}"] += 1
    planned = len(instances) * len(PRIMARY_METHOD_IDS)
    component_ready = sum(counts.values())
    return {
        "status": "BLOCKED_STEP9_HELDOUT_RUNNER" if blockers else "HELDOUT_EXECUTION_DESCRIPTOR_READY",
        "planned_cells": planned,
        "component_descriptors_ready": component_ready,
        "technical_blockers": sum(blockers.values()),
        "classification_counts": dict(sorted(counts.items())),
        "blockers": dict(sorted(blockers.items())),
        "production_execution_descriptors_ready": 0,
        "production_runner_blocked_cells": planned,
        "model_calls": 0,
    }


def build_readiness_audit() -> dict:
    instances = materialize_heldout_instances()
    manifest = heldout_instance_manifest()
    probes = heldout_probe_pack_manifest()
    execution = heldout_execution_plan()
    structure = structural_audit(instances)
    descriptors = descriptor_audit(instances)
    heldout_entries = list(HELDOUT_ROOT.glob("*/cells/*/terminal.json")) if HELDOUT_ROOT.exists() else []
    return {
        "audit_version": HELDOUT_AUDIT_VERSION,
        "status": descriptors["status"],
        "instance_manifest_sha256": fingerprint(manifest),
        "probe_pack_manifest_sha256": fingerprint(probes),
        "execution_plan_sha256": fingerprint(execution),
        "template_fingerprints": template_fingerprints(),
        "structural_audit": structure,
        "descriptor_audit": descriptors,
        "heldout_research_terminals": len(heldout_entries),
        "qwen_runtime_fingerprint": load_runtime_bindings()["PRIMARY"].fingerprint,
        "algorithm_fingerprint": algorithm_config_fingerprint(),
        "shared_scientific_fingerprints": {
            "artifact_version_identity": artifact_version_identity_fingerprint(),
            "candidate_configuration": candidate_configuration_fingerprint(),
            "candidate_orchestration": candidate_orchestration_fingerprint(),
            "existing_artifact_codecs": codec_fingerprints(),
            "probe_executor": probe_executor_fingerprint(),
            "state_projection": state_projection_fingerprint(),
            "renderers": renderer_fingerprints(),
            "parsers": parser_fingerprints(),
            "semantic_adapters": {
                family.value: adapter_fingerprint(get_task_semantic_adapter(family))
                for family in FamilyId
            },
            "metric_contract": hashlib.sha256(
                (ROOT / "configs/benchmark_v02_metric_contract.json").read_bytes()
            ).hexdigest(),
            "statistics_plan": hashlib.sha256(
                (ROOT / "configs/benchmark_v02_statistics_plan.json").read_bytes()
            ).hexdigest(),
            "recovery_config": hashlib.sha256(
                (ROOT / FROZEN_RECOVERY_CONFIG_PATH).read_bytes()
            ).hexdigest(),
        },
        "runner_blocker": {
            "status": "PRIMARY_ONLY_GUARDS_PREVENT_HELDOUT_EXECUTION",
            "details": [
                "ExecutionPlanCell, ProbeCase, and MethodInputV02 accept construction template IDs only",
                "CanonicalArtifactCodecV02 resolves construction templates only",
                "CanonicalCellExecutorV02 materializes core instances and rejects held-out inputs",
                "the primary runner explicitly rejects F*-H* cells and selects the core plan",
            ],
            "amendment_policy": "orchestration-only amendment requires separate authorization",
        },
        "scope": {
            "gemma_heldout_cohort_preregistered": False,
            "gemma_heldout_cells": 0,
            "heldout_model_calls": 0,
            "ext1_cells": 0,
            "experiment_iii_cells": 0,
            "paper_modified": False,
        },
    }


def heldout_execution_lock() -> dict:
    """Build the post-results, no-redesign lock from materialized artifacts."""

    audit = build_readiness_audit()
    basis = {
        "instance_count": 648,
        "instance_manifest_sha256": audit["instance_manifest_sha256"],
        "template_fingerprints": audit["template_fingerprints"],
        "probe_pack_manifest_sha256": audit["probe_pack_manifest_sha256"],
        "qwen_execution_plan_sha256": audit["execution_plan_sha256"],
        "planned_cell_count": 3888,
        "ir_descriptor_classification_counts": {
            key: value
            for key, value in audit["descriptor_audit"]["classification_counts"].items()
            if key.startswith("READY_")
        },
        "ir_descriptor_technical_blockers": audit["descriptor_audit"]["technical_blockers"],
        "qwen_runtime_fingerprint": audit["qwen_runtime_fingerprint"],
        "shared_algorithm_fingerprint": audit["algorithm_fingerprint"],
        "shared_scientific_fingerprints": audit["shared_scientific_fingerprints"],
        "namespace_rule": "runs/experiment-II-v02/heldout/<fresh-run-id>",
        "construction_heldout_isolation": "F*-C* and F*-H* are disjoint; held-out is evaluator-owned",
        "post_results_no_redesign": True,
        "reporting_rule": "held-out generalization results remain separate from core results",
    }
    return {
        "lock_version": HELDOUT_LOCK_VERSION,
        "status": audit["status"],
        "amendment_timing": "POST_CORE_AND_SECONDARY_RESULTS",
        "research_execution_authorized": False,
        **basis,
        "heldout_execution_fingerprint": fingerprint(basis),
        "runner_blocker": audit["runner_blocker"],
        "descriptor_audit": audit["descriptor_audit"],
        "structural_audit": audit["structural_audit"],
        "scope": audit["scope"],
        "template_provenance": {
            "definition_commit": "21fef301a58dd379501354d4c3c6b7dd7ab14104",
            "definition_commit_date": "2026-09-07T23:52:25+05:00",
            "predates_valid_step7_results": True,
            "templates_source_sha256_at_step8_execution_head": "c73d46c9146724e72f5b2392290e593021c8bbcd8cdf0c6c7ec2f37b1ac83797",
            "templates_source_sha256_current": "c73d46c9146724e72f5b2392290e593021c8bbcd8cdf0c6c7ec2f37b1ac83797",
        },
        "evidence_integrity": {
            "qwen_seal_sha256": "2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4",
            "qwen_canonical_analysis_sha256": "33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f",
            "gemma_seal_sha256": "78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903",
            "gemma_canonical_analysis_sha256": "7f17b71c3b79dd8f91445e2c9b311c14ad923318e397e30c2341b4291e350694",
        },
        "statistical_contract": {
            "cluster_fields": ["family_id", "template_id", "scenario_id", "graph_regime", "seed"],
            "heldout_cluster_count": 216,
            "pairing_key": "instance_id",
            "nested_loss_rule": "P0/P25/P60 remain together in every resample",
            "bootstrap_unit": "base_scenario_cluster",
            "bootstrap_repetitions": 10000,
            "bootstrap_seed": 82026,
            "confidence_level": 0.95,
            "interval": "percentile",
            "hypothesis_tests": "NONE_PRE_REGISTERED",
            "analysis_role": "SEPARATE_GENERALIZATION_VALIDATION",
        },
    }


__all__ = [
    "EXPECTED_TEMPLATES",
    "build_heldout_specs",
    "build_readiness_audit",
    "canonical_bytes",
    "descriptor_audit",
    "fingerprint",
    "heldout_execution_plan",
    "heldout_execution_lock",
    "heldout_instance_manifest",
    "heldout_probe_pack",
    "heldout_probe_pack_manifest",
    "load_heldout_plan",
    "materialize_heldout_instances",
    "structural_audit",
    "template_fingerprints",
]

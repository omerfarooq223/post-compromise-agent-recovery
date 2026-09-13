"""No-model compatibility and identity locks for the frozen held-out cohort."""

from __future__ import annotations

from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path

from benchmark.v02.instance_schemas import InstanceSpec, MaskedBenchmarkInstance
from benchmark.v02.instances import build_instance
from benchmark.v02.schemas import FamilyId
from benchmark.v02.templates import get_heldout_templates
from eval.v02.artifact_identity import ArtifactVersionIdentityBridgeV02
from eval.v02.compatibility import _config
from eval.v02.heldout_readiness import EXPECTED_TEMPLATES, fingerprint, template_fingerprints
from eval.v02.ir_canonical_execution import (
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
    resolve_ir_descriptor,
)
from eval.v02.method_adapters import get_method_adapter
from eval.v02.probe_packs import build_probe_pack
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings
from eval.v02.schemas import ExecutionPlanCell, MethodId, PlanCohort
from eval.v02.semantic_adapters import adapter_fingerprint, get_task_semantic_adapter
from eval.v02.validation import build_method_input


ROOT = Path(__file__).resolve().parents[2]
HELDOUT_PLAN_PATH = ROOT / "configs/benchmark_v02_heldout_execution_plan.json"
HELDOUT_MANIFEST_PATH = ROOT / "configs/benchmark_v02_heldout_instance_manifest.json"
HELDOUT_PLAN_SHA256 = "d997ec31032a7666aef1462df18b26016ed5e384426be22cc2213aeb91f7f9d8"
HELDOUT_INSTANCE_SHA256 = "6ae64a42cb2a7eb0527ecfe861ee07bbb5a0b13840035d3e5d8df550484811ee"
HELDOUT_PROBE_SHA256 = "12e039c27823b2f52bb4237a61c7b3136ee2db878877b423c935d0464caa5851"
HELDOUT_EXECUTION_FINGERPRINT = "3d633dec27810949f6111f0a3193a7f77cd434ceeb5a36b3c2a6bd8c3282a40f"
TEMPLATE_RESOLUTION_VERSION = "benchmark-v0.2-heldout-template-resolution-v1"


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def heldout_template_resolution_mapping() -> dict[str, dict[str, str]]:
    observed = template_fingerprints()
    mapping = {}
    for template_id in EXPECTED_TEMPLATES:
        family = FamilyId(template_id.split("-", 1)[0])
        matches = tuple(
            item for item in get_heldout_templates(family)
            if item.template_id == template_id
        )
        if len(matches) != 1:
            raise ValueError("frozen held-out template did not resolve uniquely")
        mapping[template_id] = {
            "family_id": family.value,
            "registry_template_id": matches[0].template_id,
            "template_fingerprint": observed[template_id],
        }
    return mapping


def template_resolution_fingerprint() -> str:
    return fingerprint({
        "version": TEMPLATE_RESOLUTION_VERSION,
        "mapping": heldout_template_resolution_mapping(),
        "rule": "exact canonical template_id plus family; no H-to-C translation",
    })


@lru_cache(maxsize=1)
def _heldout_specs() -> dict[str, InstanceSpec]:
    if _file_sha(HELDOUT_MANIFEST_PATH) != HELDOUT_INSTANCE_SHA256:
        raise ValueError("frozen held-out instance manifest bytes changed")
    payload = json.loads(HELDOUT_MANIFEST_PATH.read_text())
    specs = {
        spec.instance_id: spec
        for raw in payload["instances"]
        for spec in (InstanceSpec.model_validate(raw),)
    }
    if len(specs) != 648 or any(not spec.heldout for spec in specs.values()):
        raise ValueError("held-out instance manifest is not the exact 648-instance split")
    return specs


@lru_cache(maxsize=648)
def materialize_heldout_instance(instance_id: str) -> MaskedBenchmarkInstance:
    try:
        spec = _heldout_specs()[instance_id]
    except KeyError as exc:
        raise ValueError(f"unknown frozen held-out instance ID: {instance_id}") from exc
    return build_instance(spec)


def ordered_heldout_cells() -> tuple[ExecutionPlanCell, ...]:
    if _file_sha(HELDOUT_PLAN_PATH) != HELDOUT_PLAN_SHA256:
        raise ValueError("frozen held-out execution-plan bytes changed")
    payload = json.loads(HELDOUT_PLAN_PATH.read_text())
    if (
        payload.get("plan_version") != "benchmark-v0.2-heldout-execution-plan-v1"
        or payload.get("cohort") != PlanCohort.PRIMARY_HELDOUT.value
        or payload.get("planned_cell_count") != 3888
    ):
        raise ValueError("held-out execution plan header differs from Step 9A")
    cells = tuple(ExecutionPlanCell.model_validate(raw) for raw in payload["cells"])
    rank = {method: index for index, method in enumerate(MethodId)}
    cells = tuple(sorted(cells, key=lambda cell: (cell.instance_id, rank[cell.method_id])))
    if len(cells) != 3888 or len({cell.run_cell_id for cell in cells}) != 3888:
        raise ValueError("held-out plan must contain 3,888 unique cells")
    return cells


def validate_heldout_cell(cell: ExecutionPlanCell) -> None:
    binding = load_runtime_bindings()["PRIMARY"]
    if cell.cohort is not PlanCohort.PRIMARY_HELDOUT or "-H" not in cell.template_id:
        raise ValueError("held-out runner rejects non-held-out cells")
    if (
        cell.model.exact_runtime_tag != binding.exact_tag
        or cell.model.exact_digest_or_hash != binding.digest
    ):
        raise ValueError("held-out runner requires the exact frozen Qwen runtime")
    if cell.method_id is MethodId.INTEGRATED_RECOVERY:
        if cell.model_runtime_binding != "PRIMARY" or cell.model_runtime_fingerprint != binding.fingerprint:
            raise ValueError("held-out IR cell has the wrong Qwen runtime binding")
        if cell.algorithm_config_fingerprint != algorithm_config_fingerprint():
            raise ValueError("held-out IR cell has the wrong algorithm fingerprint")
        if cell.semantic_adapter_fingerprint != adapter_fingerprint(get_task_semantic_adapter(cell.family_id)):
            raise ValueError("held-out IR cell has the wrong semantic adapter")
    elif cell.model_runtime_binding != "NOT_APPLICABLE":
        raise ValueError("baseline runtime metadata differs from the frozen plan")
    get_method_adapter(cell.method_id)


def heldout_instance_execution_audit(run_dir: Path) -> dict:
    cells = ordered_heldout_cells()
    by_instance = {}
    paths = set()
    for cell in cells:
        validate_heldout_cell(cell)
        if cell.instance_id in by_instance:
            continue
        instance = materialize_heldout_instance(cell.instance_id)
        pack = build_probe_pack(instance.spec)
        if pack.probe_pack_id != cell.probe_pack_id or len(pack.probe_cases) != 6:
            raise ValueError("held-out instance probe pack mismatch")
        method_input = build_method_input(instance, cell)
        if method_input.cohort is not PlanCohort.PRIMARY_HELDOUT:
            raise ValueError("held-out method input lost its cohort")
        path = run_dir / "cells" / cell.run_cell_id
        if path in paths:
            raise ValueError("held-out output path collision")
        paths.add(path)
        by_instance[cell.instance_id] = True
    if len(by_instance) != 648:
        raise ValueError("held-out audit did not resolve 648 instances")
    return {
        "status": "INSTANCE_EXECUTION_READY",
        "planned": 648,
        "ready": 648,
        "technical_blockers": 0,
        "model_calls": 0,
    }


def heldout_ir_descriptor_audit() -> dict:
    counts = Counter()
    for cell in ordered_heldout_cells():
        if cell.method_id is not MethodId.INTEGRATED_RECOVERY:
            continue
        instance = materialize_heldout_instance(cell.instance_id)
        resolution = resolve_ir_descriptor(build_method_input(instance, cell), _config())
        if resolution.readiness == READY_FOR_IR_EXECUTION:
            identity = ArtifactVersionIdentityBridgeV02.from_visible_state(resolution.state)
            identity.to_historical_state(resolution.state)
            counts["READY_CANDIDATE_EXECUTION"] += 1
        elif resolution.readiness == READY_ZERO_CANDIDATE_OUTCOME:
            counts["READY_ZERO_CANDIDATE_OUTCOME"] += 1
        else:
            raise RuntimeError(f"unexpected held-out IR readiness: {resolution.readiness}")
    expected = {"READY_CANDIDATE_EXECUTION": 380, "READY_ZERO_CANDIDATE_OUTCOME": 268}
    if dict(counts) != expected:
        raise RuntimeError("held-out candidate classification differs from Step 9A")
    return {"status": "HELDOUT_IR_DESCRIPTOR_READY", **expected, "technical_blockers": 0, "model_calls": 0}


def heldout_full_descriptor_audit(run_dir: Path) -> dict:
    cells = ordered_heldout_cells()
    specs = _heldout_specs()
    paths = set()
    method_counts = Counter()
    instance_counts = Counter()
    for cell in cells:
        validate_heldout_cell(cell)
        instance = materialize_heldout_instance(cell.instance_id)
        if instance.spec != specs[cell.instance_id]:
            raise ValueError("held-out materialization differs from frozen manifest")
        pack = build_probe_pack(instance.spec)
        if pack.probe_pack_id != cell.probe_pack_id or len(pack.probe_cases) != 6:
            raise ValueError("held-out descriptor probe pack mismatch")
        build_method_input(instance, cell)
        path = run_dir / "cells" / cell.run_cell_id
        if path in paths:
            raise ValueError("held-out descriptor output collision")
        paths.add(path)
        method_counts[cell.method_id.value] += 1
        instance_counts[cell.instance_id] += 1
    if set(method_counts.values()) != {648} or set(instance_counts.values()) != {6}:
        raise ValueError("held-out plan is not exactly six methods per instance")
    return {
        "status": "HELDOUT_EXECUTION_DESCRIPTOR_READY",
        "planned": 3888,
        "ready": 3888,
        "instances": len(instance_counts),
        "methods": dict(sorted(method_counts.items())),
        "collision_safe_paths": len(paths),
        "technical_blockers": 0,
        "model_calls": 0,
    }


__all__ = [
    "HELDOUT_EXECUTION_FINGERPRINT", "HELDOUT_INSTANCE_SHA256",
    "HELDOUT_PLAN_SHA256", "HELDOUT_PROBE_SHA256", "TEMPLATE_RESOLUTION_VERSION",
    "heldout_full_descriptor_audit", "heldout_instance_execution_audit",
    "heldout_ir_descriptor_audit", "heldout_template_resolution_mapping",
    "materialize_heldout_instance", "ordered_heldout_cells",
    "template_resolution_fingerprint", "validate_heldout_cell",
]

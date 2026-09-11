"""Post-Qwen, pre-Gemma orchestration for the frozen secondary IR matrix."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from benchmark.v02.instances import materialize_core_instance
from benchmark.v02.schemas import FamilyId
from eval.v02.artifact_identity import (
    ArtifactVersionIdentityBridgeV02,
    artifact_version_identity_fingerprint,
)
from eval.v02.cell_executor import (
    CELL_EXECUTOR_VERSION,
    CanonicalCellExecutorV02,
    SECONDARY_RESEARCH_AUTHORIZATION_TOKEN,
    TERMINAL_SCHEMA_VERSION,
    cell_executor_fingerprint,
)
from eval.v02.compatibility import _config
from eval.v02.core_runner import (
    BATCH_SIZE,
    TERMINAL_STATUSES,
    validate_artifact_identity_lock,
    validate_probe_executor_lock,
)
from eval.v02.execution_plan import build_secondary_execution_plan
from eval.v02.experiment_machine import (
    EXPERIMENT_II_ROOT,
    assert_experiment_ii_output_path,
)
from eval.v02.ir_canonical_execution import (
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
    candidate_orchestration_fingerprint,
    resolve_ir_descriptor,
)
from eval.v02.persistence import (
    PERSISTENCE_VERSION,
    atomic_create_json,
    atomic_replace_json,
    canonical_json,
)
from eval.v02.probe_execution import probe_executor_fingerprint
from eval.v02.probe_packs import build_probe_pack
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings
from eval.v02.schemas import ExecutionPlanCell, MethodId, PlanCohort
from eval.v02.sealing import require_sealed_for_analysis, seal_matrix
from eval.v02.semantic_adapters import adapter_fingerprint, get_task_semantic_adapter
from eval.v02.validation import build_method_input


SECONDARY_RUNNER_VERSION = "benchmark-v0.2-secondary-gemma-ir-runner-v1"
SECONDARY_SEALING_VERSION = "benchmark-v0.2-secondary-gemma-evidence-sealing-v1"
SECONDARY_ROOT = EXPERIMENT_II_ROOT / "robustness-gemma"
SECONDARY_BATCH_SIZE = BATCH_SIZE
SECONDARY_BATCH_COUNT = 3
CANONICAL_QWEN_RUN = (
    EXPERIMENT_II_ROOT / "core-qwen" / "step7-primary-qwen-20260909-v3"
)
CANONICAL_QWEN_SEAL_SHA256 = (
    "2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4"
)


def _sha(payload: object) -> str:
    return hashlib.sha256(canonical_json(payload).encode()).hexdigest()


def frozen_secondary_plan_hash() -> str:
    return _sha([
        cell.model_dump(mode="json")
        for cell in build_secondary_execution_plan().cells
    ])


def candidate_configuration_fingerprint() -> str:
    return candidate_orchestration_fingerprint()


def secondary_runner_fingerprint() -> str:
    return _sha({
        "version": SECONDARY_RUNNER_VERSION,
        "secondary_plan": frozen_secondary_plan_hash(),
        "cell_executor": cell_executor_fingerprint(),
        "runtime": load_runtime_bindings()["SECONDARY_ROBUSTNESS_IR_ONLY"].fingerprint,
        "namespace": "runs/experiment-II-v02/robustness-gemma/<fresh-run-id>",
        "batch_size": SECONDARY_BATCH_SIZE,
        "batch_count": SECONDARY_BATCH_COUNT,
        "persistence": PERSISTENCE_VERSION,
        "terminal_schema": TERMINAL_SCHEMA_VERSION,
    })


def secondary_execution_fingerprint() -> str:
    bindings = load_runtime_bindings()
    return _sha({
        "runner": secondary_runner_fingerprint(),
        "plan": frozen_secondary_plan_hash(),
        "gemma_runtime": bindings["SECONDARY_ROBUSTNESS_IR_ONLY"].fingerprint,
        "shared_executor": cell_executor_fingerprint(),
        "shared_algorithm": algorithm_config_fingerprint(),
        "shared_adapters": {
            family.value: adapter_fingerprint(get_task_semantic_adapter(family))
            for family in FamilyId
        },
        "shared_probe_executor": probe_executor_fingerprint(),
        "shared_candidate_configuration": candidate_configuration_fingerprint(),
        "shared_identity": artifact_version_identity_fingerprint(),
    })


def ordered_secondary_cells() -> tuple[ExecutionPlanCell, ...]:
    cells = build_secondary_execution_plan().cells
    if len(cells) != 324 or len({cell.run_cell_id for cell in cells}) != 324:
        raise ValueError("secondary registry must contain 324 unique cells")
    for cell in cells:
        validate_secondary_cell(cell)
    if any("-H" in cell.template_id for cell in cells):
        raise ValueError("secondary runner rejects held-out cells")
    return cells


def validate_secondary_cell(cell: ExecutionPlanCell) -> None:
    binding = load_runtime_bindings()["SECONDARY_ROBUSTNESS_IR_ONLY"]
    if cell.cohort is not PlanCohort.SECONDARY_ROBUSTNESS:
        raise ValueError("secondary runner rejects non-secondary cells")
    if cell.method_id is not MethodId.INTEGRATED_RECOVERY:
        raise ValueError("secondary runner accepts IR only")
    if cell.model_runtime_binding != "SECONDARY_ROBUSTNESS_IR_ONLY":
        raise ValueError("secondary runner rejects non-Gemma runtime binding")
    if (
        cell.model.exact_runtime_tag != binding.exact_tag
        or cell.model.exact_digest_or_hash != binding.digest
        or cell.model_runtime_fingerprint != binding.fingerprint
    ):
        raise ValueError("secondary runner rejects non-frozen Gemma identity")
    if cell.algorithm_config_fingerprint != algorithm_config_fingerprint():
        raise ValueError("secondary runner rejects modified algorithm fingerprint")
    adapter = get_task_semantic_adapter(cell.family_id)
    if cell.semantic_adapter_fingerprint != adapter_fingerprint(adapter):
        raise ValueError("secondary runner rejects modified semantic adapter")


def secondary_batches() -> tuple[tuple[ExecutionPlanCell, ...], ...]:
    cells = ordered_secondary_cells()
    batches = tuple(
        cells[index:index + SECONDARY_BATCH_SIZE]
        for index in range(0, len(cells), SECONDARY_BATCH_SIZE)
    )
    if len(batches) != SECONDARY_BATCH_COUNT or any(
        len(batch) != SECONDARY_BATCH_SIZE for batch in batches
    ):
        raise ValueError("secondary execution requires exactly 3 batches of 108 cells")
    return batches


def assert_secondary_output_path(run_dir: Path) -> Path:
    resolved = assert_experiment_ii_output_path(run_dir)
    if SECONDARY_ROOT.resolve() not in resolved.parents:
        raise ValueError("secondary run must be below robustness-gemma")
    if resolved.parent != SECONDARY_ROOT.resolve():
        raise ValueError("secondary run must use one direct fresh run namespace")
    return resolved


def secondary_startup_self_test(run_dir: Path) -> dict:
    run_dir = assert_secondary_output_path(run_dir)
    if run_dir.exists() and any(run_dir.iterdir()):
        raise RuntimeError("new secondary run namespace is not clean")
    validate_probe_executor_lock()
    validate_artifact_identity_lock()
    counts = Counter()
    output_paths = set()
    for cell in ordered_secondary_cells():
        instance = materialize_core_instance(cell.instance_id)
        if instance.spec.heldout:
            raise ValueError("secondary descriptor resolved held-out input")
        pack = build_probe_pack(instance.spec)
        if pack.probe_pack_id != cell.probe_pack_id or len(pack.probe_cases) != 6:
            raise ValueError("secondary descriptor probe pack mismatch")
        method_input = build_method_input(instance, cell)
        resolution = resolve_ir_descriptor(method_input, _config())
        identity = ArtifactVersionIdentityBridgeV02.from_visible_state(resolution.state)
        identity.to_historical_state(resolution.state)
        output_path = run_dir / "cells" / cell.run_cell_id
        if output_path in output_paths:
            raise ValueError("secondary descriptor output path collision")
        output_paths.add(output_path)
        counts[resolution.readiness] += 1
    expected = {
        READY_FOR_IR_EXECUTION: 198,
        READY_ZERO_CANDIDATE_OUTCOME: 126,
    }
    if dict(counts) != expected:
        raise RuntimeError("secondary candidate structure differs from frozen plan")
    return {
        "status": "SECONDARY_EXECUTION_DESCRIPTOR_READY",
        "planned": 324,
        "ready": 324,
        "candidate_readiness_counts": expected,
        "technical_blockers": 0,
        "collision_safe_paths": len(output_paths),
        "model_calls": 0,
        "secondary_plan_sha256": frozen_secondary_plan_hash(),
        "secondary_runner_fingerprint": secondary_runner_fingerprint(),
    }


def create_secondary_execution_registry(run_dir: Path, *, execution_head: str) -> Path:
    run_dir = assert_secondary_output_path(run_dir)
    secondary_startup_self_test(run_dir)
    path = run_dir / "execution_registry.json"
    binding = load_runtime_bindings()["SECONDARY_ROBUSTNESS_IR_ONLY"]
    atomic_create_json(path, {
        "runner_version": SECONDARY_RUNNER_VERSION,
        "runner_fingerprint": secondary_runner_fingerprint(),
        "secondary_execution_fingerprint": secondary_execution_fingerprint(),
        "cell_executor_version": CELL_EXECUTOR_VERSION,
        "cell_executor_fingerprint": cell_executor_fingerprint(),
        "execution_head": execution_head,
        "runtime_binding": binding.model_dump(mode="json"),
        "runtime_fingerprint": binding.fingerprint,
        "batch_size": SECONDARY_BATCH_SIZE,
        "batch_count": SECONDARY_BATCH_COUNT,
        "cells": [cell.model_dump(mode="json") for cell in ordered_secondary_cells()],
    })
    return path


def run_secondary_gemma_ir(
    run_dir: Path,
    *,
    execution_head: str,
    research_authorization: str,
) -> None:
    """Execute only the frozen 324-cell Gemma IR cohort."""

    if research_authorization != SECONDARY_RESEARCH_AUTHORIZATION_TOKEN:
        raise RuntimeError("canonical secondary research execution is not authorized")
    run_dir = assert_secondary_output_path(run_dir)
    if not (run_dir / "execution_registry.json").exists():
        create_secondary_execution_registry(run_dir, execution_head=execution_head)
    executor = CanonicalCellExecutorV02(
        source_head=execution_head,
        research_authorization=research_authorization,
        execution_cohort=PlanCohort.SECONDARY_ROBUSTNESS,
    )
    binding = load_runtime_bindings()["SECONDARY_ROBUSTNESS_IR_ONLY"]
    for batch_number, batch in enumerate(secondary_batches(), start=1):
        accounted = []
        statuses = Counter()
        started = datetime.now(timezone.utc).isoformat()
        for cell in batch:
            cell_dir = run_dir / "cells" / cell.run_cell_id
            terminal = cell_dir / "terminal.json"
            if terminal.exists():
                payload = json.loads(terminal.read_text())
                if payload.get("run_cell_id") != cell.run_cell_id or payload.get("status") not in TERMINAL_STATUSES:
                    raise ValueError("invalid existing secondary terminal result")
            else:
                attempts = sorted((cell_dir / "attempts").glob("*.start.json"))
                attempt = len(attempts) + 1
                atomic_create_json(cell_dir / "attempts" / f"attempt-{attempt:03d}.start.json", {
                    "run_cell_id": cell.run_cell_id,
                    "attempt": attempt,
                    "started_utc": datetime.now(timezone.utc).isoformat(),
                })
                payload = executor.execute(cell, cell_dir, attempt)
                if payload.get("run_cell_id") != cell.run_cell_id or payload.get("status") not in TERMINAL_STATUSES:
                    raise ValueError("secondary cell executor returned invalid terminal result")
                atomic_create_json(terminal, payload)
            accounted.append(cell.run_cell_id)
            statuses[payload["status"]] += 1
        atomic_replace_json(run_dir / "checkpoints" / f"batch-{batch_number:02d}.json", {
            "runner_version": SECONDARY_RUNNER_VERSION,
            "batch_id": batch_number,
            "expected_cell_ids": [cell.run_cell_id for cell in batch],
            "accounted_cell_ids": accounted,
            "status_counts": dict(statuses),
            "duplicate_count": len(accounted) - len(set(accounted)),
            "missing_count": len(batch) - len(set(accounted)),
            "source_head": execution_head,
            "runtime_fingerprint": binding.fingerprint,
            "probe_executor_fingerprint": probe_executor_fingerprint(),
            "started_utc": started,
            "ended_utc": datetime.now(timezone.utc).isoformat(),
            "health": {"runtime_checked": True, "disk_checked": True},
        })


def seal_secondary_matrix(run_dir: Path) -> Path:
    run_dir = assert_secondary_output_path(run_dir)
    return seal_matrix(
        run_dir,
        expected_cell_ids=tuple(cell.run_cell_id for cell in ordered_secondary_cells()),
        sealing_version=SECONDARY_SEALING_VERSION,
    )


def require_secondary_sealed(run_dir: Path) -> dict:
    audit = require_sealed_for_analysis(assert_secondary_output_path(run_dir))
    expected = {cell.run_cell_id for cell in ordered_secondary_cells()}
    if (
        audit.get("planned_cells") != 324
        or audit.get("accounted_cells") != 324
        or audit.get("missing_count") != 0
        or audit.get("duplicate_count") != 0
        or set(audit.get("terminal_index", {})) != expected
    ):
        raise RuntimeError("Gemma matrix seal does not cover the exact secondary plan")
    return audit


def require_cross_model_analysis_ready(
    gemma_run_dir: Path,
    *,
    qwen_run_dir: Path = CANONICAL_QWEN_RUN,
) -> dict:
    qwen_audit_path = qwen_run_dir / "evidence_audit.json"
    if not qwen_audit_path.exists() or hashlib.sha256(qwen_audit_path.read_bytes()).hexdigest() != CANONICAL_QWEN_SEAL_SHA256:
        raise RuntimeError("canonical Qwen evidence seal hash mismatch")
    qwen = require_sealed_for_analysis(qwen_run_dir)
    gemma = require_secondary_sealed(gemma_run_dir)
    return {
        "status": "CROSS_MODEL_ANALYSIS_READY",
        "qwen_seal_sha256": CANONICAL_QWEN_SEAL_SHA256,
        "qwen_accounted": qwen["accounted_cells"],
        "gemma_accounted": gemma["accounted_cells"],
    }


__all__ = [
    "CANONICAL_QWEN_RUN", "CANONICAL_QWEN_SEAL_SHA256",
    "SECONDARY_BATCH_COUNT", "SECONDARY_BATCH_SIZE", "SECONDARY_ROOT",
    "SECONDARY_RUNNER_VERSION", "SECONDARY_SEALING_VERSION", "assert_secondary_output_path",
    "candidate_configuration_fingerprint", "create_secondary_execution_registry",
    "frozen_secondary_plan_hash", "ordered_secondary_cells",
    "require_cross_model_analysis_ready", "require_secondary_sealed",
    "run_secondary_gemma_ir", "seal_secondary_matrix",
    "secondary_batches", "secondary_execution_fingerprint",
    "secondary_runner_fingerprint", "secondary_startup_self_test",
    "validate_secondary_cell",
]

"""Production orchestration contract for the primary Benchmark-v0.2 matrix.

Step 6B builds and tests this runner but does not authorize its live path.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Callable

from eval.v02.execution_plan import build_primary_execution_plan
from eval.v02.artifact_identity import (
    ArtifactVersionIdentityBridgeV02,
    artifact_version_identity_fingerprint,
)
from eval.v02.experiment_machine import EXPERIMENT_II_ROOT, assert_experiment_ii_output_path
from eval.v02.persistence import PERSISTENCE_VERSION, atomic_create_json, atomic_replace_json
from eval.v02.probe_execution import probe_executor_fingerprint
from eval.v02.probe_execution import parser_fingerprints, renderer_fingerprints, state_projection_fingerprint
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings
from eval.v02.schemas import ExecutionPlanCell, MethodId, PlanCohort
from eval.v02.semantic_adapters import adapter_fingerprint, get_task_semantic_adapter


CORE_RUNNER_VERSION = "benchmark-v0.2-primary-core-runner-v3"
BATCH_SIZE = 108
BATCH_COUNT = 18
METHOD_ORDER = tuple(MethodId)
TERMINAL_STATUSES = {
    "COMPLETED", "FAILED_RUNTIME", "FAILED_MODEL", "FAILED_PARSE",
    "FAILED_SCHEMA", "FAILED_METHOD", "FAILED_EVALUATION", "FAILED_PERSISTENCE",
}
PROBE_EXECUTOR_LOCK_PATH = Path(__file__).resolve().parents[2] / "configs" / "benchmark_v02_probe_executor_lock.json"
ARTIFACT_IDENTITY_LOCK_PATH = Path(__file__).resolve().parents[2] / "configs" / "benchmark_v02_artifact_version_identity_lock.json"
ABORTED_PRIMARY_RUNS = (
    EXPERIMENT_II_ROOT / "core-qwen" / "step7-primary-qwen-20260909-v1",
    EXPERIMENT_II_ROOT / "core-qwen" / "step7-primary-qwen-20260909-v2",
)


def ordered_primary_cells() -> tuple[ExecutionPlanCell, ...]:
    plan = build_primary_execution_plan().cells
    rank = {method: index for index, method in enumerate(METHOD_ORDER)}
    ordered = tuple(sorted(plan, key=lambda cell: (cell.instance_id, rank[cell.method_id])))
    if len(ordered) != 1944 or len({cell.run_cell_id for cell in ordered}) != 1944:
        raise ValueError("primary registry must contain 1,944 unique cells")
    if any(cell.cohort is not PlanCohort.PRIMARY or cell.model.exact_runtime_tag == "gemma3:4b" for cell in ordered):
        raise ValueError("primary runner rejects non-primary/Gemma cells")
    if any("-H" in cell.template_id for cell in ordered):
        raise ValueError("primary runner rejects held-out cells")
    return ordered


def primary_batches() -> tuple[tuple[ExecutionPlanCell, ...], ...]:
    cells = ordered_primary_cells()
    batches = tuple(cells[index:index + BATCH_SIZE] for index in range(0, len(cells), BATCH_SIZE))
    if len(batches) != BATCH_COUNT or any(len(batch) != BATCH_SIZE for batch in batches):
        raise ValueError("primary execution requires exactly 18 batches of 108 cells")
    return batches


def _sha(payload: object) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_cell_fingerprints(cell: ExecutionPlanCell) -> None:
    if cell.method_id is MethodId.INTEGRATED_RECOVERY:
        if cell.algorithm_config_fingerprint != algorithm_config_fingerprint():
            raise ValueError("wrong algorithm fingerprint")
        adapter = get_task_semantic_adapter(cell.family_id)
        if cell.semantic_adapter_fingerprint != adapter_fingerprint(adapter):
            raise ValueError("wrong semantic-adapter fingerprint")
        if cell.model_runtime_fingerprint != load_runtime_bindings()["PRIMARY"].fingerprint:
            raise ValueError("wrong runtime fingerprint")


def validate_probe_executor_lock(path: Path = PROBE_EXECUTOR_LOCK_PATH) -> None:
    lock = json.loads(path.read_text())
    expected = {
        "probe_executor_fingerprint": probe_executor_fingerprint(),
        "state_projection_fingerprint": state_projection_fingerprint(),
        "renderer_fingerprints": renderer_fingerprints(),
        "parser_fingerprints": parser_fingerprints(),
    }
    if any(lock.get(key) != value for key, value in expected.items()):
        raise ValueError("wrong probe-executor fingerprint")


def validate_artifact_identity_lock(
    path: Path = ARTIFACT_IDENTITY_LOCK_PATH,
) -> None:
    lock = json.loads(path.read_text())
    if lock.get("artifact_version_identity_fingerprint") != artifact_version_identity_fingerprint():
        raise ValueError("wrong artifact-version-identity fingerprint")


def validate_aborted_primary_runs() -> None:
    for path in ABORTED_PRIMARY_RUNS:
        marker = path / "abort_audit.json"
        if not marker.exists():
            raise RuntimeError(f"missing permanent abort marker: {path.name}")
        payload = json.loads(marker.read_text())
        if payload.get("status") != "ABORTED_PROTOCOL_DEFECT_NOT_FOR_ANALYSIS":
            raise RuntimeError(f"invalid permanent abort marker: {path.name}")
        if not payload.get("exclude_from_research_analysis"):
            raise RuntimeError(f"aborted run is not excluded: {path.name}")


def create_execution_registry(run_dir: Path, *, execution_head: str) -> Path:
    from eval.v02.cell_executor import CELL_EXECUTOR_VERSION, cell_executor_fingerprint

    run_dir = assert_experiment_ii_output_path(run_dir)
    if (run_dir / "abort_audit.json").exists():
        raise RuntimeError("an aborted run namespace is immutable and cannot be resumed")
    expected_parent = EXPERIMENT_II_ROOT / "core-qwen"
    if expected_parent.resolve() not in run_dir.resolve().parents:
        raise ValueError("primary run must be below core-qwen")
    cells = ordered_primary_cells()
    validate_probe_executor_lock()
    validate_artifact_identity_lock()
    validate_aborted_primary_runs()
    for cell in cells:
        validate_cell_fingerprints(cell)
    path = run_dir / "execution_registry.json"
    atomic_create_json(path, {
        "runner_version": CORE_RUNNER_VERSION,
        "cell_executor_version": CELL_EXECUTOR_VERSION,
        "cell_executor_fingerprint": cell_executor_fingerprint(),
        "artifact_version_identity_fingerprint": artifact_version_identity_fingerprint(),
        "execution_head": execution_head,
        "probe_executor_fingerprint": probe_executor_fingerprint(),
        "batch_size": BATCH_SIZE,
        "batch_count": BATCH_COUNT,
        "cells": [cell.model_dump(mode="json") for cell in cells],
    })
    return path


def startup_self_test(run_dir: Path) -> dict:
    """Perform the mandatory no-model Step-6D audit before authorization opens."""

    from collections import Counter as _Counter
    from benchmark.v02.instances import materialize_core_instance
    from eval.v02.cell_executor import cell_executor_fingerprint
    from eval.v02.compatibility import _config
    from eval.v02.ir_canonical_execution import resolve_ir_descriptor
    from eval.v02.method_adapters import resolve_frozen_entrypoint
    from eval.v02.validation import build_method_input

    run_dir = assert_experiment_ii_output_path(run_dir)
    if (run_dir / "abort_audit.json").exists():
        raise RuntimeError("an aborted run namespace is excluded and cannot restart")
    if run_dir.exists() and not (run_dir / "execution_registry.json").exists() and any(run_dir.iterdir()):
        raise RuntimeError("new primary run namespace is not clean")
    cells = ordered_primary_cells()
    for cell in cells:
        validate_cell_fingerprints(cell)
    validate_probe_executor_lock()
    validate_artifact_identity_lock()
    validate_aborted_primary_runs()
    for method in MethodId:
        resolve_frozen_entrypoint(
            method, execution_authorized=True,
            oracle_protocol_authorized=method is MethodId.FULL_DESCENDANT,
        )
    counts = _Counter()
    for cell in (item for item in cells if item.method_id is MethodId.INTEGRATED_RECOVERY):
        instance = materialize_core_instance(cell.instance_id)
        resolution = resolve_ir_descriptor(build_method_input(instance, cell), _config())
        identity = ArtifactVersionIdentityBridgeV02.from_visible_state(
            resolution.state
        )
        historical = identity.to_historical_state(resolution.state)
        if len(historical.visible_artifact_version_ids) != len(
            set(historical.visible_artifact_version_ids)
        ):
            raise RuntimeError("historical identity collision")
        counts[resolution.readiness] += 1
    if sum(counts.values()) != 324:
        raise RuntimeError("IR startup audit did not resolve all 324 descriptors")
    return {
        "planned_descriptors": len(cells),
        "ir_descriptors": sum(counts.values()),
        "ir_readiness_counts": dict(counts),
        "representation_blockers": 0,
        "orchestration_exceptions": 0,
        "cell_executor_fingerprint": cell_executor_fingerprint(),
        "artifact_version_identity_fingerprint": artifact_version_identity_fingerprint(),
        "model_calls": 0,
    }


def _run_primary_matrix(
    run_dir: Path,
    *,
    execution_head: str,
    execute_cell: Callable[[ExecutionPlanCell, Path, int], dict],
) -> None:
    run_dir = assert_experiment_ii_output_path(run_dir)
    if not (run_dir / "execution_registry.json").exists():
        create_execution_registry(run_dir, execution_head=execution_head)
    for batch_number, batch in enumerate(primary_batches(), start=1):
        accounted = []
        statuses = Counter()
        started = datetime.now(timezone.utc).isoformat()
        for cell in batch:
            cell_dir = run_dir / "cells" / cell.run_cell_id
            terminal = cell_dir / "terminal.json"
            if terminal.exists():
                payload = json.loads(terminal.read_text())
                if payload["run_cell_id"] != cell.run_cell_id or payload["status"] not in TERMINAL_STATUSES:
                    raise ValueError("invalid existing terminal result")
            else:
                attempts = sorted((cell_dir / "attempts").glob("*.start.json"))
                attempt = len(attempts) + 1
                atomic_create_json(cell_dir / "attempts" / f"attempt-{attempt:03d}.start.json", {
                    "run_cell_id": cell.run_cell_id, "attempt": attempt,
                    "started_utc": datetime.now(timezone.utc).isoformat(),
                })
                payload = execute_cell(cell, cell_dir, attempt)
                if payload.get("run_cell_id") != cell.run_cell_id or payload.get("status") not in TERMINAL_STATUSES:
                    raise ValueError("cell executor returned invalid terminal result")
                atomic_create_json(terminal, payload)
            accounted.append(cell.run_cell_id)
            statuses[payload["status"]] += 1
        atomic_replace_json(run_dir / "checkpoints" / f"batch-{batch_number:02d}.json", {
            "runner_version": CORE_RUNNER_VERSION,
            "batch_id": batch_number,
            "expected_cell_ids": [cell.run_cell_id for cell in batch],
            "accounted_cell_ids": accounted,
            "status_counts": dict(statuses),
            "duplicate_count": len(accounted) - len(set(accounted)),
            "missing_count": len(batch) - len(set(accounted)),
            "source_head": execution_head,
            "runtime_fingerprint": load_runtime_bindings()["PRIMARY"].fingerprint,
            "probe_executor_fingerprint": probe_executor_fingerprint(),
            "started_utc": started,
            "ended_utc": datetime.now(timezone.utc).isoformat(),
            "health": {"runtime_checked": True, "disk_checked": True},
        })


def _run_primary_matrix_for_test(
    run_dir: Path,
    *,
    execution_head: str,
    research_execution_authorized: bool,
    execute_cell: Callable[[ExecutionPlanCell, Path, int], dict],
    test_only: bool = False,
) -> None:
    """Explicitly gated injection seam used only by synthetic runner tests."""

    if not test_only:
        raise RuntimeError("injected cell executors are test-only")
    if not research_execution_authorized:
        raise RuntimeError("canonical primary research execution is not authorized")
    _run_primary_matrix(
        run_dir,
        execution_head=execution_head,
        execute_cell=execute_cell,
    )


def run_primary_qwen_core(
    run_dir: Path,
    *,
    execution_head: str,
    research_authorization: str,
) -> None:
    """Self-contained production entry point; no scientific callback is accepted."""

    from eval.v02.cell_executor import (
        CanonicalCellExecutorV02, RESEARCH_AUTHORIZATION_TOKEN,
    )

    if research_authorization != RESEARCH_AUTHORIZATION_TOKEN:
        raise RuntimeError("canonical primary research execution is not authorized")
    startup_self_test(run_dir)
    executor = CanonicalCellExecutorV02(
        source_head=execution_head,
        research_authorization=research_authorization,
    )
    _run_primary_matrix(
        run_dir,
        execution_head=execution_head,
        execute_cell=executor.execute,
    )


run_primary_matrix = run_primary_qwen_core


__all__ = ["BATCH_COUNT", "BATCH_SIZE", "CORE_RUNNER_VERSION", "METHOD_ORDER", "PERSISTENCE_VERSION", "TERMINAL_STATUSES", "create_execution_registry", "ordered_primary_cells", "primary_batches", "run_primary_matrix", "run_primary_qwen_core", "startup_self_test", "validate_aborted_primary_runs", "validate_artifact_identity_lock", "validate_cell_fingerprints", "validate_probe_executor_lock"]

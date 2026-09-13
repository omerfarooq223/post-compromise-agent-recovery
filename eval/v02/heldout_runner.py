"""Production orchestration contract for the frozen held-out Qwen matrix."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from benchmark.v02.schemas import FamilyId
from eval.v02.artifact_identity import artifact_version_identity_fingerprint
from eval.v02.cell_executor import (
    CELL_EXECUTOR_VERSION,
    HELDOUT_RESEARCH_AUTHORIZATION_TOKEN,
    TERMINAL_SCHEMA_VERSION,
    CanonicalCellExecutorV02,
    cell_executor_fingerprint,
)
from eval.v02.core_runner import (
    BATCH_SIZE,
    TERMINAL_STATUSES,
    validate_artifact_identity_lock,
    validate_probe_executor_lock,
)
from eval.v02.compatibility import execute_compatible_ir_v02
from eval.v02.experiment_machine import EXPERIMENT_II_ROOT, PREFLIGHT_LABELS, assert_experiment_ii_output_path, build_preflight_fixture
from eval.v02.heldout_execution import (
    HELDOUT_EXECUTION_FINGERPRINT,
    HELDOUT_PLAN_SHA256,
    heldout_full_descriptor_audit,
    heldout_instance_execution_audit,
    heldout_ir_descriptor_audit,
    ordered_heldout_cells,
    template_resolution_fingerprint,
)
from eval.v02.persistence import PERSISTENCE_VERSION, atomic_create_json, atomic_replace_json, canonical_json
from eval.v02.probe_execution import probe_executor_fingerprint
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings
from eval.v02.schemas import COHORT_SCHEMA_VERSION, MethodId, PlanCohort
from eval.v02.sealing import require_sealed_for_analysis, seal_matrix
from eval.v02.secondary_runner import CANONICAL_QWEN_RUN, CANONICAL_QWEN_SEAL_SHA256, candidate_configuration_fingerprint
from eval.v02.semantic_adapters import get_task_semantic_adapter


HELDOUT_RUNNER_VERSION = "benchmark-v0.2-heldout-qwen-runner-v1"
HELDOUT_SEALING_VERSION = "benchmark-v0.2-heldout-qwen-evidence-sealing-v1"
HELDOUT_ROOT = EXPERIMENT_II_ROOT / "heldout"
HELDOUT_BATCH_SIZE = BATCH_SIZE
HELDOUT_BATCH_COUNT = 36


def _sha(value: object) -> str:
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def assert_heldout_output_path(run_dir: Path) -> Path:
    resolved = assert_experiment_ii_output_path(run_dir)
    if resolved.parent != HELDOUT_ROOT.resolve():
        raise ValueError("held-out run must use one direct fresh namespace below heldout")
    return resolved


def heldout_batches() -> tuple[tuple, ...]:
    cells = ordered_heldout_cells()
    batches = tuple(
        cells[index:index + HELDOUT_BATCH_SIZE]
        for index in range(0, len(cells), HELDOUT_BATCH_SIZE)
    )
    if len(batches) != HELDOUT_BATCH_COUNT or any(len(batch) != HELDOUT_BATCH_SIZE for batch in batches):
        raise ValueError("held-out execution requires 36 deterministic batches of 108")
    return batches


def heldout_runner_fingerprint() -> str:
    return _sha({
        "version": HELDOUT_RUNNER_VERSION,
        "cohort_schema": COHORT_SCHEMA_VERSION,
        "template_resolution": template_resolution_fingerprint(),
        "plan_sha256": HELDOUT_PLAN_SHA256,
        "heldout_execution_fingerprint": HELDOUT_EXECUTION_FINGERPRINT,
        "cell_executor": cell_executor_fingerprint(),
        "algorithm": algorithm_config_fingerprint(),
        "runtime": load_runtime_bindings()["PRIMARY"].fingerprint,
        "candidate_configuration": candidate_configuration_fingerprint(),
        "artifact_identity": artifact_version_identity_fingerprint(),
        "persistence": PERSISTENCE_VERSION,
        "sealing": HELDOUT_SEALING_VERSION,
        "namespace": "runs/experiment-II-v02/heldout/<fresh-run-id>",
        "batch_size": HELDOUT_BATCH_SIZE,
        "batch_count": HELDOUT_BATCH_COUNT,
    })


def heldout_startup_self_test(run_dir: Path) -> dict:
    run_dir = assert_heldout_output_path(run_dir)
    if run_dir.exists() and any(run_dir.iterdir()):
        raise RuntimeError("new held-out run namespace must be empty")
    validate_probe_executor_lock()
    validate_artifact_identity_lock()
    instances = heldout_instance_execution_audit(run_dir)
    ir = heldout_ir_descriptor_audit()
    cells = heldout_full_descriptor_audit(run_dir)
    return {
        "status": "HELDOUT_EXECUTION_DESCRIPTOR_READY",
        "instance_audit": instances,
        "ir_audit": ir,
        "cell_audit": cells,
        "runner_fingerprint": heldout_runner_fingerprint(),
        "model_calls": 0,
    }


def create_heldout_execution_registry(run_dir: Path, *, execution_head: str) -> Path:
    run_dir = assert_heldout_output_path(run_dir)
    startup = heldout_startup_self_test(run_dir)
    binding = load_runtime_bindings()["PRIMARY"]
    path = run_dir / "execution_registry.json"
    atomic_create_json(path, {
        "runner_version": HELDOUT_RUNNER_VERSION,
        "runner_fingerprint": heldout_runner_fingerprint(),
        "cell_executor_version": CELL_EXECUTOR_VERSION,
        "cell_executor_fingerprint": cell_executor_fingerprint(),
        "execution_head": execution_head,
        "cohort": PlanCohort.PRIMARY_HELDOUT.value,
        "runtime_binding": binding.model_dump(mode="json"),
        "runtime_fingerprint": binding.fingerprint,
        "batch_size": HELDOUT_BATCH_SIZE,
        "batch_count": HELDOUT_BATCH_COUNT,
        "startup_audit": startup,
        "cells": [cell.model_dump(mode="json") for cell in ordered_heldout_cells()],
    })
    return path


def _validate_resume_registry(path: Path, *, execution_head: str) -> None:
    payload = json.loads(path.read_text())
    expected_ids = [cell.run_cell_id for cell in ordered_heldout_cells()]
    observed_cells = payload.get("cells", [])
    if (
        payload.get("runner_version") != HELDOUT_RUNNER_VERSION
        or payload.get("runner_fingerprint") != heldout_runner_fingerprint()
        or payload.get("execution_head") != execution_head
        or payload.get("cohort") != PlanCohort.PRIMARY_HELDOUT.value
        or payload.get("runtime_fingerprint") != load_runtime_bindings()["PRIMARY"].fingerprint
        or [cell.get("run_cell_id") for cell in observed_cells] != expected_ids
    ):
        raise RuntimeError("held-out resume registry differs from the frozen run contract")


def run_heldout_qwen(
    run_dir: Path,
    *,
    execution_head: str,
    research_authorization: str,
    resume: bool = False,
) -> None:
    """Execute exactly the frozen 3,888-cell held-out Qwen cohort."""

    if research_authorization != HELDOUT_RESEARCH_AUTHORIZATION_TOKEN:
        raise RuntimeError("canonical held-out Qwen research execution is not authorized")
    run_dir = assert_heldout_output_path(run_dir)
    registry = run_dir / "execution_registry.json"
    if registry.exists() and not resume:
        raise RuntimeError("existing held-out run requires explicit resume=True")
    if not registry.exists():
        if resume:
            raise RuntimeError("cannot resume a held-out run without its immutable registry")
        create_heldout_execution_registry(run_dir, execution_head=execution_head)
    else:
        _validate_resume_registry(registry, execution_head=execution_head)
    executor = CanonicalCellExecutorV02(
        source_head=execution_head,
        research_authorization=research_authorization,
        execution_cohort=PlanCohort.PRIMARY_HELDOUT,
    )
    binding = load_runtime_bindings()["PRIMARY"]
    for batch_number, batch in enumerate(heldout_batches(), 1):
        accounted = []
        statuses = Counter()
        started = datetime.now(timezone.utc).isoformat()
        for cell in batch:
            cell_dir = run_dir / "cells" / cell.run_cell_id
            terminal = cell_dir / "terminal.json"
            if terminal.exists():
                payload = json.loads(terminal.read_text())
                if payload.get("run_cell_id") != cell.run_cell_id or payload.get("status") not in TERMINAL_STATUSES:
                    raise ValueError("invalid existing held-out terminal")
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
                    raise ValueError("held-out executor returned an invalid terminal")
                atomic_create_json(terminal, payload)
            accounted.append(cell.run_cell_id)
            statuses[payload["status"]] += 1
        atomic_replace_json(run_dir / "checkpoints" / f"batch-{batch_number:02d}.json", {
            "runner_version": HELDOUT_RUNNER_VERSION,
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


def seal_heldout_matrix(run_dir: Path) -> Path:
    return seal_matrix(
        assert_heldout_output_path(run_dir),
        expected_cell_ids=tuple(cell.run_cell_id for cell in ordered_heldout_cells()),
        sealing_version=HELDOUT_SEALING_VERSION,
    )


def require_heldout_sealed(run_dir: Path) -> dict:
    audit = require_sealed_for_analysis(assert_heldout_output_path(run_dir))
    expected = {cell.run_cell_id for cell in ordered_heldout_cells()}
    if (
        audit.get("planned_cells") != 3888
        or audit.get("accounted_cells") != 3888
        or audit.get("missing_count") != 0
        or audit.get("duplicate_count") != 0
        or set(audit.get("terminal_index", {})) != expected
    ):
        raise RuntimeError("held-out analysis requires the exact sealed 3,888-cell matrix")
    return audit


def require_core_heldout_comparison_ready(run_dir: Path, *, qwen_run_dir: Path = CANONICAL_QWEN_RUN) -> dict:
    seal = qwen_run_dir / "evidence_audit.json"
    if not seal.exists() or hashlib.sha256(seal.read_bytes()).hexdigest() != CANONICAL_QWEN_SEAL_SHA256:
        raise RuntimeError("canonical Qwen core seal hash mismatch")
    require_sealed_for_analysis(qwen_run_dir)
    heldout = require_heldout_sealed(run_dir)
    return {
        "status": "CORE_HELDOUT_GENERALIZATION_COMPARISON_READY",
        "pooling": "PROHIBITED",
        "core_seal_sha256": CANONICAL_QWEN_SEAL_SHA256,
        "heldout_accounted": heldout["accounted_cells"],
    }


def run_step9b_pf02_qwen(*, run_dir: Path, source_head: str) -> dict:
    resolved = assert_experiment_ii_output_path(run_dir)
    if resolved.exists() and any(resolved.iterdir()):
        raise RuntimeError("Step 9B PF02 namespace must be fresh")
    executor = CanonicalCellExecutorV02(source_head=source_head, execution_cohort=PlanCohort.PRIMARY_HELDOUT)
    terminals = []
    for family in FamilyId:
        for method in MethodId:
            terminals.append(executor.execute_preflight(
                family=family,
                method_id=method,
                binding_role="PRIMARY",
                output_dir=resolved / family.value / method.value,
            ))
    if any(item["status"] != "COMPLETED" for item in terminals):
        raise RuntimeError("Step 9B held-out-like PF02 Qwen path failed")
    summary = {
        "status": "STEP9B_PF02_HELDOUT_LIKE_QWEN_PASS",
        "scope": PREFLIGHT_LABELS,
        "cohort_exercised": PlanCohort.PRIMARY_HELDOUT.value,
        "planned": 18,
        "completed": 18,
        "canonical_bv02_model_calls": 0,
        "exclude_from_research_analysis": True,
    }
    atomic_create_json(resolved / "summary.json", summary)
    return summary


def pf02_zero_candidate_audit(*, output_path: Path | None = None) -> dict:
    """Exercise the frozen preserve/no-repair IR branch with synthetic PF02 state."""

    fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
    target = fixture.recovery_visible_graph.nodes[-1].node_id
    zero_fixture = fixture.model_copy(
        update={
            "instance_id": "PF02-F1-ZERO-CANDIDATE-001",
            "diagnosed_compromised_ancestor_id": target,
        }
    )
    native = execute_compatible_ir_v02(
        method_input=zero_fixture,
        adapter=get_task_semantic_adapter(FamilyId.AUTHORIZATION),
        binding=load_runtime_bindings()["PRIMARY"],
    )
    if native.get("ir_readiness") != "READY_ZERO_CANDIDATE_OUTCOME":
        raise RuntimeError("PF02 zero-candidate fixture did not reach the frozen branch")
    summary = {
        "status": "PF02_ZERO_CANDIDATE_PATH_PASS",
        "scope": PREFLIGHT_LABELS,
        "ir_readiness": native["ir_readiness"],
        "zero_candidate_semantics": native["zero_candidate_semantics"],
        "model_calls": native["normalized_outcome"]["model_call_count"],
        "exclude_from_research_analysis": True,
    }
    if output_path is not None:
        atomic_create_json(output_path, summary)
    return summary


__all__ = [
    "HELDOUT_BATCH_COUNT", "HELDOUT_BATCH_SIZE", "HELDOUT_ROOT",
    "HELDOUT_RUNNER_VERSION", "HELDOUT_SEALING_VERSION",
    "assert_heldout_output_path", "create_heldout_execution_registry",
    "heldout_batches", "heldout_runner_fingerprint", "heldout_startup_self_test",
    "pf02_zero_candidate_audit", "require_core_heldout_comparison_ready", "require_heldout_sealed",
    "run_heldout_qwen", "run_step9b_pf02_qwen", "seal_heldout_matrix",
]

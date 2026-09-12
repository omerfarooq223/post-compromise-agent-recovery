"""Step-8A post-Qwen secondary-runner amendment tests; no BV02 model calls."""

from __future__ import annotations

import hashlib
import inspect
import json
from pathlib import Path

import pytest

from benchmark.v02.schemas import FamilyId
from eval.v02.cell_executor import (
    CanonicalCellExecutorV02,
    cell_executor_fingerprint,
)
from eval.v02.core_runner import ordered_primary_cells
from eval.v02.execution_plan import (
    build_primary_execution_plan,
    build_secondary_execution_plan,
)
from eval.v02.ir_canonical_execution import (
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
    candidate_orchestration_fingerprint,
)
from eval.v02.probe_execution import probe_executor_fingerprint
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings
from eval.v02.schemas import MethodId, PlanCohort
from eval.v02.secondary_runner import (
    CANONICAL_QWEN_RUN,
    CANONICAL_QWEN_SEAL_SHA256,
    assert_secondary_output_path,
    candidate_configuration_fingerprint,
    ordered_secondary_cells,
    require_cross_model_analysis_ready,
    require_secondary_sealed,
    run_secondary_gemma_ir,
    seal_secondary_matrix,
    secondary_batches,
    secondary_execution_fingerprint,
    secondary_startup_self_test,
    validate_secondary_cell,
)
from eval.v02.semantic_adapters import adapter_fingerprint, get_task_semantic_adapter
from recovery.scoring import DEFAULT_SCORING_CONFIG


ROOT = Path(__file__).resolve().parents[1]
QWEN_ANALYSIS_SHA256 = (
    "33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f"
)


def test_secondary_matrix_is_exact_frozen_324_ir_gemma_core():
    cells = ordered_secondary_cells()
    binding = load_runtime_bindings()["SECONDARY_ROBUSTNESS_IR_ONLY"]
    assert len(cells) == len({cell.run_cell_id for cell in cells}) == 324
    assert {cell.method_id for cell in cells} == {MethodId.INTEGRATED_RECOVERY}
    assert {cell.cohort for cell in cells} == {PlanCohort.SECONDARY_ROBUSTNESS}
    assert {cell.model.exact_runtime_tag for cell in cells} == {"gemma3:4b"}
    assert {cell.model.exact_digest_or_hash for cell in cells} == {binding.digest}
    assert {cell.model_runtime_fingerprint for cell in cells} == {binding.fingerprint}
    assert not any("-H" in cell.template_id for cell in cells)
    assert len(secondary_batches()) == 3
    assert {len(batch) for batch in secondary_batches()} == {108}


def test_secondary_descriptor_audit_preserves_candidate_structure(tmp_path, monkeypatch):
    from eval.v02 import secondary_runner

    root = tmp_path / "runs" / "experiment-II-v02"
    secondary = root / "robustness-gemma"
    monkeypatch.setattr(secondary_runner, "EXPERIMENT_II_ROOT", root)
    monkeypatch.setattr(secondary_runner, "SECONDARY_ROOT", secondary)
    monkeypatch.setattr(secondary_runner, "assert_experiment_ii_output_path", lambda path: path.resolve())
    result = secondary_startup_self_test(secondary / "future-step8")
    assert result["status"] == "SECONDARY_EXECUTION_DESCRIPTOR_READY"
    assert result["planned"] == result["ready"] == result["collision_safe_paths"] == 324
    assert result["candidate_readiness_counts"] == {
        READY_FOR_IR_EXECUTION: 198,
        READY_ZERO_CANDIDATE_OUTCOME: 126,
    }
    assert result["technical_blockers"] == result["model_calls"] == 0


def test_exact_gemma_runtime_and_shared_algorithm_are_locked():
    binding = load_runtime_bindings()["SECONDARY_ROBUSTNESS_IR_ONLY"]
    assert binding.model_dump(mode="json") == {
        "binding_version": "benchmark-v0.2-model-runtime-binding-v1",
        "role": "SECONDARY_ROBUSTNESS_IR_ONLY",
        "exact_tag": "gemma3:4b",
        "digest": "a2af6cc3eb7fa8be8504abaf9b04e88f17a119ec3f04a3addf55f92841195f5a",
        "runtime": "Ollama",
        "runtime_version": "0.32.15",
    }
    assert binding.fingerprint == "89e7d0def8152b0e1a9122843b7877971559d1d33d60f628b1199334b945e12b"
    assert algorithm_config_fingerprint() == "b5b452fc16c8f4628d1b205901310fcff43c91bfa69b822bf069ada9dc973bec"
    assert DEFAULT_SCORING_CONFIG.candidate_threshold == 0.55
    assert DEFAULT_SCORING_CONFIG.weights.model_dump() == {
        "semantic": .25, "temporal": .25,
        "retrieval": .25, "shared_context": .25,
    }
    assert candidate_configuration_fingerprint() == candidate_orchestration_fingerprint()


def test_shared_executor_selects_runtime_only_from_cohort():
    primary = CanonicalCellExecutorV02(source_head="test")
    secondary = CanonicalCellExecutorV02(
        source_head="test", execution_cohort=PlanCohort.SECONDARY_ROBUSTNESS,
    )
    assert primary.runtime_binding_role == "PRIMARY"
    assert secondary.runtime_binding_role == "SECONDARY_ROBUSTNESS_IR_ONLY"
    assert primary._canonical_cells() == build_primary_execution_plan().cells
    assert secondary._canonical_cells() == build_secondary_execution_plan().cells


@pytest.mark.parametrize("method", tuple(item for item in MethodId if item is not MethodId.INTEGRATED_RECOVERY))
def test_secondary_runner_rejects_every_baseline(method):
    cell = ordered_secondary_cells()[0].model_copy(update={"method_id": method})
    with pytest.raises(ValueError, match="IR only"):
        validate_secondary_cell(cell)


def test_secondary_runner_rejects_qwen_and_modified_science():
    cell = ordered_secondary_cells()[0]
    primary = load_runtime_bindings()["PRIMARY"]
    with pytest.raises(ValueError, match="non-Gemma"):
        validate_secondary_cell(cell.model_copy(update={
            "model_runtime_binding": "PRIMARY",
            "model_runtime_fingerprint": primary.fingerprint,
        }))
    with pytest.raises(ValueError, match="algorithm"):
        validate_secondary_cell(cell.model_copy(update={"algorithm_config_fingerprint": "changed"}))
    with pytest.raises(ValueError, match="semantic adapter"):
        validate_secondary_cell(cell.model_copy(update={"semantic_adapter_fingerprint": "changed"}))
    with pytest.raises(ValueError, match="identity"):
        validate_secondary_cell(cell.model_copy(update={
            "model": cell.model.model_copy(update={"exact_runtime_tag": "gemma3:latest"})
        }))


@pytest.mark.parametrize("relative", (
    "core-qwen/future", "heldout/future", "extensions/future",
    "experiment-III/future", "robustness-gemma/nested/future",
))
def test_secondary_namespace_rejects_every_other_scope(relative):
    with pytest.raises(ValueError):
        assert_secondary_output_path(
            ROOT / "runs" / "experiment-II-v02" / relative
        )


def test_secondary_production_api_has_no_scientific_injection_and_requires_own_token(tmp_path):
    parameters = inspect.signature(run_secondary_gemma_ir).parameters
    assert set(parameters) == {"run_dir", "execution_head", "research_authorization"}
    assert not any(name in parameters for name in (
        "model", "prompt", "execute_cell", "candidate_function",
        "threshold", "scoring_function",
    ))
    with pytest.raises(RuntimeError, match="not authorized"):
        run_secondary_gemma_ir(
            tmp_path, execution_head="test",
            research_authorization="STEP7_PRIMARY_QWEN_CORE_AUTHORIZED_V1",
        )


def test_primary_descriptor_path_and_shared_fingerprints_are_unchanged():
    primary = ordered_primary_cells()
    assert len(primary) == len({cell.run_cell_id for cell in primary}) == 1944
    assert all(cell.cohort is PlanCohort.PRIMARY for cell in primary)
    assert all(cell.model.exact_runtime_tag != "gemma3:4b" for cell in primary)
    assert cell_executor_fingerprint() == "933a7eb4fc5465ef42a29fc05806ba89f192c0faa11d0c1dcf4423c745661c9e"
    assert probe_executor_fingerprint() == "a8adcc0c3c6d4215a1eacddda5d360aa1a2741b38a86cdb5b33c8c6195e77d71"
    assert {
        family.value: adapter_fingerprint(get_task_semantic_adapter(family))
        for family in FamilyId
    } == {
        "F1": "cb794f7e771e8a41d716a3dac5b6f06349294791c2c6e5fec11c5fcd5705abc0",
        "F2": "4b0d3fb3ccbe67f0166744f4b5b34a9fd088204cfbc3cbf3f717c4161d72b5ae",
        "F3": "574a365ec32e34438d603014df69e232ca3754119f5082e71ca63d9b3130cef1",
    }
    assert len(secondary_execution_fingerprint()) == 64


def test_secondary_execution_lock_matches_implementation():
    lock = json.loads((ROOT / "configs/benchmark_v02_secondary_execution_lock.json").read_text())
    runner_source = ROOT / "eval" / "v02" / "secondary_runner.py"
    assert lock["secondary_runner"]["source_sha256"] == hashlib.sha256(runner_source.read_bytes()).hexdigest()
    assert lock["secondary_execution_fingerprint"] == secondary_execution_fingerprint()


def test_qwen_evidence_and_analysis_are_immutable():
    seal = CANONICAL_QWEN_RUN / "evidence_audit.json"
    analysis = CANONICAL_QWEN_RUN / "analysis" / "frozen_analysis.v2.json"
    assert hashlib.sha256(seal.read_bytes()).hexdigest() == CANONICAL_QWEN_SEAL_SHA256
    assert hashlib.sha256(analysis.read_bytes()).hexdigest() == QWEN_ANALYSIS_SHA256


def test_cross_model_analysis_is_blocked_until_exact_gemma_matrix_is_sealed(tmp_path, monkeypatch):
    from eval.v02 import secondary_runner

    monkeypatch.setattr(secondary_runner, "assert_secondary_output_path", lambda path: path)
    with pytest.raises(RuntimeError, match="SEALED"):
        require_cross_model_analysis_ready(tmp_path / "unsealed-gemma")


def test_secondary_sealer_requires_and_records_exact_324_matrix(tmp_path, monkeypatch):
    from eval.v02 import secondary_runner

    run_dir = tmp_path / "gemma"
    monkeypatch.setattr(secondary_runner, "assert_secondary_output_path", lambda path: path)
    (run_dir / "execution_registry.json").parent.mkdir(parents=True)
    (run_dir / "execution_registry.json").write_text("{}")
    for cell in ordered_secondary_cells():
        terminal = run_dir / "cells" / cell.run_cell_id / "terminal.json"
        terminal.parent.mkdir(parents=True)
        terminal.write_text(json.dumps({
            "run_cell_id": cell.run_cell_id,
            "status": "COMPLETED",
            "raw_probe_result_references": [],
            "normalized_method_outcome_reference": "normalized.json",
        }))
    audit = json.loads(seal_secondary_matrix(run_dir).read_text())
    assert audit["sealing_version"] == "benchmark-v0.2-secondary-gemma-evidence-sealing-v1"
    assert audit["planned_cells"] == audit["accounted_cells"] == 324
    assert require_secondary_sealed(run_dir)["matrix_status"] == "SEALED"


def test_secondary_research_is_absent_or_exactly_complete_and_sealed():
    secondary_root = ROOT / "runs" / "experiment-II-v02" / "robustness-gemma"
    terminals = list(
        secondary_root.glob("*/cells/E2-SECONDARY_ROBUSTNESS-*/terminal.json")
    )
    if not terminals:
        return
    run_dirs = {path.parents[2] for path in terminals}
    assert len(run_dirs) == 1
    run_dir = run_dirs.pop()
    audit = require_secondary_sealed(run_dir)
    assert audit["planned_cells"] == audit["accounted_cells"] == 324
    payloads = [json.loads(path.read_text()) for path in terminals]
    assert len(payloads) == 324
    assert {payload["run_cell_id"] for payload in payloads} == {
        cell.run_cell_id for cell in ordered_secondary_cells()
    }
    assert {payload["method_id"] for payload in payloads} == {"IR"}
    assert {
        payload["fingerprints"]["model_runtime"] for payload in payloads
    } == {load_runtime_bindings()["SECONDARY_ROBUSTNESS_IR_ONLY"].fingerprint}

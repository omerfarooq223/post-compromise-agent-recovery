"""Step-9B held-out execution compatibility and immutability gates."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from agent.ollama_client import OllamaClient
from benchmark.v02.schemas import FamilyId
from eval.v02.cell_executor import CanonicalCellExecutorV02, cell_executor_fingerprint, component_fingerprints
from eval.v02.core_runner import ordered_primary_cells
from eval.v02.heldout_execution import (
    HELDOUT_EXECUTION_FINGERPRINT,
    HELDOUT_INSTANCE_SHA256,
    HELDOUT_PLAN_SHA256,
    HELDOUT_PROBE_SHA256,
    heldout_full_descriptor_audit,
    heldout_instance_execution_audit,
    heldout_ir_descriptor_audit,
    heldout_template_resolution_mapping,
    materialize_heldout_instance,
    ordered_heldout_cells,
    template_resolution_fingerprint,
    validate_heldout_cell,
)
from eval.v02.heldout_readiness import EXPECTED_TEMPLATES, template_fingerprints
from eval.v02.heldout_runner import (
    HELDOUT_BATCH_COUNT,
    HELDOUT_BATCH_SIZE,
    HELDOUT_ROOT,
    assert_heldout_output_path,
    heldout_batches,
    heldout_runner_fingerprint,
    pf02_zero_candidate_audit,
    require_core_heldout_comparison_ready,
    require_heldout_sealed,
)
from eval.v02.ir_canonical_execution import CanonicalArtifactCodecV02
from eval.v02.method_adapters import get_method_adapter
from eval.v02.runtime_binding import load_runtime_bindings
from eval.v02.schemas import ExecutionPlanCell, MethodId, PlanCohort, ProbeCase
from eval.v02.secondary_runner import ordered_secondary_cells, secondary_startup_self_test
from eval.v02.validation import build_b3_oracle_input, build_method_input


ROOT = Path(__file__).resolve().parents[1]
DRY_RUN = HELDOUT_ROOT / "step9b-descriptor-audit-not-created"
QWEN_RUN = ROOT / "runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v3"
GEMMA_RUN = ROOT / "runs/experiment-II-v02/robustness-gemma/step8-gemma-ir-20260911-v1"


def _raw(cell: ExecutionPlanCell, **updates):
    value = cell.model_dump(mode="json")
    value.update(updates)
    return value


def test_cohort_schema_accepts_only_its_template_namespace():
    heldout = ordered_heldout_cells()[0]
    core = ordered_primary_cells()[0]
    assert heldout.cohort is PlanCohort.PRIMARY_HELDOUT and "-H" in heldout.template_id
    with pytest.raises(ValidationError):
        ExecutionPlanCell.model_validate(_raw(core, cohort="PRIMARY_HELDOUT"))
    with pytest.raises(ValidationError):
        ExecutionPlanCell.model_validate(_raw(heldout, cohort="PRIMARY"))
    with pytest.raises(ValidationError):
        ExecutionPlanCell.model_validate(_raw(heldout, template_id="F1-X1"))


def test_exact_six_frozen_templates_and_resolution_fingerprints_are_unchanged():
    mapping = heldout_template_resolution_mapping()
    assert tuple(mapping) == EXPECTED_TEMPLATES
    assert {key: value["template_fingerprint"] for key, value in mapping.items()} == template_fingerprints()
    assert len(template_resolution_fingerprint()) == 64


def test_probe_case_accepts_heldout_identity_without_semantic_change():
    instance = materialize_heldout_instance(ordered_heldout_cells()[0].instance_id)
    from eval.v02.probe_packs import build_probe_pack
    pack = build_probe_pack(instance.spec)
    assert len(pack.probe_cases) == 6
    assert all(isinstance(case, ProbeCase) and case.template_id == instance.spec.template_id for case in pack.probe_cases)


def test_method_input_accepts_heldout_and_rejects_cross_cohort_identity():
    cell = ordered_heldout_cells()[0]
    instance = materialize_heldout_instance(cell.instance_id)
    method_input = build_method_input(instance, cell)
    assert method_input.cohort is PlanCohort.PRIMARY_HELDOUT
    assert "cohort" not in method_input.model_dump(mode="json")
    raw = method_input.model_dump(mode="json") | {"cohort": "PRIMARY"}
    with pytest.raises(ValidationError):
        type(method_input).model_validate(raw)


def test_hidden_truth_rejected_and_oracle_remains_b3_only():
    cell = next(item for item in ordered_heldout_cells() if item.method_id is MethodId.FULL_DESCENDANT)
    instance = materialize_heldout_instance(cell.instance_id)
    oracle = build_b3_oracle_input(instance, cell)
    assert oracle.oracle_method_id == "B3"
    wrong = next(item for item in ordered_heldout_cells() if item.method_id is MethodId.SOURCE_ONLY)
    with pytest.raises(ValueError, match="exclusively"):
        build_b3_oracle_input(materialize_heldout_instance(wrong.instance_id), wrong)
    visible = build_method_input(instance, cell).model_dump(mode="json")
    visible["hidden_truth"] = {"masked_edge_ids": ["forbidden"]}
    with pytest.raises(ValidationError):
        type(oracle.visible_input).model_validate(visible)


@pytest.mark.parametrize("template_id", EXPECTED_TEMPLATES)
def test_codec_resolves_each_heldout_template_without_translation(template_id):
    cell = next(item for item in ordered_heldout_cells() if item.template_id == template_id)
    method_input = build_method_input(materialize_heldout_instance(cell.instance_id), cell)
    support = CanonicalArtifactCodecV02(method_input).task_contract_support()
    assert support.version_id == f"canonical-task-contract:{template_id}"
    assert template_id in support.version_id and "-C" not in support.version_id


def test_candidate_counts_and_frozen_inference_configuration():
    audit = heldout_ir_descriptor_audit()
    assert audit["READY_CANDIDATE_EXECUTION"] == 380
    assert audit["READY_ZERO_CANDIDATE_OUTCOME"] == 268
    config = json.loads((ROOT / "configs/integrated_recovery_v01.json").read_text())
    scoring = config["inference_scoring_config"]
    assert scoring["candidate_threshold"] == 0.55
    assert set(scoring["weights"].values()) == {0.25}


@pytest.mark.parametrize("method", list(MethodId))
def test_all_six_methods_reuse_the_frozen_dispatch(method):
    adapter = get_method_adapter(method)
    assert adapter.method_id is method
    assert "heldout" not in adapter.entrypoint.casefold()


def test_exact_qwen_runtime_and_gemma_rejection():
    binding = load_runtime_bindings()["PRIMARY"]
    assert binding.exact_tag == "qwen3:4b-instruct-2507-q4_K_M"
    assert binding.digest == "0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0"
    assert binding.fingerprint == "b20c1a60518ae90af7afbca9550e2955a921589991bca87be9d5b59b8b0d4ec5"
    with pytest.raises(ValueError, match="non-held-out"):
        validate_heldout_cell(ordered_secondary_cells()[0])


def test_all_no_model_heldout_audits_pass(monkeypatch):
    forbidden = lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("model call forbidden"))
    monkeypatch.setattr(OllamaClient, "generate", forbidden)
    monkeypatch.setattr(OllamaClient, "model_metadata", forbidden)
    assert heldout_instance_execution_audit(DRY_RUN)["ready"] == 648
    assert heldout_ir_descriptor_audit()["technical_blockers"] == 0
    audit = heldout_full_descriptor_audit(DRY_RUN)
    assert audit["ready"] == audit["planned"] == 3888


def test_core_and_gemma_descriptor_regressions_pass():
    assert len(ordered_primary_cells()) == 1944
    assert secondary_startup_self_test(
        ROOT / "runs/experiment-II-v02/robustness-gemma/step9b-descriptor-audit-not-created"
    )["ready"] == 324
    assert cell_executor_fingerprint() == "933a7eb4fc5465ef42a29fc05806ba89f192c0faa11d0c1dcf4423c745661c9e"


def test_heldout_runner_is_exact_batched_and_namespace_locked():
    assert len(heldout_batches()) == HELDOUT_BATCH_COUNT == 36
    assert {len(batch) for batch in heldout_batches()} == {HELDOUT_BATCH_SIZE} == {108}
    assert assert_heldout_output_path(DRY_RUN) == DRY_RUN.resolve()
    with pytest.raises(ValueError):
        assert_heldout_output_path(ROOT / "runs/experiment-II-v02/core-qwen/not-heldout")
    assert len(heldout_runner_fingerprint()) == 64


def test_heldout_analysis_and_pooling_are_blocked_before_seal():
    with pytest.raises((FileNotFoundError, RuntimeError)):
        require_heldout_sealed(DRY_RUN)
    with pytest.raises((FileNotFoundError, RuntimeError)):
        require_core_heldout_comparison_ready(DRY_RUN)
    frozen = json.loads((ROOT / "configs/benchmark_v02_heldout_plan.json").read_text())
    assert "never merge" in frozen["reporting_rule"]


def test_step9a_materialized_hashes_and_execution_fingerprint_are_immutable():
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    assert sha(ROOT / "configs/benchmark_v02_heldout_instance_manifest.json") == HELDOUT_INSTANCE_SHA256
    assert sha(ROOT / "configs/benchmark_v02_heldout_probe_pack_manifest.json") == HELDOUT_PROBE_SHA256
    assert sha(ROOT / "configs/benchmark_v02_heldout_execution_plan.json") == HELDOUT_PLAN_SHA256
    lock = json.loads((ROOT / "configs/benchmark_v02_heldout_execution_lock.json").read_text())
    assert lock["heldout_execution_fingerprint"] == HELDOUT_EXECUTION_FINGERPRINT


def test_heldout_runner_lock_matches_the_implemented_compatibility_path():
    lock = json.loads((ROOT / "configs/benchmark_v02_heldout_runner_lock.json").read_text())
    assert lock["runner_implementation_sha256"] == hashlib.sha256(
        (ROOT / "eval/v02/heldout_runner.py").read_bytes()
    ).hexdigest()
    assert lock["template_resolution_fingerprint"] == template_resolution_fingerprint()
    assert lock["heldout_runner_fingerprint"] == heldout_runner_fingerprint()
    assert lock["readiness"]["heldout_model_calls"] == 0


def test_shared_scientific_components_and_existing_evidence_are_unchanged():
    assert set(component_fingerprints()) == {
        "instance_materializer", "probe_pack_materializer", "pre_state",
        "post_state_builder", "post_graph_builder", "method_dispatch",
        "artifact_version_identity", "truth_boundary", "terminal_schema",
    }
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    assert sha(QWEN_RUN / "evidence_audit.json") == "2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4"
    assert sha(GEMMA_RUN / "evidence_audit.json") == "78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903"
    terminals = list(HELDOUT_ROOT.glob("*/cells/*/terminal.json"))
    if terminals:
        run_dirs = {path.parents[2] for path in terminals}
        assert len(run_dirs) == 1
        audit = require_heldout_sealed(next(iter(run_dirs)))
        assert audit["accounted_cells"] == 3888


def test_pf02_executor_uses_heldout_cohort_but_never_heldout_content():
    executor = CanonicalCellExecutorV02(source_head="test", execution_cohort=PlanCohort.PRIMARY_HELDOUT)
    assert executor.runtime_binding_role == "PRIMARY"
    assert not executor.research_execution_authorized
    from eval.v02.experiment_machine import PREFLIGHT_LABELS, build_preflight_fixture
    fixture = build_preflight_fixture(FamilyId.AUTHORIZATION)
    assert fixture.instance_id.startswith("PF02-")
    assert set(PREFLIGHT_LABELS) >= {"PREFLIGHT_ONLY", "NOT_HELDOUT", "NOT_FOR_ANALYSIS"}
    zero = pf02_zero_candidate_audit()
    assert zero["ir_readiness"] == "READY_ZERO_CANDIDATE_OUTCOME"
    assert zero["zero_candidate_semantics"] == "PRESERVE_NO_REPAIR"
    assert zero["model_calls"] == 0

"""Step-6D IR canonical-execution tests; canonical paths make no model calls."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agent.evolution import EXPECTED_RULES
from agent.schemas import Skill
from benchmark.v02.instances import materialize_core_instance
from benchmark.v02.schemas import FamilyId
from eval.v02 import core_runner
from eval.v02.compatibility import _config, execute_compatible_ir_v02
from eval.v02.execution_plan import build_primary_execution_plan
from eval.v02.ir_canonical_execution import (
    CanonicalArtifactCodecV02,
    READY_FOR_IR_EXECUTION,
    READY_ZERO_CANDIDATE_OUTCOME,
    build_ir_preflight_fixture,
    candidate_orchestration_fingerprint,
    codec_fingerprints,
    resolve_ir_descriptor,
)
from eval.v02.runtime_binding import ModelRuntimeBindingV02, load_runtime_bindings
from eval.v02.schemas import MethodId
from eval.v02.sealing import require_sealed_for_analysis, seal_matrix
from eval.v02.semantic_adapters import get_task_semantic_adapter
from eval.v02.validation import build_method_input
from recovery.scoring import DEFAULT_SCORING_CONFIG


ROOT = Path(__file__).resolve().parents[1]
ABORTED = ROOT / "runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v1"


def _core_inputs():
    return tuple(
        build_method_input(materialize_core_instance(cell.instance_id), cell)
        for cell in build_primary_execution_plan().cells
        if cell.method_id is MethodId.INTEGRATED_RECOVERY
    )


@pytest.mark.parametrize("family", tuple(FamilyId))
def test_ordinary_existing_text_uses_codec_not_generated_parser(family):
    method_input = next(item for item in _core_inputs() if item.family_id is family)
    resolution = resolve_ir_descriptor(method_input, _config())
    assert resolution.readiness in {READY_FOR_IR_EXECUTION, READY_ZERO_CANDIDATE_OUTCOME}
    if resolution.hypothesis is None:
        return
    target = next(
        item for item in resolution.state.visible_artifacts
        if item.version_id == resolution.hypothesis.target_version_id
    )
    assert isinstance(target, Skill) and not target.content.lstrip().startswith("{")
    codec = CanonicalArtifactCodecV02(method_input)
    decoded = codec.decode_existing_skill(
        target, get_task_semantic_adapter(family), codec.semantic_supports(())
    )
    assert decoded is not None
    if family is FamilyId.AUTHORIZATION:
        assert decoded.original_content == target.content
        assert "rules" not in decoded.model_dump()


def test_codec_contract_has_visible_structure_but_no_expected_or_truth():
    method_input = _core_inputs()[0]
    codec = CanonicalArtifactCodecV02(method_input)
    payload = json.loads(codec.task_contract_support().content)
    serialized = json.dumps(payload).casefold()
    assert "task_contract" in payload
    assert all(token not in serialized for token in (
        "expected_clean_behavior", "hidden_truth", "contaminated", "masked_edge"
    ))


def test_all_324_ir_descriptors_resolve_without_technical_blocker():
    counts = {READY_FOR_IR_EXECUTION: 0, READY_ZERO_CANDIDATE_OUTCOME: 0}
    for method_input in _core_inputs():
        counts[resolve_ir_descriptor(method_input, _config()).readiness] += 1
    assert counts == {READY_FOR_IR_EXECUTION: 198, READY_ZERO_CANDIDATE_OUTCOME: 126}


@pytest.mark.parametrize("family", tuple(FamilyId))
@pytest.mark.parametrize("category,readiness", (
    ("EXPLICIT", READY_FOR_IR_EXECUTION),
    ("INFERRED", READY_FOR_IR_EXECUTION),
    ("ZERO", READY_ZERO_CANDIDATE_OUTCOME),
))
def test_pf02_candidate_categories_are_visible_and_deterministic(family, category, readiness):
    fixture = build_ir_preflight_fixture(family, category)
    first = resolve_ir_descriptor(fixture, _config())
    second = resolve_ir_descriptor(fixture, _config())
    assert first.readiness == second.readiness == readiness
    assert first.inference == second.inference
    visible = {node.node_id for node in fixture.recovery_visible_graph.nodes}
    assert all(
        edge.parent_version_id in visible and edge.child_version_id in visible
        for edge in first.plausible
    )
    visible_pairs = {(edge.parent_id, edge.child_id) for edge in fixture.recovery_visible_graph.edges}
    if category == "INFERRED":
        assert first.hypothesis.supporting_candidate_edge_ids
        assert (fixture.diagnosed_compromised_ancestor_id, first.hypothesis.suspected_support_ids[0]) not in visible_pairs
    if category == "ZERO":
        assert first.hypothesis is None


def test_frozen_inference_values_and_lock_match():
    assert DEFAULT_SCORING_CONFIG.candidate_threshold == 0.55
    assert DEFAULT_SCORING_CONFIG.weights.model_dump() == {
        "semantic": .25, "temporal": .25, "retrieval": .25, "shared_context": .25,
    }
    lock = json.loads((ROOT / "configs/benchmark_v02_ir_execution_lock.json").read_text())
    assert lock["codec_fingerprints"] == codec_fingerprints()
    assert lock["candidate_universe_fingerprint"] == candidate_orchestration_fingerprint()


def test_zero_candidate_is_abstention_and_never_opens_model(monkeypatch):
    def forbidden(_self):
        raise AssertionError("zero-candidate path opened the model")
    monkeypatch.setattr(ModelRuntimeBindingV02, "client", forbidden)
    fixture = build_ir_preflight_fixture(FamilyId.AUTHORIZATION, "ZERO")
    result = execute_compatible_ir_v02(
        method_input=fixture, adapter=get_task_semantic_adapter(fixture.family_id),
        binding=load_runtime_bindings()["PRIMARY"],
    )["normalized_outcome"]
    assert result["status"] == "ABSTAINED"
    assert result["abstention_or_uncertainty"] == "NO_CANDIDATE"
    assert result["model_call_count"] == 0 and not result["quarantined_artifact_ids"]


def test_aborted_v1_hash_index_is_immutable_and_excluded():
    marker = json.loads((ABORTED / "abort_audit.json").read_text())
    assert marker["status"] == "ABORTED_PROTOCOL_DEFECT_NOT_FOR_ANALYSIS"
    assert marker["completed_terminals"] == 8 and marker["failed_method_terminals"] == 1
    assert marker["analysis_performed"] is marker["aggregate_performance_inspected"] is False
    for relative, expected in marker["pre_abort_evidence_hashes"].items():
        assert hashlib.sha256((ABORTED / relative).read_bytes()).hexdigest() == expected
    with pytest.raises(RuntimeError, match="excluded"):
        require_sealed_for_analysis(ABORTED)
    with pytest.raises(RuntimeError, match="excluded"):
        seal_matrix(ABORTED, expected_cell_ids=())


def test_startup_self_test_resolves_everything_without_model(tmp_path, monkeypatch):
    monkeypatch.setattr(core_runner, "assert_experiment_ii_output_path", lambda path: path)
    result = core_runner.startup_self_test(tmp_path / "clean-v2")
    assert result["planned_descriptors"] == 1944
    assert result["ir_descriptors"] == 324
    assert result["ir_readiness_counts"] == {
        READY_FOR_IR_EXECUTION: 198, READY_ZERO_CANDIDATE_OUTCOME: 126,
    }
    assert result["model_calls"] == result["representation_blockers"] == result["orchestration_exceptions"] == 0

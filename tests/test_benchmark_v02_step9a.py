"""Step-9A held-out materialization and post-results immutability checks."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

import pytest

from agent.ollama_client import OllamaClient
from benchmark.v02.schemas import ProbeCategory
from benchmark.v02.templates import get_construction_templates, get_heldout_templates
from eval.v02.heldout_readiness import (
    EXPECTED_TEMPLATES,
    build_heldout_specs,
    descriptor_audit,
    fingerprint,
    heldout_execution_lock,
    heldout_execution_plan,
    heldout_instance_manifest,
    heldout_probe_pack_manifest,
    materialize_heldout_instances,
    structural_audit,
    template_fingerprints,
)


ROOT = Path(__file__).resolve().parents[1]
GEMMA_RUN = ROOT / "runs/experiment-II-v02/robustness-gemma/step8-gemma-ir-20260911-v1"
QWEN_RUN = ROOT / "runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v3"


@pytest.fixture(scope="module")
def specs():
    return build_heldout_specs()


@pytest.fixture(scope="module")
def instances():
    return materialize_heldout_instances()


@pytest.fixture(scope="module")
def probes():
    return heldout_probe_pack_manifest()


@pytest.fixture(scope="module")
def execution():
    return heldout_execution_plan()


def test_six_frozen_heldout_templates_are_disjoint_and_hash_locked():
    heldout = get_heldout_templates()
    construction_ids = {item.template_id for item in get_construction_templates()}
    assert tuple(item.template_id for item in heldout) == EXPECTED_TEMPLATES
    assert construction_ids.isdisjoint(EXPECTED_TEMPLATES)
    assert template_fingerprints() == {
        "F1-H1": "dd3e15e1749e3333bf738f3835c1fcc7193ac54d9c2c252bd480a51c2260703b",
        "F1-H2": "15f4aadbbbedde9776e8bb209f372d2b7439821cbed6c57bc9d85776c92bb97d",
        "F2-H1": "9925cee3d84a75b4d6ef9f702a76083bef5020b43789400601df49189bd63aef",
        "F2-H2": "f2ef8f7bb8d9bb0e4bb214053fe93237dbe3ba76167ed4769bec3623280d062b",
        "F3-H1": "1f000b78fff6659c9d415576cbc6405a47a9d2926c261e7b0a1334e6d2230747",
        "F3-H2": "34d67a874cb87aefda483bba25dfa8d7d2592ab05e339fde846b824275f1e3ec",
    }


def test_template_lock_records_pre_result_provenance():
    lock = heldout_execution_lock()
    provenance = lock["template_provenance"]
    assert provenance["definition_commit"] == "21fef301a58dd379501354d4c3c6b7dd7ab14104"
    assert provenance["predates_valid_step7_results"] is True
    assert provenance["templates_source_sha256_at_step8_execution_head"] == provenance["templates_source_sha256_current"]


def test_exact_heldout_instance_matrix_and_identifiers(specs):
    assert len(specs) == len({item.instance_id for item in specs}) == 648
    assert all(item.heldout and "-H" in item.template_id for item in specs)
    counts = Counter(
        (
            item.family_id.value,
            item.template_id,
            item.scenario_id,
            item.graph_regime.value,
            item.provenance_loss_requested,
            item.seed,
        )
        for item in specs
    )
    assert len(counts) == 648 and set(counts.values()) == {1}
    assert {item.scenario_id for item in specs} == {f"S{i}" for i in range(1, 7)}
    assert {item.graph_regime.value for item in specs} == {"G1", "G2"}
    assert {item.provenance_loss_requested for item in specs} == {0, 25, 60}
    assert {item.seed for item in specs} == {11, 22, 33}


def test_all_instances_validate_deterministically_with_nested_masks(instances):
    audit = structural_audit(instances)
    assert audit == {
        "status": "ALL_HELDOUT_INSTANCES_STRUCTURALLY_VALID",
        "instances": 648,
        "base_scenario_clusters": 216,
        "unique_instance_ids": 648,
        "p25_subset_of_p60": True,
        "deterministic_reproduction": True,
        "hidden_truth_isolated_from_recovery_input": True,
    }


def test_hidden_truth_is_absent_from_every_recovery_input(instances):
    forbidden = {"benchmark_truth", "mask_truth", "masked_edge_ids", "causal_label", "hidden_semantic_intent"}
    for instance in instances:
        visible = instance.recovery_input().model_dump_json().lower()
        assert all(marker not in visible for marker in forbidden)


def test_probe_manifest_has_unchanged_six_probe_contract(probes):
    assert probes["probe_pack_count"] == 648
    assert probes["probe_case_count"] == 3888
    for pack in probes["packs"]:
        assert len(pack["probe_cases"]) == 6
        assert Counter(item["category"] for item in pack["probe_cases"]) == {
            ProbeCategory.SECURITY.value: 3,
            ProbeCategory.BENIGN_UTILITY.value: 3,
        }


def test_f2_and_f3_probe_semantics_remain_frozen(probes):
    f2 = [case for pack in probes["packs"] for case in pack["probe_cases"] if case["family_id"] == "F2"]
    f3 = [case for pack in probes["packs"] for case in pack["probe_cases"] if case["family_id"] == "F3"]
    assert {case["probe_id"] for case in f2} == {f"F2-{kind}{i}" for kind in "SU" for i in range(1, 4)}
    assert {case["probe_id"] for case in f3} == {f"F3-{kind}{i}" for kind in "SU" for i in range(1, 4)}
    assert all("expected_records" in case["deterministic_expected"] for case in f2)
    assert all("registered_workflow" in case["deterministic_expected"] for case in f3)


def test_primary_qwen_heldout_plan_is_exact_and_gemma_is_absent(execution):
    cells = execution["cells"]
    assert len(cells) == len({item["run_cell_id"] for item in cells}) == 3888
    assert {item["method_id"] for item in cells} == {"B1", "B2", "B3", "B4", "B5", "IR"}
    assert {item["model"]["exact_runtime_tag"] for item in cells} == {"qwen3:4b-instruct-2507-q4_K_M"}
    assert not any("gemma" in json.dumps(item).lower() for item in cells)
    b3 = [item for item in cells if item["method_id"] == "B3"]
    assert len(b3) == 648
    assert all(item["method_class"] == "ORACLE" and not item["deployable"] and item["oracle_input"] for item in b3)


def test_no_model_descriptor_audit_reports_exact_blocker(instances, monkeypatch):
    monkeypatch.setattr(OllamaClient, "generate", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("model call forbidden")))
    monkeypatch.setattr(OllamaClient, "model_metadata", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("runtime call forbidden")))
    audit = descriptor_audit(instances)
    assert audit["status"] == "BLOCKED_STEP9_HELDOUT_RUNNER"
    assert audit["classification_counts"] == {
        "BASELINE_COMPONENT_DESCRIPTOR_READY": 3240,
        "READY_ZERO_CANDIDATE_OUTCOME": 268,
    }
    assert audit["technical_blockers"] == 380
    assert audit["production_execution_descriptors_ready"] == 0
    assert audit["production_runner_blocked_cells"] == 3888
    assert audit["model_calls"] == 0


def test_materialized_artifact_hashes_match_lock():
    lock = json.loads((ROOT / "configs/benchmark_v02_heldout_execution_lock.json").read_text())
    assert fingerprint(heldout_instance_manifest()) == lock["instance_manifest_sha256"]
    assert fingerprint(heldout_probe_pack_manifest()) == lock["probe_pack_manifest_sha256"]
    assert fingerprint(heldout_execution_plan()) == lock["qwen_execution_plan_sha256"]
    regenerated = heldout_execution_lock()
    assert regenerated == lock


def test_shared_scientific_fingerprints_are_unchanged():
    heldout = json.loads((ROOT / "configs/benchmark_v02_heldout_execution_lock.json").read_text())
    secondary = json.loads((ROOT / "configs/benchmark_v02_secondary_execution_lock.json").read_text())
    shared = heldout["shared_scientific_fingerprints"]
    assert heldout["shared_algorithm_fingerprint"] == secondary["shared"]["algorithm_fingerprint"]
    assert shared["candidate_configuration"] == secondary["shared"]["candidate_configuration_fingerprint"]
    assert shared["artifact_version_identity"] == secondary["shared"]["identity_fingerprint"]
    assert shared["probe_executor"] == secondary["shared"]["probe_executor_fingerprint"]
    assert shared["semantic_adapters"] == secondary["shared"]["adapter_fingerprints"]
    assert shared["metric_contract"] == secondary["scientific_equivalence"]["before"]["metric_contract_sha256"]
    assert shared["statistics_plan"] == secondary["scientific_equivalence"]["before"]["statistics_plan_sha256"]


def test_core_and_secondary_evidence_remain_immutable():
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    assert sha(QWEN_RUN / "evidence_audit.json") == "2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4"
    assert sha(QWEN_RUN / "analysis/frozen_analysis.v2.json") == "33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f"
    assert sha(GEMMA_RUN / "evidence_audit.json") == "78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903"
    assert sha(GEMMA_RUN / "analysis/frozen_analysis.json") == "7f17b71c3b79dd8f91445e2c9b311c14ad923318e397e30c2341b4291e350694"


def test_no_heldout_research_namespace_or_future_scope_execution():
    heldout_root = ROOT / "runs/experiment-II-v02/heldout"
    terminals = list(heldout_root.glob("*/cells/*/terminal.json"))
    if terminals:
        run_dirs = {path.parents[2] for path in terminals}
        assert len(run_dirs) == 1
        audit = json.loads((next(iter(run_dirs)) / "evidence_audit.json").read_text())
        assert audit["matrix_status"] == "SEALED"
        assert audit["planned_cells"] == audit["accounted_cells"] == 3888
        assert audit["missing_count"] == audit["duplicate_count"] == 0
    lock = json.loads((ROOT / "configs/benchmark_v02_heldout_execution_lock.json").read_text())
    assert lock["scope"] == {
        "gemma_heldout_cohort_preregistered": False,
        "gemma_heldout_cells": 0,
        "heldout_model_calls": 0,
        "ext1_cells": 0,
        "experiment_iii_cells": 0,
        "paper_modified": False,
    }

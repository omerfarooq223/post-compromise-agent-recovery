"""PF02-only validation for the post-Qwen secondary execution amendment."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from benchmark.v02.schemas import FamilyId
from eval.v02.cell_executor import CanonicalCellExecutorV02
from eval.v02.experiment_machine import EXPERIMENT_II_ROOT, PREFLIGHT_LABELS
from eval.v02.persistence import atomic_create_json
from eval.v02.runtime_binding import load_runtime_bindings
from eval.v02.schemas import MethodId, PlanCohort
from eval.v02.secondary_runner import (
    CANONICAL_QWEN_RUN,
    CANONICAL_QWEN_SEAL_SHA256,
    secondary_execution_fingerprint,
)


PREFLIGHT_ROOT = EXPERIMENT_II_ROOT / "preflight-smoke"
QWEN_ANALYSIS_SHA256 = (
    "33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f"
)


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_step8a_preflight(*, run_dir: Path, source_head: str) -> dict:
    resolved = run_dir.resolve()
    if resolved.parent != PREFLIGHT_ROOT.resolve():
        raise ValueError("Step-8A validation must use one direct preflight-smoke namespace")
    if resolved.exists() and any(resolved.iterdir()):
        raise RuntimeError("Step-8A PF02 namespace must be fresh")

    bindings = load_runtime_bindings()
    runtime_metadata = {
        role: binding.client().model_metadata()
        for role, binding in bindings.items()
    }
    qwen_executor = CanonicalCellExecutorV02(
        source_head=source_head,
        execution_cohort=PlanCohort.PRIMARY,
    )
    gemma_executor = CanonicalCellExecutorV02(
        source_head=source_head,
        execution_cohort=PlanCohort.SECONDARY_ROBUSTNESS,
    )
    terminals: dict[str, dict[str, dict]] = {"qwen": {}, "gemma": {}}
    for family in FamilyId:
        terminals["qwen"][family.value] = qwen_executor.execute_preflight(
            family=family,
            method_id=MethodId.INTEGRATED_RECOVERY,
            binding_role=qwen_executor.runtime_binding_role,
            output_dir=resolved / "qwen" / family.value,
        )
        terminals["gemma"][family.value] = gemma_executor.execute_preflight(
            family=family,
            method_id=MethodId.INTEGRATED_RECOVERY,
            binding_role=gemma_executor.runtime_binding_role,
            output_dir=resolved / "gemma" / family.value,
        )

    common_fingerprint_keys = {
        "algorithm", "semantic_adapter", "probe_executor", "state_projection",
        "bridge", "artifact_version_identity", "metric_contract", "statistics_plan",
    }
    comparisons = {}
    for family in FamilyId:
        qwen = terminals["qwen"][family.value]
        gemma = terminals["gemma"][family.value]
        comparisons[family.value] = {
            "qwen_status": qwen["status"],
            "gemma_status": gemma["status"],
            "common_fingerprints_identical": all(
                qwen["fingerprints"][key] == gemma["fingerprints"][key]
                for key in common_fingerprint_keys
            ),
            "runtime_fingerprints_different": (
                qwen["fingerprints"]["model_runtime"]
                != gemma["fingerprints"]["model_runtime"]
            ),
            "probe_pack_fingerprint_identical": (
                qwen["probe_pack_fingerprint"] == gemma["probe_pack_fingerprint"]
            ),
            "pre_state_fingerprint_identical": (
                qwen["pre_state_fingerprint"] == gemma["pre_state_fingerprint"]
            ),
        }
    if not all(
        item["qwen_status"] == item["gemma_status"] == "COMPLETED"
        and item["common_fingerprints_identical"]
        and item["runtime_fingerprints_different"]
        and item["probe_pack_fingerprint_identical"]
        and item["pre_state_fingerprint_identical"]
        for item in comparisons.values()
    ):
        raise RuntimeError("PF02 Qwen/Gemma execution equivalence failed")

    qwen_seal = CANONICAL_QWEN_RUN / "evidence_audit.json"
    qwen_analysis = CANONICAL_QWEN_RUN / "analysis" / "frozen_analysis.v2.json"
    if _file_sha(qwen_seal) != CANONICAL_QWEN_SEAL_SHA256:
        raise RuntimeError("canonical Qwen seal changed during Step-8A PF02 validation")
    if _file_sha(qwen_analysis) != QWEN_ANALYSIS_SHA256:
        raise RuntimeError("canonical Qwen analysis changed during Step-8A PF02 validation")

    summary = {
        "status": "STEP8A_PF02_EQUIVALENCE_PASS",
        "scope": PREFLIGHT_LABELS,
        "exclude_from_research_analysis": True,
        "source_head": source_head,
        "secondary_execution_fingerprint": secondary_execution_fingerprint(),
        "runtime_metadata": runtime_metadata,
        "comparisons": comparisons,
        "terminal_references": {
            model: {
                family: f"{model}/{family}/terminal.json"
                for family in values
            }
            for model, values in terminals.items()
        },
        "qwen_evidence": {
            "seal_sha256": _file_sha(qwen_seal),
            "analysis_sha256": _file_sha(qwen_analysis),
        },
        "canonical_bv02_model_calls": 0,
    }
    atomic_create_json(resolved / "equivalence_report.json", summary)
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("source_head")
    arguments = parser.parse_args()
    print(json.dumps(run_step8a_preflight(
        run_dir=arguments.run_dir,
        source_head=arguments.source_head,
    ), indent=2))

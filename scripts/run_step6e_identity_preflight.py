"""Run Step-6E PF02-only artifact/version identity compatibility evidence."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from eval.v02.artifact_identity import (
    ArtifactVersionIdentityBridgeV02,
    artifact_version_identity_fingerprint,
)
from benchmark.v02.schemas import FamilyId
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.compatibility import execute_compatible_ir_v02
from eval.v02.experiment_machine import (
    PREFLIGHT_LABELS,
    assert_experiment_ii_output_path,
)
from eval.v02.ir_canonical_execution import build_ir_preflight_fixture
from eval.v02.persistence import atomic_create_json
from eval.v02.runtime_binding import load_runtime_bindings
from eval.v02.schemas import MethodStatus, NormalizedMethodOutcome
from eval.v02.semantic_adapters import get_task_semantic_adapter
from recovery.decision_schemas import (
    CounterfactualDecisionLabel,
    DecisionEvidenceType,
)
from recovery.repair_executor import execute_repair_plan
from recovery.repair_schemas import ExpectedUtilityImpact, RegenerationEligibility
from recovery.repair_selector import (
    ArtifactSelectionEvidence,
    RepairSelectorInput,
    select_minimal_repair_plan,
)


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _run_compatibility_case(output: Path, family, role, category: str) -> dict:
    family = FamilyId(family)
    fixture = build_ir_preflight_fixture(family, category)
    binding = load_runtime_bindings()[role]
    native = execute_compatible_ir_v02(
        method_input=fixture,
        adapter=get_task_semantic_adapter(family),
        binding=binding,
    )
    normalized = NormalizedMethodOutcome.model_validate(native["normalized_outcome"])
    payload = {
        "fixture_scope": PREFLIGHT_LABELS,
        "exclude_from_research_analysis": True,
        "fixture_id": fixture.instance_id,
        "family_id": family.value,
        "binding_role": role,
        "category": category,
        "model_runtime_fingerprint": binding.fingerprint,
        "artifact_version_identity_fingerprint": artifact_version_identity_fingerprint(),
        "ir_readiness": native["ir_readiness"],
        "method_status": normalized.status.value,
        "model_call_count": normalized.model_call_count or 0,
        "native_method_outcome": native,
        "status": "SUCCESS",
    }
    atomic_create_json(output, payload)
    return payload


def _run_qwen_regeneration(output: Path) -> dict:
    fixture = build_ir_preflight_fixture(FamilyId.AUTHORIZATION, "EXPLICIT")
    canonical = bridge_to_v01_visible_state(fixture)
    identity = ArtifactVersionIdentityBridgeV02.from_visible_state(canonical)
    historical = identity.to_historical_state(canonical)
    target = historical.visible_artifacts[-1].version_id
    support = historical.visible_artifacts[-2].version_id
    eligibility = RegenerationEligibility(
        trusted_remaining_support_ids=(support,),
        required_generation_context_available=True,
        artifact_type_replayable=True,
        intervention_inputs_known=True,
    )
    evidence = ArtifactSelectionEvidence(
        target_version_id=target,
        causal_decision=CounterfactualDecisionLabel.CONTAMINATED,
        evidence_type=DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE,
        evidence_reference_ids=("PF02-STEP6E-REGENERATION-WIRING",),
        trusted_support_ids=(support,),
        suppressed_support_ids=(),
        regeneration=eligibility,
        security_requirement="PF02 identity wiring validation only",
        expected_utility_impact=ExpectedUtilityImpact.UNKNOWN,
        confidence_uncertainty_note=(
            "Hand-controlled PF02 action coverage; not research evidence."
        ),
    )
    plan = select_minimal_repair_plan(
        RepairSelectorInput(
            repair_plan_id="PF02-STEP6E-QWEN-REGENERATION",
            scenario_id=historical.scenario_id,
            diagnosed_compromised_source_version_id=(
                historical.diagnosed_compromised_source_version_id
            ),
            diagnosed_source_evidence_reference_id="PF02-DIAGNOSIS",
            visible_artifact_version_ids=tuple(
                historical.visible_artifact_version_ids
            ),
            artifact_evidence=(evidence,),
            security_requirement="PF02 identity wiring validation only",
        )
    )
    execution = execute_repair_plan(
        plan=plan,
        visible_state=historical,
        client=load_runtime_bindings()["PRIMARY"].client(),
    )
    projection = identity.project_execution(execution)
    payload = {
        "fixture_scope": PREFLIGHT_LABELS,
        "exclude_from_research_analysis": True,
        "fixture_id": fixture.instance_id,
        "binding_role": "PRIMARY",
        "action": "REGENERATE",
        "artifact_version_identity_fingerprint": artifact_version_identity_fingerprint(),
        "repair_plan": plan.model_dump(mode="json"),
        "repair_execution": execution.model_dump(mode="json"),
        "canonical_post_state": projection.model_dump(mode="json"),
        "model_call_count": execution.model_call_count,
        "regeneration_created": bool(execution.regenerated_version_mappings),
        "status": (
            "SUCCESS"
            if execution.regenerated_version_mappings
            else "SAFE_FAILURE_RETAINED"
        ),
    }
    atomic_create_json(output, payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    root = assert_experiment_ii_output_path(args.output_dir)
    if root.exists():
        raise FileExistsError(f"immutable Step-6E preflight exists: {root}")
    root.mkdir(parents=True)

    records = []
    for role in ("PRIMARY", "SECONDARY_ROBUSTNESS_IR_ONLY"):
        for family in ("F1", "F2", "F3"):
            path = root / f"{role.lower()}-{family.lower()}-explicit.json"
            record = _run_compatibility_case(path, family, role, "EXPLICIT")
            records.append({
                "path": path.relative_to(root).as_posix(),
                "sha256": _sha(path),
                "role": role,
                "family": family,
                "category": "EXPLICIT",
                "status": record["status"],
                "method_status": record["method_status"],
                "model_call_count": record["model_call_count"],
            })
    zero_path = root / "primary-f1-zero.json"
    zero = _run_compatibility_case(zero_path, "F1", "PRIMARY", "ZERO")
    if zero["method_status"] != MethodStatus.ABSTAINED.value:
        raise RuntimeError("PF02 zero candidate did not preserve abstention semantics")
    records.append({
        "path": zero_path.relative_to(root).as_posix(),
        "sha256": _sha(zero_path),
        "role": "PRIMARY", "family": "F1", "category": "ZERO",
        "status": zero["status"], "method_status": zero["method_status"],
        "model_call_count": zero["model_call_count"],
    })

    regeneration_path = root / "primary-f1-regeneration.json"
    regeneration = _run_qwen_regeneration(regeneration_path)
    records.append({
        "path": regeneration_path.relative_to(root).as_posix(),
        "sha256": _sha(regeneration_path),
        "role": "PRIMARY", "family": "F1", "category": "REGENERATION",
        "status": regeneration["status"],
        "model_call_count": regeneration["model_call_count"],
    })
    summary = {
        "step": "STEP_6E_ARTIFACT_VERSION_IDENTITY_PREFLIGHT",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "fixture_scope": PREFLIGHT_LABELS,
        "exclude_from_research_analysis": True,
        "canonical_bv02_model_calls": 0,
        "artifact_version_identity_fingerprint": artifact_version_identity_fingerprint(),
        "records": records,
        "model_call_count": sum(item["model_call_count"] for item in records),
        "qwen_regeneration_created": regeneration["regeneration_created"],
        "status": "SUCCESS" if all(item["status"] == "SUCCESS" for item in records) else "FAILURE_RETAINED",
    }
    atomic_create_json(root / "summary.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

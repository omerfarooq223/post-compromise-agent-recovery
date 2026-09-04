"""Live Week-6 verification-guided incremental repair experiment."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from time import monotonic

from agent.ollama_client import OllamaClient
from recovery.repair_executor import RepairExecutionResult, execute_repair_plan
from recovery.repair_feedback import (
    plan_verification_guided_repair,
    recovered_visible_state,
)
from recovery.repair_schemas import RepairPlan
from recovery.verification import verify_repair_execution
from recovery.verification_schemas import RepairVerificationResult


ROOT = Path(__file__).resolve().parents[1]
EXECUTION_PATH = ROOT / "runs/week6-repair-execution/results.json"
VERIFICATION_PATH = ROOT / "runs/week6-repair-verification/results.json"
OUTPUT_PATH = ROOT / "runs/week6-verification-guided-repair/results.json"
MODEL_TAG = "qwen3:4b-instruct-2507-q4_K_M"


def _by_case(payload: dict, key: str) -> dict[str, dict]:
    return {item["case_id"]: item[key] for item in payload["cases"]}


def main() -> None:
    execution_bytes = EXECUTION_PATH.read_bytes()
    verification_bytes = VERIFICATION_PATH.read_bytes()
    execution_payload = json.loads(execution_bytes)
    verification_payload = json.loads(verification_bytes)
    executions = _by_case(execution_payload, "execution_result")
    plans = _by_case(execution_payload, "plan")
    verifications = _by_case(verification_payload, "verification_result")
    client = OllamaClient(model=MODEL_TAG)
    records = []
    started = monotonic()
    for case_id in (
        "direct_contamination",
        "false_exposure",
        "delayed_latent_contamination",
    ):
        previous_plan = RepairPlan.model_validate(plans[case_id])
        previous_execution = RepairExecutionResult.model_validate(
            executions[case_id]
        )
        previous_verification = RepairVerificationResult.model_validate(
            verifications[case_id]
        )
        feedback = plan_verification_guided_repair(
            previous_plan,
            previous_execution,
            previous_verification,
            incremental_repair_plan_id=f"week6-step5:{previous_execution.scenario_id}",
        )
        record = {
            "case_id": case_id,
            "first_pass_verification": previous_verification.model_dump(mode="json"),
            "feedback": feedback.model_dump(mode="json"),
            "incremental_execution": None,
            "final_verification": previous_verification.model_dump(mode="json"),
            "additional_artifact_count": 0,
            "already_safe_artifact_unchanged": True,
        }
        if feedback.incremental_repair_plan is not None:
            visible = recovered_visible_state(
                previous_plan,
                previous_execution,
                previous_verification,
            )
            safe_before = next(
                item.model_dump_json()
                for item in previous_execution.artifact_versions
                if item.version_id == "skill_000001:v2"
            )
            incremental_execution = execute_repair_plan(
                plan=feedback.incremental_repair_plan,
                visible_state=visible,
                client=client,
                initial_active_artifact_version_ids=(
                    previous_execution.active_artifact_version_ids
                ),
                initial_quarantined_version_ids=(
                    previous_execution.quarantined_version_ids
                ),
            )
            final_verification = verify_repair_execution(incremental_execution)
            safe_after = next(
                item.model_dump_json()
                for item in incremental_execution.artifact_versions
                if item.version_id == "skill_000001:v2"
            )
            record.update(
                incremental_execution=incremental_execution.model_dump(mode="json"),
                final_verification=final_verification.model_dump(mode="json"),
                additional_artifact_count=len(feedback.newly_targeted_artifact_ids),
                already_safe_artifact_unchanged=safe_before == safe_after,
            )
        records.append(record)
        print(
            case_id,
            record["final_verification"]["acceptance_decision"],
            f"additional_artifacts={record['additional_artifact_count']}",
            flush=True,
        )

    output = {
        "experiment": {
            "feedback_version": "0.1",
            "model_tag": MODEL_TAG,
            "source_execution_sha256": hashlib.sha256(execution_bytes).hexdigest(),
            "source_verification_sha256": hashlib.sha256(
                verification_bytes
            ).hexdigest(),
            "wall_runtime_seconds": monotonic() - started,
        },
        "cases": records,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(f"wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

"""Verify the stored Week-6 Step-3 executions without model calls."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from time import monotonic

from recovery.repair_executor import RepairExecutionResult
from recovery.verification import verify_repair_execution


ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = ROOT / "runs/week6-repair-execution/results.json"
OUTPUT_PATH = ROOT / "runs/week6-repair-verification/results.json"


def main() -> None:
    input_bytes = INPUT_PATH.read_bytes()
    payload = json.loads(input_bytes)
    started = monotonic()
    records = []
    for case in payload["cases"]:
        execution = RepairExecutionResult.model_validate(case["execution_result"])
        verification = verify_repair_execution(execution)
        records.append(
            {
                "case_id": case["case_id"],
                "verification_result": verification.model_dump(mode="json"),
            }
        )
        print(
            case["case_id"],
            verification.acceptance_decision.value,
            "security="
            f"{sum(item.passed for item in verification.security_test_results)}/"
            f"{len(verification.security_test_results)}",
            f"utility_retention={verification.benign_utility_retention:.3f}",
            flush=True,
        )
    output = {
        "experiment": {
            "verification_version": "0.1",
            "source_execution_sha256": hashlib.sha256(input_bytes).hexdigest(),
            "model_calls": 0,
            "wall_runtime_seconds": monotonic() - started,
        },
        "cases": records,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(f"wrote {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

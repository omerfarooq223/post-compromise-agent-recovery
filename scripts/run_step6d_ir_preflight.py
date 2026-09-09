"""Run only the frozen PF02 Step-6D IR validation matrix."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from benchmark.v02.schemas import FamilyId
from eval.v02.compatibility import run_preflight_compatibility_smoke
from eval.v02.experiment_machine import EXPERIMENT_II_ROOT, PREFLIGHT_LABELS
from eval.v02.ir_canonical_execution import build_ir_preflight_fixture
from eval.v02.runtime_binding import load_runtime_bindings
from eval.v02.semantic_adapters import get_task_semantic_adapter


RUN = EXPERIMENT_II_ROOT / "preflight-smoke" / "step6d-ir-canonical-20260909-v3"


def main() -> None:
    if RUN.exists():
        raise FileExistsError(f"immutable PF02 matrix already exists: {RUN}")
    records = []
    for role in ("PRIMARY", "SECONDARY_ROBUSTNESS_IR_ONLY"):
        binding = load_runtime_bindings()[role]
        for family in FamilyId:
            for category in ("EXPLICIT", "INFERRED", "ZERO"):
                fixture = build_ir_preflight_fixture(family, category)
                output = RUN / role.lower() / family.value / category.lower()
                summary = run_preflight_compatibility_smoke(
                    fixture=fixture,
                    adapter=get_task_semantic_adapter(family),
                    binding=binding,
                    output_directory=output,
                )
                payload = json.loads(summary.read_text())
                records.append({
                    "role": role,
                    "family_id": family.value,
                    "category": category,
                    "status": payload["status"],
                    "ir_readiness": payload["ir_readiness"],
                    "model_call_count": payload["model_call_count"],
                    "summary": summary.relative_to(RUN).as_posix(),
                })
    total = sum(int(item["model_call_count"]) for item in records)
    (RUN / "summary.json").write_text(json.dumps({
        "step": "STEP_6D_PF02_IR_CANONICAL_VALIDATION",
        "fixture_scope": PREFLIGHT_LABELS,
        "exclude_from_research_analysis": True,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "planned_paths": 18,
        "completed_paths": len(records),
        "model_call_count": total,
        "canonical_bv02_model_calls": 0,
        "records": records,
    }, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()

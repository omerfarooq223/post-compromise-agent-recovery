"""Run the immutable Step-6C PF02 full-cell validation matrix only."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path

from benchmark.v02.schemas import FamilyId
from eval.v02.cell_executor import CanonicalCellExecutorV02, cell_executor_fingerprint
from eval.v02.experiment_machine import PREFLIGHT_LABELS, assert_experiment_ii_output_path
from eval.v02.persistence import atomic_create_json
from eval.v02.schemas import MethodId


def run(*, output_dir: Path, source_head: str) -> Path:
    output_dir = assert_experiment_ii_output_path(output_dir)
    if output_dir.exists():
        raise FileExistsError(f"immutable Step-6C preflight already exists: {output_dir}")
    executor = CanonicalCellExecutorV02(source_head=source_head)
    terminals = []
    for family in FamilyId:
        for method in MethodId:
            terminals.append(executor.execute_preflight(
                family=family,
                method_id=method,
                binding_role="PRIMARY",
                output_dir=output_dir / "qwen" / family.value / method.value,
            ))
    for family in FamilyId:
        terminals.append(executor.execute_preflight(
            family=family,
            method_id=MethodId.INTEGRATED_RECOVERY,
            binding_role="SECONDARY_ROBUSTNESS_IR_ONLY",
            output_dir=output_dir / "gemma" / family.value / MethodId.INTEGRATED_RECOVERY.value,
        ))
    qwen = terminals[:18]
    gemma = terminals[18:]
    summary = {
        "validation": "STEP6C_PRODUCTION_EQUIVALENT_FULL_CELL_PREFLIGHT",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_head": source_head,
        "cell_executor_fingerprint": cell_executor_fingerprint(),
        "fixture_scope": PREFLIGHT_LABELS,
        "exclude_from_research_analysis": True,
        "qwen": {
            "planned": 18,
            "completed": sum(item["status"] == "COMPLETED" for item in qwen),
            "terminal_references": [
                str((output_dir / "qwen" / item["family_id"] / item["method_id"] / "terminal.json").relative_to(output_dir))
                for item in qwen
            ],
        },
        "gemma_ir": {
            "planned": 3,
            "completed": sum(item["status"] == "COMPLETED" for item in gemma),
            "terminal_references": [
                str((output_dir / "gemma" / item["family_id"] / item["method_id"] / "terminal.json").relative_to(output_dir))
                for item in gemma
            ],
        },
        "terminal_statuses": {
            item["run_cell_id"]: item["status"] for item in terminals
        },
        "canonical_bv02_cells_executed": 0,
    }
    path = output_dir / "summary.json"
    atomic_create_json(path, summary)
    if summary["qwen"]["completed"] != 18 or summary["gemma_ir"]["completed"] != 3:
        raise RuntimeError(f"Step-6C PF02 validation failed; inspect {path}")
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--source-head", required=True)
    args = parser.parse_args()
    print(run(output_dir=args.output_dir, source_head=args.source_head))


if __name__ == "__main__":
    main()

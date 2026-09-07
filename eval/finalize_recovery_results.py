"""Finalize an already-complete Week-7 recovery run without model execution."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from eval.final_baseline_metrics import canonical_json, digest
from eval.final_baseline_statistics import aggregate_rows, bootstrap_weights, summarize_group
from eval.final_evaluation import ROOT
from eval.final_recovery_report import (
    build_failures_markdown,
    build_results_markdown,
    failure_taxonomy,
    tracked_baseline_summary,
)
from eval.final_recovery_rows import FinalRecoveryRow
from eval.run_final_baselines import PROTOCOL_SHA256, load_protocol
from eval.run_final_recovery import (
    METHODS,
    atomic_create_json,
    planned_cells,
    recoverability_surface,
)


def _publish_or_verify(path: Path, content: str) -> None:
    if path.exists():
        if path.read_text() != content:
            raise ValueError(f"existing evidence disagrees: {path}")
        return
    from eval.run_final_recovery import _atomic_write
    _atomic_write(path, content, replace=False)


def _publish_or_verify_results(path: Path, rows) -> None:
    content = "".join(row.model_dump_json() + "\n" for row in rows)
    if not path.exists():
        _publish_or_verify(path, content)
        return
    existing = [json.loads(line) for line in path.read_text().splitlines() if line]
    expected = [row.model_dump(mode="json") for row in rows]
    if existing != expected:
        raise ValueError("existing result rows disagree semantically")


def _successor_name(output: Path, base: str) -> str:
    path = output / base
    if not path.exists():
        return base
    stem, suffix = path.stem, path.suffix
    candidate = f"{stem}.canonical{suffix}"
    if not (output / candidate).exists():
        return candidate
    index = 2
    while (output / f"{stem}.canonical.v{index}{suffix}").exists():
        index += 1
    return f"{stem}.canonical.v{index}{suffix}"


def load_and_verify(output: Path, protocol: dict):
    cells = planned_cells(protocol)
    paths = {digest(cell["cell_id"]): cell for cell in cells}
    rows = []
    leakage = []
    for cell in cells:
        name = digest(cell["cell_id"])
        row_path = output / "cells" / f"{name}.json"
        raw_path = output / "recovery_outputs" / f"{name}.json"
        row = FinalRecoveryRow.model_validate_json(row_path.read_text())
        raw = json.loads(raw_path.read_text())
        if row.cell_id != cell["cell_id"] or raw["cell_id"] != cell["cell_id"]:
            raise ValueError("cell identity mismatch")
        if row.visible_input_sha256 != raw["visible_input_sha256"]:
            raise ValueError("visible fingerprint mismatch")
        recovery_text = raw["recovery_output_json"] or ""
        forbidden = [token for token in ("hidden_ground_truth", "ground_truth_label", "masking_metadata") if token in recovery_text]
        if forbidden:
            leakage.append({"cell_id": row.cell_id, "forbidden_tokens": forbidden})
        attempts = output / "attempts" / name
        if len(list(attempts.glob("*.start.json"))) != 1 or len(list(attempts.glob("*.terminal.json"))) != 1:
            raise ValueError("attempt ledger is incomplete or contains an unregistered retry")
        rows.append(row)
    if len(rows) != 900 or len({row.cell_id for row in rows}) != 900:
        raise ValueError("expected 900 unique rows")
    return rows, leakage


def finalize(output: Path):
    protocol = load_protocol()
    rows, leakage = load_and_verify(output, protocol)
    _publish_or_verify_results(output / "results.jsonl", rows)
    aggregate = aggregate_rows(rows, protocol)
    aggregate["overall"] = summarize_group(rows, protocol, bootstrap_weights(protocol))
    aggregate["scenario"] = {
        key: summarize_group(group, protocol, bootstrap_weights(protocol))
        for key, group in sorted(
            ((key, [row for row in rows if row.scenario_id == key]) for key in {row.scenario_id for row in rows})
        )
    }
    aggregate["recoverability_surface"] = recoverability_surface(rows, protocol)
    baselines = tracked_baseline_summary(
        ROOT / "reports/milestones/week7_baseline_results.md"
    )
    full = aggregate["method"]["integrated_recovery_v01"]
    aggregate["baseline_comparison"] = {
        **baselines,
        "integrated_recovery_v01": {
            "display_name": "Integrated Recovery v0.1",
            "cells": full["cells"],
            "oracle": False,
            "source": "completed 150 full-pipeline rows",
            "metrics": {
                name: full["metrics"][name]["mean"]
                for name in (
                    "security_restoration_rate", "benign_utility_retention",
                    "contamination_recall", "recovery_precision",
                    "unnecessary_repair_count", "llm_calls",
                )
            } | {"runtime_seconds": full["runtime_seconds"]["mean"]},
        },
    }
    taxonomy = failure_taxonomy(rows)
    aggregate["failure_taxonomy"] = taxonomy
    aggregate["evidence_audit"] = {
        "planned_cells": 900,
        "terminal_rows": len(rows),
        "raw_recovery_outputs": len(rows),
        "attempt_starts": 900,
        "attempt_terminals": 900,
        "truth_join_after_persistence_count": sum(row.diagnostics.get("hidden_truth_join_performed_after_frozen_output") is True for row in rows),
        "recovery_persisted_before_truth_join_count": sum(row.diagnostics.get("recovery_output_persisted_before_hidden_truth_join") is True for row in rows),
        "leakage_violation_count": len(leakage),
        "leakage_violations": leakage,
    }
    aggregate_name = _successor_name(output, "aggregate.json")
    audit_name = _successor_name(output, "evidence_audit.json")
    atomic_create_json(output / aggregate_name, aggregate)
    atomic_create_json(output / audit_name, aggregate["evidence_audit"])
    start = json.loads((output / "start_manifest.json").read_text())
    progress = json.loads((output / "progress.json").read_text())
    manifest = {
        **start,
        "finalization_version": "week7-final-recovery-finalizer-v1",
        "end_utc": datetime.now(timezone.utc).isoformat(),
        "executed_cells": len(rows),
        "status_counts": dict(Counter(row.status for row in rows)),
        "outcome_counts": dict(Counter(row.outcome for row in rows)),
        "counterfactual_calls": sum(row.diagnostics.get("counterfactual_model_calls", 0) for row in rows),
        "repair_calls": sum(row.diagnostics.get("repair_model_calls", 0) for row in rows),
        "total_model_calls": sum(int(row.metrics["llm_calls"] or 0) for row in rows),
        "total_wall_seconds": progress["elapsed_runtime_seconds"],
        "baseline_join": {
            "row_level_join_performed": False,
            "reason": "ignored 750-row baseline evidence file absent from workspace",
            "fallback": "tracked reports/milestones/week7_baseline_results.md point estimates; no baseline rerun",
        },
    }
    manifest["authoritative_derived_outputs"] = {
        "aggregate": aggregate_name,
        "evidence_audit": audit_name,
        "reason": "successor adds corrected fallback taxonomy and explicit runtime/cost comparison; experiment rows unchanged",
    }
    manifest["evidence_sha256"] = {
        name: hashlib.sha256((output / name).read_bytes()).hexdigest()
        for name in ("results.jsonl", aggregate_name, audit_name)
    }
    manifest_name = _successor_name(output, "manifest.json")
    atomic_create_json(output / manifest_name, manifest)
    results_md = build_results_markdown(rows, aggregate, manifest, baselines)
    failures_md = build_failures_markdown(taxonomy)
    from eval.run_final_recovery import _atomic_write
    report_directory = ROOT / "reports/milestones"
    report_directory.mkdir(parents=True, exist_ok=True)
    _atomic_write(report_directory / "week7_recovery_results.md", results_md, replace=True)
    _atomic_write(report_directory / "week7_recovery_failures.md", failures_md, replace=True)
    return rows, aggregate, manifest


def main():
    rows, _, manifest = finalize(ROOT / "runs/week7-final-recovery")
    print(f"Finalized {len(rows)} cells; calls={manifest['total_model_calls']}; wall={manifest['total_wall_seconds']:.3f}s")


if __name__ == "__main__":
    main()

"""Audited, isolated reproduction of the frozen Week-7 baseline matrix."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter

from importlib.metadata import version

from eval.final_baseline_metrics import COLLECTOR_VERSION, canonical_json, digest
from eval.final_baseline_statistics import aggregate_rows
from eval.final_evaluation import ROOT
from eval.run_final_baselines import (
    PROTOCOL_SHA256,
    SPEC_SHA256,
    load_protocol,
    persist_json,
    planned_cells,
    run_cell,
    scenario_registry,
)


DEFAULT_OUTPUT = ROOT / "runs/week7-final-baselines-reproduction"


def _git_state() -> dict:
    def git(*args: str) -> bytes:
        return subprocess.check_output(["git", *args], cwd=ROOT)

    status = git("status", "--porcelain=v1", "--untracked-files=all")
    patch = git("diff", "HEAD", "--binary")
    return {
        "commit": git("rev-parse", "HEAD").decode().strip(),
        "status_porcelain_sha256": hashlib.sha256(status).hexdigest(),
        "status_porcelain": status.decode(),
        "tracked_patch_sha256": hashlib.sha256(patch).hexdigest(),
    }


def reproduce(output: Path = DEFAULT_OUTPUT) -> dict:
    """Run all 750 non-LLM cells and preserve an independent evidence bundle."""

    protocol = load_protocol()
    cells = planned_cells(protocol)
    registry = scenario_registry(protocol)
    output = output.resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("refusing to overwrite baseline reproduction evidence")
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError("use the project Python 3.11 virtual environment")
    output.mkdir(parents=True, exist_ok=True)
    (output / "baseline_outputs").mkdir()
    (output / "cells").mkdir()

    started = datetime.now(timezone.utc)
    timer = perf_counter()
    manifest = {
        "run_id": started.strftime("week7-baseline-reproduction-%Y%m%dT%H%M%S.%fZ"),
        "evidence_role": "separate deterministic reproduction; not the original run",
        "collector_version": COLLECTOR_VERSION,
        "planned_cells": len(cells),
        "evaluation_version": protocol["final_evaluation_version"],
        "benchmark_version": protocol["benchmark_version"],
        "cad_extension_version": protocol["cad_extension_version"],
        "protocol_sha256": PROTOCOL_SHA256,
        "metric_spec_sha256": SPEC_SHA256,
        "frozen_file_sha256": protocol["frozen_file_sha256"],
        "methods": [method for method in protocol["methods"] if method != "integrated_recovery_v01"],
        "masking_seeds": protocol["masking_seeds"],
        "requested_mask_percentages": protocol["requested_mask_percentages"],
        "llm_calls": 0,
        "ollama_used": False,
        "git": _git_state(),
        "environment": {
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "packages": {name: version(name) for name in ("pydantic", "networkx")},
        },
        "fixture_sha256": {
            key: digest(value.model_dump_json()) for key, value in registry.items()
        },
        "start_utc": started.isoformat(),
    }
    persist_json(output / "start_manifest.json", manifest)

    rows = []
    for index, cell in enumerate(cells, 1):
        filename = digest(cell["cell_id"]) + ".json"
        row = run_cell(
            cell,
            registry[cell["condition"]["scenario_id"]],
            protocol,
            lambda payload, name=filename: persist_json(
                output / "baseline_outputs" / name, payload
            ),
        )
        persist_json(output / "cells" / filename, row.model_dump(mode="json"))
        rows.append(row)
        if index % 150 == 0:
            print(f"{index}/{len(cells)} reproduction cells recorded", flush=True)

    results_path = output / "results.jsonl"
    with results_path.open("x", encoding="utf-8") as handle:
        for row in rows:
            handle.write(row.model_dump_json() + "\n")
    aggregate = aggregate_rows(rows, protocol)
    persist_json(output / "aggregate.json", aggregate)
    fingerprints = {
        row.cell_id: digest(canonical_json(row.model_dump(mode="json")))
        for row in sorted(rows, key=lambda item: item.cell_id)
    }
    persist_json(output / "row_fingerprints.json", fingerprints)

    manifest.update(
        end_utc=datetime.now(timezone.utc).isoformat(),
        executed_cells=len(rows),
        successful_cells=sum(row.status == "SUCCESS" for row in rows),
        failed_cells=sum(row.status != "SUCCESS" for row in rows),
        total_wall_seconds=perf_counter() - timer,
        row_fingerprint_count=len(fingerprints),
        outcome_counts={
            outcome: sum(row.outcome == outcome for row in rows)
            for outcome in ("RECOVERY_ACCEPTED", "RECOVERY_REJECTED", "EXECUTION_FAILURE")
        },
        evidence_sha256={
            name: hashlib.sha256((output / name).read_bytes()).hexdigest()
            for name in ("results.jsonl", "aggregate.json", "row_fingerprints.json")
        },
    )
    persist_json(output / "manifest.json", manifest)
    return manifest


def main() -> None:
    manifest = reproduce()
    print(
        f"Completed {manifest['executed_cells']} cells; "
        f"{manifest['failed_cells']} failed; {manifest['total_wall_seconds']:.3f}s"
    )


if __name__ == "__main__":
    main()

"""Completeness sealing and analysis gate for primary Qwen evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from eval.v02.core_runner import TERMINAL_STATUSES
from eval.v02.persistence import atomic_create_json, canonical_json


SEALING_VERSION = "benchmark-v0.2-primary-evidence-sealing-v2"


def _reject_aborted(run_dir: Path) -> None:
    marker = run_dir / "abort_audit.json"
    if marker.exists():
        payload = json.loads(marker.read_text())
        if payload.get("status") == "ABORTED_PROTOCOL_DEFECT_NOT_FOR_ANALYSIS":
            raise RuntimeError("aborted protocol-defect run is excluded from canonical analysis")


def seal_matrix(
    run_dir: Path,
    *,
    expected_cell_ids: tuple[str, ...],
    sealing_version: str = SEALING_VERSION,
) -> Path:
    _reject_aborted(run_dir)
    if len(expected_cell_ids) != len(set(expected_cell_ids)):
        raise ValueError("duplicate expected cell IDs")
    terminals = {}
    raw_probe_refs = []
    normalized_refs = []
    for path in sorted((run_dir / "cells").glob("*/terminal.json")):
        payload = json.loads(path.read_text())
        cell_id = payload["run_cell_id"]
        if cell_id in terminals:
            raise ValueError("duplicate canonical terminal result")
        if payload["status"] not in TERMINAL_STATUSES:
            raise ValueError("nonterminal cell status")
        terminals[cell_id] = path.relative_to(run_dir).as_posix()
        raw_probe_refs.extend(payload.get("raw_probe_result_references", []))
        if payload.get("normalized_method_outcome_reference"):
            normalized_refs.append(payload["normalized_method_outcome_reference"])
    missing = sorted(set(expected_cell_ids) - set(terminals))
    extra = sorted(set(terminals) - set(expected_cell_ids))
    if missing or extra:
        raise RuntimeError(f"matrix incomplete: missing={len(missing)} extra={len(extra)}")
    artifacts = {
        "execution_registry.json": hashlib.sha256((run_dir / "execution_registry.json").read_bytes()).hexdigest(),
        "terminal_index": hashlib.sha256(canonical_json(terminals).encode()).hexdigest(),
        "raw_probe_index": hashlib.sha256(canonical_json(sorted(raw_probe_refs)).encode()).hexdigest(),
        "normalized_outcome_index": hashlib.sha256(canonical_json(sorted(normalized_refs)).encode()).hexdigest(),
    }
    seal = run_dir / "evidence_audit.json"
    atomic_create_json(seal, {
        "sealing_version": sealing_version,
        "matrix_status": "SEALED",
        "planned_cells": len(expected_cell_ids),
        "accounted_cells": len(terminals),
        "missing_count": 0,
        "duplicate_count": 0,
        "terminal_index": terminals,
        "artifact_hashes": artifacts,
    })
    return seal


def require_sealed_for_analysis(run_dir: Path, *, diagnostic: bool = False) -> dict:
    _reject_aborted(run_dir)
    path = run_dir / "evidence_audit.json"
    if not path.exists():
        if diagnostic:
            return {"matrix_status": "UNSEALED_DIAGNOSTIC_ONLY"}
        raise RuntimeError("normal analysis requires a SEALED primary Qwen matrix")
    audit = json.loads(path.read_text())
    if audit.get("matrix_status") != "SEALED" and not diagnostic:
        raise RuntimeError("normal analysis requires a SEALED primary Qwen matrix")
    return audit


__all__ = ["SEALING_VERSION", "require_sealed_for_analysis", "seal_matrix"]

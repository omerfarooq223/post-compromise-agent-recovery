"""Offline Final Evaluation v0.1 protocol checks; no experiment runner."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from benchmark.schemas import VisibleBenchmarkState
from recovery.decision_schemas import CounterfactualDecisionLabel
from recovery.pipeline import IntegratedRecoveryConfig

FINAL_EVALUATION_VERSION = "0.1"
ROOT = Path(__file__).resolve().parents[1]


def load_final_evaluation_protocol() -> dict:
    """Load the harness-only manifest and reject changed frozen dependencies."""
    protocol = json.loads((ROOT / "configs/final_evaluation_v01.json").read_text())
    if protocol["final_evaluation_version"] != FINAL_EVALUATION_VERSION:
        raise ValueError("unsupported final evaluation version")
    for filename, digest in protocol["frozen_file_sha256"].items():
        if hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f"frozen dependency changed: {filename}")
    IntegratedRecoveryConfig.model_validate_json(
        (ROOT / "configs/integrated_recovery_v01.json").read_text()
    )
    return protocol


def detach_recovery_input(visible: VisibleBenchmarkState) -> VisibleBenchmarkState:
    """Revalidate the visible boundary, including unvalidated model_copy edits.

    The evaluation manifest, CAD labels and masking records must never be
    forwarded to recovery. Oracle execution is a separate harness operation.
    """
    if type(visible) is not VisibleBenchmarkState:
        raise TypeError("expected VisibleBenchmarkState only")
    return VisibleBenchmarkState.model_validate(visible.model_dump(mode="python"))


def forced_binary_label(label: CounterfactualDecisionLabel) -> CounterfactualDecisionLabel:
    """Evaluation-only conservative projection; canonical decision is retained.

    This label is an ablation policy output, never replacement evidence in a
    CounterfactualDecision. The final runner must keep both labels in its log.
    """
    if not isinstance(label, CounterfactualDecisionLabel):
        raise TypeError("expected a recovery decision label")
    if label is CounterfactualDecisionLabel.UNCERTAIN:
        return CounterfactualDecisionLabel.CONTAMINATED
    return label

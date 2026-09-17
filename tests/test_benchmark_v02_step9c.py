"""Step-9C sealed-evidence closure and deterministic-analysis checks."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path

import pytest

from eval.v02.heldout_analysis import build_analysis
from eval.v02.persistence import canonical_json


ROOT = Path(__file__).resolve().parents[1]
RUN_RELATIVE = Path("runs/experiment-II-v02/heldout/step9-heldout-qwen-20260913-v1")
RUN = ROOT / RUN_RELATIVE
CLOSURE = ROOT / "configs/benchmark_v02_step9_closure.json"
ANALYSIS_SHA = "d5863bcf7b81b15f3493beb508c49141629545953a8710a7a36c16dfc20e56df"
SEAL_SHA = "77fe6484c4a7c993d1b7720650b42f6ec0d456bee00f8a53a8344b62b08f0306"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_step9_closure_metadata_preserves_scope_and_exact_hashes():
    closure = json.loads(CLOSURE.read_text())
    assert closure["status"] == "STEP9_HELDOUT_COMPLETE_SEALED"
    assert closure["heldout_evidence_seal_sha256"] == SEAL_SHA
    assert closure["heldout_canonical_analysis_sha256"] == ANALYSIS_SHA
    assert closure["scope_audit"] == {
        "research_cells_executed_during_closure": 0,
        "qwen_core_rerun_cells": 0,
        "gemma_rerun_cells": 0,
        "gemma_heldout_cells": 0,
        "ext1_cells": 0,
        "experiment_iii_cells": 0,
        "paper_modified": False,
    }


@pytest.mark.skipif(not (RUN / "evidence_audit.json").exists(), reason="canonical held-out evidence is gitignored")
def test_heldout_seal_and_accounting_are_exact():
    assert _sha(RUN / "evidence_audit.json") == SEAL_SHA
    audit = json.loads((RUN / "evidence_audit.json").read_text())
    assert audit["matrix_status"] == "SEALED"
    assert audit["planned_cells"] == audit["accounted_cells"] == 3888
    assert audit["missing_count"] == audit["duplicate_count"] == 0
    assert len(audit["terminal_index"]) == 3888
    assert len(list((RUN / "checkpoints").glob("batch-*.json"))) == 36
    statuses = Counter(
        json.loads((RUN / reference).read_text())["status"]
        for reference in audit["terminal_index"].values()
    )
    assert statuses == {"COMPLETED": 3385, "FAILED_PARSE": 503}
    analysis = json.loads((RUN / "analysis/frozen_analysis.json").read_text())
    assert analysis["cluster_count"] == 216


@pytest.mark.skipif(not (RUN / "analysis/frozen_analysis.json").exists(), reason="canonical held-out evidence is gitignored")
def test_heldout_analysis_rebuild_is_byte_identical():
    stored = (RUN / "analysis/frozen_analysis.json").read_bytes()
    rebuilt = (canonical_json(build_analysis(RUN_RELATIVE)) + "\n").encode()
    assert rebuilt == stored
    assert hashlib.sha256(rebuilt).hexdigest() == ANALYSIS_SHA

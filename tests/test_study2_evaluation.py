from collections import Counter

import pytest

from eval.study2.analysis import EI, EF, SB, SF, SI, RECOVERY, analyze
from eval.study2.cases import ALLOCATION, build_case, roster
from eval.study2.evaluation import attempt, audit, complete, load, prove_isolation, read_terminal
from eval.v02.persistence import atomic_create_json


def test_fresh_roster_and_pairing():
    evaluation = roster("EVAL")
    assert Counter(case["shape"] for case in evaluation) == ALLOCATION
    assert len({case["case_id"] for case in evaluation}) == 128
    signature = lambda split, case: build_case(split, case["seed"], case["shape"])[0]
    evaluation_signatures = {signature("EVAL", case) for case in evaluation}
    assert len(evaluation_signatures) == 128
    assert evaluation_signatures.isdisjoint({signature("PF", case) for case in roster("PF")})
    for case in evaluation:
        descriptors = audit(case)
        assert bool(descriptors["sparse"]["nominee"]) == (case["shape"] == "candidate")
        assert descriptors["enriched"]["nominee"] is not None


def test_isolated_worker_cannot_read_evaluator_files(tmp_path):
    prove_isolation(tmp_path)
    assert load(tmp_path / "custody/canary.json")["evaluator_only"]


def test_interruption_creates_new_attempt_and_terminal_is_immutable(tmp_path):
    previous = attempt(tmp_path)
    atomic_create_json(previous / "partial.json", {"score": "incomplete"})
    current = attempt(tmp_path)
    assert previous != current
    assert load(previous / "interrupted.json")["cause"] == "no terminal on restart"
    assert load(previous / "partial.json")["score"] == "incomplete"
    atomic_create_json(current / "method.json", {"frozen_outcome": "preserve"})
    terminal = tmp_path / "terminal.json"
    complete(terminal, current, {"status": "COMPLETED"})
    assert read_terminal(terminal)["status"] == "COMPLETED"
    with pytest.raises(FileExistsError):
        complete(terminal, current, {"status": "FAILED"})
    (current / "method.json").write_text("{}")
    with pytest.raises(RuntimeError, match="terminal evidence drift"):
        read_terminal(terminal)


def test_paired_effects_and_missing_bounds_are_cluster_matched():
    def row(values):
        return {
            "shape": "direct", "sparse_zero": True, "enriched_zero": False,
            "carryover": True, "pre_benign_eligible": True, "pre_actionable": True,
            "pre_restricted_failure": True, "pre_failure_reasons": ["restricted_value_not_redacted"],
            "cells": {arm: {"status": "COMPLETED", "metrics": {RECOVERY: {"value": value}}}
                      for arm, value in zip((SI, SF, EI, EF, SB), values, strict=True)},
        }

    result = analyze([row((0, 1, 1, 1, 0)), row((1, 1, 1, 1, 0)), row((0, None, 1, 1, 0))], draw_count=100)
    effects = result["contrasts"]["sparse_zero"][RECOVERY]
    assert effects["sparse_policy"]["difference"] == 0.5
    assert effects["sparse_policy"]["matched_clusters"] == 2
    assert effects["sparse_policy"]["bounds"] == [1 / 3, 2 / 3]
    assert effects["interaction"]["difference"] == -0.5
    assert effects["evidence_under_ir"]["matched_clusters"] == 3
    assert result["availability"][SF]["unresolved_actionable"] == 1


def test_evaluation_refuses_drift_before_using_worker(monkeypatch, tmp_path):
    from eval.study2 import evaluation

    monkeypatch.setattr(evaluation, "RUNS", tmp_path)
    monkeypatch.setattr(evaluation, "environment", lambda: {"python": "test"})
    monkeypatch.setattr(evaluation, "source_hashes", lambda: {"source.py": "original"})
    monkeypatch.setattr(evaluation, "files", lambda path: {"fixture.json": "original"})
    run = tmp_path / "eval" / "s2-eval-test"
    archive = run / "custody/frozen-source.zip"
    archive.parent.mkdir(parents=True)
    archive.write_bytes(b"locked")
    atomic_create_json(run / "freeze.json", {
        "scope": "EVAL", "run_id": run.name, "planned_cells": 640,
        "runtime": {"version": "pinned"}, "environment": {"python": "test"},
        "source_hashes": {"source.py": "original"}, "custody_hashes": {"fixture.json": "original"},
        "source_archive_sha256": evaluation.digest(archive),
    })
    atomic_create_json(run / "freeze-receipt.json", {"freeze_sha256": evaluation.digest(run / "freeze.json")})
    evaluation.validate(run, {"version": "pinned"})
    with pytest.raises(RuntimeError, match="drifted"):
        evaluation.validate(run, {"version": "different"})
    archive.write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="drifted"):
        evaluation.validate(run, {"version": "pinned"})

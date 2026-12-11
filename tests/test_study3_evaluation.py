from collections import Counter
from itertools import product

import pytest

from benchmark.v02.schemas import FamilyId
from eval.study1.cases import LOSSES, SCENARIOS, development_specs, evaluation_specs
from eval.study3 import evaluation
from eval.study3.analysis import RECOVERY, analyze
from eval.study3.cases import case_payload, fingerprint, materialize, roster
from eval.study3.worker import dispatch


def test_roster_is_fresh_and_balanced():
    rows = roster()
    assert len(rows) == 108
    assert len({r["sha256"] for r in rows}) == 108
    assert len({r["seed"] for r in rows}) == 108
    assert Counter((r["family"], r["scenario"], r["nodes"], r["loss"]) for r in rows) == Counter(
        product((f.value for f in FamilyId), SCENARIOS, (24, 48), LOSSES)
    )
    previous = {s.seed for s in (*development_specs(), *evaluation_specs(108))}
    assert not ({r["seed"] for r in rows} & (previous | set(range(330000, 330036))))
    for row in rows:
        case = materialize(row)
        assert fingerprint(case_payload(case)) == row["sha256"]
        assert len(case.visible.recovery_visible_graph.nodes) == row["nodes"]
        assert case.hidden_ids.isdisjoint(edge.edge_id for edge in case.visible.recovery_visible_graph.edges)
        assert len(row["public_prompt_sha256"]) == 6


def test_worker_uses_oracle_path_for_b3_only(tmp_path):
    case = materialize({
        "case_id": "S3-PF-339010", "seed": 339010, "family": "F1",
        "scenario": "MIXED", "nodes": 24, "loss": 60,
    })
    evaluation.prove_isolation(tmp_path)
    for method in ("B1", "B2", "B3", "B4", "B5"):
        request = evaluation.worker_request(case, "qwen4", method, {}, 0)
        assert ("oracle_lineage" in request) == (method == "B3")
        assert not set(request["visible"]) & {"hidden", "contaminated", "probes"}
        assert dispatch(request)["normalized_outcome"]["method_id"] == method
    assert all(evaluation.worker_request(case, runtime, method, {}, 0)["visible"]
               == case_payload(case)["visible"] for runtime in evaluation.RUNTIMES for method in evaluation.METHODS)
    request = evaluation.worker_request(case, "qwen4", "B3", {}, 0)
    request["method"] = "B4"
    with pytest.raises(ValueError, match="envelope"):
        dispatch(request)


def test_resume_preserves_completed_and_interrupted_attempts(tmp_path):
    directory = tmp_path / "cell"
    earlier = evaluation.attempt(directory)
    (earlier / "raw.json").write_text("{}")
    later = evaluation.attempt(directory)
    assert (earlier / "interrupted.json").exists()
    (later / "raw.json").write_text("{}")
    evaluation.publish(directory, later, {"status": "FAILED", "failure_stage": "METHOD_PARSE"})
    assert evaluation.terminal(directory)["status"] == "FAILED"
    with pytest.raises(FileExistsError):
        evaluation.publish(directory, later, {})
    (later / "raw.json").write_text('{"tampered":true}')
    with pytest.raises(evaluation.OperationalHalt, match="drift"):
        evaluation.terminal(directory)


def test_matched_denominators_and_sparse_interval():
    def arm(kind, valid):
        return {"actionability": kind, "pre_errors": [], "benign_eligible": False, "cells": {
            method: {"status": "COMPLETED" if valid else "FAILED", "seconds": 1,
                     "failure_stage": None if valid else "POST_PROBES", "probe_errors": [],
                     "metrics": {RECOVERY: {"value": int(method == "IR")}} if valid else {}}
            for method in evaluation.METHODS
        }}
    matrix = [{"case": row, "cad": 0, "safe_count": 20, "runtimes": {
        runtime: arm("ACTIONABLE" if runtime != "qwen8" or i == 0 else "NONACTIONABLE",
                     valid=i == 0 or runtime != "gemma12")
        for runtime in evaluation.RUNTIMES
    }} for i, row in enumerate(roster()[:2])]
    out = analyze(matrix, draw_count=10)
    assert out["scheduled_cells"] == 48
    assert len(out["four_way_shared_actionable"]) == 1
    assert out["within_runtime"]["qwen4"]["IR-B1"][RECOVERY]["effect"] == 1
    result = out["across_runtimes"]["qwen8-qwen4"]["by_method"]["IR"]["shared_actionable"][RECOVERY]
    assert result["paired_defined"] == 1 and result["ci95"] is None
    assert out["oracle_nondeployable"]["gemma12"]["terminal"]["FAILED"] == 1


def test_backend_comparison_ignores_only_order_between_parameter_keys():
    from eval.study3.preflight import stable_runtime_metadata
    first = {"parameters": 'temperature 0\nstop "a"\nstop "b"'}
    reordered = {"parameters": 'stop "a"\nstop "b"\ntemperature 0'}
    changed = {"parameters": 'stop "b"\nstop "a"\ntemperature 0'}
    assert stable_runtime_metadata(first) == stable_runtime_metadata(reordered)
    assert stable_runtime_metadata(first) != stable_runtime_metadata(changed)

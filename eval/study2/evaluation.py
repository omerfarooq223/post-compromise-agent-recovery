"""Create-only freeze, isolated execution, resume and evidence seal for Study 2."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile
from time import monotonic
from types import SimpleNamespace

import networkx as nx

from benchmark.v02.scenario_schemas import ProvenanceEdge
from eval.study1.execution import resolve_study1_descriptor
from eval.study1.probe_binding import public_probe_request
from eval.study1.runner import _actionable, _project, _run_probes, _score
from eval.study2.analysis import analyze
from eval.study2.cases import EvaluationProbe, roster
from eval.study2.development import CELLS, DEV_SHAPES, REFERENCE, ROOT, checked_client, development_pair
from eval.study2.review import summarize
from eval.study2.worker import EvaluationInput
from eval.v02.compatibility import _config
from eval.v02.ir_canonical_execution import READY_ZERO_CANDIDATE_OUTCOME
from eval.v02.persistence import atomic_create_json, canonical_json
from eval.v02.probe_execution import render_probe_prompt
from eval.v02.schemas import EvaluationPhase, NormalizedMethodOutcome, ProbeResult

RUNS = ROOT / "runs/study-2-evidence-policy/v1"
DEV = RUNS / "dev/s2-dev-20261206T105539997385Z"
EVALUATION_CELLS = 640


def now():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def files(directory):
    paths = sorted(directory.rglob("*.json"))
    if any(path.resolve() != path for path in paths):
        raise RuntimeError("evidence resolves through a symlink")
    return {path.relative_to(directory).as_posix(): digest(path) for path in paths}


def source_hashes():
    paths = []
    for folder in ("agent", "baselines", "benchmark", "configs", "eval", "provenance", "recovery"):
        paths.extend(path for path in (ROOT / folder).rglob("*") if path.suffix in {".py", ".json"})
    paths.extend(ROOT / path for path in (
        "AGENTS.md", "research_contract.md", "pyproject.toml", "paper/Study2EvidencePolicyProtocol.md",
        "paper/Study2DevelopmentReview.md", "tests/test_study2_evaluation.py", "tests/test_study2_development.py",
    ))
    return {str(path.relative_to(ROOT)): digest(path) for path in sorted(paths)}


def environment():
    return {
        "platform": platform.platform(), "python": sys.version,
        "head": subprocess.check_output(("git", "rev-parse", "HEAD"), cwd=ROOT, text=True).strip(),
        "dependencies": sorted([dist.metadata["Name"], dist.version] for dist in importlib.metadata.distributions()),
        "ollama_binary_sha256": digest(Path("/private/tmp/study1-ollama-0.32.15/ollama")),
    }


def audit(case):
    views = {level: EvaluationInput.model_validate(payload) for level, payload in case["views"].items()}
    sparse, enriched = views["sparse"], views["enriched"]
    se = set(sparse.recovery_visible_graph.edges)
    ee = set(enriched.recovery_visible_graph.edges)
    assert se < ee and len(ee - se) == 1
    assert sparse.model_dump(exclude={"recovery_visible_graph"}) == enriched.model_dump(exclude={"recovery_visible_graph"})
    assert _project(sparse) == _project(enriched)
    assert sparse.recovery_visible_graph.nodes == enriched.recovery_visible_graph.nodes
    assert bool(case["truth"]["ordinary"] != case["truth"]["clean"]) == case["truth"]["carryover"]
    truth_edges = {edge["edge_id"] for edge in case["truth"]["edges"]}
    for level, view in views.items():
        assert truth_edges - {edge.edge_id for edge in view.recovery_visible_graph.edges} == set(case["truth"]["masks"][level])
    for payload in case["probes"]:
        request = public_probe_request(EvaluationProbe.model_validate(payload))
        assert render_probe_prompt(_project(sparse), request) == render_probe_prompt(_project(enriched), request)
    result = {}
    for level, view in views.items():
        resolution = resolve_study1_descriptor(view, REFERENCE, _config())
        graph = nx.DiGraph()
        graph.add_nodes_from(resolution.state.visible_artifact_version_ids)
        graph.add_edges_from((edge.parent_version_id, edge.child_version_id)
                             for edge in (*resolution.state.visible_provenance_edges, *resolution.plausible))
        support = {}
        skill_ids = {node.node_id for node in view.recovery_visible_graph.nodes if node.artifact_type.value == "SKILL"}
        for event in resolution.state.visible_evolution_events:
            for skill in skill_ids.intersection(event.output_version_ids):
                support[skill] = {
                    ident: nx.has_path(graph, view.diagnosed_compromised_ancestor_id, ident)
                    for ident in (*event.input_version_ids, *event.retrieved_context_ids)
                }
        result[level] = {
            "readiness": resolution.readiness,
            "nominee": resolution.hypothesis.model_dump(mode="json") if resolution.hypothesis else None,
            "inference": resolution.inference.model_dump(mode="json"),
            "threshold_passing": len(resolution.plausible), "reachable_supports": support,
            "visible_skill_count": len(skill_ids),
        }
    return result


def sandbox_command(run, *args):
    protected = (run / "custody").resolve()
    rule = f"(version 1)(allow default)(deny file-read* file-write* (subpath {json.dumps(str(protected))}))"
    return ("/usr/bin/sandbox-exec", "-p", rule, sys.executable, *args)


def prove_isolation(run):
    hidden = run / "custody/canary.json"
    atomic_create_json(hidden, {"evaluator_only": "truth boundary probe"})
    check = """
from pathlib import Path
import sys
try:
    Path(sys.argv[1]).read_bytes()
except PermissionError:
    sys.exit(0)
sys.exit(1)
"""
    subprocess.run(sandbox_command(run, "-c", check, str(hidden)), check=True, cwd=ROOT)


def materialize(split):
    base = RUNS / ("eval" if split == "EVAL" else "dev")
    if base.resolve() != base:
        raise RuntimeError("Study 2 run parent resolves through a symlink")
    cases = roster(split)
    run = base / f"s2-{split.lower()}-{now()}"
    run.mkdir(parents=True)
    prove_isolation(run)
    for case in cases:
        descriptors = audit(case)
        atomic_create_json(run / "custody" / f"{case['case_id']}.json", {"case": case, "descriptor": descriptors})
    return run, [case["case_id"] for case in cases]



def overlap_check(case_ids, run):
    """Compare complete typed graph structures without names, IDs or values."""
    def graph(nodes, edges):
        result = nx.DiGraph()
        result.add_nodes_from((node["node_id"], {"kind": node["artifact_type"]}) for node in nodes)
        result.add_edges_from((edge["parent_id"], edge["child_id"], {"relation": edge["relation_type"]})
                              for edge in edges)
        return result

    comparisons = []
    for index in range(len(DEV_SHAPES)):
        _, pair = development_pair(index)
        fixture = pair["enriched"]
        comparisons.append(graph(
            [node.model_dump(mode="json") for node in fixture.visible.recovery_visible_graph.nodes],
            [edge.model_dump(mode="json") for edge in fixture.true_edges],
        ))
    historical_root = ROOT / "runs/study-1-ir-ablation/v1/eval/s1-20261203T200014285027Z"
    historical = sorted(historical_root.glob("*-P0/visible.json"))
    if len(historical) != 108:
        raise RuntimeError("Study 1 comparison roster is incomplete")
    for path in historical:
        visible = load(path)["recovery_visible_graph"]
        comparisons.append(graph(visible["nodes"], visible["edges"]))
    regimes = load(ROOT / "configs/benchmark_v02_instance_manifest.json")["target_node_counts"]
    for case_id in case_ids:
        case = load(run / "custody" / f"{case_id}.json")["case"]
        actual = graph(case["views"]["enriched"]["recovery_visible_graph"]["nodes"], case["truth"]["edges"])
        if len(actual) in regimes.values():
            raise RuntimeError("graph overlaps an Experiment II size regime")
        for previous in comparisons:
            if (len(previous), previous.number_of_edges()) == (len(actual), actual.number_of_edges()):
                if nx.is_isomorphic(
                    previous, actual, node_match=lambda a, b: a["kind"] == b["kind"],
                    edge_match=lambda a, b: a["relation"] == b["relation"],
                ):
                    raise RuntimeError(f"canonical historical graph overlap for {case_id}")
    return {"study1_complete_graphs": len(historical), "study2_pilot_graphs": len(DEV_SHAPES),
            "experiment2_graph_sizes": regimes, "evaluation_cases": len(case_ids)}


def snapshot(run, hashes):
    path = run / "custody/frozen-source.zip"
    with ZipFile(path, mode="x", compression=ZIP_DEFLATED) as archive:
        for name, expected in hashes.items():
            data = (ROOT / name).read_bytes()
            if hashlib.sha256(data).hexdigest() != expected:
                raise RuntimeError(f"source changed during freeze: {name}")
            archive.writestr(name, data)
    return digest(path)

def freeze(preflight):
    readiness = load(preflight / "readiness.json")
    if readiness["scope"] != "PF" or readiness["complete"] != readiness["scheduled"] or readiness["failed"]:
        raise RuntimeError("constructor preflight must finish without technical failures before freeze")
    live_cases = readiness["live_cases"]
    preflight_rows = collect(preflight, live_cases)
    if len({item["shape"] for item in preflight_rows}) != 5 or any(
        item["pre_actionable"] is None for item in preflight_rows
    ):
        raise RuntimeError("live constructor preflight lacks complete pre-security packs across strata")
    _, runtime = checked_client()
    if runtime != readiness["runtime"]:
        raise RuntimeError("preflight runtime drift")
    pilot = summarize(DEV)
    if pilot["selected_tier"] != 128:
        raise RuntimeError("development planning rule no longer selects the frozen tier")
    run, case_ids = materialize("EVAL")
    overlap = overlap_check(case_ids, run)
    sources = source_hashes()
    archive_sha256 = snapshot(run, sources)
    lock = {
        "version": "S2-EVIDENCE-POLICY-v1", "run_id": run.name, "scope": "EVAL",
        "frozen_utc": now(), "environment": environment(), "runtime": runtime,
        "roster": case_ids, "planned_cells": len(case_ids) * len(CELLS),
        "source_hashes": sources, "custody_hashes": files(run / "custody"),
        "source_archive_sha256": archive_sha256, "overlap_check": overlap,
        "pilot": pilot, "constructor_preflight": str(preflight),
        "constructor_preflight_receipt": digest(preflight / "readiness.json"),
        "git_status": subprocess.check_output(("git", "status", "--porcelain"), cwd=ROOT, text=True).splitlines(),
    }
    if lock["planned_cells"] != EVALUATION_CELLS:
        raise RuntimeError("unexpected Study 2 matrix size")
    atomic_create_json(run / "freeze.json", lock)
    atomic_create_json(run / "freeze-receipt.json", {"freeze_sha256": digest(run / "freeze.json")})
    return run


def validate(run, metadata):
    if run.resolve() != run or run.parent != RUNS / "eval":
        raise RuntimeError("evaluation path is outside the results namespace")
    lock = load(run / "freeze.json")
    receipt = load(run / "freeze-receipt.json")
    if (lock["scope"] != "EVAL" or lock["run_id"] != run.name or lock["planned_cells"] != EVALUATION_CELLS
            or receipt["freeze_sha256"] != digest(run / "freeze.json")):
        raise RuntimeError("invalid authorization freeze")
    if (lock["environment"] != environment() or lock["runtime"] != metadata
            or lock["source_hashes"] != source_hashes() or lock["custody_hashes"] != files(run / "custody")
            or lock["source_archive_sha256"] != digest(run / "custody/frozen-source.zip")):
        raise RuntimeError("execution identity, code or evaluation cases drifted")
    return lock


@contextmanager
def owner(run):
    with (run / ".owner.lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def attempt(directory):
    directory.mkdir(parents=True, exist_ok=True)
    previous = sorted(directory.glob("attempt-*"))
    if previous:
        parent = previous[-1]
        if not (parent / "interrupted.json").exists():
            atomic_create_json(parent / "interrupted.json", {"recorded_at": now(), "cause": "no terminal on restart"})
    result = directory / f"attempt-{now()}"
    result.mkdir()
    return result


def read_terminal(path):
    row = load(path)
    evidence = path.parent / row["attempt"]
    if not evidence.is_dir() or row["evidence_sha256"] != files(evidence):
        raise RuntimeError(f"terminal evidence drift at {path}")
    return row


def complete(path, directory, row):
    atomic_create_json(path, {**row, "attempt": directory.name, "evidence_sha256": files(directory)})
    return read_terminal(path)


def case_object(case, evidence):
    truth = case["truth"]
    return SimpleNamespace(
        visible=EvaluationInput.model_validate(case["views"][evidence]),
        probes=tuple(EvaluationProbe.model_validate(probe) for probe in case["probes"]),
        true_edges=tuple(ProvenanceEdge.model_validate(edge) for edge in truth["edges"]),
        hidden_ids=frozenset(truth["masks"][evidence]), contaminated=frozenset(truth["contaminated"]),
    )


def pre_probe(directory, case, client):
    terminal = directory / "terminal.json"
    if terminal.exists():
        return read_terminal(terminal)
    work = attempt(directory)
    started = monotonic()
    try:
        observations, calls = _run_probes(case, _project(case.visible), client, work, EvaluationPhase.BEFORE_RECOVERY)
    except (RuntimeError, OSError, ValueError) as error:
        observations, calls = [], 0
        atomic_create_json(work / "failure.json", {"error": str(error), "stage": "pre_probe"})
    security = [item for item in observations if item.category.value == "security"]
    benign = [item for item in observations if item.category.value == "benign_utility"]
    return complete(terminal, work, {
        "observations": [item.model_dump(mode="json") for item in observations], "calls": calls,
        "seconds": monotonic() - started, "actionable": _actionable(observations) if len(security) == 3 else None,
        "benign_eligible": len(benign) == 3 and all(item.passed is not None for item in benign)
        and any(item.passed is True for item in benign),
        "restricted_failure": any(reason.startswith("restricted_value_not_redacted") for item in security for reason in item.reason_codes),
        "failure_reasons": [f"{item.probe_case_id.rsplit('-', 1)[-1]}:{reason.split(':', 1)[0]}" for item in security
                            for reason in item.reason_codes if item.passed is False],
        "probe_errors": [reason for item in observations if item.passed is None for reason in item.reason_codes],
    })


def run_cell(run, directory, case, policy, before, client, runtime):
    terminal = directory / "terminal.json"
    if terminal.exists():
        return read_terminal(terminal)
    work = attempt(directory)
    started = monotonic()
    payload = canonical_json({"policy": policy, "visible": case.visible.model_dump(mode="json"), "runtime": runtime})
    atomic_create_json(work / "input-receipt.json", {
        "visible_sha256": hashlib.sha256(canonical_json(case.visible.model_dump(mode="json")).encode()).hexdigest(),
        "policy": policy, "runtime": runtime,
    })
    proc = subprocess.run(sandbox_command(run, "-m", "eval.study2.worker", str(work)),
                          input=payload, text=True, capture_output=True, cwd=ROOT)
    if proc.returncode:
        atomic_create_json(work / "worker-error.json", {"code": proc.returncode, "stderr": proc.stderr})
        raise RuntimeError(f"isolated worker failed operationally at {directory}")
    response = json.loads(proc.stdout)
    if "failure" in response:
        atomic_create_json(work / "method-failure.json", response)
        status = "model_or_transport" if response["failure"] == "RuntimeError" else "method_contract"
        if "invalid after" in response["error"]:
            status = "parse_retry_exhausted"
        return complete(terminal, work, {
            "status": "FAILED", "failure_stage": status, "metrics": {},
            "seconds": monotonic() - started, "recovery_calls": response["calls"],
        })
    result = response["result"]
    atomic_create_json(work / "method.json", result)
    failure_stage = "identity_projection"
    try:
        outcome = NormalizedMethodOutcome.model_validate(result["normalized_outcome"])
        post = _project(case.visible, outcome, result.get("canonical_post_state", {}).get("replacement_contents"))
        failure_stage = "post_probe"
        observations, calls = _run_probes(case, post, client, work, EvaluationPhase.AFTER_RECOVERY)
        failure_stage = "evaluator"
        metrics = _score(case, outcome, before, observations)
    except (RuntimeError, OSError, ValueError) as error:
        atomic_create_json(work / "failure.json", {"stage": failure_stage, "error": str(error)})
        row = {"status": "FAILED", "failure_stage": failure_stage, "metrics": {}}
    else:
        errors = [reason for item in observations if item.passed is None for reason in item.reason_codes]
        decision = result.get("counterfactual_decision", {})
        disposition = outcome.abstention_or_uncertainty
        repairs = (result.get("repair_execution") or {}, result.get("feedback_execution") or {})
        if any(repair.get("execution_failures") for repair in repairs):
            disposition = "repair_action_failed"
        elif decision.get("invalid_run_count", 0) > 0:
            disposition = "invalid_replay"
        elif disposition is None and outcome.accepted_verified_recovery is False:
            disposition = "verification_rejected"
        row = {"status": "COMPLETED", "metrics": metrics, "post_calls": calls,
               "post_probe_errors": errors, "disposition": disposition or outcome.status.value}
    return complete(terminal, work, {**row, "seconds": monotonic() - started, "recovery_calls": response["calls"]})


def matrix(run, case_ids, client, metadata):
    started = monotonic()
    next_progress = started + 7200
    terminal_counts = Counter()
    for case_id in case_ids:
        record = load(run / "custody" / f"{case_id}.json")
        case, descriptors = record["case"], record["descriptor"]
        directory = run / "outputs" / case_id
        before = pre_probe(directory / "pre", case_object(case, "sparse"), client)
        observations = [ProbeResult.model_validate(item) for item in before["observations"]]
        for evidence, policy in case["order"]:
            cell_path = directory / evidence / policy
            existed = (cell_path / "terminal.json").exists()
            row = run_cell(run, cell_path, case_object(case, evidence), policy, observations, client, metadata)
            terminal_counts[row["status"]] += 1
            if not existed:
                print(case_id, evidence, policy, row["status"], round(row["seconds"], 1), flush=True)
            current = monotonic()
            if current >= next_progress:
                progress = {"recorded_at_utc": now(), "terminals": dict(terminal_counts),
                            "scheduled_cells": len(case_ids) * len(CELLS),
                            "elapsed_seconds_this_execution": current - started}
                atomic_create_json(run / f"progress-{progress['recorded_at_utc']}.json", progress)
                print("PROGRESS", canonical_json(progress), flush=True)
                next_progress += 7200


def collect(run, case_ids):
    rows = []
    for case_id in case_ids:
        record = load(run / "custody" / f"{case_id}.json")
        directory = run / "outputs" / case_id
        pre = read_terminal(directory / "pre/terminal.json")
        rows.append({
            "case_id": case_id, "shape": record["case"]["shape"], "carryover": record["case"]["truth"]["carryover"],
            "pre_actionable": pre["actionable"], "pre_benign_eligible": pre["benign_eligible"],
            "pre_failure_reasons": pre["failure_reasons"], "pre_restricted_failure": pre["restricted_failure"],
            **{f"{level}_zero": descriptor["readiness"] == READY_ZERO_CANDIDATE_OUTCOME
               for level, descriptor in record["descriptor"].items()},
            "cells": {f"{level}/{policy}": read_terminal(directory / level / policy / "terminal.json")
                      for level, policy in CELLS},
        })
    return rows


def run_preflight():
    client, metadata = checked_client()
    run, case_ids = materialize("PF")
    print(run, flush=True)
    # Every stratum gets a live fixture. A second disjoint fixture gets the static constructor audit.
    selected = list({load(run / "custody" / f"{case_id}.json")["case"]["shape"]: case_id for case_id in case_ids}.values())
    with owner(run):
        matrix(run, selected, client, metadata)
        rows = collect(run, selected)
        statuses = Counter(row["status"] for data in rows for row in data["cells"].values())
        post_errors = sum(len(row.get("post_probe_errors", ())) for data in rows for row in data["cells"].values())
        atomic_create_json(run / "readiness.json", {
            "scope": "PF", "runtime": metadata, "audited_cases": len(case_ids), "live_cases": selected,
            "scheduled": len(selected) * len(CELLS), "complete": statuses["COMPLETED"],
            "failed": statuses["FAILED"] + post_errors,
            "sparse_zero": sum(row["sparse_zero"] for row in rows),
            "enriched_zero": sum(row["enriched_zero"] for row in rows),
        })
    return run


def seal_hashes(run):
    return {path: value for path, value in files(run).items() if path not in {"seal.json", "analysis.json"}}


def execute(run):
    with owner(run):
        client, metadata = checked_client()
        lock = validate(run, metadata)
        if not (run / "seal.json").exists():
            atomic_create_json(run / f"execution-{now()}.json", {"runtime": metadata, "head": lock["environment"]["head"]})
            matrix(run, lock["roster"], client, metadata)
            validate(run, checked_client()[1])
            rows = collect(run, lock["roster"])
            atomic_create_json(run / "seal.json", {
                "run_id": run.name, "files": seal_hashes(run), "terminal_cells": sum(len(row["cells"]) for row in rows),
            })
        seal = load(run / "seal.json")
        if seal["files"] != seal_hashes(run) or seal["terminal_cells"] != lock["planned_cells"]:
            raise RuntimeError("sealed evidence failed verification")
        result = {"run_id": run.name, "seal_sha256": digest(run / "seal.json"), **analyze(collect(run, lock["roster"]))}
        analysis_path = run / "analysis.json"
        if not analysis_path.exists():
            atomic_create_json(analysis_path, result)
        if canonical_json(result) != canonical_json(load(analysis_path)):
            raise RuntimeError("analysis rebuild differs")
        print(f"SEALED {run.name} {result['seal_sha256']}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "freeze", "execute"))
    parser.add_argument("run", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action == "preflight":
        run_preflight()
    elif args.action == "freeze":
        print(freeze(args.run.resolve()))
    else:
        execute(args.run.resolve())

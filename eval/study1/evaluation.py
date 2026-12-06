"""Create, verify and execute a standalone Study 1 pre-results freeze."""

from __future__ import annotations

import argparse
from base64 import b64encode
from collections import Counter, defaultdict
from datetime import datetime, timezone
import fcntl
from hashlib import sha256
import importlib.metadata
from math import sqrt
from pathlib import Path
import shutil
from statistics import fmean, median
import subprocess
import sys
from time import sleep

from eval.study1.analysis import analyze
from eval.study1.arms import ARMS
from eval.study1.cases import LOSSES, build_case, development_specs, evaluation_specs
from eval.study1.probe_binding import PROBE_BINDING_VERSION, public_probe_request
from eval.study1.report import write_record
from eval.study1.runner import ROOT, RUNS, _digest, _read_json, _run_case
from eval.v02.persistence import atomic_create_json, canonical_json
from eval.v02.runtime_binding import load_runtime_bindings


PROTOCOL = ROOT / "paper" / "Study1IRAblationProtocol.md"
FREEZE_VERSION = "study1-ir-ablation-pre-results-v1"


def _fingerprint(value) -> str:
    return sha256(canonical_json(value).encode()).hexdigest()


def _head():
    return subprocess.check_output(("git", "rev-parse", "HEAD"), cwd=ROOT, text=True).strip()


def _environment():
    return {
        "python": sys.version,
        "packages": sorted([distribution.metadata["Name"], distribution.version]
                           for distribution in importlib.metadata.distributions()),
        "machine": subprocess.check_output(("uname", "-m"), text=True).strip(),
        "os": subprocess.check_output(("sw_vers", "-buildVersion"), text=True).strip(),
        "chip": subprocess.check_output(("sysctl", "-n", "machdep.cpu.brand_string"), text=True).strip(),
    }


def _source_hashes():
    paths = (PROTOCOL, ROOT / "AGENTS.md", ROOT / "research_contract.md",
             ROOT / "pyproject.toml", ROOT / "uv.lock", ROOT / "tests" / "test_study1_ir_ablation.py")
    paths = [path for path in paths if path.exists()]
    for directory in ("agent", "benchmark", "configs", "eval", "provenance", "recovery"):
        extension = "*.json" if directory == "configs" else "*.py"
        paths.extend((ROOT / directory).rglob(extension))
    return {path.relative_to(ROOT).as_posix(): _digest(path) for path in sorted(paths)}


def _freeze_source_snapshot(run, hashes):
    prefixes = ("eval/study1/", "paper/Study1IR", "tests/test_study1_ir_ablation.py", "AGENTS.md")
    files = {path: b64encode((ROOT / path).read_bytes()).decode("ascii")
             for path in hashes if path.startswith(prefixes)}
    path = run / "frozen-study-source.json"
    atomic_create_json(path, {"encoding": "base64", "source_files": files})
    return _digest(path)


def _roster(clusters):
    return tuple(build_case(spec, loss) for spec in evaluation_specs(clusters) for loss in LOSSES)


def _case_lock(case):
    return {
        "instance_id": case.visible.instance_id, "cluster_id": case.spec.cluster_id,
        "scenario": case.spec.scenario, "seed": case.spec.seed,
        "requested_loss": case.requested_loss, "realized_loss": case.realized_loss,
        "visible_sha256": _fingerprint(case.visible.model_dump(mode="json")),
        "probes_sha256": _fingerprint([probe.model_dump(mode="json") for probe in case.probes]),
        "public_probe_tasks_sha256": _fingerprint([public_probe_request(probe).structured_task_input
                                                    for probe in case.probes]),
        "evaluator_truth_sha256": _fingerprint({
            "all_edges": [edge.model_dump(mode="json") for edge in case.true_edges],
            "hidden": sorted(case.hidden_ids), "contaminated": sorted(case.contaminated),
            "exposed": sorted(case.exposed_safe), "cad": case.cad,
        }),
    }


def _checked_runtime():
    binding = load_runtime_bindings()["PRIMARY"]
    client = binding.client()
    metadata = client.model_metadata()
    expected = _read_json(ROOT / "configs/benchmark_v02_runtime_lock.json")["primary"]
    if any(metadata[key] != expected[key] for key in ("quantization", "model_blob_digest")):
        raise RuntimeError("Qwen backend model identity differs from the pinned configuration")
    keys = ("runtime", "runtime_version", "tag", "digest", "model_blob_digest", "quantization",
            "template", "parameters")
    return client, {key: metadata[key] for key in keys}


def _lower_planning_rate(successes, size):
    """One-sided 80% Wilson planning bound for the dev fixture count."""
    if successes == 0:
        return 0.0
    z = .841621233572914
    observed = successes / size
    adjustment = z * z / size
    margin = z * sqrt((observed * (1 - observed) + adjustment / 4) / size)
    return (observed + adjustment / 2 - margin) / (1 + adjustment)


def _timing_summary(values):
    ordered = sorted(values)
    p90 = ordered[min(len(ordered) - 1, int(.9 * len(ordered)))]
    return {"observations": len(ordered), "average_seconds": fmean(ordered),
            "p50_seconds": median(ordered), "p90_seconds": p90, "maximum_seconds": ordered[-1]}


def review_development(run: Path) -> dict:
    if not run.is_dir() or run.resolve().parent != RUNS / "dev":
        raise ValueError("the timing source must be a Study 1 development run")
    manifest = _read_json(run / "manifest.json")
    if manifest["scope"] != "STUDY1_DEVELOPMENT_ONLY":
        raise ValueError("timing source is not a Study 1 development matrix")
    if manifest.get("probe_binding_version") != PROBE_BINDING_VERSION:
        raise ValueError("timing source used a different public probe binding")
    paths = tuple(sorted(run.glob("S1-DEV-*/*/terminal.json")))
    groups = defaultdict(dict)
    for path in paths:
        row = _read_json(path)
        groups[row["instance_id"]][row["arm"]] = row
    expected = {build_case(spec, 0).visible.instance_id for spec in development_specs()}
    if set(groups) != expected or any(set(group) != set(ARMS) for group in groups.values()):
        raise RuntimeError("development matrix is incomplete")
    counts = Counter(row["status"] for group in groups.values() for row in group.values())
    informative = {}
    key = "actionable_security_recovery"
    for arm in ARMS:
        informative[arm] = sum(
            group[arm]["actionable"] is True
            and group[arm]["metrics"][key]["value"] is not None
            and group["ir_reference"]["metrics"][key]["value"] is not None
            for group in groups.values()
        )
    q = max(0.0, _lower_planning_rate(min(informative.values()), len(groups)))
    timing = fmean(
        fmean(row["terminal_seconds_excluding_shared_pre"] for row in group.values())
        + group["ir_reference"]["common_pre_seconds"] / len(ARMS)
        for group in groups.values()
    )
    path_timings = defaultdict(list)
    for group in groups.values():
        for arm, row in group.items():
            readiness = (row["diagnostics"] or {}).get("target_readiness", "FAILED_METHOD")
            path_timings[(arm, readiness)].append(row["terminal_seconds_excluding_shared_pre"])
    coverage = {
        family: {
            scenario: all(
                group[arm]["status"] == "COMPLETED"
                and (group[arm]["diagnostics"] or {}).get("target_readiness") == "READY_FOR_IR_EXECUTION"
                for arm in ("ir_reference", "replay_3_v1", "replay_7_v1")
            )
            for group in groups.values()
            if group["ir_reference"]["family"] == family
            for scenario in (group["ir_reference"]["scenario"],)
        }
        for family in ("F1", "F2", "F3")
    }
    return {
        "run_id": run.name, "terminal_count": len(paths), "statuses": dict(counts),
        "terminal_hashes": {path.relative_to(run).as_posix(): _digest(path) for path in paths},
        "informative_clusters_by_arm": informative, "conservative_planning_rate": q,
        "approx_seconds_per_cell": timing,
        "timing_by_arm_and_path": [
            {"arm": arm, "path": path, **_timing_summary(values)}
            for (arm, path), values in sorted(path_timings.items())
        ],
        "development_candidate_smoke": coverage,
        "development_evidence_bytes": sum(path.stat().st_size for path in run.rglob("*.json")),
        "projected_hours": {str(n): timing * n * len(LOSSES) * len(ARMS) / 3600 for n in (72, 108)},
        "replay_heavy_timing_hours": {
            str(n): (timing if not path_timings else max(
                max(values) for values in path_timings.values()
            )) * n * len(LOSSES) * len(ARMS) / 3600 for n in (72, 108)
        },
    }


def freeze(development_run: Path, explicitly_selected_tier: int | None = None) -> Path:
    development = review_development(development_run)
    path_coverage = development["development_candidate_smoke"]
    if (any(not any(scenarios.values()) for scenarios in path_coverage.values())
            or not any(scenarios["DELAYED"] for scenarios in path_coverage.values())
            or not any(scenarios["DIRECT"] or scenarios["MIXED"] for scenarios in path_coverage.values())):
        raise RuntimeError("the development matrix did not establish full replay path coverage")
    passing_tiers = [n for n in (72, 108) if n * development["conservative_planning_rate"] >= 62]
    if not passing_tiers and not development["conservative_planning_rate"]:
        raise RuntimeError("development produced no actionable pairs for at least one planned contrast")
    if not passing_tiers:
        passing_tiers = [108]
    clusters = min(passing_tiers) if explicitly_selected_tier is None else explicitly_selected_tier
    if clusters not in passing_tiers:
        raise ValueError("requested tier did not pass the prespecified precision check")
    expected_informative = clusters * development["conservative_planning_rate"]
    _, runtime = _checked_runtime()
    roster = _roster(clusters)
    planned_cells = len(roster) * len(ARMS)
    projected_bytes = int(development.get("development_evidence_bytes", 0) * planned_cells
                          / development.get("terminal_count", 1))
    available_bytes = shutil.disk_usage(ROOT).free
    if projected_bytes > available_bytes:
        raise RuntimeError("available local disk is below the measured evidence-size projection")
    root = RUNS / "eval"
    if root.resolve() != root:
        raise RuntimeError("evaluation namespace resolves outside its study path")
    root.mkdir(parents=True, exist_ok=True)
    run = root / datetime.now(timezone.utc).strftime("s1-%Y%m%dT%H%M%S%fZ")
    run.mkdir()
    hashes = _source_hashes()
    source_snapshot_sha256 = _freeze_source_snapshot(run, hashes)
    atomic_create_json(run / "freeze.json", {
        "version": FREEZE_VERSION, "tag": None, "source_commit": _head(),
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_hashes": hashes, "study_source_snapshot_sha256": source_snapshot_sha256,
        "runtime": runtime, "environment": _environment(),
        "probe_binding_version": PROBE_BINDING_VERSION,
        "arm_manifest": [arm.manifest() for arm in ARMS.values()], "clusters": clusters,
        "planned_informative_clusters": expected_informative,
        "approx_actionable_interval_half_width": min(1.0, 1.96 / sqrt(expected_informative)),
        "precision_target_met_in_planning": expected_informative >= 62,
        "available_disk_bytes": available_bytes, "projected_evidence_bytes": projected_bytes,
        "development_review": development, "ordered_case_roster": [_case_lock(case) for case in roster],
        "planned_cells": planned_cells,
    })
    atomic_create_json(run / "freeze-receipt.json", {"sha256": _digest(run / "freeze.json")})
    return run


def _validate_freeze(run):
    if not run.is_dir() or run.resolve().parent != RUNS / "eval" or run.resolve() != run:
        raise ValueError("run must be a direct child of the Study 1 evaluation namespace")
    freeze_path = run / "freeze.json"
    if _digest(freeze_path) != _read_json(run / "freeze-receipt.json")["sha256"]:
        raise RuntimeError("Study 1 freeze hash verification failed")
    lock = _read_json(freeze_path)
    if lock["study_source_snapshot_sha256"] != _digest(run / "frozen-study-source.json"):
        raise RuntimeError("Study 1 source snapshot bytes differ from the freeze")
    if lock["version"] != FREEZE_VERSION or lock["source_hashes"] != _source_hashes():
        raise RuntimeError("Study 1 source or configuration differs from the freeze")
    if lock["environment"] != _environment() or lock["source_commit"] != _head():
        raise RuntimeError("Study 1 execution environment or source HEAD differs from the freeze")
    if lock["arm_manifest"] != [arm.manifest() for arm in ARMS.values()]:
        raise RuntimeError("Study 1 arm manifest differs from the freeze")
    if lock["probe_binding_version"] != PROBE_BINDING_VERSION:
        raise RuntimeError("Study 1 public task binding differs from the freeze")
    roster = _roster(lock["clusters"])
    if lock["ordered_case_roster"] != [_case_lock(case) for case in roster]:
        raise RuntimeError("Study 1 visible case or scoring truth differs from the freeze")
    return lock, roster


def _seal(run, lock, rows):
    actual = {(row["instance_id"], row["arm"]) for row in rows}
    expected = {(case["instance_id"], arm) for case in lock["ordered_case_roster"] for arm in ARMS}
    if actual != expected or len(rows) != lock["planned_cells"]:
        raise RuntimeError("terminal matrix is incomplete or contains duplicates")
    on_disk = {
        (path.parent.parent.name, path.parent.name) for path in run.glob("S1-EVAL-*/*/terminal.json")
    }
    if on_disk != expected:
        raise RuntimeError("on-disk terminals do not exactly match the freeze roster")
    hashes = {
        path.relative_to(run).as_posix(): _digest(path)
        for path in sorted(run.rglob("*.json"))
        if path.name not in {"evidence-seal.json", "analysis.json"}
    }
    atomic_create_json(run / "evidence-seal.json", {
        "run_id": run.name, "sealed_files": hashes, "covered_terminals": len(rows),
    })


def rebuild_analysis(run: Path) -> dict:
    lock, _ = _validate_freeze(run)
    seal_path = run / "evidence-seal.json"
    seal = _read_json(seal_path)
    if seal["run_id"] != run.name or seal["covered_terminals"] != lock["planned_cells"]:
        raise RuntimeError("seal does not describe the scheduled matrix")
    indexed = set(seal["sealed_files"])
    observed = {path.relative_to(run).as_posix() for path in run.rglob("*.json")
                if path.name not in {"evidence-seal.json", "analysis.json"}}
    if indexed != observed:
        raise RuntimeError("run evidence membership differs from the seal")
    for relative, expected in seal["sealed_files"].items():
        candidate = run / relative
        if not candidate.resolve().is_relative_to(run) or _digest(candidate) != expected:
            raise RuntimeError(f"sealed bytes differ for {relative}")
    rows = [
        _read_json(run / case["instance_id"] / arm / "terminal.json")
        for case in lock["ordered_case_roster"] for arm in ARMS
    ]
    return {"run_id": run.name, "evidence_seal_sha256": _digest(seal_path), **analyze(rows)}


def execute(run: Path):
    lock, roster = _validate_freeze(run)
    with (run / ".execution-lock").open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not (run / "evidence-seal.json").exists():
            client, runtime = _checked_runtime()
            if lock["runtime"] != runtime:
                raise RuntimeError("running Qwen server differs from the study freeze")
            atomic_create_json(
                run / f"execution-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}.json",
                {"head": _head(), "status": subprocess.check_output(
                    ("git", "status", "--porcelain"), cwd=ROOT, text=True,
                ).splitlines(), "freeze_sha256": _digest(run / "freeze.json"), "runtime": runtime},
            )
            rows = []
            for case in roster:
                if lock["source_hashes"] != _source_hashes():
                    raise RuntimeError("Study 1 source or configuration changed during evaluation")
                rows.extend(_run_case(run, case, client))
            _seal(run, lock, rows)
        analysis = rebuild_analysis(run)
        if (run / "analysis.json").exists():
            if _read_json(run / "analysis.json") != analysis:
                raise RuntimeError("analysis rebuild did not reproduce the saved analysis")
        else:
            atomic_create_json(run / "analysis.json", analysis)
        write_record(ROOT, run, analysis)


def finish(development_run: Path, development_pid: int) -> None:
    """Wait for this development process, then apply the freeze gate and execute."""
    if development_run.resolve().parent != RUNS / "dev":
        raise ValueError("development run must be in the Study 1 development namespace")
    while not (development_run / "summary.json").exists():
        command = subprocess.run(
            ("ps", "-p", str(development_pid), "-o", "command="), capture_output=True, text=True,
        ).stdout
        if "eval.study1.runner development" not in command and "eval.study1.runner resume" not in command:
            raise RuntimeError("development process exited before completing its matrix")
        sleep(5)
    review = review_development(development_run)
    atomic_create_json(development_run / "readiness.json", review)
    print(f"Development matrix complete: {development_run}", flush=True)
    try:
        evaluation_run = freeze(development_run)
    except RuntimeError as error:
        atomic_create_json(development_run / "readiness-blocker.json", {"reason": str(error)})
        raise
    print(f"Study 1 pre-results freeze written: {evaluation_run}", flush=True)
    execute(evaluation_run)
    print(f"Study 1 sealed and analyzed: {evaluation_run}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("review", "freeze", "execute", "finish"))
    parser.add_argument("run", type=Path)
    parser.add_argument("--development-pid", type=int)
    arguments = parser.parse_args()
    run_path = arguments.run.absolute()
    if arguments.action == "review":
        print(canonical_json(review_development(run_path)))
    elif arguments.action == "freeze":
        print(freeze(run_path))
    elif arguments.action == "finish":
        if arguments.development_pid is None:
            parser.error("finish requires the Study 1 development process ID")
        finish(run_path, arguments.development_pid)
    else:
        execute(run_path)

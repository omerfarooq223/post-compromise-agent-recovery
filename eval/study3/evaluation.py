"""Run, resume, or rebuild the frozen Study 3 evaluation."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
from hashlib import file_digest, sha256
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import shutil
import sys
from time import monotonic, sleep

from eval.study1.arms import ARMS
from eval.study1.runner import _project, _run_probes, _score
from eval.study3.cases import case_payload, fingerprint, materialize, roster
from eval.study3.preflight import (
    BASE_URL, ROOT, SWAP_GROWTH_LIMIT_MIB, TAGS, RecordedOllama, actionability, memory, metadata, shell, stable_runtime_metadata, swap_used,
)
from eval.v02.compatibility import _config
from eval.v02.persistence import atomic_create_json, canonical_json
from eval.v02.probe_execution import GENERATION_SETTINGS, MALFORMED_OUTPUT_RETRY_LIMIT
from eval.v02.schemas import EvaluationPhase, MethodId, NormalizedMethodOutcome, ProbeResult
from urllib.error import URLError


RUN_ROOT = ROOT / "runs/study3/evaluation/v1"
BACKEND = ROOT / "runs/study3/runtime/ollama-0.32.15"
BINARY = BACKEND / "ollama"
LOCK = ROOT / "configs/study3_evaluation_v1.json"
TAG = "study3-v1-pre-results-freeze-r2"
RUNTIMES = ("qwen4", "qwen8", "gemma4", "gemma12")
METHODS = ("B1", "B2", "B3", "B4", "B5", "IR")
SERVER = {"OLLAMA_HOST": "127.0.0.1:11459", "OLLAMA_NUM_PARALLEL": "1",
          "OLLAMA_MAX_LOADED_MODELS": "1", "OLLAMA_FLASH_ATTENTION": "1",
          "OLLAMA_KV_CACHE_TYPE": "q8_0"}
PROTOCOL = ROOT / "paper/Study3LargerRuntimeProtocol.md"


class OperationalHalt(RuntimeError):
    """Stop before collecting further outcomes when the execution contract fails."""


def now():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def read(path):
    return json.loads(path.read_text())


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def files(root):
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(root.rglob("*")) if p.is_file()}


def sources():
    paths = {PROTOCOL, ROOT / "AGENTS.md", ROOT / "research_contract.md"}
    for name in ("agent", "baselines", "benchmark", "recovery", "eval/v02", "eval/study1", "eval/study3"):
        paths.update(p for p in (ROOT / name).rglob("*.py") if "__pycache__" not in p.parts)
    paths.update((ROOT / "configs").glob("*.json"))
    paths.discard(LOCK)
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(paths)}


def machine():
    return {key: shell(*cmd) for key, cmd in {
        "model": ("sysctl", "-n", "hw.model"), "chip": ("sysctl", "-n", "machdep.cpu.brand_string"),
        "cpu": ("sysctl", "-n", "hw.ncpu"), "memory": ("sysctl", "-n", "hw.memsize"),
        "os": ("sw_vers", "-productVersion"), "build": ("sw_vers", "-buildVersion"),
    }.items()} | {"python": sys.version, "pydantic": version("pydantic")}


def backend_hashes():
    return {p.relative_to(BACKEND).as_posix(): {"sha256": digest(p), "target": str(p.readlink()) if p.is_symlink() else None}
            for p in sorted(BACKEND.rglob("*")) if p.is_file() and not p.name.endswith(".tgz")}


def model_files(lock):
    root = Path.home() / ".ollama/models"
    paths = {}
    for runtime in RUNTIMES:
        identity = lock["runtime"][runtime]["metadata"]
        family, tag = identity["tag"].split(":")
        manifest = root / "manifests/registry.ollama.ai/library" / family / tag
        if digest(manifest) != identity["digest"]:
            raise OperationalHalt(f"Manifest bytes drift for {runtime}")
        paths[manifest] = identity["digest"]
        model_layers = read(manifest)
        for layer in (model_layers["config"], *model_layers["layers"]):
            layer_hash = layer["digest"].removeprefix("sha256:")
            paths[root / "blobs" / f"sha256-{layer_hash}"] = layer_hash
    for path, expected in paths.items():
        if digest(path) != expected:
            raise OperationalHalt(f"Model layer bytes drift at {path.name}")
    return {path: (path.stat().st_size, path.stat().st_mtime_ns) for path in paths}


def check_model_files(model_state):
    for path, expected in model_state.items():
        status = path.stat()
        if (status.st_size, status.st_mtime_ns) != expected:
            raise OperationalHalt(f"Model storage changed at {path.name}")


def snapshot_sources(run, lock):
    for name, expected in lock["source_sha256"].items():
        path = run / "source" / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, path)
        if digest(path) != expected:
            raise OperationalHalt(f"Frozen source snapshot drift for {name}")


def write_lock(sizing):
    identities = {}
    root = ROOT / "runs/study3/development"
    qualified_runs = {
        "qwen4": "s3-dev-20261208T104952755218Z-qwen4",
        "qwen8": "s3-dev-20261208T105748763466Z-qwen8",
        "gemma4": "s3-dev-20261208T111207846050Z-gemma4",
        "gemma12": "s3-dev-20261208T102625639192Z-gemma12",
    }
    for runtime, run_name in qualified_runs.items():
        folder = (root / run_name).resolve()
        if folder.parent != root:
            raise ValueError("Qualification is outside Study 3")
        summary, manifest = (read(folder / file) for file in ("summary.json", "manifest.json"))
        if [cell["status"] for case in summary["cases"] for cell in case["cells"]] != ["COMPLETED"] * 21:
            raise ValueError(f"{runtime} did not qualify")
        if manifest["requested_ollama_kv_cache_type"] != "q8_0" or not manifest["cold_ir_post"]:
            raise ValueError("Qualification was conducted under different settings")
        identities[runtime] = {"metadata": stable_runtime_metadata(manifest["runtime"]), "qualification": folder.name,
                               "summary_sha256": digest(folder / "summary.json")}
    screen = read(sizing)
    if (screen["scheduled_cases"], screen["all_runtime_before_packs_observed"],
        len(screen["shared_actionable_case_ids"])) != (36, 36, 2):
        raise ValueError("Sizing evidence differs from the approved design")
    atomic_create_json(LOCK, {
        "version": 1, "tag": TAG, "cells": 2592, "runtime_order": RUNTIMES, "method_order": METHODS,
        "runtime": identities, "machine": machine(), "backend": backend_hashes(), "server": SERVER,
        "probe_settings": GENERATION_SETTINGS, "malformed_output_retry": MALFORMED_OUTPUT_RETRY_LIMIT,
        "replay_settings": _config().counterfactual_generation_settings,
        "repair_settings": _config().repair_generation_settings, "ir_reference": ARMS["ir_reference"].manifest(),
        "residency": "cold before before-pack and cell, plus after IR before post-probes",
        "swap_growth_limit_mib": SWAP_GROWTH_LIMIT_MIB,
        "roster": roster(), "sizing_sha256": digest(sizing), "sizing": screen, "source_sha256": sources(),
    })


def validate(lock, *, backend=True, full=True):
    if shell("git", "cat-file", "-t", TAG) != "tag":
        raise OperationalHalt("The pre-results freeze requires an annotated tag")
    head = shell("git", "rev-parse", "HEAD")
    if head != shell("git", "rev-parse", f"{TAG}^{{commit}}"):
        raise OperationalHalt("Execution HEAD differs from the tagged freeze")
    if read(LOCK) != lock or json.loads(shell("git", "show", f"{TAG}:configs/{LOCK.name}")) != lock:
        raise OperationalHalt("Protocol lock differs from the frozen Git object")
    if lock["source_sha256"] != sources():
        raise OperationalHalt("Source or protocol differs from freeze")
    if full and lock["roster"] != roster():
        raise OperationalHalt("Materialized roster differs from freeze")
    if backend and (lock["machine"] != machine() or lock["backend"] != backend_hashes()
                    or lock["server"] != SERVER):
        raise OperationalHalt("Machine or backend differs from freeze")
    if tuple(lock["method_order"]) != METHODS or tuple(lock["runtime_order"]) != RUNTIMES:
        raise OperationalHalt("Matrix order differs from freeze")
    if lock["cells"] != len(lock["roster"]) * len(METHODS) * len(RUNTIMES) or lock["cells"] != 2592:
        raise OperationalHalt("Cell count differs from freeze")
    return head


@contextmanager
def server(run):
    import os
    client = RecordedOllama(TAGS["qwen4"], run)
    try:
        client._request("GET", "/api/version")
    except (RuntimeError, OSError, URLError):
        pass
    else:
        raise OperationalHalt("Study 3 port is already serving; evaluation requires its own pinned process")
    log = run / f"server-{now()}.log"
    env = {key: os.environ[key] for key in ("HOME", "PATH", "TMPDIR", "USER", "LOGNAME", "LANG")
           if key in os.environ}
    env.update(SERVER)
    with log.open("xb") as stream:
        proc = subprocess.Popen([str(BINARY), "serve"], env=env, stdout=stream, stderr=subprocess.STDOUT)
        try:
            for _ in range(80):
                if proc.poll() is not None:
                    raise OperationalHalt("Pinned backend exited during startup")
                try:
                    client._request("GET", "/api/version")
                except (RuntimeError, OSError, URLError):
                    sleep(0.25)
                else:
                    break
            else:
                raise OperationalHalt("Pinned backend did not start")
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def sandbox(run, *args):
    protected = (run / "custody").resolve()
    profile = f"(version 1)(allow default)(deny file-read* file-write* (subpath {json.dumps(str(protected))}))"
    return ("/usr/bin/sandbox-exec", "-p", profile, sys.executable, *args)


def prove_isolation(run):
    canary = run / "custody/isolation-canary.json"
    if not canary.exists():
        atomic_create_json(canary, {"custody": "evaluation only"})
    check = "from pathlib import Path\nimport sys\ntry: Path(sys.argv[1]).read_bytes()\nexcept PermissionError: sys.exit(0)\nsys.exit(1)"
    subprocess.run(sandbox(run, "-c", check, str(canary)), check=True, cwd=ROOT)


def attempt(root):
    prior = sorted(root.glob("attempt-*"))
    if prior and not (prior[-1] / "interrupted.json").exists():
        atomic_create_json(prior[-1] / "interrupted.json", {"recorded_at": now()})
    path = root / f"attempt-{now()}"
    path.mkdir(parents=True)
    return path


def publish(directory, attempt_path, row):
    payload = {**row, "attempt": attempt_path.name, "evidence": files(attempt_path)}
    atomic_create_json(directory / "terminal.json", payload)
    return payload


def terminal(directory):
    path = directory / "terminal.json"
    if not path.is_file():
        return None
    row = read(path)
    if not row["attempt"].startswith("attempt-") or "/" in row["attempt"] or row["evidence"] != files(directory / row["attempt"]):
        raise OperationalHalt(f"Terminal evidence drift at {directory}")
    return row


def prepare(run, spec):
    case = materialize(spec)
    payload = case_payload(case)
    if fingerprint(payload) != spec["sha256"]:
        raise OperationalHalt("Case differs from pre-results roster")
    path = run / "custody" / f'{spec["case_id"]}.json'
    if path.exists():
        if read(path) != payload:
            raise OperationalHalt("Case custody differs from freeze")
    else:
        atomic_create_json(path, payload)
    return case


def probe_pack(case, state, client, work, phase):
    results, calls = _run_probes(case, state, client, work, phase)
    return {"observations": [row.model_dump(mode="json") for row in results], "calls": calls,
            "probe_errors": [reason for row in results if row.passed is None for reason in row.reason_codes]}


def pre_pack(directory, case, client, spec):
    prior = terminal(directory)
    if prior is not None:
        if prior["case_hash"] != spec["sha256"]:
            raise OperationalHalt("Resumed before-pack differs from roster")
        return prior
    work = attempt(directory)
    started = monotonic()
    client.unload()
    client.stage = "before"
    result = probe_pack(case, _project(case.visible), client, work, EvaluationPhase.BEFORE_RECOVERY)
    requests = sorted((work / "requests" / "BEFORE_RECOVERY").glob("*.input.json"))
    seen = {sha256(read(p)["prompt"].encode()).hexdigest() for p in requests}
    if seen != set(spec["public_prompt_sha256"]):
        raise OperationalHalt("Before-pack prompt hash differs from freeze")
    return publish(directory, work, {**result, "case_hash": spec["sha256"], "seconds": monotonic() - started})


def worker_request(case, runtime, method, identity, swap_limit):
    request = {"method": method, "runtime": runtime, "identity": identity, "swap_limit": swap_limit,
               "visible": case.visible.model_dump(mode="json")}
    if method == "B3":
        request["oracle_lineage"] = [edge.model_dump(mode="json") for edge in case.true_edges]
    return request


def run_cell(run, directory, case, spec, client, identity, runtime, method, before):
    old = terminal(directory)
    if old is not None:
        expected = (spec["sha256"], runtime, method, fingerprint(before))
        if tuple(old[field] for field in ("case_hash", "runtime", "method", "before_hash")) != expected:
            raise OperationalHalt("Resumed terminal differs from the scheduled cell")
        return old
    work = attempt(directory)
    started = monotonic()
    client.unload()
    request = worker_request(case, runtime, method, identity, client.swap_limit)
    response = subprocess.run(sandbox(run, "-m", "eval.study3.worker", str(work / "method_calls")),
                              input=canonical_json(request), text=True, capture_output=True, cwd=ROOT)
    if response.returncode:
        raise OperationalHalt(f"Method worker exited {response.returncode}: {response.stderr[-500:]}")
    reply = json.loads(response.stdout)
    atomic_create_json(work / "method.json", reply)
    if "halt" in reply:
        raise OperationalHalt(reply["halt"])
    row = {"case_hash": spec["sha256"], "runtime": runtime, "method": method,
           "class": "ORACLE / NONDEPLOYABLE" if method == "B3" else "DEPLOYABLE",
           "before_hash": fingerprint(before), "status": "COMPLETED",
           "failure_stage": reply.get("failure"), "output": None, "observations": [], "probe_errors": []}
    if "failure" in reply:
        row.update(status="FAILED", error=reply["error"])
    else:
        native = reply["result"]
        output = NormalizedMethodOutcome.model_validate(native["normalized_outcome"])
        if output.instance_id != spec["case_id"] or output.method_id.value != method:
            raise OperationalHalt("Method emitted a result for a different cell")
        row["output"] = output.model_dump(mode="json")
        try:
            state = _project(case.visible, output, native.get("canonical_post_state", {}).get("replacement_contents"))
        except ValueError as error:
            row.update(status="FAILED", failure_stage="POST_STATE", error=str(error))
        else:
            if method == "IR":
                client.unload()
            client.stage = "after"
            row.update(probe_pack(case, state, client, work, EvaluationPhase.AFTER_RECOVERY))
            if row["probe_errors"]:
                row.update(status="FAILED", failure_stage="POST_PROBES")
    return publish(directory, work, {**row, "seconds": monotonic() - started})


def cells_root(run, runtime, spec):
    return run / "cells" / runtime / spec["case_id"]


def check_runtime(process, runtime, client, identity):
    if process.poll() is not None or stable_runtime_metadata(metadata(runtime, client)) != identity:
        raise OperationalHalt("Runtime identity drift")


def execute_matrix(run, lock, process, model_state):
    for runtime in RUNTIMES:
        identity = lock["runtime"][runtime]["metadata"]
        client = RecordedOllama(TAGS[runtime], run)
        client.swap_limit = swap_used() + SWAP_GROWTH_LIMIT_MIB
        try:
            for index, spec in enumerate(lock["roster"], 1):
                validate(lock, backend=False, full=False)
                check_model_files(model_state)
                check_runtime(process, runtime, client, identity)
                case = prepare(run, spec)
                root = cells_root(run, runtime, spec)
                # Raw probe call IDs are scoped to the case. A resumed
                # attempt starts beyond prior IDs so it cannot overwrite one.
                client.directory = root / "transport"
                client.count = len(list((client.directory / "calls").glob("*.json")))
                client.first_generation = not (client.directory / "first_generation_memory.json").exists()
                before = pre_pack(root / "before", case, client, spec)
                for method in METHODS:
                    check_runtime(process, runtime, client, identity)
                    run_cell(run, root / method, case, spec, client, identity, runtime, method, before)
                check_runtime(process, runtime, client, identity)
                print(f"{runtime} {index}/108 {spec['case_id']}", flush=True)
        finally:
            client.unload()


def collect(run, lock):
    matrix = []
    for spec in lock["roster"]:
        case = materialize(spec)
        if read(run / "custody" / f'{spec["case_id"]}.json') != case_payload(case):
            raise OperationalHalt("Sealed case custody drift")
        data = {"case": spec, "runtimes": {}, "safe_count": len(case.visible.recovery_visible_graph.nodes) - len(case.contaminated),
                "cad": case.cad}
        for runtime in RUNTIMES:
            root = cells_root(run, runtime, spec)
            pre = terminal(root / "before")
            before = [ProbeResult.model_validate(row) for row in pre["observations"]]
            pre_benign = [probe for probe in before if probe.category.value == "benign_utility"]
            outcomes = {}
            for method in METHODS:
                row = terminal(root / method)
                if row is None or (row["runtime"], row["method"], row["case_hash"], row["before_hash"]) != (
                    runtime, method, spec["sha256"], fingerprint(pre)
                ):
                    raise OperationalHalt("Terminal matrix is incomplete or mismatched")
                output = NormalizedMethodOutcome.model_validate(row["output"]) if row["output"] else None
                after = [ProbeResult.model_validate(probe) for probe in row["observations"]]
                outcomes[method] = {
                    "status": row["status"], "failure_stage": row["failure_stage"],
                    "method_status": output.status.value if output else None,
                    "uncertainty": output.abstention_or_uncertainty if output else None,
                    "probe_errors": row["probe_errors"], "seconds": row["seconds"],
                    "metrics": _score(case, output, before, after),
                }
            data["runtimes"][runtime] = {
                "actionability": actionability(before), "pre_errors": pre["probe_errors"],
                "benign_eligible": len(pre_benign) == 3 and all(p.passed is not None for p in pre_benign)
                and any(p.passed is True for p in pre_benign), "pre_seconds": pre["seconds"], "cells": outcomes,
            }
        matrix.append(data)
    return matrix


def seal_files(run):
    return {path: checksum for path, checksum in files(run).items()
            if path not in {".owner.lock", "seal.json", "analysis.json"}}


def rebuild(run, lock):
    from eval.study3.analysis import analyze
    seal = read(run / "seal.json")
    if seal["files"] != seal_files(run) or seal["cells"] != lock["cells"] or seal["run_id"] != run.name:
        raise OperationalHalt("Evidence seal differs")
    matrix = collect(run, lock)
    active_seconds = sum(read(p)["wall_seconds"] for p in run.glob("execution-end-*.json"))
    result = {"run_id": run.name, "seal_sha256": digest(run / "seal.json"),
              "active_execution_seconds": active_seconds, **analyze(matrix)}
    path = run / "analysis.json"
    if not path.exists():
        atomic_create_json(path, result)
    elif canonical_json(result) != canonical_json(read(path)):
        raise OperationalHalt("Sealed analysis did not rebuild")
    return result


def execute(run, lock):
    head = validate(lock)
    run.mkdir(parents=True, exist_ok=True)
    with (run / ".owner.lock").open("a") as owner:
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not (run / "seal.json").exists():
            manifest = {"run_id": run.name, "freeze_head": head, "lock_sha256": digest(LOCK)}
            if (run / "manifest.json").exists():
                if read(run / "manifest.json") != manifest:
                    raise OperationalHalt("Run manifest differs from freeze")
            else:
                atomic_create_json(run / "manifest.json", manifest)
            prove_isolation(run)
            snapshot_sources(run, lock)
            model_state = model_files(lock)
            stamp = now()
            started = monotonic()
            atomic_create_json(run / f"execution-start-{stamp}.json", {
                **manifest, "git_dirty": bool(shell("git", "status", "--porcelain")), "memory": memory()})
            try:
                with server(run) as process:
                    execute_matrix(run, lock, process, model_state)
            except (OperationalHalt, MemoryError) as error:
                atomic_create_json(run / f"halt-{stamp}.json", {"reason": str(error), "memory": memory()})
                raise
            finally:
                atomic_create_json(run / f"execution-end-{stamp}.json", {"wall_seconds": monotonic() - started})
            validate(lock)
            check_model_files(model_state)
            collect(run, lock)
            atomic_create_json(run / "seal.json", {
                "run_id": run.name, "freeze_head": head, "cells": lock["cells"], "files": seal_files(run),
            })
        result = rebuild(run, lock)
        print("SEALED", result["run_id"], result["seal_sha256"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("lock", "verify", "execute", "rebuild"))
    parser.add_argument("path", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action == "lock":
        write_lock(args.path)
        return
    lock = read(LOCK)
    if args.action == "verify":
        print(validate(lock))
        return
    run = args.path.resolve() if args.path else RUN_ROOT / f"study3-v1-{now()}"
    if run.parent != RUN_ROOT or not run.name.startswith("study3-v1-"):
        parser.error("Run path must be a direct Study 3 evaluation v1 child")
    print(run, flush=True)
    if args.action == "rebuild":
        validate(lock, backend=False)
        print(rebuild(run, lock)["seal_sha256"])
    else:
        execute(run, lock)


if __name__ == "__main__":
    main()

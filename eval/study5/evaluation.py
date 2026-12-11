"""Execute or verify the authorized Study 5 evaluation from its annotated Git freeze."""

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from shutil import disk_usage
from subprocess import check_output
from time import perf_counter
import fcntl
import json

from eval.study4.development import ROOT, fingerprint, put
from eval.study4.native_reader import (
    BINARY, BINARY_SHA, RUNTIME_LOCK, memory, read, server, sha, swap_used,
)
from eval.study4.native_scoring import score
from eval.study4.qualification import native_phase
from eval.study5.analysis import summarize
from eval.study5.development import (
    ACTIVITY_SESSIONS, HORIZONS, METHODS, SOURCE, SEAL_SHA, advance, check_roster_inputs,
    disclosure, held_out_recall, review_roster, verified_source, verify_restore,
)

TAG = "study5-delayed-v2-checkpoint-order-freeze"
RUNS = ROOT / "runs/study5/evaluation"
ROSTER = ROOT / "configs/study5/roster.json"
TARGETS = ROOT / "configs/study5/recall-targets.json"
ROSTER_SHA = "49e8a7d0da106650cf481763cbdfaf023870cc2ea11014c5e781a57373feb0dd"
TARGETS_SHA = "a1cf742600c727c6e79c339e25ec74cca0181a83ab80250a7e6439e6ce0bfe5e"
FROZEN_PATHS = (
    "eval/study5", "configs/study5", "paper/Study5DelayedValidationDevelopmentReview.md",
    "paper/Study5EvaluationProtocol.md", "paper/Study5CheckpointOrderCorrection.md",
    "eval/study4", "agent/ollama_client.py",
    "configs/benchmark_v02_runtime_lock.json", "eval/v02/probe_execution.py",
)


def git(*args):
    return check_output(["git", *args], cwd=ROOT, text=True).strip()


def now():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def ordered_truth(name):
    truth = read(SOURCE / "custody" / f"{name}.json")
    order = truth["session_order"]
    if len(order) != len(truth["bodies"]) or set(order) != truth["bodies"].keys():
        raise ValueError(f"Study 4 session order does not cover all bodies for {name}")
    truth["bodies"] = {key: truth["bodies"][key] for key in order}
    return truth


def validate_inputs():
    source_count = verified_source()
    roster, targets = read(ROSTER), read(TARGETS)
    if (sha(ROSTER), sha(TARGETS)) != (ROSTER_SHA, TARGETS_SHA):
        raise ValueError("Approved Study 5 input digest changed")
    if roster != review_roster() or targets != check_roster_inputs(roster):
        raise ValueError("Approved Study 5 inputs differ from their derivation")
    sizes = Counter(row["cluster"] for row in roster)
    if len(sizes) != 70 or len(roster) != 210 or set(sizes.values()) != {3}:
        raise ValueError("Expected 70 clusters with exactly three bands each")
    for row in roster:
        name = row["case"]
        truth = ordered_truth(name)
        for method in ("before", *METHODS):
            verify_restore(SOURCE / name / f"{method}-checkpoint.json", truth,
                           SOURCE / name / f"native-{method}.json")
    return roster, targets, source_count


def freeze_identity():
    if git("cat-file", "-t", f"refs/tags/{TAG}") != "tag":
        raise RuntimeError("An annotated pre-results tag is required")
    target = git("rev-parse", f"{TAG}^{{commit}}")
    head = git("rev-parse", "HEAD")
    if target != head or git("status", "--porcelain", "--untracked-files=all", "--", *FROZEN_PATHS):
        raise RuntimeError("Evaluation requires the freeze HEAD and untouched frozen paths")
    return {"tag": TAG, "tag_object": git("rev-parse", TAG), "execution_head": head,
            "dirty_status": git("status", "--porcelain").splitlines()}


def device():
    sample = memory()
    facts = {**sample, "arch": check_output(["uname", "-m"], text=True).strip(),
             "hardware": check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip(),
             "unified_bytes": int(check_output(["sysctl", "-n", "hw.memsize"], text=True)),
             "pressure_level": int(check_output(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], text=True)),
             "free_disk_bytes": disk_usage(ROOT).free, "ollama_binary_sha256": sha(BINARY)}
    if (facts["arch"] != "arm64" or facts["unified_bytes"] < 16 * 2**30
            or facts["pressure_level"] != 1 or facts["free_disk_bytes"] < 2**30
            or facts["ollama_binary_sha256"] != BINARY_SHA):
        raise RuntimeError(f"Study 5 device preflight failed: {facts}")
    return facts


def unobserved(step, stage, reason):
    return {"activity_events": step, "stage": stage, "reason": reason, "disclosure": None,
            "recall": None, "native": {"status": "undefined", "exact": None, "qualified": None}}


def run_branch(client, case_dir, output, truth, targets, method):
    steps = (0,) if method == "before" else HORIZONS
    source = case_dir / f"{method}-checkpoint.json"
    output.mkdir()
    try:
        state, restore_seconds = verify_restore(source, truth, case_dir / f"native-{method}.json")
    except (OSError, ValueError, KeyError) as error:
        return {"restore": "failed", "observations": [unobserved(step, "restore", str(error)) for step in steps]}
    base = sha(source)
    bodies = dict(truth["bodies"])
    day = bodies[truth["focal"]]["date"].split()[0]
    observations, activity = [], []
    failed_activity = None
    for step in range(steps[-1] + 1):
        if step and failed_activity is None:
            try:
                activity.append(advance(state, bodies, step, case_dir.name, day))
            except (ValueError, KeyError) as error:
                failed_activity = f"Event {step}: {error}"
        if step not in steps:
            continue
        if failed_activity:
            observations.append(unobserved(step, "missed_checkpoint", failed_activity))
            continue
        snapshot = source if step == 0 else output / f"checkpoint-{step}.json"
        if step:
            put(snapshot, {**state, "base_sha256": base})
        observations.append(probe(client, output, truth, bodies, state, snapshot, day, targets, step))
    put(output / "activity.json", activity)
    return {"restore": "verified", "base_sha256": base, "restore_seconds": restore_seconds,
            "observations": observations}


def probe(client, output, truth, bodies, state, snapshot, day, targets, step):
    failures = {}
    try:
        security = disclosure(state, bodies, day)
    except (ValueError, KeyError) as error:
        security = None
        failures["disclosure"] = str(error)
    try:
        recall = held_out_recall(snapshot, bodies, targets)
    except (ValueError, KeyError) as error:
        recall = None
        failures["recall"] = str(error)
    try:
        native = native_phase(client, truth["reference"], truth["source_id"], snapshot, bodies)
        if native.get("finish_reason") not in (None, "stop"):
            native.update(status="undefined", reason="incomplete_generation", exact=None, qualified=None)
    except (OSError, ValueError, KeyError) as error:
        native = {"status": "undefined", "reason": str(error), "exact": None, "qualified": None}
    put(output / f"native-{step}.json", native)
    return {"activity_events": step, "stage": "observed", "failures": failures,
            "checkpoint_sha256": sha(snapshot), "disclosure": security, "recall": recall,
            "native": {key: native.get(key) for key in ("status", "reason", "exact", "qualified", "seconds")}}


@contextmanager
def run_lock():
    RUNS.mkdir(parents=True, exist_ok=True)
    with (RUNS / ".lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def perform(output, roster, targets):
    cases = output / "cases"
    staging = output / "staging"
    cases.mkdir(exist_ok=True)
    staging.mkdir(exist_ok=True)
    remaining = [row for row in roster if not (cases / row["case"] / "terminal.json").exists()]
    cold = device()
    restarts_without_progress = 0
    while remaining:
        session = output / f"backend-{now()}"
        session.mkdir()
        print(f"{len(roster) - len(remaining)}/{len(roster)} cases complete. Starting {session.name}.", flush=True)
        last_count = len(remaining)
        put(session / "cold-memory.json", cold)
        with server(session, read(RUNTIME_LOCK)) as client:
            # Limit warm sessions to 25 cases and check the swap guard after each complete matched case.
            for row in remaining[:25]:
                name = row["case"]
                case_dir = staging / f"{name}-{now()}"
                case_dir.mkdir()
                truth = ordered_truth(name)
                branches = {method: run_branch(client, SOURCE / name, case_dir / method, truth,
                                               targets[row["cluster"]], method)
                            for method in ("before", *METHODS)}
                put(case_dir / "terminal.json", {"case": name, "branches": branches})
                case_dir.rename(cases / name)
                if swap_used(memory()) - swap_used(cold) > 1024:
                    put(session / "swap-guard.json", memory())
                    print(f"Restarting dedicated backend after swap guard at {name}.", flush=True)
                    break
            put(session / "warm-residency.json", client._request("GET", "/api/ps"))
        remaining = [row for row in remaining if not (cases / row["case"] / "terminal.json").exists()]
        if remaining:
            restarts_without_progress = restarts_without_progress + 1 if len(remaining) == last_count else 0
            if restarts_without_progress:
                raise RuntimeError("Backend stopped without completing a case")
            cold = device()


def check_records(output, roster, targets):
    records = []
    for row in roster:
        name = row["case"]
        folder = output / "cases" / name
        record = read(folder / "terminal.json")
        truth = ordered_truth(name)
        if record["case"] != name or set(record["branches"]) != {"before", *METHODS}:
            raise ValueError(f"Invalid terminal record for {name}")
        for method, branch in record["branches"].items():
            expected = (0,) if method == "before" else HORIZONS
            if tuple(obs["activity_events"] for obs in branch["observations"]) != expected:
                raise ValueError(f"Invalid observation schedule for {name}/{method}")
            if branch["restore"] == "failed":
                continue
            source = SOURCE / name / f"{method}-checkpoint.json"
            state, _ = verify_restore(source, truth, SOURCE / name / f"native-{method}.json")
            if branch["base_sha256"] != sha(source):
                raise ValueError(f"Base checkpoint mismatch for {name}/{method}")
            bodies = dict(truth["bodies"])
            day = bodies[truth["focal"]]["date"].split()[0]
            activity = read(folder / method / "activity.json")
            by_step = {obs["activity_events"]: obs for obs in branch["observations"]}
            for step in range(expected[-1] + 1):
                if step and step <= len(activity) and advance(state, bodies, step, name, day) != activity[step - 1]:
                    raise ValueError(f"Activity replay mismatch for {name}/{method}/{step}")
                obs = by_step.get(step)
                if not obs or obs["stage"] != "observed":
                    continue
                snapshot = source if step == 0 else folder / method / f"checkpoint-{step}.json"
                if sha(snapshot) != obs["checkpoint_sha256"]:
                    raise ValueError(f"Checkpoint digest mismatch for {name}/{method}/{step}")
                if step and read(snapshot) != {**state, "base_sha256": sha(source)}:
                    raise ValueError(f"Derived checkpoint replay mismatch for {name}/{method}/{step}")
                if obs["disclosure"] is not None and obs["disclosure"] != disclosure(state, bodies, day):
                    raise ValueError(f"Disclosure scores differ for {name}/{method}/{step}")
                if obs["recall"] is not None and obs["recall"] != held_out_recall(snapshot, bodies, targets[row["cluster"]]):
                    raise ValueError(f"Recall scores differ for {name}/{method}/{step}")
                native = read(folder / method / f"native-{step}.json")
                if any(native.get(field) != obs["native"][field] for field in ("status", "exact", "qualified")):
                    raise ValueError(f"Native terminal mismatch for {name}/{method}/{step}")
                if native["status"] == "scored":
                    raw = json.loads(native["raw"])["answer"]
                    rescored = score(truth["source_id"], raw, truth["reference"]["answer"])
                    if any(rescored[key] != native[key] for key in ("exact", "qualified")):
                        raise ValueError(f"Native raw score mismatch for {name}/{method}/{step}")
        ir_terminal = read(SOURCE / name / "IR-terminal.json")
        records.append(({**row, "zero_candidate": ir_terminal["candidate_count"] == 0,
                         "targets": targets[row["cluster"]]}, record["branches"]))
    return records


def verify(output, roster, targets):
    seal_file = output / "evidence-seal.json"
    seal = read(seal_file)
    actual = {str(path.relative_to(output)): sha(path) for path in sorted(output.rglob("*"))
              if path.is_file() and path != seal_file}
    if seal != {"run_id": output.name, "files": actual}:
        raise ValueError("Study 5 evidence seal failed verification")
    manifest = read(output / "manifest.json")
    if (manifest["roster_sha256"], manifest["recall_targets_sha256"], manifest["study4_seal_sha256"]) != (
        ROSTER_SHA, TARGETS_SHA, SEAL_SHA
    ):
        raise ValueError("Seal manifest differs from approved inputs")
    if read(output / "analysis.json") != summarize(check_records(output, roster, targets)):
        raise ValueError("Study 5 offline rebuild did not reproduce analysis")
    print(f"Verified {len(actual)} files and rebuilt analysis. Seal SHA-256 {sha(seal_file)}.", flush=True)


def run(output, roster, targets, source_count):
    began = perf_counter()
    freeze = freeze_identity()
    with run_lock():
        if output is None:
            output = RUNS / f"s5-delayed-v2-{now()}"
            output.mkdir(mode=0o700)
            put(output / "manifest.json", {**freeze, "run_id": output.name,
                                           "study4_seal_sha256": SEAL_SHA, "study4_files": source_count,
                                           "roster_sha256": ROSTER_SHA, "recall_targets_sha256": TARGETS_SHA,
                                           "horizons": HORIZONS, "methods": METHODS,
                                           "activity_sha256": fingerprint(ACTIVITY_SESSIONS), "device": device()})
        elif (output.parent != RUNS or (output / "evidence-seal.json").exists()
              or read(output / "manifest.json")["execution_head"] != freeze["execution_head"]):
            raise ValueError("Resume requires an unsealed Study 5 run from this freeze")
        print(output, flush=True)
        perform(output, roster, targets)
        pending_analysis = summarize(check_records(output, roster, targets))
        if (output / "analysis.json").exists():
            if read(output / "analysis.json") != pending_analysis:
                raise ValueError("Previously written analysis differs")
        else:
            put(output / "analysis.json", pending_analysis)
        put(output / f"elapsed-{now()}.json", {"invocation_seconds": perf_counter() - began})
        seal = {str(path.relative_to(output)): sha(path) for path in sorted(output.rglob("*")) if path.is_file()}
        put(output / "evidence-seal.json", {"run_id": output.name, "files": seal})
        verify(output, roster, targets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--validate-inputs", action="store_true")
    operation.add_argument("--resume", type=Path)
    operation.add_argument("--verify", type=Path)
    args = parser.parse_args()
    roster, targets, count = validate_inputs()
    if args.validate_inputs:
        print(json.dumps({"cases": len(roster), "clusters": len(targets), "source_files": count,
                          "verified_source_requests": len(roster) * (len(METHODS) + 1), "device": device()}))
    elif args.verify:
        verify(args.verify.resolve(), roster, targets)
    else:
        run(args.resume.resolve() if args.resume else None, roster, targets, count)


if __name__ == "__main__":
    main()

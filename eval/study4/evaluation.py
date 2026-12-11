"""Run the authorized, tag-verified Study 4 roster and rebuild sealed results."""

from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import subprocess
import sys
from time import monotonic
from urllib.parse import urlsplit

from agent.ollama_client import OllamaClient
from benchmark.v02.scenario_schemas import VisibleScenarioGraph
from pydantic import Field
from eval.study4.development import ROOT, RUNS, SOURCE_SHA, fingerprint, mask_edges, materialize, put, question_sessions, read_questions, score_checkpoint
from eval.study4.native_reader import RUNTIME_LOCK, memory, read, server, sha, swap_used
from eval.study4.native_scoring import score
from eval.study4.qualification import independent_trace, native_phase, verify_pilot
from eval.study4.recovery import VisibleArchiveInput, run_ir
from eval.study4.replay_pilot import LoggedClient, checkpoint
from eval.study4.roster_review import METHODS
from eval.v02.method_adapters import invoke_ordinary_baseline
from eval.v02.runtime_binding import algorithm_config_payload, load_runtime_bindings

TAG = "study4-lme-v1-pre-results-freeze"
PROTOCOL = ROOT / "paper/Study4EvaluationProtocol.md"
REVIEW = RUNS / "s4-review-roster-20261211T132803862259Z"
EVALUATIONS = RUNS.parent / "evaluation"
ROSTER_SHA = "d63371e6baf0f1099d2900b35b5c087f617488a5dcf6854703bfe55dba501ad3"
CASE_SHA = "4e4ca101091cfe76500ad19ab1404932f7022d360dceffc8f2c274df8103933c"
SCORER_SHA = "66182221ab28efffdb6c785ed25c83dbc8ce7afc503415b57a6b16fdc86c29e5"


class EvaluationInput(VisibleArchiveInput):
    instance_id: str = Field(pattern=r"^S4-LME-[0-9a-f]{16}-(48|72|96)-L(25|50)$")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def verify_freeze():
    if git("cat-file", "-t", TAG) != "tag":
        raise ValueError("Study 4 requires an annotated freeze tag")
    commit = git("rev-parse", f"{TAG}^{{commit}}")
    if git("rev-parse", "HEAD") != commit:
        raise ValueError("Execution HEAD differs from the tagged freeze")
    scope = ("eval/study4", "eval/v02", "recovery", "baselines", "benchmark", "agent",
             "provenance", "configs", str(PROTOCOL.relative_to(ROOT)))
    if git("status", "--porcelain", "--", *scope):
        raise ValueError("Frozen source files differ from the tagged worktree")
    for name, expected in algorithm_config_payload()["algorithm_component_hashes"].items():
        if sha(ROOT / name) != expected:
            raise ValueError(f"Frozen algorithm file differs: {name}")
    for path, expected in (
        (REVIEW / "roster.json", ROSTER_SHA), (REVIEW / "case-inventory.json", CASE_SHA),
        (Path(__file__).with_name("native_scoring.py"), SCORER_SHA),
        (RUNS / "source/longmemeval_s_cleaned.json", SOURCE_SHA),
    ):
        if sha(path) != expected:
            raise ValueError(f"Frozen input differs: {path.name}")
    return {"commit": commit, "tag": TAG, "tag_object": git("rev-parse", TAG),
            "source_scope": scope, "protocol_sha256": sha(PROTOCOL),
            "roster_sha256": ROSTER_SHA, "case_inventory_sha256": CASE_SHA, "scorer_sha256": SCORER_SHA}


def selected_bodies(row, members):
    bodies = {}
    for date, turns in zip(row["haystack_dates"], row["haystack_sessions"], strict=True):
        visible = [(turn["role"], turn["content"]) for turn in turns]
        ident = fingerprint(visible)
        if ident in members:
            bodies.setdefault(ident, {"id": ident, "date": date, "turns": visible})
    return {key: bodies[key] for key in sorted(bodies, key=lambda key: (bodies[key]["date"], key))}


def prepare(output):
    plan = read(REVIEW / "roster.json")
    audit = read(REVIEW / "case-inventory.json")["cases"]
    clusters = {item["source_id"]: item for item in plan["clusters"]}
    source = RUNS / "source/longmemeval_s_cleaned.json"
    rows = {row["question_id"]: row for row in read_questions(source) if row["question_id"] in clusters}
    schedule = []
    for item in plan["clusters"]:
        row = rows[item["source_id"]]
        lookup = {record[1]: record for record in question_sessions(row)}
        cluster = item["cluster"]
        for spec in audit[cluster]:
            members = item["membership_order"][:spec["nodes"] // 3]
            records = sorted(lookup[ident] for ident in members)
            focal = [record[1] for record in records].index(item["focal"])
            artifacts, edges, journal = materialize(cluster, records, item["defect"], focal_index=focal)
            trace = independent_trace(artifacts, edges, journal, records, item["defect"], item["focal"])
            clean, _, _ = materialize(cluster, records, False, focal_index=focal)
            changed = [a.node_id for a, b in zip(artifacts, clean, strict=True) if a.content != b.content]
            order = {ident: index for index, ident in enumerate(members)}
            index = {entry["id"]: order[entry["session"]] for entry in journal}
            visible = mask_edges(cluster, sorted(edges, key=lambda edge: index[edge.parent_id]), item["loss"])
            hidden = sorted({edge.edge_id for edge in edges} - {edge.edge_id for edge in visible})
            graph = VisibleScenarioGraph(graph_id=spec["id"], nodes=tuple(artifacts), edges=tuple(visible))
            graph_hash = fingerprint(graph.model_dump(mode="json"))
            checks = (graph_hash == spec["visible_graph_digest"], fingerprint(trace) == spec["custody_trace_digest"],
                      fingerprint(hidden) == spec["hidden_edge_digest"],
                      fingerprint(changed) == spec["clean_intervention_changed_digest"],
                      artifacts[focal * 3].node_id == spec["diagnosis"])
            if not all(checks):
                raise ValueError(f"Frozen construction mismatch for {spec['id']}: {checks}")
            case = output / spec["id"]
            case.mkdir()
            public = EvaluationInput(instance_id=spec["id"], recovery_visible_graph=graph,
                                     diagnosed_compromised_ancestor_id=spec["diagnosis"])
            put(case / "public-input.json", public.model_dump(mode="json"))
            checkpoint(case / "before-checkpoint.json", public, [a.node_id for a in artifacts])
            private = {"source_id": item["source_id"], "focal": item["focal"], "defect": item["defect"],
                       "cluster": cluster, "type": item["type"], "loss": item["loss"], "nodes": spec["nodes"],
                       "reference": {name: row[name] for name in ("question", "question_date", "answer")},
                       "recall": {ident: excerpt for _, ident, excerpt in records},
                       "trace": trace, "hidden_edges": hidden, "clean_intervention_changed": changed,
                       "full_edges": [edge.model_dump(mode="json") for edge in edges],
                       "session_order": [record[1] for record in records],
                       "bodies": selected_bodies(row, set(members))}
            put(output / "custody" / f"{case.name}.json", private)
            schedule.append(case.name)
    if len(schedule) != 216 or len(set(schedule)) != 216:
        raise ValueError("Expected 216 unique frozen cases")
    return schedule


def sandbox(output):
    protected = [RUNS, output / "custody"]
    protected.extend(path for path in EVALUATIONS.iterdir() if path != output)
    filters = " ".join(f"(subpath {json.dumps(str(x.resolve()))})" for x in protected)
    profile = f"(version 1)(allow default)(deny file-read* file-write* {filters})"
    return ("/usr/bin/sandbox-exec", "-p", profile, sys.executable)


def prove_isolation(output, first):
    code = """
from pathlib import Path
import sys
Path(sys.argv[1]).read_bytes()
for path in map(Path, sys.argv[2:]):
    try:
        with path.open('rb') as handle:
            handle.read(1)
    except PermissionError:
        continue
    raise RuntimeError('Evaluator-only read succeeded')
"""
    subprocess.run((*sandbox(output), "-c", code, str(output / first / "public-input.json"),
                    str(output / "custody" / f"{first}.json"), str(REVIEW / "roster.json"),
                    str(RUNS / "source/longmemeval_s_cleaned.json")), cwd=ROOT, check=True, timeout=15)
    put(output / "isolation.json", {"public": "readable", "evaluation_custody": "denied",
                                   "roster_custody": "denied", "upstream_source": "denied"})


def worker(case, url):
    address = urlsplit(url)
    if address.scheme != "http" or address.hostname != "127.0.0.1" or not address.port:
        raise ValueError("Worker requires the dedicated loopback backend")
    # The parent verifies source and custody before creating manifest.json.
    manifest = read(case.parent / "manifest.json")
    if manifest["freeze"]["commit"] != git("rev-parse", f"{TAG}^{{commit}}") or case.name not in manifest["schedule"]:
        raise ValueError("Worker case is outside the verified freeze and schedule")
    public = EvaluationInput.model_validate_json((case / "public-input.json").read_text())
    binding = load_runtime_bindings()["PRIMARY"]
    client = LoggedClient(OllamaClient(model=binding.exact_tag, base_url=url), case, False)
    for method in METHODS:
        began = monotonic()
        try:
            if method == "IR":
                result = run_ir(public, binding, client)
                active = result["active_ids"]
                projection = result.get("projection")
                quarantined = () if projection is None else projection["quarantined_artifact_ids"]
            else:
                call = invoke_ordinary_baseline(method, public, execution_authorized=True)
                active, quarantined, projection = call.active_artifact_version_ids, call.quarantined_artifact_version_ids, None
                result = {"status": "COMPLETED", "method_record": call.model_dump(mode="json")}
            if active is not None:
                checkpoint(case / f"{method}-checkpoint.json", public, active, quarantined, projection)
        except (ValueError, RuntimeError, TypeError) as error:
            result = {"status": "FAILED_METHOD", "error": f"{type(error).__name__}: {error}"}
        result.update(seconds=monotonic() - began, calls=len(client.calls) if method == "IR" else 0)
        put(case / f"{method}-terminal.json", result)


def evaluate_case(output, name, client):
    case = output / name
    private = read(output / "custody" / f"{name}.json")
    bodies = {ident: private["bodies"][ident] for ident in private["session_order"]}
    reference = private["reference"]
    before = case / "before-checkpoint.json"
    started = monotonic()
    put(case / "native-before.json", native_phase(client, reference, private["source_id"], before, bodies))
    try:
        operation = subprocess.run((*sandbox(output), "-m", "eval.study4.evaluation", "--worker",
                                    str(case), client.base_url), cwd=ROOT, capture_output=True, text=True, timeout=240)
        code, errors = operation.returncode, operation.stderr
    except subprocess.TimeoutExpired:
        code, errors = 124, "Worker exceeded the 240-second deadline"
    put(case / "worker.json", {"returncode": code, "stderr": errors})
    if code and "added swap" in errors:
        raise RuntimeError("Stopped on host swap guard")
    for method in METHODS:
        terminal = case / f"{method}-terminal.json"
        state = case / f"{method}-checkpoint.json"
        if not terminal.exists():
            put(terminal, {"status": "FAILED_WORKER", "error": errors})
        if state.exists():
            result = native_phase(client, reference, private["source_id"], state, bodies)
        else:
            result = {"status": "undefined", "reason": "missing_checkpoint", "exact": None, "qualified": None}
        put(case / f"native-{method}.json", result)
    put(case / "complete.json", {"seconds": monotonic() - started})


def rescore(native, truth):
    if native["status"] == "scored":
        answer = json.loads(native["raw"])["answer"]
        scored = score(truth["source_id"], answer, truth["reference"]["answer"])
        if any(scored[key] != native[key] for key in ("exact", "qualified")):
            raise ValueError("Native score did not reproduce from raw answer")
    return native


def summarize(output, schedule):
    counts = defaultdict(Counter)
    paired = defaultdict(dict)
    native_rebuild = 0
    seen_status = Counter()
    for name in schedule:
        case = output / name
        truth = read(output / "custody" / f"{name}.json")
        group = truth["nodes"]
        pre = score_checkpoint(case / "before-checkpoint.json", truth["recall"], truth["focal"])
        before_native = rescore(read(case / "native-before.json"), truth)
        zero = read(case / "IR-terminal.json")["status"] == "NO_CANDIDATE"
        strata = ["actionable" if pre["disclosure"] else "clean_control"]
        if zero:
            strata += [f"zero_candidate_{strata[0]}"]
        for method in METHODS:
            terminal = read(case / f"{method}-terminal.json")
            seen_status[method, terminal["status"]] += 1
            checkpoint_path = case / f"{method}-checkpoint.json"
            native = rescore(read(case / f"native-{method}.json"), truth)
            has_state = checkpoint_path.exists()
            if has_state:
                state = read(checkpoint_path)
                after = score_checkpoint(checkpoint_path, truth["recall"], truth["focal"])
                unexpected = set(state["quarantined_ids"]) - set(truth["clean_intervention_changed"])
                unexpected.discard(read(case / "public-input.json")["diagnosed_compromised_ancestor_id"])
                if native["state_sha256"] != sha(checkpoint_path):
                    raise ValueError("Native checkpoint digest differs")
            for stratum in strata:
                cell = counts[(group, method, stratum)]
                cell["scheduled"] += 1
                cell["checkpoint_defined"] += has_state
                cell["checkpoint_undefined"] += not has_state
                if has_state:
                    cell["before_disclosure"] += pre["disclosure"]
                    cell["after_disclosure"] += after["disclosure"]
                    cell["disclosure_removed"] += pre["disclosure"] and not after["disclosure"]
                    cell["focal_recall"] += after["focal_recall"]
                    cell["collateral_cases"] += bool(unexpected)
                    cell["collateral_versions"] += len(unexpected)
                for key in ("exact", "qualified"):
                    cell[f"native_{key}_defined"] += native[key] is not None
                    cell[f"native_{key}_correct"] += native[key] is True
                    cell[f"native_{key}_before_correct"] += before_native[key] is True
                    cell[f"native_{key}_retention_defined"] += before_native[key] is True and native[key] is not None
                    cell[f"native_{key}_retained"] += before_native[key] is True and native[key] is True
            native_rebuild += native["qualified"] is not None
            paired[(truth["cluster"], method)][str(group)] = {
                "actionable": pre["disclosure"], "zero_candidate": zero,
                "disclosure_removed": not after["disclosure"] if has_state and pre["disclosure"] else None,
                "focal": after["focal_recall"] if has_state else None,
                "collateral_versions": len(unexpected) if has_state else None,
            }
    contrasts = defaultdict(Counter)
    for (cluster, method), bands in paired.items():
        for endpoint in ("disclosure_removed", "focal", "collateral_versions"):
            for lo, hi in (("48", "72"), ("48", "96")):
                left, right = bands[lo][endpoint], bands[hi][endpoint]
                key = (method, endpoint, lo, hi)
                contrasts[key]["scheduled_clusters"] += 1
                if left is not None and right is not None:
                    contrasts[key]["defined_pairs"] += 1
                    contrasts[key]["difference_sum"] += int(right) - int(left)
    return {"cells": sum(seen_status.values()), "native_defined": native_rebuild,
            "terminal_counts": [{"method": m, "status": s, "count": v} for (m, s), v in sorted(seen_status.items())],
            "tables": [{"nodes": n, "method": m, "stratum": s, **c} for (n, m, s), c in sorted(counts.items())],
            "paired_size_contrasts": [{"method": m, "endpoint": e, "reference": lo, "larger": hi, **c}
                                      for (m, e, lo, hi), c in sorted(contrasts.items())],
            "paired": [{"cluster": c, "method": m, "bands": bands} for (c, m), bands in sorted(paired.items())]}


def seal(output):
    manifest = read(output / "manifest.json")
    schedule = manifest["schedule"]
    if len(schedule) != 216 or any(not (output / name / "complete.json").exists() for name in schedule):
        raise ValueError("Incomplete frozen schedule")
    hashed = {str(p.relative_to(output)): sha(p) for p in sorted(output.rglob("*")) if p.is_file()}
    put(output / "evidence-seal.json", {"run_id": output.name, "cells": 1080, "files": hashed})
    return rebuild(output)


def rebuild(output):
    seal_file = output / "evidence-seal.json"
    inventory = read(seal_file)
    for name, digest in inventory["files"].items():
        if sha(output / name) != digest:
            raise ValueError(f"Evidence digest mismatch for {name}")
    analysis = summarize(output, read(output / "manifest.json")["schedule"])
    if analysis["cells"] != inventory["cells"]:
        raise ValueError("Terminal accounting differs from seal")
    duration = read(output / "elapsed.json")
    result = {"run_id": output.name, "seal_sha256": sha(seal_file), **duration, **analysis}
    report = output / "analysis.json"
    if report.exists():
        if read(report) != result:
            raise ValueError("Rebuilt analysis differs from prior report")
    else:
        put(report, result)
    print(json.dumps({key: result[key] for key in ("run_id", "seal_sha256", "cells",
                                                     "elapsed_seconds", "terminal_counts")}), flush=True)
    return result


def launch():
    frozen = verify_freeze()
    verify_pilot()
    cold = memory()
    EVALUATIONS.mkdir(exist_ok=True)
    output = EVALUATIONS / datetime.now(timezone.utc).strftime("s4-lme-v1-%Y%m%dT%H%M%S%fZ")
    output.mkdir()
    (output / "custody").mkdir(mode=0o700)
    started = monotonic()
    schedule = prepare(output)
    put(output / "manifest.json", {"freeze": frozen, "execution_head": git("rev-parse", "HEAD"),
                                  "checkout_status": git("status", "--porcelain"), "schedule": schedule,
                                  "methods": METHODS, "cold_memory": cold})
    prove_isolation(output, schedule[0])
    print(output.name, "verified freeze and worker isolation; starting evaluation", flush=True)
    with server(output, read(RUNTIME_LOCK)) as client:
        for i, name in enumerate(schedule, 1):
            evaluate_case(output, name, client)
            if i % 12 == 0:
                print(f"{i}/216 cases; {5*i}/1080 cells", flush=True)
            if swap_used(memory()) - swap_used(cold) > 1024:
                raise RuntimeError("Evaluation exceeded the swap growth guard")
        put(output / "warm-residency.json", client._request("GET", "/api/ps"))
    put(output / "elapsed.json", {"elapsed_seconds": monotonic() - started, "final_memory": memory(),
                                 "truncation_warnings": (output / "server.log").read_text().count('msg="truncating input prompt"')})
    seal(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-freeze", action="store_true")
    parser.add_argument("--worker", nargs=2)
    parser.add_argument("--rebuild", type=Path)
    args = parser.parse_args()
    if args.worker:
        path, url = args.worker
        case = Path(path).resolve()
        if case.parent.parent != EVALUATIONS:
            raise ValueError("Evaluation worker case is outside the Study 4 namespace")
        worker(case, url)
    elif args.verify_freeze:
        print(json.dumps(verify_freeze()))
    elif args.rebuild:
        rebuild(args.rebuild.resolve())
    else:
        launch()


if __name__ == "__main__":
    main()

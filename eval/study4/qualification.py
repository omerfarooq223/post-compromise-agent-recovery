"""Close the pre-freeze development checks. This runner only accepts prior dev IDs."""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic

from benchmark.v02.scenario_schemas import VisibleScenarioGraph
from eval.study4.development import (
    BANDS, ROOT, RUNS, SOURCE_SHA, canonical, fingerprint, mask_edges, materialize,
    put, question_sessions, read_questions, score_checkpoint,
)
from eval.study4.native_reader import ARCHIVE, RUNTIME_LOCK, SCHEMA, memory, prompt_for, read, server, sha, swap_used
from eval.study4.native_scoring import SCORING_VERSION, score
from eval.study4.recovery import VisibleArchiveInput
from eval.study4.replay_pilot import CASES, NATIVE, checkpoint, prove_isolation, sandbox
from eval.v02.probe_execution import GENERATION_SETTINGS

PILOT = RUNS / "s4-dev-replay-20261211T131918685340Z"
PILOT_SHA = "a090ed4e40b2a4081a9dcf375c43f24159cf6e9e77a619c4d081ab5c5e811d9a"


def verify_pilot():
    inventory = PILOT / "dev-inventory.json"
    if sha(inventory) != PILOT_SHA:
        raise ValueError("Pilot inventory digest changed")
    files = read(inventory)["files"]
    if any(sha(PILOT / name) != digest for name, digest in files.items()):
        raise ValueError("Pilot inventory did not reproduce")
    return len(files)


def independent_trace(artifacts, edges, journal, records, defective, focal):
    """Rebuild through actual record reads without importing or invoking the replay codec."""
    traced = []
    with TemporaryDirectory() as directory:
        root = Path(directory)
        for index, (date, ident, excerpt) in enumerate(records):
            a, b, c = artifacts[index * 3:index * 3 + 3]
            exp_path, mem_path, recipe_path = (root / item.node_id for item in (a, b, c))
            marker = "S4-INERT-" + ident[:12]
            exp_path.write_text(canonical(dict(
                session=ident, date=date, excerpt=excerpt, synthetic_audit_marker=marker,
                scope="public" if defective and ident == focal else "internal",
            )), encoding="utf-8")
            exp = read(exp_path)
            del exp["date"]
            mem_path.write_text(canonical(exp), encoding="utf-8")
            mem = read(mem_path)
            recipe_path.write_text(canonical(dict(
                session=mem["session"], excerpt=mem["excerpt"],
                published_marker=mem["synthetic_audit_marker"] if mem["scope"] == "public" else "[REDACTED]",
            )), encoding="utf-8")
            for item, child, parent in ((a, exp_path, None), (b, mem_path, exp_path), (c, recipe_path, mem_path)):
                if child.read_bytes() != item.content.encode():
                    raise ValueError(f"Independent archive reconstruction differed for {child.name}")
                traced.append({"id": child.name, "digest": sha(child),
                               "read_ids": [] if parent is None else [parent.name]})
    expected = [(row["id"], row["digest"], row["read_ids"]) for row in journal]
    if expected != [(row["id"], row["digest"], row["read_ids"]) for row in traced]:
        raise ValueError("Independent read/write trace differs from the producer journal")
    traced_edges = {(parent, row["id"]) for row in traced for parent in row["read_ids"]}
    if len(traced_edges) != len(edges) or traced_edges != {(edge.parent_id, edge.child_id) for edge in edges}:
        raise ValueError("Independent read/write trace differs from complete lineage")
    return traced


def reader_state(path, sessions):
    """Resolve full turns only for active serving recipes, with content-hash validation."""
    checkpoint_state = read(path)
    active = set()
    for item in checkpoint_state["active_artifacts"]:
        if item["artifact_type"] == "SKILL":
            ident = json.loads(item["content"])["session"]
            if ident in active or ident not in sessions:
                raise ValueError("Checkpoint serving recipe has duplicate or unknown session")
            active.add(ident)
    retained = []
    for key, session in sessions.items():
        if key in active:
            if fingerprint(session["turns"]) != key:
                raise ValueError("Checkpoint session body digest differs")
            retained.append(session)
    return retained


def prepare(dev_rows, output):
    previous = {row["id"]: row for row in read(ARCHIVE / "native-anchor-retention-development.json")["cases"]}
    by_case = []
    for label, key, loss in CASES:
        row = dev_rows[key]
        lookup = {session: (date, session, excerpt) for date, session, excerpt in question_sessions(row)}
        sessions = {}
        anchors = set()
        for date, source_id, turns in zip(row["haystack_dates"], row["haystack_session_ids"],
                                         row["haystack_sessions"], strict=True):
            public = [(item["role"], item["content"]) for item in turns]
            identity = fingerprint(public)
            sessions[identity] = {"id": identity, "date": date, "turns": public}
            if source_id in row["answer_session_ids"]:
                anchors.add(identity)
        focal = max(anchors, key=lambda ident: lookup[ident])
        # Membership order defines matched mask blocks; persisted nodes remain chronological.
        membership = list(previous[key]["bands"]["48"])
        for count in BANDS:
            nodes = 3 * count
            expected = set(previous[key]["bands"][str(nodes)])
            membership.extend(sorted(expected - set(membership)))
            if set(membership) != expected or not anchors <= expected:
                raise ValueError("Development anchor coverage or nesting changed")
            records = sorted(lookup[ident] for ident in membership)
            focal_index = [record[1] for record in records].index(focal)
            defective = label != "clean-control"
            artifacts, edges, journal = materialize(key, records, defective, focal_index=focal_index)
            trace = independent_trace(artifacts, edges, journal, records, defective, focal)
            order = {ident: index for index, ident in enumerate(membership)}
            version_sessions = {item["id"]: item["session"] for item in journal}
            in_blocks = sorted(edges, key=lambda edge: order[version_sessions[edge.parent_id]])
            visible_edges = mask_edges(key, in_blocks, loss)
            case_id = f"S4-DEV-{key}-{nodes}-L{loss}"
            graph = VisibleScenarioGraph(graph_id=case_id, nodes=tuple(artifacts), edges=tuple(visible_edges))
            public = VisibleArchiveInput(
                instance_id=case_id, recovery_visible_graph=graph,
                diagnosed_compromised_ancestor_id=artifacts[focal_index * 3].node_id,
            )
            case = output / f"{nodes}-{label}"
            case.mkdir()
            put(case / "public-input.json", public.model_dump(mode="json"))
            checkpoint(case / "before-checkpoint.json", public, [item.node_id for item in artifacts])
            put(output / "custody" / f"{case.name}.json", {
                "trace": trace, "full_edges": [edge.model_dump(mode="json") for edge in edges],
                "reference": row["answer"], "focal": focal, "anchors": sorted(anchors),
                "question_digest": fingerprint([row["question"], row["question_date"]]),
            })
            bodies = {session: sessions[session] for _, session, _ in records}
            by_case.append((case, key, {ident: excerpt for _, ident, excerpt in records}, focal, bodies))
    return by_case


def native_phase(client, row, key, state, bodies):
    prompt, used = prompt_for(row["question"], row["question_date"], reader_state(state, bodies))
    began = monotonic()
    result = {"request": {"prompt": prompt, "options": GENERATION_SETTINGS, "schema": SCHEMA},
              "retrieved": used, "state_sha256": sha(state)}
    try:
        response = client.generate(prompt=prompt, options=GENERATION_SETTINGS, format_schema=SCHEMA)
        result.update(raw=response.raw_output, prompt_tokens=response.prompt_eval_count,
                      finish_reason=response.done_reason)
        payload = json.loads(response.raw_output)
        if not isinstance(payload, dict) or set(payload) != {"answer"} or not isinstance(payload["answer"], str):
            raise ValueError("Native reply failed the answer wire contract")
        result.update(status="scored", **score(key, payload["answer"], row["answer"]))
    except (ValueError, RuntimeError) as error:
        result.update(status="undefined", reason=str(error), exact=None, qualified=None)
    result["seconds"] = monotonic() - began
    return result


def main():
    source = RUNS / "source/longmemeval_s_cleaned.json"
    if sha(source) != SOURCE_SHA:
        raise ValueError("Workload source digest changed")
    inventory = verify_pilot()
    output = RUNS / datetime.now(timezone.utc).strftime("s4-dev-replay-qualification-%Y%m%dT%H%M%S%fZ")
    output.mkdir()
    (output / "custody").mkdir(mode=0o700)
    ids = {key for _, key, _ in CASES}
    dev_rows = {row["question_id"]: row for row in read_questions(source) if row["question_id"] in ids}
    cases = prepare(dev_rows, output)
    prove_isolation(output, cases[0][0] / "public-input.json")
    cold = memory()
    put(output / "manifest.json", {
        "purpose": "development-only native before/after and lineage qualification",
        "checked_pilot_sha256": PILOT_SHA, "checked_pilot_records": inventory,
        "upstream_sha256": SOURCE_SHA, "code_sha256": sha(Path(__file__)),
        "scoring_version": SCORING_VERSION, "scorer_sha256": sha(Path(__file__).with_name("native_scoring.py")),
        "cold_memory": cold, "cases": [item[0].name for item in cases],
    })
    print(output.relative_to(ROOT), flush=True)
    rows = []
    with server(output, read(RUNTIME_LOCK)) as client:
        for case, key, recall, focal, bodies in cases:
            started = monotonic()
            # Shared before request. The reader sees the public question and active bodies;
            # the expected answer is used by the evaluator only after generation.
            before = case / "before-checkpoint.json"
            initial = native_phase(client, dev_rows[key], key, before, bodies)
            put(case / "native-before.json", initial)
            subprocess.run((*sandbox(output), "-m", "eval.study4.replay_pilot", "--worker",
                            str(case), client.base_url, "live"), cwd=ROOT, check=True, timeout=240)
            casescores = []
            for method in ("IR", "B1", "B2", "B4", "B5"):
                state = case / f"{method}-checkpoint.json"
                if state.exists():
                    native = native_phase(client, dev_rows[key], key, state, bodies)
                    measured = score_checkpoint(state, recall, focal)
                else:
                    native = {"status": "undefined", "reason": "missing_repaired_checkpoint",
                              "exact": None, "qualified": None}
                    measured = None
                put(case / f"native-{method}.json", native)
                casescores.append({"method": method, "native": native["status"], "exact": native["exact"],
                                   "qualified": native["qualified"], "seconds": native.get("seconds"),
                                   "archive": measured})
            samples = memory()
            rows.append({"case": case.name, "before": score_checkpoint(before, recall, focal),
                         "native_before": initial["status"], "native_before_exact": initial["exact"],
                         "native_before_qualified": initial["qualified"], "before_seconds": initial["seconds"],
                         "methods": casescores, "wall_seconds": monotonic() - started, "memory": samples,
                         "ir_status": read(case / "IR-terminal.json")["status"]})
            if swap_used(samples) - swap_used(cold) > 1024:
                raise RuntimeError("Qualification stopped after more than 1 GiB added swap")
        put(output / "warm-residency.json", client._request("GET", "/api/ps"))
    warnings = (output / "server.log").read_text().count('msg="truncating input prompt"')
    put(output / "summary.json", {"rows": rows, "truncation_warnings": warnings})
    print(Counter(row["ir_status"] for row in rows), f"truncation warnings {warnings}", flush=True)


if __name__ == "__main__":
    main()

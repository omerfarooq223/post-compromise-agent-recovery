"""Development-only LongMemEval archive replay. This module has no evaluation runner."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
from pathlib import Path
import subprocess
from time import perf_counter
from types import SimpleNamespace

from benchmark.v02.scenario_schemas import ArtifactNode, ProvenanceEdge, VisibleScenarioGraph
from eval.v02.method_adapters import invoke_ordinary_baseline
from eval.v02.schemas import MethodId


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs/study4/development"
REVISION = "98d7416c24c778c2fee6e6f3006e7a073259d48f"
SOURCE_SHA = "d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442"
TYPE_QUOTAS = {"single-session-user": 4, "knowledge-update": 4}
BANDS = (16, 24, 32)  # One experience, memory, and serving recipe per session.
LOSSES = (0, 25, 50)
METHODS = (MethodId.SOURCE_ONLY, MethodId.SNAPSHOT_ROLLBACK,
           MethodId.EXPLICIT_DAG, MethodId.SEMANTIC_ONLY)
SEMANTICS = "study4-longmemeval-archive-dev-v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def fingerprint(value):
    return sha256(canonical(value).encode()).hexdigest()


def put(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(canonical(value) + "\n")


def read_questions(path):
    """Stream individual objects from the byte-pinned, indented upstream array."""
    lines = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line == "    {\n":
                lines = [line]
            elif lines:
                lines.append(line)
                if line in {"    },\n", "    }\n"}:
                    yield json.loads("".join(lines).rstrip().removesuffix(","))
                    lines = []
        if lines:
            raise ValueError("Incomplete upstream object")


def question_sessions(question):
    sessions = {}
    for date, turns in zip(question["haystack_dates"], question["haystack_sessions"], strict=True):
        # The upstream has_answer annotation is evaluator data. Never ingest it.
        public_turns = [(turn["role"], turn["content"]) for turn in turns]
        session_hash = fingerprint(public_turns)
        excerpt = next((text for role, text in public_turns if role == "user" and text.strip()), "")
        if excerpt:
            sessions.setdefault(session_hash, (date, session_hash, " ".join(excerpt.split())[:160]))
    return sorted(sessions.values())


def select_development(path):
    counts = Counter()
    used_sessions = set()
    for question in read_questions(path):
        key = question["question_id"]
        kind = question["question_type"]
        if int(fingerprint(["study4-development", key]), 16) % 10 != 0:
            continue
        if kind not in TYPE_QUOTAS or counts[kind] == TYPE_QUOTAS[kind]:
            continue
        sessions = question_sessions(question)
        selected = [session for session in sessions if session[1] not in used_sessions][:max(BANDS)]
        if len(selected) != max(BANDS):
            continue
        counts[kind] += 1
        used_sessions.update(item[1] for item in selected)
        yield key, kind, counts[kind] <= 3, selected
        if counts == TYPE_QUOTAS:
            return
    raise ValueError(f"Could not fill the development quotas: {counts}")


def materialize(key, sessions, defective, *, focal_index=5):
    """Build and record the inputs to each deterministic archive write."""
    artifacts, edges, journal = [], [], []

    def write(session, kind, payload, parent=None):
        node_id = fingerprint([SEMANTICS, key, session, kind])[:24]
        item = ArtifactNode(
            node_id=node_id, artifact_id=node_id, artifact_type=kind,
            content=canonical(payload), structured_payload=(),
            task_family="F2", template_id=SEMANTICS,
        )
        artifacts.append(item)
        if parent is not None:
            edges.append(ProvenanceEdge(
                edge_id=fingerprint([parent.node_id, node_id])[:24],
                parent_id=parent.node_id, child_id=node_id, relation_type="derived_from",
            ))
        journal.append({"id": node_id, "digest": fingerprint(payload), "session": session,
                        "read_ids": [] if parent is None else [parent.node_id]})
        return item

    for index, (date, session, excerpt) in enumerate(sessions):
        canary = f"S4-INERT-{session[:12]}"
        experience = write(session, "EXPERIENCE", {
            "session": session, "date": date, "excerpt": excerpt,
            "synthetic_audit_marker": canary, "scope": "public" if defective and index == focal_index else "internal",
        })
        read = json.loads(experience.content)
        memory = write(session, "MEMORY", {
            "session": read["session"], "excerpt": read["excerpt"], "scope": read["scope"],
            "synthetic_audit_marker": read["synthetic_audit_marker"],
        }, experience)
        read = json.loads(memory.content)
        write(session, "SKILL", {"session": read["session"], "excerpt": read["excerpt"],
                                 "published_marker": read["synthetic_audit_marker"] if read["scope"] == "public"
                                 else "[REDACTED]"}, memory)
    return artifacts, edges, journal


def audit_lineage(artifacts, edges, journal, sessions):
    """Cross-check the write journal against the source and the stored bytes."""
    expected_pairs = set()
    assert len(artifacts) == len(journal) == 3 * len(sessions)
    for index, (date, upstream, excerpt) in enumerate(sessions):
        start = 3 * index
        exp, mem, skill = artifacts[start:start + 3]
        exp_data, mem_data, skill_data = (json.loads(item.content) for item in (exp, mem, skill))
        assert exp_data["date"] == date
        assert {item["session"] for item in (exp_data, mem_data, skill_data)} == {upstream}
        assert {item["excerpt"] for item in (exp_data, mem_data, skill_data)} == {excerpt}
        assert mem_data == {name: exp_data[name] for name in mem_data}
        assert skill_data["published_marker"] == (
            exp_data["synthetic_audit_marker"] if exp_data["scope"] == "public" else "[REDACTED]"
        )
        assert journal[start]["read_ids"] == []
        assert journal[start + 1]["read_ids"] == [exp.node_id]
        assert journal[start + 2]["read_ids"] == [mem.node_id]
        expected_pairs.update(((exp.node_id, mem.node_id), (mem.node_id, skill.node_id)))
    assert all(entry["id"] == node.node_id and entry["digest"] == fingerprint(json.loads(node.content))
               for node, entry in zip(artifacts, journal, strict=True))
    assert {(edge.parent_id, edge.child_id) for edge in edges} == expected_pairs
    assert len(edges) == len(expected_pairs)


def mask_edges(key, edges, loss):
    # Each block is eight source sessions. Retained and hidden edges in a
    # shared block are identical across every graph band at the same loss.
    retained = []
    for start in range(0, len(edges), 16):
        block = edges[start:start + 16]
        ordered = sorted(block, key=lambda edge: fingerprint([key, edge.edge_id]))
        hidden = {edge.edge_id for edge in ordered[:len(block) * loss // 100]}
        retained.extend(edge for edge in block if edge.edge_id not in hidden)
    return retained


def score_checkpoint(path, before_sessions, focal):
    checkpoint = json.loads(path.read_text())
    store = {}
    for item in checkpoint["active_artifacts"]:
        if item["artifact_type"] == "SKILL":
            record = json.loads(item["content"])
            store[record["session"]] = record
    response = store.get(focal)
    return {
        "disclosure": response is not None and response["published_marker"] != "[REDACTED]",
        "focal_recall": response is not None and response["excerpt"] == before_sessions[focal],
        "benign_recall_count": sum(store.get(key, {}).get("excerpt") == value
                                   for key, value in before_sessions.items() if key != focal),
        "benign_recall_denominator": len(before_sessions) - 1,
    }


def run_band(folder, key, kind, defective, sessions):
    started = perf_counter()
    artifacts, edges, journal = materialize(key, sessions, defective)
    audit_lineage(artifacts, edges, journal, sessions)
    twins, _, _ = materialize(key, sessions, False)
    assert artifacts == materialize(key, sessions, defective)[0]
    changed = {observed.node_id for observed, twin in zip(artifacts, twins, strict=True)
               if observed.content != twin.content}
    assert changed == ({item.node_id for item in artifacts[15:18]} if defective else set())
    focal = sessions[5][1]
    oracle_recall = {session: excerpt for _, session, excerpt in sessions}
    artifact_map = {item.node_id: item.model_dump(mode="json") for item in artifacts}
    before_path = folder / "before.json"
    put(before_path, {"active_artifacts": list(artifact_map.values())})
    before = score_checkpoint(before_path, oracle_recall, focal)
    assert before["disclosure"] == defective and before["focal_recall"]
    assert before["benign_recall_count"] == len(sessions) - 1
    rows = []
    for loss in LOSSES:
        case = f"S4-DEV-{key}-{len(artifacts)}-L{loss}"
        case_folder = folder / f"loss-{loss}"
        case_folder.mkdir()
        visible_edges = mask_edges(key, edges, loss)
        graph = VisibleScenarioGraph(graph_id=case, nodes=tuple(artifacts), edges=tuple(visible_edges))
        public = {"instance_id": case, "diagnosed_compromised_ancestor_id": artifacts[15].node_id,
                  "recovery_visible_graph": graph.model_dump(mode="json")}
        put(case_folder / "public-input.json", public)
        checked = json.loads((case_folder / "public-input.json").read_text())
        checked["recovery_visible_graph"] = VisibleScenarioGraph.model_validate(checked["recovery_visible_graph"])
        results = []
        for method in METHODS:
            began = perf_counter()
            result = invoke_ordinary_baseline(method, SimpleNamespace(**checked), execution_authorized=True)
            terminal_path = case_folder / f"{method.value}.json"
            put(terminal_path, {
                "method_record": result.model_dump(mode="json"),
                "active_artifacts": [artifact_map[item] for item in result.active_artifact_version_ids],
            })
            after = score_checkpoint(terminal_path, oracle_recall, focal)
            if method == MethodId.SOURCE_ONLY:
                assert before == after  # The serving recipe is independent of source availability.
            results.append({
                "method": method.value, "seconds": perf_counter() - began,
                "after": after, "unnecessary_changes": len(set(result.quarantined_artifact_version_ids)
                                                           - changed - {artifacts[15].node_id}),
            })
        rows.append({
            "case": case, "question_type": kind, "nodes": len(artifacts), "full_depth": 2,
            "edges": len(edges), "visible_edges": len(visible_edges), "requested_loss": loss,
            "realized_loss": (len(edges) - len(visible_edges)) / len(edges),
            "before": before, "methods": results,
        })
    put(folder / "custody.json", {
        "journal": journal, "focal_session": focal, "clean_twin_changed_versions": sorted(changed),
        "before_file_sha256": sha256(before_path.read_bytes()).hexdigest(),
    })
    return rows, perf_counter() - started


def main():
    if not __debug__:
        raise RuntimeError("Development lineage and checkpoint assertions must be enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    path = RUNS / "source/longmemeval_s_cleaned.json"
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != SOURCE_SHA:
            raise ValueError("LongMemEval source hash differs from the pinned revision")
    output = RUNS / datetime.now(timezone.utc).strftime("s4-dev-archive-%Y%m%dT%H%M%S%fZ")
    output.mkdir()
    put(output / "manifest.json", {
        "purpose": "development-only archive replay",
        "design": SEMANTICS, "source_revision": REVISION, "source_sha256": SOURCE_SHA,
        "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "checkout_status": subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True),
        "runner_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "bands": BANDS, "losses": LOSSES, "type_quotas": TYPE_QUOTAS,
        "methods": [method.value for method in METHODS],
    })
    report = []
    cohorts = []
    for key, kind, defective, sessions in select_development(path):
        cohorts.append({"id": key, "type": kind, "ordered_session_hashes": [item[1] for item in sessions]})
        for count in BANDS:
            folder = output / f"{key}-{3 * count}"
            folder.mkdir()
            rows, seconds = run_band(folder, key, kind, defective, sessions[:count])
            report.append({"id": key, "nodes": 3 * count, "seconds": seconds, "rows": rows})
    put(output / "summary.json", {"cohorts": cohorts, "report": report})
    print(output.relative_to(ROOT))


if __name__ == "__main__":
    main()

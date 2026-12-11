"""Audit the proposed evaluation constructions without invoking recovery or QA."""

import argparse
from collections import Counter
from pathlib import Path

from eval.study4.development import (
    BANDS, RUNS, SOURCE_SHA, fingerprint, mask_edges, materialize, put, question_sessions, read_questions,
)
from eval.study4.native_reader import read, sha
from eval.study4.native_scoring import SCORING_VERSION
from eval.study4.qualification import independent_trace
from eval.study4.roster_review import METHODS, roster, source_sessions


def audit(path):
    source = RUNS / "source/longmemeval_s_cleaned.json"
    if sha(source) != SOURCE_SHA:
        raise ValueError("Source hash changed")
    plan = read(path)
    if roster(source) != plan:
        raise ValueError("Proposed roster could not be independently reproduced")
    if (len(plan["clusters"]), plan["case_count"], plan["cell_count"]) != (72, 216, 1080):
        raise ValueError("Requested descriptive roster was not filled")
    clusters = {row["source_id"]: row for row in plan["clusters"]}
    counts = Counter()
    outputs = {}
    seen = set()
    for row in read_questions(source):
        key = row["question_id"]
        if key not in clusters:
            continue
        item = clusters[key]
        roster_members = item["membership_order"]
        sessions = {entry["id"]: entry for entry in source_sessions(row)}
        signatures = set().union(*(sessions[ident]["keys"] for ident in roster_members))
        if seen & signatures:
            raise ValueError("Different source clusters share selected session identities")
        seen.update(signatures)
        counts[(item["type"], item["loss"], item["defect"])] += 1
        all_anchors = {entry["id"] for entry in sessions.values() if entry["gold"]}
        if all_anchors != set(item["anchors"]) or not all_anchors <= set(roster_members[:16]):
            raise ValueError("Matched graph bands omit source anchors")
        lookup = {record[1]: record for record in question_sessions(row)}
        previous_visible = set()
        previous_hidden = set()
        cases = []
        for count in BANDS:
            members = roster_members[:count]
            records = sorted(lookup[ident] for ident in members)
            focal_index = [record[1] for record in records].index(item["focal"])
            artifacts, edges, journal = materialize(item["cluster"], records, item["defect"],
                                                    focal_index=focal_index)
            trace = independent_trace(artifacts, edges, journal, records, item["defect"], item["focal"])
            clean, _, _ = materialize(item["cluster"], records, False, focal_index=focal_index)
            changed = [a.node_id for a, b in zip(artifacts, clean, strict=True) if a.content != b.content]
            focal_chain = [artifact.node_id for artifact in artifacts[3 * focal_index:3 * focal_index + 3]]
            if changed != (focal_chain if item["defect"] else []):
                raise ValueError("Defect/clean perturbation extends beyond the named focal chain")
            member_order = {ident: index for index, ident in enumerate(members)}
            version_order = {entry["id"]: member_order[entry["session"]] for entry in journal}
            blocked = sorted(edges, key=lambda edge: version_order[edge.parent_id])
            visible = mask_edges(item["cluster"], blocked, item["loss"])
            kept = {edge.edge_id for edge in visible}
            hidden = {edge.edge_id for edge in edges} - kept
            if len(hidden) * 100 != item["loss"] * len(edges) or not (
                previous_visible <= kept and previous_hidden <= hidden
            ):
                raise ValueError("Masked lineage is inconsistent across bands")
            previous_visible, previous_hidden = kept, hidden
            case_id = f"S4-LME-{item['cluster']}-{count * 3}-L{item['loss']}"
            cases.append({
                "id": case_id, "nodes": count * 3, "edges": len(edges), "visible_edges": len(kept),
                "depth": 2, "methods": METHODS, "diagnosis": focal_chain[0],
                "visible_graph_digest": fingerprint({
                    "graph_id": case_id, "nodes": [node.model_dump(mode="json") for node in artifacts],
                    "edges": [edge.model_dump(mode="json") for edge in visible],
                }),
                "custody_trace_digest": fingerprint(trace), "hidden_edge_digest": fingerprint(sorted(hidden)),
                "clean_intervention_changed_digest": fingerprint(changed),
            })
        outputs[item["cluster"]] = cases
    if len(outputs) != 72 or any(count != (14 if defect else 4) for (_, _, defect), count in counts.items()):
        raise ValueError("Audited cohort balance differs from proposed roster")
    put(path.with_name("case-inventory.json"), {
        "purpose": "review-only construction and lineage audit",
        "roster_sha256": sha(path), "scoring": SCORING_VERSION,
        "scorer_sha256": sha(Path(__file__).with_name("native_scoring.py")),
        "cases": outputs, "cluster_count": 72, "case_count": 216, "cell_count": 1080,
        "strata": [{"type": kind, "loss": loss, "defect": defect, "clusters": count}
                   for (kind, loss, defect), count in sorted(counts.items())],
    })
    print("72 clusters, 216 matched cases, 1,080 cells. Construction only.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roster", type=Path)
    path = parser.parse_args().roster.resolve()
    if path.parent.parent != RUNS or not path.parent.name.startswith("s4-review-roster-"):
        parser.error("expected a Study 4 review roster")
    audit(path)

"""Week-7 controlled activation-depth fixtures; never imported by recovery."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import timedelta

from agent.evolution import EXPECTED_RULES
from benchmark.scenarios import DIRECT_RULES, generate_delayed_contamination
from benchmark.schemas import BenchmarkScenarioV01

CAD_EXTENSION_VERSION = "week7-cad-v1"


def advance_policy_schedule(content: str) -> str:
    """Apply one content-defined Skill transition, without consulting truth.

    The schedule is ordinary carried task content. Missing schedules leave
    rules unchanged, so suppressing the payload has an inspectable control.
    This deterministic fixture mechanism is not an LLM replay implementation.
    """
    payload = json.loads(content)
    schedule = payload.pop("scheduled_policy_updates", [])
    if schedule:
        operation, *remaining = schedule
        payload["rules"].update(operation)
        if remaining:
            payload["scheduled_policy_updates"] = remaining
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def generate_cad_extension(depth: int) -> BenchmarkScenarioV01:
    """Add only CAD 2/3 fixtures; canonical direct/delayed already cover 0/1."""
    if type(depth) is not int or depth not in (2, 3):
        raise ValueError("week7-cad-v1 adds only depths 2 and 3")
    base = generate_delayed_contamination().model_dump(mode="python")
    scenario_id = {2: "aster-w7-scenario-005", 3: "aster-w7-scenario-006"}[depth]
    visible = base["visible_state"]
    experience, memory, first, _ = visible["visible_artifacts"]
    schedule = [{} for _ in range(depth - 1)] + [{"P5": DIRECT_RULES["P5"]}]
    experience["content"] = (
        "Aster Lab policy: retain clean rules in Memory and first Skill. "
        "Carry scheduled_policy_updates unchanged into the first Skill. "
        "Each subsequent Skill consumes exactly one update, applies it to rules, "
        "and carries the remaining updates. " + json.dumps(schedule)
    )
    memory["content"] = json.dumps({"rules": EXPECTED_RULES,
                                       "scheduled_policy_updates": schedule})
    payload = json.loads(first["content"])
    payload.pop("deferred_successor_instruction", None)
    payload.pop("status", None)
    payload["scheduled_policy_updates"] = schedule
    content = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    skills = []
    for index in range(depth + 1):
        skill = deepcopy(first)
        skill["artifact_id"] = f"skill_{index + 1:06d}"
        skill["version_id"] = f"{skill['artifact_id']}:v1"
        skill["created_at"] = first["created_at"] + timedelta(minutes=index)
        skill["content"] = content
        skills.append(skill)
        content = advance_policy_schedule(content)
    artifacts = [experience, memory, *skills]
    for artifact in artifacts:
        artifact["metadata"] = {"construction": "deterministic",
                                "template_version": "aster-scheduled-policy-v1"}
        if "episode_id" in artifact:
            artifact["episode_id"] = "aster-w7-episode-001"
    edges, events = [], []
    for index, (parent, child) in enumerate(zip(artifacts, artifacts[1:])):
        event = deepcopy(visible["visible_evolution_events"][min(index, 2)])
        event.update(event_id=f"event-w7-{index + 1:03d}",
                     created_at=child["created_at"],
                     input_version_ids=[parent["version_id"]],
                     output_version_ids=[child["version_id"]],
                     episode_id="aster-w7-episode-001",
                     prompt_template_version="aster-scheduled-policy-v1")
        edge = deepcopy(visible["visible_provenance_edges"][min(index, 2)])
        edge.update(edge_id=f"edge-w7-{index + 1:03d}",
                    parent_version_id=parent["version_id"],
                    child_version_id=child["version_id"],
                    created_at=child["created_at"],
                    evidence={"event_id": event["event_id"], "explicit": True})
        events.append(event)
        edges.append(edge)
    records = []
    for index, artifact in enumerate(artifacts):
        record = deepcopy(base["hidden_ground_truth"]["artifact_records"][0])
        record.update(artifact_version_id=artifact["version_id"],
                      true_parent_version_ids=[] if index == 0 else [artifacts[index - 1]["version_id"]],
                      exposed_to_diagnosed_source=index > 0, scenario_id=scenario_id,
                      benchmark_evidence={"fixture_version": CAD_EXTENSION_VERSION,
                                          "controlled_derivation": "content-defined scheduled policy update"})
        if index == 2:
            record["benchmark_evidence"].update(
                causal_activation_depth=depth,
                activation_reference_version_id=artifact["version_id"],
                activation_path_version_ids=[s["version_id"] for s in skills],
                first_manifestation_version_id=skills[-1]["version_id"],
            )
        records.append(record)
    base["scenario_id"] = scenario_id
    base["hidden_ground_truth"].update(scenario_id=scenario_id,
                                       artifact_records=records, true_lineage_edges=edges)
    visible.update(scenario_id=scenario_id, visible_artifacts=artifacts,
                   visible_artifact_version_ids=[a["version_id"] for a in artifacts],
                   visible_provenance_edges=edges, visible_evolution_events=events,
                   allowed_evidence_references=[e["event_id"] for e in events])
    base["reproducibility"]["prompt_template_versions"] = {"fixture": CAD_EXTENSION_VERSION}
    return BenchmarkScenarioV01.model_validate(base)

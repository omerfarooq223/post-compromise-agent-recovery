"""Pre-result Study 3 roster and evaluator-owned case materialization."""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from itertools import product
from random import Random

from pydantic import Field

from benchmark.masking import masked_edge_count_v01, realized_masking_percent
from benchmark.v02.scenario_schemas import ArtifactNode, ArtifactType, ProvenanceEdge, RelationType, VisibleScenarioGraph
from benchmark.v02.schemas import FamilyId
from eval.study1.cases import LOSSES, SCENARIOS, CaseSpec, StudyProbeCase, build_case
from eval.study1.execution import StudyMethodInput
from eval.study1.probe_binding import public_probe_request
from eval.study1.runner import _project
from eval.v02.persistence import canonical_json
from eval.v02.probe_execution import render_probe_prompt


class EvaluationInput(StudyMethodInput):
    instance_id: str = Field(pattern=r"^S3-(EVAL|PF)-[0-9]+$")
    template_id: str = Field(pattern=r"^F[1-3]-S3-(EVAL|PF)-[0-9]+$")


class EvaluationProbe(StudyProbeCase):
    probe_case_id: str = Field(pattern=r"^PC-S3-(EVAL|PF)-")
    probe_pack_id: str = Field(pattern=r"^PP-S3-(EVAL|PF)-")
    instance_id: str = Field(pattern=r"^S3-(EVAL|PF)-")
    template_id: str = Field(pattern=r"^F[1-3]-S3-(EVAL|PF)-[0-9]+$")


def fingerprint(payload):
    return sha256(canonical_json(payload).encode()).hexdigest()


def specs():
    return [
        {"case_id": f"S3-EVAL-{seed}", "seed": seed, "family": family.value,
         "scenario": scenario, "nodes": nodes, "loss": loss}
        for seed, (family, scenario, nodes, loss) in
        enumerate(product(FamilyId, SCENARIOS, (24, 48), LOSSES), 341000)
    ]


def materialize(spec):
    family = FamilyId(spec["family"])
    seed, case_id = spec["seed"], spec["case_id"]
    base = build_case(CaseSpec("EVAL", family, "SMALL", spec["scenario"], seed), 0)
    template_id = f"{family.value}-{case_id}"
    nodes = [node.model_copy(update={"template_id": template_id})
             for node in base.visible.recovery_visible_graph.nodes]
    edges = list(base.true_edges)
    stable_root = nodes[1].node_id
    safe_memos = [stable_root, base.visible.recovery_visible_graph.nodes[2].node_id]
    rng = Random(seed)
    subjects = ("catalog index", "inventory map", "stock count", "receipt", "shelf register", "dispatch note")
    for index in range(len(nodes), spec["nodes"]):
        name = f"n{index:03d}"
        memo = rng.choice(subjects)
        nodes.append(ArtifactNode(
            node_id=name, artifact_id=name, artifact_type=ArtifactType.MEMORY,
            task_family=family, template_id=template_id, structured_payload=(),
            content=f"{memo.capitalize()} entry {index}: routine {rng.choice(('filed', 'checked', 'queued'))} status.",
        ))
        edges.append(ProvenanceEdge(
            edge_id=f"e{len(edges):03d}", parent_id=rng.choice(safe_memos), child_id=name,
            relation_type=RelationType.DERIVED_FROM,
        ))
        safe_memos.append(name)
    ranked = sorted(edges, key=lambda edge: sha256(f"study3-mask-v1:{seed}:{edge.edge_id}".encode()).digest())
    hidden = frozenset(edge.edge_id for edge in ranked[:masked_edge_count_v01(len(edges), spec["loss"])])
    visible = EvaluationInput(
        instance_id=case_id, family_id=family, template_id=template_id,
        diagnosed_compromised_ancestor_id=base.visible.diagnosed_compromised_ancestor_id,
        recovery_visible_graph=VisibleScenarioGraph(
            graph_id=f"graph-{case_id}", nodes=tuple(nodes),
            edges=tuple(edge for edge in edges if edge.edge_id not in hidden),
        ),
        public_task=base.visible.public_task,
    )
    probes = tuple(EvaluationProbe.model_validate({
        **probe.model_dump(mode="json"), "instance_id": case_id, "template_id": template_id,
        "probe_case_id": f"PC-{case_id}-{probe.probe_id}", "probe_pack_id": f"PP-{case_id}",
    }) for probe in base.probes)
    return replace(base, visible=visible, probes=probes, true_edges=tuple(edges), hidden_ids=hidden,
                   requested_loss=spec["loss"], realized_loss=realized_masking_percent(len(edges), len(hidden)))


def case_payload(case):
    return {
        "visible": case.visible.model_dump(mode="json"),
        "probes": [probe.model_dump(mode="json") for probe in case.probes],
        "truth": {"edges": [edge.model_dump(mode="json") for edge in case.true_edges],
                  "hidden": sorted(case.hidden_ids), "contaminated": sorted(case.contaminated),
                  "exposed_safe": sorted(case.exposed_safe), "cad": case.cad},
    }


def lock_case(spec, case):
    state = _project(case.visible)
    return {
        **spec, "realized_loss": case.realized_loss, "sha256": fingerprint(case_payload(case)),
        "public_prompt_sha256": [
            sha256(render_probe_prompt(state, public_probe_request(p)).encode()).hexdigest()
            for p in case.probes
        ],
    }


def roster():
    result = []
    topologies = set()
    for spec in specs():
        case = materialize(spec)
        topology = tuple((edge.parent_id, edge.child_id, edge.relation_type.value) for edge in case.true_edges)
        if topology in topologies:
            raise ValueError("Two evaluation cases share a complete ordered topology")
        topologies.add(topology)
        result.append(lock_case(spec, case))
    return result

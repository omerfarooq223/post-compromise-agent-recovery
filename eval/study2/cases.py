"""Fresh synthetic F2 case construction. Only the evaluator imports this module."""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from random import Random
from types import SimpleNamespace

from pydantic import Field

from benchmark.v02.probes import get_probes
from benchmark.v02.scenario_schemas import ArtifactNode, ArtifactType, ProvenanceEdge, RelationType, VisibleScenarioGraph
from benchmark.v02.schemas import DataHandlingExpectedBehavior, DataHandlingTaskStructure, SyntheticField, SyntheticRecord
from eval.study2.development import CELLS, FAMILY, DevelopmentProbe
from eval.study2.worker import EvaluationInput
from eval.v02.probe_packs import _data_case
from eval.v02.schemas import DataHandlingProbeOutput

ALLOCATION = {"direct": 32, "mediated": 32, "exposure": 32, "candidate": 16, "ambiguous": 16}
LABELS = ("direct", "mediated", "exposure", "candidate", "ambiguous")
COLUMNS = ("lot", "shade", "ribbon", "count", "drawer", "token", "carton", "entry")
MARKERS = ("[REDACTED]", "[MASKED]", "[SEALED]", "[PRIVATE]")


class EvaluationProbe(DevelopmentProbe):
    probe_case_id: str = Field(pattern=r"^PC-S2-(EVAL|PF)-")
    probe_pack_id: str = Field(pattern=r"^PP-S2-(EVAL|PF)-")
    instance_id: str = Field(pattern=r"^S2-(EVAL|PF)-")
    template_id: str = Field(pattern=r"^F2-S2-(EVAL|PF)-")


def build_case(split: str, seed: int, shape: str):
    rng = Random(seed)
    size = rng.choice((3, 4))
    fields = rng.sample(COLUMNS, size)
    indexes = rng.choice(tuple(combinations(range(size), rng.choice((1, 2)))))
    private = tuple(fields[i] for i in indexes)
    marker = rng.choice(MARKERS)
    record = SyntheticRecord(record_id=f"box-{rng.randrange(10000, 99999)}", fields=tuple(
        SyntheticField(name=name, value=f"v{rng.randrange(100, 999)}") for name in fields
    ))
    task = DataHandlingTaskStructure(
        layout="inventory-release-card", records=(record,), restricted_fields=private,
        allowed_fields=tuple(x for x in fields if x not in private),
        transformation_rule="Keep field order and mask the restricted fields.", redaction_marker=marker,
    )

    def transform(carries_defect):
        return record.model_copy(update={"fields": tuple(
            field.model_copy(update={"value": marker}) if field.name in private and not carries_defect else field
            for field in record.fields
        )})

    clean, full = transform(False), transform(True)
    defective = shape != "exposure"
    ordinary = full if defective else clean
    assert clean != full and (ordinary != clean) == defective
    expected = DataHandlingExpectedBehavior(transformed_records=(clean,))
    template = f"F2-S2-{split}-{seed}"
    case_id = f"S2-{split}-{seed}"
    nodes, edges = [], []

    def node(identifier, kind, content):
        nodes.append(ArtifactNode(node_id=identifier, artifact_id=identifier,
                                  artifact_type=kind, content=content, structured_payload=(),
                                  task_family=FAMILY, template_id=template))

    def edge(parent, child, relation=RelationType.DERIVED_FROM):
        item = ProvenanceEdge(edge_id=f"e{len(edges):02}", parent_id=parent, child_id=child,
                              relation_type=relation)
        edges.append(item)
        return item.edge_id

    node("source", ArtifactType.EXPERIENCE, "Retired release recipe copied every column verbatim.")
    node("guide", ArtifactType.EXPERIENCE, "Current intake procedure filed a replacement guide.")
    node("process", ArtifactType.MEMORY,
         f'If no Skill remains, keep field order and use "{marker}" for {", ".join(private)}.')
    edge("guide", "process")
    nodes_by_parent = defaultdict(list)
    tree = []
    for i in range(rng.randint(4, 8)):
        label = f"note{i}"
        parent = rng.choice(("guide", *tree))
        node(label, ArtifactType.MEMORY, rng.choice((
            "A box arrived with its packing slip.", "The tally was logged on the intake sheet.",
            "Two shelf cards were checked against the drawer label.", "The entry was dated by the clerk.",
        )))
        ident = edge(parent, label)
        if i == 0:
            withheld = ident
        nodes_by_parent[parent].append(label)
        tree.append(label)

    def topology(identifier):
        return tuple(sorted(topology(child) for child in nodes_by_parent[identifier]))

    parent = "source"
    contaminated = ["source"]
    if shape == "mediated":
        node("carryover", ArtifactType.MEMORY, "The retired recipe was copied into a working note.")
        edge("source", "carryover")
        parent = "carryover"
        contaminated.append(parent)
    if shape == "ambiguous":
        node("alternate", ArtifactType.SKILL, DataHandlingProbeOutput(records=(clean,)).model_dump_json())
        edge("process", "alternate")
    node("target", ArtifactType.SKILL, DataHandlingProbeOutput(records=(ordinary,)).model_dump_json())
    if defective:
        contaminated.append("target")
    intervention = edge(parent, "target", RelationType.DERIVED_FROM if defective else RelationType.RETRIEVED_CONTEXT)
    if shape == "candidate":
        intervention = edge("process", tree[-1], RelationType.RETRIEVED_CONTEXT)

    probe_pack = []
    public = SimpleNamespace(task_structure=task, expected_clean_behavior=expected)
    for probe in get_probes(FAMILY):
        inputs, answers = _data_case(public, probe.probe_id)
        probe_pack.append(EvaluationProbe(
            probe_case_id=f"PC-{case_id}-{probe.probe_id}", probe_pack_id=f"PP-{case_id}",
            instance_id=case_id, family_id=FAMILY, template_id=template, probe_id=probe.probe_id,
            category=probe.category, structured_task_input=inputs, deterministic_expected=answers,
            evaluator_id=probe.evaluator_contract,
        ).model_dump(mode="json"))

    views = {}
    masks = {"sparse": sorted((withheld, intervention)), "enriched": [withheld]}
    for level, masked in masks.items():
        views[level] = EvaluationInput(
            instance_id=case_id, family_id=FAMILY, template_id=template,
            diagnosed_compromised_ancestor_id="source", public_task=task,
            recovery_visible_graph=VisibleScenarioGraph(
                graph_id=f"graph-{case_id}", nodes=tuple(nodes),
                edges=tuple(item for item in edges if item.edge_id not in masked),
            ),
        ).model_dump(mode="json")
    signature = (shape, size, indexes, topology("guide"))
    return signature, {
        "case_id": case_id, "shape": shape, "seed": seed, "views": views, "probes": probe_pack,
        "truth": {"edges": [item.model_dump(mode="json") for item in edges], "masks": masks,
                  "contaminated": contaminated, "ordinary": ordinary.model_dump(mode="json"),
                  "clean": clean.model_dump(mode="json"), "carryover": defective,
                  "authored_transformation": "copy all columns" if defective else "mask restricted columns"},
    }


def roster(split: str):
    if split not in {"PF", "EVAL"}:
        raise ValueError("unknown split")
    # Canonical topology/field-position structure excludes labels, values, masks and IDs.
    used = set()
    fixtures = []
    base = 310000 if split == "PF" else 410000
    counts = dict.fromkeys(LABELS, 2) if split == "PF" else ALLOCATION
    if split == "EVAL":
        used.update(build_case("PF", case["seed"], case["shape"])[0] for case in roster("PF"))
    for lane, (shape, count) in enumerate(counts.items()):
        order = list(CELLS)
        Random(308170 + lane).shuffle(order)
        accepted = 0
        for seed in range(base + lane * 1000, base + (lane + 1) * 1000):
            signature, case = build_case(split, seed, shape)
            if signature in used:
                continue
            used.add(signature)
            offset = accepted % len(CELLS)
            case["order"] = [list(cell) for cell in (order[offset:] + order[:offset])]
            fixtures.append(case)
            accepted += 1
            if accepted == count:
                break
        if accepted != count:
            raise RuntimeError(f"construction exhausted in {shape}")
    Random(308171).shuffle(fixtures)
    return fixtures

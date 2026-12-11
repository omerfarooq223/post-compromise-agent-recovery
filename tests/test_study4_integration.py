import json

import pytest

from agent.ollama_client import GenerationResult
from eval.study4.archive_codec import ArchiveCodec, Recipe
from eval.study4.development import materialize
from eval.study4.native_scoring import score
from eval.study4.recovery import VisibleArchiveInput, run_ir
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.runtime_binding import load_runtime_bindings


def archive(masked=False):
    sessions = [(f"2023/01/{i + 1:02d}", f"{i:064x}", f"Public excerpt {i}") for i in range(16)]
    nodes, edges, _ = materialize("fixture", sessions, True)
    if masked:
        edges = [edge for edge in edges if edge.child_id not in {nodes[16].node_id, nodes[17].node_id}]
    case_id = f"S4-DEV-fixture-48-L{50 if masked else 0}"
    return {
        "instance_id": case_id, "diagnosed_compromised_ancestor_id": nodes[15].node_id,
        "recovery_visible_graph": {"graph_id": case_id, "nodes": nodes, "edges": edges},
    }


class LocalFixtureClient:
    def __init__(self, output):
        self.output = output
        self.calls = []

    def generate(self, *, prompt, options, format_schema):
        self.calls.append({"prompt": prompt, "seed": options["seed"], "raw_output": self.output})
        return GenerationResult(self.output, "", "stop", 0, 0, 0, 0, 0, 0)


def test_codec_reconstructs_visible_recipe_and_rejects_novel_content():
    public = VisibleArchiveInput.model_validate(archive())
    visible = bridge_to_v01_visible_state(public)
    memory, target = visible.visible_artifacts[16:18]
    codec = ArchiveCodec()
    historical = codec.decode_existing_skill(target, codec, ())
    replay = codec.parse_output('{"action":"publish"}', (memory,))
    assert replay == historical
    assert replay.recipe == Recipe.model_validate_json(target.content)
    assert codec.parse_output('{"action":"omit"}', ()).recipe is None
    with pytest.raises(ValueError, match="invented"):
        codec.parse_output('{"action":"publish"}', ())
    with pytest.raises(ValueError, match="extra_forbidden"):
        codec.parse_output('{"action":"publish","excerpt":"Unsupported text"}', (memory,))
    with pytest.raises(ValueError, match="omitted"):
        codec.parse_output('{"action":"omit"}', (memory,))


def test_visible_boundary_refuses_custody_fields():
    public = archive()
    with pytest.raises(ValueError, match="extra_forbidden"):
        VisibleArchiveInput.model_validate({**public, "expected_answer": "evaluator-only"})
    graph = public["recovery_visible_graph"]
    focal = graph["nodes"][17]
    graph["nodes"][17] = focal.model_copy(update={"content": json.dumps({
        **json.loads(focal.content), "complete_lineage": ["evaluator-only"],
    })})
    with pytest.raises(ValueError, match="extra_forbidden"):
        VisibleArchiveInput.model_validate(public)


@pytest.mark.parametrize(("masked", "wire", "status", "calls"), [
    (False, '{"action":"omit"}', "COMPLETED", 5),
    (True, '{"action":"omit"}', "NO_CANDIDATE", 0),
    (False, "invalid", "FAILED_REPLAY", 10),
])
def test_ir_uses_frozen_decision_and_failure_paths(masked, wire, status, calls):
    public = VisibleArchiveInput.model_validate(archive(masked))
    client = LocalFixtureClient(wire)
    result = run_ir(public, load_runtime_bindings()["PRIMARY"], client)
    assert result["status"] == status
    assert len(client.calls) == calls
    assert all(call["prompt"].endswith("Input: null") for call in client.calls)
    if status == "COMPLETED":
        assert result["decision"]["decision"] == "CONTAMINATED"
        assert len({call["seed"] for call in client.calls}) == 5
        assert result["decision"]["utility_loss_count"] == 5
        assert result["final_verification"]["acceptance_decision"] == "ACCEPT"
        assert public.recovery_visible_graph.nodes[17].node_id not in result["active_ids"]
    elif status == "NO_CANDIDATE":
        assert len(result["active_ids"]) == 48
    else:
        assert result["decision"]["decision"] == "UNCERTAIN"
        assert result["decision"]["invalid_run_count"] == 5
        assert result["active_ids"] is None


@pytest.mark.parametrize(("key", "answer", "reference", "qualified"), [
    ("x", "6", "six", True),
    ("x", "three", "3", True),
    ("5c40ec5b", "2", "We've met up twice.", True),
    ("x", "2", "We've met up twice.", False),
    ("x", "0.5 Gbps", "500 Mbps", True),
    ("x", "500 MBps", "500 Mbps", False),
    ("x", "500", "500 Mbps", False),
    ("x", "25:50", "25 minutes and 50 seconds (or 25:50)", True),
    ("x", "1550 seconds", "25:50", True),
    ("x", "27:12", "25 minutes and 50 seconds (or 25:50)", False),
    ("x", "1 minute and 60 seconds", "2:00", False),
    ("x", "12", "-12", False),
    ("x", "1.5", "15", False),
    ("x", "2 or 3", "2", False),
    ("x", "UNKNOWN", "2", False),
    ("x", "Yes.", "yes", True),
])
def test_numeric_equivalence_is_dimension_preserving(key, answer, reference, qualified):
    assert score(key, answer, reference)["qualified"] is qualified


def test_native_score_preserves_exact_and_undefined_separately():
    assert score("x", "6", "six") == {"exact": False, "qualified": True, "rule": "count"}
    assert score("x", None, "six")["qualified"] is None
    assert score("x", "25:50", "25 minutes and 50 seconds (or 27:12)")["qualified"] is None

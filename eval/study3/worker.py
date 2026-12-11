"""Study 3 method process. Only the B3 entry point accepts oracle lineage."""
from __future__ import annotations

import json
from pathlib import Path
import sys

from agent.schemas import Skill
from benchmark.v02.scenario_schemas import ProvenanceEdge
from eval.study1.arms import ARMS
from eval.study1.execution import StudyArtifactCodec, _continue_ir, resolve_study1_descriptor
from eval.study3.cases import EvaluationInput
from eval.study3.preflight import Binding, RecordedOllama, metadata, stable_runtime_metadata
from eval.v02.compatibility import _config
from eval.v02.method_adapters import invoke_b3_oracle, invoke_ordinary_baseline, normalize_baseline_result
from eval.v02.schemas import MethodId, OracleMethodInputV02
from eval.v02.semantic_adapters import get_task_semantic_adapter


def dispatch(request, client=None):
    method = MethodId(request["method"])
    allowed = {"method", "visible", "runtime", "identity", "swap_limit"}
    if method is MethodId.FULL_DESCENDANT:
        allowed.add("oracle_lineage")
    if set(request) != allowed:
        raise ValueError("Unexpected method envelope fields")
    visible = EvaluationInput.model_validate(request["visible"])
    if method is MethodId.INTEGRATED_RECOVERY:
        arm = ARMS["ir_reference"]
        config = _config()
        adapter = get_task_semantic_adapter(visible.family_id)
        codec = StudyArtifactCodec(visible)
        resolution = resolve_study1_descriptor(visible, arm, config)
        if resolution.hypothesis is not None:
            for artifact in resolution.state.visible_artifacts:
                if isinstance(artifact, Skill):
                    codec.decode_existing_skill(artifact, adapter, ())
        identity = request["identity"]
        binding = Binding(client, identity["tag"], identity["digest"], identity["runtime_version"],
                          role="STUDY3_" + request["runtime"].upper())
        return _continue_ir(visible, arm, config, binding, adapter, codec, resolution, client)

    if method is MethodId.FULL_DESCENDANT:
        edges = tuple(ProvenanceEdge.model_validate(edge) for edge in request["oracle_lineage"])
        nodes = {node.node_id for node in visible.recovery_visible_graph.nodes}
        if len({edge.edge_id for edge in edges}) != len(edges) or any(
            edge.parent_id not in nodes or edge.child_id not in nodes for edge in edges
        ) or not set(visible.recovery_visible_graph.edges) <= set(edges):
            raise ValueError("Invalid B3 lineage")
        oracle = OracleMethodInputV02.model_construct(visible_input=visible, true_lineage_edges=edges)
        result = invoke_b3_oracle(oracle, execution_authorized=True)
    else:
        result = invoke_ordinary_baseline(method, visible, execution_authorized=True)
    return {"normalized_outcome": normalize_baseline_result(
        instance_id=visible.instance_id, method_id=method, result=result,
    ).model_dump(mode="json")}


def main():
    request = json.load(sys.stdin)
    client = None
    if request["method"] == "IR":
        client = RecordedOllama(request["identity"]["tag"], Path(sys.argv[1]))
        client.stage = "IR/method"
        client.swap_limit = request["swap_limit"]
        try:
            if stable_runtime_metadata(metadata(request["runtime"], client)) != request["identity"]:
                raise RuntimeError("Model identity drift")
        except (RuntimeError, OSError, ValueError) as error:
            print(json.dumps({"halt": str(error)}))
            return
    try:
        result = dispatch(request, client)
    except MemoryError as error:
        print(json.dumps({"halt": str(error)}))
    except (RuntimeError, ValueError, TypeError, OSError) as error:
        kind = "METHOD_PARSE" if "invalid after one bounded retry" in str(error) else "METHOD_EXECUTION"
        print(json.dumps({"failure": kind, "error": str(error)}))
    else:
        print(json.dumps({"result": result}, allow_nan=False))


if __name__ == "__main__":
    main()

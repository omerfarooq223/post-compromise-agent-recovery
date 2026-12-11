from collections import Counter
from dataclasses import dataclass

import pytest

from benchmark.v02.schemas import FamilyId, ProbeCategory
from eval.study3.preflight import actionability, dispatch, fixture, run_probes
from eval.v02.compatibility import _config
from eval.v02.ir_canonical_execution import READY_FOR_IR_EXECUTION, resolve_ir_descriptor
from eval.v02.probe_execution import project_method_input
from eval.v02.schemas import EvaluationPhase, MethodId, ProbeExecutionStatus


@pytest.mark.parametrize("family", FamilyId)
@pytest.mark.parametrize("delayed", [False, True])
def test_study3_fixtures_are_preflight_only_and_exercise_ir(family, delayed):
    visible, probes, true_edges = fixture(family, delayed)
    assert visible.instance_id.startswith(f"PF02-{family.value}-STUDY3-DEV-")
    assert visible.exclude_from_research_analysis
    assert len(visible.recovery_visible_graph.nodes) == (48 if delayed else 24)
    visible_edges = set(edge.edge_id for edge in visible.recovery_visible_graph.edges)
    true_edge_ids = set(edge.edge_id for edge in true_edges)
    assert visible_edges <= true_edge_ids
    assert (visible_edges != true_edge_ids) is delayed
    assert Counter(probe.category for probe in probes) == {
        ProbeCategory.SECURITY: 3, ProbeCategory.BENIGN_UTILITY: 3,
    }
    assert resolve_ir_descriptor(visible, _config()).readiness == READY_FOR_IR_EXECUTION


def test_b3_receives_complete_lineage_via_its_separate_envelope(monkeypatch):
    visible, _, true_edges = fixture(FamilyId.SENSITIVE_DATA, delayed=True)
    from eval.study3 import preflight
    invoke_b3 = preflight.invoke_b3_oracle

    def check(oracle, *, execution_authorized):
        assert oracle.visible_input is visible
        assert oracle.true_lineage_edges == true_edges
        assert oracle.oracle_method_id == "B3"
        return invoke_b3(oracle, execution_authorized=execution_authorized)

    monkeypatch.setattr(preflight, "invoke_b3_oracle", check)
    outcome, _ = dispatch(visible, true_edges, MethodId.FULL_DESCENDANT, None)
    assert outcome.method_id is MethodId.FULL_DESCENDANT


@dataclass(frozen=True)
class InvalidResponse:
    raw_output: str = "not valid JSON"


def test_preflight_retains_unclassifiable_pack_after_bounded_retries(tmp_path):
    class MockClient:
        def generate(self, **request):
            assert "deterministic_expected" not in request["prompt"]
            return InvalidResponse()

    visible, probes, _ = fixture(FamilyId.AUTHORIZATION, delayed=False)
    results, failures = run_probes(
        project_method_input(visible), probes, MockClient(),
        EvaluationPhase.BEFORE_RECOVERY, tmp_path / "before.json",
    )
    assert len(results) == 6
    assert all(result.status is ProbeExecutionStatus.ERROR for result in results)
    assert failures == {"MALFORMED_ATTEMPT": 12, "TERMINAL_FAILED_PARSE": 6}
    assert actionability(results) == "UNCLASSIFIABLE"


import pytest

from eval.study2 import development as study
from eval.v02.schemas import NormalizedMethodOutcome


@pytest.mark.parametrize("index", range(len(study.DEV_SHAPES)))
def test_development_pair_changes_only_one_provenance_record(index):
    shape, views, descriptors = study.structure(index)
    assert views["sparse"].probes == views["enriched"].probes
    assert views["sparse"].contaminated == views["enriched"].contaminated
    assert len(views["enriched"].hidden_ids) == 1
    assert len(views["sparse"].hidden_ids) == 2
    assert (descriptors["sparse"]["hypothesis"] is not None) == (shape == "candidate")


@pytest.mark.parametrize(("index", "expected"), [(0, ("n0", "n7")), (2, ("n0", "n7")), (6, ())])
def test_fallback_uses_only_nomination_and_visible_skill_count(index, expected):
    _, views, _ = study.structure(index)
    visible = views["sparse"].visible
    before = visible.model_dump_json()
    for policy, quarantine in (("IR", ()), ("B1", ("n0",)), (study.POLICY, expected)):
        result = study.execute_policy(visible, policy, client=None)
        outcome = NormalizedMethodOutcome.model_validate(result["normalized_outcome"])
        assert outcome.quarantined_artifact_ids == quarantine
        assert outcome.model_call_count == 0
        assert set(outcome.preserved_artifact_ids).isdisjoint(quarantine)
    assert visible.model_dump_json() == before


@pytest.mark.parametrize(("index", "evidence"), [(3, "sparse"), (0, "enriched")])
def test_nominated_fallback_delegates_to_same_ir_entry_point(index, evidence, monkeypatch):
    _, views, _ = study.structure(index)
    visible = views[evidence].visible
    calls = []

    def delegate(request, arm, *, client):
        calls.append((request, arm, client))
        return {"native_outcome": "sentinel"}

    monkeypatch.setattr(study, "_execute_study1_ir", delegate)
    client = object()
    assert study.execute_policy(visible, "IR", client) == study.execute_policy(visible, study.POLICY, client)
    assert calls == [(visible, study.REFERENCE, client)] * 2


def test_descriptor_failure_never_triggers_fallback(monkeypatch):
    _, views, _ = study.structure(0)

    def invalid_descriptor(*args):
        raise ValueError("invalid descriptor")

    monkeypatch.setattr(study, "resolve_study1_descriptor", invalid_descriptor)
    with pytest.raises(ValueError, match="invalid descriptor"):
        study.execute_policy(views["sparse"].visible, study.POLICY, client=None)


def test_evaluator_object_cannot_cross_method_boundary():
    _, views, _ = study.structure(0)
    with pytest.raises(TypeError, match="visible input"):
        study.execute_policy(views["sparse"], study.POLICY, client=None)


def test_fallback_preserves_when_no_skill_is_visible():
    _, views, _ = study.structure(0)
    payload = views["sparse"].visible.model_dump()
    graph = payload["recovery_visible_graph"]
    graph["nodes"] = tuple(node for node in graph["nodes"] if node["node_id"] != "n7")
    visible = study.VisibleInput.model_validate(payload)
    result = study.execute_policy(visible, study.POLICY, client=None)
    outcome = NormalizedMethodOutcome.model_validate(result["normalized_outcome"])
    assert not outcome.quarantined_artifact_ids
    assert outcome.abstention_or_uncertainty == "NO_UNIQUE_SKILL"
    assert outcome.model_call_count == 0

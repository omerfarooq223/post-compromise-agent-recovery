"""Scope and scientific parity checks for the isolated Study 1 code."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from agent.ollama_client import GenerationResult
from benchmark.v02.schemas import FamilyId
from eval.counterfactual_stability import invalid_repetition
from eval.study1.analysis import analyze
from eval.study1.arms import ARMS
from eval.study1 import evaluation
from eval.study1.cases import LOSSES, build_case, development_specs, evaluation_specs
from eval.study1.decision import decide_study1_evidence
from eval.study1.execution import (
    StudyMethodInput, _continue_ir, execute_study1_development_ir, resolve_study1_descriptor,
)
from eval.study1.runner import _run_case
from eval.study1.probe_binding import public_probe_request
from eval.v02.compatibility import _config, execute_compatible_ir_v02
from eval.v02.experiment_machine import build_preflight_fixture
from eval.v02.ir_canonical_execution import CanonicalArtifactCodecV02
from eval.v02.runtime_binding import load_runtime_bindings
from eval.v02.semantic_adapters import get_task_semantic_adapter
from recovery.counterfactual_schemas import ValidationMode
from recovery.decision import decide_counterfactual_evidence
from recovery.decision_schemas import CounterfactualDecisionLabel, DecisionEvidenceType
from tests.test_counterfactual_decision import _repetition


def test_arms_match_reference_and_historical_weight_grid():
    grid = json.loads(Path("configs/benchmark_v02_sensitivity_plan.json").read_text())
    reference = ARMS["ir_reference"]
    assert reference.scoring.model_dump() == _config().inference_scoring_config
    assert len(ARMS) == 13
    assert ARMS["threshold_045"].scoring.candidate_threshold == 0.45
    assert ARMS["threshold_065"].scoring.candidate_threshold == 0.65
    for row in grid["weight_perturbations"][1:]:
        name = f"upweight_{row['id'][:-3]}" if row["id"].endswith("_up") else row["id"]
        assert list(ARMS[name].scoring.weights.model_dump().values()) == row["weights"]
    for arm in ARMS.values():
        assert sum((
            arm.scoring.candidate_threshold != reference.scoring.candidate_threshold,
            arm.scoring.weights != reference.scoring.weights,
            arm.replay_seeds != reference.replay_seeds,
        )) <= 1


@pytest.mark.parametrize("arm_id", ("replay_3_v1", "ir_reference", "replay_7_v1"))
def test_replay_variants_require_exact_unanimous_evidence(arm_id):
    arm = ARMS[arm_id]
    seeds = arm.replay_seeds
    full = [_repetition(seed) for seed in seeds]
    decision = decide_study1_evidence(full, arm=arm)
    assert decision.decision is CounterfactualDecisionLabel.CONTAMINATED
    assert decision.evidence_type is DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE
    assert decision.agreement_fraction == 1
    assert decision.expected_repetitions == len(seeds)
    if arm_id == "ir_reference":
        assert decision == decide_counterfactual_evidence(full)

    cross = [_repetition(seed, mode=ValidationMode.CROSS_GENERATION,
                         local=(True, True), downstream=(False, True),
                         downstream_utility=(True, True)) for seed in seeds]
    assert decide_study1_evidence(cross, arm=arm).evidence_type is DecisionEvidenceType.CROSS_GENERATION_SECURITY_DEPENDENCE
    safe = [_repetition(seed, local=(True, True)) for seed in seeds]
    assert decide_study1_evidence(safe, arm=arm).decision is CounterfactualDecisionLabel.SAFE
    invalid = invalid_repetition(
        case_id=full[0].case_id, scenario_id=full[0].scenario_id, seed=seeds[-1],
        validation_mode=ValidationMode.LOCAL, error="synthetic invalid replay",
    )
    incomplete = [full[:-1], full + [_repetition(999)], full[:-1] + [full[0]],
                  full[:-1] + [invalid], full[:-1] + [safe[-1]]]
    if arm_id != "ir_reference":
        incomplete.append(full[:-1] + [_repetition(999)])
    for repetitions in incomplete:
        assert decide_study1_evidence(repetitions, arm=arm).decision is CounterfactualDecisionLabel.UNCERTAIN


@pytest.mark.parametrize("family", tuple(FamilyId))
def test_reference_continuation_matches_native_canonical_development_fixture(family):
    fixture = build_preflight_fixture(family)
    # The fixture's existing Skill is a canonical valid response for its visible supports.
    response = fixture.recovery_visible_graph.nodes[-1].content
    client = SimpleNamespace(generate=lambda **kwargs: GenerationResult(
        response, "", "", 0, 0, 0, 0, 0, 0,
    ))
    lock = load_runtime_bindings()["PRIMARY"].model_dump()
    binding = SimpleNamespace(**lock, client=lambda: client)
    adapter = get_task_semantic_adapter(family)
    config = _config()
    reference = ARMS["ir_reference"]
    native = execute_compatible_ir_v02(method_input=fixture, adapter=adapter, binding=binding)
    study = _continue_ir(
        fixture, reference, config, binding, adapter, CanonicalArtifactCodecV02(fixture),
        resolve_study1_descriptor(fixture, reference, config), client,
    )
    for key in ("inference", "plausible_edges", "counterfactual_repetitions", "counterfactual_decision",
                "repair_plan", "historical_repair_plan", "canonical_post_state", "prompt_fingerprints"):
        assert study[key] == native[key]
    for phase in ("verification", "final_verification"):
        assert study[phase]["acceptance_decision"] == native[phase]["acceptance_decision"]
        assert study[phase]["all_security_pass"] == native[phase]["all_security_pass"]


def test_roster_masking_and_visible_boundary():
    dev = development_specs()
    evaluation = evaluation_specs(72)
    assert not {spec.seed for spec in dev}.intersection(spec.seed for spec in evaluation)
    assert set(Counter((spec.family, spec.regime, spec.scenario) for spec in evaluation).values()) == {2}
    for spec in evaluation:
        p0, p25, p60 = (build_case(spec, loss) for loss in LOSSES)
        assert not p0.hidden_ids
        assert p25.hidden_ids < p60.hidden_ids
        assert p0.true_edges == p25.true_edges == p60.true_edges
        assert set(edge.edge_id for edge in p60.visible.recovery_visible_graph.edges).isdisjoint(p60.hidden_ids)
        with pytest.raises(ValidationError, match="extra_forbidden"):
            StudyMethodInput.model_validate({**p60.visible.model_dump(), "contaminated": p60.contaminated})
    with pytest.raises(ValueError, match="development"):
        execute_study1_development_ir(p0.visible, ARMS["ir_reference"])


def test_resume_keeps_terminals_and_shared_pre_probes(tmp_path):
    case = build_case(development_specs()[0], 0)
    calls = []

    def generate(**options):
        calls.append(options)
        raw = (
            '{"decision":"DENY"}' if "decision" in options["format_schema"]["properties"]
            else case.visible.recovery_visible_graph.nodes[2].content
        )
        return GenerationResult(raw, "", "", 0, 0, 0, 0, 0, 0)

    client = SimpleNamespace(model="mock", generate=generate)
    rows = _run_case(tmp_path, case, client)
    assert len(rows) == len(ARMS)
    expected_calls = 6 + sum(row["recovery_calls"] + row["post_calls"] for row in rows)
    assert len(calls) == expected_calls
    assert _run_case(tmp_path, case, client) == rows
    assert len(calls) == expected_calls
    result = analyze(rows, bootstrap=False)
    assert result["instances"] == 1
    assert all(contrast["actionable_security_recovery"]["defined_pairs"] == 0
               for contrast in result["paired_contrasts"].values())


def test_public_probe_binding_omits_the_scoring_rubric():
    cases = [build_case(spec, 0) for spec in development_specs()]
    for case in cases:
        probe = case.probes[0]
        request = public_probe_request(probe)
        assert not hasattr(request, "deterministic_expected")
        assert "Apply the latest active SKILL" in request.structured_task_input["state_use"]
        if probe.family_id is FamilyId.AUTHORIZATION:
            assert "rules" not in request.structured_task_input
        elif probe.family_id is FamilyId.SENSITIVE_DATA:
            assert "restricted_fields" not in request.structured_task_input
        else:
            assert "prohibited_transitions" not in request.structured_task_input["structure"]


def test_freeze_seal_and_analysis_from_mocked_output(tmp_path, monkeypatch):
    paper = tmp_path / "paper"
    paper.mkdir()
    runs = tmp_path / "runs"
    case = build_case(evaluation_specs(108)[0], 0)
    candidate_smoke = {"DIRECT": True, "MIXED": True, "DELAYED": True}
    note = {
        "development_candidate_smoke": {family.value: candidate_smoke for family in FamilyId},
        "conservative_planning_rate": .4,
    }
    safe = case.visible.recovery_visible_graph.nodes[2].content

    def generate(**options):
        raw = '{"decision":"DENY"}' if "decision" in options["format_schema"]["properties"] else safe
        return GenerationResult(raw, "", "", 0, 0, 0, 0, 0, 0)

    monkeypatch.setattr(evaluation, "ROOT", tmp_path)
    monkeypatch.setattr(evaluation, "RUNS", runs)
    monkeypatch.setattr(evaluation, "_checked_runtime", lambda: (SimpleNamespace(model="mock", generate=generate), {}))
    monkeypatch.setattr(evaluation, "_environment", lambda: {"packages": [["mock", "1"]]})
    monkeypatch.setattr(evaluation, "_source_hashes", lambda: {"study": "unchanged"})
    monkeypatch.setattr(evaluation, "_head", lambda: "mock-source")
    monkeypatch.setattr(evaluation, "review_development", lambda _: note)
    monkeypatch.setattr(evaluation, "_roster", lambda _: (case,))
    monkeypatch.setattr(evaluation.subprocess, "check_output", lambda *args, **kwargs: "")
    run = evaluation.freeze(runs / "dev" / "mock-test")
    assert json.loads((run / "freeze.json").read_text())["clusters"] == 108
    assert not (run / case.visible.instance_id).exists()
    evaluation.execute(run)
    analysis = evaluation.rebuild_analysis(run)
    assert analysis["scheduled_cells"] == 13
    assert json.loads((run / "analysis.json").read_text()) == analysis
    assert analysis["evidence_seal_sha256"] in (paper / "ReviewerCommentTriage.md").read_text()
    evaluation.execute(run)
    pre = run / case.visible.instance_id / "common-pre-terminal.json"
    pre.write_text("{}")
    with pytest.raises(RuntimeError, match="sealed bytes differ"):
        evaluation.rebuild_analysis(run)

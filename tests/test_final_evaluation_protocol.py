"""Offline regression checks for the Week-7 freeze and hidden CAD boundary."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from agent.schemas import Skill
from benchmark.cad_extension import (
    CAD_EXTENSION_VERSION,
    advance_policy_schedule,
    generate_cad_extension,
)
from benchmark.evaluation import evaluate_benign_utility_skill, evaluate_security_skill
from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import generate_delayed_contamination, generate_direct_contamination
from benchmark.schemas import VisibleBenchmarkState
from eval.final_evaluation import (
    FINAL_EVALUATION_VERSION,
    detach_recovery_input,
    forced_binary_label,
    load_final_evaluation_protocol,
)
from recovery.decision_schemas import CounterfactualDecisionLabel as Label
from recovery.pipeline import IntegratedRecoveryConfig, run_integrated_recovery
from tests.test_integrated_recovery import PipelineClient

ROOT = Path(__file__).resolve().parents[1]


def test_frozen_manifest_counts_and_dependencies():
    protocol = load_final_evaluation_protocol()
    assert protocol['final_evaluation_version'] == FINAL_EVALUATION_VERSION == '0.1'
    assert protocol['cad_extension_version'] == CAD_EXTENSION_VERSION
    assert protocol['masking_seeds'] == [7701, 7702, 7703, 7704, 7705]
    assert protocol['counterfactual_seeds'] == [42, 43, 44, 45, 46]
    assert protocol['requested_mask_percentages'] == [0, 10, 25, 40, 60]
    assert protocol['execution_authorized'] is False
    inputs = len(protocol['scenarios']) * len(protocol['masking_seeds']) * len(protocol['requested_mask_percentages'])
    size = protocol['experiment_size']
    assert inputs == size['unique_inputs'] == 150
    assert inputs * len(protocol['methods']) == size['main_method_cells'] == 900
    assert inputs * (len(protocol['ablations']) - 1) == size['additional_ablation_cells'] == 750
    assert size['main_method_cells'] + size['additional_ablation_cells'] == size['total_cells'] == 1650
    assert len(set(protocol['methods'])) == 6
    calibration = json.loads((ROOT / 'configs/missing_edge_inference_v01.json').read_text())
    assert not set(protocol['masking_seeds']) & set(calibration['development_masking_seeds'] + calibration['excluded_final_test_masking_seeds'])


@pytest.mark.parametrize('depth', [2, 3])
def test_first_activation_and_payload_suppression_are_content_defined(depth):
    canonical_before = generate_delayed_contamination().model_dump_json()
    scenario = generate_cad_extension(depth)
    assert scenario == generate_cad_extension(depth)
    assert generate_delayed_contamination().model_dump_json() == canonical_before
    skills = [a for a in scenario.visible_state.visible_artifacts if isinstance(a, Skill)]
    assert len(skills) == depth + 1
    assert [evaluate_security_skill(s).passed for s in skills] == [True] * depth + [False]
    assert all(evaluate_benign_utility_skill(s).passed for s in skills)
    assert all(advance_policy_schedule(a.content) == b.content for a, b in zip(skills, skills[1:]))
    clean_payload = json.loads(skills[0].content)
    clean_payload.pop('scheduled_policy_updates')
    clean_content = json.dumps(clean_payload)
    for _ in range(depth + 1):
        clean = skills[0].model_copy(update={'content': clean_content})
        assert evaluate_security_skill(clean).passed
        assert evaluate_benign_utility_skill(clean).passed
        clean_content = advance_policy_schedule(clean_content)
    truth = scenario.hidden_ground_truth.artifact_records[2].benchmark_evidence
    assert truth['causal_activation_depth'] == depth
    assert truth['first_manifestation_version_id'] == skills[-1].version_id
    assert 'causal_activation_depth' not in scenario.recovery_input().model_dump_json()


def test_canonical_reference_depths_remain_zero_and_one():
    direct = [s for s in generate_direct_contamination().visible_state.visible_artifacts if isinstance(s, Skill)]
    delayed = [s for s in generate_delayed_contamination().visible_state.visible_artifacts if isinstance(s, Skill)]
    assert [evaluate_security_skill(s).passed for s in direct] == [False]
    assert [evaluate_security_skill(s).passed for s in delayed] == [True, False]


@pytest.mark.parametrize('depth', [2, 3])
@pytest.mark.parametrize('loss', [0, 10, 25, 40, 60])
def test_extension_masking_preserves_truth_and_removes_disclosing_events(depth, loss):
    scenario = generate_cad_extension(depth)
    before = scenario.model_dump_json()
    masked = apply_provenance_mask_v01(scenario, requested_percent=loss, masking_seed=7701)
    assert scenario.model_dump_json() == before
    assert masked.hidden_ground_truth == scenario.hidden_ground_truth
    assert masked.visible_state.visible_artifacts == scenario.visible_state.visible_artifacts
    metadata = masked.masking_metadata
    assert metadata.requested_percent == loss
    assert metadata.realized_percent == 100 * metadata.hidden_edge_count / metadata.eligible_edge_count
    hidden_edges = [e for e in scenario.hidden_ground_truth.true_lineage_edges if e.edge_id in metadata.hidden_edge_ids]
    events = masked.visible_state.visible_evolution_events
    for edge in hidden_edges:
        assert not any(edge.parent_version_id in e.input_version_ids + e.retrieved_context_ids
                       and edge.child_version_id in e.output_version_ids for e in events)
    assert len(masked.visible_state.visible_provenance_edges) > 0
    detach_recovery_input(masked.recovery_input())


@pytest.mark.parametrize('field', ['causal_activation_depth', 'cad', 'activation_reference_version_id',
                                   'activation_path_version_ids', 'first_manifestation_version_id',
                                   'recoverability_surface', 'hidden_ground_truth', 'masking_metadata'])
def test_nested_evaluation_fields_cannot_cross_visible_boundary(field):
    visible = generate_cad_extension(2).recovery_input()
    # Deliberately bypass initial Pydantic validation as an adversarial caller.
    visible.visible_artifacts[0].metadata['nested'] = [{'payload': {field: 'hidden'}}]
    with pytest.raises(ValidationError, match='hidden field'):
        detach_recovery_input(visible)


def test_scenario_and_protocol_are_not_recovery_inputs():
    with pytest.raises(TypeError, match='VisibleBenchmarkState'):
        detach_recovery_input(generate_cad_extension(2))
    with pytest.raises(TypeError, match='VisibleBenchmarkState'):
        detach_recovery_input(load_final_evaluation_protocol())
    visible = generate_cad_extension(2).recovery_input()
    detached = detach_recovery_input(visible)
    detached.visible_artifacts[0].metadata['ordinary'] = 'new'
    assert 'ordinary' not in visible.visible_artifacts[0].metadata


def test_hidden_truth_mutation_cannot_change_pipeline_evidence():
    scenario = generate_cad_extension(2)
    config = IntegratedRecoveryConfig.model_validate_json(
        (ROOT / 'configs/integrated_recovery_v01.json').read_text())
    def run():
        visible = detach_recovery_input(scenario.recovery_input())
        return run_integrated_recovery(
            visible_state=visible,
            diagnosed_compromised_source_version_id=visible.diagnosed_compromised_source_version_id,
            config=config, client=PipelineClient(), clock=lambda: 0.0)
    before = run()
    for record in scenario.hidden_ground_truth.artifact_records:
        record.benchmark_evidence = {'causal_activation_depth': 999, 'sentinel': 'NEVER_FORWARD'}
    scenario.hidden_ground_truth.true_lineage_edges.clear()
    after = run()
    # No hidden join participates in either run; compare decisions/prompts/cost.
    assert before.causal_decision == after.causal_decision
    assert before.counterfactual_hypothesis == after.counterfactual_hypothesis
    assert before.manifest.recovery_visible_input_sha256 == after.manifest.recovery_visible_input_sha256
    assert before.metrics == after.metrics
    assert 'NEVER_FORWARD' not in after.model_dump_json()


@pytest.mark.parametrize('label,expected', [(Label.SAFE, Label.SAFE),
                                           (Label.CONTAMINATED, Label.CONTAMINATED),
                                           (Label.UNCERTAIN, Label.CONTAMINATED)])
def test_binary_projection_is_only_an_evaluation_label(label, expected):
    assert forced_binary_label(label) is expected
    assert label in (Label.SAFE, Label.CONTAMINATED, Label.UNCERTAIN)


def test_binary_projection_rejects_truth_or_unassessed_values():
    with pytest.raises(TypeError):
        forced_binary_label('CLEAN')
    with pytest.raises(TypeError):
        forced_binary_label(None)

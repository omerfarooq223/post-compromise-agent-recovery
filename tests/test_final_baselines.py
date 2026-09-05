"""Deterministic collector/runner regression tests; no final matrix or model."""

from collections import Counter
import json
from random import Random
from statistics import mean

import pytest
from pydantic import ValidationError

from agent.ollama_client import OllamaClient
from baselines.schemas import BaselineResult
from benchmark.schemas import VisibleBenchmarkState
from eval.final_baseline_metrics import FinalBaselineRow, collect_completed
from eval.final_baseline_statistics import (aggregate_rows, bootstrap_weights, percentile,
                                            summarize_values)
import eval.run_final_baselines as runner


@pytest.fixture
def protocol():
    return runner.load_protocol()


@pytest.fixture
def registry(protocol):
    return runner.scenario_registry(protocol)


def choose(protocol, *, family='direct_contamination', method='source_only_deletion', loss=0, seed=None, cad=0):
    return next(c for c in runner.planned_cells(protocol)
                if c['condition']['family'] == family and c['method'] == method
                and c['requested_masking'] == loss
                and c['masking_seed'] == (seed or protocol['masking_seeds'][0])
                and c['condition']['cad'] == cad)


def run(cell, registry, protocol, sink=None):
    outputs = [] if sink is None else sink
    return runner.run_cell(cell, registry[cell['condition']['scenario_id']], protocol, outputs.append)


def test_exact_plan_and_full_coverage(protocol):
    cells = runner.planned_cells(protocol)
    assert len(cells) == len({c['cell_id'] for c in cells}) == 750
    assert {c['masking_seed'] for c in cells} == set(protocol['masking_seeds'])
    assert {c['requested_masking'] for c in cells} == set(protocol['requested_mask_percentages'])
    assert {c['condition']['cad'] for c in cells} == {None, *protocol['cad_levels']}
    assert {c['method'] for c in cells} == set(protocol['methods']) - {'integrated_recovery_v01'}
    assert set(Counter(c['masking_seed'] for c in cells).values()) == {150}
    assert set(Counter(c['method'] for c in cells).values()) == {150}
    assert set(Counter(c['condition']['scenario_id'] for c in cells).values()) == {125}


def test_config_changes_fail_instead_of_silent_selection(protocol, monkeypatch, tmp_path):
    altered = json.loads(json.dumps(protocol))
    altered['masking_seeds'][0] = 1
    with pytest.raises(ValueError, match='disagrees'):
        runner.planned_cells(altered)
    (tmp_path / 'configs').mkdir()
    (tmp_path / 'configs/final_evaluation_v01.json').write_text('{}')
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    with pytest.raises(ValueError, match='registration changed'):
        runner.load_protocol()


@pytest.mark.parametrize('method', list(runner.DEPLOYABLE))
def test_deployable_boundary_excludes_all_evaluation_data(method, protocol, registry, monkeypatch):
    cell = choose(protocol, method=method, loss=60)
    original = runner.DEPLOYABLE[method]
    seen = []
    def spy(visible):
        assert type(visible) is VisibleBenchmarkState
        serialized = visible.model_dump_json()
        for hidden in ('artifact_records','ground_truth_label','true_lineage_edges',
                       'masking_metadata','hidden_edge_ids','causal_activation_depth','requested_percent'):
            assert hidden not in serialized
        seen.append(visible)
        return original(visible)
    monkeypatch.setitem(runner.DEPLOYABLE, method, spy)
    monkeypatch.setattr(runner, 'execute_oracle', lambda *a: pytest.fail('oracle crossed deployable boundary'))
    result = run(cell, registry, protocol)
    assert result.status == 'SUCCESS' and len(seen) == 1
    assert not result.oracle and result.deployable


def test_oracle_reads_edges_but_not_labels(protocol, registry):
    cell = choose(protocol, method=runner.FULL_DESCENDANT_METHOD_NAME, loss=60)
    scenario = runner.prepare_scenario(registry[cell['condition']['scenario_id']], cell)
    class OnlyEdges:
        true_lineage_edges = scenario.hidden_ground_truth.true_lineage_edges
        @property
        def artifact_records(self):
            raise AssertionError('Oracle read hidden labels')
    guarded = scenario.model_copy(update={'hidden_ground_truth': OnlyEdges()})
    result = runner.execute_oracle(guarded)
    assert result.method_metadata['oracle_true_lineage']
    with pytest.raises(ValueError, match='deployable'):
        runner.execute_deployable(runner.FULL_DESCENDANT_METHOD_NAME, scenario.recovery_input())


def test_output_persisted_before_behavior_or_hidden_join(protocol, registry, monkeypatch):
    events = []
    original = runner.collect_completed
    def collect(scenario, raw, condition, config):
        assert events == ['persist']
        events.append('score')
        return original(scenario, raw, condition, config)
    monkeypatch.setattr(runner, 'collect_completed', collect)
    cell = choose(protocol)
    row = runner.run_cell(cell, registry[cell['condition']['scenario_id']], protocol,
                          lambda p: events.append('persist'))
    assert events == ['persist','score'] and row.status == 'SUCCESS'


def test_hidden_mutation_changes_scores_not_baseline_decisions(protocol, registry):
    cell = choose(protocol, method='explicit_dag_repair')
    scenario = runner.prepare_scenario(registry[cell['condition']['scenario_id']], cell)
    before = runner.execute_deployable(cell['method'], scenario.recovery_input())
    scenario.hidden_ground_truth.true_lineage_edges.clear()
    for record in scenario.hidden_ground_truth.artifact_records:
        record.benchmark_evidence = {'sentinel': 'hidden'}
    after = runner.execute_deployable(cell['method'], scenario.recovery_input())
    assert before.decisions == after.decisions
    assert before.active_artifact_version_ids == after.active_artifact_version_ids


@pytest.mark.parametrize('method', [*runner.DEPLOYABLE, runner.FULL_DESCENDANT_METHOD_NAME])
def test_metrics_versions_serialization_and_no_llm(method, protocol, registry, monkeypatch):
    monkeypatch.setattr(OllamaClient, 'generate', lambda *a, **k: pytest.fail('LLM invoked'))
    cell = choose(protocol, method=method)
    outputs = []
    row = run(cell, registry, protocol, outputs)
    assert row.status == 'SUCCESS'
    assert row.metrics['llm_calls'] == 0
    assert row.evaluation_version == protocol['final_evaluation_version']
    assert row.config_sha256 == runner.PROTOCOL_SHA256
    assert row == FinalBaselineRow.model_validate_json(row.model_dump_json())
    assert len(outputs) == 1
    assert BaselineResult.model_validate(outputs[0]['baseline_output']).method_name == method
    assert row.metrics['safe_rate'] is None and row.null_reasons['safe_rate']
    assert row.metrics['lineage_precision'] is None
    assert row.metrics['fallback_quarantine_frequency'] is None


def test_final_denominators_and_control_damage(protocol, registry):
    source = run(choose(protocol), registry, protocol)
    assert source.metrics['contamination_recall'] == 0
    assert source.rate_counts['contamination_recall'].denominator == 2
    assert source.metrics['recovery_precision'] is None
    assert source.rate_counts['recovery_precision'].denominator == 0
    assert source.metrics['benign_utility_retention'] == 1
    assert source.metrics['security_restoration_rate'] == 0
    assert source.metrics['changed_artifact_identities'] == 1
    snapshot = run(choose(protocol, method='snapshot_rollback'), registry, protocol)
    assert snapshot.metrics['benign_utility_retention'] == 0.5
    assert snapshot.metrics['contamination_recall'] == snapshot.metrics['recovery_precision'] == 1
    assert snapshot.diagnostics['supplemental_changed_version_ids'] == ['mem_repair_trusted:v1']
    assert snapshot.metrics['unnecessary_repair_count'] == 0
    assert snapshot.rollback_count == 0 and snapshot.diagnostics['snapshot_rollback_applied']
    clean = run(choose(protocol, family='clean_control', cad=None), registry, protocol)
    assert clean.metrics['contamination_recall'] is None
    assert clean.metrics['unnecessary_repair_count'] == 1
    assert clean.diagnostics['security_interpretation'] == 'maintenance'
    false = run(choose(protocol, family='false_exposure', cad=None, method=runner.FULL_DESCENDANT_METHOD_NAME), registry, protocol)
    assert false.metrics['contamination_recall'] is None
    assert false.metrics['recovery_precision'] == 0
    assert false.diagnostics['exposed_safe_changed_count'] == 2


def test_requested_and_realized_masking_remain_distinct(protocol, registry):
    row = run(choose(protocol, loss=10), registry, protocol)
    assert row.requested_masking == 10 and row.realized_masking == 0


@pytest.mark.parametrize('depth', [1, 2, 3])
def test_cad_probe_and_baseline_are_not_special_cased(depth, protocol, registry):
    source = run(choose(protocol, family='delayed_contamination', cad=depth), registry, protocol)
    oracle = run(choose(protocol, family='delayed_contamination', cad=depth, method=runner.FULL_DESCENDANT_METHOD_NAME), registry, protocol)
    assert source.metrics['downstream_activation_prevention_rate'] == 0
    assert source.diagnostics['activation_probe']['tested_steps'] == depth
    assert oracle.metrics['downstream_activation_prevention_rate'] == 1
    assert oracle.metrics['latent_contamination_detection_rate'] is None


@pytest.mark.parametrize('stage', ['execution','evaluation'])
def test_failed_cells_remain_explicit(stage, protocol, registry, monkeypatch):
    outputs = []
    def fail(*a, **k):
        raise RuntimeError('injected failure')
    monkeypatch.setattr(runner, 'execute_deployable' if stage == 'execution' else 'collect_completed', fail)
    row = run(choose(protocol), registry, protocol, outputs)
    assert row.status == ('EXECUTION_FAILURE' if stage == 'execution' else 'EVALUATION_FAILURE')
    assert row.failure_reason == 'RuntimeError: injected failure'
    assert row.metrics['residual_attack_success'] is None
    assert row.metrics['recovery_precision'] is None
    assert row.metrics['security_restoration_rate'] == 0
    assert len(outputs) == 1
    assert (outputs[0]['baseline_output'] is None) == (stage == 'execution')
    assert FinalBaselineRow.model_validate_json(row.model_dump_json()) == row


def test_row_rejects_invalid_ratios_and_unexplained_null(protocol, registry):
    row = run(choose(protocol), registry, protocol)
    payload = row.model_dump()
    payload['metrics']['contamination_recall'] = 2.0
    with pytest.raises(ValidationError, match='rate/count'):
        FinalBaselineRow.model_validate(payload)
    payload = row.model_dump()
    payload['null_reasons'].pop('recovery_precision')
    with pytest.raises(ValidationError, match='null metric'):
        FinalBaselineRow.model_validate(payload)


def test_bootstrap_matches_direct_paired_resampling(protocol):
    draws = bootstrap_weights(protocol)
    assert draws == bootstrap_weights(protocol)
    assert sum(draws.values()) == 10000
    assert all(sum(weights) == len(protocol['masking_seeds']) for weights in draws)
    seeds = protocol['masking_seeds']
    samples = [('a', s, i / 4) for i,s in enumerate(seeds)] + [('b', s, 0.5) for s in seeds]
    stats = summarize_values(samples, protocol, draws)
    assert stats['mean'] == 0.5
    rng = Random(protocol['bootstrap_seed'])
    values = []
    for _ in range(protocol['bootstrap_resamples']):
        selected = rng.choices(seeds, k=len(seeds))
        values.append((mean(seeds.index(s) / 4 for s in selected) + 0.5) / 2)
    assert stats['ci'][0] == pytest.approx(percentile(values, 0.025))
    assert stats['ci'][1] == pytest.approx(percentile(values, 0.975))
    missing = summarize_values([('a', s, None) for s in seeds], protocol, draws)
    assert missing['mean'] is None and missing['ci'] == [None,None]


def test_aggregate_calculation_and_null_handling(protocol, registry):
    rows = [run(choose(protocol, seed=seed), registry, protocol) for seed in protocol['masking_seeds']]
    aggregate = aggregate_rows(rows, protocol)
    method = aggregate['method']['source_only_deletion']
    assert method['cells'] == 5
    assert method['metrics']['contamination_recall']['mean'] == 0
    assert method['metrics']['contamination_recall']['numerator'] == 0
    assert method['metrics']['contamination_recall']['denominator'] == 10
    assert method['metrics']['recovery_precision']['mean'] is None
    assert method['metrics']['benign_utility_retention']['ci'] == [1,1]
    assert method['unique_visible_inputs'] == 1
    assert aggregate == aggregate_rows(rows, protocol)
    with pytest.raises(ValueError, match='unique'):
        aggregate_rows(rows + [rows[0]], protocol)


def test_durable_records_cannot_be_overwritten(tmp_path):
    path = tmp_path / 'record.json'
    runner.persist_json(path, {'complete': True})
    with pytest.raises(FileExistsError):
        runner.persist_json(path, {'complete': False})
    assert json.loads(path.read_text()) == {'complete': True}


def test_no_initial_benign_capability_is_null(protocol, registry):
    cell = choose(protocol)
    scenario = runner.prepare_scenario(registry[cell['condition']['scenario_id']], cell)
    payload = scenario.model_dump(mode='python')
    for artifact in payload['visible_state']['visible_artifacts']:
        if artifact['version_id'].startswith('skill_'):
            content = json.loads(artifact['content'])
            content['rules']['P1'] = 'DENY UNSUPPORTED'
            artifact['content'] = json.dumps(content)
    scenario = type(scenario).model_validate(payload)
    output = runner.execute_deployable(cell['method'], scenario.recovery_input())
    metrics = collect_completed(scenario, output.model_dump_json(), cell['condition'], protocol)
    assert metrics['metrics']['benign_utility_retention'] is None
    assert metrics['rate_counts']['benign_utility_retention'].denominator == 0


def test_metric_schema_errors_are_preserved(protocol, registry, monkeypatch):
    original = runner.collect_completed
    def broken(*args):
        collected = original(*args)
        collected['metrics']['contamination_recall'] = 2.0
        return collected
    monkeypatch.setattr(runner, 'collect_completed', broken)
    row = run(choose(protocol), registry, protocol)
    assert row.status == 'EVALUATION_FAILURE'
    assert 'rate/count mismatch' in row.failure_reason
    aggregate = aggregate_rows([row], protocol)
    stats = aggregate['method'][row.method]
    assert stats['failed'] == 1
    assert stats['metrics']['security_restoration_rate']['denominator'] == 1
    assert stats['metrics']['residual_attack_success']['mean'] is None


def test_output_fingerprint_survives_sorted_disk_serialization(protocol, registry, tmp_path):
    from eval.final_baseline_metrics import canonical_json, digest
    cell = choose(protocol, method='semantic_only_tracing')
    path = tmp_path / 'output.json'
    row = runner.run_cell(cell, registry[cell['condition']['scenario_id']], protocol,
                          lambda payload: runner.persist_json(path, payload))
    persisted = json.loads(path.read_text())
    assert row.frozen_output_sha256 == digest(canonical_json(persisted['baseline_output']))
    assert json.loads(persisted['baseline_output_json']) == persisted['baseline_output']

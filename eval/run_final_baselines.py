"""Execute only the authorized final non-LLM baselines: python -m eval.run_final_baselines."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from functools import partial
import hashlib
from importlib.metadata import version
from itertools import product
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from time import perf_counter

from baselines.explicit_dag import EXPLICIT_DAG_METHOD_NAME, run_explicit_dag_repair
from baselines.full_descendant import FULL_DESCENDANT_METHOD_NAME, run_full_descendant_deletion
from baselines.semantic_only import SEMANTIC_ONLY_METHOD_NAME, run_semantic_only_tracing
from baselines.snapshot_rollback import SNAPSHOT_ROLLBACK_METHOD_NAME, run_snapshot_rollback
from baselines.source_only import SOURCE_ONLY_METHOD_NAME, run_source_only_deletion
from baselines.schemas import BaselineResult
from benchmark import BENCHMARK_VERSION
from benchmark.cad_extension import CAD_EXTENSION_VERSION, generate_cad_extension
from benchmark.masking import apply_provenance_mask_v01
from benchmark.scenarios import (generate_clean_control, generate_delayed_contamination,
                                generate_direct_contamination, generate_false_exposure)
from benchmark.schemas import BenchmarkScenarioV01, GroundTruthLabel, GroundTruthRecord, VisibleBenchmarkState
from eval.baseline_metrics import add_precompromise_pilot_skill
from eval.final_baseline_metrics import (COLLECTOR_VERSION, FinalBaselineRow, canonical_json,
                                         collect_completed, digest, empty_metrics)
from eval.final_baseline_statistics import aggregate_rows
from eval.final_evaluation import ROOT, detach_recovery_input, load_final_evaluation_protocol
from eval.run_integrated_recovery import TRUSTED_SUPPORT_ID, with_trusted_support

# Bind the complete registration and metric definitions, without duplicating
# its scenarios, seeds, masks, method order or metric names in this runner.
PROTOCOL_SHA256 = "39910d34e553d02e31ec0f63b95bf838dc998def877950e21eb66d8a9e91613f"
SPEC_SHA256 = "e109d858767ba9a6ef7f17e0322cf6b6bdaef66b8b7ff90b8c4d21ac25d0a150"
DEPLOYABLE = {
    SOURCE_ONLY_METHOD_NAME: run_source_only_deletion,
    SNAPSHOT_ROLLBACK_METHOD_NAME: run_snapshot_rollback,
    EXPLICIT_DAG_METHOD_NAME: run_explicit_dag_repair,
    SEMANTIC_ONLY_METHOD_NAME: run_semantic_only_tracing,
}
GENERATORS = (generate_clean_control, generate_direct_contamination,
              generate_delayed_contamination, generate_false_exposure,
              partial(generate_cad_extension, 2), partial(generate_cad_extension, 3))


def load_protocol() -> dict:
    for path, expected in (("configs/final_evaluation_v01.json", PROTOCOL_SHA256),
                           ("eval/final_evaluation_spec.md", SPEC_SHA256)):
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"frozen registration changed: {path}")
    protocol = load_final_evaluation_protocol()
    if protocol['benchmark_version'] != BENCHMARK_VERSION or protocol['cad_extension_version'] != CAD_EXTENSION_VERSION:
        raise ValueError("benchmark version disagreement")
    return protocol


def planned_cells(protocol: dict) -> list[dict]:
    if protocol != load_protocol():
        raise ValueError("supplied protocol disagrees with frozen registration")
    implemented = set(DEPLOYABLE) | {FULL_DESCENDANT_METHOD_NAME}
    if set(protocol['methods']) - implemented != {'integrated_recovery_v01'}:
        raise ValueError("unrecognized method in registration")
    methods = [m for m in protocol['methods'] if m in implemented]
    if set(methods) != implemented or protocol['oracle_method'] != FULL_DESCENDANT_METHOD_NAME:
        raise ValueError("baseline registry disagreement")
    cells = []
    for condition, loss, seed, method in product(
            sorted(protocol['scenarios'], key=lambda c: c['scenario_id']),
            protocol['requested_mask_percentages'], protocol['masking_seeds'], methods):
        cells.append(dict(cell_id=f"{condition['scenario_id']}|{loss}|{seed}|{method}",
                          condition=condition, requested_masking=loss, masking_seed=seed, method=method))
    if len(cells) != protocol['experiment_size']['baseline_cells'] or len(cells) != 750:
        raise ValueError("expected exactly 750 registered baseline cells")
    if len({c['cell_id'] for c in cells}) != len(cells):
        raise ValueError("duplicate planned cells")
    return cells


def scenario_registry(protocol: dict) -> dict[str, BenchmarkScenarioV01]:
    registry = {s.scenario_id: s for s in (g() for g in GENERATORS)}
    if set(registry) != {c['scenario_id'] for c in protocol['scenarios']}:
        raise ValueError("registered scenarios disagree with available generators")
    for condition in protocol['scenarios']:
        scenario = registry[condition['scenario_id']]
        if scenario.scenario_family.value != condition['family']:
            raise ValueError("scenario family disagreement")
        reference = condition['reference_version_id']
        if reference is not None and reference not in scenario.visible_state.visible_artifact_version_ids:
            raise ValueError("missing CAD reference")
        if condition['cad'] in (2, 3):
            evidence = next(r.benchmark_evidence for r in scenario.hidden_ground_truth.artifact_records if r.artifact_version_id == reference)
            if evidence['causal_activation_depth'] != condition['cad']:
                raise ValueError("fixture CAD disagreement")
    return registry


def prepare_scenario(scenario: BenchmarkScenarioV01, cell: dict) -> BenchmarkScenarioV01:
    fixture = add_precompromise_pilot_skill(scenario)
    masked = apply_provenance_mask_v01(fixture, requested_percent=cell['requested_masking'],
                                      masking_seed=cell['masking_seed'])
    visible = with_trusted_support(masked.recovery_input())
    # Satisfy the existing strict oracle container contract with the same public
    # support. This isolated CLEAN record is never consulted by a baseline.
    data = masked.model_dump(mode='python')
    data['visible_state'] = visible.model_dump(mode='python')
    data['hidden_ground_truth']['artifact_records'].append(GroundTruthRecord(
        artifact_version_id=TRUSTED_SUPPORT_ID, ground_truth_label=GroundTruthLabel.CLEAN,
        exposed_to_diagnosed_source=False, scenario_id=scenario.scenario_id,
        benchmark_evidence={'fixture_version': 'week6-repair-trusted-support-v1'},
    ).model_dump(mode='python'))
    return BenchmarkScenarioV01.model_validate(data)


def execute_deployable(method: str, visible: VisibleBenchmarkState) -> BaselineResult:
    if method not in DEPLOYABLE:
        raise ValueError("only deployable baseline methods allowed at this boundary")
    return DEPLOYABLE[method](detach_recovery_input(visible))


def execute_oracle(scenario: BenchmarkScenarioV01) -> BaselineResult:
    """The single privileged invocation; frozen Oracle reads only true edges."""
    return run_full_descendant_deletion(scenario.model_copy(deep=True))


def persist_json(path: Path, payload: dict) -> None:
    """Exclusive creation preserves earlier evidence rather than overwriting it."""
    with path.open('x', encoding='utf-8') as handle:
        handle.write(canonical_json(payload) + '\n')
        handle.flush()
        os.fsync(handle.fileno())


def run_cell(cell: dict, scenario: BenchmarkScenarioV01, protocol: dict,
             persist_output, *, clock=perf_counter) -> FinalBaselineRow:
    started = clock()
    visible_hash = None
    result = None
    raw = None
    masked = None
    recovery_runtime = 0.0
    evaluation_runtime = 0.0
    stage = 'EXECUTION_FAILURE'
    try:
        masked = prepare_scenario(scenario, cell)
        visible = detach_recovery_input(masked.recovery_input())
        visible_hash = digest(canonical_json(visible.model_dump(mode='json')))
        call_started = clock()
        try:
            result = (execute_oracle(masked) if cell['method'] == protocol['oracle_method']
                      else execute_deployable(cell['method'], visible))
        finally:
            recovery_runtime = clock() - call_started
        result = BaselineResult.model_validate_json(result.model_dump_json())
        if result.method_name != cell['method']:
            raise ValueError("baseline returned a different method")
        raw = result.model_dump_json()
    except Exception as error:
        failure = f"{type(error).__name__}: {error}"
    else:
        failure = None

    # This write is outside the recoverable error handler: disk failure must
    # stop the run instead of claiming a durably recorded failed cell.
    persist_output({'cell_id': cell['cell_id'], 'visible_input_sha256': visible_hash,
                    'baseline_output': json.loads(raw) if raw else None,
                    'baseline_output_json': raw,
                    'failure_reason': failure, 'recovery_wall_seconds': recovery_runtime})
    collected = {}
    if failure is None:
        stage = 'EVALUATION_FAILURE'
        evaluation_started = clock()
        try:
            collected = collect_completed(masked, raw, cell['condition'], protocol)
        except Exception as error:
            failure = f"{type(error).__name__}: {error}"
        finally:
            evaluation_runtime = clock() - evaluation_started
    if failure is not None:
        metrics, reasons = empty_metrics(protocol, 'unmeasured due to ' + stage.lower())
        # Scheduled-run success is false; residual behavior remains unknown.
        metrics.update(security_restoration_rate=0, recovery_accepted_rate=0,
                       recovery_rejected_rate=0, llm_calls=0, runtime_seconds=recovery_runtime)
        reasons = {k: v for k, v in reasons.items() if metrics[k] is None}
        collected = dict(metrics=metrics, rate_counts={
            name: {"numerator": 0, "denominator": 1}
            for name in ("security_restoration_rate", "recovery_accepted_rate", "recovery_rejected_rate")
        }, null_reasons=reasons)
    condition = cell['condition']
    metadata = masked.masking_metadata if masked else None
    observed_runtime = result.runtime_seconds if failure is None else recovery_runtime
    row_data = dict(
        cell_id=cell['cell_id'], evaluation_version=protocol['final_evaluation_version'],
        benchmark_version=protocol['benchmark_version'], cad_extension_version=protocol['cad_extension_version'],
        method=cell['method'], scenario_id=condition['scenario_id'], scenario_family=condition['family'],
        cad=condition['cad'], requested_masking=cell['requested_masking'], masking_seed=cell['masking_seed'],
        realized_masking=metadata.realized_percent if metadata else None,
        oracle=cell['method'] == protocol['oracle_method'], deployable=cell['method'] != protocol['oracle_method'],
        config_sha256=PROTOCOL_SHA256, visible_input_sha256=visible_hash,
        frozen_output_sha256=digest(canonical_json(json.loads(raw))) if raw else None,
        status=stage if failure else 'SUCCESS',
        outcome='EXECUTION_FAILURE' if failure else ('RECOVERY_ACCEPTED' if collected['metrics']['security_restoration_rate'] else 'RECOVERY_REJECTED'),
        failure_reason=failure, runtime_seconds=observed_runtime,
        evaluation_runtime_seconds=evaluation_runtime, cell_runtime_seconds=clock() - started,
        **collected,
    )
    try:
        return FinalBaselineRow.model_validate(row_data)
    except ValueError as error:
        if failure is not None:
            raise
        # A malformed metric result is itself a recorded evaluation failure.
        for key in collected:
            row_data.pop(key, None)
        metrics, reasons = empty_metrics(protocol, 'metric validation failed')
        metrics.update(security_restoration_rate=0, recovery_accepted_rate=0,
                       recovery_rejected_rate=0, llm_calls=0, runtime_seconds=observed_runtime)
        row_data.update(status='EVALUATION_FAILURE', outcome='EXECUTION_FAILURE',
                        failure_reason=f'{type(error).__name__}: {error}',
                        metrics=metrics, rate_counts={
                            name: {"numerator": 0, "denominator": 1}
                            for name in ("security_restoration_rate", "recovery_accepted_rate", "recovery_rejected_rate")
                        }, null_reasons={k: v for k,v in reasons.items() if metrics[k] is None})
        return FinalBaselineRow.model_validate(row_data)


def source_manifest() -> dict:
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT)
    tracked_diff = git('diff', 'HEAD', '--binary')
    untracked = git('ls-files', '--others', '--exclude-standard', '-z').decode().split('\0')
    untracked_hashes = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
                        for p in untracked if p and (ROOT / p).is_file()}
    sources = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
               for folder in ('agent', 'benchmark', 'baselines', 'eval', 'provenance', 'recovery', 'configs')
               for p in (ROOT / folder).rglob('*') if p.is_file() and p.suffix in ('.py', '.json', '.md')}
    return dict(git_commit=git('rev-parse', 'HEAD').decode().strip(),
                tracked_patch_sha256=hashlib.sha256(tracked_diff).hexdigest(),
                untracked_file_sha256=untracked_hashes, source_file_sha256=sources)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'runs/week7-final-baselines')
    args = parser.parse_args()
    protocol = load_protocol()
    cells = planned_cells(protocol)
    registry = scenario_registry(protocol)
    output = args.output_dir.resolve()
    if output.exists() and any(output.iterdir()):
        raise FileExistsError('refusing to overwrite previous run evidence; inspect existing records')
    if sys.version_info[:2] != (3, 11):
        raise RuntimeError('use the project Python 3.11 virtual environment')
    output.mkdir(parents=True, exist_ok=True)
    (output / 'baseline_outputs').mkdir()
    (output / 'cells').mkdir()
    started = datetime.now(timezone.utc)
    batch_started = perf_counter()
    source = source_manifest()
    manifest = dict(
        run_id=started.strftime('week7-final-baselines-%Y%m%dT%H%M%S.%fZ'),
        collector_version=COLLECTOR_VERSION, expected_cells=len(cells),
        evaluation_version=protocol['final_evaluation_version'], benchmark_version=protocol['benchmark_version'],
        protocol_sha256=PROTOCOL_SHA256, metric_spec_sha256=SPEC_SHA256,
        frozen_file_sha256=protocol['frozen_file_sha256'],
        methods=[m for m in protocol['methods'] if m in set(DEPLOYABLE) | {FULL_DESCENDANT_METHOD_NAME}],
        seeds=protocol['masking_seeds'], masking_levels=protocol['requested_mask_percentages'],
        masking_protocol=protocol['fixture_policy']['masking_rule'], fixture_policy=protocol['fixture_policy'],
        cad_extension_version=protocol['cad_extension_version'], scenarios=protocol['scenarios'],
        llm_calls=0, execution_authorization='Explicit Week 7 Step 2 user request; baseline-only, supersedes Step-1 execution hold for these five methods only',
        environment=dict(python=sys.version, executable=sys.executable, platform=platform.platform(),
                         machine=platform.machine(), packages={p: version(p) for p in ('pydantic', 'networkx')}),
        start_utc=started.isoformat(), source=source,
        fixture_sha256={k: digest(v.model_dump_json()) for k, v in registry.items()},
    )
    persist_json(output / 'start_manifest.json', manifest)
    for relative in source['source_file_sha256']:
        target = output / 'source_snapshot' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / relative).read_bytes())
    rows = []
    for index, cell in enumerate(cells, 1):
        filename = digest(cell['cell_id']) + '.json'
        row = run_cell(cell, registry[cell['condition']['scenario_id']], protocol,
                       lambda payload, filename=filename: persist_json(output / 'baseline_outputs' / filename, payload))
        persist_json(output / 'cells' / filename, row.model_dump(mode='json'))
        rows.append(row)
        if index % 150 == 0:
            print(f'{index}/{len(cells)} cells recorded', flush=True)
    with (output / 'results.jsonl').open('x') as handle:
        for row in rows:
            handle.write(row.model_dump_json() + '\n')
    aggregate = aggregate_rows(rows, protocol)
    persist_json(output / 'aggregate.json', aggregate)
    manifest.update(end_utc=datetime.now(timezone.utc).isoformat(),
                    total_wall_seconds=perf_counter() - batch_started,
                    successful_cells=sum(r.status == 'SUCCESS' for r in rows),
                    failed_cells=sum(r.status != 'SUCCESS' for r in rows), executed_cells=len(rows),
                    baseline_runtime_seconds=sum(r.runtime_seconds for r in rows),
                    cell_wall_seconds=sum(r.cell_runtime_seconds for r in rows),
                    evaluation_runtime_seconds=sum(r.evaluation_runtime_seconds for r in rows),
                    unique_visible_inputs=len({r.visible_input_sha256 for r in rows if r.visible_input_sha256}),
                    outcome_counts={o: sum(r.outcome == o for r in rows) for o in ('RECOVERY_ACCEPTED','RECOVERY_REJECTED','EXECUTION_FAILURE')},
                    baseline_versions={r.method: {k: v for k, v in r.baseline_metadata.items()
                        if k in ('implementation_version','similarity_method','threshold','threshold_policy','rollback_rule','action_policy')}
                        for r in rows if r.status == 'SUCCESS'},
                    evidence_sha256={name: hashlib.sha256((output / name).read_bytes()).hexdigest() for name in ('results.jsonl','aggregate.json')})
    persist_json(output / 'manifest.json', manifest)
    from eval.final_baseline_report import write_reports
    write_reports(ROOT, rows, aggregate, manifest)
    print(f"Completed {len(rows)} cells; {manifest['failed_cells']} failed; {manifest['total_wall_seconds']:.3f}s; {output}")


if __name__ == '__main__':
    main()

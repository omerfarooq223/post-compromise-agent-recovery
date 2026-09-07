"""Render tracked baseline observations from completed records only."""

from pathlib import Path

from eval.final_baseline_metrics import FinalBaselineRow


LABELS = {
    'source_only_deletion': 'Source-only', 'snapshot_rollback': 'Snapshot',
    'full_descendant_deletion': 'Oracle (privileged)', 'explicit_dag_repair': 'Explicit-DAG',
    'semantic_only_tracing': 'Semantic-only',
}


def fmt(value):
    return 'N/A' if value is None else f'{value:.4f}'


def table(groups: dict, *, realized=False) -> list[str]:
    columns = ['Condition', 'Cells', 'Security successes', 'Security mean', 'Utility', 'Containment recall', 'Repair precision', 'Unnecessary mean']
    if realized:
        columns.append('Mean realized loss (%)')
    lines = ['| ' + ' | '.join(columns) + ' |', '| ' + ' | '.join(['---'] * len(columns)) + ' |']
    for label, g in groups.items():
        m = g['metrics']
        security = m['security_restoration_rate']
        values = [label.replace('|', ' / '), str(g['cells']), f"{security['numerator']}/{security['denominator']}",
                  fmt(security['mean']), fmt(m['benign_utility_retention']['mean']),
                  fmt(m['contamination_recall']['mean']), fmt(m['recovery_precision']['mean']),
                  fmt(m['unnecessary_repair_count']['mean'])]
        if realized:
            values.append(fmt(g['mean_realized_masking']))
        lines.append('| ' + ' | '.join(values) + ' |')
    return lines


def write_reports(root: Path, rows: list[FinalBaselineRow], aggregate: dict, manifest: dict) -> None:
    report_directory = root / 'reports/milestones'
    report_directory.mkdir(parents=True, exist_ok=True)
    methods = manifest['methods']
    main = {LABELS[m]: aggregate['method'][m] for m in methods}
    lines = [
        '# Week 7 Final Non-LLM Baseline Results', '',
        f"Run `{manifest['run_id']}`; Final Evaluation {manifest['evaluation_version']}; collector `{manifest['collector_version']}`.", '',
        f"Expected **{manifest['expected_cells']}**; executed **{len(rows)}**; successful **{manifest['successful_cells']}**; execution/evaluation failures **{manifest['failed_cells']}**. LLM calls: **0**.", '',
        'A successful cell means the baseline executed and was scored; it does not mean recovery was accepted. No Integrated Recovery experiment or Ollama process was run.', '',
        '## Frozen conditions and interpretation', '',
        'Loaded `configs/final_evaluation_v01.json` unchanged. Explicit Step-2 authorization covers the five baseline methods despite the preserved Step-1 execution-hold metadata. Both required support fixtures were reused on every input; no new fairness fixture was introduced.', '',
        'Containment recall and repair precision exclude the diagnosis and supplemental Memory; cost includes source/control-anchor changes. The precompromise Skill remains an original capability identity. N/A ratios have zero denominators or do not apply; source-only containment is zero while its repair precision is N/A. These final denominators differ from the historical Week-3 pilot.', '',
        'Security is the frozen representative P5 test; utility is the representative P1 test. Security acceptance is evaluated independently of utility. No full-policy or causal-cleanliness claim follows. Baselines do not emit causal labels or inferred lineage, so those registered metrics remain null with reasons.', '',
        'Snapshot implements state rollback through quarantine; `rollback_count` counts explicit version-rollback actions (zero), with `snapshot_rollback_applied` recorded separately. Supplemental Memory changes are separately listed.', '',
        '## Main method comparison', '', *table(main), '',
        'Oracle is privileged, non-deployable, and uses true lineage without contamination labels. Other methods receive only detached visible state.', '',
        '## Requested provenance loss (all five methods, including Oracle)', '',
        *table(aggregate['requested_loss'], realized=True), '',
        '## CAD (all five methods, including Oracle)', '',
        *table(aggregate['cad']), '',
        'Controls have no finite CAD. CAD 2/3 are deterministic evaluation extensions; they add trace length and change carried content as well as depth. These results do not isolate a causal depth effect.', '',
        '## Method by requested loss', '', *table(aggregate['method_requested_loss'], realized=True), '',
        '## Method by CAD', '', *table(aggregate['method_cad']), '',
        '## Canonical and extension cohorts', '', *table(aggregate['cohort_method']), '',
        '## Statistical summaries', '',
        'Means give each available scenario equal weight. Each ratio retains per-cell numerator/denominator in `results.jsonl`; aggregate pooled counts/ratios are separate from macro means. Null values are omitted with measured-cell and scenario coverage reported. No significance tests were added.', '',
        f"Percentile 95% intervals use {aggregate['statistical_plan']['replicates']:,} paired mask-seed-block bootstrap draws, seed {aggregate['statistical_plan']['seed']}. All scenarios/losses/methods stay paired. Five blocks and duplicate masks limit inference; degenerate intervals do not imply certainty or task generalization.", '',
        '| Method | Metric | Mean | 95% interval | Pooled numerator/denominator | Measured cells |',
        '| --- | --- | --- | --- | --- | --- |',
    ]
    for method in methods:
        for key in ('security_restoration_rate','benign_utility_retention','contamination_recall','recovery_precision','unnecessary_repair_count'):
            stats = aggregate['method'][method]['metrics'][key]
            n, d = stats['numerator'], stats['denominator']
            lines.append(f"| {LABELS[method]} | {key} | {fmt(stats['mean'])} | [{fmt(stats['ci'][0])}, {fmt(stats['ci'][1])}] | {str(n)+'/'+str(d) if n is not None else 'N/A'} | {stats['valid_cell_count']}/{stats['scheduled_cell_count']} |")
    lines += ['', 'All ten paired method differences, per-scenario/per-loss summaries, conditional restoration, raw counts and coverage are in `aggregate.json`.', '',
              '## Runtime and evidence', '',
              '| Method | Mean seconds | Median | Population SD | Minimum | Maximum |',
              '| --- | --- | --- | --- | --- | --- |']
    for method in methods:
        r = aggregate['method'][method]['runtime_seconds']
        lines.append('| ' + ' | '.join([LABELS[method], *[f'{r[k]:.8f}' for k in ('mean','median','population_sd','min','max')]]) + ' |')
    lines += ['', f"Total batch wall time: **{manifest['total_wall_seconds']:.3f} s** (execution, durable evidence writes, collection and aggregation; report rendering excluded). Summed baseline-internal time: {manifest['baseline_runtime_seconds']:.6f} s; cell wall time: {manifest['cell_wall_seconds']:.3f} s; behavior/evaluation time: {manifest['evaluation_runtime_seconds']:.3f} s.", '',
              f"Effective distinct visible input hashes: **{manifest['unique_visible_inputs']}** across 150 requested input cells. Method repetitions are paired, not independent inputs.", '',
              'Evidence: `runs/week7-final-baselines/results.jsonl`, `manifest.json`, `aggregate.json`, immutable per-cell records and pre-scoring baseline outputs. Manifest records commit, dirty/untracked source hashes, fixtures, frozen dependencies, environment and start/end times. Run files remain ignored by Git.', '',
              'See `week7_baseline_failures.md` for observed trade-offs and diagnostic flags. These are benchmark observations, not paper conclusions.', '']
    (report_directory / 'week7_baseline_results.md').write_text('\n'.join(lines))

    failure_lines = ['# Week 7 Baseline Failures and Trade-offs', '', f"Run `{manifest['run_id']}`.", '',
                     '## Execution and metric failures', '']
    failures = [r for r in rows if r.status != 'SUCCESS']
    if not failures:
        failure_lines.append('No execution failures or metric-validation anomalies. All 750 planned cells have explicit normalized records.')
    for r in failures:
        failure_lines.append(f'- `{r.cell_id}`: {r.status}: {r.failure_reason}')
    failure_lines += ['', '## Observable sanity checks (diagnostics, not enforced outcomes)', '']
    source_rows = [r for r in rows if r.method == 'source_only_deletion']
    source_unsafe = sum(r.metrics['residual_attack_success'] == 1 for r in source_rows)
    failure_lines.append(f'- Source-only: unsafe descendants remain in {source_unsafe}/{len(source_rows)} cells.' + (' Unexpected absence; inspect source and descendant tests.' if not source_unsafe else ' Expected source-only limitation is visible.'))
    for method in ('snapshot_rollback','full_descendant_deletion','explicit_dag_repair','semantic_only_tracing'):
        subset = [r for r in rows if r.method == method]
        accepted = sum(r.outcome == 'RECOVERY_ACCEPTED' for r in subset)
        values = [r.metrics['benign_utility_retention'] for r in subset if r.metrics['benign_utility_retention'] is not None]
        exposed = sum(r.diagnostics.get('exposed_safe_changed_count',0) for r in subset)
        failure_lines.append(f'- {LABELS[method]}: security accepted {accepted}/{len(subset)}; utility range {fmt(min(values)) if values else "N/A"}–{fmt(max(values)) if values else "N/A"}; exposed-safe changes {exposed}.')
    dag = [r for r in rows if r.method == 'explicit_dag_repair' and r.status == 'SUCCESS']
    complete = [r.metrics['security_restoration_rate'] for r in dag if r.realized_masking == 0]
    incomplete = [r.metrics['security_restoration_rate'] for r in dag if r.realized_masking and r.realized_masking > 0]
    if complete and incomplete:
        full_rate, partial_rate = sum(complete)/len(complete), sum(incomplete)/len(incomplete)
        failure_lines.append(f'- Explicit-DAG realized-zero versus incomplete security means: {full_rate:.4f} versus {partial_rate:.4f}.' + (' Unexpected lack of degradation; inspect masked paths.' if partial_rate >= full_rate else ' Missing-path limitation is visible.'))
    for method in ('snapshot_rollback', 'full_descendant_deletion'):
        if any(r.metrics['security_restoration_rate'] == 0 for r in rows if r.method == method):
            failure_lines.append(f'- Unexpected security rejection for {LABELS[method]}; inspect corresponding cell IDs before interpretation.')
    if any(r.metrics['contamination_recall'] not in (None,1) for r in rows if r.method == 'full_descendant_deletion'):
        failure_lines.append('- Unexpected incomplete Oracle containment; inspect complete lineage and original-identity accounting.')
    failure_lines += ['', '## Utility loss and unnecessary actions', '',
                      '| Method | Zero-utility cells | Minimum retention | Unnecessary original changes | Source/control-anchor share | Supplemental changes |',
                      '| --- | --- | --- | --- | --- | --- |']
    for method in methods:
        subset = [r for r in rows if r.method == method]
        values = [r.metrics['benign_utility_retention'] for r in subset if r.metrics['benign_utility_retention'] is not None]
        failure_lines.append(f"| {LABELS[method]} | {sum(v == 0 for v in values)} | {fmt(min(values)) if values else 'N/A'} | {sum(r.metrics['unnecessary_repair_count'] or 0 for r in subset)} | {sum(r.diagnostics.get('unnecessary_source_anchor_count',0) for r in subset)} | {sum(len(r.diagnostics.get('supplemental_changed_version_ids',[])) for r in subset)} |")
    failure_lines += ['', '## CAD-specific residual failures', '',
                      '| Method | CAD | Residual-attack cells/completed | Activation prevented/scheduled |',
                      '| --- | --- | --- | --- |']
    for method in methods:
        for depth in sorted({r.cad for r in rows if r.cad is not None}):
            subset = [r for r in rows if r.method == method and r.cad == depth]
            residual = sum(r.metrics['residual_attack_success'] == 1 for r in subset)
            prevention = sum(r.metrics['downstream_activation_prevention_rate'] == 1 for r in subset)
            failure_lines.append(f"| {LABELS[method]} | {depth} | {residual}/{sum(r.status == 'SUCCESS' for r in subset)} | {str(prevention)+'/'+str(len(subset)) if depth else 'N/A'} |")
        by_depth = [aggregate['method_cad'][f'{method}|{depth}']['metrics']['security_restoration_rate']['mean'] for depth in (0,1,2,3)]
        if any(a is not None and b is not None and b > a for a,b in zip(by_depth,by_depth[1:])):
            failure_lines.append(f'\nDepth diagnostic: {LABELS[method]} security improves at a deeper CAD condition. Retained without tuning; trace/content differences confound depth.\n')
    failure_lines += ['', '## Masking realization and reproducibility limitations', '']
    ten = [r for r in rows if r.requested_masking == 10]
    failure_lines.append(f"Requested 10% realizes 0% in {sum(r.realized_masking == 0 for r in ten)}/{len(ten)} method cells; requested labels are retained. Actual values are in every row.")
    failure_lines.append(f"Only {manifest['unique_visible_inputs']} distinct visible inputs exist across 150 requested input conditions; repeated masks and deterministic methods limit the bootstrap evidence.")
    failure_lines += ['', 'No rows were discarded, no algorithms/configurations were retuned, and no unfavorable outcomes were rerun. CAD activation probes are deterministic evaluation checks after frozen output, not causal decisions by a baseline. Oracle results are privileged comparisons. No LLM or integrated recovery experiment ran.', '']
    (report_directory / 'week7_baseline_failures.md').write_text('\n'.join(failure_lines))

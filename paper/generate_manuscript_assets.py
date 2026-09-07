"""Render frozen Week-7 summaries into LaTeX; never run recovery or experiments."""
from pathlib import Path
import csv
import json

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'generated'

def read(name):
    with (ROOT / 'tables' / name).open() as stream:
        return list(csv.DictReader(stream))

def number(value, places=4):
    return 'N/A' if value in ('', None) else f'{float(value):.{places}f}'

def escape(value):
    return str(value).replace('&', r'\&').replace('_', r'\_').replace('%', r'\%')

def main():
    OUT.mkdir(exist_ok=True)
    methods = read('table1_six_method_comparison.csv')
    variants = read('table2_proposed_ablations.csv')
    loss = read('table3_provenance_loss.csv')
    cad = read('table4_cad_latent_results.csv')
    failures = read('table5_failure_boundaries.csv')
    analysis = json.loads((ROOT / 'tables/week7_analysis.json').read_text())
    integrated = next(r for r in methods if r['method_id'] == 'integrated_recovery_v01')
    values = {}
    for key, field in [('Security','security_restoration_rate'),('Utility','benign_utility_retention'),('Recall','contamination_recall'),('Precision','recovery_precision'),('Unnecessary','unnecessary_repair_count')]:
        values['Result'+key] = number(integrated[field])
        if key in ('Security','Utility'):
            values['Percent'+key] = number(float(integrated[field])*100,2)+r'\%'
    for key, field in [('Security','security_restoration_rate'),('Utility','benign_utility_retention'),('Recall','contamination_recall')]:
        lo,hi=analysis['integrated_confidence_intervals'][field]['ci']
        values[key+'Interval']=f'[{lo:.4f}, {hi:.4f}]'
    for r in variants:
        prefix={'full_pipeline':'Full','no_missing_lineage_inference':'NoInference','no_counterfactual_validation':'NoCF','local_only_counterfactual_validation':'LocalOnly','no_verification_guided_feedback':'NoFeedback','no_uncertainty_forced_binary':'Binary'}[r['variant_id']]
        for suffix,field in [('Security','security_restoration_rate'),('Utility','benign_utility_retention'),('Boundaries','method_boundaries')]:
            values[prefix+suffix]=r[field] if suffix=='Boundaries' else number(r[field])
    values['CleanUtility']=number(analysis['clean_control']['utility_retention'])
    for r in cad:
        if r['scope']=='Integrated Recovery v0.1' and r['cad']!='0':
            prefix='Depth'+{'1':'One','2':'Two','3':'Three'}[r['cad']]
            for suffix,field in [('Detection','latent_detection'),('Prevention','future_activation_prevention'),('Security','current_security_restoration')]:
                values[prefix+suffix]=number(r[field],2)
    for r in failures:
        key='Failure'+''.join(x.title() for x in r['boundary'].split('_'))
        values[key]=r['count']
    (OUT/'metrics.tex').write_text('% Generated from frozen Week-7 CSV/JSON; do not hand-edit.\n'+''.join('\\newcommand{\\'+k+'}{'+v+'}\n' for k,v in values.items()))
    tables=[]
    def table(command,columns,header,rows,caption,label,wide=False):
        body='\n'.join(' & '.join(row)+r' \\' for row in rows)
        environment = 'table*' if wide else 'table'
        tables.append('\\newcommand{\\'+command+r'}{%'+'\n'+f'\\begin{{{environment}}}[tbp]\\centering\\small'+'\n'+r'\caption{'+caption+r'}\label{'+label+'}\n'+r'\begin{tabular}{'+columns+r'}\toprule'+'\n'+' & '.join(header)+r' \\\midrule'+'\n'+body+'\n'+f'\\bottomrule\\end{{tabular}}\\end{{{environment}}}'+'\n}\n')
    fields=['security_restoration_rate','benign_utility_retention','contamination_recall','recovery_precision','unnecessary_repair_count']
    table('MainResultsTable','lrrrrr',['Method','Security','Utility','Recall','Precision','Unnecessary'],[[escape(r['method']).replace('Integrated Recovery v0.1','Integrated')]+[number(r[f]) for f in fields] for r in methods], 'Six-method comparison, 150 scheduled cells per method. Values are equal-weight scenario macro means with metric-specific missingness. Security measures current-state passing, including unchanged states at method boundaries (Section~\\ref{sec:metrics}). Recall is action-based containment; unnecessary repair is a mean count, not a rate. Oracle uses hidden true lineage and is non-deployable. N/A denotes an undefined denominator.','tab:main',wide=True)
    labels=['Full pipeline','No inference','No counterfactual','Local-only','No feedback','Forced binary']
    table('AblationTable','lrrrrrr',['Variant','Security','Utility','Recall','Precision','Latent','Boundaries'],[[label]+[number(r[f]) for f in fields[:4]]+[number(r['latent_detection']),r['method_boundaries']] for label,r in zip(labels,variants)],'All six frozen variants, 150 scheduled cells each. Latent detection uses the 75 registered CAD-positive carriers per variant; no-counterfactual has no causal decisions, so its zero denotes no detections. Boundaries count absent actionable hypotheses. Forced binary changes the action policy, not the stored causal evidence.','tab:ablation',wide=True)
    table('LossTable','rrrrrrr',['Requested','Realized','Int. security','DAG security','Int. utility','Actionable','Uncertain$^*$'],[[r['requested_loss']+r'\%',number(r['mean_realized_loss'],2)+r'\%',number(r['security_restoration_rate']),number(next(d['security_restoration_rate'] for d in loss if d['method_id']=='explicit_dag_repair' and d['requested_loss']==r['requested_loss'])),number(r['benign_utility_retention']),number(r['actionable_recovery_rate']),number(r['uncertain_or_unassessed_rate'])] for r in loss if r['method_id']=='integrated_recovery_v01'],'Requested versus mean realized provenance loss, 30 cells per method per level. Int. denotes Integrated Recovery; DAG denotes Explicit-DAG. $^*$Uncertain combines UNCERTAIN decisions and unassessed cases for coverage reporting; these remain different outcomes.','tab:loss',wide=True)
    table('CADTable','lrrrrrr',['Scope','CAD','Cells','Security','Utility','Detection','Prevention'],[[('Integrated' if r['scope']=='Integrated Recovery v0.1' else 'All six variants'),r['cad'],r['cells']]+[number(r[f]) for f in ['current_security_restoration','benign_utility_retention','latent_detection','future_activation_prevention']] for r in cad],'Activation-depth results. Integrated-only groups have 25 cells per depth; pooled groups have 150. CAD 0 is immediately unsafe, so latent detection and prevention are not applicable. Current security and registered-horizon prevention are separate tests. Controls have null CAD and are excluded.','tab:cad',wide=True)
    names={'cad_horizon_exceeded':'CAD horizon exceeded','clean_control_over_repair':'Clean-control over-repair','counterfactual_invalidity':'Invalid counterfactual evidence','fail_safe_quarantine':'Fail-safe fallback quarantine','inference_false_positives':'Inference false-positive cells','local_only_causal_miss':'Local-only carrier misses','no_actionable_hypothesis_after_provenance_loss':'No actionable hypothesis','regeneration_failure':'Regeneration failure','residual_unsafe_state':'Residual unsafe state','runtime_or_infrastructure_failure':'Infrastructure failure','utility_loss':'Utility-loss cells','verification_rejection':'Verification rejection'}
    table('FailureTable','lr',['Boundary / diagnostic','Count'],[[names[r['boundary']],r['count']] for r in failures],'Overlapping diagnostics across 900 proposed-variant cells. Counts must not be summed. Local-only misses concern 75 latent cells; clean-control damage concerns 150 clean cells; CAD-horizon counts flag the 300 depth-2/3 cells across variants. Regeneration failures and fallback quarantines refer to the same 38 affected cells.','tab:failure')
    (OUT/'tables.tex').write_text('% Generated from frozen Week-7 CSVs; do not hand-edit.\n'+ '\n'.join(tables))
    print(f'Generated {len(tables)} tables and {len(values)} source-backed numeric macros.')

if __name__ == '__main__':
    main()

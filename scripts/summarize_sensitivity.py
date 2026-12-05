"""Consolidate verified saved runs, draw scientific plots and report sensitivity."""
import copy
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'outputs/matplotlib-cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from gamerel.validation import sha256, code_revision


def collect():
    paths={name:ROOT/'results'/name for name in ('dec04_validation.json','early_dec05_alpha_new.json','early_dec05_lambda_new.json')}
    registries={name:json.loads(path.read_text()) for name,path in paths.items()}
    proof_path=ROOT/'results/early_dec05_reuse.json';proof=json.loads(proof_path.read_text())
    assert proof['status']=='passed' and proof['lambda_zero_equivalence']['all_float32_weights_byte_identical']
    old=registries['dec04_validation.json']
    for name,result in registries.items():
        assert result['status']=='complete'
        for key in ('input_files','mapping','cohort','evaluation','item_group_definition','tail_definition','target_identity'):
            assert result[key]==old[key],f'{name}: {key} differs'
        assert result['environment']['packages']==old['environment']['packages']
        for module,value in proof['scientific_source_sha256'].items():assert result['source_sha256'][module]==value
        for row in result['runs']:
            assert row['bounded_run']['resource_gate']['passed']
            assert row['metrics']['evaluated_users']==50000
            assert row['per_target_artifact']['target_identity']==old['target_identity']
            for key in ('per_user_artifact','per_target_artifact','run_artifact'):
                info=row[key];assert sha256(paths[name].parent/info['file'])==info['sha256']
    def record(name,row):
        result=registries[name];path=paths[name]
        out=copy.deepcopy(row)
        out.update(origin_registry={'file':name,'sha256':sha256(path)},
                   reused=name=='dec04_validation.json',executed_source_sha256=result['source_sha256'],
                   executed_code_revision=result['code_revision'],executed_environment=result['environment'])
        out['executed_created_utc']=json.loads((path.parent/row['run_artifact']['file']).read_text())['created_utc']
        return out
    core={r['configuration']['weight']:record('dec04_validation.json',r) for r in old['runs'] if r['configuration']['weight'] in ('W0','W1','W2','W3')}
    alpha=[copy.deepcopy(core[v]) for v in ('W0','W1','W2','W3')]
    alpha += [record('early_dec05_alpha_new.json',r) for r in registries['early_dec05_alpha_new.json']['runs']]
    assert len(alpha)==12 and {(r['configuration']['weight'],r['configuration']['alpha']) for r in alpha}=={(v,a) for v in core for a in (.3,.5,.7)}
    alpha.sort(key=lambda r:(r['configuration']['weight'],r['configuration']['alpha']))
    best=[]
    for weight in ('W0','W1','W2','W3'):
        best.append(max((r for r in alpha if r['configuration']['weight']==weight),
                        key=lambda r:(r['metrics']['ndcg@20'],-abs(r['configuration']['alpha']-.5),-r['configuration']['alpha'])))
    zero=copy.deepcopy(core['W2']);zero.update(sensitivity_lambda=0,
        evaluation_role='W2 anchor equivalent to W3 lambda zero; not a new W3 execution',
        equivalence_proof={'file':proof_path.name,'sha256':sha256(proof_path)})
    baseline=copy.deepcopy(core['W3']);baseline['sensitivity_lambda']=15
    shrink=[zero,baseline]
    for row in registries['early_dec05_lambda_new.json']['runs']:
        out=record('early_dec05_lambda_new.json',row);out['sensitivity_lambda']=row['configuration']['lambda'];shrink.append(out)
    shrink.sort(key=lambda r:r['sensitivity_lambda']);assert [r['sensitivity_lambda'] for r in shrink]==[0,3.75,15,60]
    reference=core['W2']['metrics']['item_group_metrics']['groups']
    assert reference['n_lt_30']['relevant_interactions']==516 and reference['n_lt_30']['relevant_unique_items']==273
    for row in alpha+shrink:
        cfg=row['configuration'];assert cfg['power']==1 and cfg['filter_order']==2 and cfg['epsilon']==.05 and cfg['weight_scale']==1
        for group,counts in reference.items():
            actual=row['metrics']['item_group_metrics']['groups'][group]
            for key in ('catalog_items','relevant_interactions','relevant_unique_items'):assert actual[key]==counts[key]
    rank=lambda rows:[r['configuration']['weight'] for r in sorted(rows,key=lambda r:-r['metrics']['ndcg@20'])]
    result={'schema_version':1,'status':'complete','created_utc':datetime.now(timezone.utc).isoformat(),
            'study':'Early December 5 workload executed on December 4; validation only',
            'base_commit':'40d57c39bf003cc2d6e6a8eacdd405fb9cb12aa7','assembly_revision':code_revision(ROOT),
            'reuse_proof':{'file':proof_path.name,'sha256':sha256(proof_path)},
            'input_files':old['input_files'],'mapping':old['mapping'],'cohort':old['cohort'],
            'evaluation':old['evaluation'],'item_group_definition':old['item_group_definition'],
            'tail_definition':old['tail_definition'],'target_identity':old['target_identity'],
            'scientific_source_sha256':proof['scientific_source_sha256'],
            'model_selection':{'primary':'validation_ndcg@20','alpha_grid':[.3,.5,.7],
                               'exact_tie_break':'closest_to_0.5_then_lower_alpha','secondary_metrics':'descriptive_only'},
            'alpha_runs':alpha,'fixed_alpha_half_ids':[core[v]['id'] for v in core],
            'selected_alpha_ids':[r['id'] for r in best],
            'ordering_fixed_alpha_half':rank(list(core.values())),'ordering_selected_alpha':rank(best),
            'lambda_runs':shrink,'new_model_executions':10,'reused_alpha_half_observations':4,
            'new_uncertainty_intervals_or_significance_tests':False,
            'limitations':['selected_validation_set','three_point_alpha_grid','four_point_lambda_grid',
                           'alpha_and_lambda_not_jointly_optimized','no_test_evaluation']}
    return result,core,best


def plots(result):
    directory=ROOT/'reports/figures';directory.mkdir(exist_ok=True)
    colors={'W0':'#222222','W1':'#d17b0f','W2':'#2374ab','W3':'#a32967'}
    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':180})
    fig,axes=plt.subplots(1,2,figsize=(7,2.8),layout='constrained')
    for weight,color in colors.items():
        rows=[r for r in result['alpha_runs'] if r['configuration']['weight']==weight]
        for axis,metric,label in zip(axes,['ndcg@20','coverage_at_max_k'],['Validation NDCG@20','Catalog Coverage@20']):
            axis.plot([r['configuration']['alpha'] for r in rows],[r['metrics'][metric] for r in rows],marker='o',label=weight,color=color)
            axis.set(xlabel='Normalization alpha',ylabel=label,xticks=[.3,.5,.7],ylim=(0,1 if metric=='coverage_at_max_k' else .6));axis.grid(alpha=.2)
    axes[0].legend(ncol=2,fontsize=8)
    fig.savefig(directory/'early_dec05_alpha.png');plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(7,2.8),layout='constrained');rows=result['lambda_runs'];xs=range(len(rows))
    for axis,metric,label in zip(axes,['ndcg@20','sparse'],['Validation NDCG@20','Sparse-target Recall@20 (n < 30)']):
        ys=[r['metrics'][metric] if metric!='sparse' else r['metrics']['item_group_metrics']['groups']['n_lt_30']['recall@20'] for r in rows]
        axis.plot(list(xs),ys,marker='o',color=colors['W3']);axis.set_xticks(list(xs),['0 (W2)','3.75','15','60'])
        axis.set(xlabel='Predeclared lambda condition',ylabel=label);axis.grid(alpha=.2)
        if metric=='sparse':
            axis.set_ylim(0,.15)
            for x,y,row in zip(xs,ys,rows):axis.annotate(str(row['metrics']['item_group_metrics']['groups']['n_lt_30']['hits@20'])+'/516',(x,y),xytext=(0,8),textcoords='offset points',ha='center',fontsize=8)
        else:axis.set_ylim(.48,.52)
    fig.savefig(directory/'early_dec05_lambda.png');plt.close(fig)


def report(result,core,best):
    rows=result['alpha_runs'];lines=['# Early December 5 sensitivity milestone', '',
        'Execution began on December 4, 2026. Base commit `40d57c3`, clean `main` matching',
        '`origin/main`; December 4 paired/path-portability changes and 200-test record',
        'were verified before edits. No timestamps, branches or history were altered.', '',
        '## Protocol and reuse', '',
        'Validation only; second-order filter, power=1, batch=256, c=60 minutes,',
        'epsilon=0.05. Alpha grid {0.3,0.5,0.7} for all four core weights. Lambda=15',
        'in the alpha study. Lambda grid {0,3.75,15,60} holds alpha=0.5 fixed.',
        'No joint tuning, test evaluation or new significance testing was performed.',
        'Primary selection is validation NDCG@20; Recall and coverage are descriptive.',
        'Exact ties choose the alpha closest to 0.5, then the lower alpha.', '',
        'Four verified alpha=0.5 observations are reused. Scientific module hashes,',
        'four on-disk train/validation hashes, settings, policies, cohort and private',
        'artifacts match. Intervening source differences only affect metadata/CLI.',
        'W3(lambda=0) and W2 have byte-identical float32 weights on all 3,608,947',
        'training edges, so lambda=0 reuses W2 as an explicitly labelled equivalent',
        'anchor. Lambda=15 reuses W3. Ten new model runs were required, each guarded',
        'at 120 seconds/1792 MiB with available-RAM preflight. Original execution times,',
        'code revisions and source hashes remain attached to reused observations.', '',
        'Full configurations, input/mapping/source hashes, timings, memory, policies,',
        'and artifact references: [consolidated JSON](../results/early_dec05_sensitivity.json).',
        'Independent reuse/weight proof: [reuse checks](../results/early_dec05_reuse.json).', '',
        '## All 12 alpha configurations', '',
        '| Weight | Alpha | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 | Coverage@20 | Tail Share@20 | Wall s | Peak working/private MiB | Origin |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|']
    for row in rows:
        c=row['configuration'];m=row['metrics'];b=row['bounded_run'];gate=b['resource_gate']
        private=max(gate['sampled_peak_private_bytes'],b['os_memory']['peak_pagefile_usage_bytes'])
        lines.append(f"| {c['weight']} | {c['alpha']} | {m['recall@10']:.6f} | {m['recall@20']:.6f} | {m['ndcg@10']:.6f} | {m['ndcg@20']:.6f} | {m['coverage_at_max_k']:.6f} | {m['tail_share@20']:.6f} | {gate['parent_wall_seconds']:.3f} | {b['os_memory']['peak_working_set_bytes']/2**20:.2f} / {private/2**20:.2f} | {'reused' if row['reused'] else 'new'} |")
    for title,selected in [('A. Fixed alpha=0.5',list(core.values())),('B. Best validation alpha in the matched grid',best)]:
        lines+=['','## '+title,'','| Weight | Alpha | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 |','|---|---:|---:|---:|---:|---:|']
        for r in selected:
            c=r['configuration'];m=r['metrics'];lines.append(f"| {c['weight']} | {c['alpha']} | {m['recall@20']:.6f} | {m['ndcg@20']:.6f} | {m['coverage_at_max_k']:.6f} | {m['tail_share@20']:.6f} |")
    lines+=['','![Alpha sensitivity](figures/early_dec05_alpha.png)','','## W3 shrinkage sensitivity at alpha=0.5','',
        'The implemented proposal equation is q=(n*p_local+lambda*p_global)/(n+lambda)',
        'and w=0.05+0.95*q. Missing durations stay at q=0.5. No model mathematics changed.',
        'All conditions use identical 116,314 relevant targets, including ten ungrouped',
        'cold misses. The sparse band has 516 target interactions on 273 unique games;',
        'middle/high bands have 2,395/113,393 targets on 485/1,343 unique games.', '',
        '| Lambda | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 | n<30 Recall (hits/516) | 30<=n<100 Recall | n>=100 Recall | Wall s | Origin |',
        '|---|---:|---:|---:|---:|---|---:|---:|---:|---|']
    for r in result['lambda_runs']:
        m=r['metrics'];g=m['item_group_metrics']['groups'];origin='W2 equivalent anchor' if r['sensitivity_lambda']==0 else ('reused W3 baseline' if r['reused'] else 'new W3')
        lines.append(f"| {r['sensitivity_lambda']} | {m['recall@20']:.6f} | {m['ndcg@20']:.6f} | {m['coverage_at_max_k']:.6f} | {m['tail_share@20']:.6f} | {g['n_lt_30']['recall@20']:.6f} ({g['n_lt_30']['hits@20']}/516) | {g['n_30_99']['recall@20']:.6f} | {g['n_ge_100']['recall@20']:.6f} | {r['bounded_run']['resource_gate']['parent_wall_seconds']:.3f} | {origin} |")
    lines+=['','![Lambda sensitivity](figures/early_dec05_lambda.png)','','## Research questions','']
    fixed_order=' > '.join(result['ordering_fixed_alpha_half']);best_order=' > '.join(result['ordering_selected_alpha'])
    lines.append(f'1. **Ordering:** fixed alpha=0.5: {fixed_order}; matched-grid selections: {best_order}. These are validation rankings, not test superiority.')
    highest=max(best,key=lambda r:r['metrics']['coverage_at_max_k'])
    lines.append(f"2. **Coverage:** among each arm's NDCG-selected configurations, {highest['configuration']['weight']} has the highest coverage ({highest['metrics']['coverage_at_max_k']:.6f}). Coverage must be distinguished from tail share and relevant-target recall.")
    lines.append('   This advantage is not universal across the full grid: W1 has the highest coverage at alpha=0.7, where every arm has severe accuracy loss.')
    anchor=result['lambda_runs'][0];sparse_anchor=anchor['metrics']['item_group_metrics']['groups']['n_lt_30']['recall@20']
    better=[r['sensitivity_lambda'] for r in result['lambda_runs'][1:] if r['metrics']['item_group_metrics']['groups']['n_lt_30']['recall@20']>sparse_anchor]
    lines.append(f'3. **Sparse recall:** positive lambdas improving over the W2 anchor in this grid: {better if better else "none"}. This is a small, selected-validation sensitivity analysis, not confirmation of RQ2.')
    lines.append('4. **Tradeoffs:** all four NDCG-selected alpha=0.3 configurations improve accuracy and breadth over their own alpha=0.5 baselines. Selected W2/W3 still exchange lower NDCG/Recall than W0 for higher coverage/tail share. Alpha=0.7 raises tail share to approximately 99% while accuracy collapses. Lambda=3.75 improves slightly over lambda=15, but every positive lambda loses overall NDCG and sparse hits against the lambda-zero W2 anchor. Secondary metrics never replace the primary selection criterion.')
    lines.append('5. **Permutation control:** the prior three within-game W2_SHUF seeds gave NDCG@20 0.510462, 0.510891 and 0.509862 at alpha=0.5, above W2 0.508472 but below W0 0.514147. Preserved item weight multisets do not identify whether graph normalization, weight distribution, or duration assignment causes this pattern. Three seeds do not show playtime is useless or harmful; they were not retuned here.')
    lines.append('6. **Scope:** filter, alpha and lambda choices all use this validation split. Existing bootstrap/Wilcoxon evidence remains exploratory; no post-tuning confirmatory test or new interval is reported. Generalization, missingness effects, sparse-group precision and selection bias remain unresolved.')
    lines+=['','## Report and verification evidence','',
        'The existing [IEEE report draft](../docs/intermediate_report_skeleton.md) is',
        'developed in place with verified primary citations; the proposal is unchanged.',
        'Exact execution commands and measured test/privacy closeout results are in',
        '[reproducibility evidence](../docs/REPRODUCIBILITY.md#early-december-5-sensitivity-evidence-executed-december-4).',
        'Private user/target arrays stay ignored under results/private/early_dec05.',
        'The accompanying verification checks original file bytes, numerical reuse,',
        'public path/privacy exclusions and unexpected file sizes. Runtime observations',
        'are single local measurements, not portable/repeated hardware benchmarks.', '']
    return '\n'.join(lines)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--render-only',action='store_true');args=parser.parse_args()
    output=ROOT/'results/early_dec05_sensitivity.json'
    if args.render_only:
        result=json.loads(output.read_text());core={r['configuration']['weight']:r for r in result['alpha_runs'] if r['configuration']['alpha']==.5}
        best=[next(r for r in result['alpha_runs'] if r['id']==identifier) for identifier in result['selected_alpha_ids']]
    else:
        result,core,best=collect()
        if output.exists():raise FileExistsError('Consolidated output already exists')
        output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    plots(result);(ROOT/'reports/early_dec05_sensitivity.md').write_text(report(result,core,best),encoding='utf-8')
    print('Regenerated figures/report from saved evidence; no model execution' if args.render_only
          else 'Saved consolidated sensitivity evidence and two figures; no model execution')

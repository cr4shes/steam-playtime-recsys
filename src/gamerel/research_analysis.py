"""Saved-artifact-only paired validation analysis; never opens raw data or fits models."""
from __future__ import annotations

import argparse
import json
import os
import time
import hashlib
from pathlib import Path

import numpy as np

from .paired import paired_comparison, bootstrap_ratio_ci, holm_adjust
from .validation import sha256, code_revision, validate_private_dir


def _load_artifact(path, registry, row, key):
    info=row[key];target=(Path(path).parent/info['file']).resolve()
    if sha256(target)!=info['sha256']:
        raise ValueError('Private artifact hash differs from public reference')
    payload=json.loads(target.read_text(encoding='utf-8'))
    for field in ('input_files','source_sha256'):
        if payload[field]!=registry[field]:
            raise ValueError('Private artifact provenance differs')
    if payload['configuration']!=row['configuration'] or payload['policy']!=registry['evaluation'] or payload['cohort']!=info['cohort']:
        raise ValueError('Private artifact configuration/cohort differs')
    return payload


def load_users(path, registry, row):
    payload=_load_artifact(path,registry,row,'per_user_artifact')
    values=payload['values'];count=payload['cohort']['count']
    if values['evaluation_index']!=list(range(count)) or payload['user_count']!=count:
        raise ValueError('User indices do not align')
    for metric in ('recall@20','ndcg@20'):
        array=np.asarray(values[metric],dtype=float)
        if array.shape!=(count,) or not np.isfinite(array).all() or ((array<0)|(array>1)).any():
            raise ValueError('Invalid per-user metric values')
        if not np.isclose(array.mean(),row['metrics'][metric],atol=1e-12,rtol=0):
            raise ValueError('Per-user metric mean differs from aggregate')
    return payload


def aligned_targets(arms, n_users):
    """Aggregate whole-user group numerators/denominators, retaining zero-target users."""
    if not arms or not isinstance(n_users,int) or n_users<1:
        raise ValueError('Nonempty arms and user population required')
    reference=next(iter(arms.values()))
    keys=('evaluation_index','target_item_index','group')
    count=len(reference['evaluation_index'])
    for values in arms.values():
        if any(values[key]!=reference[key] for key in keys):
            raise ValueError('Relevant targets do not align exactly')
        if len(values['hit@20'])!=count or any(hit not in (0,1) for hit in values['hit@20']):
            raise ValueError('Invalid target hits')
    users=np.asarray(reference['evaluation_index'])
    items=np.asarray(reference['target_item_index'])
    if count and (users.dtype.kind not in 'iu' or items.dtype.kind not in 'iu'):
        raise ValueError('Target indices must be integral')
    if len(items)!=count or len(reference['group'])!=count or (users<0).any() or (users>=n_users).any() or (items<0).any():
        raise ValueError('Invalid target indices')
    if len(set(zip(users,items)))!=count:
        raise ValueError('Duplicate relevant target interactions')
    if list(zip(users,items))!=sorted(zip(users,items)):
        raise ValueError('Target row order must be user then item index')
    users=users.astype(np.int64);items=items.astype(np.int64)
    groups=np.asarray(reference['group'])
    output={}
    for name in dict.fromkeys(reference['group']):
        mask=groups==name
        denominator=np.bincount(users[mask],minlength=n_users)
        output[name]={'denominator':denominator,
                      'hits':{arm:np.bincount(users[mask],weights=np.asarray(values['hit@20'])[mask],minlength=n_users)
                              for arm,values in arms.items()},
                      'relevant_interactions':int(mask.sum()),'relevant_unique_items':int(np.unique(items[mask]).size),
                      'users_with_targets':int((denominator>0).sum())}
    return output


def _reference(path, output):
    return {'file':Path(os.path.relpath(path,output.parent)).as_posix(),'sha256':sha256(path)}


def _rq1_pairs(users,settings):
    rows=[]
    for a,b in [('W1','W0'),('W2','W0'),('W3','W0'),('W2','W1'),('W3','W1'),('W3','W2')]:
        for metric in ('ndcg@20','recall@20'):
            rows.append({'a':a,'b':b,'metric':metric,
                         **paired_comparison(users[a]['values'][metric],users[b]['values'][metric],**settings)})
        print(f'Paired core analysis completed: {a} minus {b}',flush=True)
    for row,pvalue in zip(rows,holm_adjust([x['wilcoxon']['p'] for x in rows])):
        row['wilcoxon']['holm_p_family_12']=pvalue
    return rows


def analyze_rq1(registry_path,settings,output):
    """Independent saved-core analysis when new model runs are unavailable."""
    started=time.perf_counter();registry_path=Path(registry_path).resolve();output=Path(output).resolve()
    if output.exists():
        raise FileExistsError('RQ1 analysis already exists')
    registry=json.loads(registry_path.read_text())
    rows=[r for r in registry['runs'] if r['configuration']['filter_order']==2]
    if (registry['status']!='complete' or len(rows)!=4 or
            {r['configuration']['weight'] for r in rows}!={'W0','W1','W2','W3'}):
        raise ValueError('Complete four-arm second-order primary results required')
    users={r['configuration']['weight']:load_users(registry_path,registry,r) for r in rows}
    cohort=users['W0']['cohort']
    if any(p['cohort']!=cohort for p in users.values()):
        raise ValueError('Core user cohorts differ')
    for row in rows:
        cfg=row['configuration']
        if cfg['model']!='turbocf' or cfg['alpha']!=.5 or cfg['power']!=1:
            raise ValueError('Expected fixed alpha=0.5/power=1 Turbo-CF')
    if registry['evaluation']['split']!='valid':
        raise ValueError('Only validation analysis is allowed')
    result={'schema_version':1,'status':'complete','scope':'exploratory_validation_after_filter_selection',
            'primary_registry':_reference(registry_path,output),'input_files':registry['input_files'],
            'mapping':registry['mapping'],'cohort':cohort,'bootstrap_settings':settings,
            'code_revision':code_revision(registry_path.parent),'environment':registry['environment'],
            'source_sha256':{p.name:sha256(p) for p in sorted(Path(__file__).parent.glob('*.py'))},
            'historical_core_source_sha256':registry['source_sha256'],
            'rq1_pairs':_rq1_pairs(users,settings),
            'limitations':['validation_filter_selection','fixed_models_not_refitted_in_bootstrap',
                          'user_clusters_assumed_independent_conditional_on_fixed_catalog','pointwise_CIs_not_simultaneous']}
    result['elapsed_seconds']=time.perf_counter()-started
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
    return result


def analyze(config, base_dir, output, private_dir):
    started=time.perf_counter();output=Path(output).resolve();private_dir=Path(private_dir).resolve()
    validate_private_dir(private_dir)
    merged_path=private_dir/'rq2_aligned_targets.json'
    if output.exists() or merged_path.exists():
        raise FileExistsError('Analysis output exists; preserve earlier results')
    settings=config['bootstrap']
    old_path=(Path(base_dir)/config['primary_registry']).resolve()
    new_path=(Path(base_dir)/config['research_registry']).resolve()
    old=json.loads(old_path.read_text());new=json.loads(new_path.read_text())
    if old['status']!='complete' or new['status']!='complete':
        raise ValueError('Both experiment registries must be complete')
    for key in ('input_files','mapping'):
        if old[key]!=new[key]:
            raise ValueError('Dataset/mapping differs across historical and new runs')
    for key in ('k_values','batch_size','split','candidate_catalog','seen_mask','tie_break','cold_user_policy','cold_item_policy','relevance','aggregation'):
        if old['evaluation'][key]!=new['evaluation'][key]:
            raise ValueError('Ranking/evaluation policy differs')
    core={row['configuration']['weight']:row for row in old['runs'] if row['configuration']['filter_order']==2}
    if set(core)!={'W0','W1','W2','W3'}:
        raise ValueError('Expected exactly four core arms')
    users={weight:load_users(old_path,old,row) for weight,row in core.items()}
    cohort=users['W0']['cohort'];n_users=cohort['count']
    if any(p['cohort']!=cohort for p in users.values()):
        raise ValueError('Core user cohorts differ')
    for row in new['runs']:
        payload=load_users(new_path,new,row)
        if payload['cohort']!=cohort:
            raise ValueError('New user cohort differs')
        weight=row['configuration']['weight']
        if weight in core and payload['values']!=users[weight]['values']:
            raise ValueError('Matched rerun changed original user metrics')
        for key in ('model','alpha','power','filter_order','c_minutes','lambda','epsilon','weight_scale'):
            if row['configuration'][key]!=core['W0']['configuration'][key]:
                raise ValueError('Matched model parameters differ')
    results={'schema_version':1,'status':'running','scope':'exploratory_validation_after_filter_selection',
             'configuration':config,'input_files':old['input_files'],'mapping':old['mapping'],'cohort':cohort,
             'primary_registry':_reference(old_path,output),'research_registry':_reference(new_path,output),
             'source_sha256':{p.name:sha256(p) for p in sorted(Path(__file__).parent.glob('*.py'))},
             'code_revision':code_revision(base_dir),'environment':new['environment'],
             'historical_core_source_sha256':old['source_sha256'],
             'bootstrap_settings':settings,'rq1_pairs':[],'rq2_pairs':[]}
    results['rq1_pairs']=_rq1_pairs(users,settings)
    targets={};rq2_rows={}
    for row in new['runs']:
        if row['configuration']['weight'] not in ('W0','W2','W3'):
            continue
        payload=_load_artifact(new_path,new,row,'per_target_artifact')
        identity={key:payload['values'][key] for key in ('evaluation_index','target_item_index','group')}
        if (payload['cohort']!=cohort or payload['target_identity']!=row['per_target_artifact']['target_identity']
                or payload['target_identity']!=new['target_identity'] or payload['user_count']!=n_users
                or payload['target_identity']['count']!=len(payload['values']['evaluation_index'])
                or hashlib.sha256(json.dumps(identity,separators=(',',':')).encode()).hexdigest()!=payload['target_identity']['sha256']):
            raise ValueError('Target identity/cohort differs')
        values=payload['values'];cold=np.asarray(values['group'])=='cold_unmapped'
        if not set(values['group']) <= {'n_lt_30','n_30_99','n_ge_100','cold_unmapped'}:
            raise ValueError('Invalid training-derived item group')
        if (not np.array_equal(np.asarray(values['target_item_index'])>=new['data']['train_items'],cold)
                or np.any(np.asarray(values['hit@20'])[cold]!=0)
                or int(cold.sum())!=row['metrics']['cold_items_counted_as_misses']
                or int(cold.sum())!=row['metrics']['item_group_metrics']['ungrouped_relevant_interactions']
                or len(values['evaluation_index'])!=row['metrics']['evaluated_heldout_interactions']):
            raise ValueError('Cold target/denominator policy differs from saved aggregates')
        weight=row['configuration']['weight'];targets[weight]=payload['values'];rq2_rows[weight]=row
    if set(targets)!={'W0','W2','W3'}:
        raise ValueError('Expected three RQ2 arms')
    grouped=aligned_targets(targets,n_users)
    for group in ('n_lt_30','n_30_99','n_ge_100'):
        group_data=grouped.get(group,{'denominator':np.zeros(n_users),'hits':{a:np.zeros(n_users) for a in targets},
                                      'relevant_interactions':0,'relevant_unique_items':0,'users_with_targets':0})
        for weight,row in rq2_rows.items():
            saved=row['metrics']['item_group_metrics']['groups'][group]
            if (group_data['relevant_interactions']!=saved['relevant_interactions'] or group_data['relevant_unique_items']!=saved['relevant_unique_items']
                    or group_data['hits'][weight].sum()!=saved['hits@20']):
                raise ValueError('Per-target group counts disagree with saved aggregates')
        for a,b in [('W2','W0'),('W3','W0'),('W3','W2')]:
            numerator=group_data['hits'][a]-group_data['hits'][b]
            ci=bootstrap_ratio_ci(numerator,group_data['denominator'],**settings)
            mask=np.asarray(targets[a]['group'])==group
            differences=np.asarray(targets[a]['hit@20'])[mask]-np.asarray(targets[b]['hit@20'])[mask]
            results['rq2_pairs'].append({'group':group,'a':a,'b':b,'micro_recall_difference':ci,
                                        'relevant_interactions':group_data['relevant_interactions'],
                                        'relevant_unique_items':group_data['relevant_unique_items'],
                                        'users_with_targets':group_data['users_with_targets'],
                                        'targets_improved':int((differences>0).sum()),
                                        'targets_worsened':int((differences<0).sum()),
                                        'targets_tied':int((differences==0).sum())})
        print(f'User-clustered RQ2 analysis completed: {group}',flush=True)
    results['rq2_ungrouped_targets']=grouped.get('cold_unmapped',{}).get('relevant_interactions',0)
    reference=targets['W0']
    merged={'schema_version':1,'cohort':cohort,'target_identity':new['target_identity'],
            'values':{key:reference[key] for key in ('evaluation_index','target_item_index','group')}}
    merged['values'].update({f'hit@20_{arm}':values['hit@20'] for arm,values in targets.items()})
    private_dir.mkdir(parents=True,exist_ok=True)
    with merged_path.open('x',encoding='utf-8') as stream:
        json.dump(merged,stream,separators=(',',':'),allow_nan=False)
    results['rq2_private_merged_artifact']={**_reference(merged_path,output),'storage':validate_private_dir(private_dir)}
    eps_row=next(row for row in new['runs'] if row['configuration']['weight']=='W1_EPS')
    eps=load_users(new_path,new,eps_row)
    results['w1_eps_sensitivity']=[{'metric':metric,'a':'W1_EPS','b':'W1',
        **paired_comparison(eps['values'][metric],users['W1']['values'][metric],**settings)} for metric in ('ndcg@20','recall@20')]
    results['permutation_seeds']=[{'id':row['id'],'configuration':row['configuration'],'metrics':row['metrics'],
                                 'permutation_control':row['permutation_control'],
                                 'runtime_seconds':row['bounded_run']['resource_gate']['parent_wall_seconds']}
                                for row in new['runs'] if row['configuration']['weight']=='W2_SHUF']
    results.update(status='complete',elapsed_seconds=time.perf_counter()-started,
                   limitations=['validation_filter_selection','fixed_models_not_refitted_in_bootstrap',
                                'user_clusters_assumed_independent_conditional_on_fixed_catalog',
                                'pointwise_CIs_not_simultaneous','three_shuffle_seeds_are_not_a_formal_permutation_test'])
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8') as stream:
        json.dump(results,stream,indent=2,allow_nan=False);stream.write('\n')
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--private-dir',type=Path)
    parser.add_argument('--rq1-only',action='store_true',help='Use existing core artifacts without new model runs')
    args=parser.parse_args()
    config=json.loads(args.config.read_text());base=args.config.resolve().parent
    if args.rq1_only:
        analyze_rq1(base/config['primary_registry'],config['bootstrap'],args.output)
    else:
        if args.private_dir is None:
            parser.error('Full analysis requires --private-dir')
        analyze(config,base,args.output,args.private_dir)


if __name__=='__main__':
    main()

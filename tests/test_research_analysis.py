import json
from pathlib import Path
import pytest
import numpy as np

from gamerel.research_analysis import aligned_targets, load_users
from gamerel.validation import run_validation, save_validation_result


def test_artifact_loader_rejects_a_modified_user_file(tmp_path):
    result=run_validation({'data_dir':str((Path(__file__).parent/'fixtures').resolve()),
                           'evaluation':{'save_per_user':True},'runs':[{'id':'a','model':'turbocf'}]})
    output=tmp_path/'public.json';save_validation_result(result,output,private_dir=tmp_path/'private')
    registry=json.loads(output.read_text());row=registry['runs'][0]
    assert load_users(output,registry,row)['values']['evaluation_index']==[0,1]
    target=tmp_path/'private/a.json';target.write_text(target.read_text()+' ')
    with pytest.raises(ValueError,match='hash'):
        load_users(output,registry,row)


def test_target_alignment_uses_keys_not_just_equal_lengths():
    a={'evaluation_index':[0,0,1],'target_item_index':[1,2,1],
       'group':['low','high','low'],'hit@20':[1,0,0]}
    b={**a,'target_item_index':[2,1,1]}
    with pytest.raises(ValueError,match='align'):
        aligned_targets({'W0':a,'W2':b},2)


@pytest.mark.parametrize('users,items', [([.5],[1]),([0],[1.5]),([1,0],[1,1])])
def test_target_alignment_rejects_fractional_or_unsorted_identity(users,items):
    values={'evaluation_index':users,'target_item_index':items,'group':['low']*len(users),'hit@20':[0]*len(users)}
    with pytest.raises(ValueError,match='indices|order'):
        aligned_targets({'W0':values},2)


def test_user_cluster_totals_keep_multiple_targets_together_and_zero_target_users():
    a={'evaluation_index':[0,0,1],'target_item_index':[1,2,1],
       'group':['low','low','high'],'hit@20':[1,0,0]}
    b={**a,'hit@20':[1,1,0]}
    result=aligned_targets({'W0':a,'W2':b},3)
    assert result['low']['denominator'].tolist()==[2,0,0]
    assert result['low']['hits']['W0'].tolist()==[1,0,0]
    assert result['low']['hits']['W2'].tolist()==[2,0,0]
    assert result['low']['relevant_unique_items']==2
    assert result['low']['users_with_targets']==1


def test_saved_only_analysis_handles_empty_groups_and_separate_control_arms(tmp_path):
    from gamerel.research_analysis import analyze
    old_cfg={'data_dir':str((Path(__file__).parent/'fixtures').resolve()),
             'evaluation':{'k_values':[10,20],'batch_size':2,'save_per_user':True},
             'runs':[{'id':v,'model':'turbocf','weight':v,'filter_order':2} for v in ('W0','W1','W2','W3')]}
    old=run_validation(old_cfg);old['status']='complete'
    save_validation_result(old,tmp_path/'old.json',private_dir=tmp_path/'old_private')
    new_cfg=json.loads(json.dumps(old_cfg));new_cfg['evaluation'].update(item_groups=True,save_targets=True,tail_share=True)
    new_cfg['runs'] += [{'id':'eps','model':'turbocf','weight':'W1_EPS','filter_order':2}]
    new_cfg['runs'] += [{'id':f's{s}','model':'turbocf','weight':'W2_SHUF','permutation_seed':s,'filter_order':2} for s in (0,1,2)]
    new=run_validation(new_cfg);new['status']='complete'
    new['target_identity']=new['runs'][0]['target_metrics']['target_identity']
    for row in new['runs']:
        row['bounded_run']={'resource_gate':{'parent_wall_seconds':1}}
    save_validation_result(new,tmp_path/'new.json',private_dir=tmp_path/'new_private')
    result=analyze({'primary_registry':'old.json','research_registry':'new.json',
                    'bootstrap':{'n_resamples':16,'seed':9,'batch_size':4}},tmp_path,tmp_path/'analysis.json',tmp_path/'merged_private')
    assert result['status']=='complete' and len(result['rq1_pairs'])==12
    assert len(result['permutation_seeds'])==3 and len(result['w1_eps_sensitivity'])==2
    empty=[r for r in result['rq2_pairs'] if r['group']=='n_ge_100']
    assert all(r['micro_recall_difference']['estimate'] is None for r in empty)
    merged=json.loads((tmp_path/'merged_private/rq2_aligned_targets.json').read_text())
    assert set(merged['values'])=={'evaluation_index','target_item_index','group','hit@20_W0','hit@20_W2','hit@20_W3'}
    from gamerel.validation import sha256
    registry=json.loads((tmp_path/'new.json').read_text());info=registry['runs'][0]['per_target_artifact']
    target=(tmp_path/info['file']).resolve();original=json.loads(target.read_text())
    for kind in ('count','cold_hit'):
        payload=json.loads(json.dumps(original))
        if kind=='count':
            payload['target_identity']['count']+=1
        else:
            import hashlib
            payload['values']['group'][0]='cold_unmapped'
            payload['values']['target_item_index'][0]=registry['data']['train_items']
            payload['values']['hit@20'][0]=1
            identity={key:payload['values'][key] for key in ('evaluation_index','target_item_index','group')}
            payload['target_identity']['sha256']=hashlib.sha256(json.dumps(identity,separators=(',',':')).encode()).hexdigest()
            info['target_identity']=payload['target_identity']
            registry['target_identity']=payload['target_identity']
        target.write_text(json.dumps(payload));info['sha256']=sha256(target)
        (tmp_path/'new.json').write_text(json.dumps(registry))
        with pytest.raises(ValueError,match='identity|Cold'):
            analyze({'primary_registry':'old.json','research_registry':'new.json',
                     'bootstrap':{'n_resamples':8,'seed':9,'batch_size':4}},tmp_path,
                    tmp_path/f'invalid_{kind}.json',tmp_path/f'invalid_{kind}_private')


def test_rq1_only_analysis_needs_no_new_experiments(tmp_path):
    from gamerel.research_analysis import analyze_rq1
    cfg={'data_dir':str((Path(__file__).parent/'fixtures').resolve()),'evaluation':{'save_per_user':True},
         'runs':[{'id':v,'model':'turbocf','weight':v,'filter_order':2} for v in ('W0','W1','W2','W3')]}
    result=run_validation(cfg);result['status']='complete'
    save_validation_result(result,tmp_path/'old.json',private_dir=tmp_path/'private')
    analysis=analyze_rq1(tmp_path/'old.json',{'n_resamples':16,'seed':3,'batch_size':4},tmp_path/'rq1.json')
    assert analysis['status']=='complete' and len(analysis['rq1_pairs'])==12
    assert analysis['scope']=='exploratory_validation_after_filter_selection'

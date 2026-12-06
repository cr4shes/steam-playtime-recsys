"""Three fixed validation analyses and two minimal full-rank computations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from datetime import datetime,timezone

import numpy as np

from gamerel import benchmark
from gamerel.data import load_validation,matrix_from_train,SPLIT_FILES
from gamerel.report_checks import disjoint_targets,observability_strata,recommendation_length,rank_movement
from gamerel.targets import metric_values,bootstrap_means
from gamerel.turbocf import TurboCF
from gamerel.validation import sha256,code_revision,validate_private_dir
from gamerel.weighting import weights

ROOT=Path(__file__).resolve().parents[1]
GROUPS=('engaged','below_or_zero','missing')

def load(p):return json.loads(p.read_text(encoding='utf-8'))
def ref(path):return {'file':path.resolve().relative_to(ROOT).as_posix(),'sha256':sha256(path)}
def config_context(cfg,job):
    return {'status':'complete','created_utc':datetime.now(timezone.utc).isoformat(),
            'scope':'validation_only_posthoc_exploratory_December6_workload','configuration':cfg,'job':job,
            'code_revision':code_revision(ROOT),'source_sha256':{p.name:sha256(p) for p in sorted((ROOT/'src/gamerel').glob('*.py'))},
            'runner_sha256':sha256(Path(__file__)),'thread_environment':{n:os.environ.get(n) for n in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')}}
def input_hashes(cfg):
    return [{'file':n,'bytes':(ROOT/cfg['data_dir']/n).stat().st_size,'sha256':sha256(ROOT/cfg['data_dir']/n)} for s in ('train','valid') for n in SPLIT_FILES[s]]
def cache(arm):
    record_path=ROOT/'results/engaged_models'/(arm+'.json');record=load(record_path)
    path=ROOT/record['private_artifact']['file'];assert sha256(path)==record['private_artifact']['sha256']
    return path,record,ref(record_path)


def prepare(cfg,private):
    data=load_validation(ROOT/cfg['data_dir']);previous=load(ROOT/'results/engaged_targets.json')
    assert input_hashes(cfg)==previous['input_files']
    warm=data.users[data.users.isin(data.valid.user_id)];ui=warm.get_indexer(data.valid.user_id)
    old_path=ROOT/previous['target_artifact']['file'];assert sha256(old_path)==previous['target_artifact']['sha256']
    with np.load(old_path) as z:
        old_ui=z['target_user_index'];ii=z['target_item_index'];selected=z['n_relevant'][1]>0
        old_median=z['training_median'];old_engaged=z['eligible'][1]
    np.testing.assert_array_equal(ui,old_ui)
    known_codes=data.items.get_indexer(data.valid.item_id)
    np.testing.assert_array_equal(known_codes[ii<len(data.items)],ii[ii<len(data.items)])
    assert np.all(known_codes[ii>=len(data.items)]==-1)
    med=data.train.groupby('item_id').playtime_minutes.quantile(.5,interpolation='linear').reindex(data.items).to_numpy(float)
    np.testing.assert_array_equal(med,old_median)
    selected_targets=selected[ui]
    masks=disjoint_targets(data.valid.playtime_minutes.to_numpy(float),ii,med,selected_targets)
    np.testing.assert_array_equal(masks['engaged'],old_engaged)
    assert selected.sum()==21223 and len(warm)==50000
    total=data.train.groupby('user_id').size().reindex(warm).to_numpy(dtype=np.int64)
    observed=data.train.groupby('user_id').playtime_minutes.count().reindex(warm).to_numpy(dtype=np.int64)
    strata=observability_strata(observed,total)
    count={k:{'targets':int(v.sum()),'nonempty_users':int(len(np.unique(ui[v]))),
              'empty_users_in_fixed_cohort':int(selected.sum()-len(np.unique(ui[v]))),
              'cold_targets':int((v&(ii>=len(data.items))).sum())} for k,v in masks.items()}
    assert sum(v['targets'] for v in count.values())==int(selected_targets.sum())
    path=private/'plan.npz';assert not path.exists()
    np.savez_compressed(path,user_index=ui,item_index=ii,selected_users=selected,
                        masks=np.stack(list(masks.values())),training_medians=med,
                        training_rows_selected=data.users.get_indexer(warm[selected]),
                        observability=strata,total_training=total,observed_training=observed)
    return {'input_files':input_hashes(cfg),'cohort':previous['cohort'],
            'selected_cohort':{'users':int(selected.sum()),'sha256':hashlib.sha256(json.dumps(list(map(str,warm[selected])),separators=(',',':')).encode()).hexdigest()},
            'selected_user_targets':int(selected_targets.sum()),'applicable_targets':int(sum(count[k]['targets'] for k in GROUPS)),
            'counts':count,'stratum_sizes':[int((strata==i).sum()) for i in range(3)],'private_plan':ref(path),
            'source_target_record':ref(ROOT/'results/engaged_targets.json')}


def full_ranks(cfg,arm,private):
    prep=load(ROOT/'results/dec06_prepare.json');p=ROOT/prep['private_plan']['file'];assert sha256(p)==prep['private_plan']['sha256']
    with np.load(p) as z:
        ui=z['user_index'];ii=z['item_index'];selected=z['selected_users'];training_rows=z['training_rows_selected']
    data=load_validation(ROOT/cfg['data_dir']);assert input_hashes(cfg)==prep['input_files']
    binary=matrix_from_train(data.train,data.users,data.items)
    matrix=matrix_from_train(data.train,data.users,data.items,weights(data.train,arm,eps=.05))
    model=TurboCF(.5,1,2).fit(matrix)
    cached,record,record_ref=cache(arm)
    assert all(record['configuration']['model'][k]==v for k,v in cfg['model'].items())
    assert record['cohort']['sha256']==prep['cohort']['sha256'] and record['input_files']==prep['input_files']
    with np.load(cached) as z:previous_top=z['rankings'][selected]
    indices=np.flatnonzero(selected);positions=[[] for _ in range(50000)]
    for pos,user in enumerate(ui):
        if selected[user]:positions[user].append(pos)
    ranks=np.full(len(ui),-1,dtype=np.int16)
    for start in range(0,len(indices),256):
        batch=indices[start:start+256];rows=training_rows[start:start+256]
        history=matrix[rows];seen=binary[rows];scores=np.asarray(model.predict(history),float)
        assert np.isfinite(scores).all() and scores.shape==(len(batch),2473)
        for j,user in enumerate(batch):
            scores[j,seen[j].indices[seen[j].data!=0]]=-np.inf
            eligible=np.flatnonzero(np.isfinite(scores[j]));order=eligible[np.argsort(-scores[j,eligible],kind='stable')]
            np.testing.assert_array_equal(order[:20],previous_top[start+j])
            inverse=np.full(2473,-1,dtype=np.int16);inverse[order]=np.arange(1,len(order)+1)
            pos=np.asarray(positions[user],int);known=ii[pos]<2473
            ranks[pos[known]]=inverse[ii[pos[known]]];assert (ranks[pos[known]]>0).all()
    path=private/(arm+'_target_ranks.npz');assert not path.exists()
    np.savez_compressed(path,ranks=ranks,selected_evaluation_index=indices)
    return {'arm':arm,'input_files':prep['input_files'],'selected_cohort':prep['selected_cohort'],
            'score_users':len(indices),'full_rank_targets':int((ranks>0).sum()),
            'selected_cold_unrankable_targets':int((selected[ui]&(ii>=2473)).sum()),
            'cached_top20_exact_users':len(indices),'cached_model_record':record_ref,'private_ranks':ref(path),
            'model_timings_seconds':{**model.fit_timings_,'scoring':model.scoring_seconds_},'prediction_batches':model.prediction_batches_}


def paired_summary(a,b,draw_a,draw_b):
    delta=b-a;draws=draw_b-draw_a
    return {'W0':float(a.mean()),'W2':float(b.mean()),'difference_W2_minus_W0':float(delta.mean()),
            'ci95':np.quantile(draws,[.025,.975],method='linear').tolist(),
            'improved':int((delta>0).sum()),'worsened':int((delta<0).sum()),'tied':int((delta==0).sum())}


def analyze(cfg,private):
    prep=load(ROOT/'results/dec06_prepare.json')
    with np.load(ROOT/prep['private_plan']['file']) as z:
        ui=z['user_index'];ii=z['item_index'];selected=z['selected_users'];masks=z['masks'];med=z['training_medians']
        strata=z['observability'];total=z['total_training'];observed=z['observed_training']
    idx=np.flatnonzero(selected);local=np.full(50000,-1,dtype=int);local[idx]=np.arange(len(idx))
    truths=[];nrel=[]
    for mask in masks[:3]:
        truth=[set() for _ in idx]
        for u,item in zip(ui[mask],ii[mask]):truth[local[u]].add(int(item))
        truths.append(truth);nrel.append(np.array([len(t) for t in truth]))
    values={};rankings={};full={};refs=[];rank_refs=[]
    for arm in ('W0','W2'):
        path,r,rr=cache(arm);refs.append(rr)
        with np.load(path) as z:
            rankings[arm]=z['rankings'][selected];values[arm]=np.stack([metric_values(rankings[arm],t,k_values=(20,)) for t in truths])
        rank_path=ROOT/'results/dec06_ranks'/(arm+'.json');rank_record=load(rank_path);rank_refs.append(ref(rank_path))
        with np.load(ROOT/rank_record['private_ranks']['file']) as z:full[arm]=z['ranks']
    combined=np.concatenate([values[a].transpose(1,0,2).reshape(len(idx),6) for a in ('W0','W2')],axis=1)
    boot=bootstrap_means(combined,**cfg['bootstrap']);parts=[]
    for k,name in enumerate(GROUPS):
        active=nrel[k]>0
        a=values['W0'][k];b=values['W2'][k]
        fixed={m:paired_summary(a[:,j],b[:,j],boot[:,2*k+j],boot[:,6+2*k+j]) for j,m in enumerate(('recall@20','ndcg@20'))}
        if active.all():nonempty=fixed
        elif active.any():
            samples=bootstrap_means(np.c_[a[active],b[active]],**cfg['bootstrap'])
            nonempty={m:paired_summary(a[active,j],b[active,j],samples[:,j],samples[:,2+j]) for j,m in enumerate(('recall@20','ndcg@20'))}
        else:nonempty=None
        parts.append({'category':name,**prep['counts'][name],'fixed_users':len(idx),'empty_truth_policy':'zero',
                      'fixed_user_metrics':fixed,'nonempty_user_metrics':nonempty,
                      'rank_movement':rank_movement(full['W0'],full['W2'],masks[k])})
    lengths={};length_user=[]
    for arm in cfg['length']['arms']:
        path,_,rr=cache(arm);refs.append(rr)
        with np.load(path) as z:result,users=recommendation_length(z['rankings'],med)
        lengths[arm]=result;length_user.append(users)
    strata_results=[]
    with np.load(cache('W0')[0]) as z:a=z['values'][0,:,3]
    with np.load(cache('W2')[0]) as z:b=z['values'][0,:,3]
    for k,name in enumerate(cfg['observability']):
        sel=strata==k;samples=bootstrap_means(np.c_[a[sel],b[sel]],**cfg['bootstrap'])
        strata_results.append({'stratum':name,'users':int(sel.sum()),'metrics':paired_summary(a[sel],b[sel],samples[:,0],samples[:,1]),
                               'observed_fraction_range':[float((observed[sel]/total[sel]).min()),float((observed[sel]/total[sel]).max())],
                               'median_training_history_interactions':float(np.median(total[sel]))})
    artifact=private/'analysis_users.npz';assert not artifact.exists()
    np.savez_compressed(artifact,selected_evaluation_index=idx,W0_subgroup_metrics=values['W0'],W2_subgroup_metrics=values['W2'],
                        per_user_recommendation_mean_log1p=np.stack(length_user),observability_group=strata)
    return {'input_files':prep['input_files'],'selected_cohort':prep['selected_cohort'],'partition':parts,
            'inapplicable_targets':prep['counts']['inapplicable_observed_positive'],'length':lengths,'observability':strata_results,
            'bootstrap_settings':{**cfg['bootstrap'],'resampling_unit':'user','rng':'PCG64','confidence_level':.95,'quantile_method':'linear',
                                  'intervals':'pointwise_exploratory','fixed_user_draws_shared_across_three_categories':True},
            'source_model_records':refs,'full_rank_records':rank_refs,'private_analysis':ref(artifact)}


def worker(args):
    args.pid_file.write_text(str(os.getpid()),encoding='ascii');start=time.perf_counter()
    payload=load(args.config);cfg=payload['configuration'];job=payload['job'];private=args.private_dir.resolve()
    validate_private_dir(private);private.mkdir(parents=True,exist_ok=True)
    assert cfg['model']=={'alpha':.5,'power':1,'filter_order':2,'batch_size':256,'epsilon':.05}
    print('Starting '+job,flush=True)
    if job=='prepare':result=prepare(cfg,private)
    elif job in ('W0','W2'):result=full_ranks(cfg,job,private)
    else:result=analyze(cfg,private)
    result={**config_context(cfg,job),**result,'worker_seconds':time.perf_counter()-start,'benchmark':{'os_memory':benchmark.memory_snapshot()}}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print('Completed '+job,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--config',type=Path,required=True)
    p.add_argument('--phase',choices=['prepare','ranks','analysis']);p.add_argument('--private-dir',type=Path,required=True)
    p.add_argument('--log-dir',type=Path);p.add_argument('--worker',action='store_true');p.add_argument('--output',type=Path);p.add_argument('--pid-file',type=Path)
    args=p.parse_args()
    if args.worker:return worker(args)
    assert args.phase and args.log_dir;args.log_dir.mkdir(parents=True,exist_ok=True);cfg=load(args.config)
    jobs=['W0','W2'] if args.phase=='ranks' else [args.phase]
    original=benchmark.subprocess.Popen;active={}
    def launch(command,*a,**kw):
        if len(command)>3 and command[1:4]==['-B','-m','gamerel.benchmark']:
            command=[command[0],'-B',str(Path(__file__).resolve()),*command[4:]]
            if args.phase=='analysis':kw['env']={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
            with active['log'].open('x',encoding='utf-8') as log:return original(command,*a,stdout=log,stderr=subprocess.STDOUT,**kw)
        return original(command,*a,**kw)
    benchmark.subprocess.Popen=launch
    try:
        for job in jobs:
            output=ROOT/(f'results/dec06_ranks/{job}.json' if args.phase=='ranks' else f'results/dec06_{job}.json')
            active['log']=args.log_dir/(job+'.log')
            with tempfile.TemporaryDirectory(prefix='dec06-') as tmp:
                config_path=Path(tmp)/'job.json';config_path.write_text(json.dumps({'configuration':cfg,'job':job}),encoding='utf-8')
                result=benchmark.run_guarded(config_path,output,args.private_dir,120,1792)
                if result:raise RuntimeError('Guarded job failed; evidence preserved; stopped')
            print('Passed '+job,flush=True)
    finally:benchmark.subprocess.Popen=original


if __name__=='__main__':main()

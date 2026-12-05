"""Fixed post-hoc target analysis with original model mathematics and resource gate."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

import numpy as np
from scipy.stats import spearmanr

from gamerel import benchmark
from gamerel.data import load_validation, matrix_from_train, SPLIT_FILES
from gamerel.targets import build_targets, metric_values, bootstrap_means, global_shuffle, DEFINITIONS, METRICS
from gamerel.turbocf import TurboCF
from gamerel.validation import sha256, code_revision, validate_private_dir
from gamerel.weighting import weights, shuffle_w2_weights

ROOT=Path(__file__).resolve().parents[1]
PAIRS=(('W2','W0'),('W2','W2_SHUF0'),('W2','W2_SHUF1'),('W2','W2_SHUF2'),('W2','GLOBAL'),('GLOBAL','GLOBAL_SHUF0'))


def load(path):return json.loads(path.read_text(encoding='utf-8'))
def distribution(x):
    x=np.asarray(x,dtype=float)
    return {'count':len(x),'mean':float(x.mean()) if len(x) else None,'std':float(x.std()) if len(x) else None,
            'quantiles':{str(q):float(np.quantile(x,q)) for q in (0,.1,.5,.9,1)} if len(x) else None}
def source():return {p.name:sha256(p) for p in sorted((ROOT/'src/gamerel').glob('*.py'))}
def context(cfg,job):
    return {'schema_version':1,'status':'complete','created_utc':datetime.now(timezone.utc).isoformat(),
            'scope':'secondary_posthoc_exploratory_validation_not_original_RQ1_replacement',
            'configuration':cfg,'job':job,'code_revision':code_revision(ROOT),'source_sha256':source(),
            'runner_sha256':sha256(Path(__file__)),'environment':{'python':sys.version.split()[0],
            'packages':{n:importlib.metadata.version(n) for n in ('numpy','scipy','pandas')},
            'thread_environment':{n:os.environ.get(n) for n in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS')}}}
def inputs(cfg):
    return [{'file':n,'bytes':(ROOT/cfg['data_dir']/n).stat().st_size,'sha256':sha256(ROOT/cfg['data_dir']/n)}
            for s in ('train','valid') for n in SPLIT_FILES[s]]
def private_info(path):return {'file':path.resolve().relative_to(ROOT).as_posix(),'sha256':sha256(path)}


def prepare(cfg,private_dir):
    data=load_validation(ROOT/cfg['data_dir']);plan=build_targets(data.train,data.valid,data.users,data.items)
    assert len(plan['warm_users'])==50000 and len(data.valid)==116314
    private=private_dir/'targets.npz';assert not private.exists()
    np.savez_compressed(private,evaluation_index=np.arange(50000),target_user_index=plan['user_index'],
                        target_item_index=plan['item_index'],eligible=np.stack([plan['masks'][d] for d in DEFINITIONS]),
                        n_relevant=np.stack([plan['n_relevant'][d] for d in DEFINITIONS]),
                        training_median=plan['thresholds']['median'],training_q75=plan['thresholds']['q75'])
    train_missing=data.train.playtime_minutes.isna().groupby(data.train.user_id).mean().reindex(plan['warm_users']).to_numpy()
    valid_missing=data.valid.playtime_minutes.isna().groupby(data.valid.user_id).mean().reindex(plan['warm_users']).to_numpy()
    missingness={}
    for d in DEFINITIONS[1:]:
        eligible=plan['n_relevant'][d]>0
        missingness[d]={}
        for label,mask in [('eligible_users',eligible),('empty_target_users',~eligible)]:
            missingness[d][label]={'count':int(mask.sum()),'training_missing_fraction':distribution(train_missing[mask]),
                                  'validation_missing_fraction':distribution(valid_missing[mask]),
                                  'users_all_validation_durations_missing':int((valid_missing[mask]==1).sum()),
                                  'users_all_training_durations_missing':int((train_missing[mask]==1).sum())}
    return {'input_files':inputs(cfg),'cohort':plan['cohort'],'counts':plan['counts'],
            'target_identity_sha256':plan['target_identity_sha256'],'target_artifact':private_info(private),
            'ownership_targets':len(data.valid),'missingness':missingness,
            'threshold_policy':{'fit':'observed_training_durations_including_zero','interpolation':'linear',
                                'quantile_ties':'greater_or_equal_with_positive_validation_duration',
                                'games_without_observed_training_duration':int((plan['observed_train_counts']==0).sum()),
                                'cold_items':'excluded_for_relative_thresholds_retained_as_misses_for_h60'}}


def original_reference(arm):
    if arm['id'] in ('GLOBAL','GLOBAL_SHUF0'):
        path=ROOT/'results/dec05_controls/dec05_GLOBAL_1E9.json';r=load(path);row=r['runs'][0]
    else:
        path=ROOT/'results/dec04_validation.json';r=load(path)
        row=next(x for x in r['runs'] if x['id']==('dec04_SHUF'+str(arm['seed']) if arm['weight']=='W2_SHUF' else 'dec04_'+arm['id']))
    return path,r,row


def model_job(cfg,arm,private_dir):
    data=load_validation(ROOT/cfg['data_dir']);p=build_targets(data.train,data.valid,data.users,data.items)
    prep=load(ROOT/'results/engaged_targets.json')
    assert p['counts']==prep['counts'] and p['cohort']==prep['cohort'] and p['target_identity_sha256']==prep['target_identity_sha256']
    control=None;base=None
    if arm['weight']=='GLOBAL_SHUF':base,w,control=global_shuffle(data.train,seed=arm['seed'])
    elif arm['weight']=='W2_SHUF':
        base=weights(data.train,'W2');w,control=shuffle_w2_weights(data.train,base,arm['seed'])
    else:w=weights(data.train,arm['weight'],lam=arm['lambda'],eps=.05,c=60)
    binary=matrix_from_train(data.train,data.users,data.items)
    matrix=matrix_from_train(data.train,data.users,data.items,w)
    same_topology=bool(np.array_equal(binary.indptr,matrix.indptr) and np.array_equal(binary.indices,matrix.indices))
    codes=data.items.get_indexer(data.train.item_id);n=np.bincount(codes,minlength=len(data.items))
    means=np.bincount(codes,weights=w.astype(float),minlength=len(n))/n
    missing=data.train.playtime_minutes.isna().to_numpy()
    missing_fraction=np.bincount(codes[missing],minlength=len(n))/n
    if base is not None:
        before=np.bincount(codes,weights=base.astype(float),minlength=len(n))/n
        np.testing.assert_array_equal(means,before)
        np.testing.assert_array_equal(w[missing],base[missing])
        assert same_topology and control['per_item_multisets_preserved'] and control['changed_edges']>0
        control.update(per_item_means_byte_identical=True,ownership_topology_unchanged=True,missing_weights_byte_identical=True)
    mechanism={'per_item_mean_weights':distribution(means),'maximum_absolute_mean_deviation_from_0_525':float(np.max(np.abs(means-.525))),
               'item_mean_vs_missing_fraction_spearman':float(spearmanr(means,missing_fraction).statistic) if np.std(means)>0 else None,
               'ownership_topology_same_as_binary':same_topology,'training_graph_edges':matrix.nnz,
               'missing_weights':distribution(w[missing]),'permutation':control}
    del base,codes,w
    model=TurboCF(alpha=.5,power=1,filter_order=2).fit(matrix)
    rankings=np.empty((50000,20),dtype=np.int32)
    for start in range(0,50000,256):
        rows=p['training_rows'][start:start+256];history=matrix[rows];owned=binary[rows]
        scores=np.asarray(model.predict(history),dtype=float)
        assert scores.shape==(len(rows),len(data.items)) and np.isfinite(scores).all()
        for j in range(len(rows)):
            mask=owned[j];scores[j,mask.indices[mask.data!=0]]=-np.inf
            eligible=np.flatnonzero(np.isfinite(scores[j]));assert len(eligible)>=20
            rankings[start+j]=eligible[np.argsort(-scores[j,eligible],kind='stable')[:20]]
    values=np.stack([metric_values(rankings,p['truth'][d]) for d in DEFINITIONS])
    if arm['id']!='GLOBAL_SHUF0':
        path,ref,row=original_reference(arm);old=load((path.parent/row['per_user_artifact']['file']).resolve())
        assert p['cohort']['sha256']==old['cohort']['sha256'] and inputs(cfg)==ref['input_files']
        for i,m in ((1,'recall@20'),(3,'ndcg@20')):np.testing.assert_array_equal(values[0,:,i],old['values'][m])
        reused_check={'original_record':path.relative_to(ROOT).as_posix(),'original_record_sha256':sha256(path),
                      'ownership_R20_N20_per_user_exact':True}
    else:reused_check={'new_negative_control':True}
    public={}
    for k,d in enumerate(DEFINITIONS):
        eligible=p['n_relevant'][d]>0
        public[d]={'A':{'users':int(eligible.sum()),'targets':int(p['n_relevant'][d].sum()),
                         **{m:float(values[k,eligible,i].mean()) for i,m in enumerate(METRICS)}},
                   'B':{'users':50000,'targets':int(p['n_relevant'][d].sum()),'empty_truth_policy':'zero',
                         **{m:float(values[k,:,i].mean()) for i,m in enumerate(METRICS)}}}
    private=private_dir/(arm['id']+'.npz');assert not private.exists()
    np.savez_compressed(private,evaluation_index=np.arange(50000),rankings=rankings,values=values,
                        per_item_mean_weights=means,per_item_missing_fraction=missing_fraction)
    return {'arm':arm,'input_files':inputs(cfg),'cohort':p['cohort'],'target_identity_sha256':p['target_identity_sha256'],
            'metrics':public,'mechanism':mechanism,'private_artifact':private_info(private),'ownership_reconciliation':reused_check,
            'model_timings_seconds':{**model.fit_timings_,'scoring':model.scoring_seconds_},'prediction_batches':model.prediction_batches_}


def analyze(cfg,job,private_dir):
    prepared=load(ROOT/'results/engaged_targets.json');definition=job['definition'];cohort=job['cohort']
    k=DEFINITIONS.index(definition)
    with np.load(private_dir/'targets.npz') as z:eligible=z['n_relevant'][k]>0
    selection=eligible if cohort=='A' else np.ones(50000,dtype=bool)
    names=list(dict.fromkeys([x for pair in PAIRS for x in pair]));values={};references=[]
    for name in names:
        record_path=ROOT/'results/engaged_models'/(name+'.json');record=load(record_path)
        info=record['private_artifact'];path=ROOT/info['file'];assert sha256(path)==info['sha256']
        assert record['cohort']==prepared['cohort'] and record['target_identity_sha256']==prepared['target_identity_sha256']
        with np.load(path) as z:values[name]=z['values'][k,selection,:]
        references.append({'file':record_path.relative_to(ROOT).as_posix(),'sha256':sha256(record_path)})
    matrix=np.concatenate([values[name] for name in names],axis=1)
    samples=bootstrap_means(matrix,**{k:cfg['bootstrap'][k] for k in ('n_resamples','seed','batch_size')})
    findings=[]
    for a,b in PAIRS:
        ia=names.index(a)*4;ib=names.index(b)*4
        for i,metric in enumerate(METRICS):
            x,y=values[a][:,i],values[b][:,i];delta=x-y
            draws=samples[:,ia+i]-samples[:,ib+i];baseline=samples[:,ib+i]
            relative=np.divide(draws,baseline,out=np.full(len(draws),np.nan),where=baseline!=0)
            finite=relative[np.isfinite(relative)]
            findings.append({'a':a,'b':b,'metric':metric,'users':len(delta),'mean_a':float(x.mean()),'mean_b':float(y.mean()),
                             'mean_difference':float(delta.mean()),'relative_difference':float(delta.mean()/y.mean()) if y.mean()!=0 else None,
                             'improved':int((delta>0).sum()),'worsened':int((delta<0).sum()),'tied':int((delta==0).sum()),
                             'ci95':np.quantile(draws,[.025,.975],method='linear').tolist(),
                             'relative_ci95':np.quantile(finite,[.025,.975],method='linear').tolist() if len(finite) else None,
                             'relative_undefined_resamples':int(len(draws)-len(finite))})
    return {'definition':definition,'cohort_policy':cohort,'users':int(selection.sum()),
            'eligible_users':int(eligible.sum()),'target_artifact':prepared['target_artifact'],'model_artifacts':references,
            'bootstrap_settings':{**cfg['bootstrap'],'resampling_unit':'user','rng':'PCG64','confidence_level':.95,
                                  'relative_interval':'paired_resampled_mean_difference_divided_by_resampled_baseline_mean',
                                  'intervals':'pointwise_exploratory_not_simultaneous','matrix_sum':'tested_multinomial_counts'},
            'comparisons':findings}


def worker(args):
    args.pid_file.write_text(str(os.getpid()),encoding='ascii');start=time.perf_counter()
    payload=load(args.config);cfg=payload['configuration'];job=payload['job']
    private_dir=args.private_dir.resolve();validate_private_dir(private_dir);private_dir.mkdir(parents=True,exist_ok=True)
    assert cfg['model']=={'method':'turbocf','alpha':.5,'power':1,'filter_order':2,'c_minutes':60,'epsilon':.05,'batch_size':256}
    print('Starting '+job['id'],flush=True)
    if job['phase']=='prepare':result=prepare(cfg,private_dir)
    elif job['phase']=='models':result=model_job(cfg,job['arm'],private_dir)
    else:result=analyze(cfg,job,private_dir)
    result={**context(cfg,job),**result,'worker_seconds':time.perf_counter()-start,'benchmark':{'os_memory':benchmark.memory_snapshot()}}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print('Completed '+job['id'],flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,required=True);p.add_argument('--phase',choices=['prepare','models','analysis'])
    p.add_argument('--private-dir',type=Path,required=True);p.add_argument('--log-dir',type=Path)
    p.add_argument('--worker',action='store_true');p.add_argument('--output',type=Path);p.add_argument('--pid-file',type=Path)
    args=p.parse_args()
    if args.worker:return worker(args)
    assert args.phase and args.log_dir;args.log_dir.mkdir(parents=True,exist_ok=True)
    cfg=load(args.config)
    if args.phase=='prepare':jobs=[{'id':'targets','phase':'prepare'}]
    elif args.phase=='models':
        assert len(cfg['arms'])==9
        jobs=[{'id':a['id'],'phase':'models','arm':a} for a in cfg['arms']]
    else:jobs=[{'id':d+'_'+c,'phase':'analysis','definition':d,'cohort':c} for d in DEFINITIONS[1:] for c in ('A','B')]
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
            output=ROOT/('results/engaged_targets.json' if args.phase=='prepare' else
                         f'results/engaged_{"models" if args.phase=="models" else "paired"}/{job["id"]}.json')
            active['log']=args.log_dir/(job['id']+'.log')
            with tempfile.TemporaryDirectory(prefix='engaged-') as tmp:
                single=Path(tmp)/'job.json';single.write_text(json.dumps({'configuration':cfg,'job':job}),encoding='utf-8')
                result=benchmark.run_guarded(single,output,args.private_dir,120,1792)
                if result:raise RuntimeError('Guarded job failed; output/log evidence preserved; stopped')
            print('Passed '+job['id'],flush=True)
    finally:benchmark.subprocess.Popen=original


if __name__=='__main__':main()

"""Bounded spectral measurements and three explicit validation diagnostic controls.

The canonical Turbo-CF, weights, evaluator and benchmark resource gate are reused.
Spectral rescaling is confined to the clearly labelled diagnostic subclass.
"""
import argparse
import copy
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
from scipy.linalg import eigvalsh
from scipy.stats import spearmanr

from gamerel import benchmark, validation
from gamerel.data import load_validation, matrix_from_train, SPLIT_FILES
from gamerel.grouping import popularity_tail
from gamerel.paths import public_configuration
from gamerel.turbocf import TurboCF
from gamerel.weighting import weights

ROOT=Path(__file__).resolve().parents[1]


def context(config):
    return {**public_configuration(config,repository=ROOT,runtime_data_dir=ROOT/config['data_dir']),
            'created_utc':datetime.now(timezone.utc).isoformat(),'code_revision':validation.code_revision(ROOT),
            'source_sha256':{p.name:validation.sha256(p) for p in sorted((ROOT/'src/gamerel').glob('*.py'))},
            'diagnostic_script_sha256':validation.sha256(Path(__file__)),
            'diagnostic_environment':{'python':sys.version.split()[0],
                                      'packages':{n:importlib.metadata.version(n) for n in ('numpy','scipy','pandas')}}}


def global_check(train,actual,lam,eps):
    minutes=train.playtime_minutes.to_numpy(dtype=float)
    seen=np.isfinite(minutes);observed=minutes[seen];ordered=np.sort(observed)
    expected=np.full(len(train),eps+(1-eps)*.5,dtype=np.float32)
    expected[seen]=(eps+(1-eps)*(np.searchsorted(ordered,observed,'left')+np.searchsorted(ordered,observed,'right'))/(2*len(ordered))).astype(np.float32)
    counts=train.groupby('item_id').playtime_minutes.count()
    bound=(1-eps)*float(counts.max())/(float(counts.max())+lam)
    error=np.abs(actual.astype(float)-expected)
    assert float(error.max()) <= bound+1e-7
    assert np.array_equal(actual[~seen],expected[~seen])
    assert np.isfinite(actual).all() and (actual>0).all()
    return {'lambda':lam,'epsilon':eps,'global_midrank_reference_fit':'observed_training_durations_including_zero',
            'maximum_observed_durations_per_item':int(counts.max()),'analytic_max_weight_deviation_bound':bound,
            'float32_rounding_allowance':1e-7,'measured_max_abs_weight_deviation':float(error.max()),
            'mean_abs_weight_deviation':float(error.mean()),'observed_interactions':int(seen.sum()),
            'missing_interactions':int((~seen).sum()),'missing_weights_exactly_neutral':True,
            'all_weights_positive_finite':True,'global_reference_sha256':hashlib.sha256(expected.tobytes()).hexdigest(),
            'actual_weights_sha256':hashlib.sha256(actual.tobytes()).hexdigest(),
            'interpretation':'finite_lambda_1e9_approximation_not_exact_infinite_lambda'}


def spectrum_worker(cfg):
    start=time.perf_counter();run=cfg['runs'][0]
    assert run['weight'] in ('W0','W2') and run['alpha'] in (.3,.5,.7)
    assert run['filter_order']==2 and run['power']==1
    data=load_validation(ROOT/cfg['data_dir'])
    w=weights(data.train,run['weight'],eps=.05)
    matrix=matrix_from_train(data.train,data.users,data.items,w)
    model=TurboCF(run['alpha'],1,2).fit(matrix)
    tick=time.perf_counter();eigenvalues=eigvalsh(model.graph,check_finite=True,driver='evr')
    eigen_seconds=time.perf_counter()-tick
    assert len(eigenvalues)==2473 and np.isfinite(eigenvalues).all()
    largest=float(eigenvalues[-1]);radius=float(np.max(np.abs(eigenvalues)))
    if run['alpha']==.5:assert abs(radius-1)<1e-10
    warm=set(data.valid.user_id);batch=[u for u in data.users if u in warm][:256]
    rows=data.users.get_indexer(batch);scores=model.predict(matrix[rows])
    binary=matrix_from_train(data.train,data.users,data.items)
    for i,row in enumerate(rows):scores[i,binary[row].indices]=-np.inf
    finite=np.isfinite(scores)
    mean=np.divide(np.where(finite,scores,0).sum(axis=0),finite.sum(axis=0),
                   out=np.full(len(data.items),np.nan),where=finite.sum(axis=0)>0)
    popularity=np.asarray(binary.sum(axis=0)).ravel();valid=np.isfinite(mean)
    result={**context(cfg),'status':'complete','scope':'full_training_item_spectrum_fixed256_validation_score_correlation',
            'input_files':[{'file':n,'bytes':(ROOT/cfg['data_dir']/n).stat().st_size,'sha256':validation.sha256(ROOT/cfg['data_dir']/n)} for s in ('train','valid') for n in SPLIT_FILES[s]],
            'mapping':{'items_sha256':hashlib.sha256('\n'.join(map(str,data.items)).encode()).hexdigest()},
            'eigenvalues':eigenvalues.tolist(),'maximum_eigenvalue':largest,'spectral_radius':radius,
            'minimum_eigenvalue':float(eigenvalues[0]),'eigenvalues_gt_2':int((eigenvalues>2).sum()),
            'eigenvalues_gt_2_plus_1e_minus10_tolerance':int((eigenvalues>2+1e-10).sum()),
            'dominant_second_order_response':2*largest-largest**2,
            'eigensolver':{'method':'scipy.linalg.eigvalsh','driver':'evr','matrix_dtype':'float64','full_spectrum':True},
            'score_cohort':{'count':256,'sha256':hashlib.sha256(json.dumps(list(map(str,batch)),separators=(',',':')).encode()).hexdigest()},
            'popularity_vs_mean_eligible_score_spearman':float(spearmanr(popularity[valid],mean[valid]).statistic),
            'eligible_negative_scores':int((scores[finite]<0).sum()),'eligible_scores':int(finite.sum()),
            'timings_seconds':{**model.fit_timings_,'full_spectrum':eigen_seconds,'worker_total':time.perf_counter()-start}}
    return result


def control_worker(cfg,private_dir):
    requested=cfg['runs'][0];variant=requested['diagnostic_variant']
    assert variant in ('spectral_rescale','original_linear','global_percentile_endpoint')
    assert requested['model']=='turbocf' and requested['power']==1
    if variant=='global_percentile_endpoint':
        assert (requested['weight'],requested['alpha'],requested['filter_order'],requested['lambda'])==('W3',.5,2,1e9)
    else:
        assert requested['weight']=='W0' and requested['alpha']==.7
        assert requested['filter_order']==(2 if variant=='spectral_rescale' else 1)
    canonical={k:copy.deepcopy(cfg[k]) for k in ('data_dir','evaluation','runs')}
    canonical['data_dir']=str(ROOT/cfg['data_dir'])
    canonical['runs'][0].pop('diagnostic_variant')
    observed={};original_model=validation.TurboCF;original_weights=validation.weights
    class Observed(original_model):
        def fit(self,train):
            if variant=='spectral_rescale':
                graph=super().build_graph(train);graph_seconds=self.fit_timings_['graph_construction']
                t=time.perf_counter();maximum=float(eigvalsh(graph,subset_by_index=[len(graph)-1,len(graph)-1],driver='evr')[0])
                observed['spectral_rescale']={'original_lambda_max':maximum,'operation':'P/lambda_max(P)',
                                             'label':'diagnostic_variant_not_original_TurboCF','eigenvalue_seconds':time.perf_counter()-t}
                self.fit_from_graph(graph/maximum)
                self.fit_timings_['graph_construction']=graph_seconds
            else:super().fit(train)
            observed['model']=self
            return self
    def checked_weights(train,variant_name,*a,**kw):
        actual=original_weights(train,variant_name,*a,**kw)
        if variant=='global_percentile_endpoint':observed['global_endpoint_check']=global_check(train,actual,1e9,.05)
        return actual
    validation.TurboCF=Observed;validation.weights=checked_weights
    try:result=validation.run_validation(canonical,base_dir=ROOT,progress=True)
    finally:validation.TurboCF=original_model;validation.weights=original_weights
    result.update(context(cfg),status='complete',scope='validation_only_explicit_diagnostic_control',diagnostic_variant=variant)
    row=result['runs'][0]
    row['configuration']['diagnostic_variant']=variant
    if 'spectral_rescale' in observed:
        result['spectral_rescale']=observed['spectral_rescale'];row['configuration']['graph_rescaling']=observed['spectral_rescale']
    if 'global_endpoint_check' in observed:result['global_endpoint_check']=observed['global_endpoint_check']
    model=observed['model'];result['benchmark']={'os_memory':benchmark.memory_snapshot(),
         'phase_seconds':{**model.fit_timings_,'scoring':model.scoring_seconds_},'prediction_batches':model.prediction_batches_}
    return result


def worker(args):
    args.pid_file.write_text(str(os.getpid()),encoding='ascii')
    cfg=json.loads(args.config.read_text(encoding='utf-8'))
    assert len(cfg['runs'])==1 and not args.output.exists()
    print('Starting '+cfg['runs'][0]['id'],flush=True)
    if cfg['mode']=='spectrum':
        result=spectrum_worker(cfg);result['benchmark']={'os_memory':benchmark.memory_snapshot()}
        with args.output.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    else:
        result=control_worker(cfg,args.private_dir)
        validation.save_validation_result(result,args.output,private_dir=args.private_dir.resolve())
    print('Completed '+cfg['runs'][0]['id'],flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,required=True);p.add_argument('--output-dir',type=Path)
    p.add_argument('--private-dir',type=Path,required=True);p.add_argument('--log-dir',type=Path)
    p.add_argument('--worker',action='store_true');p.add_argument('--output',type=Path);p.add_argument('--pid-file',type=Path)
    args=p.parse_args()
    if args.worker:return worker(args)
    assert args.output_dir and args.log_dir
    args.output_dir.mkdir(parents=True,exist_ok=True);args.log_dir.mkdir(parents=True,exist_ok=True)
    cfg=json.loads(args.config.read_text(encoding='utf-8'))
    assert len(cfg['runs'])==(6 if cfg['mode']=='spectrum' else 3)
    original_popen=benchmark.subprocess.Popen;active={}
    def launch(command,*a,**kw):
        if len(command)>3 and command[1:4]==['-B','-m','gamerel.benchmark']:
            command=[command[0],'-B',str(Path(__file__).resolve()),*command[4:]]
            with active['log'].open('x',encoding='utf-8') as log:return original_popen(command,*a,stdout=log,stderr=subprocess.STDOUT,**kw)
        return original_popen(command,*a,**kw)
    benchmark.subprocess.Popen=launch
    try:
        for run in cfg['runs']:
            single=copy.deepcopy(cfg);single['runs']=[run]
            active['log']=args.log_dir/(run['id']+'.log')
            with tempfile.TemporaryDirectory(prefix='gamerel-dec05-') as temp:
                config_path=Path(temp)/'config.json';config_path.write_text(json.dumps(single),encoding='utf-8')
                exit_code=benchmark.run_guarded(config_path,args.output_dir/(run['id']+'.json'),args.private_dir,120,1792)
                if exit_code:raise RuntimeError('Stopped after failed guarded diagnostic; preserve output/logs')
            print('Passed '+run['id'],flush=True)
    finally:benchmark.subprocess.Popen=original_popen


if __name__=='__main__':main()

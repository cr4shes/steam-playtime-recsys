"""Verify reuse and the full-training lambda-zero anchor; never reads the test split."""
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from gamerel.benchmark import available_memory, memory_snapshot
from gamerel.data import load_validation
from gamerel.validation import sha256, code_revision
from gamerel.weighting import weights


def main():
    root=Path(__file__).resolve().parents[1];output=root/'results/early_dec05_reuse.json'
    if output.exists():raise FileExistsError('Reuse record exists; preserve earlier verification')
    started=time.perf_counter();memory=available_memory();ceiling=1792*2**20
    if memory['available_physical_bytes']//2<ceiling:raise RuntimeError('Available RAM fails the established preflight')
    source=root/'results/dec04_validation.json';old=json.loads(source.read_text())
    data_dir=root/'data/raw/cpgrec_steam'
    assert old['status']=='complete'
    for info in old['input_files']:
        assert 'test' not in info['file']
        path=data_dir/info['file'];assert path.stat().st_size==info['bytes'] and sha256(path)==info['sha256']
    scientific=('data.py','weighting.py','turbocf.py','evaluation.py','models.py','grouping.py')
    hashes={name:sha256(root/'src/gamerel'/name) for name in scientific}
    assert all(value==old['source_sha256'][name] for name,value in hashes.items())
    declared=json.loads((root/'configs/early_dec05_alpha.json').read_text())
    assert all(old['evaluation'][key]==value for key,value in declared['evaluation'].items())
    core=[row for row in old['runs'] if row['configuration']['weight'] in ('W0','W1','W2','W3')]
    assert len(core)==4
    for row in core:
        cfg=row['configuration']
        assert all(cfg[key]==value for key,value in {'model':'turbocf','alpha':.5,'power':1,'filter_order':2,
                   'c_minutes':60,'lambda':15,'epsilon':.05,'weight_scale':1,'permutation_seed':None}.items())
        assert row['metrics']['evaluated_users']==50000
        assert row['per_user_artifact']['cohort']==old['cohort']
        for key in ('per_user_artifact','per_target_artifact'):
            info=row[key];assert sha256(source.parent/info['file'])==info['sha256']
    data=load_validation(data_dir)
    assert data.integrity==old['data']['integrity']
    w2=weights(data.train,'W2',eps=.05)
    w3_zero=weights(data.train,'W3',lam=0,eps=.05)
    assert np.array_equal(w2,w3_zero), 'Scientific invariant failed: W3(lambda=0) differs from W2'
    assert w2.tobytes()==w3_zero.tobytes()
    peak=memory_snapshot();elapsed=time.perf_counter()-started
    if max(peak['peak_working_set_bytes'],peak['peak_pagefile_usage_bytes'])>ceiling or elapsed>120:
        raise RuntimeError('Invariant verification exceeded the established resource budget')
    result={'status':'passed','created_utc':datetime.now(timezone.utc).isoformat(),
            'study_label':'early_Dec05_executed_on_Dec04','source_registry':{'file':source.name,'sha256':sha256(source)},
            'input_files':old['input_files'],'mapping':old['mapping'],'cohort':old['cohort'],
            'evaluation':old['evaluation'],'item_group_definition':old['item_group_definition'],
            'tail_definition':old['tail_definition'],'target_identity':old['target_identity'],
            'scientific_source_sha256':hashes,'code_revision':code_revision(root),
            'reusable_alpha_half_ids':[row['id'] for row in core],
            'reuse_basis':'exact scientific source/input/mapping/evaluation/settings/artifact hashes; intervening source edits affect portable serialization and bounded CLI only',
            'lambda_zero_equivalence':{'training_interactions':len(data.train),'all_float32_weights_byte_identical':True,
                  'weight_bytes_sha256':hashlib.sha256(w2.tobytes()).hexdigest(),'epsilon':.05,
                  'missing_policy':'neutral_percentile_0.5_for_both','anchor_run':'dec04_W2'},
            'timings_seconds':elapsed,'peak_memory':peak,'memory_before':memory,
            'scope':'train_validation_integrity_and_weight_invariant_only_no_scoring'}
    with output.open('x',encoding='utf-8') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps({'status':'passed','reused_core_runs':4,'training_weight_rows_equal':len(data.train),'seconds':elapsed}),flush=True)


if __name__=='__main__':main()

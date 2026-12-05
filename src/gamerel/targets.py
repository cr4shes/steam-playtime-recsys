"""Secondary post-hoc validation relevance; never used to fit recommendation models."""
from __future__ import annotations

import hashlib
import json
import numpy as np
import pandas as pd

from .weighting import weights, shuffle_w2_weights

DEFINITIONS=('ownership','median','q75','h60')
METRICS=('recall@10','recall@20','ndcg@10','ndcg@20')


def build_targets(train,valid,users,items):
    if valid.duplicated(['user_id','item_id']).any():
        raise ValueError('duplicate validation interactions')
    observed=train.groupby('item_id').playtime_minutes
    counts=observed.count().reindex(items,fill_value=0).to_numpy(dtype=int)
    thresholds={name:observed.quantile(q,interpolation='linear').reindex(items).to_numpy(dtype=float)
                for name,q in (('median',.5),('q75',.75))}
    warm=users[users.isin(valid.user_id)]
    ui=warm.get_indexer(valid.user_id)
    item_order={item:i for i,item in enumerate(items)}
    cold=pd.unique(valid.loc[~valid.item_id.isin(items),'item_id'])
    item_order.update({item:len(items)+i for i,item in enumerate(cold)})
    ii=np.array([item_order[x] for x in valid.item_id],dtype=np.int64)
    duration=valid.playtime_minutes.to_numpy(dtype=float)
    has_observed_train=np.zeros(len(valid),dtype=bool)
    known=ii<len(items);has_observed_train[known]=counts[ii[known]]>0
    if (np.isfinite(duration)&(duration<0)).any() or np.isinf(duration).any():
        raise ValueError('Observed validation durations must be finite and nonnegative')
    masks={'ownership':ui>=0};counts_out={}
    for definition in DEFINITIONS[1:]:
        reason=np.full(len(valid),'eligible',dtype=object)
        if definition!='h60':
            threshold=np.full(len(valid),np.nan)
            known=ii<len(items);threshold[known]=thresholds[definition][ii[known]]
            reason[(~np.isfinite(threshold))&known]='no_observed_training_duration'
            reason[~known]='cold_item_without_threshold'
            reason[np.isfinite(threshold)&(duration<threshold)]='below_threshold'
        else:reason[np.isfinite(duration)&(duration<60)]='below_threshold'
        # Explicit precedence makes the exclusion categories mutually exclusive.
        reason[duration==0]='zero_validation_duration'
        reason[np.isnan(duration)]='missing_validation_duration'
        reason[ui<0]='cold_user_excluded'
        eligible=reason=='eligible';masks[definition]=eligible
        names=('eligible','missing_validation_duration','zero_validation_duration','cold_item_without_threshold',
               'no_observed_training_duration','below_threshold','cold_user_excluded')
        partition={name:int((reason==name).sum()) for name in names}
        counts_out[definition]={'eligible_targets':int(eligible.sum()),
                               'eligible_users':int(len(np.unique(ui[eligible]))),
                               'original_warm_users':len(warm),
                               'users_without_eligible_targets':int(len(warm)-len(np.unique(ui[eligible]))),
                               'eligible_cold_item_targets':int((eligible&(ii>=len(items))).sum()),
                               'eligible_targets_without_observed_train_duration':int((eligible&(ii<len(items))&~has_observed_train).sum()),
                               'partition':partition}
    truth={};n_relevant={}
    for definition,mask in masks.items():
        t=[set() for _ in warm]
        for u,i in zip(ui[mask],ii[mask]):t[int(u)].add(int(i))
        truth[definition]=t;n_relevant[definition]=np.asarray([len(x) for x in t],dtype=np.int64)
    identity={'evaluation_index':ui.tolist(),'target_item_index':ii.tolist()}
    return {'warm_users':warm,'training_rows':users.get_indexer(warm),'thresholds':thresholds,
            'observed_train_counts':counts,'user_index':ui,'item_index':ii,'masks':masks,
            'truth':truth,'n_relevant':n_relevant,'counts':counts_out,
            'cohort':{'count':len(warm),'sha256':hashlib.sha256(json.dumps(list(map(str,warm)),separators=(',',':')).encode()).hexdigest()},
            'target_identity_sha256':hashlib.sha256(json.dumps(identity,separators=(',',':')).encode()).hexdigest()}


def metric_values(rankings,truth,k_values=(10,20)):
    """Macro-user metric values; empty ground truth receives zero for cohort B."""
    ks=tuple(sorted(k_values));out=np.zeros((len(truth),2*len(ks)))
    if len(rankings)!=len(truth):raise ValueError('rankings/truth user alignment differs')
    for u,(ranking,relevant) in enumerate(zip(rankings,truth)):
        if not relevant:continue
        hits=np.asarray([item in relevant for item in ranking],dtype=float)
        for j,k in enumerate(ks):
            out[u,j]=float(hits[:k].sum())/len(relevant)
            discounts=1/np.log2(np.arange(2,min(k,len(hits))+2))
            ideal=float((1/np.log2(np.arange(2,min(k,len(relevant))+2))).sum())
            out[u,len(ks)+j]=float((hits[:k]*discounts).sum())/ideal
    return out


def bootstrap_means(values,*,n_resamples=10000,seed=20261204,batch_size=16):
    """Exact user resampling via multinomial counts, with bounded temporary arrays.

    Draws match the existing PCG64 integer-index policy. Count-weighted sums only
    change floating summation order, not sampled users or resampling probabilities.
    """
    x=np.asarray(values,dtype=float)
    if x.ndim!=2 or not len(x) or not np.isfinite(x).all():raise ValueError('Require finite nonempty user matrix')
    if n_resamples<1 or batch_size<1:raise ValueError('Positive resample/batch sizes required')
    rng=np.random.Generator(np.random.PCG64(seed));out=np.empty((n_resamples,x.shape[1]))
    for start in range(0,n_resamples,batch_size):
        stop=min(start+batch_size,n_resamples)
        indices=rng.integers(0,len(x),size=(stop-start,len(x)))
        counts=np.asarray([np.bincount(row,minlength=len(x)) for row in indices],dtype=float)
        out[start:stop]=(counts@x)/len(x)
    return out


def global_shuffle(train,seed=0):
    """Negative control for the exact same finite GLOBAL_1E9 baseline weights."""
    base=weights(train,'W3',lam=1e9,eps=.05)
    shuffled,info=shuffle_w2_weights(train,base,seed)
    info={**info,'base_variant':'W3_GLOBAL_1E9','role':'within_item_assignment_negative_control',
          'missing_duration_policy':'neutral_percentile_0.5_unchanged','observed_zeros_eligible':True}
    return base,shuffled,info

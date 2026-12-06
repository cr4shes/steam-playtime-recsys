"""Small validation-report diagnostics; no model fitting or target redefinition."""
import numpy as np


def disjoint_targets(duration,item_indices,training_medians,selected):
    duration=np.asarray(duration,float);item=np.asarray(item_indices,int);med=np.asarray(training_medians,float)
    selected=np.asarray(selected,bool)
    if duration.shape!=item.shape or duration.shape!=selected.shape:raise ValueError('Target alignment differs')
    if np.isinf(duration).any() or (duration[np.isfinite(duration)]<0).any():raise ValueError('Invalid durations')
    threshold=np.full(len(item),np.nan);known=(item>=0)&(item<len(med));threshold[known]=med[item[known]]
    observed=np.isfinite(duration)
    a=selected&observed&(duration>0)&np.isfinite(threshold)&(duration>=threshold)
    b=selected&observed&((duration==0)|(np.isfinite(threshold)&(duration<threshold)))
    c=selected&~observed
    other=selected&~(a|b|c)
    assert np.array_equal(a.astype(int)+b+c+other,selected.astype(int))
    return {'engaged':a,'below_or_zero':b,'missing':c,'inapplicable_observed_positive':other}


def observability_strata(observed,total):
    observed=np.asarray(observed);total=np.asarray(total)
    if observed.shape!=total.shape or (total<=0).any() or (observed<0).any() or (observed>total).any():
        raise ValueError('Invalid training history counts')
    # Integer comparisons avoid floating ambiguity at 50% and 90%.
    return np.where(2*observed<=total,0,np.where(10*observed<=9*total,1,2))


def recommendation_length(rankings,training_medians):
    ranks=np.asarray(rankings,int);median=np.asarray(training_medians,float)
    if ranks.ndim!=2 or (ranks<0).any() or (ranks>=len(median)).any():raise ValueError('Invalid recommendation indices')
    x=median[ranks];valid=np.isfinite(x)
    if (x[valid]<0).any():raise ValueError('Negative training median')
    logs=np.zeros(x.shape);logs[valid]=np.log1p(x[valid])
    counts=valid.sum(axis=1)
    users=np.divide(logs.sum(axis=1),counts,out=np.full(len(ranks),np.nan),where=counts>0)
    pooled=float(logs.sum()/valid.sum()) if valid.any() else None
    user_mean=float(users[np.isfinite(users)].mean()) if np.isfinite(users).any() else None
    return {'users':len(ranks),'total_slots':int(ranks.size),'valid_slots':int(valid.sum()),
            'excluded_undefined_median_slots':int((~valid).sum()),'users_without_defined_slots':int((counts==0).sum()),
            'slot_mean_log1p_minutes':pooled,'geometric_scale_minutes':float(np.expm1(pooled)) if pooled is not None else None,
            'user_mean_log1p_minutes':user_mean,
            'user_weighted_geometric_scale_minutes':float(np.expm1(user_mean)) if user_mean is not None else None},users


def rank_movement(w0,w2,selected):
    a=np.asarray(w0);b=np.asarray(w2);selected=np.asarray(selected,bool)
    if a.shape!=b.shape or a.shape!=selected.shape:raise ValueError('Rank alignment differs')
    if ((a<0)!=(b<0))[selected].any():raise ValueError('Model rankability differs')
    ranked=selected&(a>0)&(b>0);delta=b[ranked]-a[ranked]
    quantile=lambda x:{str(q):float(np.quantile(x,q)) for q in (0,.1,.25,.5,.75,.9,1)} if len(x) else None
    gain=int((ranked&(a>20)&(b<=20)).sum());loss=int((ranked&(a<=20)&(b>20)).sum())
    return {'targets':int(selected.sum()),'ranked_targets':int(ranked.sum()),
            'unrankable_targets':int((selected&~ranked).sum()),'improved':int((delta<0).sum()),
            'worsened':int((delta>0).sum()),'tied':int((delta==0).sum()),
            'rank_change_W2_minus_W0':quantile(delta),'W0_rank':quantile(a[ranked]),'W2_rank':quantile(b[ranked]),
            'top20_gained':gain,'top20_lost':loss,'net_hits':gain-loss,
            'W0_hits20':int((ranked&(a<=20)).sum()),'W2_hits20':int((ranked&(b<=20)).sum())}

import numpy as np
import pandas as pd
import pytest

from gamerel.targets import build_targets, metric_values, bootstrap_means, global_shuffle


def example():
    train=pd.DataFrame({'user_id':['a','b','c','a','b','c'],
                        'item_id':['x','x','x','m','z','z'],
                        'playtime_minutes':[0,60,120,np.nan,0,0]})
    valid=pd.DataFrame({'user_id':['a']*7+['b'],
                        'item_id':['x','m','z','cold','p','q','x','z'],
                        'playtime_minutes':[60,80,1,80,np.nan,0,120,0]})
    # p/q belong to the catalog but have no observed training duration.
    extra=pd.DataFrame({'user_id':['c','c'],'item_id':['p','q'],'playtime_minutes':[np.nan,np.nan]})
    return pd.concat([train,extra],ignore_index=True),valid


def test_thresholds_exclusions_ties_cold_and_empty_policy():
    train,valid=example();valid=valid.drop(index=6)  # no duplicate x target
    p=build_targets(train,valid,pd.Index(['a','b','c']),pd.Index(['x','m','z','p','q']))
    assert p['thresholds']['median'][0]==60 and p['thresholds']['q75'][0]==90
    assert p['counts']['median']['eligible_targets']==2  # x tie60 and positive z with median0
    assert p['counts']['median']['eligible_users']==1
    assert p['counts']['q75']['eligible_targets']==1
    assert p['counts']['h60']['eligible_targets']==3  # includes m and cold
    assert p['counts']['h60']['eligible_cold_item_targets']==1
    for d in ('median','q75','h60'):
        assert sum(p['counts'][d]['partition'].values())==len(valid)
    assert p['counts']['median']['partition']['missing_validation_duration']==1
    assert p['counts']['median']['partition']['zero_validation_duration']==2
    assert p['counts']['median']['partition']['cold_item_without_threshold']==1
    assert p['counts']['median']['partition']['no_observed_training_duration']==1


def test_training_thresholds_do_not_change_with_validation_durations():
    train,valid=example();valid=valid.drop(index=6)
    a=build_targets(train,valid,pd.Index(['a','b','c']),pd.Index(['x','m','z','p','q']))
    valid.playtime_minutes=999
    b=build_targets(train,valid,pd.Index(['a','b','c']),pd.Index(['x','m','z','p','q']))
    for d in ('median','q75'):np.testing.assert_array_equal(a['thresholds'][d],b['thresholds'][d])


def test_duplicate_targets_rejected():
    train,valid=example()
    with pytest.raises(ValueError,match='duplicate'):
        build_targets(train,valid,pd.Index(['a','b','c']),pd.Index(['x','m','z','p','q']))


def test_rank_metrics_cold_misses_and_empty_ground_truth():
    ranks=np.array([[1,4,7],[2,3,5]],dtype=int)
    truth=[{1,7,99},set()]
    values=metric_values(ranks,truth,k_values=(1,3))
    np.testing.assert_allclose(values[0],[1/3,2/3,1,(1+1/np.log2(4))/(1+1/np.log2(3)+1/np.log2(4))])
    np.testing.assert_array_equal(values[1],np.zeros(4))


def test_bootstrap_weighted_counts_matches_exact_user_resampling():
    x=np.array([[0,1],[.5,.3],[1,.2],[0,0]])
    actual=bootstrap_means(x,n_resamples=32,seed=20261204,batch_size=3)
    rng=np.random.Generator(np.random.PCG64(20261204))
    expected=np.vstack([x[rng.integers(0,4,size=(min(3,32-i),4))].mean(axis=1) for i in range(0,32,3)])
    np.testing.assert_allclose(actual,expected,rtol=1e-15,atol=1e-15)


def test_global_shuffle_preserves_missing_and_within_item_multisets():
    train=pd.DataFrame({'user_id':range(8),'item_id':['x']*4+['y']*4,
                        'playtime_minutes':[0,30,120,np.nan,0,10,1000,np.nan]})
    base,shuffled,info=global_shuffle(train,seed=0)
    assert info['changed_edges']>0 and info['per_item_multisets_preserved']
    for item in ('x','y'):
        mask=train.item_id.eq(item).to_numpy()
        np.testing.assert_array_equal(np.sort(base[mask]),np.sort(shuffled[mask]))
    np.testing.assert_array_equal(base[train.playtime_minutes.isna()],shuffled[train.playtime_minutes.isna()])


def test_no_eligible_targets_and_cold_users_are_explicit():
    train,valid=example();valid=valid.drop(index=6).copy();valid.playtime_minutes=np.nan
    valid.loc[len(valid)+1]=['cold_user','x',120]
    p=build_targets(train,valid,pd.Index(['a','b','c']),pd.Index(['x','m','z','p','q']))
    for d in ('median','q75','h60'):
        assert p['counts'][d]['eligible_users']==0
        assert p['counts'][d]['partition']['cold_user_excluded']==1
        assert all(not x for x in p['truth'][d])
        np.testing.assert_array_equal(metric_values(np.array([[0,1],[1,0]]),p['truth'][d]),np.zeros((2,4)))


def test_ownership_rank_metrics_match_canonical_evaluator():
    from gamerel.data import matrix_from_train
    from gamerel.evaluation import evaluate
    train=pd.DataFrame({'user_id':['a','b','c','a','b','c'],
                        'item_id':list(range(6)),'playtime_minutes':[60,120,0,10,np.nan,90]})
    valid=pd.DataFrame({'user_id':['a','a','b','c'],'item_id':[1,99,0,4],
                        'playtime_minutes':[120,60,10,np.nan]})
    users=pd.Index(['a','b','c']);items=pd.Index(range(6));matrix=matrix_from_train(train,users,items)
    class Fixed:
        def predict(self,history):return np.tile(np.arange(6,0,-1),(history.shape[0],1))
    canonical=evaluate(Fixed(),matrix,valid,users,items,seen_matrix=matrix,k_values=(1,3),return_per_user=True)
    rankings=[]
    for row in range(3):
        candidates=[i for i in range(6) if i not in matrix[row].indices]
        rankings.append(candidates[:3])
    plan=build_targets(train,valid,users,items)
    actual=metric_values(rankings,plan['truth']['ownership'],k_values=(1,3))
    for j,name in enumerate(('recall@1','recall@3','ndcg@1','ndcg@3')):
        np.testing.assert_array_equal(actual[:,j],canonical['per_user'][name])

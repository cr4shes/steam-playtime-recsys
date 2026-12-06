import numpy as np
import pytest

from gamerel.report_checks import disjoint_targets,observability_strata,recommendation_length,rank_movement


def test_disjoint_targets_reconcile_undefined_thresholds_and_cold_items():
    duration=np.array([120,30,0,np.nan,80,80,0])
    item=np.array([0,0,1,0,2,1,2]);med=np.array([60,np.nan])
    masks=disjoint_targets(duration,item,med,np.ones(7,bool))
    assert np.flatnonzero(masks['engaged']).tolist()==[0]
    assert np.flatnonzero(masks['below_or_zero']).tolist()==[1,2,6]
    assert np.flatnonzero(masks['missing']).tolist()==[3]
    assert np.flatnonzero(masks['inapplicable_observed_positive']).tolist()==[4,5]
    np.testing.assert_array_equal(sum(masks.values()),np.ones(7,dtype=int))


def test_target_partition_excludes_other_users_and_uses_inclusive_median_ties():
    masks=disjoint_targets(np.array([60,0,np.nan]),np.array([0,0,0]),np.array([60]),np.array([True,False,False]))
    assert masks['engaged'].sum()==1 and sum(x.sum() for x in masks.values())==1


def test_rank_movement_does_not_invent_full_ranks_for_cold_targets():
    r=rank_movement(np.array([5,30,40,10,-1]),np.array([3,15,50,10,-1]),np.ones(5,bool))
    assert (r['ranked_targets'],r['unrankable_targets'])==(4,1)
    assert (r['improved'],r['worsened'],r['tied'])==(2,1,1)
    assert r['rank_change_W2_minus_W0']['0.5']==-1
    assert (r['top20_gained'],r['top20_lost'],r['net_hits'])==(1,0,1)


def test_ranked_catalog_must_match_between_arms():
    with pytest.raises(ValueError,match='rankability'):
        rank_movement(np.array([2]),np.array([-1]),np.ones(1,bool))


def test_log_length_reports_slots_and_separate_user_weighting():
    result,users=recommendation_length(np.array([[0,1],[2,3]]),np.array([0,60,np.nan,240]))
    expected=(np.log1p(60)+np.log1p(240))/3
    assert result['valid_slots']==3 and result['excluded_undefined_median_slots']==1
    assert abs(result['slot_mean_log1p_minutes']-expected)<1e-14
    assert abs(result['geometric_scale_minutes']-np.expm1(expected))<1e-12
    np.testing.assert_allclose(users,[np.log1p(60)/2,np.log1p(240)])
    assert abs(result['user_mean_log1p_minutes']-users.mean())<1e-14


def test_undefined_medians_are_not_imputed_to_zero():
    result,users=recommendation_length(np.array([[0,1]]),np.array([np.nan,np.nan]))
    assert result['valid_slots']==0 and result['geometric_scale_minutes'] is None
    assert np.isnan(users).all()


def test_training_observability_boundaries_are_disjoint_and_exhaustive():
    actual=observability_strata(np.array([0,5,6,9,10,10]),np.array([1,10,10,10,10,11]))
    np.testing.assert_array_equal(actual,[0,0,1,1,2,2])


def test_observability_requires_valid_training_counts():
    with pytest.raises(ValueError):observability_strata(np.array([2]),np.array([1]))

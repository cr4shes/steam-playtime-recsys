"""Independent finite-lambda global-percentile and diagnostic filter checks."""
import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from gamerel.weighting import weights
from gamerel.turbocf import TurboCF


@pytest.mark.parametrize('durations',[[0,0,60,np.nan,600],[0,0,0,np.nan,np.nan],[np.nan]*5])
def test_large_lambda_converges_to_global_midrank_with_neutral_missing(durations):
    train=pd.DataFrame({'user_id':range(5),'item_id':['a','b','b','a','c'],'playtime_minutes':durations})
    observed=[x for x in durations if not np.isnan(x)]
    expected=[]
    for value in durations:
        q=.5 if np.isnan(value) else (sum(x<value for x in observed)+.5*sum(x==value for x in observed))/len(observed)
        expected.append(.05+.95*q)
    actual=weights(train,'W3',lam=1e9)
    np.testing.assert_allclose(actual,expected,atol=1e-7,rtol=0)
    np.testing.assert_array_equal(actual[np.isnan(durations)],np.float32(.525))
    assert np.isfinite(actual).all() and (actual>0).all()


def test_spectral_rescaling_is_explicitly_a_different_filter_input():
    graph=np.diag([.5,3.])
    original=TurboCF(filter_order=2).fit_from_graph(graph)
    control=TurboCF(filter_order=2).fit_from_graph(graph/3)
    np.testing.assert_allclose(np.diag(original.filter_matrix),[.75,-3])
    np.testing.assert_allclose(np.diag(control.filter_matrix),[11/36,1])
    np.testing.assert_array_equal(graph,np.diag([.5,3.]))


@pytest.mark.parametrize('values',[[[1,1,0],[0,1,1]],[[.1,.5,0],[0,.2,.9]]])
def test_symmetric_degree_convention_has_unit_graph_spectral_radius(values):
    p=TurboCF(alpha=.5).build_graph(sparse.csr_matrix(values))
    eig=np.linalg.eigvalsh(p)
    assert abs(eig[-1]-1)<1e-12 and eig[0]>-1e-12

import json

import pytest

from gamerel.sweep import main


@pytest.mark.parametrize('alpha',[.3,.7])
def test_authorized_core_alpha_sensitivity_uses_existing_bounded_runner(tmp_path,monkeypatch,alpha):
    import gamerel.sweep as sweep
    cfg={'data_dir':'unused','runs':[{'id':'core','model':'turbocf','weight':'W2',
                                     'alpha':alpha,'power':1,'filter_order':2}]}
    path=tmp_path/'config.json';path.write_text(json.dumps(cfg));calls=[]
    monkeypatch.setattr(sweep,'execute_bounded',lambda *args,**kwargs:calls.append((args,kwargs)))
    assert main(['--validation-config',str(path),'--execute','--output',str(tmp_path/'out.json'),
                 '--private-dir',str(tmp_path/'private'),'--memory-limit-mib','1792'])==0
    assert calls[0][0][0]['runs'][0]['alpha']==alpha
    assert calls[0][1]['timeout_seconds']==120 and calls[0][1]['memory_limit_mib']==1792


def test_alpha_sensitivity_does_not_expand_to_control_variants(tmp_path,monkeypatch):
    import gamerel.sweep as sweep
    cfg={'data_dir':'unused','runs':[{'id':'control','model':'turbocf','weight':'W1_EPS',
                                     'alpha':.3,'filter_order':2}]}
    path=tmp_path/'config.json';path.write_text(json.dumps(cfg))
    monkeypatch.setattr(sweep,'execute_bounded',lambda *a,**k:pytest.fail('control tuning launched'))
    with pytest.raises(ValueError,match='core|fixed'):
        main(['--validation-config',str(path),'--execute','--output',str(tmp_path/'out.json'),
              '--private-dir',str(tmp_path/'private')])

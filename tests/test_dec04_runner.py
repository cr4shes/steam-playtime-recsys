import json
from pathlib import Path
import pytest

from gamerel.sweep import main
from gamerel.validation import run_validation


def test_explicit_research_config_plans_without_loading_data(tmp_path,monkeypatch):
    import gamerel.sweep as sweep
    cfg={'data_dir':'unused','runs':[{'id':'a','model':'turbocf','filter_order':2}]}
    path=tmp_path/'config.json';path.write_text(json.dumps(cfg))
    monkeypatch.setattr(sweep,'run_guarded',lambda *a,**k:pytest.fail('planning evaluated'))
    assert main(['--validation-config',str(path)]) == 0


def test_explicit_research_config_cannot_launch_alpha_search(tmp_path,monkeypatch):
    import gamerel.sweep as sweep
    cfg={'data_dir':'unused','runs':[{'id':'a','model':'turbocf','filter_order':2,'alpha':.6}]}
    path=tmp_path/'config.json';path.write_text(json.dumps(cfg))
    monkeypatch.setattr(sweep,'run_guarded',lambda *a,**k:pytest.fail('alpha search launched'))
    with pytest.raises(ValueError,match='fixed'):
        main(['--validation-config',str(path),'--execute','--output',str(tmp_path/'out.json'),
              '--private-dir',str(tmp_path/'private')])


def test_shuffle_seed_is_part_of_weight_matrix_cache_identity():
    cfg={'data_dir':str((Path(__file__).parent/'fixtures').resolve()),
         'runs':[{'id':f's{s}','model':'turbocf','weight':'W2_SHUF','permutation_seed':s} for s in (0,1)]}
    result=run_validation(cfg)
    assert not any(row['cache']['matrix_reused'] for row in result['runs'])
    assert [row['permutation_control']['seed'] for row in result['runs']] == [0,1]

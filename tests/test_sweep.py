import pytest

from gamerel.sweep import expand_grid, main


def grid():
    return {'data_dir': 'unused', 'evaluation': {'k_values': [10, 20], 'batch_size': 256,
                                               'save_per_user': True, 'item_groups': True},
            'core_variants': ['W0', 'W1', 'W2', 'W3'], 'sensitivity_variants': ['W1_EPS'],
            'alpha': [0.5], 'power': [1], 'filters': [1, 2, 3],
            'weight_parameters': {'c_minutes': 60, 'lambda': 15, 'epsilon': 0.05, 'w1_floor': 0.05}}


def test_equal_budget_three_filters_without_rescaled_duplicate():
    config = expand_grid(grid())
    assert len(config['runs']) == 15
    for variant in ['W0', 'W1', 'W2', 'W3', 'W1_EPS']:
        rows = [row for row in config['runs'] if row['weight'] == variant]
        assert len(rows) == 3
        assert {row['filter_order'] for row in rows} == {1, 2, 3}
    assert len({row['id'] for row in config['runs']}) == 15


def test_constant_rescaling_arm_rejected():
    cfg = grid(); cfg['sensitivity_variants'] = ['W1_CAL']
    with pytest.raises(ValueError, match='rescal'):
        expand_grid(cfg)


def test_default_sweep_command_only_plans_and_never_loads_data(tmp_path, monkeypatch):
    import json
    import gamerel.sweep as sweep
    cfg = tmp_path / 'grid.json';cfg.write_text(json.dumps(grid()))
    monkeypatch.setattr(sweep, 'run_guarded', lambda *a, **kw: pytest.fail('Planning must not evaluate'))
    assert main(['--config', str(cfg)]) == 0


def test_duplicate_grid_points_rejected():
    cfg = grid();cfg['alpha'] = [0.5, 0.5]
    with pytest.raises(ValueError, match='duplicate'):
        expand_grid(cfg)


def test_sweep_requires_external_private_destination(tmp_path, monkeypatch):
    import json
    import gamerel.sweep as sweep
    cfg = tmp_path / 'grid.json';cfg.write_text(json.dumps(grid()))
    monkeypatch.setattr(sweep, 'run_guarded', lambda *a, **kw: pytest.fail('No ungated sweep may run'))
    with pytest.raises(ValueError, match='private'):
        main(['--config', str(cfg), '--execute', '--output', str(tmp_path / 'results.json')])


def test_execution_rejects_broad_grid_before_launch(tmp_path, monkeypatch):
    import json
    import gamerel.sweep as sweep
    cfg = grid();cfg['alpha'] = [0.25, 0.5]
    path = tmp_path/'grid.json';path.write_text(json.dumps(cfg))
    monkeypatch.setattr(sweep, 'run_guarded', lambda *a, **kw: pytest.fail('Broad search launched'))
    with pytest.raises(ValueError, match='fixed'):
        main(['--config', str(path), '--execute', '--output', str(tmp_path/'out.json'),
              '--private-dir', str(tmp_path/'private')])

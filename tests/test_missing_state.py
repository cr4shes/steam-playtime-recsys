"""Unified unplayed state, same-player pairs and the guarded runner, on synthetic data."""
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

from gamerel.data import load_validation, matrix_from_train
from gamerel.evaluation import evaluate as reference_evaluate
from gamerel.missing_state import (STEAM_ID_BASE, build_pairs, coding_eras, family_weights, may_be_called_personal,
                                   often_unplayed_games, pair_points, set_missing_weight, target_states, unify, verdict)
from gamerel.targets import build_targets
from gamerel.turbocf import TurboCF
from gamerel.validation import sha256
from gamerel.weighting import shuffle_w2_weights, weights

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'configs/missing_state.json').read_text(encoding='utf-8'))
SEEDS = {'CONST': None, 'W2': None, 'GLOBAL': None, 'W2_SHUF': 1}


def small_train():
    return pd.DataFrame({'user_id': list('aabbccdd'), 'item_id': list('xyxyxyxy'),
                         'playtime_minutes': [0, np.nan, 10, 5, 100, np.nan, np.nan, 50]})


@pytest.mark.parametrize('family', SEEDS)
def test_original_coding_at_the_neutral_weight_is_the_existing_arm(family):
    train = small_train(); base = family_weights(train, family, SEEDS[family]); before = base.copy()
    old = {'CONST': lambda: weights(train, 'W0'), 'W2': lambda: weights(train, 'W2'),
           'GLOBAL': lambda: weights(train, 'W3', lam=1e9),
           'W2_SHUF': lambda: shuffle_w2_weights(train, weights(train, 'W2'), 1)[0]}[family]()
    np.testing.assert_array_equal(set_missing_weight(train, base, family, .525), old)
    np.testing.assert_array_equal(base, before)


@pytest.mark.parametrize('family', SEEDS)
def test_unified_weights_do_not_depend_on_how_an_unplayed_game_was_written(family):
    train = small_train(); other = train.copy()
    other['playtime_minutes'] = [np.nan, 0, 10, 5, 100, 0, 0, 50]       # swap every 0 and \N
    a, b = (set_missing_weight(unify(f), family_weights(unify(f), family, SEEDS[family]), family, .05) for f in (train, other))
    np.testing.assert_array_equal(a, b)
    assert not np.array_equal(weights(train, 'W2'), weights(other, 'W2'))   # the original rule does depend on it


def test_unify_drops_no_row_and_leaves_its_input_alone():
    train = small_train(); copy = train.copy(); merged = unify(train)
    assert merged.playtime_minutes.isna().tolist() == [True, True, False, False, False, True, True, False]
    pd.testing.assert_frame_equal(train, copy); assert merged.index.equals(train.index)


def test_unified_const_is_unified_w2_without_minutes_and_shuffles_move_only_played_rows():
    train = unify(small_train()); played = train.playtime_minutes.notna().to_numpy()
    constant = set_missing_weight(train, family_weights(train, 'CONST'), 'CONST', .05) * .525
    w2 = set_missing_weight(train, family_weights(train, 'W2'), 'W2', .05)
    shuffled = set_missing_weight(train, family_weights(train, 'W2_SHUF', 1), 'W2_SHUF', .05)
    np.testing.assert_allclose(constant[~played], w2[~played], rtol=1e-6); np.testing.assert_array_equal(shuffled[~played], w2[~played])
    for game in 'xy':
        rows = played & (train.item_id == game).to_numpy()
        assert w2[rows].mean() == pytest.approx(constant[rows].mean(), rel=1e-6)
        np.testing.assert_array_equal(np.sort(shuffled[rows]), np.sort(w2[rows]))


@pytest.mark.parametrize('value', [-.1, 1.01, np.nan])
def test_invalid_missing_weight_rejected(value):
    with pytest.raises(ValueError):
        set_missing_weight(small_train(), np.ones(8), 'CONST', value)


def test_seed_belongs_only_to_the_shuffle():
    with pytest.raises(ValueError): family_weights(small_train(), 'W2_SHUF')
    with pytest.raises(ValueError): family_weights(small_train(), 'W2', 0)


def test_zero_weight_and_game_subset_change_only_the_chosen_unplayed_rows():
    train = unify(pd.DataFrame({'user_id': list('abcabc'), 'item_id': list('xxxyyy'), 'playtime_minutes': [np.nan, 0, 9, 0, 5, 6]}))
    often = often_unplayed_games(train); assert often.tolist() == [True] * 3 + [False] * 3
    base = family_weights(train, 'W2'); low = set_missing_weight(train, base, 'W2', 0, often)
    assert low[:2].tolist() == [0, 0] and low[3] == base[3]
    np.testing.assert_array_equal(low[[2, 4, 5]], base[[2, 4, 5]])


def test_account_eras_follow_the_last_account_with_a_missing_duration():
    users = pd.Index([str(STEAM_ID_BASE + n) for n in (50, 5, 30, 40, 10)])
    train = pd.DataFrame({'user_id': users[[0, 1, 2, 3, 4]], 'item_id': 'x', 'playtime_minutes': [0, np.nan, np.nan, 3, 7]})
    assert {k: v.astype(int).tolist() for k, v in coding_eras(train, users, 20).items()} == {
        'old': [0, 1, 0, 0, 1], 'between': [0, 0, 1, 0, 0], 'new': [1, 0, 0, 1, 0]}


def four_games():
    """Player 1 has only played games; the 0 and the \\N belong to players 2 and 3."""
    return pd.DataFrame({'user_id': [1, 1, 2, 2, 2, 2, 3, 3, 3], 'item_id': list('ABABCDABD'),
                         'playtime_minutes': [10, 10, 10, 10, 10, 0, np.nan, 10, 10]})


def test_other_players_rows_can_change_a_ranking_but_equal_minutes_cannot():
    train = four_games(); users, items = pd.Index([1, 2, 3]), pd.Index(list('ABCD')); score, matrix = {}, {}

    def add(name, frame, family, m):
        matrix[name] = matrix_from_train(train, users, items, set_missing_weight(frame, family_weights(frame, family), family, m))
        score[name] = TurboCF(.5, 1, 2).fit(matrix[name]).predict(matrix[name][[0]])[0]
    add('old', train, 'W2', .525); add('low', train, 'W2', .05); add('const', train, 'CONST', .05)
    # Through the shared graph, player 1's order of C and D flips although player 1 has no unplayed game.
    assert score['old'][3] > score['old'][2] and score['low'][2] > score['low'][3]
    # With the original coding W2 and CONST disagree although all played durations are equal ...
    assert score['const'][3] > score['const'][2]
    # ... with one unplayed state they cannot (CONST is stored on another scale).
    add('low', unify(train), 'W2', .05); add('const', unify(train), 'CONST', .05)
    np.testing.assert_allclose(score['const'] * .525, score['low'], rtol=1e-6)


def test_pair_points_count_ties_as_half():
    assert pair_points(np.array([3., 1, 2, 1]), np.array([[0, 2], [0, 3], [1, 2], [1, 3]])).tolist() == [1, 1, 0, .5]


def test_states_and_pairs_with_zero_missing_median_ties_and_cold_games():
    train = pd.DataFrame({'user_id': list('abcabc') + ['a'] + ['c'] * 4, 'item_id': list('xxxyyy') + ['n', 'z1', 'z1b', 'z2', 'z2b'],
                          'playtime_minutes': [0, 60, 120, 5, 10, 15, np.nan, 1, 1, 100, 1]})
    valid = pd.DataFrame({'user_id': ['b'] * 6, 'item_id': ['x', 'y', 'n', 'cold', 'z1', 'z2'], 'playtime_minutes': [90, 0, 30, 500, np.nan, 95]})
    assert {k: v.astype(int).tolist() for k, v in target_states(valid).items()} == {
        'unplayed': [0, 1, 0, 0, 1, 0], 'under60': [0, 0, 1, 0, 0, 0], 'h60': [1, 0, 0, 1, 0, 1]}
    items = pd.Index(pd.unique(train.item_id)); train, valid = unify(train), unify(valid)
    plan = build_targets(train, valid, pd.Index(list('abc')), items)
    got = {k: {tuple(items[p]) for p in v[0]} for k, v in build_pairs(valid, plan, len(items)).items()}
    # x reaches its median of played minutes (90; 60 if the zero counted); z2 has more minutes but is below its median.
    assert plan['thresholds']['median'][0] == 90
    assert got == {'relative': {('x', 'z2')}, 'conflict': {('x', 'z2')}, 'minutes': {('z2', 'x'), ('z2', 'n'), ('x', 'n')},
                   'played': {(a, b) for a in ('x', 'n', 'z2') for b in ('y', 'z1')}}


def test_sixty_minutes_is_already_an_hour():
    states = target_states(pd.DataFrame({'playtime_minutes': [59, 60, 61]}))
    assert states['h60'].tolist() == [False, True, True] and states['under60'].tolist() == [True, False, False]


def test_personal_needs_a_positive_contrast_and_all_three_shuffles():
    good, bad = [.001, .003], [-.001, .003]
    assert may_be_called_personal('positive', [good] * 3)
    assert not may_be_called_personal('positive', [good, good, bad])
    assert not may_be_called_personal('positive', [good] * 2)
    assert not may_be_called_personal('open', [good] * 3)


@pytest.mark.parametrize('low,high,expected', [
    (.003, .005, ('positive', 'at_least_margin')), (.001, .005, ('positive', 'undetermined')),
    (.0005, .0015, ('positive', 'smaller_than_margin')), (-.001, .001, ('open', 'smaller_than_margin')),
    (-.001, .007, ('open', 'undetermined')), (-.005, -.003, ('negative', 'at_least_margin'))])
def test_verdict_keeps_direction_and_size_apart(low, high, expected):
    assert tuple(verdict(low, high, .002).values()) == expected


def synthetic_repository(tmp_path, monkeypatch):
    """Tiny valid dataset plus reference records written by the older evaluator."""
    rng = np.random.default_rng(4); root = tmp_path / 'repo'; data = root / 'data'
    (data / 'valid_data').mkdir(parents=True); (root / 'results/engaged_models').mkdir(parents=True); (root / 'docs').mkdir()
    (root / 'src/gamerel').mkdir(parents=True); (root / 'docs/MISSING_STATE_PROTOCOL.md').write_text('synthetic')
    lines = {k: [] for k in ('tg', 'tt', 'vg', 'vt')}
    for u in range(60):
        games = rng.permutation(60)[:22]; minutes = [str(m) for m in rng.integers(1, 300, 22)]
        # The newest 20 accounts write an unplayed game as 0, the others as \N.
        code = '0' if u >= 40 else r'\N'; minutes = [code if rng.random() < .35 else m for m in minutes]
        name = str(STEAM_ID_BASE + (u + 1) * 1_000_000)
        lines['tg'].append(','.join([name, *(f'g{g}' for g in games[:16])])); lines['tt'].append(','.join([name, *minutes[:16]]))
        lines['vg'].append(','.join([name, *(f'g{g}' for g in games[16:])])); lines['vt'].append(','.join([name, *minutes[16:]]))
    for key, name in zip(lines, ('train_game.txt', 'train_time.txt', 'valid_data/valid_game.txt', 'valid_data/valid_time.txt')):
        (data / name).write_text('\n'.join(lines[key]) + '\n')
    spec = importlib.util.spec_from_file_location('missing_state_runner', ROOT / 'scripts/missing_state_experiment.py')
    runner = importlib.util.module_from_spec(spec); spec.loader.exec_module(runner)
    monkeypatch.setattr(runner, 'ROOT', root)
    cfg = {**CONFIG, 'data_dir': 'data', 'first_change_account': 20_500_000, 'bootstrap': {'n_resamples': 50, 'seed': 1, 'batch_size': 16}}
    config = root / 'config.json'; config.write_text(json.dumps(cfg))
    d = load_validation(data); plan = build_targets(d.train, d.valid, d.users, d.items)
    (root / 'results/engaged_targets.json').write_text(json.dumps({'cohort': plan['cohort'], 'counts': plan['counts'],
        'target_identity_sha256': plan['target_identity_sha256'], 'input_files': runner.input_files(cfg, ('train', 'valid'))}))
    binary = matrix_from_train(d.train, d.users, d.items)
    old = {'W0': weights(d.train, 'W0'), 'W2': weights(d.train, 'W2'), 'GLOBAL': weights(d.train, 'W3', lam=1e9),
           **{f'W2_SHUF{s}': shuffle_w2_weights(d.train, weights(d.train, 'W2'), s)[0] for s in range(3)}}
    for name, w in old.items():
        m = matrix_from_train(d.train, d.users, d.items, w)
        r = reference_evaluate(TurboCF(.5, 1, 2).fit(m), m, d.valid, d.users, d.items, seen_matrix=binary)
        hours = reference_evaluate(TurboCF(.5, 1, 2).fit(m), m, d.valid[d.valid.playtime_minutes >= 60], d.users, d.items, seen_matrix=binary)
        (root / f'results/engaged_models/{name}.json').write_text(json.dumps({'metrics': {
            'ownership': {'A': {k: r[k] for k in runner.METRICS}}, 'h60': {'A': {k: hours[k] for k in runner.METRICS}}}}))
    return runner, root, config, d


def call(runner, monkeypatch, *args):
    monkeypatch.setattr(sys, 'argv', ['missing_state_experiment.py', *map(str, args)]); runner.main()


def test_run_matches_the_older_evaluator_and_never_opens_test_files(tmp_path, monkeypatch):
    runner, root, config, d = synthetic_repository(tmp_path, monkeypatch); private = tmp_path / 'private'
    opened = []; original = Path.open
    monkeypatch.setattr(Path, 'open', lambda self, *a, **k: (opened.append(self.as_posix()), original(self, *a, **k))[1])
    call(runner, monkeypatch, 'run', '--config', config, '--private-dir', private, '--approve', sha256(config))
    assert not any('test_data' in name for name in opened)
    r = json.loads((root / 'results/missing_state.json').read_text())
    assert len(r['arms']) == 26 and sum('reproduces' in a for a in r['arms'].values()) == 6
    assert [c['id'] for c in r['primary']] == ['C1', 'C2', 'C3', 'C4'] and r['primary_interval_level'] == pytest.approx(.9875)
    assert [c.get('may_be_called_personal') is not None for c in r['primary']] == [False, False, True, True]
    assert {k: r['group_players'][k] for k in ('old', 'between', 'new')} == {'old': 20, 'between': 20, 'new': 20}
    assert not any(str(STEAM_ID_BASE)[:10] in json.dumps(r[k]) for k in r)
    # Both splits add up to their contrast, and the old loss to its coding and minutes parts.
    for split, metric, total in (('coding', 'ownership/ndcg@20', r['primary'][0]), ('weight', 'h60/ndcg@20', r['primary'][1])):
        s = next(s for s in r['history_and_graph'] if (s['group'], s['split'], s['metric']) == ('everyone', split, metric))
        assert sum(s[k]['difference'] for k in ('history_only', 'graph_only', 'interaction')) == pytest.approx(total['difference'], abs=1e-12)
    loss = next(s for s in r['by_account_era'] if s['group'] == 'everyone' and s['id'] == 'old_loss')
    assert loss['coding_part']['difference'] == pytest.approx(-r['primary'][0]['difference'], abs=1e-12)
    assert loss['coding_part']['difference'] + loss['minutes_part']['difference'] == pytest.approx(loss['original_w2_minus_w0']['difference'], abs=1e-12)
    # New arms and crossed scorings against the older evaluator, with weights built without this module.
    train, valid = d.train, d.valid; binary = matrix_from_train(train, d.users, d.items); matrix = {}
    merged = train.assign(playtime_minutes=train.playtime_minutes.where(train.playtime_minutes != 0))
    for name, variant, options, m in (('W2@0.05', 'W2', {}, .05), ('W2@0.525', 'W2', {}, .525), ('GLOBAL@0.05', 'W3', {'lam': 1e9}, .05)):
        w = weights(merged, variant, **options); w[merged.playtime_minutes.isna()] = m; matrix[name] = matrix_from_train(train, d.users, d.items, w)
    matrix['W2/original'] = matrix_from_train(train, d.users, d.items, weights(train, 'W2'))
    for name, history, graph in (('W2@0.05', 'W2@0.05', 'W2@0.05'), ('weight/history_only', 'W2@0.05', 'W2@0.525'), ('weight/graph_only', 'W2@0.525', 'W2@0.05'),
                                 ('coding/history_only', 'W2@0.525', 'W2/original'), ('coding/graph_only', 'W2/original', 'W2@0.525')):
        direct = reference_evaluate(TurboCF(.5, 1, 2).fit(matrix[graph]), matrix[history], valid, d.users, d.items, seen_matrix=binary)
        assert r['means'][name]['all']['ownership/ndcg@20'] == pytest.approx(direct['ndcg@20'], abs=1e-12)
    # Recompute C4 for every player directly.
    medians = merged.groupby('item_id').playtime_minutes.median(); differences = []
    score = {n: TurboCF(.5, 1, 2).fit(matrix[n]).predict(matrix[n]) for n in ('W2@0.05', 'GLOBAL@0.05')}
    for user, rows in valid[valid.playtime_minutes > 0].groupby('user_id'):
        high = rows.playtime_minutes >= rows.item_id.map(medians); u = d.users.get_loc(user); at = d.items.get_loc
        one = [np.mean([(np.sign(s[u, at(a)] - s[u, at(b)]) + 1) / 2 for a in rows.item_id[high] for b in rows.item_id[~high]] or [np.nan]) for s in score.values()]
        if not np.isnan(one[0]): differences.append(one[0] - one[1])
    c4 = r['primary'][3]; beaten = [s['ci95'] for s in r['secondary_pointwise'] if s['cohort'] == 'relative' and s['a'] == 'W2@0.05' and s['b'].startswith('SHUF')]
    assert len(beaten) == 3 and c4['may_be_called_personal'] == may_be_called_personal(c4['reading']['direction'], beaten)
    assert c4['players'] == len(differences) and c4['difference'] == pytest.approx(np.mean(differences), abs=1e-12)
    with pytest.raises(SystemExit, match='never overwritten'):
        call(runner, monkeypatch, 'run', '--config', config, '--private-dir', private, '--approve', sha256(config))


def test_run_needs_the_hash_of_the_exact_config_before_any_data_is_read(tmp_path, monkeypatch):
    runner, root, config, _ = synthetic_repository(tmp_path, monkeypatch)
    monkeypatch.setattr(runner, 'load_validation', lambda *a: pytest.fail('data opened without approval'))
    for approve in ([], ['--approve', '0' * 64]):
        with pytest.raises(SystemExit, match='Not approved'):
            call(runner, monkeypatch, 'run', '--config', config, '--private-dir', tmp_path / 'p', *approve)


@pytest.mark.parametrize('target', ['ownership', 'h60'])
def test_run_stops_when_a_recorded_result_is_not_reproduced(tmp_path, monkeypatch, target):
    runner, root, config, _ = synthetic_repository(tmp_path, monkeypatch); path = root / 'results/engaged_models/W2.json'
    record = json.loads(path.read_text()); record['metrics'][target]['A']['ndcg@20'] += 1e-4; path.write_text(json.dumps(record))
    with pytest.raises(RuntimeError, match='does not reproduce'):
        call(runner, monkeypatch, 'run', '--config', config, '--private-dir', tmp_path / 'p', '--approve', sha256(config))
    assert not (root / 'results/missing_state.json').exists()


def test_rehearsal_works_without_any_validation_file(tmp_path, monkeypatch):
    runner, root, config, _ = synthetic_repository(tmp_path, monkeypatch)
    for f in (root / 'data/valid_data').iterdir(): f.unlink()
    call(runner, monkeypatch, 'rehearse', '--config', config)
    r = json.loads((root / 'results/missing_state_rehearsal.json').read_text())
    assert len(r['arms']) == 22 and not {'means', 'primary'} & set(r)
    assert r['eras']['new']['missing_share'] == 0 and r['eras']['old']['zero_share'] == 0
    assert r['eras']['new']['original_w2_mean_on_unplayed'] < r['eras']['old']['original_w2_mean_on_unplayed']


def test_real_configuration_is_the_protocol_grid():
    arms = {a['id']: a for a in CONFIG['arms']}; assert len(arms) == len(CONFIG['arms']) == 22
    assert CONFIG['model'] == {'method': 'turbocf', 'alpha': .5, 'power': 1, 'filter_order': 2, 'batch_size': 256}
    assert list(arms)[:6] == ['W0', 'W2/original', 'GLOBAL/original', 'SHUF0/original', 'SHUF1/original', 'SHUF2/original']
    assert all(a['coding'] == ('original' if i < 6 else 'unified') for i, a in enumerate(CONFIG['arms']))
    assert {a['unplayed_weight'] for a in CONFIG['arms']} == {0, .05, .525, 1.0}
    assert all({c['a'], c['b']} <= set(arms) for c in CONFIG['primary'] + CONFIG['secondary'])
    assert all({s['new'], s['old']} <= set(arms) for s in CONFIG['splits'])

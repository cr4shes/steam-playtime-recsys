"""Run the fixed missing-state experiment (docs/MISSING_STATE_PROTOCOL.md).

  rehearse  training files only; builds every weight and graph, reports no quality
  run       training and validation; needs --approve <sha256 of the config>

Neither phase opens the test split.
"""
import argparse
import importlib.metadata
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

import numpy as np

from gamerel.data import SPLIT_FILES, load_training, load_validation, matrix_from_train
from gamerel.jsonio import write_json
from gamerel.missing_state import (PAIR_TESTS, build_pairs, coding_eras, family_weights, may_be_called_personal,
                                   often_unplayed_games, score_users, set_missing_weight, target_states, unify, verdict)
from gamerel.targets import bootstrap_means, build_targets, metric_values
from gamerel.turbocf import TurboCF
from gamerel.validation import code_revision, sha256, validate_private_dir
from gamerel.weighting import weight_summary

ROOT = Path(__file__).resolve().parents[1]
METRICS = ('recall@10', 'recall@20', 'ndcg@10', 'ndcg@20')
TARGETS = ('ownership', 'played', 'h60', 'median')
REFERENCES = {'W0': 'W0', 'W2/original': 'W2', 'GLOBAL/original': 'GLOBAL', 'SHUF0/original': 'W2_SHUF0',
              'SHUF1/original': 'W2_SHUF1', 'SHUF2/original': 'W2_SHUF2'}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def input_files(cfg, splits):
    folder = ROOT / cfg['data_dir']
    return [{'file': n, 'bytes': (folder / n).stat().st_size, 'sha256': sha256(folder / n)}
            for s in splits for n in SPLIT_FILES[s]]


def context(cfg, config_path, phase):
    return {'schema_version': 1, 'phase': phase, 'created_utc': datetime.now(timezone.utc).isoformat(),
            'scope': 'exploratory_validation_after_the_course_report_not_a_test_result',
            'configuration': cfg, 'config_sha256': sha256(config_path),
            'protocol_sha256': sha256(ROOT / 'docs/MISSING_STATE_PROTOCOL.md'),
            'code_revision': code_revision(ROOT), 'runner_sha256': sha256(Path(__file__)),
            'source_sha256': {p.name: sha256(p) for p in sorted((ROOT / 'src/gamerel').glob('*.py'))},
            'environment': {'python': sys.version.split()[0], 'packages': {
                n: importlib.metadata.version(n) for n in ('numpy', 'scipy', 'pandas')}}}


def arms(cfg, train):
    """Yield (id, weights) in config order; the six recorded arms come first."""
    frames = {'original': train, 'unified': unify(train)}
    often = often_unplayed_games(frames['unified'], cfg['often_unplayed_rate'])
    chosen = {'all': None, 'often_unplayed': often, 'other': ~often}
    for arm in cfg['arms']:
        frame = frames[arm['coding']]
        yield arm['id'], set_missing_weight(frame, family_weights(frame, arm['family'], arm['seed']), arm['family'],
                                            arm['unplayed_weight'], chosen[arm['games']])


def crossed(cfg):
    """(id, history arm, graph arm): two scorings for each split."""
    for s in cfg['splits']:
        yield f"{s['id']}/history_only", s['new'], s['old']
        yield f"{s['id']}/graph_only", s['old'], s['new']


def fit(cfg, matrix):
    model = cfg['model']
    return TurboCF(alpha=model['alpha'], power=model['power'], filter_order=model['filter_order']).fit(matrix)


def rehearse(cfg):
    data = load_training(ROOT / cfg['data_dir'])
    unplayed = unify(data.train).playtime_minutes.isna().to_numpy()
    zero = (data.train.playtime_minutes == 0).to_numpy()
    binary = matrix_from_train(data.train, data.users, data.items)
    probe = np.arange(min(2000, len(data.users)))
    needed = {name for _, h, g in crossed(cfg) for name in (h, g)}
    out, kept = {}, {}
    for name, w in arms(cfg, data.train):
        matrix = matrix_from_train(data.train, data.users, data.items, w)
        if matrix.nnz != int((w > 0).sum()):
            raise RuntimeError('A positive weight was lost from the training graph')
        model = fit(cfg, matrix)
        score_users(model, matrix, binary, probe, {})     # shows only that the arm can run
        if name in needed:
            kept[name] = (model, matrix)
        out[name] = {'weights': weight_summary(w), 'empty_histories': int((np.diff(matrix.indptr) == 0).sum())}
        print('rehearsed', name, flush=True)
    for name, history, graph in crossed(cfg):
        score_users(kept[graph][0], kept[history][1], binary, probe, {})
        print('rehearsed', name, flush=True)
    rows = data.users.get_indexer(data.train.user_id)
    base = family_weights(data.train, 'W2')
    eras = {}
    for era, member in coding_eras(data.train, data.users, cfg['first_change_account']).items():
        inside = member[rows]
        eras[era] = {'players': int(member.sum()), 'rows': int(inside.sum()),
                     'missing_share': float((unplayed & ~zero)[inside].mean()), 'zero_share': float(zero[inside].mean()),
                     'original_w2_mean_on_unplayed': float(base[inside & unplayed].mean(dtype=float))}
    return {'input_files': input_files(cfg, ('train',)), 'users': len(data.users), 'games': len(data.items),
            'training_rows': len(data.train), 'unplayed_rows': int(unplayed.sum()), 'recorded_zeros': int(zero.sum()),
            'eras': eras, 'arms': out, 'validation_files_opened': False, 'test_files_opened': False}


def truth_sets(plan, mask):
    truth = [set() for _ in plan['warm_users']]
    for u, i in zip(plan['user_index'][mask], plan['item_index'][mask]):
        truth[int(u)].add(int(i))
    return truth


def check_reference(cfg, name, row, cohorts):
    """A known arm must reproduce its December 5 ownership and h60 metrics."""
    old = load(ROOT / 'results/engaged_models' / (REFERENCES[name] + '.json'))['metrics']
    for target, cohort in (('ownership', 'all'), ('h60', 'h60')):
        for m in METRICS:
            if abs(row[f'{target}/{m}'][cohorts[cohort]].mean() - old[target]['A'][m]) > cfg['reference_tolerance']:
                raise RuntimeError(f'{name} does not reproduce the recorded {REFERENCES[name]} {target} {m}; stopped')


def distribution(x):
    return {'mean': float(np.mean(x)), 'quantiles': {str(q): float(np.quantile(x, q)) for q in (.1, .25, .5, .75, .9)}}


def evaluate(cfg, data):
    """Every arm's per-user values. Known results are reproduced before new arms."""
    plan = build_targets(data.train, data.valid, data.users, data.items)
    recorded = load(ROOT / 'results/engaged_targets.json')
    if (plan['cohort'] != recorded['cohort'] or plan['counts'] != recorded['counts']
            or plan['target_identity_sha256'] != recorded['target_identity_sha256']
            or input_files(cfg, ('train', 'valid')) != recorded['input_files']):
        raise RuntimeError('Inputs or cohort differ from the recorded December 5 cohort')
    train, valid = unify(data.train), unify(data.valid)
    unified = build_targets(train, valid, data.users, data.items)      # medians of positive minutes
    states = target_states(data.valid)
    warm = plan['masks']['ownership']
    masks = {'ownership': warm, 'h60': plan['masks']['h60'], 'median': unified['masks']['median'], 'played': warm & ~states['unplayed']}
    n = len(plan['warm_users'])
    truth = {t: truth_sets(plan, masks[t]) for t in TARGETS}
    pairs = build_pairs(valid, unified, len(data.items))
    has = {t: np.array([bool(x) for x in truth[t]]) for t in TARGETS}
    cohorts = {'all': np.ones(n, dtype=bool), 'h60': has['h60'], 'played_target': has['played'], 'median': has['median'],
               **{p: np.array([len(x) > 0 for x in pairs[p]]) for p in PAIR_TESTS}}
    training_rows = plan['training_rows']
    eras = {k: v[training_rows] for k, v in coding_eras(data.train, data.users, cfg['first_change_account']).items()}
    binary = matrix_from_train(data.train, data.users, data.items)
    values, public, kept = {}, {}, {}

    def record(name, model, history):
        rankings, accuracy, ties = score_users(model, history, binary, training_rows, pairs,
                                               batch_size=cfg['model']['batch_size'])
        row = {}
        for t in TARGETS:
            table = metric_values(rankings, truth[t])
            row.update({f'{t}/{m}': table[:, j] for j, m in enumerate(METRICS)})
        row.update({f'pair/{p}': accuracy[p] for p in PAIR_TESTS})
        if name in REFERENCES:
            check_reference(cfg, name, row, cohorts)
        hit = (rankings[plan['user_index'][warm]] == plan['item_index'][warm][:, None]).any(axis=1)
        shown = [bool(np.isin(pairs['relative'][u], rankings[u]).any()) for u in np.flatnonzero(cohorts['relative'])]
        public[name] = {'coverage@20': len(np.unique(rankings)) / len(data.items), 'exact_pair_ties': ties,
                        'empty_histories': int((np.diff(history[training_rows].indptr) == 0).sum()),
                        'relative_pair_players_with_a_pair_game_in_top20': float(np.mean(shown)) if shown else None,
                        'hits@20_by_state': {s: {'targets': int(m[warm].sum()), 'hits': int(hit[m[warm]].sum())}
                                             for s, m in states.items()},
                        **({'reproduces': REFERENCES[name]} if name in REFERENCES else {})}
        values[name] = row
        print('evaluated', name, flush=True)

    needed = {name for _, h, g in crossed(cfg) for name in (h, g)}
    for name, w in arms(cfg, data.train):
        matrix = matrix_from_train(data.train, data.users, data.items, w)
        model = fit(cfg, matrix)
        record(name, model, matrix)
        if name in needed:
            kept[name] = (model, matrix)
        if name == 'W2@0':
            cohorts['has_played_history'] = np.diff(matrix[training_rows].indptr) > 0
    for name, history, graph in crossed(cfg):
        record(name, kept[graph][0], kept[history][1])

    unplayed = train.playtime_minutes.isna().groupby(train.user_id).mean().reindex(plan['warm_users']).to_numpy()
    facts = {'training_games': np.diff(binary[training_rows].indptr).astype(float), 'unplayed_share': unplayed,
             'validation_games': plan['n_relevant']['ownership'].astype(float)}
    who = {c: {k: distribution(v[s]) for k, v in facts.items()} for c, s in {**cohorts, **eras}.items() if s.any()}
    counts = {p: np.array([len(x) for x in pairs[p]]) for p in PAIR_TESTS}
    return values, cohorts, eras, public, {'who_is_in_each_group': who, 'pair_counts': {
        p: {'players': int((c > 0).sum()), 'pairs': int(c.sum())} for p, c in counts.items()}}


def metrics_of(cohort):
    if cohort in PAIR_TESTS:
        return [f'pair/{cohort}']
    targets = {'all': ('ownership',), 'has_played_history': ('ownership',), 'h60': ('ownership', 'h60'),
               'played_target': ('played',), 'median': ('median',)}[cohort]
    return [f'{t}/{m}' for t in targets for m in ('recall@20', 'ndcg@20')]


def contrast(values, selection, metric, a, b, draws, names, levels):
    x, y = values[a][metric][selection], values[b][metric][selection]
    d = draws[metric][:, names.index(a)] - draws[metric][:, names.index(b)]
    out = {'metric': metric, 'a': a, 'b': b, 'players': int(selection.sum()), 'mean_a': float(x.mean()),
           'mean_b': float(y.mean()), 'difference': float((x - y).mean()),
           'better': int((x > y).sum()), 'worse': int((x < y).sum()), 'tied': int((x == y).sum())}
    for label, level in levels.items():
        out[label] = np.quantile(d, [(1 - level) / 2, (1 + level) / 2], method='linear').tolist()
    return out


def parts(cfg, columns):
    """Mean and pointwise 95% interval of per-player columns resampled together."""
    samples = bootstrap_means(np.stack(list(columns.values()), axis=1), **cfg['bootstrap'])
    return {k: {'difference': float(v.mean()), 'ci95': np.quantile(samples[:, i], [.025, .975], method='linear').tolist()}
            for i, (k, v) in enumerate(columns.items())}


def history_and_graph(cfg, values, split, selection, metric):
    """Split new - old into the player's own history, the shared graph and their interaction."""
    new, old = values[split['new']][metric][selection], values[split['old']][metric][selection]
    history, graph = (values[f"{split['id']}/{k}"][metric][selection] for k in ('history_only', 'graph_only'))
    return parts(cfg, {'history_only': history - old, 'graph_only': graph - old,
                       'interaction': new - history - graph + old, 'total': new - old})


def analyze(cfg, values, cohorts, eras):
    names, boot = list(values), cfg['bootstrap']
    level = 1 - .05 / len(cfg['primary'])

    def draw(selection, metrics):
        table = np.concatenate([np.stack([values[n][m][selection] for n in names], axis=1) for m in metrics], axis=1)
        samples = bootstrap_means(table, **boot)
        return {m: samples[:, i * len(names):(i + 1) * len(names)] for i, m in enumerate(metrics)}

    if not all(cohorts[c['cohort']].any() for c in cfg['primary']):
        raise RuntimeError('A primary group is empty; it is unavailable and is not replaced')
    cohorts = {c: s for c, s in cohorts.items() if s.any()}
    draws = {c: draw(s, metrics_of(c)) for c, s in cohorts.items()}
    primary = []
    for c in cfg['primary']:
        row = contrast(values, cohorts[c['cohort']], c['metric'], c['a'], c['b'], draws[c['cohort']], names,
                       {'ci95': .95, 'ci_primary': level})
        margin = cfg['margin']['pair' if c['metric'].startswith('pair/') else 'ndcg']
        primary.append({'id': c['id'], 'cohort': c['cohort'], **row, 'margin': margin, 'reading': verdict(*row['ci_primary'], margin)})
    secondary = [{'cohort': c, **contrast(values, cohorts[c], m, s['a'], s['b'], draws[c], names, {'ci95': .95})}
                 for c in cohorts for m in metrics_of(c) for s in cfg['secondary']]
    for row in primary:
        if row['id'] in ('C3', 'C4'):
            row['may_be_called_personal'] = may_be_called_personal(row['reading']['direction'], [
                r['ci95'] for r in secondary if (r['cohort'], r['metric'], r['a']) == (row['cohort'], row['metric'], 'W2@0.05')
                and r['b'] in ('SHUF0@0.05', 'SHUF1@0.05', 'SHUF2@0.05')])
    by_era, splits = [], []
    for era, member in {'everyone': np.ones(len(cohorts['all']), dtype=bool), **eras}.items():
        for cohort, metric in (('all', 'ownership/ndcg@20'), ('h60', 'h60/ndcg@20')):
            chosen = cohorts[cohort] & member
            if chosen.any():
                splits += [{'group': era, 'metric': metric, 'split': s['id'], 'players': int(chosen.sum()),
                            **history_and_graph(cfg, values, s, chosen, metric)} for s in cfg['splits']]
        chosen = member & cohorts['all']
        if chosen.any():
            v = {k: values[k]['ownership/ndcg@20'][chosen] for k in ('W0', 'W2/original', 'W2@0.525')}
            by_era.append({'group': era, 'id': 'old_loss', 'metric': 'ownership/ndcg@20', 'players': int(chosen.sum()),
                           **parts(cfg, {'original_w2_minus_w0': v['W2/original'] - v['W0'], 'coding_part': v['W2/original'] - v['W2@0.525'],
                                         'minutes_part': v['W2@0.525'] - v['W0']})})
        for c in cfg['primary'] if era != 'everyone' else []:
            chosen = cohorts[c['cohort']] & member
            if chosen.any():
                by_era.append({'group': era, 'id': c['id'], **contrast(
                    values, chosen, c['metric'], c['a'], c['b'], draw(chosen, [c['metric']]), names, {'ci95': .95})})
    both, often, other, neither = (values[k]['h60/ndcg@20'][cohorts['h60']] for k in (
        'W2@0.05', 'W2@0.05/often_unplayed', 'W2@0.05/other_games', 'W2@0.525'))
    means = {n: {c: {m: float(values[n][m][s].mean()) for m in metrics_of(c)} for c, s in cohorts.items()} for n in names}
    return {'group_players': {c: int(s.sum()) for c, s in {**cohorts, **eras}.items()}, 'means': means, 'primary': primary,
            'primary_interval_level': level, 'secondary_pointwise': secondary, 'by_account_era': by_era,
            'history_and_graph': splits, 'often_unplayed_games_h60': parts(cfg, {
                'often_only': often - neither, 'other_only': other - neither, 'interaction': both - often - other + neither}),
            'bootstrap': {**boot, 'unit': 'player', 'rng': 'PCG64', 'interval': 'percentile'}}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['rehearse', 'run'])
    p.add_argument('--config', type=Path, default=ROOT / 'configs/missing_state.json')
    p.add_argument('--output', type=Path)
    p.add_argument('--private-dir', type=Path, default=ROOT / 'results/private/missing_state')
    p.add_argument('--approve', help='sha256 of the config that was read and approved')
    args = p.parse_args()
    cfg = load(args.config)
    output = args.output or ROOT / ('results/missing_state_rehearsal.json' if args.phase == 'rehearse'
                                    else 'results/missing_state.json')
    if output.exists():
        raise SystemExit(f'{output.name} already exists; a finished result is never overwritten')
    started = time.perf_counter()
    if args.phase == 'rehearse':
        result = rehearse(cfg)
    else:
        if args.approve != sha256(args.config):
            raise SystemExit('Not approved: pass --approve with the sha256 of this exact config')
        validate_private_dir(args.private_dir)
        args.private_dir.mkdir(parents=True, exist_ok=True)
        private = args.private_dir / 'per_user.npz'
        if private.exists():
            raise SystemExit('Private per-user values already exist; not overwritten')
        values, cohorts, eras, public, described = evaluate(cfg, load_validation(ROOT / cfg['data_dir']))
        np.savez_compressed(private, **{f'group/{k}': v for k, v in {**cohorts, **eras}.items()},
                            **{f'{n}/{m}': v for n, row in values.items() for m, v in row.items()})
        result = {'input_files': input_files(cfg, ('train', 'valid')), 'arms': public, **described,
                  **analyze(cfg, values, cohorts, eras), 'private_sha256': sha256(private),
                  'test_files_opened': False}
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, {**context(cfg, args.config, args.phase), **result,
                        'seconds': time.perf_counter() - started}, exclusive=True)
    print('wrote', os.path.relpath(output, ROOT))


if __name__ == '__main__':
    main()

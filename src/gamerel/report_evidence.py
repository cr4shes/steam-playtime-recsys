"""Read-only, aggregate-only numerical evidence for the intermediate report.

No data loader, model or private sidecar is imported. Values remain references
to saved JSON fields; Markdown and figures consume the same entries.
"""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import subprocess


class EvidenceError(ValueError):
    """A required saved value, identity or numerical relationship is invalid."""


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


def same(a, b, label):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        require(math.isclose(a, b, rel_tol=0, abs_tol=1e-12), 'Contradictory ' + label)
    else:
        require(a == b, 'Contradictory ' + label)


@dataclass(frozen=True)
class Ref:
    file: str
    keys: tuple = ()

    def at(self, *keys):
        return Ref(self.file, self.keys + keys)

    @property
    def field(self):
        return '$' + ''.join('[' + (str(k) if isinstance(k, int) else json.dumps(k)) + ']' for k in self.keys)


class Sources:
    def __init__(self, root, committed):
        self.root = Path(root).resolve()
        self.committed = committed
        self.documents = {}
        self.hashes = {}
        self.blobs = {}
        self.verified_references = 0

    def load(self, name):
        require(not Path(name).is_absolute() and '..' not in Path(name).parts, 'Nonportable source name')
        parts = Path(name).parts
        require(name.endswith('.json') and ('private' not in parts)
                and not any(p.endswith('_users') for p in parts)
                and (parts[0] == 'results' or name == 'reports/data_audit.json'), 'Forbidden evidence source: ' + name)
        if name not in self.documents:
            path = self.root/name
            require(path.resolve().is_relative_to(self.root) and path.is_file(), 'Missing public source: ' + name)
            raw = path.read_bytes()
            try:
                document = json.loads(raw)
            except (ValueError, UnicodeError) as error:
                raise EvidenceError('Invalid JSON: ' + name) from error
            if self.committed:
                try:
                    blob = subprocess.check_output(['git', '--no-optional-locks', 'rev-parse', 'HEAD:' + name], cwd=self.root).decode().strip()
                    saved = json.loads(subprocess.check_output(['git', '--no-optional-locks', 'show', 'HEAD:' + name], cwd=self.root))
                except subprocess.CalledProcessError as error:
                    raise EvidenceError('Source is not committed: ' + name) from error
                require(document == saved, 'Uncommitted scientific source changes: ' + name)
                self.blobs[name] = blob
            self.documents[name] = document
            self.hashes[name] = hashlib.sha256(raw).hexdigest()
        return self.documents[name]

    def get(self, ref):
        require(not any('test' in str(k).lower() for k in ref.keys), 'Test-split evidence is outside report scope')
        value = self.load(ref.file)
        try:
            for key in ref.keys:
                value = value[key]
        except (KeyError, IndexError, TypeError) as error:
            raise EvidenceError('Missing ' + ref.file + '::' + ref.field) from error
        return value

    def number(self, ref):
        value = self.get(ref)
        require(type(value) in (int, float) and math.isfinite(value), 'Nonfinite/missing number: ' + ref.file + '::' + ref.field)
        return value

    def find(self, ref, **criteria):
        rows = self.get(ref)
        require(isinstance(rows, list), 'Expected array: ' + ref.field)
        matches = []
        for i, row in enumerate(rows):
            matched = True
            for key, value in criteria.items():
                actual = row
                for part in key.split('.'):
                    actual = actual.get(part, {}) if isinstance(actual, dict) else {}
                matched &= actual == value
            if matched:
                matches.append(ref.at(i))
        require(len(matches) == 1, 'Expected exactly one source row: ' + ref.file + ' ' + str(criteria))
        return matches[0]

    def verify_public_references(self):
        """Follow public JSON integrity references only, never raw/private paths."""
        done = set()
        while set(self.documents) - done:
            name = next(iter(sorted(set(self.documents) - done)))
            done.add(name)
            def walk(value):
                if isinstance(value, dict):
                    file = value.get('file')
                    if isinstance(file, str) and file.endswith('.json') and 'sha256' in value:
                        candidates = [(self.root/name).parent/file, self.root/file, self.root/'results'/file]
                        public = []
                        for p in candidates:
                            p = p.resolve()
                            if not p.is_relative_to(self.root):
                                continue
                            rel = p.relative_to(self.root)
                            if rel.parts[0] not in ('results', 'reports') or 'private' in rel.parts or any(k.endswith('_users') for k in rel.parts):
                                continue
                            if p.is_file():
                                public.append(rel.as_posix())
                        if public:
                            matches = []
                            for candidate in set(public):
                                self.load(candidate)
                                if self.hashes[candidate] == value['sha256']:
                                    matches.append(candidate)
                            require(bool(matches), 'Public source hash mismatch: ' + name + ' -> ' + file)
                            self.verified_references += 1
                    for child in value.values():
                        walk(child)
                elif isinstance(value, list):
                    for child in value:
                        walk(child)
            walk(self.documents[name])


@dataclass
class Entry:
    id: str
    section: str
    arm: str
    quantity: str
    reference: Ref
    settings_reference: Ref
    user_reference: Ref | None
    target_reference: Ref | None
    target: str
    averaging: str
    split: str = 'valid'
    interval: tuple = ()
    status: str = 'validation-only; exploratory'
    notes: str = ''
    derivation: str = ''
    extra_references: tuple = ()
    book: Sources | None = None

    @property
    def value(self):
        value = self.book.number(self.reference)
        if self.derivation == 'minutes_at_log_floor':
            return self.book.number(self.extra_references[0]) * math.expm1(value)
        if self.derivation == 'subtract':
            return value - self.book.number(self.extra_references[0])
        return value

    @property
    def users(self):
        return self.book.number(self.user_reference) if self.user_reference else None

    @property
    def targets(self):
        return self.book.number(self.target_reference) if self.target_reference else None

    @property
    def ci(self):
        return tuple(self.book.number(r) for r in self.interval)

    @property
    def references(self):
        return tuple(r for r in (self.reference, *self.interval, *self.extra_references, self.user_reference, self.target_reference, self.settings_reference) if r)


class Index:
    def __init__(self, book):
        self.book = book
        self.entries = []
        self.by_id = {}
        self.figure1 = []
        self.figure2 = []
        self.figure3 = []
        self.nonempty = []

    def add(self, id, section, arm, quantity, ref, settings, users, targets, target='ownership', averaging='macro over all warm users; empty truth zero', **extra):
        require(id not in self.by_id, 'Duplicate evidence id: ' + id)
        if extra.get('split') == 'train' and 'status' not in extra:
            extra['status'] = 'training-only diagnostic; exploratory study context'
        entry = Entry(id, section, arm, quantity, ref, settings, users, targets, target, averaging, book=self.book, **extra)
        entry.value
        entry.users
        entry.targets
        if entry.interval:
            require(len(entry.interval) == 2 and entry.ci[0] <= entry.ci[1], 'Invalid saved interval: ' + id)
        self.book.get(settings)
        self.entries.append(entry); self.by_id[id] = entry
        return entry


ACCURACY = ('recall@20', 'ndcg@20')
METRICS = (*ACCURACY, 'coverage_at_max_k', 'tail_share@20')


def build_index(root, *, committed=True):
    b = Sources(root, committed); out = Index(b)
    base = Ref('results/dec04_validation.json')
    master = b.load(base.file)
    require(master['status'] == 'complete' and master['evaluation']['split'] == 'valid', 'Invalid primary validation source')
    require(master['evaluation']['candidate_catalog'] == 'all_training_items'
            and master['evaluation']['seen_mask'] == 'independent_binary_training_ownership'
            and master['evaluation']['tie_break'] == 'stable_training_catalog_order', 'Ranking policy mismatch')
    users = base.at('cohort', 'count'); targets = base.at('data', 'valid_interactions')
    train_users = base.at('data', 'train_users'); train_targets = base.at('data', 'train_interactions')

    def metric_rows(prefix, section, arm, row, config=None, metrics=METRICS, **extra):
        cfg = config or row.at('configuration')
        for metric in metrics:
            require(0 <= b.number(row.at('metrics', metric)) <= 1,
                    'Invalid metric fraction: ' + row.file + ' ' + metric)
            averaging = ('unique recommended items / full training catalog' if metric == 'coverage_at_max_k'
                         else 'pooled recommendation slots' if metric == 'tail_share@20'
                         else 'macro over all warm users; empty truth zero')
            out.add(prefix + '/' + metric, section, arm, metric, row.at('metrics', metric), cfg,
                    row.at('metrics', 'evaluated_users'), row.at('metrics', 'evaluated_heldout_interactions'),
                    averaging=averaging, **extra)

    def primary_row(weight):
        return b.find(base.at('runs'), **{'configuration.weight': weight})

    fixed = {weight: primary_row(weight) for weight in ('W0', 'W1', 'W2', 'W3')}
    global_file = Ref('results/dec05_controls/dec05_GLOBAL_1E9.json')
    global_row = global_file.at('runs', 0)
    for arm, row in [*fixed.items(), ('GLOBAL', global_row)]:
        cfg = b.get(row.at('configuration'))
        require(cfg['alpha'] == .5 and cfg['power'] == 1 and cfg['filter_order'] == 2 and cfg['epsilon'] == .05, 'Figure1 settings mismatch')
        if arm == 'GLOBAL': require(cfg['lambda'] == 1e9, 'GLOBAL must remain the finite endpoint control')
        metric_rows('primary/' + arm, '01 Fixed-alpha primary comparison', arm, row)
        out.figure1.append(out.by_id['primary/' + arm + '/ndcg@20'])
    require(max(out.figure1, key=lambda p: p.value).arm == 'W0', 'Unexpected primary ordering; review evidence')

    # Explicit data facts never select historical test-summary fields.
    for key in ('train_users', 'train_items', 'train_interactions', 'train_missing_durations', 'valid_users', 'valid_interactions'):
        training = key.startswith('train')
        out.add('data/' + key, '02 Development data and integrity', 'dataset', key, base.at('data', key), base.at('evaluation'),
                train_users if training else users, train_targets if training else targets,
                target='training ownership' if training else 'ownership', averaging='descriptive count; no user averaging',
                split='train' if training else 'valid', status='training/validation descriptive; exploratory study context')
    audit = Ref('reports/data_audit.json')
    for split in ('train', 'valid'):
        for key in ('users', 'items', 'interactions', 'missing_share', 'zero_share'):
            out.add('audit/' + split + '/' + key, '02 Development data and integrity', 'dataset', key,
                    audit.at('splits', split, key), audit.at('parse', split), train_users if split == 'train' else users,
                    train_targets if split == 'train' else targets, target='training ownership' if split == 'train' else 'ownership',
                    averaging='descriptive count/share', split=split, status='training/validation descriptive; exploratory study context')
    for split, pairs in (('train', (('users', 'train_users'), ('items', 'train_items'), ('interactions', 'train_interactions'))),
                         ('valid', (('users', 'valid_users'), ('interactions', 'valid_interactions')))):
        for key, canonical in pairs:
            same(b.number(audit.at('splits', split, key)), b.number(base.at('data', canonical)), split + ' audit ' + key)
    for group, values in master['data']['integrity'].items():
        if isinstance(values, dict):
            for key in values:
                if type(values[key]) is int:
                    training = key == 'train'
                    out.add('integrity/' + group + '/' + key, '02 Development data and integrity', 'dataset', group + ':' + key,
                            base.at('data', 'integrity', group, key), base.at('evaluation'), train_users if training else users,
                            train_targets if training else targets, split='train' if training else 'valid',
                            target='training ownership' if training else 'train/validation integrity', averaging='descriptive integrity count')
    for key in ('games_with_no_observed_duration', 'games_with_fewer_than_30_observed', 'users_with_all_durations_missing'):
        out.add('duration/' + key, '02 Development data and integrity', 'dataset', key, audit.at('durations', key),
                base.at('evaluation'), train_users, train_targets, split='train', averaging='training descriptive count')
    for key in ('tail_catalog_items', 'catalog_items', 'maximum_tail_training_interactions'):
        out.add('tail/' + key, '02 Development data and integrity', 'dataset', key, base.at('tail_definition', key),
                base.at('tail_definition'), train_users, train_targets, split='train', averaging='training catalog definition')

    baseline = Ref('results/day1_validation.json')
    for i, row in enumerate(b.get(baseline.at('runs'))):
        metric_rows('baseline/' + row['id'], '03 Historical baselines (separate neighborhood settings)', row['id'],
                    baseline.at('runs', i), metrics=(*ACCURACY, 'coverage_at_max_k'))
    w1 = fixed['W1']
    for key in ('zero_weight_users', 'zero_weight_items'):
        out.add('w1/' + key, '04 Original W1 support and separate floor sensitivity', 'W1', key, w1.at(key),
                w1.at('configuration'), train_users, train_targets, split='train', averaging='training graph count')
    for key in ('graph_interactions', 'zero_duration_interactions', 'zero_duration_zero_weights'):
        out.add('w1/' + key, '04 Original W1 support and separate floor sensitivity', 'W1', key, w1.at('weight_support', key),
                w1.at('configuration'), train_users, train_targets, split='train', averaging='training graph count')
    eps = primary_row('W1_EPS')
    metric_rows('eps', '04 Original W1 support and separate floor sensitivity', 'W1_EPS (sensitivity)', eps)
    out.add('eps/minutes', '04 Original W1 support and separate floor sensitivity', 'W1_EPS (sensitivity)',
            'short-positive floor threshold, minutes (derived)', eps.at('configuration', 'w1_floor'), eps.at('configuration'),
            train_users, train_targets, split='train', averaging='configured transformation boundary, not a new experiment',
            derivation='minutes_at_log_floor', extra_references=(eps.at('configuration', 'c_minutes'),), notes='derived c_minutes * expm1(w1_floor)')

    day3 = Ref('results/day3_primary_comparison_1792mib.json')
    for i, row in enumerate(b.get(day3.at('runs'))):
        ref = day3.at('runs', i)
        metric_rows('filters/' + row['id'], '05 Controlled filter comparison', row['configuration']['weight'], ref,
                    metrics=(*ACCURACY, 'coverage_at_max_k'))
        if row['configuration']['filter_order'] == 2:
            for metric in (*ACCURACY, 'coverage_at_max_k'):
                same(row['metrics'][metric], b.number(fixed[row['configuration']['weight']].at('metrics', metric)), 'fixed-filter point metric')

    sensitivity = Ref('results/early_dec05_sensitivity.json')
    grid = b.get(sensitivity.at('alpha_runs'))
    require(len(grid) == 12 and {(r['configuration']['weight'], r['configuration']['alpha']) for r in grid}
            == {(w, a) for w in fixed for a in (.3, .5, .7)}, 'Incomplete/contradictory matched alpha grid')
    selected = []
    for weight in fixed:
        winner = max((r for r in grid if r['configuration']['weight'] == weight),
                     key=lambda r: (r['metrics']['ndcg@20'], -abs(r['configuration']['alpha']-.5), -r['configuration']['alpha']))
        selected.append(winner['id'])
    same(set(selected), set(b.get(sensitivity.at('selected_alpha_ids'))), 'selected alpha identities')
    for i, row in enumerate(grid):
        metric_rows('alpha/' + row['id'], '06 Matched three-value alpha sensitivity', row['configuration']['weight'],
                    sensitivity.at('alpha_runs', i), notes='Best only within the saved three-value validation grid' if row['id'] in selected else '')
        if row['configuration']['alpha'] == .5:
            for metric in METRICS:
                same(row['metrics'][metric], b.number(fixed[row['configuration']['weight']].at('metrics', metric)), 'reused alpha-half metric')
    selected_rows = {w: next(i for i, r in enumerate(grid) if r['configuration']['weight'] == w and r['id'] in selected) for w in fixed}
    out.add('alpha/selected-W3-minus-W2', '06 Matched three-value alpha sensitivity', 'W3-W2', 'selected absolute ndcg@20 difference (derived)',
            sensitivity.at('alpha_runs', selected_rows['W3'], 'metrics', 'ndcg@20'), sensitivity.at('model_selection'), users, targets,
            derivation='subtract', extra_references=(sensitivity.at('alpha_runs', selected_rows['W2'], 'metrics', 'ndcg@20'),),
            notes='Difference of saved selected means; no independent post-selection inference')
    lambdas = b.get(sensitivity.at('lambda_runs'))
    same([r['sensitivity_lambda'] for r in lambdas], [0, 3.75, 15, 60], 'bounded lambda grid')
    for i, row in enumerate(lambdas):
        ref = sensitivity.at('lambda_runs', i)
        metric_rows('lambda/' + str(i), '07 Shrinkage sensitivity, fixed alpha=0.5', 'W2 anchor' if i == 0 else 'W3', ref,
                    notes='lambda0 is an equivalent W2 anchor, not a new W3 run' if i == 0 else '')
        for group in ('n_lt_30', 'n_30_99', 'n_ge_100'):
            for metric in ('recall@20', 'hits@20', 'coverage_at_max_k', 'relevant_interactions', 'relevant_unique_items', 'catalog_items'):
                group_ref = ref.at('metrics', 'item_group_metrics', 'groups', group)
                out.add('lambda-group/' + str(i) + '/' + group + '/' + metric, '07 Shrinkage sensitivity, fixed alpha=0.5',
                        'W2 anchor' if i == 0 else 'W3', metric, group_ref.at(metric), ref.at('configuration'), users,
                        group_ref.at('relevant_interactions'), target='ownership, training-derived ' + group,
                        averaging='micro relevant-target recall; group item coverage; exact denominators', notes='full catalog ranking; group never restricts candidates')
                if metric in ('relevant_interactions', 'relevant_unique_items', 'catalog_items'):
                    same(b.number(group_ref.at(metric)), b.number(fixed['W2'].at('metrics', 'item_group_metrics', 'groups', group, metric)), 'lambda group denominator')

    paired = Ref('results/dec04_rq1_paired.json')
    same(b.get(paired.at('historical_core_source_sha256')), b.get(day3.at('source_sha256')), 'paired executed source fingerprint')
    for i, row in enumerate(b.get(paired.at('rq1_pairs'))):
        r = paired.at('rq1_pairs', i); arm = row['a'] + '-' + row['b']
        same(row['mean_difference'], b.number(fixed[row['a']].at('metrics', row['metric'])) - b.number(fixed[row['b']].at('metrics', row['metric'])), 'ownership paired difference')
        point = out.add('ownership-pair/' + str(i), '08 Exploratory ownership paired inference', arm, 'absolute difference ' + row['metric'],
                        r.at('mean_difference'), paired.at('bootstrap_settings'), r.at('n_users'), targets,
                        interval=(r.at('mean_ci', 'ci_low'), r.at('mean_ci', 'ci_high')),
                        notes='settings/model: day3 primary registry; pointwise intervals; Holm family12 for saved p-values')
        if row['a'] == 'W2' and row['b'] == 'W0' and row['metric'] == 'ndcg@20':
            out.figure2.append(point)
        for key in ('improved', 'worsened', 'tied', 'cohen_dz', 'rank_biserial'):
            out.add('ownership-stat/' + str(i) + '/' + key, '08 Exploratory ownership paired inference', arm, key, r.at(key),
                    r.at('settings'), r.at('n_users'), targets, averaging='paired user descriptive effect/sign count')
        for key in ('p', 'holm_p_family_12'):
            out.add('ownership-p/' + str(i) + '/' + key, '08 Exploratory ownership paired inference', arm, key, r.at('wilcoxon', key),
                    r.at('wilcoxon', 'settings'), r.at('n_users'), targets, averaging='saved two-sided Wilcoxon; exploratory, not a mean test')

    analysis = Ref('results/dec04_analysis.json')
    for i, row in enumerate(b.get(analysis.at('rq2_pairs'))):
        r = analysis.at('rq2_pairs', i)
        out.add('rq2-ci/' + str(i), '08 Exploratory ownership paired inference', row['a'] + '-' + row['b'],
                'group relevant-target recall@20 difference', r.at('micro_recall_difference', 'estimate'),
                r.at('micro_recall_difference', 'settings'), r.at('micro_recall_difference', 'n_users'), r.at('relevant_interactions'),
                target='ownership; training-derived ' + row['group'], averaging='micro target recall; whole-user clusters, shared target denominator',
                interval=(r.at('micro_recall_difference', 'ci_low'), r.at('micro_recall_difference', 'ci_high')))
    for i, row in enumerate(b.get(analysis.at('w1_eps_sensitivity'))):
        r = analysis.at('w1_eps_sensitivity', i)
        out.add('eps-ci/' + str(i), '04 Original W1 support and separate floor sensitivity', 'W1_EPS-W1', 'absolute difference ' + row['metric'],
                r.at('mean_difference'), r.at('mean_ci', 'settings'), r.at('n_users'), targets,
                interval=(r.at('mean_ci', 'ci_low'), r.at('mean_ci', 'ci_high')))

    target_record = Ref('results/engaged_targets.json')
    counts = b.get(target_record.at('counts'))
    for definition, count in counts.items():
        require(sum(count['partition'].values()) == b.number(targets), 'Incomplete target exclusion partition')
        for key in ('eligible_targets', 'eligible_users', 'users_without_eligible_targets', 'eligible_cold_item_targets'):
            out.add('target-count/' + definition + '/' + key, '09 Secondary target definitions and exclusions', definition, key,
                    target_record.at('counts', definition, key), target_record.at('threshold_policy'), users, targets,
                    target=definition, averaging='descriptive target/user count')
        for key in count['partition']:
            out.add('target-exclusion/' + definition + '/' + key, '09 Secondary target definitions and exclusions', definition, key,
                    target_record.at('counts', definition, 'partition', key), target_record.at('threshold_policy'), users, targets,
                    target=definition, averaging='mutually exclusive target counts')
        for cohort in ('eligible_users', 'empty_target_users'):
            r = target_record.at('missingness', definition, cohort)
            for key in ('training_missing_fraction', 'validation_missing_fraction'):
                out.add('missingness/' + definition + '/' + cohort + '/' + key, '09 Secondary target definitions and exclusions', definition,
                        key + ':' + cohort, r.at(key, 'mean'), target_record.at('threshold_policy'), r.at('count'), None,
                        target='duration observability diagnostic; no ranking target denominator', averaging='mean of user missing-duration fractions')
            out.add('all-missing/' + definition + '/' + cohort, '09 Secondary target definitions and exclusions', definition,
                    'users_all_validation_durations_missing:' + cohort, r.at('users_all_validation_durations_missing'),
                    target_record.at('threshold_policy'), r.at('count'), None, target='duration observability diagnostic', averaging='descriptive user count')

    arms = ('W0', 'W1', 'W2', 'W3', 'W2_SHUF0', 'W2_SHUF1', 'W2_SHUF2', 'GLOBAL', 'GLOBAL_SHUF0')
    for arm in arms:
        model = Ref('results/engaged_models/' + arm + '.json')
        for definition in ('ownership', 'median', 'q75', 'h60'):
            for cohort in ('A', 'B'):
                m = model.at('metrics', definition, cohort)
                for metric in ACCURACY:
                    out.add('engaged/' + arm + '/' + definition + '/' + cohort + '/' + metric,
                            '10 Ownership and secondary engaged point means', arm, metric, m.at(metric), model.at('configuration', 'model'),
                            m.at('users'), m.at('targets'), target=definition,
                            averaging='nonempty-user macro mean' if cohort == 'A' else 'all original warm users; empty truth zero',
                            notes='arm parameters: ' + model.at('arm').field + '; post-hoc outcome-defined cohort' if definition != 'ownership' else '')
                same(b.number(m.at('users')), count['original_warm_users'] if cohort == 'B' else
                     b.number(users) if definition == 'ownership' else counts[definition]['eligible_users'], 'engaged user count')
            for metric in ACCURACY:
                if definition == 'ownership':
                    row = fixed.get(arm) or (global_row if arm == 'GLOBAL' else None)
                    if row:
                        same(b.number(model.at('metrics', definition, 'A', metric)), b.number(row.at('metrics', metric)), 'ownership compatibility')
                else:
                    same(b.number(model.at('metrics', definition, 'B', metric)),
                         b.number(model.at('metrics', definition, 'A', metric))*counts[definition]['eligible_users']/b.number(users), 'empty-filled engaged mean')
        if 'SHUF' in arm:
            for key in ('changed_edges', 'changed_items'):
                out.add('shuffle/' + arm + '/' + key, '11 Assignment negative-control diagnostics', arm, key,
                        model.at('mechanism', 'permutation', key), model.at('arm'), train_users, train_targets,
                        split='train', averaging='training assignment count', target='observed training durations, including zero; missing fixed')
        if arm in ('W2', 'GLOBAL'):
            for key in ('mean', 'std'):
                out.add('item-means/' + arm + '/' + key, '11 Assignment negative-control diagnostics', arm, 'per-item weight ' + key,
                        model.at('mechanism', 'per_item_mean_weights', key), model.at('arm'), train_users, train_targets,
                        split='train', averaging='equal weight per catalog item', target='training weight diagnostic')

    for definition in ('median', 'q75', 'h60'):
        for cohort in ('A', 'B'):
            paired_engaged = Ref('results/engaged_paired/' + definition + '_' + cohort + '.json')
            for i, row in enumerate(b.get(paired_engaged.at('comparisons'))):
                if row['metric'] not in ACCURACY: continue
                r = paired_engaged.at('comparisons', i)
                for which in ('a', 'b'):
                    model = Ref('results/engaged_models/' + row[which] + '.json')
                    same(row['mean_' + which], b.number(model.at('metrics', definition, cohort, row['metric'])), 'engaged paired mean')
                same(row['mean_difference'], row['mean_a'] - row['mean_b'], 'engaged paired difference')
                same(row['users'], b.number(paired_engaged.at('users')), 'paired population')
                expected_users = counts[definition]['eligible_users'] if cohort == 'A' else b.number(users)
                same(row['users'], expected_users, 'paired cohort size')
                point = out.add('engaged-pair/' + definition + '/' + cohort + '/' + str(i), '12 Secondary paired differences',
                                row['a'] + '-' + row['b'], 'absolute difference ' + row['metric'], r.at('mean_difference'),
                                paired_engaged.at('bootstrap_settings'), paired_engaged.at('users'), target_record.at('counts', definition, 'eligible_targets'),
                                target=definition, averaging='nonempty-user macro mean' if cohort == 'A' else 'all original warm users; empty truth zero',
                                interval=(r.at('ci95', 0), r.at('ci95', 1)), notes='model settings: configuration.model; pointwise post-hoc intervals')
                if definition == 'median' and cohort == 'A' and row['a'] == 'W2' and row['b'] == 'W0' and row['metric'] == 'ndcg@20':
                    out.figure2.append(point)

    mechanism = Ref('results/dec06_analysis.json'); prepare = Ref('results/dec06_prepare.json')
    same(b.get(mechanism.at('selected_cohort')), b.get(prepare.at('selected_cohort')), 'ordered selected-user cohort')
    parts = b.get(mechanism.at('partition'))
    require([p['category'] for p in parts] == ['engaged', 'below_or_zero', 'missing'], 'Disjoint category identity changed')
    same(sum(p['targets'] for p in parts) + b.number(mechanism.at('inapplicable_targets', 'targets')),
         b.number(prepare.at('selected_user_targets')), 'complete disjoint target accounting')
    for i, part in enumerate(parts):
        r = mechanism.at('partition', i); name = part['category']
        same(part['fixed_users'], counts['median']['eligible_users'], 'fixed-user subgroup cohort')
        require(part['empty_truth_policy'] == 'zero', 'Wrong empty-truth policy for Figure3')
        for policy, user_field in (('fixed_user_metrics', 'fixed_users'), ('nonempty_user_metrics', 'nonempty_users')):
            for metric in ACCURACY:
                stats = part[policy][metric]; ref = r.at(policy, metric)
                same(stats['difference_W2_minus_W0'], stats['W2'] - stats['W0'], 'disjoint paired difference')
                for arm in ('W0', 'W2', 'difference_W2_minus_W0'):
                    point = out.add('disjoint/' + name + '/' + policy + '/' + metric + '/' + arm,
                                    ('13a Same-user disjoint targets: fixed cohort, zero-filled' if policy == 'fixed_user_metrics'
                                     else '13b Same-user disjoint targets: nonempty-user means only'), arm, metric, ref.at(arm),
                                    mechanism.at('configuration'), r.at(user_field), r.at('targets'), target=name,
                                    averaging='fixed median-eligible users; empty subgroup truth zero' if policy == 'fixed_user_metrics' else 'nonempty subgroup users only',
                                    interval=(ref.at('ci95', 0), ref.at('ci95', 1)) if arm == 'difference_W2_minus_W0' else (),
                                    notes='W2-W0 absolute difference' if arm == 'difference_W2_minus_W0' else '')
                    if arm == 'difference_W2_minus_W0' and metric == 'ndcg@20':
                        (out.figure3 if policy == 'fixed_user_metrics' else out.nonempty).append(point)
                for arm in ('W0', 'W2', 'difference_W2_minus_W0'):
                    same(part['fixed_user_metrics'][metric][arm], part['nonempty_user_metrics'][metric][arm]*part['nonempty_users']/part['fixed_users'], 'fixed vs nonempty averaging')
        rank = part['rank_movement']
        same(rank['net_hits'], rank['top20_gained']-rank['top20_lost'], 'net target hits')
        for key in ('improved', 'worsened', 'tied', 'top20_gained', 'top20_lost', 'net_hits'):
            out.add('ranks/' + name + '/' + key, '14 Direct target-rank movement', 'W2-W0', key, r.at('rank_movement', key),
                    mechanism.at('configuration'), r.at('fixed_users'), r.at('targets'), target=name, averaging='descriptive target interactions, not independent users')
        for q in ('0.1', '0.25', '0.5', '0.75', '0.9'):
            out.add('ranks/' + name + '/' + q, '14 Direct target-rank movement', 'W2-W0', 'rank change quantile ' + q,
                    r.at('rank_movement', 'rank_change_W2_minus_W0', q), mechanism.at('configuration'), r.at('fixed_users'), r.at('targets'),
                    target=name, averaging='target-rank distribution; negative means improvement')
    same(out.figure2[1].value, out.figure3[0].value, 'engaged vs same-user point difference')
    for a, z in zip(out.figure2[1].ci, out.figure3[0].ci): same(a, z, 'engaged interval compatibility')

    for arm in ('W0', 'W1', 'W2', 'GLOBAL'):
        r = mechanism.at('length', arm)
        same(b.number(r.at('valid_slots')) + b.number(r.at('excluded_undefined_median_slots')), b.number(r.at('total_slots')), 'recommendation slot accounting')
        for key in ('geometric_scale_minutes', 'slot_mean_log1p_minutes', 'valid_slots', 'excluded_undefined_median_slots'):
            out.add('length/' + arm + '/' + key, '15 Recommended-item training-playtime proxy', arm, key, r.at(key), mechanism.at('configuration', 'length'),
                    r.at('users'), r.at('total_slots'), target='top20 recommendation slots; not relevance targets', averaging='defined recommendation slots; undefined training medians excluded')
    strata = b.get(mechanism.at('observability'))
    same(sum(s['users'] for s in strata), b.number(users), 'observability population')
    for i, s in enumerate(strata):
        r = mechanism.at('observability', i)
        for arm in ('W0', 'W2', 'difference_W2_minus_W0'):
            out.add('observability/' + str(i) + '/' + arm, '16 Training-only observability strata', arm, 'ndcg@20', r.at('metrics', arm),
                    mechanism.at('configuration', 'observability'), r.at('users'), None, target='ownership; training-only stratum ' + s['stratum'],
                    averaging='macro within training-derived stratum; target count not saved by stratum',
                    interval=(r.at('metrics', 'ci95', 0), r.at('metrics', 'ci95', 1)) if arm == 'difference_W2_minus_W0' else (),
                    notes='stratum relevant-target count unavailable in aggregate; not reconstructed from private data')

    for weight in ('W0', 'W2'):
        for alpha in ('03', '05', '07'):
            r = Ref('results/dec05_spectra/dec05_' + weight + '_a' + alpha + '_spectrum.json')
            for key in ('maximum_eigenvalue', 'eigenvalues_gt_2', 'dominant_second_order_response'):
                out.add('spectrum/' + weight + '/' + alpha + '/' + key, '17 Spectral diagnostics (separate from original method)', weight, key,
                        r.at(key), r.at('requested_configuration', 'runs', 0), train_users, None,
                        split='train', target='training item graph; no relevance target denominator', averaging='graph spectral diagnostic')
            out.add('correlation/' + weight + '/' + alpha, '17 Spectral diagnostics (separate from original method)', weight,
                    'popularity_vs_mean_eligible_score_spearman', r.at('popularity_vs_mean_eligible_score_spearman'), r.at('requested_configuration', 'runs', 0),
                    r.at('score_cohort', 'count'), None, target='eligible candidate scores; not relevant targets', averaging='per-item correlation on fixed validation-user batch')
    for variant in ('spectral', 'linear'):
        r = Ref('results/dec05_controls/dec05_W0_a07_' + variant + '.json')
        metric_rows('spectral-control/' + variant, '17 Spectral diagnostics (separate from original method)', 'W0 ' + variant + ' diagnostic', r.at('runs', 0))
    for key in ('measured_max_abs_weight_deviation', 'analytic_max_weight_deviation_bound'):
        out.add('endpoint/' + key, '18 Finite GLOBAL endpoint approximation', 'GLOBAL', key, global_file.at('global_endpoint_check', key),
                global_file.at('global_endpoint_check'), train_users, train_targets, split='train', target='training weights', averaging='weight deviation diagnostic')

    # All comparable sources share inputs. Executed-source differences between
    # historical model families are retained rather than overwritten with HEAD.
    b.verify_public_references()
    for name, doc in b.documents.items():
        if 'input_files' in doc:
            same(doc['input_files'], master['input_files'], 'train/validation input hashes in ' + name)
        if 'evaluation' in doc and isinstance(doc['evaluation'], dict) and 'split' in doc['evaluation']:
            evaluation = doc['evaluation']
            require(evaluation['split'] == 'valid', 'Non-validation evaluation in source: ' + name)
            ks = evaluation.get('k_values', [])
            require(isinstance(ks, list) and 20 in ks and max(ks) == 20, 'Coverage is not evaluated at K=20: ' + name)
            for key in ('candidate_catalog', 'seen_mask', 'tie_break', 'cold_user_policy', 'cold_item_policy', 'relevance', 'aggregation', 'batch_size'):
                same(evaluation.get(key), master['evaluation'][key], 'evaluation policy ' + key + ' in ' + name)
        if 'cohort' in doc:
            for key in ('count', 'sha256'):
                same(doc['cohort'].get(key), master['cohort'][key], 'full original cohort identity in ' + name)
        if 'mapping' in doc:
            # Item-only spectral records have no user-mapping field. Ranking
            # records require both; compare every identity actually declared.
            require('items_sha256' in doc['mapping'], 'Missing item mapping: ' + name)
            if 'evaluation' in doc and 'candidate_catalog' in doc['evaluation']:
                require('users_sha256' in doc['mapping'], 'Missing ranking user mapping: ' + name)
            for key in ('users_sha256', 'items_sha256'):
                if key in doc['mapping']:
                    same(doc['mapping'][key], master['mapping'][key], 'mapping identity in ' + name)
    for source in (global_file, *(Ref('results/engaged_models/' + arm + '.json') for arm in arms)):
        for module in ('data.py', 'evaluation.py', 'turbocf.py', 'weighting.py'):
            same(b.get(source.at('source_sha256', module)), master['source_sha256'][module], 'matched scientific module ' + module)
    for settings in (paired.at('rq1_pairs', 0, 'mean_ci', 'settings'),
                     Ref('results/engaged_paired/median_A.json', ('bootstrap_settings',)), mechanism.at('bootstrap_settings')):
        same(b.number(settings.at('confidence_level')), .95, 'figure confidence level')
        for key in ('n_resamples', 'seed', 'batch_size'):
            same(b.number(settings.at(key)), b.number(paired.at('bootstrap_settings', key)), 'figure bootstrap ' + key)
    require(len(out.figure1) == 5 and len(out.figure2) == 2 and len(out.figure3) == 3, 'Incomplete figure series')
    return out

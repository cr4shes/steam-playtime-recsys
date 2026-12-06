"""Render the mechanism handoff from saved aggregate records; no dataset access."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = ('results/dec06_prepare.json', 'results/dec06_ranks/W0.json',
         'results/dec06_ranks/W2.json', 'results/dec06_analysis.json')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def collect():
    records = [load(ROOT / name) for name in NAMES]
    prepare, w0, w2, analysis = records
    for record in records:
        assert record['status'] == 'complete'
        assert record['benchmark']['resource_gate']['passed']
        for field in ('input_files', 'configuration', 'selected_cohort', 'runner_sha256', 'source_sha256'):
            assert record[field] == prepare[field], field
    assert prepare['selected_cohort']['users'] == 21223
    assert sum(x['targets'] for x in prepare['counts'].values()) == prepare['selected_user_targets']
    assert sum(x['users'] for x in analysis['observability']) == 50000
    for r in (w0, w2):
        assert r['cached_top20_exact_users'] == r['score_users'] == 21223
    for part in analysis['partition']:
        rank = part['rank_movement']
        assert rank['targets'] == part['targets'] == rank['ranked_targets']
        assert rank['improved'] + rank['worsened'] + rank['tied'] == part['targets']
        assert rank['W2_hits20'] - rank['W0_hits20'] == rank['net_hits']
    refs = [{'file': name, 'sha256': hashlib.sha256((ROOT/name).read_bytes()).hexdigest()} for name in NAMES]
    evidence = {'scope': 'validation_only_posthoc_exploratory', 'records': refs,
                'fixed_cohort_users': 21223, 'ownership_population_users': 50000,
                'bootstrap_settings': analysis['bootstrap_settings']}
    return evidence, records


def interval(x):
    return f"{x['difference_W2_minus_W0']:+.6f} [{x['ci95'][0]:+.6f}, {x['ci95'][1]:+.6f}]"


def report(e, records):
    prep, w0, w2, a = records
    lines = ['# December 6 workload: mechanism verification', '',
             'All results are **post-hoc, exploratory and validation-only**. This workload',
             'began early on December 5; JSON UTC timestamps retain the actual execution date.',
             'No held-out test evaluation, new tuning or change to model mathematics occurred.', '',
             'Exact settings, source/input/cohort hashes, timings and private-artifact hashes:',
             '[evidence registry](../results/dec06_evidence.json). Full aggregate precision:',
             '[analysis record](../results/dec06_analysis.json).', '',
             '## 1. Same users, disjoint targets', '',
             'Turbo-CF second-order, alpha=0.5, power=1, epsilon=0.05, batch=256;',
             'full 2,473-item training catalog, independent binary seen-item mask and stable',
             'catalog-order score ties. W0/W2 top-20 caches are reused for metrics. Minimal',
             'bounded full scoring supplies target ranks for these 21,223 users only;',
             'every top-20 list agrees exactly with the prior cache in both arms.', '',
             'A: observed positive validation duration >= observed training item median.',
             'B: observed below that median, or observed zero. C: missing duration.',
             'Training medians include observed zeros and use linear quantiles; validation',
             'durations are never imputed. A/B/C are disjoint and cover 76,286 applicable',
             'targets. One additional observed-positive cold-item target has no training',
             'median, is inapplicable to this relative partition and has no catalog rank.',
             'Thus all 76,287 targets of the fixed cohort are accounted for. No selected',
             'known-item positive target lacks a training threshold. The cold target remains',
             'a miss in original ownership evaluation; it is not given a fictitious rank.', '',
             '**Primary means use all 21,223 users, with Recall/NDCG=0 for empty subgroup',
             'truth.** Nonempty-user means below are a different averaging policy.', '',
             '| Targets | Interactions | Nonempty / fixed users | W0 R20 | W2 R20 | Delta R20 [95% CI] | W0 N20 | W2 N20 | Delta N20 [95% CI] |',
             '|---|---:|---:|---:|---:|---|---:|---:|---|']
    for p in a['partition']:
        r, n = [p['fixed_user_metrics'][k] for k in ('recall@20', 'ndcg@20')]
        lines.append(f"| {p['category']} | {p['targets']} | {p['nonempty_users']} / {p['fixed_users']} | {r['W0']:.6f} | {r['W2']:.6f} | {interval(r)} | {n['W0']:.6f} | {n['W2']:.6f} | {interval(n)} |")
    lines += ['', '### Nonempty-user means (separate estimand)', '',
              '| Targets | Users | W0 R20 | W2 R20 | Delta R20 [95% CI] | W0 N20 | W2 N20 | Delta N20 [95% CI] |',
              '|---|---:|---:|---:|---|---:|---:|---|']
    for p in a['partition']:
        r, n = [p['nonempty_user_metrics'][k] for k in ('recall@20', 'ndcg@20')]
        lines.append(f"| {p['category']} | {p['nonempty_users']} | {r['W0']:.6f} | {r['W2']:.6f} | {interval(r)} | {n['W0']:.6f} | {n['W2']:.6f} | {interval(n)} |")
    lines += ['', '### Direct target-rank movement', '',
              'Ranks are 1-based among all unseen training-catalog items, before truncating',
              'to top-20. Delta = W2 rank minus W0 rank; negative means improvement.',
              'These are target interaction counts, not independent users or unique games.', '',
              '| Targets | Improved / worse / tied | Delta rank min / p10 / p25 / median / p75 / p90 / max | W0 / W2 hits20 | Gained / lost | Net hits |',
              '|---|---:|---|---:|---:|---:|']
    for p in a['partition']:
        r = p['rank_movement']; q = r['rank_change_W2_minus_W0']
        quantiles = ' / '.join(f'{v:g}' for v in q.values())
        lines.append(f"| {p['category']} | {r['improved']} / {r['worsened']} / {r['tied']} | {quantiles} | {r['W0_hits20']} / {r['W2_hits20']} | {r['top20_gained']} / {r['top20_lost']} | {r['net_hits']:+d} |")
    lines += ['', 'Full W0/W2 rank distributions (including medians) are in the analysis JSON.',
              'Physical rank movement and changed top-20 hits are measured directly; NDCG',
              'alone is not used to infer promotion/demotion. Subgroup NDCGs have different',
              'ideal DCG denominators and do not add to ownership NDCG. Fixed-user means',
              'and nonempty-user means likewise must not be mixed.', '',
              'The cohort is **outcome-defined**: inclusion depends on observed validation',
              'engagement. Keeping users identical across A/B/C removes changing-user',
              'denominators within this comparison, but does not make the cohort independent',
              'of relevance or establish a pre-existing user type or causal mechanism.', '',
              '## 2. Recommended-item training-playtime proxy', '',
              'Across each arm\'s original 50,000 users and 1,000,000 top-20 slots, pool',
              'log1p(m_i), where m_i is that game\'s observed training median in minutes.',
              'Report exp(mean(log1p(m_i)))-1. This is a recommendation-slot-weighted',
              'geometric-scale quantity in minutes, including zero medians. Undefined',
              'medians are excluded and counted, never replaced by zero. All 23 games',
              'without observed training medians remain candidate items. The JSON also',
              'reports a separately labelled user-weighted mean for reproducibility.', '',
              '| Arm | Mean log1p(minutes) | Geometric-scale minutes | Valid slots | Excluded slots |',
              '|---|---:|---:|---:|---:|']
    for arm, v in a['length'].items():
        lines.append(f"| {arm} | {v['slot_mean_log1p_minutes']:.6f} | {v['geometric_scale_minutes']:.3f} | {v['valid_slots']} | {v['excluded_undefined_median_slots']} |")
    lines += ['', 'This is an observational training-playtime proxy, not intrinsic game length,',
              'completion time or causal evidence for H60. Original H60 results are preserved.', '',
              '## 3. Training-only observability strata', '',
              'For each original warm validation user, observed training durations / all',
              'observed training ownership interactions defines these exhaustive, disjoint',
              'bands. Recorded zero counts as observed; missing duration does not. Original',
              'ownership relevance, all 50,000 users and the same W0/W2 rankings are retained.', '',
              '| Training observability | Users | W0 ownership N20 | W2 ownership N20 | Delta N20 [95% CI] | Median training history size |',
              '|---|---:|---:|---:|---|---:|']
    for s in a['observability']:
        n = s['metrics']
        lines.append(f"| {s['stratum']} | {s['users']} | {n['W0']:.6f} | {n['W2']:.6f} | {interval(n)} | {s['median_training_history_interactions']:g} |")
    lines += ['', 'Strata use training only, but differences remain associations: history size,',
              'item composition and missingness mechanisms can also vary. This does not',
              'attribute a causal effect exclusively to observability.', '',
              '## Bootstrap settings and limits', '',
              '10,000 whole-user paired percentile bootstrap resamples, PCG64 seed20261204,',
              'batch16, 95% pointwise intervals, linear quantiles. Fixed-cohort subgroup',
              'draws are shared across all three categories/arms/metrics; empty users remain.',
              'Nonempty categories and training strata resample users within their own',
              'reported population, using the same declared RNG settings. Models, training,',
              'item thresholds and rankings are fixed; shared-item, training and shuffle-seed',
              'uncertainty are not estimated. No new Wilcoxon tests or adjusted p-values are',
              'computed. These post-hoc validation intervals are not confirmatory or',
              'simultaneous, and do not repair filter/target selection bias.', '',
              '## Reproduction and student handoff', '',
              'The four guarded jobs (prepare, W0 full ranks, W2 full ranks, analysis) use',
              '120s / 1792MiB limits with the existing available-RAM preflight. Timings',
              'include reading/checking saved inputs; they are not isolated speed benchmarks.', '',
              '| Job | Worker seconds | Parent wall seconds | Peak private / working-set MiB |',
              '|---|---:|---:|---:|']
    for r in records:
        gate = r['benchmark']['resource_gate']
        lines.append(f"| {r['job']} | {r['worker_seconds']:.3f} | {gate['parent_wall_seconds']:.3f} | {gate['sampled_peak_private_bytes']/2**20:.2f} / {gate['sampled_peak_working_set_bytes']/2**20:.2f} |")
    lines += ['', 'Commands from the repository root:', '', '```powershell',
              '.\\.venv-clean\\Scripts\\python.exe -B scripts/dec06_mechanism.py --config configs/dec06_mechanism.json --phase prepare --private-dir results/private/dec06_mechanism --log-dir ../_internal_project_records/2026-12-06_mechanism/logs',
              '.\\.venv-clean\\Scripts\\python.exe -B scripts/dec06_mechanism.py --config configs/dec06_mechanism.json --phase ranks --private-dir results/private/dec06_mechanism --log-dir ../_internal_project_records/2026-12-06_mechanism/logs',
              '.\\.venv-clean\\Scripts\\python.exe -B scripts/dec06_mechanism.py --config configs/dec06_mechanism.json --phase analysis --private-dir results/private/dec06_mechanism --log-dir ../_internal_project_records/2026-12-06_mechanism/logs',
              '.\\.venv-clean\\Scripts\\python.exe -B scripts/summarize_dec06.py --check', '```', '',
              'Output names are exclusive and populated: do not overwrite them. Public',
              'summary regeneration uses `scripts/summarize_dec06.py --render-only` and',
              'requires only the committed aggregate JSON, not raw data or private sidecars.',
              'Indexed per-user metrics and per-target ranks remain ignored under',
              '`results/private/dec06_mechanism/`.', '',
              'Student edits: [correction/evidence sheet](../docs/INTERMEDIATE_REPORT_CORRECTIONS.md).',
              'Final-test choices remain a [draft lock](../docs/PROTOCOL_LOCK_DRAFT.md);',
              '[schedule](../docs/RESEARCH_SCHEDULE_DEC05.md). No test access is authorized.', '']
    return '\n'.join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check', action='store_true')
    p.add_argument('--render-only', action='store_true')
    args = p.parse_args()
    evidence, records = collect()
    path = ROOT / 'results/dec06_evidence.json'
    if path.exists():
        assert load(path) == evidence, 'Saved evidence changed; investigate without overwriting'
    elif not args.check:
        with path.open('x', encoding='utf-8') as f:
            json.dump(evidence, f, indent=2, allow_nan=False); f.write('\n')
    if args.check:
        print('Mechanism aggregate records, partitions, rank counts and hashes reconcile; no files written')
    else:
        (ROOT / 'reports/dec06_mechanism.md').write_text(report(evidence, records), encoding='utf-8')
        print('Saved mechanism summary from aggregate evidence; no model or dataset access')


if __name__ == '__main__':
    main()

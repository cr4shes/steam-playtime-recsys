"""Reconcile saved engaged-target evidence and render a factual results summary."""
import argparse
import json
from pathlib import Path

import numpy as np

from gamerel.targets import DEFINITIONS,METRICS
from gamerel.validation import sha256

ROOT=Path(__file__).resolve().parents[1]
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def reference(path):return {'file':path.relative_to(ROOT).as_posix(),'sha256':sha256(path)}


def collect():
    prep=load(ROOT/'results/engaged_targets.json');cfg=load(ROOT/'configs/engaged_validation.json')
    models={};refs=[]
    for arm in cfg['arms']:
        path=ROOT/'results/engaged_models'/(arm['id']+'.json');r=load(path)
        assert r['status']=='complete' and r['benchmark']['resource_gate']['passed']
        assert r['cohort']==prep['cohort'] and r['target_identity_sha256']==prep['target_identity_sha256']
        assert r['input_files']==prep['input_files']
        p=ROOT/r['private_artifact']['file'];assert sha256(p)==r['private_artifact']['sha256']
        models[arm['id']]=r;refs.append(reference(path))
    paired={};pair_refs=[]
    for d in DEFINITIONS[1:]:
        for cohort in ('A','B'):
            p=ROOT/'results/engaged_paired'/(d+'_'+cohort+'.json');r=load(p)
            assert r['status']=='complete' and r['benchmark']['resource_gate']['passed'] and len(r['comparisons'])==24
            paired[d+'_'+cohort]=r;pair_refs.append(reference(p))
    with np.load(ROOT/prep['target_artifact']['file']) as z:
        n=z['n_relevant'];eligible=z['eligible']
    auxiliary={}
    for k,d in enumerate(DEFINITIONS[1:],start=1):
        mask=n[k]>0;auxiliary[d]={}
        for name,r in models.items():
            with np.load(ROOT/r['private_artifact']['file']) as z:v=z['values'][0]
            auxiliary[d][name]={label:{m:float(v[s,i].mean()) for i,m in enumerate(METRICS)}
                                for label,s in [('eligible_users',mask),('empty_target_users',~mask)]}
            for i,m in enumerate(METRICS):
                expected=(v[mask,i].sum()+v[~mask,i].sum())/50000
                assert abs(expected-r['metrics']['ownership']['B'][m])<1e-12
    overlap={'q75_subset_median':bool(np.all(~eligible[2]|eligible[1])),
             'median_targets_below_60_minutes':int((eligible[1]&~eligible[3]).sum()),
             'median_and_h60_targets':int((eligible[1]&eligible[3]).sum())}
    return {'scope':'posthoc_exploratory_validation_secondary_targets_no_test_claim',
            'configuration':reference(ROOT/'configs/engaged_validation.json'),
            'target_record':reference(ROOT/'results/engaged_targets.json'),'model_records':refs,'paired_records':pair_refs,
            'input_files':prep['input_files'],'cohort':prep['cohort'],'target_identity_sha256':prep['target_identity_sha256'],
            'counts':prep['counts'],'definition_overlap':overlap,'ownership_on_engaged_user_cohorts':auxiliary,
            'inference':'144 pointwise user-bootstrap intervals; no multiplicity-adjusted confirmatory claim'},models,paired,prep


def report(e,models,paired,prep):
    lines=['# Secondary engaged-target validation — December 5, 2026','',
           'This is a newly specified **post-hoc exploratory** analysis. It preserves',
           'Proposal v5 and the original ownership retrieval outcome. The original',
           'ownership tables/results were not edited. No test split or new parameter',
           'selection was used. Counts below were reproduced locally, not copied from',
           'the external preview. The unrecovered historical claim remains unverified.','',
           'Protocol and exclusion definitions: [evaluation targets](../docs/evaluation_targets.md).',
           'All configurations, source/data hashes, private artifact references, timings',
           'and full paired results: [evidence registry](../results/engaged_evidence.json).','',
           '## Target counts and partition','',
           '| Definition | Eligible targets | Eligible users A | Empty-target users in B | Cold targets retained |',
           '|---|---:|---:|---:|---:|']
    for d,c in prep['counts'].items():lines.append(f"| {d} | {c['eligible_targets']} | {c['eligible_users']} | {c['users_without_eligible_targets']} | {c['eligible_cold_item_targets']} |")
    lines+=['','| Disjoint category | Median | Q75 | H60 |','|---|---:|---:|---:|']
    for reason in prep['counts']['median']['partition']:
        lines.append('| '+reason+' | '+' | '.join(str(prep['counts'][d]['partition'][reason]) for d in DEFINITIONS[1:])+' |')
    lines+=['','Each column sums to the original 116314 targets. Thresholds use observed',
            'training durations including zero, linear quantiles and >= ties; relative',
            'rules additionally require strictly positive observed validation duration.',
            'H60 keeps qualifying cold targets as misses. All rankings retain the full',
            '2473-item training catalog and original binary seen-item mask.','',
            f"Q75 targets are a subset of Median: {e['definition_overlap']['q75_subset_median']}. ",
            f"Median has {e['definition_overlap']['median_targets_below_60_minutes']} targets below60 minutes;",
            'relative engagement and absolute hour-long engagement are different estimands.','']
    for d in DEFINITIONS[1:]:
        for cohort in ('A','B'):
            n=prep['counts'][d]['eligible_users'] if cohort=='A' else 50000
            lines += [f'## {d}: cohort {cohort} ({n} users)','',
                      'A includes users with eligible truth; B retains all50000 users and assigns',
                      'zero metrics to empty truth. All models share the exact same cohort.','',
                      '| Arm | Recall@10 | Recall@20 | NDCG@10 | NDCG@20 |','|---|---:|---:|---:|---:|']
            for name,r in models.items():
                m=r['metrics'][d][cohort];lines.append('| '+name+' | '+' | '.join(f'{m[k]:.6f}' for k in METRICS)+' |')
    lines+=['','## Paired bootstrap comparisons','',
            '10000 user-clustered resamples; PCG64 seed20261204, batch16, percentile95%',
            'intervals using linear quantiles. All arms/metrics share user draws within',
            'each definition/cohort. Relative intervals resample both difference and',
            'baseline mean. Empty users remain in B resampling. All144 metric contrasts',
            'have absolute/relative intervals in the six paired JSON records. Below are',
            'NDCG@20 and Recall@20; signs use unrounded identical-user differences.',
            'These are pointwise exploratory intervals without simultaneous coverage or',
            'a new significance claim. Shuffle seeds/models/preprocessing are fixed.','']
    for d in DEFINITIONS[1:]:
        for metric in ('ndcg@20','recall@20'):
            lines += [f'### {d}, {metric}','',
                      '| A-B arms | Cohort | Mean difference | 95% CI | Relative difference | Relative 95% CI | Improved/worsened/tied |',
                      '|---|---|---:|---|---:|---|---|']
            for cohort in ('A','B'):
                for r in paired[d+'_'+cohort]['comparisons']:
                    if r['metric']!=metric:continue
                    lo,hi=r['ci95'];rl,rh=r['relative_ci95']
                    lines.append(f"| {r['a']} - {r['b']} | {cohort} | {r['mean_difference']:.6f} | [{lo:.6f}, {hi:.6f}] | {100*r['relative_difference']:.3f}% | [{100*rl:.3f}%, {100*rh:.3f}%] | {r['improved']}/{r['worsened']}/{r['tied']} |")
    lines+=['','## Ownership compatibility and assignment controls','',
            'The eight existing arms exactly reproduce saved per-user ownership R20/N20.',
            'Ordered top20 rankings and R10/N10 were not available for the full cohort,',
            'so each necessary prediction arm was run once and its ranks cached privately.',
            'GLOBAL_SHUF0 is new. The following compatibility table is separate from,',
            'and does not overwrite, the original ownership table.','',
            '| Arm | Original ownership Recall@20 | Original ownership NDCG@20 |','|---|---:|---:|']
    for name,r in models.items():
        m=r['metrics']['ownership']['B'];lines.append(f"| {name} | {m['recall@20']:.6f} | {m['ndcg@20']:.6f} |")
    lines+=['','| Per-item mean-weight diagnostic | Minimum | Maximum | Catalog mean | Catalog SD |','|---|---:|---:|---:|---:|']
    for name in ('W2','W2_SHUF0','W2_SHUF1','W2_SHUF2','GLOBAL','GLOBAL_SHUF0'):
        m=models[name]['mechanism']['per_item_mean_weights'];lines.append(f"| {name} | {m['quantiles']['0']:.9f} | {m['quantiles']['1']:.9f} | {m['mean']:.9f} | {m['std']:.9f} |")
    lines+=['','W2 per-item means deviate from0.525 by at most2.40e-8: observed midranks',
            'average0.5 within each game and missing weights are neutral. GLOBAL item means',
            'vary substantially. Catalog summaries above weight items equally, not by',
            'interaction count. Correlations involving W2 mean differences at rounding',
            'scale should not be interpreted substantively. All shuffles preserve per-item',
            'means exactly, plus weight multisets, missing weights and binary topology.','',
            '| Control | Changed eligible edges | Changed games | Per-item means/multisets/topology preserved |','|---|---:|---:|---|']
    for name in ('W2_SHUF0','W2_SHUF1','W2_SHUF2','GLOBAL_SHUF0'):
        q=models[name]['mechanism']['permutation'];lines.append(f"| {name} | {q['changed_edges']} | {q['changed_items']} | True |")
    lines+=['','## Cohort conditioning and missingness','',
            '| Definition/cohort | Users | Mean training missing fraction | Mean validation missing fraction | Users with all validation durations missing |',
            '|---|---:|---:|---:|---:|']
    for d in DEFINITIONS[1:]:
        for label,x in prep['missingness'][d].items():
            lines.append(f"| {d}/{label} | {x['count']} | {x['training_missing_fraction']['mean']:.6f} | {x['validation_missing_fraction']['mean']:.6f} | {x['users_all_validation_durations_missing']} |")
    lines+=['','These subsets are outcome-defined: eligibility depends on validation',
            'duration labels. Ownership NDCG is recomputed on those same subsets while',
            'retaining all their ownership targets. This describes conditioning on',
            'validation outcomes, not an independent cohort effect or a pre-existing',
            'user type. These auxiliary comparisons have no new uncertainty analysis:','',
            '| Engaged-user subset | Ownership W2-W0 | Ownership W2-SHUF0 | Ownership GLOBAL-GLOBAL_SHUF0 |','|---|---:|---:|---:|']
    for d,v in e['ownership_on_engaged_user_cohorts'].items():
        get=lambda n:v[n]['eligible_users']['ndcg@20']
        lines.append(f"| {d} | {get('W2')-get('W0'):.6f} | {get('W2')-get('W2_SHUF0'):.6f} | {get('GLOBAL')-get('GLOBAL_SHUF0'):.6f} |")
    lines+=['','## Mechanism assessment and limits','',
            'W2 exceeds W0 on all three engaged definitions in this fixed experiment.',
            'W2/W3 have the highest NDCG@20 on the relative median/Q75 target, but GLOBAL',
            'has the highest NDCG@20 on H60 and original W1 also exceeds W2 there. W2 exceeds GLOBAL on median/Q75',
            'but is below GLOBAL on H60. The alternative definition changes the ordering.',
            'No secondary metric or target was substituted to declare a universal winner.','',
            'Under full ownership, both W2 and GLOBAL have lower NDCG than their shuffled',
            'controls. Under engaged targets they exceed their assignment controls. However,',
            'the same reversal is already partly present when ownership is evaluated on',
            'engaged-user subsets. These subsets are themselves defined by validation',
            'outcomes; this does not separate independent effects of cohort and relevance.',
            'Neither causal attribution nor a pre-existing user-type claim follows. Models and',
            'candidate sets did not change. Per-item equalization cannot by itself explain',
            'within-item shuffle differences because item means/multisets are fixed, but',
            'user histories/degrees and normalized graph structure change with assignment.','',
            'These results support task-dependent assignment alignment in this operational',
            'validation setting, not a proven causal preference mechanism. Three W2 seeds',
            'and one GLOBAL seed do not estimate general shuffle variability. User bootstrap',
            'intervals do not include model-training, shared-item or seed uncertainty.',
            'Missingness differs sharply between cohorts; observed positive durations are',
            'not established to be missing at random. Relative targets conceptually align',
            'with local percentiles and were chosen post-hoc. Original RQ1 conclusions and',
            'the unrecovered historical provenance remain unchanged. Future independent-test',
            'use requires a frozen definition/cohort/model/inference protocol and student',
            'approval before any held-out access.','']
    lines+=['## Verification and reproduction','',
            'Development suite:256 passed in19.34s. Fresh non-editable installation in',
            'the isolated environment, source-path injection disabled:256 passed in20.33s;',
            'dependency consistency passed. Eight focused tests cover thresholds, exclusions,',
            'leakage, empty truth, cold targets/users, canonical metric agreement, shuffling',
            'and count-weighted bootstrap agreement with direct indexed resampling.',
            'An independent vectorized target-rank join reconstructed all36 model/target',
            'metric arrays. The existing indexed bootstrap reproduced the median A W2-W0',
            'NDCG20 interval to1e-14. All16 guarded jobs passed with no experiment failures',
            'or retries; maximum wall33.949s and peak1467.52MiB. Privacy:186 files/no findings.',
            'All old scientific artifacts and49 existing private files are unchanged;',
            '10 new indexed private caches remain ignored. No test data, commit or push.','',
            'Exact model/analysis execution commands (repository root):','',
            '```powershell',
            '.\\.venv-clean\\Scripts\\python.exe -B scripts/engaged_validation.py --config configs/engaged_validation.json --phase prepare --private-dir results/private/engaged_validation --log-dir ../_internal_project_records/2026-12-05_engaged_targets/logs',
            '.\\.venv-clean\\Scripts\\python.exe -B scripts/engaged_validation.py --config configs/engaged_validation.json --phase models --private-dir results/private/engaged_validation --log-dir ../_internal_project_records/2026-12-05_engaged_targets/logs',
            '.\\.venv-clean\\Scripts\\python.exe -B scripts/engaged_validation.py --config configs/engaged_validation.json --phase analysis --private-dir results/private/engaged_validation --log-dir ../_internal_project_records/2026-12-05_engaged_targets/logs',
            '.\\.venv-clean\\Scripts\\python.exe -B scripts/summarize_engaged.py --check',
            '```','',
            'Output names are exclusive and already populated. Preserve them; independent',
            'replication needs a clean output location. `summarize_engaged.py --render-only`',
            'regenerates this summary from aggregate evidence without model or data access.','']
    return '\n'.join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');p.add_argument('--render-only',action='store_true');args=p.parse_args()
    path=ROOT/'results/engaged_evidence.json'
    if args.render_only:
        e=load(path);models={load(ROOT/r['file'])['arm']['id']:load(ROOT/r['file']) for r in e['model_records']}
        paired={load(ROOT/r['file'])['definition']+'_'+load(ROOT/r['file'])['cohort_policy']:load(ROOT/r['file']) for r in e['paired_records']}
        prep=load(ROOT/e['target_record']['file'])
    else:
        e,models,paired,prep=collect()
        if path.exists():assert load(path)==e,'Evidence changed; preserve and investigate'
        elif not args.check:
            with path.open('x',encoding='utf-8') as f:json.dump(e,f,indent=2,allow_nan=False);f.write('\n')
    if args.check:print('All engaged evidence reconciles; no files written');return
    (ROOT/'reports/engaged_validation.md').write_text(report(e,models,paired,prep),encoding='utf-8')
    print('Saved reconciled post-hoc results summary; no new model evaluation')


if __name__=='__main__':main()

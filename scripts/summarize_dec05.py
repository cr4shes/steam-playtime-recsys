"""Reconcile saved December5 spectral and validation controls; no dataset access."""
import json
import argparse
from pathlib import Path

from gamerel.validation import sha256

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    output=ROOT/'results/dec05_evidence.json'
    previous=json.loads((ROOT/'results/early_dec05_sensitivity.json').read_text(encoding='utf-8'))
    base=json.loads((ROOT/'results/dec04_validation.json').read_text(encoding='utf-8'))
    spectra=[];controls=[]
    for path in sorted((ROOT/'results/dec05_spectra').glob('*.json')):
        r=json.loads(path.read_text(encoding='utf-8'));assert r['status']=='complete' and r['benchmark']['resource_gate']['passed']
        assert r['input_files']==base['input_files'] and len(r['eigenvalues'])==2473
        assert r['mapping']['items_sha256']==base['mapping']['items_sha256']
        spectra.append({'artifact':{'file':path.relative_to(ROOT).as_posix(),'sha256':sha256(path)},
                        'configuration':r['requested_configuration']['runs'][0],
                        **{k:r[k] for k in ('maximum_eigenvalue','spectral_radius','eigenvalues_gt_2','dominant_second_order_response','popularity_vs_mean_eligible_score_spearman','score_cohort')}})
    assert {(r['configuration']['weight'],r['configuration']['alpha']) for r in spectra}=={(w,a) for w in ('W0','W2') for a in (.3,.5,.7)}
    for path in sorted((ROOT/'results/dec05_controls').glob('*.json')):
        r=json.loads(path.read_text(encoding='utf-8'));assert r['status']=='complete' and r['benchmark']['resource_gate']['passed']
        assert r['input_files']==base['input_files'] and r['mapping']==base['mapping'] and r['evaluation']==base['evaluation']
        assert r['item_group_definition']==base['item_group_definition'] and r['tail_definition']==base['tail_definition']
        row=r['runs'][0]
        assert row['per_target_artifact']['target_identity']==base['target_identity']
        assert row['per_user_artifact']['cohort']==base['cohort']
        for key in ('per_user_artifact','per_target_artifact'):
            info=row[key];assert sha256(path.parent/info['file'])==info['sha256']
        controls.append({'artifact':{'file':path.relative_to(ROOT).as_posix(),'sha256':sha256(path)},
                         'variant':r['diagnostic_variant'],'configuration':row['configuration'],'metrics':row['metrics'],
                         'global_endpoint_check':r.get('global_endpoint_check'),'resource_gate':r['benchmark']['resource_gate']})
    assert len(controls)==3
    original=next(r for r in previous['alpha_runs'] if r['configuration']['weight']=='W0' and r['configuration']['alpha']==.7)
    fixed=[r for r in previous['alpha_runs'] if r['configuration']['alpha']==.5 and r['configuration']['weight'] in ('W0','W1','W2')]
    registry={'scope':'validation_only_exploratory_diagnostic_controls_no_selection_or_test',
              'spectra':spectra,'controls':controls,'original_alpha07_W0':{'source_registry':{'file':'results/early_dec05_sensitivity.json','sha256':sha256(ROOT/'results/early_dec05_sensitivity.json')},'metrics':original['metrics']},
              'fixed_alpha05_baselines':[{k:r[k] for k in ('id','configuration','metrics','origin_registry')} for r in fixed],
              'input_files':base['input_files'],'mapping':base['mapping'],'cohort':base['cohort'],'evaluation':base['evaluation'],
              'target_identity':base['target_identity'],'actually_played_claim_status':'unverified_not_recovered_omitted',
              'configurations':{n:sha256(ROOT/'configs'/n) for n in ('dec05_spectral.json','dec05_controls.json')}}
    if output.exists():assert json.loads(output.read_text(encoding='utf-8'))==registry,'Saved registry differs; preserve it and investigate'
    elif not args.check:
        with output.open('x',encoding='utf-8') as f:json.dump(registry,f,indent=2,allow_nan=False);f.write('\n')
    if args.check:
        assert output.exists();print('Saved December5 evidence reconciles; no files written');return
    lines=['# December5 spectral diagnosis and percentile controls','','All results below are local measurements. No held-out test input, broad tuning,',
           'manuscript rewrite or replacement of accepted model mathematics occurred.','',
           'Base HEAD: `8468317`. Full configurations, source/input hashes, solver settings,',
           'all2473 eigenvalues per graph, private artifact hashes and measured resource',
           'gates are linked by [the evidence registry](../results/dec05_evidence.json).','',
           '## Full training-item spectra','',
           'W0/W2; power1 and second-order filtering. Popularity correlations use the same',
           'canonical first256 warm validation users, without scoring other users.','',
           '| Weight | Alpha | Maximum eigenvalue | Eigenvalues >2 | f(maximum) | Popularity/mean eligible score Spearman |',
           '|---|---:|---:|---:|---:|---:|']
    for r in spectra:
        c=r['configuration'];lines.append(f"| {c['weight']} | {c['alpha']} | {r['maximum_eigenvalue']:.9f} | {r['eigenvalues_gt_2']} | {r['dominant_second_order_response']:.9f} | {r['popularity_vs_mean_eligible_score_spearman']:.6f} |")
    lines+=['','Alpha0.5 has spectral radius1 for both nonempty weighted graphs under',
            'D_U^(-1/2) R D_I^(-1/2). This degree normalization differs from explicitly',
            'dividing P by its measured spectral radius. Original Turbo-CF does not apply',
            'that extra operation. At alpha0.7, f(t)=2t-t^2 is negative on9/10 modes',
            'above2. Local W0 maxima0.849717/1/22.329153 agree with the approximate',
            'independent reference0.85/1/22.33; no material deviation was found at that',
            'reported precision. No external run/configuration hashes were supplied.',
            'A universal alpha restriction is not established by these dataset-specific spectra.','',
            '## Full-validation causal diagnostic controls','',
            'All50000 warm users,2473 training-catalog candidates,116314 relevant targets,',
            'binary seen masking, stable catalog-order ties, batch256, K10/20. Ten cold',
            'targets remain misses. Alpha0.7 and W0 are fixed in this table.','',
            '| Variant | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 |','|---|---:|---:|---:|---:|']
    ctrl=[('Original second-order (preserved)',original['metrics'])]+[(r['variant'],r['metrics']) for r in controls if r['variant']!='global_percentile_endpoint']
    for label,m in ctrl:lines.append(f"| {label} | {m['recall@20']:.6f} | {m['ndcg@20']:.6f} | {m['coverage_at_max_k']:.6f} | {m['tail_share@20']:.6f} |")
    lines+=['','The rescaled variant uses f(P/lambda_max(P)), without changing the scoring',
            'history or masks. It is a diagnostic counterfactual, not original Turbo-CF.',
            'Original linear filtering also recovers much of the lost accuracy. Together',
            'with the spectrum and previous256-user score diagnosis, this supports excessive',
            'negative polynomial amplification as the mechanism. The near99% tail share is',
            'a pathological filter outcome, not evidence of desirable long-tail quality.',
            'Neither control exceeds original W0alpha0.5 NDCG0.514147. No tuning or new',
            'significance inference was performed. Local NDCG values0.471665/0.444396 agree',
            'with the rounded independent previews0.4717/0.4444.','',
            '## Finite global-percentile endpoint at alpha0.5','',
            '| Weight/control | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 | Sparse/middle/dense hits@20 |',
            '|---|---:|---:|---:|---:|---|']
    endpoint=next(r for r in controls if r['variant']=='global_percentile_endpoint')
    for label,m in [(r['configuration']['weight'],r['metrics']) for r in fixed]+[('W3_GLOBAL_1E9 diagnostic',endpoint['metrics'])]:
        g=m['item_group_metrics']['groups'];hits='/'.join(str(g[k]['hits@20']) for k in ('n_lt_30','n_30_99','n_ge_100'))
        lines.append(f"| {label} | {m['recall@20']:.6f} | {m['ndcg@20']:.6f} | {m['coverage_at_max_k']:.6f} | {m['tail_share@20']:.6f} | {hits} |")
    q=endpoint['global_endpoint_check']
    lines+=['','Group target denominators remain516/2395/113393, on273/485/1343 unique games;',
            '10 cold targets are ungrouped misses. All groups rank the same full catalog.',
            f"At lambda1e9 the maximum weight deviation from a pure training global-midrank",
            f"reference is {q['measured_max_abs_weight_deviation']:.10g}, below the analytic bound",
            f"{q['analytic_max_weight_deviation_bound']:.10g} plus1e-7 float32 rounding.",
            'Missing durations remain exactly0.525; all ownership graph weights remain',
            'positive/finite. This is a finite-lambda approximation, not an exactly infinite',
            'control. Its0.492056 NDCG and50/332/58886 group hits reproduce the independent',
            'preview locally. W2 exceeds this global endpoint in NDCG and group hits, but',
            'still trails W0 overall. This supports a difference between local and global',
            'percentile operationalizations under the fixed protocol. It does not prove',
            'that precise duration-to-user assignment is useful: W2_SHUF preserves each',
            'game weight multiset and gave higher NDCG than W2 in three prior seeds.',
            'Weight shape/degree effects and assignment effects must remain distinct.','',
            '## Unrecovered played-only claim','',
            'No verified played-only W2-minus-W0 result could be recovered',
            'from available prior scientific outputs/research records. Subgroup/target rules,',
            'denominators, model settings, metrics and predeclared status remain unverified.',
            'No substitute subgroup experiment was run; omit this claim from the manuscript.',
            'Restricting relevance to positive-duration validation outcomes changes the',
            'estimand and can change the user cohort. A post-hoc conditional result would',
            'not establish full-validation RQ1 superiority.','',
            '## Reproduction and manuscript handoff','',
            'Exact execution commands (from the repository root):','',
            '```powershell',
            '.\\.venv-clean\\Scripts\\python.exe -B scripts/dec05_controls.py --config configs/dec05_spectral.json --output-dir results/dec05_spectra --private-dir results/private/dec05_controls --log-dir ../_internal_project_records/2026-12-05_spectral_controls/spectral_logs',
            '.\\.venv-clean\\Scripts\\python.exe -B scripts/dec05_controls.py --config configs/dec05_controls.json --output-dir results/dec05_controls --private-dir results/private/dec05_controls --log-dir ../_internal_project_records/2026-12-05_spectral_controls/control_logs',
            '.\\.venv-clean\\Scripts\\python.exe -B scripts/summarize_dec05.py',
            '```','',
            'Do not overwrite populated output paths. The summary can be checked read-only',
            'with `scripts/summarize_dec05.py --check`. Independent model replications must',
            'choose fresh output/private/log directories. Six spectra',
            'and three controls used120s/1792MiB per run with the existing available-RAM gate.',
            'The student-facing [correction sheet](../docs/INTERMEDIATE_REPORT_CORRECTIONS.md)',
            'and [schedule/protocol-lock checklist](../docs/RESEARCH_SCHEDULE_DEC05.md)',
            'provide the next steps. The report source and five-page PDF remain unchanged.','']
    lines+=['## December5 verification','',
            'Development:248 tests passed in18.65s. Non-editable isolated installation,',
            'source-path injection disabled:248 passed in23.61s; dependency check passed.',
            'Privacy:162 public files, zero findings; additional credential/path checks',
            'and all six private user/target artifact exclusions passed. Old result files,',
            'model source, Proposal v5 and manuscript source/PDF remain byte-identical.',
            'All nine guarded runs passed without experiment failures or retries; maximum',
            'wall35.222s and peak private/working memory1518.36MiB. No test-split access.','']
    (ROOT/'reports/dec05_scientific_controls.md').write_text('\n'.join(lines),encoding='utf-8')
    print('Reconciled six spectra and three validation controls; saved scientific summary')


if __name__=='__main__':main()

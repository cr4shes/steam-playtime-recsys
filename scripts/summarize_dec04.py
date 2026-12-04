"""Regenerate a factual intermediate-report evidence sheet from aggregate JSON only."""
from pathlib import Path
import json


def number(value, digits=6):
    return 'undefined' if value is None else f'{value:.{digits}f}'


def probability(value):
    return 'underflow' if value==0 else f'{value:.3g}'


def build(root):
    primary=json.loads((root/'results/day3_primary_comparison_1792mib.json').read_text())
    rq1=json.loads((root/'results/dec04_rq1_paired.json').read_text())
    study=json.loads((root/'results/dec04_validation.json').read_text())
    analysis=json.loads((root/'results/dec04_analysis.json').read_text())
    if any(r.get('status')!='complete' for r in (primary,rq1,study,analysis)):
        raise ValueError('Only completed records may populate the fact sheet')
    rows=study['runs'];core={r['configuration']['weight']:r for r in rows if r['configuration']['weight'] in ('W0','W1','W2','W3')}
    lines=['# Intermediate-report research fact sheet', '',
           'Project: Game-Relative Playtime Weighting for Steam Game Recommendation.',
           'Intermediate-report deadline: December 11, 2026. The submitted Proposal v5',
           'is unchanged. This is evidence for the report, not the finished manuscript.', '',
           '## Evidence and dataset', '',
           'Primary evidence: [controlled filter comparison](rq1_preliminary.md),',
           '[saved-core paired analysis](../results/dec04_rq1_paired.json),',
           '[matched experiments](../results/dec04_validation.json), and',
           '[RQ2/sensitivity analysis](../results/dec04_analysis.json).', '',
           '| Split | Users | Training-catalog items | Interactions |', '|---|---:|---:|---:|',
           '| Usable train | 149,377 | 2,473 | 3,608,947 |',
           '| Validation | 50,000 | Same 2,473 candidates | 116,314 |', '',
           'The released cut-off training files are joined using complete aligned user',
           'lines. Training has 1,314,514 missing durations and 59,483 zero-minute edges.',
           'Train/validation checks report zero duplicate pairs, pair overlap, negative',
           'durations, nonfinite observed durations or blank identifiers. There are no',
           'cold validation users; ten relevant targets on nine cold items remain misses.',
           'Source-file names, exact byte sizes and SHA-256 hashes are saved in every',
           'experiment registry. Only training and validation were opened.', '',
           '## Models, weights and protocol', '',
           'Turbo-CF constructs a degree-normalized item graph and applies polynomial',
           'filters [1]. This project uses the verified CPU implementation with float64',
           'graph arithmetic, sparse histories, batch scoring and an independent binary',
           'ownership mask. It does not claim to reproduce the paper’s benchmark times.',
           'Equations, pinned reference code and intentional differences are in the',
           '[protocol](../docs/EXPERIMENT_PROTOCOL.md). MostPopular/ItemKNN are historical',
           'diagnostic baselines; iALS was not started in this task.', '',
           '| Weight | Definition and role |', '|---|---|',
           '| W0 | Binary ownership, primary baseline. |',
           '| W1 | Original log(1+t/60), primary baseline; missing duration uses observed global training median. |',
           '| W2 | Per-game observed-duration midrank percentile, epsilon=0.05; missing duration is neutral 0.525. |',
           '| W3 | Local/global percentile shrinkage, lambda=15 and epsilon=0.05; missing duration is neutral. |',
           '| W1_EPS | Separate max(W1,0.05) sensitivity. This also changes short positive durations below about 3.076 minutes. |',
           '| W2_SHUF | Negative control: within each game permute observed-edge W2 weights, including observed zeros; missing weights stay fixed. |', '',
           'All matched runs fix alpha=0.5, power=1, second-order filter 2P−P², batch=256',
           'and K={10,20}. Ranking uses the full training catalog, masks all binary seen',
           'items, and breaks ties by training-catalog order. Every arm uses identical',
           'input/mapping/cohort/target hashes. All preprocessing is training-derived.', '',
           'Recall/NDCG are macro averages over the same 50,000 warm validation users.',
           'Relevance is binary held-out interaction ownership. W1 has 3,549,464 nonzero',
           'graph edges, 38 zero-weight users and nine zero-weight items; mappings and',
           'masking still retain all ownership. W0/W2/W3 retain all 3,608,947 edges.', '',
           '## Overall validation metrics', '',
           '| Arm | Recall@20 | NDCG@20 | Coverage@20 | Tail Share@20 | Wall seconds |',
           '|---|---:|---:|---:|---:|---:|']
    for row in rows:
        cfg=row['configuration'];m=row['metrics'];label=cfg['weight']
        if label=='W2_SHUF':label+=f" seed {cfg['permutation_seed']}"
        lines.append(f"| {label} | {m['recall@20']:.6f} | {m['ndcg@20']:.6f} | {m['coverage_at_max_k']:.6f} | {m['tail_share@20']:.6f} | {row['bounded_run']['resource_gate']['parent_wall_seconds']:.3f} |")
    lines+=['', 'The original four arms exactly reproduce all saved per-user Recall/NDCG',
            'values, not only their aggregate means. Each run uses the same 120-second /',
            '1792 MiB guard. Runtime is one local observation per configuration.', '',
            '## Exploratory paired RQ1 comparisons', '',
            'All inference is exploratory: second-order was selected using this same',
            'validation set. Selection can bias performance evaluation [4]; these results',
            'do not establish confirmatory significance or unseen-test performance.', '',
            'Differences are A−B. Bootstrap: 10,000 paired user resamples, PCG64 seed',
            '20261204, batch=16, percentile 95% intervals, linear quantiles. The same users',
            'are drawn jointly within each pair. Models/preprocessing/filter selection',
            'are held fixed, not repeated inside the bootstrap [2]. Intervals are pointwise.', '',
            'Wilcoxon: two-sided asymptotic signed-rank test, zero_method=wilcox (zeros',
            'excluded), no continuity correction, average tied ranks. Differences are',
            'rounded to 12 decimals only for ranks; raw means, sign counts and bootstrap',
            'values are unrounded. Ties/zeros affect the null distribution [3]. Its',
            'symmetry/shift hypothesis is distinct from a mean-difference hypothesis.',
            'Holm correction covers all six pairs × two metrics. A printed underflow is',
            'not an exact p=0: finite log10(p) and z statistics are retained in JSON.', '',
            'Effects: paired Cohen dz = mean(delta)/sample SD(delta), ddof=1;',
            'signed rank-biserial = (W+−W−)/(W++W−), excluding rounded zeros.', '',
            '| A−B | Metric | Mean difference | Bootstrap 95% CI | Improved / worsened / tied | dz | Rank-biserial | Wilcoxon p | Holm p |',
            '|---|---|---:|---|---|---:|---:|---:|---:|']
    for row in rq1['rq1_pairs']:
        ci=row['mean_ci'];w=row['wilcoxon']
        lines.append(f"| {row['a']}−{row['b']} | {row['metric']} | {row['mean_difference']:.6f} | [{ci['ci_low']:.6f}, {ci['ci_high']:.6f}] | {row['improved']:,} / {row['worsened']:,} / {row['tied']:,} | {number(row['cohen_dz'],4)} | {row['rank_biserial']:.4f} | {probability(w['p'])} | {probability(w['holm_p_family_12'])} |")
    lines+=['', 'W2/W3 have lower mean NDCG than W0 here, despite slightly more users with',
            'positive than negative changes; change magnitudes also matter. Their mean',
            'Recall intervals versus W0 cross zero. W3−W2 NDCG is about −0.000162, with',
            '48,954 users tied. Its small magnitude must be distinguished from a small',
            'signed-rank p-value. Recall’s bootstrap interval can cross zero while a',
            'signed-rank test reports a small p-value because the estimands differ.', '',
            '## RQ2: observed-duration sparsity', '',
            'Group n counts observed training durations, including zero and excluding',
            'missing. Groups partition the training catalog; candidates are never restricted',
            'to a group. Relevant targets are interactions, not unique items.', '',
            '| Group | Catalog items | Relevant target interactions | Unique relevant items | Users with targets |',
            '|---|---:|---:|---:|---:|']
    for group in ('n_lt_30','n_30_99','n_ge_100'):
        pair=next(x for x in analysis['rq2_pairs'] if x['group']==group)
        gm=core['W0']['metrics']['item_group_metrics']['groups'][group]
        lines.append(f"| {group} | {gm['catalog_items']} | {pair['relevant_interactions']} | {pair['relevant_unique_items']} | {pair['users_with_targets']} |")
    lines+=['', '| Group | Arm | Hits@20 | Relevant-item Recall@20 | Group coverage@20 |', '|---|---|---:|---:|---:|']
    for group in ('n_lt_30','n_30_99','n_ge_100'):
        for weight in ('W0','W2','W3'):
            m=core[weight]['metrics']['item_group_metrics']['groups'][group]
            lines.append(f"| {group} | {weight} | {m['hits@20']} | {number(m['recall@20'])} | {number(m['coverage_at_max_k'])} |")
    lines+=['', 'Paired micro-recall differences resample entire user clusters, including',
            'zero-target users among all 50,000 users. All targets of a drawn user stay',
            'together. Each replicate divides the paired hit-total difference by the',
            'shared resampled target denominator. Targets are not treated as independent.',
            'Bootstrap settings match RQ1; zero-denominator replicates are excluded and',
            'counted (JSON). These are exploratory pointwise intervals, not simultaneous',
            'group confidence bands. Ten cold targets are ungrouped misses. The lowest',
            'band contains only 516 targets; observed-duration counts also reflect',
            'missingness, so these bands are not equivalent to popularity terciles.', '',
            '| Group | A−B | Delta micro Recall@20 | User-clustered 95% CI | Target improved / worsened / tied |',
            '|---|---|---:|---|---|']
    for row in analysis['rq2_pairs']:
        ci=row['micro_recall_difference']
        lines.append(f"| {row['group']} | {row['a']}−{row['b']} | {number(ci['estimate'])} | [{number(ci['ci_low'])}, {number(ci['ci_high'])}] | {row['targets_improved']} / {row['targets_worsened']} / {row['targets_tied']} |")
    lines+=['', '## W2_SHUF negative control and W1_EPS sensitivity', '',
            '| Seed | Eligible observed edges | Actually changed edges | Changed games | Multisets preserved |',
            '|---|---:|---:|---:|---|']
    for row in analysis['permutation_seeds']:
        d=row['permutation_control']
        lines.append(f"| {d['seed']} | {d['eligible_edges']} | {d['changed_edges']} | {d['changed_items']} | {d['per_item_multisets_preserved']} |")
    lines+=['', 'The shuffle uses first-occurrence game order and original within-game row',
            'order with NumPy PCG64. Identical/single eligible weights can remain unchanged.',
            'Every per-game observed multiset is verified; 1,314,514 missing-duration weights',
            'stay fixed. Binary ownership edges, catalog, splits, users and masks remain',
            'unchanged. Before/after weight-byte hashes and seed diagnostics are saved.',
            'This is a negative control, not a proposed recommendation method or a formal',
            'permutation test. Three seeds cannot establish that playtime is useless or',
            'harmful. No independent-preview metric was used as a local measurement.', '',
            '| Separate sensitivity | Mean delta versus original W1 | Paired user 95% CI |',
            '|---|---:|---|']
    for row in analysis['w1_eps_sensitivity']:
        ci=row['mean_ci']
        lines.append(f"| W1_EPS {row['metric']} | {row['mean_difference']:.6f} | [{ci['ci_low']:.6f}, {ci['ci_high']:.6f}] |")
    lines+=['', 'Original W1 is retained. The floor affects zero durations and positive',
            'durations below the floor; it is not an ownership-only repair.', '',
            '## Coverage, tail share and relevant-item recall are distinct', '',
            'Coverage@20 = unique recommended catalog items / 2,473. Tail Share@20 =',
            'recommendation slots occupied by tail items / all actual unmasked top-20',
            'recommendation slots. Tail means the least-popular ceil(2473/3)=825 items',
            'by binary training ownership count, with catalog order breaking boundary ties.',
            'The proposal specifies share from tail games without a cutoff; this tercile',
            'operationalization was explicitly approved. It is distinct from duration-count',
            'groups. Group recall = relevant targets hit / relevant target interactions',
            'in that group. Increased coverage alone proves neither better tail recovery',
            'nor greater satisfaction.', '',
            '## Artifact integrity, limitations and remaining questions', '',
            'Per-user and per-target artifacts are Git-ignored under results/private/dec04.',
            'Public records contain hashes/references; indices are internal, without raw',
            'Steam user IDs or raw-ID lookup tables. A merged private RQ2 file stores the',
            'same evaluation-user index, target-item index, group and W0/W2/W3 hits.',
            'Its target identity and each arm’s exact denominators/hits are checked.', '',
            'Software verification: 189 tests pass in the editable environment (16.30 s)',
            'and the non-editable installed package with source-path injection disabled',
            '(22.31 s). Dependency checks and Git-visible identifier/path/credential scans',
            'pass. All 57 protected historical artifacts, HEAD and index remain unchanged.',
            'No required input/artifact is missing. Expected missing durations retain',
            'the declared policy; no zero-duration or cold target was silently dropped.', '',
            'Inferences condition on one split, fixed models and training-derived statistics;',
            'user-cluster resampling assumes users independent conditional on this catalog.',
            'It does not model shared-item dependence, training uncertainty or filter selection.',
            'The task recovers held-out ownership, not satisfaction or future playtime.',
            'Open questions: do effects persist after a locked final protocol; does shrinkage',
            'help sparse groups at other predeclared settings; what mechanism explains the',
            'permutation control; how does missing-duration policy affect conclusions?',
            'No alpha sweep, iALS or real test evaluation was performed.', '',
            '## Methodological sources', '',
            '1. Park, Shin and Shin (SIGIR 2024), [Turbo-CF](https://arxiv.org/abs/2404.14243).',
            '2. Efron (1979), [Bootstrap Methods: Another Look at the Jackknife](https://doi.org/10.1214/aos/1176344552).',
            '3. [SciPy Wilcoxon documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.wilcoxon.html), including zero handling and tied differences.',
            '4. Cawley and Talbot (2010), [On Over-fitting in Model Selection and Subsequent Selection Bias in Performance Evaluation](https://jmlr.org/papers/v11/cawley10a.html).',
            '5. [Submitted scientific specification](../docs/proposal_v5_submitted.pdf) and [data contract](../docs/DATA_CONTRACT.md).', '']
    return '\n'.join(lines)


if __name__=='__main__':
    root=Path(__file__).resolve().parents[1]
    target=root/'reports/dec04_fact_sheet.md'
    target.write_text(build(root),encoding='utf-8')
    print(f'Saved {target.name} using aggregate JSON only')

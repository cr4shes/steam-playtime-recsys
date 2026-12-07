"""Generate report_numbers.md and three figures from public aggregate JSON only."""
import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault('MPLCONFIGDIR', str(ROOT/'outputs/matplotlib-cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter

from gamerel import report_evidence
from gamerel.report_evidence import Ref, build_index, require

COLORS = {'W0': '#343a40', 'W1': '#c46b13', 'W2': '#2369a1', 'W3': '#227c64', 'GLOBAL': '#8053a0'}
NAMES = ('report_primary_weighting', 'report_target_dependence', 'report_disjoint_targets')


def fmt(value):
    return f'{value:,}' if type(value) is int else f'{value:.12g}'


def cite(ref, aliases=None):
    if aliases is not None:
        code = aliases[ref.file]
        return f'[{code}](#{code.lower()})::{ref.field}'
    return f'[{ref.file}](../{ref.file})::{ref.field}'


def compact(value):
    if not isinstance(value, dict):
        return json.dumps(value, ensure_ascii=True)
    keys = ('model', 'method', 'weight', 'filter_order', 'alpha', 'power', 'c_minutes', 'lambda', 'epsilon',
            'w1_floor', 'permutation_seed', 'seed', 'n_neighbors', 'shrink', 'weight_scale', 'w1_calibration_factor',
            'diagnostic_variant', 'n_resamples', 'batch_size', 'confidence_level', 'zero_method', 'alternative', 'correction',
            'difference_round_decimals', 'quantile_method', 'resampling_unit', 'rng')
    selected = {k: value[k] for k in keys if k in value and k not in value.get('unused_parameters', [])}
    return json.dumps(selected or value, ensure_ascii=True, separators=(', ', ':'))


def settings(entry, aliases=None):
    """Quote effective model and inference settings, retaining exact field refs."""
    b = entry.book
    refs = [entry.settings_reference]
    doc = b.load(entry.reference.file)
    if isinstance(doc.get('configuration'), dict) and 'model' in doc['configuration']:
        refs.append(Ref(entry.reference.file, ('configuration', 'model')))
    if 'arm' in doc:
        refs.append(Ref(entry.reference.file, ('arm',)))
    elif isinstance(doc.get('configuration'), dict) and 'arms' in doc['configuration']:
        for i, arm in enumerate(doc['configuration']['arms']):
            if arm['id'] in entry.arm.split('-'):
                refs.append(Ref(entry.reference.file, ('configuration', 'arms', i)))
    registry = 'research_registry' if 'research_registry' in doc else 'primary_registry'
    if registry in doc:
        name = doc[registry]['file']
        root = Ref(name if name.startswith('results/') else 'results/' + name)
        for i, row in enumerate(b.get(root.at('runs'))):
            cfg = row['configuration']
            if cfg['filter_order'] == 2 and cfg['weight'] in entry.arm.split('-'):
                refs.append(root.at('runs', i, 'configuration'))
    if entry.reference.keys and entry.reference.keys[0] == 'lambda_runs':
        refs.append(Ref(entry.reference.file, entry.reference.keys[:2] + ('sensitivity_lambda',)))
    return '; '.join(compact(b.get(r)) + ' (' + cite(r, aliases) + ')' for r in dict.fromkeys(refs))


def captions(index):
    own, engaged = index.figure2
    fixed = index.book.get(index.figure1[0].settings_reference)
    endpoint = index.book.get(index.figure1[-1].settings_reference)
    inapplicable = index.book.number(Ref('results/dec06_analysis.json', ('inapplicable_targets', 'targets')))
    method = (f'Turbo-CF, second-order filter, alpha={fixed["alpha"]:g}, '
              f'power={fixed["power"]:g}; identical full-catalog ranking and binary seen-item masking. ')
    f1 = ('Fixed-parameter Turbo-CF weighting comparison on validation: (A) macro NDCG@20 and '
          '(B) catalog Coverage@20. W0-W3 are proposal schemes; GLOBAL is the separate finite '
          f'lambda={endpoint["lambda"]:g} global-percentile endpoint control. All arms use second-order filtering, '
          f'alpha={fixed["alpha"]:g}, power={fixed["power"]:g}, the same {own.users:,} warm users, {own.targets:,} ownership targets, '
          'full training catalog, binary seen-item masking and stable catalog-order ties. '
          'These descriptive point estimates have no error bars or statistical-superiority claim.')
    f2 = (method + f'W2-W0 absolute NDCG@20 differences for full ownership ({own.users:,} users; '
          f'{own.targets:,} targets) and median-engaged relevance ({engaged.users:,} eligible users; '
          f'{engaged.targets:,} targets). Bars are existing pointwise 95% paired user-bootstrap '
          'intervals, not simultaneous intervals. Both target definitions and cohorts differ; '
          'the median cohort is defined by validation outcomes. The reversal cannot be '
          'attributed to target definition alone. Validation-only, post-hoc exploratory evidence.')
    f3 = (method + f'Same-user disjoint-target comparison: W2-W0 absolute NDCG@20 differences on all '
          f'{index.figure3[0].users:,} original median-eligible validation users. Empty subgroup '
          'truth receives zero scores in both arms; these are not nonempty-user means. '
          'Targets are positive observed duration at least the training item median, observed '
          'below-median or zero duration, and missing duration. Bars are existing pointwise 95% '
          'paired user-bootstrap intervals. Missing is not zero; the cohort remains '
          f'outcome-defined. {inapplicable:,} positive cold-item target without a training threshold is '
          'reported separately. All evidence is validation-only and exploratory.')
    return f1, f2, f3


def render_numbers(index):
    b = index.book
    aliases = {name: f'S{i:03d}' for i, name in enumerate(sorted(b.documents), 1)}
    lines = ['# Verified report-number evidence index', '',
             '**Generated from saved aggregate JSON. Do not edit numerical cells manually.**',
             'This index and all three figures share the same in-memory field references.',
             'It is a report-support artifact; it neither changes results nor rewrites the manuscript.', '',
             'All evaluation evidence is validation-only and exploratory. Engaged outcomes were',
             'specified post-hoc; eligibility defines an outcome-conditioned cohort, not an',
             'independent user type. Missing duration is unknown, never observed zero. No',
             'held-out evaluation result is included. Training facts are separately labelled.', '',
             '## Reading conventions and definitions', '',
             '- Recall@20 = per-user target hits / target count; NDCG@20 uses binary relevance,',
             '  discounts 1/log2(rank+1), and ideal DCG for min(20,target count).',
             '- Coverage@20 = unique recommended items / full training catalog; group coverage',
             '  instead divides by the training catalog size of that group. Tail Share@20',
             '  counts recommendation slots in the least-popular training-ownership tercile.',
             '- Accuracy is macro per stated user cohort; group recall is micro per relevant',
             '  interaction. Candidates always remain the full training catalog.',
             '- Values are fractions unless a count, minutes, rank or p-value is named.',
             '  Differences are absolute metric units, never implicit relative percentages.',
             '- Saved intervals below are pointwise 95% bootstrap intervals. They are not',
             '  simultaneous coverage or independent confirmation after validation selection.',
             '  Models/preprocessing remain fixed; shared-item, training and shuffle-seed',
             '  uncertainty are not estimated by these user-bootstrap intervals.',
             '  Saved Wilcoxon/Holm values retain their original exploratory family/settings.',
             '- Nonempty-user and all-user zero-filled means are separate entries. Original',
             '  ownership users all have truth; the empty-zero rule does not drop users.',
             '- The training-playtime proxy pools log1p(training item median minutes) over',
             '  defined recommendation slots and applies expm1 to that mean. It is not',
             '  intrinsic completion time or a causal explanation of H60 performance.',
             '- The value column prints twelve significant digits; the cited JSON fields',
             '  retain full saved precision. A derived quantity is explicitly named/formulated.',
             '- Model/filter/alpha/power, weight parameters and inference settings are quoted',
             '  from the cited configuration objects. Unused parameters are omitted.',
             '  Saved defaults can still be inactive for a particular weight (for example',
             '  lambda is not used by W0/W1/W2). The cited full configuration is authoritative.',
             '- Cohort target count means held-out relevant interactions, except explicitly',
             '  labelled training, diagnostic or recommendation-slot denominators.', '',
             '**Aggregate reporting gap:** ownership target totals by observability stratum',
             'were not saved. Those optional rows explicitly say NOT SAVED; none is used in',
             'the three figures. They must not be assigned the full-population target count.',
             'The index covers empirical evidence and configured settings, not bibliographic',
             'dates, page counts or mathematical constants. Engineering test counts belong',
             'to their dated verification records rather than experimental JSON.', '',
             '## Completed figure exports and captions', '']
    for i, (name, caption) in enumerate(zip(NAMES, captions(index)), 1):
        lines += [f'### Figure {i}', '', caption, '',
                  f'[Vector PDF](figures/{name}.pdf) | [600-dpi PNG](figures/{name}.png)', '']
    lines += ['## Figure-critical source-to-value reconciliation', '',
              '| Figure | Entry | Value | Pointwise 95% CI | Users | Targets | Exact saved fields |',
              '|---|---|---:|---|---:|---:|---|']
    fig_entries = [(1, p) for p in index.figure1]
    fig_entries += [(1, index.by_id['primary/' + p.arm + '/coverage_at_max_k']) for p in index.figure1]
    fig_entries += [(2, p) for p in index.figure2] + [(3, p) for p in index.figure3]
    for figure, entry in fig_entries:
        ci = '[' + ', '.join(fmt(v) for v in entry.ci) + ']' if entry.ci else 'not estimated for this point mean'
        lines.append(f'| {figure} | {entry.arm}: {entry.quantity} | {fmt(entry.value)} | {ci} | {fmt(entry.users)} | {fmt(entry.targets)} | '
                     + '; '.join(cite(r) for r in (entry.reference, *entry.interval)) + ' |')
    lines += ['', '## Full report evidence ledger', '',
              'Each row inherits its explicitly linked context: model/weight, definition,',
              'cohort, averaging and configuration. Source aliases resolve to exact JSON',
              'paths and hashes below. This avoids duplicating long settings on every row.',
              'Value/interval field keys are shown per row. No new',
              'statistical inference is computed. GLOBAL and shuffles remain controls.', '']
    contexts = {}
    context_rows = []
    section = None
    for e in sorted(index.entries, key=lambda e: e.section):
        if e.section != section:
            section = e.section
            lines += ['', '### ' + section, '',
                      '| Model/weight | Quantity | Value; pointwise 95% CI if saved | Context | Exact value/interval fields |',
                      '|---|---|---:|---|---|']
        ci = ' [' + ', '.join(fmt(v) for v in e.ci) + ']' if e.ci else ''
        u = fmt(e.users) if e.users is not None else 'n/a'
        t = fmt(e.targets) if e.targets is not None else ('NOT SAVED' if 'not saved' in e.averaging else 'n/a: no relevance-target denominator')
        context = (settings(e, aliases), e.split, e.status, e.target, u, t, e.averaging, e.notes,
                   cite(e.user_reference, aliases) if e.user_reference else '',
                   cite(e.target_reference, aliases) if e.target_reference else '')
        if context not in contexts:
            code = f'C{len(contexts)+1:03d}'; contexts[context] = code; context_rows.append((code, context))
        code = contexts[context]
        provenance = '; '.join(cite(r, aliases) for r in (e.reference, *e.interval, *e.extra_references))
        lines.append(f'| {e.arm} | {e.quantity} | {fmt(e.value)}{ci} | [{code}](#{code.lower()}) | {provenance} |')
    lines += ['', '## Cohort, settings and averaging context ledger', '',
              'A missing CI column means no interval was estimated for that quantity or',
              'the quantity is a diagnostic/count; it does not mean zero uncertainty.', '',
              '| Context | Effective model/inference settings and exact refs | Split and status | Target/cohort denominators | Averaging and notes |',
              '|---|---|---|---|---|']
    for code, (setting, split, status, target, u, t, average, note, uref, tref) in context_rows:
        lines.append(f'| <a id="{code.lower()}"></a>{code} | {setting} | {split}; {status} | '
                     f'{target}; users={u} ({uref}); targets/count={t} ({tref}) | {average}. {note} |')
    lines += ['', '## Source identity ledger', '',
              'The normal command verifies each source against its committed Git JSON object.',
              'SHA256 identifies actual saved file bytes. Existing input, mapping, cohort and',
              'executed-source fingerprints are retained, not rewritten to the current code.',
              'The primary/engaged scientific modules match; historical paired ownership uses',
              'the exact Day3 executed-source fingerprint and reconciles to later point means.',
              'Public integrity references are checked without opening private files or raw data.', '',
              '| Source alias | Aggregate JSON | SHA256 | Data/configuration/execution provenance fields |',
              '|---|---|---|---|']
    for name in sorted(b.documents):
        doc = b.documents[name]
        fields = [k for k in ('input_files', 'configuration_sha256', 'requested_configuration', 'configuration', 'mapping',
                             'cohort', 'selected_cohort', 'source_sha256', 'scientific_source_sha256', 'code_revision',
                             'environment', 'evaluation', 'threshold_policy') if k in doc]
        code = aliases[name]
        lines.append(f'| <a id="{code.lower()}"></a>{code} | [{name}](../{name}) | `{b.hashes[name]}` | ' + ', '.join(Ref(name, (k,)).field for k in fields) + ' |')
    lines += ['', '## Reproduction and scope', '',
              'From the repository root:', '', '```powershell',
              '.\\.venv-clean\\Scripts\\python.exe -B scripts/build_report_evidence.py',
              '.\\.venv-clean\\Scripts\\python.exe -B scripts/build_report_evidence.py --check', '```', '',
              'The first command generates only this index and the three PDF/PNG pairs.',
              '`--check` regenerates them in memory and fails if saved bytes differ.',
              'For a copy containing only the saved public JSON, pass `--source-root` and',
              '`--output-dir` plus `--aggregate-only`. That mode omits Git availability checks,',
              'but retains all numerical, provenance and public-reference validation. It does',
              'not need raw CPGRec files, private sidecars or any model implementation.', '',
              'PDF exports embed TrueType fonts, omit variable timestamps and use the same',
              'data as the 600-dpi PNG previews. Figures are sized for IEEE double-column',
              'placement; shrinkage to a single column requires checking font legibility.', '',
              'Generator source SHA256: `' + hashlib.sha256(Path(__file__).read_bytes()).hexdigest() + '`.',
              'Extractor source SHA256: `' + hashlib.sha256(Path(report_evidence.__file__).read_bytes()).hexdigest() + '`.', '']
    return '\n'.join(lines).encode('utf-8')


def figures(index):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.titlesize': 11,
                         'axes.labelsize': 10, 'xtick.labelsize': 9, 'ytick.labelsize': 10,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.unicode_minus': False, 'pdf.fonttype': 42, 'ps.fonttype': 42})
    first, axes = plt.subplots(1, 2, figsize=(7.16, 2.85), layout='constrained')
    for ax, metric, title in zip(axes, ('ndcg@20', 'coverage_at_max_k'), ('A  NDCG@20', 'B  Coverage@20')):
        points = [index.by_id['primary/' + p.arm + '/' + metric] for p in index.figure1]
        values = [p.value for p in points]
        ax.bar([p.arm for p in points], values, color=[COLORS[p.arm] for p in points], width=.64,
               edgecolor='white', linewidth=.7, zorder=3)
        ax.set_ylim(0, .8 if metric == 'coverage_at_max_k' else .6)
        ax.set_ylabel('Catalog fraction' if metric == 'coverage_at_max_k' else 'Macro NDCG@20')
        ax.set_title(title, loc='left', weight='bold', pad=11)
        ax.grid(axis='y', color='#dddddd', linewidth=.6, zorder=0)
        for i, value in enumerate(values): ax.text(i, value + .014, f'{value:.4f}', ha='center', va='bottom', fontsize=9)
        ax.tick_params(axis='x', length=0)
    all_intervals = [bound for p in index.figure2 + index.figure3 for bound in p.ci]
    lo, hi = min(all_intervals + [0]), max(all_intervals + [0]); pad=(hi-lo)*.12
    results = [first]
    for points, labels, title in [
        (index.figure2, [f'Ownership\n{index.figure2[0].users:,} warm users',
                         f'Median-engaged\n{index.figure2[1].users:,} eligible users'], 'Different targets and outcome-defined cohorts'),
        (index.figure3, [f'Engaged\n{index.figure3[0].targets:,} targets',
                         f'Below median or zero\n{index.figure3[1].targets:,} targets',
                         f'Missing duration\n{index.figure3[2].targets:,} targets'],
         f'Same {index.figure3[0].users:,} users; empty subgroup truth = 0')]:
        fig, ax = plt.subplots(figsize=(7.16, 2.85), layout='constrained')
        ax.axvline(0, color='#777777', linewidth=.85, linestyle=(0, (3, 3)))
        for i, p in enumerate(points):
            ax.hlines(i, *p.ci, color=COLORS['W2'], linewidth=1.7)
            ax.plot(p.ci, [i, i], '|', color=COLORS['W2'], markersize=7)
            ax.plot(p.value, i, 'o', color=COLORS['W2'], markersize=5.5)
            ax.text(1.025, i, f'{p.value:+.6f}\n[{p.ci[0]:+.6f}, {p.ci[1]:+.6f}]',
                    transform=ax.get_yaxis_transform(), va='center', fontsize=9)
        ax.set_yticks(range(len(points)), labels)
        ax.set_ylim(-.6, len(points)-.4); ax.invert_yaxis()
        ax.set_xlim(lo-pad, hi+pad)
        ax.xaxis.set_major_formatter(FormatStrFormatter('%.3f'))
        ax.set_xlabel('Absolute NDCG@20 difference (W2-W0)')
        ax.set_title(title, loc='left', weight='bold', pad=13)
        ax.grid(axis='x', color='#e4e4e4', linewidth=.6); ax.set_axisbelow(True)
        ax.spines['left'].set_visible(False); ax.tick_params(axis='y', length=0)
        results.append(fig)
    artifacts = {}
    for name, fig, caption in zip(NAMES, results, captions(index)):
        for extension in ('pdf', 'png'):
            stream = BytesIO()
            metadata = ({'Title': name, 'Subject': caption, 'Creator': 'build_report_evidence.py',
                         'CreationDate': None, 'ModDate': None} if extension == 'pdf'
                        else {'Software': 'build_report_evidence.py'})
            fig.savefig(stream, format=extension, dpi=600, metadata=metadata, bbox_inches='tight', pad_inches=.06)
            artifacts['figures/' + name + '.' + extension] = stream.getvalue()
        plt.close(fig)
    return artifacts


def generate(index):
    artifacts = figures(index)
    artifacts['report_numbers.md'] = render_numbers(index)
    return artifacts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=ROOT)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'reports')
    parser.add_argument('--aggregate-only', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    index = build_index(args.source_root, committed=not args.aggregate_only)
    artifacts = generate(index)
    for name, data in artifacts.items():
        path = args.output_dir/name
        if args.check:
            require(path.is_file() and path.read_bytes() == data, 'Generated artifact differs: ' + name)
        else:
            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
    print(json.dumps({'mode': 'checked' if args.check else 'generated', 'entries': len(index.entries),
                      'public_json_sources': len(index.book.documents), 'verified_public_references': index.book.verified_references,
                      'figure_critical_values': len(index.figure1)*2+len(index.figure2)+len(index.figure3),
                      'figure_interval_endpoints': sum(len(p.ci) for p in index.figure2+index.figure3),
                      'files': len(artifacts), 'raw_or_private_data_required': False}))


if __name__ == '__main__':
    main()

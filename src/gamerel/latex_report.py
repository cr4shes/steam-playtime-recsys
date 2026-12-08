"""Generate an evidence-backed IEEEtran alternative without model or raw data access."""
import json
from pathlib import Path
import re
import zipfile

from .manuscript import resolve_numbers
from .report_evidence import require

AUTHORED_TEX = ('main.tex', 'figures.tex', 'nonempty_targets.tex', 'supplement.tex')
NUMBER = re.compile(r'\\Num\{([^{}]+)\}\{([^{}]+)\}')
# Evidence requests for student revision; no values are stored here. Keep these
# available even before the student uses them in manuscript prose.
REVISION_NUMBERS = tuple((f'primary/{arm}/coverage_at_max_k', '.4f')
                         for arm in ('W0', 'W1', 'W2', 'W3', 'GLOBAL')) + tuple(
    ('engaged-pair/median/A/3' + suffix, '+.6f') for suffix in ('', '@low', '@high'))


def tex_number(value):
    """Only display formatting changes; raw round-trippable values remain separate."""
    if 'e' in value.lower():
        mantissa, exponent = re.split('[eE]', value)
        return r'\ensuremath{' + mantissa + r'\times10^{' + str(int(exponent)) + '}}'
    return value.replace(',', '{,}')


def generate_numbers(index, sources, *, extra_requests=()):
    requested = sorted(set(NUMBER.findall('\n'.join(sources))) | set(extra_requests))
    require(bool(requested), 'No numerical evidence references in LaTeX sources')
    lines = ['% GENERATED: scripts/build_ieeetran_report.py; do not edit numerical definitions.',
             '% Authority: reports/report_numbers.md and the committed aggregate JSON it cites.',
             '% ReportRaw keeps the full round-trippable value. ReportDisplay applies explicit formatting.',
             r'\DeclareRobustCommand{\Num}[2]{%',
             r'  \ifcsname ReportDisplay:#1:#2\endcsname%',
             r'    \csname ReportDisplay:#1:#2\endcsname%',
             r'  \else\PackageError{report-numbers}{Undefined evidence #1 (#2)}{Regenerate numbers.tex}\fi}',
             r'\newcommand{\RawNum}[1]{\csname ReportRaw:#1\endcsname}', '']
    raw_written = set()
    for identity, spec in requested:
        display, rows = resolve_numbers('{{' + identity + '::' + spec + '}}', index)
        require(len(rows) == 1, 'Malformed numerical reference: ' + identity)
        row = rows[0]; entry = index.by_id[row['id']]
        lines += ['% ' + identity,
                  '% source: ' + row['file'] + '::' + row['field'],
                  '% source SHA256: ' + index.book.hashes[row['file']],
                  '% raw (round-trip): ' + repr(row['value']),
                  '% display format: ' + spec + '; display: ' + display,
                  '% split: ' + entry.split + '; target: ' + entry.target + '; averaging: ' + entry.averaging,
                  '% status: ' + entry.status,
                  '% configuration: ' + entry.settings_reference.file + '::' + entry.settings_reference.field]
        if row['derivation']:
            lines.append('% derived: ' + row['derivation'] + '; inputs: ' + json.dumps(row['extra_fields']))
        if identity not in raw_written:
            lines.append(r'\expandafter\def\csname ReportRaw:' + identity + r'\endcsname{' + repr(row['value']) + '}')
            raw_written.add(identity)
        lines.append(r'\expandafter\def\csname ReportDisplay:' + identity + ':' + spec + r'\endcsname{' + tex_number(display) + '}')
        lines.append('')
    return ('\n'.join(lines)+'\n').encode('utf-8')


def uncomment(text):
    return '\n'.join(re.split(r'(?<!\\)%', line, maxsplit=1)[0] for line in text.splitlines())


def validate_project(directory):
    directory = Path(directory)
    sources = {name: (directory/name).read_text(encoding='utf-8') for name in AUTHORED_TEX}
    main = uncomment(sources['main.tex'])
    figures = uncomment(sources['figures.tex'])
    require(r'\documentclass[conference]{IEEEtran}' in main, 'Use the unmodified conference class')
    require(re.findall(r'\\section\{([^{}]+)\}', main) ==
            ['Introduction', 'Related Work', 'Proposed Work', 'Experimental Results', 'Conclusion'],
            'Required section hierarchy changed')
    require(r'\begin{abstract}' in main and r'\bibliographystyle{IEEEtran}' in main, 'Missing abstract/IEEE bibliography')
    require(re.findall(r'ACADEMIC REVISION PENDING: (\w+)', sources['main.tex']) ==
            ['Abstract', 'Introduction', 'Conclusion'], 'Academic revision notes must remain in source comments')
    all_text = '\n'.join(uncomment(v) for v in sources.values())
    require(not re.search(r'\\(?:usepackage(?:\[[^]]*\])?\{(?:geometry|fullpage)|linespread|enlargethispage)|\\(?:textwidth|textheight|baselinestretch)\s*=', all_text),
            'Do not override IEEEtran geometry to force page count')
    require(not re.search(r'awaiting student|Student-review|pending student|Draft provenance', all_text, re.I),
            'Operational review language must not enter submission prose')
    require('post-hoc' in main and 'outcome-defined' in main and 'pointwise' in main, 'Missing interpretation limits')
    require(r'\mathrm{W2}>\mathrm{GLOBAL}>\mathrm{W1}' in main and 'W0 remains highest' in main,
            'Required fixed-ownership ordering is absent')
    require('Computer Engineering' in main and r'Atat\"urk University' in main, 'Author affiliation differs')
    bibliography = (directory/'references.bib').read_text(encoding='utf-8')
    keys = re.findall(r'@\w+\s*\{\s*([^,\s]+)', bibliography)
    require(len(keys) == len(set(keys)) == 8, 'Bibliography keys must be unique')
    citations = {k.strip() for group in re.findall(r'\\cite\{([^{}]+)\}', main) for k in group.split(',')}
    require(citations == set(keys), 'Undefined, missing or uncited bibliography entries')
    require(figures.count(r'\begin{figure*}') == 3, 'Use exactly three full-width primary figures')
    for command, stem in [('PrimaryWeightingFigure', 'report_primary_weighting'),
                          ('TargetDependenceFigure', 'report_target_dependence'),
                          ('SameUserTargetsFigure', 'report_disjoint_targets')]:
        require(main.count('\\'+command) == 1 and stem+'.pdf' in figures, 'Missing/duplicate primary figure: '+command)
        require((directory.parent/'reports/figures'/(stem+'.pdf')).is_file(), 'Missing original vector figure')
    require('nonempty_user_metrics' not in figures, 'Do not replace fixed-cohort Figure 3')
    labels = re.findall(r'\\label\{([^{}]+)\}', all_text)
    require(len(labels) == len(set(labels)), 'Duplicate equation/figure/table label')
    used = re.findall(r'\\(?:eqref|ref)\{([^{}]+)\}', all_text)
    require(set(used) <= set(labels), 'Undefined equation/figure/table reference')
    for name, text in sources.items():
        clean = re.sub(r'\\[{}%]', '', uncomment(text))
        balance = 0
        for char in clean:
            balance += (char == '{') - (char == '}')
            require(balance >= 0, 'Unbalanced braces in '+name)
        require(balance == 0, 'Unbalanced braces in '+name)
    return {'figures': 3, 'references': 8, 'academic_revision_comments': 3,
            'numerical_occurrences': len(NUMBER.findall('\n'.join(sources.values()))),
            'compiled_pdf_verified': False}


def export_overleaf(directory, output):
    """Package only authored report source, authentic class/style and three public figures."""
    directory, output = Path(directory), Path(output)
    names = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix in {'.tex', '.bib', '.cls', '.bst', '.md', '.json'})
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in names: archive.write(path, path.name)
        for stem in ('report_primary_weighting', 'report_target_dependence', 'report_disjoint_targets'):
            path=directory.parent/'reports/figures'/(stem+'.pdf')
            archive.write(path, 'figures/'+path.name)
    return len(names)+3

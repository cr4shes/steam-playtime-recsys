"""Resolve report evidence references without datasets, models or private artifacts."""
import re

from .report_evidence import EvidenceError, require

SECTIONS = ['Abstract', 'Introduction', 'Related Work', 'Proposed Work',
            'Experimental Results', 'Conclusion', 'References']
FIGURES = ['report_primary_weighting', 'report_target_dependence', 'report_disjoint_targets']
FORMATS = {',d', 'd', '.0f', '.1f', '.2f', '.3f', '.4f', '.6f', '+.6f', '.3g', '.6g'}


def resolve_numbers(text, index):
    """Replace {{entry-id::format}} or {{entry-id@low::format}} from the index.

    low/high select existing interval bounds; users/targets select exact saved
    denominators. These are dependent source references, not a second value store.
    """
    references = []
    def replace(match):
        identity, spec = match.groups()
        prefix, _, suffix = identity.rpartition('@')
        entry_id, selector = (prefix, suffix) if suffix in ('low', 'high', 'users', 'targets') else (identity, '')
        require(entry_id in index.by_id, 'Missing report evidence: ' + entry_id)
        require(spec in FORMATS, 'Unsupported evidence format: ' + spec)
        entry = index.by_id[entry_id]
        if not selector:
            value, ref = entry.value, entry.reference
        elif selector in ('low', 'high'):
            require(len(entry.interval) == 2, 'Missing pointwise interval: ' + entry_id)
            pos = 0 if selector == 'low' else 1
            value, ref = entry.ci[pos], entry.interval[pos]
        elif selector in ('users', 'targets'):
            value = getattr(entry, selector)
            ref = entry.user_reference if selector == 'users' else entry.target_reference
            require(value is not None and ref is not None, 'Missing denominator: ' + entry_id)
        else:
            raise EvidenceError('Unsupported evidence selector: ' + selector)
        try:
            rendered = format(value, spec)
        except (TypeError, ValueError) as exc:
            raise EvidenceError('Evidence formatting failed: ' + entry_id) from exc
        references.append({'id': entry_id, 'selector': selector or 'value', 'value': value,
                           'rendered': rendered, 'file': ref.file, 'field': ref.field,
                           'derivation': entry.derivation if not selector else '',
                           'extra_fields': [{'file': r.file, 'field': r.field} for r in entry.extra_references]})
        return rendered
    resolved = re.sub(r'\{\{([^{}]+?)::([^{}]+?)\}\}', replace, text)
    # TeX legitimately closes nested groups with }}; only {{ opens our tokens.
    require('{{' not in resolved, 'Unresolved numerical evidence token')
    return resolved, references


def check_structure(text, source_dir):
    sections = re.findall(r'^## (.+)$', text, re.M)
    require(sections == SECTIONS, 'Required IEEE sections or their order differ')
    body, bibliography = text.split('## References', 1)
    definitions = [int(n) for n in re.findall(r'^(\d+)\. ', bibliography, re.M)]
    require(definitions == list(range(1, len(definitions)+1)) and len(definitions) >= 8,
            'Reference numbering is not contiguous')
    citations = set(map(int, re.findall(r'\[(\d+)\](?!\()', body)))
    require(citations == set(definitions), 'Missing, undefined or uncited references')
    figures = re.findall(r'^!\[Figure (\d+)\. ([^\]]+)\]\(([^)]+)\)$', text, re.M)
    require([n for n, _, _ in figures] == ['1', '2', '3'], 'Figure numbering must be unique and sequential')
    for (number, _, relative), stem in zip(figures, FIGURES):
        require(relative == '../reports/figures/' + stem + '.png', 'Wrong scientific figure asset')
        require((source_dir/relative).is_file(), 'Missing scientific figure asset')
        require('Fig. ' + number in body, 'Missing figure callout: ' + number)
    require(re.findall(r'^Table ([IVX]+)\.', body, re.M) == ['I', 'II', 'III', 'IV'],
            'Table captions must be sequential')
    for number in ('I', 'II', 'III', 'IV'):
        require('Table ' + number in body, 'Missing table callout')
    require('AI' in body and 'student' in body.lower(), 'Draft assistance/review provenance is absent')
    require('outcome-defined' in body and 'pointwise' in body and 'post-hoc' in body,
            'Secondary analysis/inference limitations are absent')
    require('primary' in body and 'RQ1' in body and 'RQ2' in body,
            'Original research-question hierarchy is absent')
    return {'sections': sections, 'figures': len(figures), 'references': len(definitions),
            'tables': 4, 'equation_blocks': len(re.findall(r'\\\[', text))}

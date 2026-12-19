"""Private, outcome-blind Demo A/B/C selection; no loader or scoring entry point."""
from __future__ import annotations

import copy
import hashlib
import re
from pathlib import Path

import numpy as np

from .jsonio import json_bytes, write_json


def select_demo_users(history_lengths, warm_user_mask):
    """Return PRIVATE rows selected from an independently supplied warm mask.

    Both inputs use the same stable training-row order. Lengths are a 1-D integer
    vector of binary ownership counts for ALL training users. The equally sized
    Boolean mask encodes validation membership only, never targets or outcomes.
    This function does not load data, score, write files or mutate its inputs.
    """
    lengths = np.asarray(history_lengths)
    warm = np.asarray(warm_user_mask)
    if (lengths.ndim != 1 or lengths.size == 0 or lengths.dtype.kind not in 'iu'
            or np.any(lengths < 0)):
        raise ValueError('History lengths must be a nonempty 1-D nonnegative integer vector')
    if warm.shape != lengths.shape or warm.dtype.kind != 'b':
        raise ValueError('Warm membership must be a Boolean mask aligned to training rows')
    lengths, warm = lengths.tolist(), warm.tolist()
    candidates = [row for row, member in enumerate(warm) if member]
    if len(candidates) < 3:
        raise ValueError('At least three distinct warm validation users are required')

    # Linear quantile: interpolate sorted values at position (n-1)*q.
    ordered = sorted(lengths)
    quantiles = [0.25, 0.5, 0.75]
    thresholds = []
    for q in quantiles:
        position = (len(ordered)-1)*q
        lower = int(position)
        fraction = position-lower
        upper = min(lower+1, len(ordered)-1)
        thresholds.append(float((1-fraction)*ordered[lower]+fraction*ordered[upper]))
    selected = []
    for label, threshold in zip(('A', 'B', 'C'), thresholds):
        row = min(candidates, key=lambda index: (abs(lengths[index]-threshold), index))
        selected.append({'label': label, 'training_row': row, 'history_length': lengths[row]})
        candidates.remove(row)
    return {'training_user_count': len(lengths), 'warm_user_count': sum(warm),
            'history_definition': 'binary_training_ownership_count',
            'quantiles': quantiles, 'thresholds': thresholds, 'quantile_method': 'linear',
            'tie_break': 'ascending_training_row', 'replacement': False,
            'input_sha256': {'history_lengths': hashlib.sha256(json_bytes(lengths)).hexdigest(),
                             'warm_mask': hashlib.sha256(json_bytes(warm)).hexdigest()},
            'selected': selected}


def _checked_provenance(provenance):
    required = {'input_files', 'source_sha256', 'configuration', 'mapping', 'cohort',
                'code_revision', 'environment'}
    if not isinstance(provenance, dict) or not required.issubset(provenance):
        raise ValueError('Complete source/configuration/cohort provenance is required')
    p = copy.deepcopy(provenance)
    digest = lambda value: isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value)
    if (not isinstance(p['input_files'], list) or not p['input_files']
            or any(not isinstance(entry, dict) or not isinstance(entry.get('file'), str)
                   or not entry['file'] or not digest(entry.get('sha256')) for entry in p['input_files'])):
        raise ValueError('Input file identities require filenames and exact SHA-256 digests')
    if (any(not isinstance(p[key], dict) or not p[key] for key in required-{'input_files'})
            or any(not digest(value) for value in p['source_sha256'].values())
            or not digest(p['mapping'].get('users_sha256'))
            or not digest(p['cohort'].get('sha256'))
            or not re.fullmatch('[a-f0-9]{40}', str(p['code_revision'].get('head')))):
        raise ValueError('Invalid source, mapping, cohort or code-revision identity')
    return p


def save_demo_selection(history_lengths, warm_user_mask, output, *, provenance):
    """Write an exclusive private G1 record and return its deterministic digest.

    Provenance is caller-supplied identity metadata, NOT independently verified
    input/source bytes. G3 must verify it before any real-data selection. The
    selector's normalized input hashes bind the actual supplied lengths and mask.
    selection_sha256 hashes canonical json_bytes(record WITHOUT that field);
    configuration_sha256 uses json_bytes(configuration). Neither is a file hash.
    The writer adds no timestamp or runtime path; supplied provenance is retained.
    """
    selection = select_demo_users(history_lengths, warm_user_mask)
    provenance = _checked_provenance(provenance)
    record = {'schema_version': 1, 'artifact_type': 'private_demo_user_selection',
              'selection': selection, 'provenance': provenance,
              'configuration_sha256': hashlib.sha256(json_bytes(provenance['configuration'])).hexdigest()}
    digest = hashlib.sha256(json_bytes(record)).hexdigest()
    record['selection_sha256'] = digest
    output = Path(output)
    if output.suffix.lower() != '.json':
        raise ValueError('Private selection records require a JSON filename')
    from .validation import validate_private_dir
    validate_private_dir(output.parent)
    output.parent.mkdir(parents=True, exist_ok=True)
    write_json(output, record, exclusive=True)
    return digest

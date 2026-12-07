"""Check report structure and resolve numbers through the committed evidence index."""
import argparse
import hashlib
import json
from pathlib import Path

from gamerel.manuscript import check_structure, resolve_numbers
from gamerel.report_evidence import build_index, require

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT/'outputs/report_preview')
    parser.add_argument('--check', action='store_true', help='Validate only; write no files')
    args = parser.parse_args()
    source = ROOT/'docs/intermediate_report_skeleton.md'
    text = source.read_text(encoding='utf-8')
    index = build_index(ROOT)
    structure = check_structure(text, source.parent)
    resolved, references = resolve_numbers(text, index)
    evidence = (ROOT/'reports/report_numbers.md').read_text(encoding='utf-8')
    for row in references:
        # Every numerical entry is also present in the authoritative public index.
        require(row['file'] in evidence and row['field'] in evidence,
                'Manuscript reference absent from report_numbers.md: ' + row['id'])
    summary = dict(structure, numerical_occurrences=len(references),
                   distinct_evidence_entries=len({r['id'] for r in references}),
                   validation_only=True, raw_or_private_data_required=False)
    if not args.check:
        output = args.output_dir.resolve()
        # Resolved prose/QA caches are regenerable and belong in ignored outputs.
        require(output.is_relative_to(ROOT/'outputs'), 'Resolved report must stay in ignored outputs')
        output.mkdir(parents=True, exist_ok=True)
        (output/'intermediate_report_resolved.md').write_text(resolved, encoding='utf-8')
        report = dict(summary, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                      evidence_index_sha256=hashlib.sha256((ROOT/'reports/report_numbers.md').read_bytes()).hexdigest(),
                      source_json_sha256=index.book.hashes, numerical_references=references)
        (output/'reconciliation.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summary))


if __name__ == '__main__':
    main()

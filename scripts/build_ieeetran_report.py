"""Generate traceable numbers.tex and a dataset-free Overleaf source archive."""
import argparse
import hashlib
import json
from pathlib import Path

from gamerel.latex_report import AUTHORED_TEX, NUMBER, REVISION_NUMBERS, export_overleaf, generate_numbers, validate_project
from gamerel.report_evidence import build_index, require

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--aggregate-only',action='store_true',help='Explicit source-ZIP mode: retain exact public hashes without requiring Git HEAD')
    parser.add_argument('--export-overleaf',action='store_true')
    args=parser.parse_args()
    directory=ROOT/'report'
    index=build_index(ROOT,committed=not args.aggregate_only)
    points={e.arm:e.value for e in index.figure1}
    require(points['W0']>points['W2']>points['W3']>points['GLOBAL']>points['W1'],
            'Saved fixed-ownership ordering contradicts the manuscript statement')
    status=validate_project(directory)
    sources=[(directory/n).read_text(encoding='utf-8') for n in AUTHORED_TEX]
    evidence=(ROOT/'reports/report_numbers.md').read_text(encoding='utf-8')
    usages=set(NUMBER.findall('\n'.join(sources)))
    requests=usages | set(REVISION_NUMBERS)
    generated=generate_numbers(index,sources,extra_requests=REVISION_NUMBERS)
    for identity,_ in requests:
        prefix,_,selector=identity.rpartition('@')
        entry=index.by_id[prefix if selector in ('users','targets','low','high') else identity]
        require(entry.reference.file in evidence and entry.reference.field in evidence,
                'Required numerical source is absent from report evidence index')
    target=directory/'numbers.tex'
    if args.check:require(target.is_file() and target.read_bytes()==generated,'numbers.tex differs; regenerate it')
    else:target.write_bytes(generated)
    provenance=json.loads((directory/'template_provenance.json').read_text())
    for name,info in provenance['files'].items():
        require(hashlib.sha256((directory/name).read_bytes()).hexdigest()==info['sha256'],'Modified official template file: '+name)
    if args.export_overleaf:
        archive=ROOT/'outputs/ieeetran/overleaf_source.zip'
        status['archive_files']=export_overleaf(directory,archive)
        status['archive']='outputs/ieeetran/overleaf_source.zip'
    status.update(mode='checked' if args.check else 'generated',
                  unique_numerical_references=len(usages),
                  generated_numerical_definitions=len(requests),
                  revision_support_definitions=len(REVISION_NUMBERS),
                  raw_data_or_private_sidecars_required=False)
    print(json.dumps(status))


if __name__=='__main__':main()

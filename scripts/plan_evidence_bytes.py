"""Read-only aggregate byte-migration proposal; never rewrites an evidence source."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from gamerel.jsonio import json_bytes, write_json

ROOT = Path(__file__).resolve().parents[1]


def sha(raw): return hashlib.sha256(raw).hexdigest()


def arrays(value, path='$'):
    result = {}
    if isinstance(value, list):
        result[path] = len(value)
        for n, child in enumerate(value): result.update(arrays(child, f'{path}[{n}]'))
    elif isinstance(value, dict):
        for key, child in value.items(): result.update(arrays(child, path+'.'+key))
    return result


def plan_migration(root, *, source_revision=None):
    root = Path(root).resolve()
    names = sorted(p.relative_to(root).as_posix() for p in (root/'results').rglob('*.json')
                   if 'private' not in p.parts and not any(x.endswith('_users') for x in p.parts))
    if (root/'reports/data_audit.json').is_file(): names.append('reports/data_audit.json')
    raw = {n: (root/n).read_bytes() for n in names}
    docs = {n: json.loads(v) for n,v in raw.items()}
    edges = []; immutable = []; untouched = {'dataset_or_non_json': 0, 'private_or_external': 0}
    def classify(where, source):
        text = '.'.join(map(str, where))
        if 'run_artifact' in text: return 'run_result_identity'
        if 'spectrum' in text or 'spectr' in source: return 'spectral_diagnostic_identity'
        return 'aggregate_evidence_provenance'
    def walk(value, source, where=()):
        if isinstance(value, dict):
            file, expected = value.get('file'), value.get('sha256')
            if isinstance(file, str) and isinstance(expected, str):
                if not file.endswith('.json'): untouched['dataset_or_non_json'] += 1
                else:
                    candidates = [(root/source).parent/file, root/file, root/'results'/file]
                    public = []
                    for p in candidates:
                        p = p.resolve()
                        if p.is_relative_to(root) and p.relative_to(root).as_posix() in docs and p not in public: public.append(p)
                    if public:
                        matched = [p.relative_to(root).as_posix() for p in public
                                   if sha(raw[p.relative_to(root).as_posix()]) == expected]
                        if not matched: raise ValueError('Exact public hash mismatch: '+source)
                        target = matched[0]; canonical = raw[target].replace(b'\r\n', b'\n')
                        edges.append({'source':source, 'field_keys':list(where)+['sha256'],
                                      'target':target, 'old_sha256':expected,
                                      'canonical_lf_sha256':sha(canonical),
                                      'affected':sha(canonical)!=expected, 'classification':classify(where, source)})
                    else: untouched['private_or_external'] += 1
            if isinstance(value.get('file'), str) and 'new_sha256' in value:
                immutable.append({'source':source,'field_keys':list(where)+['new_sha256'],
                                  'target':value['file'],'classification':'immutable_prior_maintenance_ledger'})
            for key, child in value.items(): walk(child, source, where+(key,))
        elif isinstance(value, list):
            for n, child in enumerate(value): walk(child, source, where+(n,))
    for name,doc in docs.items(): walk(doc, name)
    by_source = {name:[r for r in edges if r['source']==name] for name in names}
    migrated = {}; visiting = set(); proofs = {}
    def proposed(name):
        if name in migrated: return migrated[name]
        if name in visiting: raise ValueError('Cyclic public references require a separately reviewed migration design')
        visiting.add(name); value = copy.deepcopy(docs[name]); changed = False
        for edge in by_source[name]:
            child_hash = sha(proposed(edge['target']))
            location = value
            for key in edge['field_keys'][:-1]: location = location[key]
            changed |= location['sha256'] != child_hash
            location['sha256'] = child_hash
        encoded = json_bytes(value, sort_keys=False) if changed else raw[name].replace(b'\r\n', b'\n')
        after = json.loads(encoded)
        # Only explicitly classified public-reference SHA fields may differ.
        restored = copy.deepcopy(after)
        for edge in by_source[name]:
            location = restored
            for key in edge['field_keys'][:-1]: location = location[key]
            location['sha256'] = edge['old_sha256']
        if restored != docs[name] or arrays(after) != arrays(docs[name]):
            raise ValueError('Scientific payload equivalence failed: '+name)
        proofs[name] = {'proposed_dependency_aware_sha256':sha(encoded),
                        'scientific_values_equivalent':True, 'array_lengths_equivalent':True,
                        'configuration_identities_equivalent':True,
                        'scientific_payload_sha256':sha(json_bytes(docs[name])),
                        'array_lengths_sha256':sha(json_bytes(arrays(docs[name])))}
        migrated[name] = encoded; visiting.remove(name)
        return encoded
    for name in names: proposed(name)
    affected = [r for r in edges if r['affected']]
    targets = sorted({r['target'] for r in affected})
    files = []
    for name in targets:
        canonical = raw[name].replace(b'\r\n',b'\n')
        if json.loads(canonical) != docs[name]: raise ValueError('Newline-only payload changed')
        files.append({'file':name, 'old_raw_sha256':sha(raw[name]), 'canonical_lf_sha256':sha(canonical),
                      'raw_bytes':len(raw[name]), 'lf_bytes':len(canonical),
                      'newline_only_parsed_values_identical':True, **proofs[name]})
    return {'schema_version':1, 'status':'PROPOSED_NOT_APPLIED', 'execution_authorized':False,
            'source_base_revision':source_revision, 'affected_references':len(affected),
            'unique_affected_files':len(files), 'files':files, 'references':edges,
            'immutable_maintenance_references':immutable, 'untouched_hash_classes':untouched,
            'all_public_payloads_equivalent_ignoring_only_declared_reference_hashes':True,
            'proposed_dependency_aware_file_hashes':{n:sha(v) for n,v in migrated.items()},
            'recommendation':'byte_exact_compatibility_export_now; metadata_migration_requires_separate_approval',
            'metadata_migration_requirements':['preserve original byte archive and immutable maintenance ledgers',
                'approve explicit reference-field updates and new migration ledger',
                'regenerate hash-dependent evidence metadata under separate approval',
                'retain submitted report, original measurements, configuration and dataset/private hashes'],
            'no_authoritative_sources_written':True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--source-revision')
    args=parser.parse_args()
    if args.output.exists(): raise FileExistsError('Preserve existing migration proposal')
    result=plan_migration(args.source_root,source_revision=args.source_revision)
    write_json(args.output,result,exclusive=True)
    print(json.dumps({k:result[k] for k in ('status','affected_references','unique_affected_files')}))


if __name__=='__main__':main()

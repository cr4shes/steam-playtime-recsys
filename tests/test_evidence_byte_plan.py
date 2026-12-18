"""A migration proposal must not change source evidence or excuse bad hashes."""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def planner():
    path = ROOT/'scripts/plan_evidence_bytes.py'
    assert path.is_file(), 'Read-only historical byte inventory is required'
    spec = importlib.util.spec_from_file_location('byte_plan_test', path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    return module


def fixture(root):
    directory = root/'results'; directory.mkdir()
    child = directory/'child.json'
    child.write_bytes(b'{\r\n  "metric": 0.51414740689,\r\n  "values": [1,2,3],\r\n  "configuration_sha256": "fixed"\r\n}\r\n')
    parent = directory/'parent.json'
    parent.write_bytes((json.dumps({'run_artifact':{'file':child.name,'sha256':hashlib.sha256(child.read_bytes()).hexdigest()},
                                   'configuration_sha256':'fixed'}, indent=2)+'\n').replace('\n','\r\n').encode())
    return child,parent


def test_inventory_proves_payload_equivalence_without_changing_any_source(tmp_path):
    child,parent=fixture(tmp_path);before={p:p.read_bytes() for p in (child,parent)}
    plan=planner().plan_migration(tmp_path, source_revision='synthetic')
    assert plan['affected_references']==1 and plan['unique_affected_files']==1
    row=plan['files'][0]
    assert row['old_raw_sha256']!=row['canonical_lf_sha256']
    assert row['scientific_values_equivalent'] and row['array_lengths_equivalent']
    assert row['configuration_identities_equivalent']
    assert all(p.read_bytes()==raw for p,raw in before.items())
    assert plan['execution_authorized'] is False


def test_real_content_change_is_not_reclassified_as_newline_compatibility(tmp_path):
    child,parent=fixture(tmp_path)
    child.write_bytes(child.read_bytes().replace(b'0.51414740689', b'0.5'))
    with pytest.raises(ValueError,match='hash mismatch'):planner().plan_migration(tmp_path)

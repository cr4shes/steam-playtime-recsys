from pathlib import Path

from gamerel.privacy import scan_public_files


def test_identifier_scan_reports_location_without_echoing_identifier(tmp_path):
    identifier = str(10**16 + 23)
    (tmp_path / 'report.md').write_text('cold user: ' + identifier, encoding='utf-8')
    findings = scan_public_files(tmp_path, [Path('report.md')])
    assert findings == [{'file': 'report.md', 'line': 1, 'kind': 'possible_private_identifier'}]
    assert identifier not in str(findings)


def test_generated_datasets_and_environments_cannot_enter_git(tmp_path):
    findings = scan_public_files(tmp_path, [Path('data/raw/train_game.txt'),
                                           Path('.venv-clean/pyvenv.cfg'),
                                           Path('outputs/private/backup.json')])
    assert len(findings) == 3
    assert {row['kind'] for row in findings} == {'forbidden_git_path'}


def test_decimal_metrics_and_hashes_are_not_mistaken_for_identifiers(tmp_path):
    (tmp_path / 'metrics.json').write_text('{"metric":0.19367069932448325}', encoding='utf-8')
    assert scan_public_files(tmp_path, [Path('metrics.json')]) == []

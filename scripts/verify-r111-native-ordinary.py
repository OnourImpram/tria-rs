#!/usr/bin/env python3
"""Join R111 native test discovery to the existing broad core report, without rerunning tests."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    'cpu': (
        'raster::r111_csm_rest_stream_tests::dense_directional_rest_casters_do_not_allocate_deformation_tuples',
        'raster::r111_csm_rest_stream_tests::directional_dormant_and_active_casters_preserve_legacy_and_shadow_controls',
        'raster::r111_csm_rest_stream_tests::directional_excluded_casters_do_not_request_positions_or_tuples',
    ),
    'geometry': (
        'large_annulus_four_rows',
        'large_disc_two_rows',
        'large_safe_multiplication_control',
        'ordinary_closed_exact_control',
        'ordinary_partial_exact_control',
        'typed_invalid_controls',
    ),
    'tga': (
        'r111_tga32_declared_alpha_and_legacy_decode',
        'r111_tga32_declared_alpha_and_legacy_owned_model',
        'r111_tga32_malformed_and_budget_controls',
        'r111_tga32_no_attribute_decode_is_opaque',
        'r111_tga32_no_attribute_owned_model_is_opaque',
    ),
}
SOURCES = (
    'crates/tria-render/src/raster.rs',
    'crates/tria-render/src/r111_csm_rest_stream_tests.rs',
    'crates/tria-geometry/src/shapes.rs',
    'crates/tria-geometry/tests/r111_ring_radial.rs',
    'crates/tria-assets/src/image_decoders.rs',
    'crates/tria/tests/r111_tga32_alpha.rs',
    'crates/tria/tests/r111-tga32-alpha.tsv',
    'scripts/verify-r111-tga32-alpha.py',
    'scripts/check.py',
    'scripts/verify-r111-native-ordinary.py',
)
# Previous accepted exact current broad source result 2220; these 14
# independently frozen added tests cannot be satisfied by a selected run.
MIN_AGGREGATE = 2220 + 14
CORE_COMMAND = 'cargo test --manifest-path Cargo.toml --locked --workspace --all-features'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_report(report):
    rows = {}
    for name, command in (
        ('core-tests', CORE_COMMAND),
        ('core-release-tests', CORE_COMMAND + ' --release'),
    ):
        matching = [row for row in report['checks'] if row['name'] == name]
        if len(matching) != 1:
            raise ValueError(f'{name}: expected exactly one existing broad test report')
        row = matching[0]
        if row.get('command') != command or row.get('exit') != 0 or row.get('failed') != 0:
            raise ValueError(f'{name}: broad locked test command or completion mismatch')
        tests = row.get('tests')
        if not isinstance(tests, list) or not all(isinstance(test, str) for test in tests):
            raise ValueError(f'{name}: missing actual named successful test inventory')
        counts = Counter(tests)
        for scope, required in REQUIRED.items():
            for test in required:
                if counts[test] != 1:
                    raise ValueError(f'{name}/{scope}: expected exactly one successful {test!r}; got {counts[test]}')
        if not isinstance(row.get('passed'), int) or row['passed'] < MIN_AGGREGATE:
            raise ValueError(f'{name}: incomplete aggregate pass count')
        rows[name] = {
            'command': command,
            'passedAggregate': row['passed'],
            'failedAggregate': row['failed'],
            'ignoredAggregate': row.get('ignored'),
            'r111NamedSuccesses': {scope: list(required) for scope, required in REQUIRED.items()},
        }
    return rows


def source_receipt():
    files = {}
    for name in SOURCES:
        data = (ROOT / name).read_bytes()
        files[name] = {'bytes': len(data), 'sha256': sha(data)}
    # A gitless distribution still supports local native checks; only claim
    # provider checkout provenance when a current exact Git identity is available.
    git = None
    if (ROOT / '.git').exists():
        head, tree = subprocess.check_output(
            ['git', 'rev-parse', 'HEAD', 'HEAD^{tree}'], cwd=ROOT, text=True
        ).splitlines()
        git = {'commit': head, 'tree': tree}
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        if git is None or git['commit'] != os.environ.get('GITHUB_SHA'):
            raise ValueError('R111 native source receipt differs from current provider checkout')
        for name in SOURCES:
            blob = subprocess.check_output(['git', 'show', f'HEAD:{name}'], cwd=ROOT)
            if sha(blob) != files[name]['sha256']:
                raise ValueError(f'R111 native source changed after checkout: {name}')
    return {'git': git, 'files': files}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    raw = a.report.read_bytes()
    report = json.loads(raw)
    receipt = {
        'schema': 'tria-r111-native-ordinary-broad-discovery-v1',
        'status': 'PASS',
        'scope': 'named native source test successes; no targeted rerun, raw output or timing claim',
        'report': {'bytes': len(raw), 'sha256': sha(raw), 'platform': report['platform'], 'rustc': report['rustc']},
        'checks': verify_report(report),
        'source': source_receipt(),
        'noRepeatedRuntime': True,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(receipt, sort_keys=True, separators=(',', ':')) + '\n'
    a.out.write_text(text, encoding='utf-8')
    print('R111_NATIVE_ORDINARY ' + text, end='')


if __name__ == '__main__':
    main()

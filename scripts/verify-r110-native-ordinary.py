#!/usr/bin/env python3
"""Join R110 native test discovery to the existing broad core report, without rerunning tests."""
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
        'raster::r110_raw_point_rest_stream_tests::healthy_dormant_and_posed_raw_points_retain_legacy_path',
        'raster::r110_raw_point_rest_stream_tests::dense_raw_points_do_not_allocate_deformation_tuples',
    ),
    'aabb': (
        'singleton_subnormal_midpoint_remains_contained',
        'represented_subnormal_half_extents',
        'extreme_finite_line_has_zero_surface_area',
        'extreme_thin_slab_area_remains_finite',
        'doubled_underflowing_face_area_remains_representable',
        'healthy_ordinary_and_negative_bounds',
        'healthy_signed_zero_and_point_bounds',
        'healthy_true_area_overflow_and_invalid_bounds',
    ),
    'ply': (
        'healthy_real_terminators_and_malformed_controls',
        'literal_marker_inside_metadata_is_not_the_terminator',
        'metadata_marker_cannot_admit_an_unterminated_header',
        'cap_counts_the_actual_terminator_not_metadata',
    ),
}
SOURCES = (
    'crates/tria-render/src/raster.rs',
    'crates/tria-render/src/r110_raw_point_rest_stream_tests.rs',
    'crates/tria-geometry/src/aabb.rs',
    'crates/tria-geometry/tests/r110_aabb_summary.rs',
    'crates/tria-geometry/src/formats.rs',
    'crates/tria-geometry/tests/r110_ply_header_terminator.rs',
    'scripts/check.py',
    'scripts/verify-r110-native-ordinary.py',
)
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
        if not isinstance(row.get('passed'), int) or row['passed'] < sum(map(len, REQUIRED.values())):
            raise ValueError(f'{name}: incomplete aggregate pass count')
        rows[name] = {
            'command': command,
            'passedAggregate': row['passed'],
            'failedAggregate': row['failed'],
            'ignoredAggregate': row.get('ignored'),
            'r110NamedSuccesses': {scope: list(required) for scope, required in REQUIRED.items()},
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
            raise ValueError('R110 native source receipt differs from current provider checkout')
        for name in SOURCES:
            blob = subprocess.check_output(['git', 'show', f'HEAD:{name}'], cwd=ROOT)
            if sha(blob) != files[name]['sha256']:
                raise ValueError(f'R110 native source changed after checkout: {name}')
    return {'git': git, 'files': files}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    raw = a.report.read_bytes()
    report = json.loads(raw)
    receipt = {
        'schema': 'tria-r110-native-ordinary-broad-discovery-v1',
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
    print('R110_NATIVE_ORDINARY ' + text, end='')


if __name__ == '__main__':
    main()

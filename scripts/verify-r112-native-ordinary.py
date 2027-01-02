#!/usr/bin/env python3
"""Join R112 native test discovery to the existing broad core report, without rerunning tests."""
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
        'raster::r112_line_clip_tests::extreme_outside_first_clips_to_plane',
        'raster::r112_line_clip_tests::extreme_outside_first_raster_preserves_visible_segment',
        'raster::r112_line_clip_tests::healthy_clipping_and_direction_controls',
    ),
    'geometry': (
        'anisotropic_planar_dual_slope',
        'two_by_two_reflected_single_slope',
        'flat_grid_exact_control',
        'nonlinear_interior_centered_stencil_control',
        'invalid_terrain_inputs_control',
    ),
    'stl': (
        'r112_stl_facet_boundary_controls',
        'r112_stl_facet_boundary_prior_denials',
        'r112_stl_facet_boundary_required',
    ),
}
SOURCES = (
    'crates/tria-render/src/raster.rs',
    'crates/tria-render/src/r112_line_clip_tests.rs',
    'crates/tria-geometry/src/procedural_v5.rs',
    'crates/tria-geometry/tests/r112_terrain_boundary_normals.rs',
    'crates/tria-geometry/src/formats.rs',
    'crates/tria-geometry/tests/r112_stl_facet_boundaries.rs',
    'crates/tria-geometry/tests/r112-stl-facet-boundaries.tsv',
    'scripts/verify-r112-stl-facet-boundaries.py',
    'scripts/check.py',
    'scripts/verify-r112-native-ordinary.py',
)
# Previous accepted broad aggregate 2234, plus these eleven new tests.
MIN_AGGREGATE = 2234 + 11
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
            'r112NamedSuccesses': {scope: list(required) for scope, required in REQUIRED.items()},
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
            raise ValueError('R112 native source receipt differs from current provider checkout')
        for name in SOURCES:
            blob = subprocess.check_output(['git', 'show', f'HEAD:{name}'], cwd=ROOT)
            if sha(blob) != files[name]['sha256']:
                raise ValueError(f'R112 native source changed after checkout: {name}')
    return {'git': git, 'files': files}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    raw = a.report.read_bytes()
    report = json.loads(raw)
    receipt = {
        'schema': 'tria-r112-native-ordinary-broad-discovery-v1',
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
    print('R112_NATIVE_ORDINARY ' + text, end='')


if __name__ == '__main__':
    main()

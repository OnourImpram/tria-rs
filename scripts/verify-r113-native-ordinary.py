#!/usr/bin/env python3
"""Join R113 native and GPU preparation test discovery to existing broad reports, without rerunning tests."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CORE_REQUIRED = {
    'cpu': (
        'raster::r113_splat_footprint_tests::r113_cpu_offscreen_splat_footprints_render',
        'raster::r113_splat_footprint_tests::r113_cpu_splat_healthy_controls',
    ),
    'ewa': (
        'r113_ewa_offscreen_splat_footprints_project',
        'r113_ewa_splat_healthy_controls',
    ),
    'animation': (
        'close_distinct_interval_and_authored_key',
        'wide_finite_interval_does_not_erase_or_reject_weights',
        'ordinary_sorted_endpoints_and_clip_pose_control',
        'duplicate_single_empty_and_invalid_clip_control',
    ),
    'tangent': (
        'r113_tangent_handedness_controls',
        'r113_tangent_handedness_prior_denials',
        'r113_tangent_handedness_required',
    ),
}
GPU_REQUIRED = {
    'gpu-packing': (
        'scene::r113_splat_footprint_tests::r113_gpu_raw_splat_footprints_pack',
        'scene::r113_splat_footprint_tests::r113_gpu_splat_healthy_controls',
    ),
}
CORE_SOURCES = (
    'crates/tria-render/src/raster.rs',
    'crates/tria-render/src/r113_splat_footprint_tests.rs',
    'crates/tria-splats/src/lib.rs',
    'crates/tria-splats/tests/r113_splat_footprint.rs',
    'crates/tria-animation/src/ik.rs',
    'crates/tria-animation/tests/r113_blend_tree_distinct_intervals.rs',
    'crates/tria-assets/src/gltf/geometry.rs',
    'crates/tria-assets/src/gltf/draco.rs',
    'crates/tria/tests/r113_tangent_handedness.rs',
    'crates/tria/tests/r113-tangent-handedness.tsv',
    'scripts/verify-r113-tangent-handedness.py',
    'scripts/check.py',
    'scripts/verify-r113-native-ordinary.py',
)
GPU_SOURCES = (
    'crates/tria-wgpu/src/scene.rs',
    'crates/tria-wgpu/shaders/gaussian_splat_v5.wgsl',
    'crates/tria-wgpu/src/r113_splat_footprint_tests.rs',
    'crates/tria-splats/src/lib.rs',
    'scripts/check.py',
    'scripts/verify-r113-native-ordinary.py',
)
CORE_MIN_AGGREGATE = 2245 + 11
GPU_MIN_AGGREGATE = 138 + 2  # accepted R112 actual Linux broad GPU report plus two packing tests
CORE_COMMAND = 'cargo test --manifest-path Cargo.toml --locked --workspace --all-features'
GPU_COMMAND = 'cargo test --manifest-path crates/tria-wgpu/Cargo.toml --locked --workspace --all-features'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_report(report, group):
    rows = {}
    if group == 'core':
        commands = (('core-tests', CORE_COMMAND), ('core-release-tests', CORE_COMMAND + ' --release'))
        required_groups, minimum = CORE_REQUIRED, CORE_MIN_AGGREGATE
    elif group == 'gpu':
        commands = (('gpu-tests', GPU_COMMAND),)
        required_groups, minimum = GPU_REQUIRED, GPU_MIN_AGGREGATE
    else:
        raise ValueError('unknown group')
    for name, command in commands:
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
        for scope, required in required_groups.items():
            for test in required:
                if counts[test] != 1:
                    raise ValueError(f'{name}/{scope}: expected exactly one successful {test!r}; got {counts[test]}')
        if not isinstance(row.get('passed'), int) or row['passed'] < minimum:
            raise ValueError(f'{name}: incomplete aggregate pass count')
        rows[name] = {
            'command': command,
            'passedAggregate': row['passed'],
            'failedAggregate': row['failed'],
            'ignoredAggregate': row.get('ignored'),
            'r113NamedSuccesses': {scope: list(required) for scope, required in required_groups.items()},
        }
    return rows


def source_receipt(group):
    sources = CORE_SOURCES if group == 'core' else GPU_SOURCES
    files = {}
    for name in sources:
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
            raise ValueError('R113 native source receipt differs from current provider checkout')
        for name in sources:
            blob = subprocess.check_output(['git', 'show', f'HEAD:{name}'], cwd=ROOT)
            if sha(blob) != files[name]['sha256']:
                raise ValueError(f'R113 native source changed after checkout: {name}')
    return {'git': git, 'files': files}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--group', choices=('core','gpu'), required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    raw = a.report.read_bytes()
    report = json.loads(raw)
    receipt = {
        'schema': 'tria-r113-native-ordinary-broad-discovery-v1',
        'status': 'PASS',
        'scope': 'named native source test successes; no targeted rerun, raw output or timing claim',
        'report': {'bytes': len(raw), 'sha256': sha(raw), 'platform': report['platform'], 'rustc': report['rustc']},
        'checks': verify_report(report, a.group),
        'source': source_receipt(a.group),
        'noRepeatedRuntime': True,
        'group': a.group,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(receipt, sort_keys=True, separators=(',', ':')) + '\n'
    a.out.write_text(text, encoding='utf-8')
    print('R113_NATIVE_ORDINARY ' + text, end='')


if __name__ == '__main__':
    main()

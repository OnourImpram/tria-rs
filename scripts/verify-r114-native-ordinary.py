#!/usr/bin/env python3
"""Join R114 native test discovery to existing broad reports, without rerunning tests."""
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
        'raster::r114_raw_point_picker_tests::r114_raw_point_picker_legacy_and_validation_controls',
        'raster::r114_raw_point_picker_tests::r114_static_raw_point_picker_uses_compact_projection',
    ),
    'query': (
        'inherited_visibility_and_reparented_large_tagged_scene',
        'visible_tree_preserves_metadata_layer_tag_and_dfs_controls',
    ),
    'assets': (
        'r114_mapd_controls', 'r114_mapd_prior_denials', 'r114_mapd_required',
        'r114_mapd_paired_legacy_resolution', 'r114_mapd_shared_image_cache_roles',
    ),
}
CORE_SOURCES = (
    'crates/tria-render/src/raster.rs',
    'crates/tria-render/src/r114_raw_point_picker_tests.rs',
    'crates/tria-scene/src/query.rs',
    'crates/tria-scene/tests/r114_scene_query_visibility.rs',
    'crates/tria-assets/src/gltf/material.rs',
    'crates/tria-assets/src/model.rs',
    'crates/tria-assets/src/obj/mod.rs',
    'crates/tria-assets/src/obj/mtl.rs',
    'crates/tria/src/import.rs',
    'crates/tria/tests/r114_mtl_mapd.rs',
    'crates/tria/tests/r114_mtl_mapd_compat.rs',
    'crates/tria/tests/r114-mtl-mapd.tsv',
    'scripts/verify-r114-mtl-mapd.py',
    'scripts/check.py',
    'scripts/verify-r114-native-ordinary.py',
)
CORE_MIN_AGGREGATE = 2256 + 9
CORE_COMMAND = 'cargo test --manifest-path Cargo.toml --locked --workspace --all-features'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify_report(report, group):
    rows = {}
    if group == 'core':
        commands = (('core-tests', CORE_COMMAND), ('core-release-tests', CORE_COMMAND + ' --release'))
        required_groups, minimum = CORE_REQUIRED, CORE_MIN_AGGREGATE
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
            'r114NamedSuccesses': {scope: list(required) for scope, required in required_groups.items()},
        }
    return rows


def source_receipt(group):
    assert group == 'core'
    sources = CORE_SOURCES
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
            raise ValueError('R114 native source receipt differs from current provider checkout')
        for name in sources:
            blob = subprocess.check_output(['git', 'show', f'HEAD:{name}'], cwd=ROOT)
            if sha(blob) != files[name]['sha256']:
                raise ValueError(f'R114 native source changed after checkout: {name}')
    return {'git': git, 'files': files}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--group', choices=('core',), required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    raw = a.report.read_bytes()
    report = json.loads(raw)
    receipt = {
        'schema': 'tria-r114-native-ordinary-broad-discovery-v1',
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
    print('R114_NATIVE_ORDINARY ' + text, end='')


if __name__ == '__main__':
    main()

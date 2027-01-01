#!/usr/bin/env python3
"""R109 ordinary WebGL2 evidence: existing aggregate source + one packed run + same consumer browser.

No builds, packs, installs, provider calls or source test replay. The genuine
browser is optional for local packaging, mandatory in the ordinary Linux job.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = ROOT / 'scripts/r109-gl2-generation-expected.json'
EXPECTED_SHA = '515b821c48a98eb42e6fc4af5974f77f4a37e867d2b192d4ee010dde11d93e2d'
PINS = {
    'scripts/verify-r109-webgl2-restore-generation-browser.cjs': '049489c376168fed0a66bb253fc6031f5dc0d169e138e13143f7964a6b059c11',
    'scripts/verify-r109-webgl2-restore-generation-browser.py': '06fb58b7ae175499fa944bf1722ff397de24c2f6301ffa8230bb6a17e18e287e',
    'scripts/browser-launch.cjs': '120ff7b2688b40ab3b24ea1af6427461ce0b47246a4aa969fbc98a8e1cbb9eeb',
    'scripts/studio-gpu-fence.cjs': '2f3fa06106e9f72c12f1d9fa8c752db1b93424c6b60683468ec35b33345a1b97',
}
# Exact actual OLD V2 independent receipt, nine equal frame triples confirmed.
# This contract carries the byte identities, not an OLD runtime acceptance.
OLD_RECEIPT_SHA = '0a9aa56f877f5ce6039bee48e470db6be0037032660f5f88ed7128efca520bb0'
OLD_RAW = {
    'cpu': {'bytes': 16900, 'sha256': '9065f33504beea43002f53c6f9cbe6be351261ae8bb7dd4125ca107015d0d9b2'},
    'gpu': {'bytes': 16900, 'sha256': '9065f33504beea43002f53c6f9cbe6be351261ae8bb7dd4125ca107015d0d9b2'},
    'scene': {'bytes': 1278, 'sha256': 'f5ae33f5dbd343e52f945b3d6b6b8b7efab75792f777589df67ae001635ecb12'},
}
CASES = ['returned-before-publication', 'held-until-publication', 'ordinary-single-return']
FRAMES = ['initial', 'recovered', 'fresh-reference']


def sha(b):
    return hashlib.sha256(b).hexdigest()


def measure(b):
    return {'bytes': len(b), 'sha256': sha(b)}


def read(p):
    assert p.is_file() and not p.is_symlink(), p
    return p.read_bytes()


def strict_json(b):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            assert k not in result, k
            result[k] = v
        return result
    return json.loads(b, object_pairs_hook=unique)


def write(p, b):
    with p.open('xb') as f:
        f.write(b)


def emit(p, value):
    write(p, (json.dumps(value, sort_keys=True, indent=2) + '\n').encode())


def specs():
    b = read(EXPECTED)
    assert sha(b) == EXPECTED_SHA
    x = strict_json(b)
    assert set(x) == {'manual', 'auto'}
    return x


def transform(b, spec):
    assert sha(b) == spec['sourceSHA256']
    out = b
    for old, new in spec['replacements']:
        old, new = old.encode(), new.encode()
        assert out.count(old) == 1 and out.count(new) == 0
        out = out.replace(old, new, 1)
    assert sha(out) == spec['installedSHA256']
    back = out
    for old, new in reversed(spec['replacements']):
        old, new = old.encode(), new.encode()
        assert back.count(new) == 1 and back.count(old) == 0
        back = back.replace(new, old, 1)
    assert back == b
    return out


def marker_observation(data, spec, reporter, aggregate=False):
    lines = data.decode('utf-8', errors='strict').splitlines()
    titles = spec['testNames']
    marker = spec['marker'] + ' '
    prefix = marker if reporter == 'spec' else '# ' + marker
    rows = [line.removeprefix(prefix) for line in lines if line.startswith(prefix)]
    assert len(rows) == sum(marker in line for line in lines), 'split/extra marker'
    assert rows == spec['literalMarkerRows']
    for row in rows:
        strict_json(row)
    if reporter == 'spec':
        own = '|'.join(re.escape(name) for name in titles)
        matches = [m[1] for line in lines if (m := re.fullmatch(r'✔ (' + own + r') \([0-9]+(?:\.[0-9]+)?ms\)', line))]
    else:
        own = '|'.join(re.escape(name) for name in titles)
        matches = [m[1] for line in lines if (m := re.fullmatch(r'ok [1-9][0-9]* - (' + own + r')', line))]
        assert [line.removeprefix('# Subtest: ') for line in lines if line.startswith('# Subtest: ') and line.removeprefix('# Subtest: ') in titles] == titles
    assert matches == titles
    if not aggregate:
        assert reporter == 'tap' and not any(line.startswith('not ok ') for line in lines)
        assert lines.count('TAP version 13') == lines.count(f"1..{spec['count']}") == 1
        for key, value in {'tests': spec['count'], 'pass': spec['count'], 'fail': 0, 'cancelled': 0, 'skipped': 0, 'todo': 0, 'suites': 0}.items():
            assert re.findall(r'^# ' + key + r' (\d+)$', '\n'.join(lines), re.M) == [str(value)]
    return {'tests': spec['count'], 'titles': matches, 'markerRows': len(rows),
            'literalRows': rows, 'markerSha256': sha('\n'.join(rows).encode())}


def capture(cmd, cwd, out, label, env=None, timeout=900):
    emit(out / (label + '.command.json'), [str(x) for x in cmd])
    with (out / (label + '.stdout')).open('xb') as stdout, (out / (label + '.stderr')).open('xb') as stderr:
        try:
            code = subprocess.run(cmd, cwd=cwd, env=env, stdout=stdout, stderr=stderr, timeout=timeout, check=False).returncode
        except subprocess.TimeoutExpired:
            code = 124
    write(out / (label + '.exit'), f'{code}\n'.encode())
    return code, read(out / (label + '.stdout')), read(out / (label + '.stderr'))


def check_packed_gl2_generation(stage, consumer, evidence):
    """Called inside npm_consumer's already-installed canonical consumer."""
    evidence.mkdir(parents=True)
    results = {}
    failures = []
    for mode, spec in specs().items():
        out = evidence / mode
        out.mkdir()
        source = read(stage / 'test' / spec['file'])
        assert source == read(ROOT / 'packages/tria-web/test' / spec['file'])
        installed = transform(source, spec)
        target = consumer / spec['file']
        write(target, installed)
        write(out / 'source.mjs', source)
        write(out / 'installed.mjs', installed)
        code, stdout, stderr = capture(['node', '--test', '--test-reporter=tap', str(target)], consumer, out, 'installed')
        try:
            assert code == 0 and not stderr
            results[mode] = {'exit': code, 'stdout': measure(stdout), 'stderr': measure(stderr),
                             'sourceFixtureSha256': sha(source), 'installedFixtureSha256': sha(installed),
                             'inverseExact': True, 'literalReplacements': len(spec['replacements']),
                             **marker_observation(stdout, spec, 'tap')}
        except Exception as exc:
            failures.append({'scope': mode, 'error': repr(exc)})
    result = {'schema': 'tria-r109-ordinary-gl2-packed-node-v1', 'status': 'FAIL' if failures else 'PASS',
              'scope': 'synthetic EventTarget/native handle transport, not browser GPU', 'scopes': results,
              'failures': failures}
    emit(evidence / 'receipt.json', result)
    assert not failures, failures
    return result


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], env={**os.environ, 'GIT_NO_LAZY_FETCH': '1', 'GIT_TERMINAL_PROMPT': '0'})


def member_inventory(archive, package, report):
    expected = {r['path']: {'bytes': r['bytes'], 'sha256': r['sha256']} for r in report['files']}
    assert len(expected) == len(report['files']) == 70
    actual = {}
    with tarfile.open(archive, 'r:gz') as tar:
        for member in tar:
            assert member.isfile() and member.name.startswith('package/') and not member.linkname and not member.pax_headers
            path = member.name.removeprefix('package/')
            assert path and '\\' not in path and ':' not in path and all(x not in ('', '.', '..') for x in path.split('/')) and path not in actual
            f = tar.extractfile(member)
            assert f is not None
            data = f.read()
            assert len(data) == member.size and data == read(package / path)
            actual[path] = measure(data)
    assert actual == expected
    assert {str(f.relative_to(package)) for f in package.rglob('*') if f.is_file()} == set(expected)
    assert all(not f.is_symlink() for f in package.rglob('*'))
    assert sha(read(archive)) == report['archiveSha256']
    return actual


def raw_tree(root):
    result = {}
    for p in sorted(root.rglob('*')):
        assert not p.is_symlink()
        if p.is_file():
            result[str(p.relative_to(root))] = measure(read(p))
        else:
            assert p.is_dir()
    return result


def compare_actual(raw, report):
    assert [c['case'] for c in report['cases']] == CASES
    live = lost = events = pairs = 0
    for i, c in enumerate(report['cases']):
        assert c['status'] == ('STALE_REJECTED_FRESH_RECOVERY' if i < 2 else 'ORDINARY_READY') and c['controlsPass'] and c['barrierObserved']
        assert c['oldDisposalOnlyDiagnostic'] is None
        probes = c['final']['glErrorProbes']
        for probe in probes:
            assert not probe['oldDisposal'] and probe['codes'] == (None if probe['nativeLost'] else [0])
            live += not probe['nativeLost']
            lost += probe['nativeLost']
        events += len(c['final']['events'])
        assert [f['name'] for f in c['frames']] == FRAMES
        for f in c['frames']:
            for key, suffix in [('cpu', '-cpu.rgba'), ('gpu', '-gpu.rgba'), ('scene', '.scene.json')]:
                path = f"{c['case']}/{f['name']}{suffix}"
                assert measure(read(raw / path)) == OLD_RAW[key] == {k: f[key][k] for k in ('bytes', 'sha256')}
                pairs += 1
    assert (pairs, events, live, lost) == (27, 10, 29, 2)
    return {'oldActualReceiptSha256': OLD_RECEIPT_SHA, 'exactActualRawPairs': pairs, 'liveCleanProbes': live, 'lostNoDrainProbes': lost}


def check_genuine_gl2_generation(consumer, archive, package_report, evidence):
    """Run frozen actual browser once on the same canonical already-installed consumer."""
    from web_sources import verify_current
    evidence.mkdir(parents=True)
    package = consumer / 'node_modules/@tria-rs/web'
    names = set(git('ls-tree', '-r', '--name-only', 'HEAD').decode().splitlines())
    assert not git('status', '--porcelain', '--untracked-files=no')
    commit, tree = git('rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines()
    binding = verify_current(ROOT, names, require_tracked=True)
    assert binding['mode'] == 'fresh_build' and len(binding['outputs']) == 11
    for path, digest in PINS.items():
        assert sha(read(ROOT / path)) == digest and read(ROOT / path) == git('show', 'HEAD:' + path)
    inventory = member_inventory(archive, package, package_report)
    assert inventory['src/gpu.ts'] == measure(read(ROOT / 'packages/tria-web/src/gpu.ts'))
    for path in binding['outputs']:
        rel = path.removeprefix('packages/tria-web/')
        assert path.startswith('packages/tria-web/') and inventory[rel]['sha256'] == binding['outputs'][path]
    origin = {'sourceCommit': commit, 'sourceTree': tree, 'bindingSHA256': sha(read(ROOT / 'packages/tria-web/wasm/BUILD_BINDING.json')),
              'compilerInputSHA256': binding['inputs']['sha256'], 'compilerInputCount': len(binding['inputs']['files']),
              'canonical': measure(read(archive)), 'canonicalMembers': len(inventory), 'literalBrowserSources': PINS}
    emit(evidence / 'source-origin.json', origin)
    emit(evidence / 'canonical-join.json', inventory)
    env = {**os.environ, 'TRIA_SDK_FEATURE_BACKEND': 'webgl2', 'TRIA_PACKAGE_DIR': str(package.resolve()),
           'TRIA_R109_GL2_BROWSER_EVIDENCE_DIR': str((evidence / 'raw').resolve())}
    for key in ('CHROME_BIN', 'TRIA_CHROMIUM_PROFILE', 'TRIA_SDK_FEATURE_WEBGPU_PROFILE'):
        env.pop(key, None)
    dep, stdout, stderr = capture(['node', '-e', "console.log(require('playwright/package.json').version)"], ROOT, evidence, 'playwright', env, 30)
    assert dep == 0 and stdout == b'1.62.1\n' and not stderr
    rc, stdout, stderr = capture(['node', str(ROOT / 'scripts/verify-r109-webgl2-restore-generation-browser.cjs')], ROOT, evidence, 'browser', env)
    assert rc == 0 and not stderr, 'actual genuine desired browser did not pass'
    raw = evidence / 'raw'
    report = strict_json(read(raw / 'report.json'))
    assert report['browser'] == '151.0.7922.34' and report['status'] == 'OBSERVED_CORRECTED' and report['exit'] == 0
    assert set(report['packageFiles']) == {'dist/gpu.js', 'wasm/tria_wasm_gpu.js', 'wasm/tria_wasm_gpu_bg.wasm'}
    assert report['packageFiles'] == {path: inventory[path] for path in report['packageFiles']}
    rc, stdout, stderr = capture([sys.executable, '-B', str(ROOT / 'scripts/verify-r109-webgl2-restore-generation-browser.py'),
                                 '--evidence', str(raw.resolve()), '--package', str(package.resolve()),
                                 '--expect', 'desired', '--runner-exit', '0'], ROOT, evidence, 'guard', env, 90)
    assert rc == 0 and not stderr
    guard = strict_json(stdout)
    assert guard['schema'] == 'tria-r109-genuine-gl2-generation-guard-v2' and guard['mode'] == 'desired'
    assert (guard['cases'], guard['actualFrames'], guard['trustedEvents'], guard['rawFiles']) == (3, 9, 10, 40)
    assert guard['report'] == measure(read(raw / 'report.json'))
    comparisons = compare_actual(raw, report)
    raw_members = raw_tree(raw)
    assert len(raw_members) == 40
    assert member_inventory(archive, package, package_report) == inventory
    assert not git('status', '--porcelain', '--untracked-files=no') and git('rev-parse', 'HEAD', 'HEAD^{tree}').decode().splitlines() == [commit, tree]
    result = {'schema': 'tria-r109-ordinary-genuine-gl2-v1', 'status': 'PASS', 'origin': origin, 'guard': guard,
              'rawMembers': raw_members, **comparisons, 'oldExceptionUsed': False, 'physicalClaim': False}
    emit(evidence / 'receipt.json', result)
    return result


def join(source_log, package_report, evidence):
    """Validate existing aggregate source + installed raw logs and genuine evidence, no runtime replay."""
    data = read(source_log)
    lines = data.decode().splitlines()
    spec = [x for x in lines if x.startswith('ℹ tests ')]
    tap = [x for x in lines if x.startswith('# tests ')]
    assert len(spec) + len(tap) == 1
    reporter, prefix = ('spec', 'ℹ ') if spec else ('tap', '# ')
    total = int((spec or tap)[0].split()[-1])
    assert total >= 11
    for key, count in {'tests': total, 'suites': 0, 'pass': total, 'fail': 0, 'cancelled': 0, 'skipped': 0, 'todo': 0}.items():
        assert [line for line in lines if line.startswith(prefix + key + ' ')] == [prefix + f'{key} {count}']
    if tap:
        # TAP plans may count top-level suites, whereas the summary counts all
        # individual tests. Require the exact top-level plan and numbering.
        plans = re.findall(r'^1\.\.(\d+)$', '\n'.join(lines), re.M)
        assert lines.count('TAP version 13') == len(plans) == 1
        count = int(plans[0])
        assert 0 < count <= total
        assert [int(x) for x in re.findall(r'^ok ([1-9][0-9]*) - ', '\n'.join(lines), re.M)] == list(range(1, count + 1))
        assert not re.search(r'^not ok ', '\n'.join(lines), re.M)
    report = strict_json(read(package_report))
    packed = report['gl2GenerationWitness']
    assert packed == strict_json(read(evidence / 'node/receipt.json')) and packed['status'] == 'PASS' and packed['failures'] == []
    assert set(packed['scopes']) == {'manual', 'auto'}
    scopes = {}
    for mode, fixture in specs().items():
        node = evidence / 'node' / mode
        original = read(ROOT / 'packages/tria-web/test' / fixture['file'])
        installed = transform(original, fixture)
        assert read(node / 'source.mjs') == original and read(node / 'installed.mjs') == installed
        stdout, stderr = read(node / 'installed.stdout'), read(node / 'installed.stderr')
        assert read(node / 'installed.exit') == b'0\n' and not stderr
        source = marker_observation(data, fixture, reporter, True)
        packed_raw = marker_observation(stdout, fixture, 'tap')
        assert source == packed_raw
        expected = {'exit': 0, 'stdout': measure(stdout), 'stderr': measure(stderr), 'sourceFixtureSha256': sha(original),
                    'installedFixtureSha256': sha(installed), 'inverseExact': True, 'literalReplacements': 3, **packed_raw}
        assert packed['scopes'][mode] == expected
        scopes[mode] = {'source': source, 'installed': expected}
    genuine = report['gl2GenuineBrowserWitness']
    browser = evidence / 'genuine'
    assert genuine == strict_json(read(browser / 'receipt.json')) and genuine['status'] == 'PASS'
    assert not genuine['physicalClaim'] and not genuine['oldExceptionUsed']
    archive = package_report.parent / 'tria-rs-web-1.0.0.tgz'
    assert genuine['origin']['canonical'] == measure(read(archive))
    assert genuine['origin']['canonical']['sha256'] == report['archiveSha256']
    inventory = strict_json(read(browser / 'canonical-join.json'))
    assert inventory == {r['path']: {'bytes': r['bytes'], 'sha256': r['sha256']} for r in report['files']} and len(inventory) == 70
    assert genuine['origin']['sourceCommit'] == git('rev-parse', 'HEAD').decode().strip()
    assert genuine['origin']['sourceTree'] == git('rev-parse', 'HEAD^{tree}').decode().strip()
    assert not git('status', '--porcelain', '--untracked-files=no')
    from web_sources import verify_current
    binding = verify_current(ROOT, set(git('ls-tree', '-r', '--name-only', 'HEAD').decode().splitlines()), require_tracked=True)
    assert binding['mode'] == 'fresh_build' and len(binding['outputs']) == 11
    assert genuine['origin']['bindingSHA256'] == sha(read(ROOT / 'packages/tria-web/wasm/BUILD_BINDING.json'))
    assert (genuine['origin']['compilerInputSHA256'], genuine['origin']['compilerInputCount']) == (binding['inputs']['sha256'], len(binding['inputs']['files']))
    assert genuine['rawMembers'] == raw_tree(browser / 'raw') and len(genuine['rawMembers']) == 40
    for label in ('browser', 'guard', 'playwright'):
        assert read(browser / (label + '.exit')) == b'0\n' and not read(browser / (label + '.stderr'))
    assert genuine['guard'] == strict_json(read(browser / 'guard.stdout'))
    assert compare_actual(browser / 'raw', strict_json(read(browser / 'raw/report.json'))) == {k: genuine[k] for k in ('oldActualReceiptSha256', 'exactActualRawPairs', 'liveCleanProbes', 'lostNoDrainProbes')}
    return {'schema': 'tria-r109-ordinary-gl2-joined-v1', 'status': 'PASS', 'sourceReporter': reporter, 'aggregateTests': total,
            'sourceLog': measure(data), 'packageReport': measure(read(package_report)), 'scopes': scopes, 'genuine': genuine,
            'sourceInstalledExact': True, 'noRepeatedRuntime': True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-log', type=Path, required=True)
    p.add_argument('--package-report', type=Path, required=True)
    p.add_argument('--evidence', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(join(a.source_log, a.package_report, a.evidence), sort_keys=True))


if __name__ == '__main__':
    main()

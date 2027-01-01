#!/usr/bin/env python3
"""Verify the one actual R110 NEW software Vulkan native rejection witness."""
import argparse
import hashlib
import json
import re
from pathlib import Path

NAME = 'r110_visible_raw_custom_shader_topology_requires_typed_denial'
SENTINEL = 'R110_RAW_CUSTOM_TOPOLOGY_REQUIRES_TYPED_DENIAL'
TIERS = ('WebGpuFull', 'WebGl2Downlevel')
TAG = 'R110_CUSTOM_TOPOLOGY_'


def h(data):
    return hashlib.sha256(data).hexdigest()


def verify(stdout, stderr, exit_bytes):
    assert exit_bytes == b'0\n', 'NEW must pass the frozen native assertion'
    out, err = stdout.decode('utf-8'), stderr.decode('utf-8')
    assert 'NOT RUN:' not in out + err and 'unexpected ' not in err
    assert not re.search(r'(?m)^error\[E\d+\]|^error: could not compile', err)
    rows = []
    for line in out.splitlines():
        if TAG not in line:
            continue
        prefix, marker = line.split(TAG, 1)
        assert prefix in ('', f'test {NAME} ... '), line
        rows.append(marker)
    assert len(rows) == 8, rows
    adapters, tris, targets = [], [], []
    for index, tier in enumerate(TIERS):
        adapter, tri, line, point = rows[index * 4:index * 4 + 4]
        am = re.fullmatch(r'ADAPTER tier=(\w+) (AdapterInfo \{.*\})', adapter)
        assert am and am[1] == tier, adapter
        assert re.search(r'name: "llvmpipe \([^\"]+\)"', am[2]), adapter
        assert 'device_type: Cpu' in am[2] and 'driver: "llvmpipe"' in am[2] and 'backend: Vulkan' in am[2], adapter
        adapters.append({'tier': tier, 'adapter': am[2]})
        tm = re.fullmatch(r'TRI tier=(\w+) red=([1-9][0-9]*)', tri)
        assert tm and tm[1] == tier and int(tm[2]) == 576, tri
        tris.append({'tier': tier, 'red': int(tm[2])})
        for kind, row in [('line', line), ('point', point)]:
            m = re.fullmatch(r'ROW tier=(\w+) kind=(\w+) ordinary_red=([1-9][0-9]*) typed=true returned_red=None reason=Some\("custom WGSL requires triangle-list topology"\) cached=0 masked=true recovered=true', row)
            assert m and m[1] == tier and m[2] == kind and int(m[3]) == {'line': 38, 'point': 1}[kind], row
            targets.append({'tier': tier, 'kind': kind, 'ordinaryRed': int(m[3]), 'typed': True,
                            'returnedRed': None, 'reason': 'custom WGSL requires triangle-list topology', 'cached': 0, 'maskedHealthy': True, 'recoveredExact': True})
    assert len(re.findall(r'(?m)^running 1 test$', out)) == 1
    assert len(re.findall(r'(?m)^test ' + re.escape(NAME) + r' \.\.\. ', out)) == 1
    assert len(re.findall(r'(?m)^ok$', out)) == 1
    assert len(re.findall(r'(?m)^test result:', out)) == 1
    assert re.search(r'(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s$', out)
    assert 'FAILED' not in out and SENTINEL not in out + err
    assert not re.search(r'(?m)^thread .*panicked at |^error:', err)
    return {'schema': 'tria-r110-raw-custom-topology-new-v1', 'scope': 'actual native software Vulkan; no physical throughput claim',
            'result': 'expected_new_green', 'exit': 0, 'adapters': adapters, 'triHealthy': tris, 'targets': targets,
            'observations': len(targets), 'stdoutBytes': len(stdout), 'stdoutSha256': h(stdout),
            'stderrBytes': len(stderr), 'stderrSha256': h(stderr)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('stdout', type=Path)
    p.add_argument('stderr', type=Path)
    p.add_argument('exit', type=Path)
    a = p.parse_args()
    print(json.dumps(verify(a.stdout.read_bytes(), a.stderr.read_bytes(), a.exit.read_bytes()), sort_keys=True))


if __name__ == '__main__':
    main()

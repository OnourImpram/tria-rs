#!/usr/bin/env python3
"""Replay the exact hosted formatter member inventory from canonical text and Git."""
import argparse, hashlib, json, pathlib, re, subprocess, tempfile, zipfile

PREFORMAT = '8d1af5a79f22e92f10ebe6fecfdce8916e2e9a0a'
PREFORMAT_TREE = '847ab72cd12eedfc8caaffd7bc1030c7a1de2fb4'
NORMALIZED = '71dbd9751874f5eb94763a9fd4f7e972f99d9e23'
NORMALIZED_TREE = '46d3a39802d03fad0dd2ee5be69378ab542ece80'
BASE = 'f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9'
HELPER = '1b78d326f9d9942d8f1662a51c7b9cd49049ec11'
HELPER_TREE = '1b0946d07eb6b0f8e596c3f3a4f5faae023a5639'
MANIFEST_SHA = '12f5ea371c1fe5b549a435c13eaa7b8e2b7d45d75130e0b34790d2fbc66a0001'
ORIGINAL_SHA = 'b4581c668c44aa85bdc477a8c5c5d9c32d1c53f8028f849bcbd8d8791ca4c7a1'
MAP_SHA = 'e597e36004f7890a7b5aa8ad23b5460b5175146cb38735304871613ba5929693'
PATCH_SHA = '48bb363cff08af5e46d5cdcd3ec8dd5d6b67a5e6da4358b1d165d478f5c6e396'
sha = lambda b: hashlib.sha256(b).hexdigest()
blob = lambda b: hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()

def audit(repo, raw_path, original=None):
    git = lambda *args: subprocess.check_output(['git', '-C', str(repo), *args])
    for commit, tree in [(PREFORMAT, PREFORMAT_TREE), (NORMALIZED, NORMALIZED_TREE)]:
        assert git('rev-parse', commit + '^{tree}').decode().strip() == tree
    assert git('rev-parse', NORMALIZED + '^').decode().strip() == PREFORMAT
    raw = json.loads(raw_path.read_bytes())
    assert raw['provider'] == {'artifactId': 17824537766, 'runId': 51724440863,
                              'jobId': 159898605891, 'bytes': 142699, 'sha256': ORIGINAL_SHA}
    data = {}
    for entry in raw['textMembers']:
        name = entry['path']
        assert name not in data and not name.startswith('/') and '..' not in pathlib.PurePosixPath(name).parts
        payload = entry['utf8'].encode('utf8')
        assert (len(payload), sha(payload)) == (entry['bytes'], entry['sha256'])
        data[name] = payload
    assert len(data) == 37 and sha(data['SHA256SUMS']) == MANIFEST_SHA
    assert sha(data['format-map.json']) == MAP_SHA and sha(data['format.patch']) == PATCH_SHA
    m = json.loads(data['format-map.json'])
    assert m['source'] == PREFORMAT and m['tree'] == PREFORMAT_TREE and m['allFiveActualFormatChecksPassed']
    assert m['patchSha256'] == PATCH_SHA
    assert data['source.txt'].decode().splitlines() == [HELPER, HELPER_TREE, PREFORMAT,
                        PREFORMAT_TREE, '8cd8ebe97c2c37725c4b06b66fd8fca384664031']
    assert data['helper-paths.txt'] == b'.github/workflows/ci.yml\n.github/workflows/r41-actual-rustfmt.yml\n'
    labels = ['core','tria-wgpu','tria-wasm','studio','showcase-game']
    exits = {label: {phase: int(data[f'{phase}-{label}.exit'])
                      for phase in ['before','format','after']} for label in labels}
    assert all(v == {'before':1,'format':0,'after':0} for v in exits.values())
    assert all(not data[f'{p}-{l}.log'] for p in ['format','after'] for l in labels)
    paths = [r['path'] for r in m['paths']]
    assert len(paths) == len(set(paths)) == 9 and paths == sorted(paths)
    allowed = set(git('diff','--name-only',BASE,PREFORMAT).decode().splitlines())
    assert set(paths) <= allowed and all(n.endswith('.rs') for n in paths)
    assert git('diff','--name-status',PREFORMAT,NORMALIZED).decode().splitlines() == ['M\t'+n for n in paths]
    rows = []
    with tempfile.TemporaryDirectory(prefix='r41-rustfmt-replay-') as tmp:
        root = pathlib.Path(tmp)
        patch = root/'format.patch'
        patch.write_bytes(data['format.patch'])
        changed = root/'normalized'
        changed.mkdir()
        for row in m['paths']:
            n = row['path']
            old = git('show', PREFORMAT+':'+n)
            new = git('show', NORMALIZED+':'+n)
            for commit, payload, key in [(PREFORMAT,old,'old'),(NORMALIZED,new,'new')]:
                assert git('ls-tree',commit,'--',n).decode().split('\t')[0].split() == ['100644','blob',row[key+'Blob']]
                assert (len(payload),sha(payload),blob(payload)) == (row[key+'Bytes'],row[key+'Sha256'],row[key+'Blob'])
            a, b = re.sub(rb'\s+',b'',old), re.sub(rb'\s+',b'',new)
            closure = 0
            if n == 'crates/tria-physics/src/lib.rs':
                x = b'.chunk_by(|a,b|{(a.body_a,a.body_b)==(b.body_a,b.body_b)})'
                y = b'.chunk_by(|a,b|(a.body_a,a.body_b)==(b.body_a,b.body_b))'
                assert a.count(x) == b.count(y) == 1
                a = a.replace(x,y,1)
                closure = 1
            assert a.replace(b',)',b')') == b.replace(b',)',b')')
            target = changed/n
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(new)
            data['formatted/'+n] = new
            rows.append({'path':n,'directOldNewGitBytesExact':True,'closureBracesRemoved':closure,
                         'optionalTrailingCommaNet':b.count(b',)')-a.count(b',)')})
        def apply(reverse=False):
            command = ['git','apply','--no-index'] + (['--reverse'] if reverse else [])
            subprocess.run(command+['--check',str(patch)],cwd=changed,check=True)
            subprocess.run(command+[str(patch)],cwd=changed,check=True)
        apply(True)
        for n in paths:
            assert (changed/n).read_bytes() == git('show',PREFORMAT+':'+n)
        apply()
        for n in paths:
            assert (changed/n).read_bytes() == data['formatted/'+n]
    listed = {}
    for line in data['SHA256SUMS'].decode().splitlines():
        h,name = line.split('  ./',1)
        assert name not in listed and h == sha(data[name])
        listed[name] = h
    assert len(data) == 46 and len(listed) == 45 and set(listed) == set(data)-{'SHA256SUMS'}
    original_checked = False
    if original is not None:
        assert original.stat().st_size == 142699 and sha(original.read_bytes()) == ORIGINAL_SHA
        with zipfile.ZipFile(original) as z:
            assert z.testzip() is None and len(z.namelist()) == len(set(z.namelist())) == 46
            assert set(z.namelist()) == set(data)
            assert all(z.read(n) == b for n,b in data.items())
        original_checked = True
    return {'allExact': True, 'preformat': PREFORMAT, 'normalized': NORMALIZED, 'helper': HELPER,
            'verifiedOriginalZip': original_checked, 'provider': raw['provider'], 'entries': len(data),
            'manifestRows': len(listed), 'manifestSha256': MANIFEST_SHA, 'mapSha256': MAP_SHA,
            'patchSha256': PATCH_SHA, 'exits': exits, 'exactPatchReverseAndReapply':True,
            'rows':rows,
            'scope':'actual formatter evidence and exact byte comparison; reviewed whitespace, optional trailing commas and one single-expression closure bracing only; not product runtime'}

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('repo', type=pathlib.Path)
    ap.add_argument('raw', type=pathlib.Path)
    ap.add_argument('--original', type=pathlib.Path)
    args = ap.parse_args()
    print(json.dumps(audit(args.repo.resolve(), args.raw, args.original),indent=2))

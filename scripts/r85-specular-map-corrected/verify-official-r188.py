#!/usr/bin/env python3
"""Strict source-only official r188 identity and literal source contracts."""
import hashlib,json,sys,tarfile
from pathlib import Path
archive,pins=map(Path,sys.argv[1:])
r=json.loads(pins.read_bytes());sha=lambda b:hashlib.sha256(b).hexdigest()
data=archive.read_bytes()
assert {'bytes':len(data),'sha256':sha(data)}=={k:r['tar'][k] for k in ('bytes','sha256')}
with tarfile.open(archive,mode='r:gz') as t:
    meta=json.load(t.extractfile('package/package.json'));assert meta['name']=='three' and meta['version']=='0.188.0'
    for n,row in r['members'].items():
        m=t.getmember(n);assert m.isfile()
        b=t.extractfile(m).read();assert len(b)==row['bytes'] and sha(b)==row['sha256']
        lines=b.decode().splitlines()
        print(n, len(b), sha(b))
        for lo,hi in row['lineRanges']:
            assert 1<=lo<=hi<=len(lines)
            for index in range(lo-1,hi): print(f'{index+1:04d}: {lines[index]}')
print('R85_OFFICIAL_R188_SOURCE_ONLY_EXACT; no comparison timing or full BRDF claim')

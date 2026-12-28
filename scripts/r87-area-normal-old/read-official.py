#!/usr/bin/env python3
"""Exact pinned official source archive; no model or remote access here."""
import hashlib,io,json,pathlib,sys,tarfile
if not __debug__: raise RuntimeError('strict assertions required')
INNER={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{'bytes':len(b),'sha256':H(b)}
NEEDED=('package/package.json','package/src/Three.js','package/src/core/BufferGeometry.js',
        'package/src/core/BufferAttribute.js','package/src/math/Vector3.js','package/src/constants.js')
def read(raw,destination=None):
    assert R(raw)==INNER
    count=0;total=0;seen=set();pins={}
    if destination is not None:
        destination=pathlib.Path(destination);destination.mkdir(exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as tar:
        for m in tar:
            p=pathlib.PurePosixPath(m.name)
            assert p.parts and p.parts[0]=='package' and not p.is_absolute() and '..' not in p.parts and str(p)==m.name.rstrip('/')
            assert m.name not in seen and (m.isdir() or m.isfile())
            seen.add(m.name)
            count+=1
            assert count<=8192
            if m.isdir():
                if destination is not None: (destination/p).mkdir(parents=True,exist_ok=True)
                continue
            total+=m.size
            assert total<=256*1024*1024
            f=tar.extractfile(m);assert f is not None
            data=f.read();assert len(data)==m.size
            if m.name in NEEDED: pins[m.name]=R(data)
            if m.name=='package/package.json':
                assert json.loads(data)['version']=='0.188.0'
            if destination is not None:
                out=destination/p;out.parent.mkdir(parents=True,exist_ok=True)
                with out.open('xb') as fp:fp.write(data)
    assert set(pins)==set(NEEDED)
    return dict(revision='188',version='0.188.0',inner=INNER,tar_entries=count,total_regular_bytes=total,source_members=pins)
if __name__=='__main__':
    assert len(sys.argv)==3
    print(json.dumps(read(pathlib.Path(sys.argv[1]).read_bytes(),sys.argv[2]),sort_keys=True,indent=2))

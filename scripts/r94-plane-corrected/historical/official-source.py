#!/usr/bin/env python3
"""Verify one shared exact official tar and its source members, not another fetch."""
import hashlib,json,sys,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
PR=json.loads((HERE/'prior-r93-actual.json').read_bytes())
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def main():
    tar,tmp=Path(sys.argv[1]),Path(sys.argv[2]);p=info(tar.read_bytes());assert p==PR['officialTar']=={'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'}
    names=['package/package.json','package/build/three.core.js','package/build/three.module.js','package/src/math/Plane.js','package/src/math/Ray.js','package/src/math/Vector3.js'];rows={}
    with tarfile.open(tar,mode='r:gz')as t:
        for n in names:
            f=t.getmember(n);assert f.isfile();b=t.extractfile(f).read();assert b==(tmp/n).read_bytes();rows[n]=info(b)
            if n in PR['officialModules']:assert rows[n]==PR['officialModules'][n]
    assert json.loads((tmp/'package/package.json').read_bytes())['version']=='0.188.0'
    print(json.dumps({'scope':'ordinary represented Plane and forward/parallel noncoplanar Ray only','version':'0.188.0','revision':'188','tar':p,'modules':rows},indent=2,sort_keys=True))
if __name__=='__main__':main()

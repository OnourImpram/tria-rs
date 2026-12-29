#!/usr/bin/env python3
"""Exact one shared official r188 source archive and selected modules."""
import hashlib, json, sys, tarfile
from pathlib import Path
P=json.loads((Path(__file__).resolve().parent/'source-pins.json').read_bytes())
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
tar,tmp=Path(sys.argv[1]),Path(sys.argv[2]);assert info(tar.read_bytes())==P['officialTar']
rows={}
with tarfile.open(tar,'r:gz')as t:
    for n,v in P['officialModules'].items():
        f=t.getmember(n);assert f.isfile();b=t.extractfile(f).read()
        assert b==(tmp/n).read_bytes()and info(b)==v;rows[n]=v
assert json.loads((tmp/'package/package.json').read_bytes())['version']=='0.188.0'
print(json.dumps(dict(version='0.188.0',revision='188',tar=P['officialTar'],modules=rows,scope='selected ordinary uniform Catmull-Rom only'),sort_keys=True,indent=2))

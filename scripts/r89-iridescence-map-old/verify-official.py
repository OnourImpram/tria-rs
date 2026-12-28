#!/usr/bin/env python3
"""Exact shared official Three.js r188 texture-factor convention replay."""
import hashlib,json,base64,tarfile,pathlib,sys
p=pathlib.Path(__file__).resolve().parent
def h(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":h(b)}
rec=json.loads((p/'official-source.json').read_bytes());tar=pathlib.Path(sys.argv[1]);raw=tar.read_bytes()
assert rec['schema']=='tria-r89-three-r188-iridescence-data-convention-v1' and rec['referenceOnly'] is True and rec['noSpectralOrRenderedParityClaim'] is True
assert pair(raw)==rec['tar']=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
replay=bytearray()
with tarfile.open(tar,mode='r:gz') as t:
 for n,x in sorted(rec['files'].items()):
  matches=[v for v in t.getmembers() if v.name==n];assert len(matches)==1 and matches[0].isfile()
  b=t.extractfile(matches[0]).read();assert pair(b)==x['file']
  lo,hi=x['lines'];lines=b.splitlines(keepends=True);assert 1<=lo<=hi<=len(lines)
  s=b''.join(('%04d: '%i).encode()+lines[i-1] for i in range(lo,hi+1));assert pair(s)==x['numberedReplay']
  replay.extend(n.encode()+b'\n'+s)
expected=base64.b64decode((p/'official-source-replay.b64').read_bytes().strip(),validate=True)
assert len(rec['files'])==5 and bytes(replay)==expected and pair(replay)==rec['sourceReplay']
sys.stdout.buffer.write(replay)

#!/usr/bin/env python3
"""Read only the shared exact official source archive; compare literal transcript."""
import base64,hashlib,io,json,pathlib,sys,tarfile
P=pathlib.Path('scripts/r90-screen-absorption-corrected')
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{"bytes":len(b),"sha256":H(b)}
o=json.loads((P/'official-source.json').read_bytes());b=pathlib.Path(sys.argv[1]).read_bytes()
assert pair(b)=={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
assert pair(b)=={k:o['tar'][k] for k in ('bytes','sha256')}
assert len(o['files'])==3
with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as t:
 def read(n):
  m=[q for q in t.getmembers()if q.name==n];assert len(m)==1 and m[0].isfile();return t.extractfile(m[0]).read()
 p=json.loads(read('package/package.json'));assert p['name']=='three' and p['version']=='0.188.0'
 replay=bytearray()
 for n,row in sorted(o['files'].items()):
  raw=read(n);assert pair(raw)==row['file']
  lines=raw.splitlines(keepends=True);lo,hi=row['lines'];assert 1<=lo<=hi<=len(lines)
  numbered=b''.join(('%04d: '%i).encode()+lines[i-1]for i in range(lo,hi+1))
  assert pair(numbered)==row['numberedReplay']
  replay.extend(n.encode()+b'\n'+numbered)
assert pair(replay)==o['sourceReplay']
assert bytes(replay)==base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True)
sys.stdout.buffer.write(replay)

#!/usr/bin/env python3
"""Pin exact shared imported r188 tar and reconstruct five independent source excerpts."""
import base64,hashlib,json,pathlib,sys,tarfile
P=pathlib.Path('scripts/r91-diffuse-roughness-corrected')
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
pins=(P/'official-source.json').read_bytes()
assert pair(pins)=={"bytes":2967,"sha256":"19617b75974f96703b461e98aee02db3c8d92dd9c77a7c94b33ceb1d894ebe3d"}
q=json.loads(pins)
path=pathlib.Path(sys.argv[1]);assert path.is_file()and not path.is_symlink()
data=path.read_bytes();assert pair(data)=={k:q['tar'][k]for k in ('bytes','sha256')}
with tarfile.open(path,'r:gz')as t:
 def get(n):
  m=[x for x in t.getmembers()if x.name==n];assert len(m)==1 and m[0].isfile()
  return t.extractfile(m[0]).read()
 pkg=json.loads(get('package/package.json'));assert pkg['name']=='three' and pkg['version']=='0.188.0'
 out=b''
 for n,v in sorted(q['files'].items()):
  b=get(n);assert pair(b)==v['file'];ls=b.splitlines(keepends=True)
  replay=b''.join(f'{i:04d}: '.encode()+ls[i-1]for lo,hi in v['ranges']for i in range(lo,hi+1))
  assert pair(replay)==v['numberedReplay']
  out+=n.encode()+b'\n'+replay
assert pair(out)==q['sourceReplay'] and out==base64.b64decode((P/'official-source-replay.b64').read_bytes().strip(),validate=True)
sys.stdout.buffer.write(out)

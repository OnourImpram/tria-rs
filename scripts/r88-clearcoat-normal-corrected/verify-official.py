#!/usr/bin/env python3
"""Verify only actual shared official r188 source; not image parity."""
import base64,hashlib,json,sys,tarfile
from pathlib import Path
if not __debug__:raise RuntimeError('strict assertions required')
H=lambda b:hashlib.sha256(b).hexdigest()
here=Path(__file__).resolve().parent
pins=json.loads((here/'official-source.json').read_bytes())
tar=Path(sys.argv[1]);raw=tar.read_bytes()
assert len(raw)==pins['tar']['bytes']==4490394 and H(raw)==pins['tar']['sha256']=='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'
with tarfile.open(tar,'r:gz') as z:
 names=[m.name for m in z.getmembers()];assert len(names)==len(set(names))
 parts=[]
 for n,s in pins['members'].items():
  m=z.getmember(n);assert m.isfile()
  b=z.extractfile(m).read();assert len(b)==s['bytes'] and H(b)==s['sha256']
  text=b.decode().splitlines()
  for start,stop in s['ranges']:
   assert 1<=start<=stop<=len(text)
   parts.append(n+':'+str(start)+'-'+str(stop)+'\n'+'\n'.join(f'{i:04d}: {text[i-1]}' for i in range(start,stop+1))+'\n')
replay='\n'.join(parts).encode()
assert replay==base64.b64decode((here/'official-source-replay.b64').read_text().strip(),validate=True)
print(json.dumps({'schema':'tria-r88-official-source-replay-v1','tar':pins['tar'],'members':pins['members'],'replay':{'bytes':len(replay),'sha256':H(replay)},'literalSourceOnly':True},sort_keys=True,indent=2))

#!/usr/bin/env python3
"""Observe already authorized shared Three.js r188 source, never fetch or render."""
import hashlib,json,sys,tarfile
from pathlib import Path,PurePosixPath
h=lambda b:hashlib.sha256(b).hexdigest()
p=Path(sys.argv[1]);j=json.loads(Path(sys.argv[2]).read_bytes());b=p.read_bytes()
assert p.name=='three-0.188.0.tgz' and len(b)==j['tar']['bytes'] and h(b)==j['tar']['sha256']
with tarfile.open(p,'r:gz') as t:
 seen=set()
 for r in t:
  n=PurePosixPath(r.name)
  assert not n.is_absolute() and '..' not in n.parts and n.parts[0]=='package' and r.name not in seen and(r.isfile() or r.isdir())
  seen.add(r.name)
 package=json.load(t.extractfile('package/package.json'))
 assert package['name']=='three' and package['version']==j['tar']['version']
 for n,v in sorted(j['members'].items()):
  b=t.extractfile(n).read();assert len(b)==v['bytes'] and h(b)==v['sha256']
  print(n,len(b),h(b))
  lines=b.decode().splitlines()
  for x,y in v['lines']:
   for i in range(x,y+1):print(f'{i:04}: {lines[i-1]}')

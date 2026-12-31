#!/usr/bin/env python3
import hashlib,io,json,pathlib,sys,tarfile,zipfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
assert len(sys.argv)==4
D,F,E=map(Path,sys.argv[1:]); E.mkdir(parents=True,exist_ok=False)
O=json.loads((Path(__file__).resolve().parents[2]/'r105-studio-modifier-keys/accepted-origin.json').read_bytes())
def opened(p,key):
 b=p.read_bytes(); q=O[key]
 assert len(b)==q['bytes'] and H(b)==q['sha256']
 z=zipfile.ZipFile(io.BytesIO(b)); names=z.namelist()
 assert len(names)==len(set(names)) and z.testzip() is None
 assert all(not pathlib.PurePosixPath(n).is_absolute() and '..' not in pathlib.PurePosixPath(n).parts for n in names)
 return z
with opened(D,'deploymentArtifact') as z:
 assert z.namelist()==['artifact.tar']; b=z.read('artifact.tar')
 assert len(b)==O['deploymentTar']['bytes'] and H(b)==O['deploymentTar']['sha256']
 with tarfile.open(fileobj=io.BytesIO(b),mode='r:') as t:
  seen=set(); dirs=set(); files={}
  for m in t.getmembers():
   n=m.name; n=n.removeprefix('./'); p=pathlib.PurePosixPath(n)
   assert not p.is_absolute() and '..' not in p.parts and n not in seen
   seen.add(n)
   if m.isdir(): dirs.add(n.rstrip('/') or '.')
   else:
    assert m.isfile() and n in O['pagesFiles']
    d=t.extractfile(m).read(); assert {'bytes':len(d),'sha256':H(d)}==O['pagesFiles'][n]
    out=E/'pages'/n; out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(d); files[n]=H(d)
  assert len(seen)==43 and dirs==set(O['deploymentTar']['directories']) and set(files)==set(O['pagesFiles'])
with opened(F,'browserArtifact') as z:
 b=z.read('studio-pages.build.json'); assert {'bytes':len(b),'sha256':H(b)}==O['studio']['binding']; (E/'binding.json').write_bytes(b)
print('R105_ACCEPTED_PAGES_REUSE literal37 exact archive+binding')

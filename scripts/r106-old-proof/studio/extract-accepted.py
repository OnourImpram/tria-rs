import hashlib,io,json,pathlib,sys,tarfile,zipfile
from pathlib import Path
z,o,origin=map(Path,sys.argv[1:]);assert not o.exists(); data=z.read_bytes(); H=lambda b:hashlib.sha256(b).hexdigest(); d=json.loads(origin.read_bytes());p=d['deploymentArtifact']; assert len(data)==p['bytes'] and H(data)==p['sha256']; o.mkdir()
with zipfile.ZipFile(io.BytesIO(data)) as f:
 assert f.namelist()==['artifact.tar'] and f.testzip() is None; t=f.read('artifact.tar')
assert len(t)==d['deploymentTar']['bytes'] and H(t)==d['deploymentTar']['sha256']
with tarfile.open(fileobj=io.BytesIO(t),mode='r:*') as t:
 seen={}; dirs=[]
 for m in t.getmembers():
  n=m.name.removeprefix('./'); n=n or '.'; p=pathlib.PurePosixPath(n);assert not p.is_absolute() and '..' not in p.parts
  if m.isdir(): dirs.append(n); continue
  assert m.isfile() and n not in seen and n in d['pagesFiles']; b=t.extractfile(m).read(); seen[n]={'bytes':len(b),'sha256':H(b)}; assert seen[n]==d['pagesFiles'][n]; q=o/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
 assert seen==d['pagesFiles'] and sorted(dirs)==sorted(d['deploymentTar']['directories'])
print(json.dumps({'status':'PASS','members':len(seen),'artifact':d['deploymentArtifact'],'bytes':sum(v['bytes'] for v in seen.values())},sort_keys=True))

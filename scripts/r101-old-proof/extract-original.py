#!/usr/bin/env python3
import hashlib,io,json,pathlib,stat,sys,tarfile,zipfile
mode,src,dst=sys.argv[1:]; src=pathlib.Path(src); dst=pathlib.Path(dst)
PINS={'sdk':(32834949,'31361a447ea91a926c96bc17bfc48acc53c951942eaa97e920dc0f666cb680e9'),'studio':(2920309,'c47dcedd267f6f3f169312bdd9fa1e7181ac653fd231f1d031da1aefc8736642')}
def h(b):return hashlib.sha256(b).hexdigest()
assert (src.stat().st_size,h(src.read_bytes()))==PINS[mode]
with zipfile.ZipFile(src) as z:
 assert z.testzip() is None and len(set(z.namelist()))==len(z.namelist())
 if mode=='sdk':
  assert len(z.infolist())==315
  q=[x for x in z.infolist() if x.filename=='npm/tria-rs-web-1.0.0.tgz']; assert len(q)==1 and not q[0].is_dir()
  b=z.read(q[0]); assert (len(b),h(b))==(3438572,'5bbb8a3ceb93480582bdaf2401aab368acc1d2e58681f7c4222939e4afb0b2fe')
  with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as t:
   names=[x.name for x in t.getmembers()];assert len(names)==len(set(names))==70 and all(x.isfile() and x.name.startswith('package/') and '..' not in pathlib.PurePosixPath(x.name).parts for x in t.getmembers())
  dst.mkdir(parents=True,exist_ok=False); (dst/'tria-rs-web-1.0.0.tgz').write_bytes(b)
 else:
  assert z.namelist()==['artifact.tar']
  with tarfile.open(fileobj=io.BytesIO(z.read('artifact.tar')),mode='r:') as t:
   m=[x for x in t.getmembers() if x.name=='./studio/index.html'];assert len(m)==1 and m[0].isfile(); b=t.extractfile(m[0]).read()
  assert (len(b),h(b))==(3642633,'67bcd29e99a18e807ae15c323b8d8ccbbf92af6b9fa1d356353238e1ab185dd4')
  (dst/'studio').mkdir(parents=True,exist_ok=False);(dst/'studio/index.html').write_bytes(b)
print(json.dumps(dict(mode=mode,originalHash=PINS[mode][1],originalBytes=PINS[mode][0],selectedBytes=len(b),selectedSha256=h(b))))

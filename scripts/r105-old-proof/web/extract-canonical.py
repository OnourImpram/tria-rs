import hashlib,json,pathlib,sys,zipfile
from pathlib import Path
p,e=map(Path,sys.argv[1:]); assert e.is_dir()
b=p.read_bytes(); H=lambda b:hashlib.sha256(b).hexdigest()
assert len(b)==58700771 and H(b)=='429b649350bcb3f90865d3cf4cbe639271ec2a6e10d167e33cc7e7b0326c255c'
with zipfile.ZipFile(p) as z:
 ns=z.namelist(); assert len(ns)==len(set(ns))==1164 and z.testzip() is None
 assert all(not pathlib.PurePosixPath(n).is_absolute() and '..' not in pathlib.PurePosixPath(n).parts for n in ns)
 t=z.read('npm/tria-rs-web-1.0.0.tgz'); assert len(t)==3470665 and H(t)=='90dffe2710682bfcf469bd17b9083a566351b15bab89428432ced235b69665c1'
 (e/'canonical-old-main.tgz').write_bytes(t)
 report=z.read('npm/web-package-report.json'); (e/'original-web-package-report.json').write_bytes(report)
 (e/'canonical-origin.json').write_text(json.dumps({'main':'e962137a1b61ae4a4b923966d8e082dcef0f54ac','run':53035158841,'job':164220890755,'artifact':18360373040,'outerBytes':len(b),'outerSha':H(b),'crcMembers':len(ns),'tarBytes':len(t),'tarSha':H(t),'reportSha':H(report)},sort_keys=True,indent=2)+'\n')

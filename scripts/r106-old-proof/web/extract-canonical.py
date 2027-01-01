import hashlib,json,pathlib,sys,zipfile
from pathlib import Path
p,e=map(Path,sys.argv[1:]); assert e.is_dir()
b=p.read_bytes(); H=lambda b:hashlib.sha256(b).hexdigest()
assert len(b)==59819559 and H(b)=='06dc55a97c9a4f1192ff3624fa088bd313ff2708350384a89466c0bf2e7e57f6'
with zipfile.ZipFile(p) as z:
 ns=z.namelist(); assert len(ns)==len(set(ns))==1372 and z.testzip() is None
 assert all(not pathlib.PurePosixPath(n).is_absolute() and '..' not in pathlib.PurePosixPath(n).parts for n in ns)
 t=z.read('npm/tria-rs-web-1.0.0.tgz'); assert len(t)==3475164 and H(t)=='e9ab6f03fe168792dc5e54fdf36f4f33563b66bafb939d9768eaf3e2967ddfb0'
 (e/'canonical-old-main.tgz').write_bytes(t)
 report=z.read('npm/web-package-report.json'); assert H(report)=='48ca18b240d35a91ee20b15c7b23ebc5472f954eb76da8dcd0480104c657215e'; (e/'original-web-package-report.json').write_bytes(report)
 (e/'canonical-origin.json').write_text(json.dumps({'main':'827fcf19ead697b1dbd6f53f69fdf1b98658bb22','run':53061508727,'job':164307375307,'artifact':18370248687,'outerBytes':len(b),'outerSha':H(b),'crcMembers':len(ns),'tarBytes':len(t),'tarSha':H(t),'reportSha':H(report)},sort_keys=True,indent=2)+'\n')

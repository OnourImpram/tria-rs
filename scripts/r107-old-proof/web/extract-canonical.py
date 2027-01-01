import hashlib,json,pathlib,sys,zipfile
from pathlib import Path
p,e=map(Path,sys.argv[1:]); assert e.is_dir()
b=p.read_bytes(); H=lambda b:hashlib.sha256(b).hexdigest()
assert len(b)==60096368 and H(b)=='5cb332b1782b8fdd656ac258e8f3627f31c8cb1cdac564696470dab9d773dfe0'
with zipfile.ZipFile(p) as z:
 ns=z.namelist(); assert len(ns)==len(set(ns))==1715 and z.testzip() is None
 assert all(not pathlib.PurePosixPath(n).is_absolute() and '..' not in pathlib.PurePosixPath(n).parts for n in ns)
 t=z.read('npm/tria-rs-web-1.0.0.tgz'); assert len(t)==3480653 and H(t)=='a7976ba5e3aecf23c6b56cbc1abd3155e50fc41e995ce061310a95c86b24ce47'
 (e/'canonical-old-main.tgz').write_bytes(t)
 report=z.read('npm/web-package-report.json'); assert H(report)=='79cca2d5f474129cc5ffcfadcd28dedbb1db7c74319a2e8f8515f9341bbbc299'; (e/'original-web-package-report.json').write_bytes(report)
 (e/'canonical-origin.json').write_text(json.dumps({'main':'0e579d037f6efdcce8376e1d4838f16261943333','run':53081204535,'job':164371116714,'artifact':18378308918,'outerBytes':len(b),'outerSha':H(b),'crcMembers':len(ns),'tarBytes':len(t),'tarSha':H(t),'reportSha':H(report)},sort_keys=True,indent=2)+'\n')

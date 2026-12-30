import hashlib,io,json,stat,subprocess,sys,tarfile,zipfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
root=Path(sys.argv[1]).resolve();p=Path(sys.argv[2]).resolve();out=Path(sys.argv[3]).resolve()
main="cbb08792f5fd235deb08765d616d39da9b6d7da5";tree="17cec5b0d434d328a4d15879d3483603a9ee7715"
git=lambda *a:subprocess.check_output(["git","-C",str(root),*a]).decode().strip()
assert git("rev-parse","HEAD")==main and git("rev-parse","HEAD^{tree}")==tree and not git("status","--porcelain","--untracked-files=no")
raw=p.read_bytes();assert len(raw)==11483058 and H(raw)=="66e192d3ef4009fe5609bef1ffbb486b306f6a7b4d49aa7d78aa9512b29d1d59"
out.mkdir(parents=True,exist_ok=False)
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 names=z.namelist();assert len(names)==len(set(names))==166 and z.testzip() is None
 assert all(not n.startswith("/") and ".." not in PurePosixPath(n).parts and not n.endswith("/") and stat.S_IFMT(z.getinfo(n).external_attr>>16) in (0,stat.S_IFREG) for n in names)
 pick={"npm/tria-rs-web-1.0.0.tgz":"tria-rs-web-1.0.0.tgz","Tria-Studio.html":"Tria-Studio.html","Tria-Studio.html.build.json":"Tria-Studio.html.build.json"}
 result={}
 for src,dst in pick.items():
  b=z.read(src);(out/dst).write_bytes(b);result[dst]={"bytes":len(b),"sha256":H(b)}
 assert result["tria-rs-web-1.0.0.tgz"]=={"bytes":3431853,"sha256":"b3ff93942d1b7a667040a2938a24379b58bced2dd5b9c5618940321ffb35bb34"}
 assert result["Tria-Studio.html"]["sha256"]=="f044dda37d0d9699ee9bc114350d9f73b828c65f8d901d692a82387db2024af2"
 assert result["Tria-Studio.html.build.json"]["sha256"]=="21484141d16fd9af3813bc648ad8b972db01a4c30581c647f87106485d93b586"
 (out/"original-producer-receipt.json").write_bytes(z.read("r99-targeted-maintenance/producer-receipt.json"))
with tarfile.open(out/"tria-rs-web-1.0.0.tgz","r:gz") as t:
 ms=t.getmembers();assert len(ms)==len(set(m.name for m in ms))==70
 assert all(m.isfile() and m.name.startswith("package/") and ".." not in PurePosixPath(m.name).parts for m in ms)
 # Independently join every included authored path and generated WASM byte to immutable main.
 authored=0
 for m in ms:
  n=m.name.removeprefix("package/");path="packages/tria-web/"+n
  if n.startswith("dist/"):continue
  b=t.extractfile(m).read()
  assert (root/path).is_file() and H((root/path).read_bytes())==H(b),path
  authored+=1
 assert authored==40
# Validate actual Studio binding directly from clean source before any lane patch.
sys.path.insert(0,str(root/"scripts"))
from artifact_inputs import verify_binding
from package import project, validate_studio
from web_sources import verify_current
names={n for n,_ in project(root)}
w=verify_current(root,names,require_tracked=True)
j=json.loads((out/"Tria-Studio.html.build.json").read_bytes())
verify_binding(root,names,"studio",j,{"dist/Tria-Studio.html":out/"Tria-Studio.html"})
assert validate_studio(out/"Tria-Studio.html")==j["embedded_wasm_sha256"]
assert len(j["inputs"]["files"])==328 and j["inputs"]["sha256"]=="560645200d4d157448310decca82ca6ffd10da0902bde6b5197af11436229cfa"
assert len(w["inputs"]["files"])==438 and w["inputs"]["sha256"]=="131b9c2ba74b154c22d7db5e13419dd78f6a0804db6a8325eab464395ba7d1d0"
result["original-producer-receipt.json"]={"bytes":(out/"original-producer-receipt.json").stat().st_size,"sha256":H((out/"original-producer-receipt.json").read_bytes())}
manifest={"schema":"r100-original-accepted-r99-producer-v1","sourceCommit":main,"sourceTree":tree,"origin":{"run":52830746115,"artifact":18273224053,"sha256":H(raw),"bytes":len(raw)},"inputs":{"web":w["inputs"]["sha256"],"studio":j["inputs"]["sha256"]},"members":result,"authoredTarMembers":authored,"scope":"authenticated original producer only; no new build or test result"}
(out/"PRODUCER.json").write_text(json.dumps(manifest,indent=2)+"\n")
print(json.dumps(manifest,indent=2))

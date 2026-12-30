#!/usr/bin/env python3
"""R99 main targeted continuation: original producer binding and transport receipt."""
import hashlib,io,json,os,stat,subprocess,sys,tarfile,zipfile
from pathlib import Path
ROOT=Path.cwd().resolve()
sys.path.insert(0,str(ROOT/"scripts"))
from package import project, validate_studio
from artifact_inputs import verify_binding
from web_sources import verify_current
from verify_bundle import safe
MAIN="cbb08792f5fd235deb08765d616d39da9b6d7da5"
TREE="17cec5b0d434d328a4d15879d3483603a9ee7715"
ORIGINAL_SHA="fd0b9fd8146493a5c1bd34b2d0300f06b3d6dde403755dd9cbc778790930faae"
NPM_SHA="b3ff93942d1b7a667040a2938a24379b58bced2dd5b9c5618940321ffb35bb34"
STUDIO_SHA="f044dda37d0d9699ee9bc114350d9f73b828c65f8d901d692a82387db2024af2"
STUDIO_RECORD_SHA="21484141d16fd9af3813bc648ad8b972db01a4c30581c647f87106485d93b586"
PATCH_SHA="caca16d06efaa2a807d9a0d8432ba27e97c43fc5619abcd8ecbeda54aad1146b"
OLD_LOG_SHA="a77903e318c8e19b5f65bf83508824875832ba9efaf2e818305bd26d8336fab4"
OVERLAY={
 "scripts/npm_consumer.py":"b057b17d4a6d6dbb89ec4dfa193e61b908deaa1cd6789abcf2340cb7f7f0630d",
 "scripts/test_release_quality.py":"4cc5f51e56c1408d95aebb68bf97b5601601841a28f5655cd7d82a7b69ec2868",
 "scripts/r99-branch-transport-preload.mjs":"5dcccc1962c239b17791697843ae6bd2ccb772ff94480ce7c5e7ad6909d02b9a",
 "scripts/r99_branch_transport.py":"5244cdd1dfeb50f98ad95592c3f036d1aeda14b726ac801bd1fb97fde496d000",
}
DIST=ROOT/"dist"
RECEIPTS=DIST/"r99-targeted-maintenance"
def sha(x):return hashlib.sha256(x).hexdigest()
def record(x):return {"bytes":len(x),"sha256":sha(x)}
def git(*args):return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()
def require(ok,why):
 if not ok:raise ValueError(why)
def write_new(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 require(path.resolve()==path and not path.is_symlink(),"unsafe output")
 with path.open("xb") as f:f.write(data)
def json_new(path,data):write_new(path,(json.dumps(data,indent=2,sort_keys=True)+"\n").encode())
def readbound():
 names={n for n,_ in project(ROOT)}
 web=verify_current(ROOT,names,require_tracked=True)
 require(len(web["inputs"]["files"])==438 and web["inputs"]["sha256"]=="131b9c2ba74b154c22d7db5e13419dd78f6a0804db6a8325eab464395ba7d1d0","original Web binding")
 studio=DIST/"Tria-Studio.html";side=DIST/"Tria-Studio.html.build.json"
 require(sha(studio.read_bytes())==STUDIO_SHA and sha(side.read_bytes())==STUDIO_RECORD_SHA,"immutable original Studio producer")
 j=json.loads(side.read_bytes())
 verify_binding(ROOT,names,"studio",j,{"dist/Tria-Studio.html":studio})
 require(len(j["inputs"]["files"])==328 and j["inputs"]["sha256"]=="560645200d4d157448310decca82ca6ffd10da0902bde6b5197af11436229cfa","original Studio binding")
 require(validate_studio(studio)==j["embedded_wasm_sha256"],"embedded Studio Wasm exact")
 return dict(web=web["inputs"]["sha256"],studio=j["inputs"]["sha256"],studioHtml=record(studio.read_bytes()),studioBinding=record(side.read_bytes()))
def clean():
 require(git("rev-parse","HEAD")==MAIN and git("rev-parse","HEAD^{tree}")==TREE,"exact main source")
 require(git("status","--porcelain","--untracked-files=no")=="","tracked main worktree modified")
def prepare(original,control):
 clean()
 b=original.read_bytes()
 require(len(b)==27328440 and sha(b)==ORIGINAL_SHA,"original provider artifact hash")
 require(not DIST.exists() and not (ROOT/"packages/tria-web/dist").exists(),"fresh product outputs")
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  entries=z.namelist();require(len(entries)==len(set(entries))==157,"exact original member count")
  require(all(safe(n)==n for n in entries),"strict ZIP path")
  require(all(not i.is_dir() and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) for i in z.infolist()),"regular original members")
  require(z.read("r74-display-capture/checkout.txt").decode().split()==[MAIN,TREE],"original run identity")
  require("npm/web-package-report.json" not in entries,"do not accept failed original package report")
  for name,expected in (("Tria-Studio.html",STUDIO_SHA),("Tria-Studio.html.build.json",STUDIO_RECORD_SHA)):
   raw=z.read(name);require(sha(raw)==expected,"original producer bytes")
   write_new(DIST/name,raw)
  canonical=z.read("npm/tria-rs-web-1.0.0.tgz")
  require(len(canonical)==3431853 and sha(canonical)==NPM_SHA,"original canonical package")
  with tarfile.open(fileobj=io.BytesIO(canonical),mode="r:gz") as t:
   members=t.getmembers()
   require(len(members)==70 and len({i.name for i in members})==70,"canonical exact member count")
   require(all(i.isfile() and i.name.startswith("package/") and safe(i.name.removeprefix("package/"))==i.name.removeprefix("package/") for i in members),"canonical regular safe paths")
   built=[i for i in members if i.name.startswith("package/dist/")]
   names=["asset-transport","controls","engine","gpu","images","index","models","options","types","views"]
   require({i.name for i in built}=={"package/dist/"+n+s for n in names for s in (".js",".js.map",".d.ts")},"exact 30 existing compiled TS products")
   ts={}
   for i in built:
    raw=t.extractfile(i).read();p=i.name.removeprefix("package/")
    write_new(ROOT/"packages/tria-web"/p,raw);ts[p]=record(raw)
 q=readbound()
 proof=control/"scripts/r99-targeted-maintenance/transport.patch"
 require(sha(proof.read_bytes())==PATCH_SHA,"exact independently reviewed transport patch")
 control_git=lambda *a:subprocess.check_output(["git","-C",str(control),*a],text=True).strip()
 json_new(RECEIPTS/"producer-receipt.json",{
  "source":{"commit":MAIN,"tree":TREE},"control":{"commit":control_git("rev-parse","HEAD"),"tree":control_git("rev-parse","HEAD^{tree}")},
  "original":{"run":52824997757,"job":163519997726,"artifact":18274120084,"artifactBytes":len(b),"artifactSha256":sha(b),"decodedProviderLogSha256":OLD_LOG_SHA},
  "mainOriginalGraphicsStatus":"failed package transport; earlier valid evidence retained separately",
  "reused":{"bindings":q,"canonicalNpm":record(canonical),"localCompiledTypeScript":ts},"transportPatchSha256":PATCH_SHA,
 })
def overlay():
 require(git("rev-parse","HEAD")==MAIN and git("rev-parse","HEAD^{tree}")==TREE,"exact product HEAD")
 require(git("diff","--name-only").splitlines()==["scripts/npm_consumer.py","scripts/test_release_quality.py"],"only two modified tracked scripts")
 for p,h in OVERLAY.items():require(sha((ROOT/p).read_bytes())==h,"overlay file bytes "+p)
 q=readbound()
 json_new(RECEIPTS/"overlay-receipt.json",{"modifiedForSinglePackageInvocation":OVERLAY,"bindingsUnchanged":q})
def verify_transport_witness(w, records_dir):
 from r99_branch_transport import records,verify_tap
 from npm_consumer import static_branch_glb_observation
 t=dict(w["transport"])
 tap=t.pop("tapStdout");require(record(tap["decodedStdout"].encode())=={"bytes":tap["bytes"],"sha256":tap["sha256"]},"actual TAP output binding")
 verify_tap(tap["decodedStdout"],0)
 markers,actual=records(records_dir,w["installedFixtureSha256"],OVERLAY["scripts/r99-branch-transport-preload.mjs"])
 require(t==actual and len(actual["records"])==33,"34 originals including one child worker")
 actual_witness=static_branch_glb_observation(tap["decodedStdout"],"tap",file_markers=markers)
 require(all(w[k]==v for k,v in actual_witness.items()),"exact frozen verifier result")
 require(w["markerRowsSha256"]=="4740a025fbab9d666cddc744f52c449b3389cce64060c36a9a136fa819670e8e" and w["rawPhysicalMarkerSha256"]=="20693f55ed29495baefb1e0d1879f3f692e16941f9d405d69961cf6164776f65" and w["allEightExact"] and w["physicalMarkerRows"]==25 and w["tests"]==8,"retained prior exact raw witnesses")
 return {"rawFiles":34,"logicalRows":8,"physicalRows":25,"actualEightTapPassed":True,"markerRowsSha256":w["markerRowsSha256"],"rawPhysicalMarkerSha256":w["rawPhysicalMarkerSha256"],"readerSha256":actual["readerSha256"],"tap":record(tap["decodedStdout"].encode())}
def transport():
 p=DIST/"npm/web-package-report.json";raw=p.read_bytes();r=json.loads(raw)
 canonical=(DIST/"npm/tria-rs-web-1.0.0.tgz").read_bytes()
 require(record(canonical)=={"bytes":3431853,"sha256":NPM_SHA} and r["archiveBytes"]==len(canonical) and r["archiveSha256"]==NPM_SHA,"new canonical package byte-identical to original")
 witness=verify_transport_witness(r["staticBranchGlbWitness"],DIST/"npm/r99-static-branch-transport")
 json_new(RECEIPTS/"transport-receipt.json",{"actualPackageReport":record(raw),"canonicalNpm":record(canonical),**witness})
def final():
 clean()
 require(not (ROOT/"scripts/r99-branch-transport-preload.mjs").exists() and not (ROOT/"scripts/r99_branch_transport.py").exists(),"overlay removed")
 q=readbound()
 reloaded=json.loads((RECEIPTS/"producer-receipt.json").read_bytes())
 for p,expected in reloaded["reused"]["localCompiledTypeScript"].items():
  require(record((ROOT/"packages/tria-web"/p).read_bytes())==expected,"reused TS immutable")
 require(record((DIST/"npm/tria-rs-web-1.0.0.tgz").read_bytes())==reloaded["reused"]["canonicalNpm"],"canonical unchanged after remaining jobs")
 r=json.loads((DIST/"r72-first-local-glb/receipt.json").read_bytes())
 require(r["source"]=={"commit":MAIN,"tree":TREE} and r["targetPassed"] and r["inventoryBefore"]==r["inventoryAfter"] and r["installedMembers"]==70 and len(r["previewSuccess"])==4 and len(r["denials"])==8,"clean-room exact product source/complete receipt")
 benchmark=json.loads((DIST/"benchmark-web-smoke.json").read_bytes())
 require(benchmark["sourceRevision"]==MAIN and not benchmark["trackedStatus"] and len(benchmark["workloads"])==6 and all(len(w["trials"])==2 and all(x["passes"]==10 for x in w["trials"]) for w in benchmark["workloads"]),"benchmark exact product source/full actual workload")
 require(json.loads((DIST/"web-sdk-feature-status.json").read_bytes())=={"webgpu_exit":0,"webgl2_exit":0},"actual remaining feature gates")
 json_new(RECEIPTS/"final-receipt.json",{"source":{"commit":MAIN,"tree":TREE},"cleanAfterOverlay":True,"bindings":q,"originalProducerAssetUnchanged":True,"freshDistribution":record((DIST/"tria-rs-source.zip").read_bytes()),"scope":"exact R99 main targeted continuation after original graphics package transport failure; original run remains failure"})
if __name__=="__main__":
 a=sys.argv[1]
 if a=="prepare":prepare(Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve())
 elif a=="overlay":overlay()
 elif a=="transport":transport()
 elif a=="final":final()
 else:raise ValueError("unknown mode")

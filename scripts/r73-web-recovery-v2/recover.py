#!/usr/bin/env python3
"""R73 helper-only recovery: exact V1 actual Web/Studio evidence; only missing source TS and strict join."""
import argparse,hashlib,io,json,os,re,shutil,subprocess,sys,tarfile,tempfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:{"bytes":len(b),"sha256":H(b)}
canon=lambda o:(json.dumps(o,indent=2,sort_keys=True)+"\n").encode()
def need(v,m):
 if not v:raise ValueError(m)
def unique(rows):
 d={}
 for k,v in rows:need(k not in d,"duplicate JSON key");d[k]=v
 return d
load=lambda b:json.loads(b,object_pairs_hook=unique)
SOURCE="b1047254ed17639074ad47a3ed8b97ddc547c6cb";TREE="7d4739e9fc502775976f703417cb003490c5f341"
PRODUCER="f3fa506fd72749f389a6fa69165db368f6e29993";PT="05d88f395893523de49bb9ed1849ca767973625d"
BASE="35883656d2d52ea254f0543942811adbe2f772d0"
RUN=52001480408;JOB=160782515476;ART=17933505377
ORIG={"bytes":5551783,"sha256":"3e54b1753933938daee839e0296360dd002300920c863830ca74bc3ce783517d"}
MANIFEST={"bytes":9311,"sha256":"a54570dba4caf8c0fbc5e00c5c4120b3e1274e12f9a4bfd5960852421ae9f001"}
STUDIO={"bytes":49725,"sha256":"9906be6e4f0afbe9c6bd0846f997ef9918501718880f73b5576dfd84cc24983b"}
STUDIO_FULL_INDEPENDENT={"bytes":51808,"sha256":"a76af243a39cbaaf0f1443b97f867320559c81a4a3f348d2672f3d9a595ce08d"}
OLD_ADAPT=(11088,"dde8fd9cf81a7fdc40a2b1b10fe5c7282710ec0f206fc11820e80b6ff62623cc")
CURRENT_ADAPT=(11025,"814222059ef4f8c773c40ff80f387c0d88dd1d755d72840d9cd9f6d7c5083bce")
PREFIX="dist/r73-combined-fresh-web/";WASM="packages/tria-web/wasm/"
def safe(n):return n and not PurePosixPath(n).is_absolute() and "\\" not in n and all(x not in ("",".","..") for x in n.split("/"))
def git(root,*args):return subprocess.check_output(["git","-C",str(root),*args])
def inventory(folder):
 rows={}
 for p in sorted(folder.rglob("*")):
  need(not p.is_symlink(),"unsafe input path")
  if p.is_file():
   n=p.relative_to(folder).as_posix();need(safe(n),"safe evidence path");rows[n]=M(p.read_bytes())
  else:need(p.is_dir(),"nonregular evidence")
 return rows
def origin(root,original):
 b=(root/"scripts/r73-web-recovery-v2/original-members.json").read_bytes();need(M(b)==MANIFEST,"exact immutable V1 member manifest")
 expected=load(b);need(len(expected)==57 and inventory(original)==expected,"every exact original cross-run member")
 need(git(root,"rev-parse","HEAD^","HEAD~1^{tree}").decode().splitlines()==[SOURCE,TREE],"exact current recovery normalized lineage")
 need(git(root,"rev-parse",PRODUCER+"^{tree}",PRODUCER+"^",PRODUCER+"~1^{tree}").decode().splitlines()==[PT,SOURCE,TREE],"exact original producer direct lineage")
 need((original/PREFIX/"checkout.txt").read_bytes()==(PRODUCER+"\n").encode(),"actual original checkout")
 studio=(root/"scripts/r73-web-recovery-v2/studio-independent.json").read_bytes();need(M(studio)==STUDIO,"exact independent Studio actual receipt")
 sr=load(studio);p=sr["provider"];h=sr["host"]
 need(sr["sourceIndependentReceipt"]==STUDIO_FULL_INDEPENDENT and "fileId" not in p and sr["noExternal"] is True,"exact independent prior Studio receipt pin and public evidence only")
 need(sr["allExact"] and sr["normalizedNativeAndBrowserExits0"] and sr["frozenGuardReplayByteExact"] and len(sr["completePriorDirectNative10"])==10 and len(sr["completePriorDirectBrowser66"])==66 and len(sr["fullDirect16JsonAnd32NonuniformRGBA"])==16 and len(sr["healthyPngs"])==2 and sr["noJsControls"]==2 and sr["manifestRows"]==104 and sr["fullArtifactMemberCount"]==105 and p["artifact"]==17933150923 and p["run"]==RUN and p["job"]==JOB and p["head"]==PRODUCER and p["tree"]==PT and p["observerOutcome"]==p["uploadOutcome"]=="success" and p["original"]=={"bytes":9928793,"sha256":"b1d59c1aaffc7b872a3c29229e7f1496d24a52a52c2e9c4f4367b855b1e40ceb"} and h["buildCommit"]==SOURCE and h["buildTree"]==TREE and len(sr["studioInputs"]["files"])==223 and sr["studioInputs"]["sha256"]=="9b730564af642a53f807dc3e8269712a9749ef762c7c35056aa882990220d9df","separate same-host original Studio verified exact")
 for n,d in sr["studioInputs"]["files"].items():need(H(git(root,"show",SOURCE+":"+n))==d==H(git(root,"show",PRODUCER+":"+n)),"original Studio exact direct source input "+n)
 return expected,{"source":SOURCE,"sourceTree":TREE,"producer":{"run":RUN,"job":JOB,"head":PRODUCER,"tree":PT,"artifact":ART,"original":ORIG,"members":57,"memberManifest":MANIFEST},"studioOriginalProof":STUDIO_FULL_INDEPENDENT,"studioPublicEvidence":STUDIO,"studioProvider":p,"recoveryHead":git(root,"rev-parse","HEAD").decode().strip(),"recoveryTree":git(root,"rev-parse","HEAD^{tree}").decode().strip(),"mode":"immutable V1 actual source/installed/Studio outputs; missing source types and final strict replay only"}
def checked_package(root,original):
 w=original/WASM;binding=load((w/"BUILD_BINDING.json").read_bytes());i=binding["inputs"]["files"];o=binding["outputs"]
 need(binding["mode"]=="fresh_build" and len(i)==273 and len(o)==11 and binding["inputs"]["sha256"]=="888ab5f5acb54ed451e0c90da7158ce9a73a617679ec0ee39d6ceadc30c99b11","actual original fresh bound source")
 for n,d in i.items():need(H(git(root,"show",SOURCE+":"+n))==d==H(git(root,"show",PRODUCER+":"+n))==H((root/n).read_bytes()),"exact original/current source input "+n)
 for n,d in o.items():need(H((original/n).read_bytes() if n.startswith(WASM) else (root/n).read_bytes())==d,"exact original bound output "+n)
 need((w/"SOURCES.sha256").read_bytes()=="".join(f"{d}  {n}\n" for n,d in sorted({**i,**o}.items())).encode(),"actual original exact 284-row binding")
 out=original/PREFIX;r=load((out/"npm/web-package-report.json").read_bytes());ar=(out/"npm/tria-rs-web-1.0.0.tgz").read_bytes()
 need(r["archiveBytes"]==len(ar) and r["archiveSha256"]==H(ar),"exact original actual canonical package")
 files={}
 with tarfile.open(fileobj=io.BytesIO(ar),mode="r:gz") as tar:
  for q in tar:
   need(q.isfile() and safe(q.name) and q.name.startswith("package/"),"safe exact canonical regular member")
   n=q.name.removeprefix("package/");need(n not in files,"unique exact member");files[n]=tar.extractfile(q).read();need(len(files[n])==q.size,"exact member size")
 need(len(files)==70 and len(set(n.casefold() for n in files))==70 and [{"path":n,**M(b)} for n,b in sorted(files.items())]==r["files"] and sum(map(len,files.values()))==r["unpackedBytes"],"actual all70 exact")
 for n,b in files.items():
  if n.startswith("dist/"):continue
  dest="packages/tria-web/"+n
  need(b==((original/dest).read_bytes() if dest.startswith(WASM) else git(root,"show",SOURCE+":"+dest)),"exact original packed source/output "+n)
 for n in ("gpu-clippy.exit","gpu-clippy-tee.exit","sdk.exit","sdk-tee.exit","npm-consumer.exit","npm-consumer-tee.exit","affine-source.exit"):
  need((out/n).read_bytes()==b"0\n","exact V1 genuine actual host success "+n)
 return files,r,binding
def prepare(root,original,recovery):
 expected,j=origin(root,original);files,r,b=checked_package(root,original)
 need(not git(root,"status","--porcelain","--untracked-files=all"),"clean direct recovery before staging")
 out=root/PREFIX;need(not out.exists() and not (root/"packages/tria-web/dist").exists() and not recovery.exists(),"fresh recovery paths")
 recovery.mkdir(parents=True)
 (recovery/"origin.json").write_bytes(canon(j));(recovery/"original-members.json").write_bytes((root/"scripts/r73-web-recovery-v2/original-members.json").read_bytes())
 # Restore verified producer bytes in isolated host working tree, never generate.
 shutil.copytree(original/PREFIX,out)
 for p in sorted((original/WASM).iterdir()):
  n=WASM+p.name;need(git(root,"show","HEAD:"+n)==git(root,"show",BASE+":"+n),"exact old generated HEAD pre-recovery "+n);(root/n).write_bytes(p.read_bytes())
 for n,b0 in files.items():
  if n.startswith("dist/"):
   p=root/"packages/tria-web"/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b0)
 need(inventory(original)==expected,"read-only cross-run original unchanged")
 print("Actual original exact prepared: 273 inputs, 11 outputs, 70 package members, 57 original files; no fresh build.")
def join(root,original,recovery):
 expected,j=origin(root,original);files,r,binding=checked_package(root,original)
 out=root/PREFIX;f=out/"manual-morph";old_f=original/PREFIX/"manual-morph"
 need(inventory(f)==inventory(old_f),"all original incomplete scoped evidence literal intact before recovery")
 need(load((f/"summary.json").read_bytes())=={"classification":"inconclusive","error":"exact corrected canonical installed witness and both strict resolution receipts","lane":"web","type":"ValueError"},"explicit original failed helper retained")
 (recovery/"original-manual-morph-summary.json").write_bytes((f/"summary.json").read_bytes())
 (recovery/"original-manual-morph-manifest.json").write_bytes((f/"manifest.json").read_bytes())
 helper=root/"scripts/r73-sdk-manual-morph-corrected/r73-manual-morph-corrected-proof.py"
 v={"__name__":"recovery_helper"};exec(compile(helper.read_bytes(),str(helper),"exec"),v)
 need(v["OLD_INSTALLED"]==OLD_ADAPT and v["INSTALLED"]==CURRENT_ADAPT,"strict old vs current route pin separation")
 guard=root/v["GUARD"];g={"__name__":"guard"};exec(compile(guard.read_bytes(),str(guard),"exec"),g)
 for n,(sz,sha) in v["OLD_RECEIPTS"].items():need(M((f/("old-"+n+".receipt.json")).read_bytes())=={"bytes":sz,"sha256":sha},"exact original old raw guard "+n)
 prior_s=load((f/"old-source.receipt.json").read_bytes());prior_i=load((f/"old-installed.receipt.json").read_bytes())
 # Existing genuine current focused tests were executed in V1. Reclassify
 # their immutable raw receipts; never re-execute tests or rewrite their bytes.
 d=v["guard_receipt"](f,"source",g,"node","green",prior_s);i=g["node"]((f/"installed.stdout").read_bytes(),0,"green",prior_i)
 need(v["canonical"](d)==(f/"source.receipt.json").read_bytes() and v["canonical"](i)==(f/"installed.receipt.json").read_bytes(),"exact existing immutable V1 actual source and installed receipts")
 need(d["witnesses"]==i["witnesses"] and d["controls"]==i["controls"],"actual current old-gold exact")
 w=r["manualMorphWeightsWitness"];want={"sourceFixtureSha256":v["PINS"][v["FIXTURE"]][1],"installedFixtureSha256":CURRENT_ADAPT[1],"literalReplacements":6,"inverseExact":True,"tests":5,"cases":i["witnesses"],"ownedSnapshot":True,"assetOnly":True,"manualCurrentPose":True,"authoredRestAndClipsRetained":True,"invalidJsRawCalls":0,"disposedRawCalls":0,"types":{"fixtureSha256":v["PINS"][v["TYPES"]][1],"resolutions":["Bundler","NodeNext"]}}
 need(canon(w)==canon(want),"precisely corrected canonical package route pin and actual five-case witness")
 fixture=(root/v["FIXTURE"]).read_bytes();repls=((b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),(b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),(b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),(b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'))
 adapted=fixture
 for x,y in repls:need(adapted.count(x)==1 and adapted.count(y)==0,"exact canonical literal");adapted=adapted.replace(x,y)
 inverse=adapted
 for x,y in reversed(repls):need(inverse.count(y)==1,"exact canonical inverse");inverse=inverse.replace(y,x)
 need(inverse==fixture and (len(adapted),H(adapted))==CURRENT_ADAPT,"canonical adaptation exact inverse independently proved")
 raw=(out/"npm-consumer.log").read_bytes()
 need((f/"installed.stdout").read_bytes()==v["extract_tap"](raw,g["MARKER"].encode()) and (f/"canonical-consumer.exit").read_bytes()==(out/"npm-consumer.exit").read_bytes()==b"0\n","immutable canonical actual TAP and successful exit")
 for res in ("Bundler","NodeNext"):need(raw.splitlines().count(("Packed strict declarations passed: "+res).encode())==1,"actual original canonical strict mode")
 # Only the previously unexecuted source declaration modes run in recovery.
 need(not any(p.name.startswith("source-types-") for p in f.iterdir()),"original source type modes absent")
 compiler=root/"packages/tria-web/node_modules/typescript/bin/tsc"
 rc,cv,ce=v["capture"](f,"typescript-version",["node",compiler,"--version"],root)
 need(rc==0 and cv==b"Version 6.0.2\n" and ce==b"","actual pinned recovery compiler")
 st={}
 with tempfile.TemporaryDirectory(prefix="r73-recovery-source-types-") as tmp:
  for module,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
   cfg={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":res,"strict":True,"skipLibCheck":False,"noEmit":True,"types":[],"lib":["ES2022","DOM"],"allowImportingTsExtensions":True,"paths":{"@tria-rs/web":[str(root/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(root/"packages/tria-web/src/gpu.ts")]}}, "files":[str(root/v["TYPES"])]}
   p=Path(tmp)/(res+".json");p.write_bytes(canon(cfg));(f/("source-types-"+res+".json")).write_bytes(p.read_bytes())
   n="source-types-"+res;v["capture"](f,n,["node",compiler,"--project",p,"--pretty","false"],root)
   st[res]=v["guard_receipt"](f,n,g,"types","green");(f/(n+".receipt.json")).write_bytes(canon(st[res]))
 (f/"manual-morph-join.json").write_bytes(canon({"source":d,"installed":i,"currentCanonicalWitness":w,"priorExactControls":True,"allFiveCases":True,"strictModes":["Bundler","NodeNext"],"strictSource":st}))
 # Recovered derivative, not a replacement of the original failed proof.
 (f/"summary.json").write_bytes(canon({"classification":"no_gap_observed","lane":"web"}));(f/"manifest.json").unlink();v["manifest"](f)
 for n,m in inventory(old_f).items():
  if n in ("summary.json","manifest.json"):continue
  need(M((f/n).read_bytes())==m,"immutable V1 old/current raw "+n)
 need(inventory(original)==expected,"cross-run original remains literal byte exact after recovery")
 (recovery/"source-types-joined.json").write_bytes(canon({"classification":"R73 original actual current source/installed scope and only missing strict source modes recovered","originalSummary":M((old_f/"summary.json").read_bytes()),"originalManifest":M((old_f/"manifest.json").read_bytes()),"oldAdaptation":{"bytes":OLD_ADAPT[0],"sha256":OLD_ADAPT[1]},"canonicalAdaptation":{"bytes":CURRENT_ADAPT[0],"sha256":CURRENT_ADAPT[1]},"sourceRaw":M((old_f/"source.stdout").read_bytes()),"installedRaw":M((old_f/"installed.stdout").read_bytes()),"sourceTypes":st,"compiler":M(cv),"actualSourceTypeExecutions":2,"newWasmBuilds":0,"newStudioBuilds":0,"newSdkTests":0,"newPackageBuilds":0,"allExact":True}))
 print("Actual missing source strict types Bundler and NodeNext passed; original source/installed actual unchanged.")
def seal(root,original,recovery):
 expected,j=origin(root,original);files,r,b=checked_package(root,original);out=root/PREFIX
 need((recovery/"strict-post.exit").read_bytes()==b"0\n","actual strict final recovery post gate")
 strict=load((out/"strict-receipt.json").read_bytes());need(strict["allExact"] and strict["inputCount"]==273 and strict["outputCount"]==11 and strict["sdkTests"]==629 and strict["installedTests"]==261 and strict["installedTapBlocks"]==35 and strict["installedTypeFixtures"]==28 and strict["retainedWitnesses"]==36 and strict["packageMembers"]==70 and len(strict["lessons"])==9,"complete strict final actual join")
 need(strict["bindingSha256"]==H((original/WASM/"BUILD_BINDING.json").read_bytes()) and strict["archiveSha256"]==r["archiveSha256"] and strict["reportSha256"]==H((original/PREFIX/"npm/web-package-report.json").read_bytes()),"strict final actual producer bytes exact")
 for n,m in expected.items():
  if n.startswith(WASM):need(M((root/n).read_bytes())==m,"all ten original generated bytes retained")
 for n,b0 in files.items():need((root/"packages/tria-web"/n).read_bytes()==b0,"all70 canonical bytes retained after recovery")
 need(inventory(original)==expected,"original provider extracted bytes never changed")
 joined={"classification":"R73 complete current-source original actual Web+Studio proof with corrected helper-only route and missing source TS recovery; no rebuild or re-execution","origin":j,"strictReceipt":M((out/"strict-receipt.json").read_bytes()),"sourceTypeReceipt":M((recovery/"source-types-joined.json").read_bytes()),"actualSourceTypeExecutions":2,"originalAll57Exact":True,"originalGeneratedAll10Exact":True,"originalCanonical70Exact":True,"actualStudioOriginalIndependentlyExact":True,"strictAllExact":True,"allExact":True}
 (recovery/"recovery-joined.json").write_bytes(canon(joined))
 (recovery/"SHA256SUMS").write_text("".join(f"{m['sha256']}  {n}\n" for n,m in inventory(recovery).items()))
 print(json.dumps(joined,sort_keys=True))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=["prepare","join","seal"]);p.add_argument("--repo",type=Path,required=True);p.add_argument("--original",type=Path,required=True);p.add_argument("--recovery",type=Path,required=True);a=p.parse_args()
 globals()[a.mode](a.repo.resolve(),a.original.resolve(),a.recovery.resolve())
if __name__=="__main__":main()

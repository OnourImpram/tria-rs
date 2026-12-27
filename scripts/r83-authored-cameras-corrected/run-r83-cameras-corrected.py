#!/usr/bin/env python3
"""R83 authored camera corrected actual native and one shared fresh Web proof; no extra Web build/pack/install."""
import argparse, hashlib, io, json, re, runpy, subprocess, tarfile
from pathlib import Path, PurePosixPath
HERE=Path(__file__).resolve().parent
GUARD="scripts/verify-r83-authored-cameras.py"
FIXTURE="packages/tria-web/test/r83-authored-cameras.test.mjs"
TYPES="packages/tria-web/test/r83-authored-cameras.types.ts"
WITNESS="authoredCamerasWitness"
BASE="db331d60c9483d7e58698197f5a393886e9b0063"
BT="29486d0027e82ad7bc3ec615d67f7d008941165d"
V1="16c5be4bb5ec6ef36ccb8675ccd9a4e5926bec9c"
V1T="f4c2fd6d9562c9ee51864cf72d5561f8472cb006"
TEST="058af78723d7b598d5ed876f7de982ce379d6c7d"
TT="564061d55ce91c1477032f71eb716df5b9a01478"
def need(ok,msg):
 if not ok:raise ValueError(msg)
def pair(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def unique(rows):
 d={}
 for k,v in rows:need(k not in d,"duplicate JSON key "+k);d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,obj):
 need(not p.exists(),"never overwrite evidence "+str(p));p.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,v,n):return git(r,"show",v+":"+n)
def source(a,e):
 p=load((HERE/"source-pins.json").read_bytes());old=load((HERE/"old-map.json").read_bytes());r=a.repo
 need(pair((HERE/"old-map.json").read_bytes())==p["oldMap"],"exact admitted independent old map")
 names=("HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}","HEAD~3","HEAD~3^{tree}","HEAD~4","HEAD~4^{tree}","HEAD~5","HEAD~5^{tree}")
 head,ht,doc,dt,norm,nt,pre,pt,test,tt,base,bt=git(r,"rev-parse",*names).decode().splitlines()
 need((doc,dt,norm,nt,pre,pt,test,tt,base,bt)==(p["docSource"],p["docSourceTree"],p["normalized"],p["normalizedTree"],p["preformat"],p["preformatTree"],TEST,TT,BASE,BT),"exact V2 docs-only/normalized/preformat/V2 canonical/main ancestry")
 readme=p["docOnlyDelta"]["path"];need(readme=="packages/tria-web/README.md" and git(r,"diff","--name-only",norm,doc).decode().splitlines()==[readme],"exact sole V2 README repair")
 for version,side in ((norm,"before"),(doc,"after")):
  b=direct(r,version,readme);need(dict(**pair(b),gitBlob=git(r,"rev-parse",version+":"+readme).decode().strip())==p["docOnlyDelta"][side],"actual exact README-only repair "+side)
 for v,parent in ((head,doc),(doc,norm),(norm,pre),(pre,test),(test,base),(V1,base)):
  need(git(r,"show","-s","--format=%P",v).decode().split()==[parent],"sole ancestry "+v)
 need(git(r,"rev-parse",V1+"^{tree}").decode().strip()==V1T,"exact admitted V1 sibling tree")
 for n,v in p["files"].items():
  b=(r/n).read_bytes();need(pair(b)=={k:v[k]for k in ("bytes","sha256")} and b==direct(r,doc,n)==direct(r,head,n) and git(r,"rev-parse",doc+":"+n).decode().strip()==v["gitBlob"],"exact V2 owner source closure "+n)
  if n!=readme:need(b==direct(r,norm,n),"exact V1 compiled owner input retained "+n)
 for n,v in p["oldFixtures"].items():
  b=direct(r,test,n);need(b==direct(r,V1,n) and pair(b)=={k:v[k]for k in ("bytes","sha256")} and git(r,"rev-parse",test+":"+n).decode().strip()==v["gitBlob"],"all7 genuine old unchanged V1→V2 "+n)
 for n in p["unchangedParserAndReferencePaths"]:
  need(direct(r,norm,n)==direct(r,base,n),"retained native parser/reference "+n)
 if a.lane=="native":need(not git(r,"status","--porcelain","--untracked-files=all"),"native clean exact helper")
 dump(e/"source-pin.json",dict(helper=head,helperTree=ht,docSource=doc,docSourceTree=dt,normalized=norm,normalizedTree=nt,preformat=pre,preformatTree=pt,test=test,testTree=tt,base=base,baseTree=bt,pins=pair((HERE/"source-pins.json").read_bytes()),oldMap=p["oldMap"],files=p["files"],docOnlyDelta=p["docOnlyDelta"],previousWebV1=pair(json.dumps(p["previousWebV1"],sort_keys=True,separators=(",",":")).encode())))
 return p,old
def capture(e,n,cmd,cwd):
 cmd=[str(v)for v in cmd];p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
 for k,b in (("stdout",p.stdout),("stderr",p.stderr),("exit",f"{p.returncode}\n".encode())):(e/(n+"."+k)).write_bytes(b)
 dump(e/(n+".command.json"),dict(argv=cmd,cwd=str(cwd),exit=p.returncode));return p.returncode,p.stdout,p.stderr
def receipt(e,n,row,result):
 rc,b,s=result;row.update(stdout=pair(b),stderr=pair(s),exitFile=pair((e/(n+".exit")).read_bytes()));dump(e/(n+".receipt.json"),row);return row
def native(a,e,g,old):
 for n,cmd,pre in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
  rc,b,s=capture(e,n,cmd,a.repo);need(rc==0 and not s and b.startswith(pre),"exact actual Rust tool")
 observed={};retained={}
 for profile in ("debug","release"):
  cmd=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features","--features","assets"]
  if profile=="release":cmd+=["--release"]
  n="native-assets-"+profile;result=capture(e,n,cmd+["r83_camera_native_","--","--show-output","--test-threads=1"],a.repo);rc,b,s=result
  need(not re.search(r"^error",s.decode(),re.M),"actual native no compiler error")
  r=g["native"](b.decode(),rc,"corrected");receipt(e,n,r,result)
  healthy=old["nativeHealthy"];need(r["passed"]==5 and sorted(k for k in r["markers"] if k.startswith("healthy="))==healthy["markers"] and r["wire"]==healthy["wire"] and r["packet"] is not None,"two exact old native controls + three real corrected tests and complete packet")
  sem={k:r[k]for k in ("passed","markers","wire","packet")}
  if observed:need(sem==next(iter(observed.values())),"exact corrected all raw semantics between profiles")
  observed[profile]=sem
  for target,control in old["retainedNative"].items():
   cmd2=["cargo","test","--locked","-p",control["crate"],"--all-features","--test",target]
   if profile=="release":cmd2+=["--release"]
   n=profile+"-"+target;rc,b,s=capture(e,n,cmd2+["--","--show-output","--test-threads=1"],a.repo);text=b.decode()
   names=re.findall(r"^test (.+) \.\.\. ok$",text,re.M)
   sem=dict(passed=len(names),names=names,markers=[x for x in text.splitlines()if x.startswith("R67_CAMERA_")])
   need(rc==0 and not re.search(r"^error",s.decode(),re.M) and re.findall(r"^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",text,re.M)==[str(control["semantic"]["passed"])] and sem==control["semantic"],"exact actual preexisting native camera target "+target)
   dump(e/(n+".receipt.json"),dict(semantic=sem,stdout=pair(b),stderr=pair(s),exit=rc));retained[n]=sem
 need(not git(a.repo,"status","--porcelain","--untracked-files=all"),"scope exact checkout clean")
 dump(e/"native-join.json",dict(allExact=True,assetProfiles=2,correctedEach=5,retainedHealthyEach=2,retainedPriorEach=23,semantics=observed,retainedNative=retained,priorNativeReceipt=old["nativeReceipt"],priorNodeReceipt=old["nodeReceipt"],priorOfficialReceipt=old["officialReceipt"],priorOfficialRows=old["officialRows"]))
def previous_web(a,e,g,p):
 f=a.prior_v1/"dist/r83-combined-fresh-web";v=p["previousWebV1"]
 need(f.is_dir(),"one shared V1 immutable original already materialized")
 for n,info in v["files"].items():need(pair((f/n).read_bytes())==info,"exact immutable failed V1 actual member "+n)
 need(not (f/"strict-receipt.json").exists() and not (f/"authored-cameras/authored-cameras-join.json").exists(),"V1 never completed global/focused strict")
 need(load((f/"authored-cameras/summary.json").read_bytes())==v["ownerSummary"] and v["ownerSummary"]==dict(classification="inconclusive",lane="web",errorType="ValueError",error="shared actual green exit sdk.exit"),"exact original V1 owner failure")
 need((f/"sdk.exit").read_bytes()==b"1\n" and (f/"sdk-tee.exit").read_bytes()==(f/"npm-consumer.exit").read_bytes()==(f/"npm-consumer-tee.exit").read_bytes()==b"0\n","actual V1 SDK failed/consumer green")
 s=(f/"sdk.log").read_text();c=(f/"npm-consumer.log").read_text()
 need(re.findall(r"^ℹ tests (\d+)$",s,re.M)==["761"] and re.findall(r"^ℹ pass (\d+)$",s,re.M)==["760"] and re.findall(r"^ℹ fail (\d+)$",s,re.M)==["1"],"exact original actual 760/761")
 need(re.findall(r"^✖ (.+?) \([\d.]+ms\)$",s,re.M)==["every TypeScript block of the README compiles"]*2 and "Cannot find name 'panelNode'" in s,"sole original README TS2552 failure retained")
 w=load((f/"npm/web-package-report.json").read_bytes())[WITNESS]
 blocks=[m.group()for m in re.finditer(r"(?ms)^TAP version 13\n.*?^# duration_ms [\d.]+\n",c)if "# R83_CAM_WEB " in m.group()]
 need(len(blocks)==1,"exact original actual V1 packed author fixture")
 packed=g["web"](blocks[0],0,"corrected")
 need(w==v["canonicalWitness"] and w["cases"]==g["marker_json"](s,"R83_CAM_WEB")==packed["markers"] and w["packet"]==g["web_packet"](s,"corrected")==packed["packet"],"complete original actual V1 scoped camera runtime exact")
 need(c.count("Packed strict declarations passed: Bundler")==c.count("Packed strict declarations passed: NodeNext")==1,"actual V1 installed strict both")
 dump(e/"prior-web-v1.json",dict(allExact=True,historicalFailureRetained=True,original=v["original"],rawJobLog=v["rawJobLog"],receipt=v["independentPartialReceipt"],ownerSummary=v["ownerSummary"],files=v["files"],canonicalWitness=w,strictInstalled=v["strictInstalled"],ownerFocusedSourceStrictExecuted=False,globalStrictExecuted=False))
 return w
def web(a,e,g,p,old):
 prior_witness=previous_web(a,e,g,p)
 f=a.fresh_dir;need(f and f.is_dir(),"one existing canonical fresh Web directory")
 sdk=f/"sdk.log";cons=f/"npm-consumer.log";arc=f/"npm/tria-rs-web-1.0.0.tgz";rep=f/"npm/web-package-report.json";emit=f/"sdk-emission.json"
 for n in ("sdk.exit","sdk-tee.exit","npm-consumer.exit","npm-consumer-tee.exit"):need((f/n).read_bytes()==b"0\n","shared actual green exit "+n)
 sdkraw=sdk.read_bytes();consraw=cons.read_bytes();s=sdkraw.decode();c=consraw.decode()
 need("\x1b" not in s and "\x1b" not in c,"exact uncolored actual logs")
 markers=g["marker_json"](s,"R83_CAM_WEB");packet=g["web_packet"](s,"corrected")
 titles=[n for n,_ in g["HEALTHY_WEB"]]+[n for n,_,_ in g["DESIRED_WEB"]]
 passed=re.findall(r"(?m)^\s*✔ (.+?)(?: \([\d.]+ms\))?$",s)
 need(len(markers)==8 and all(passed.count(t)==1 for t in titles),"eight actual named source SDK spec passes")
 need(not any(t.lstrip().startswith(("✖ ","not ok ")) and "R83 "in t for t in s.splitlines()),"no source R83 gap or other failure")
 blocks=[m.group()for m in re.finditer(r"(?ms)^TAP version 13\n.*?^# duration_ms [\d.]+\n",c)if "# R83_CAM_WEB " in m.group()]
 need(len(blocks)==1,"one exact actual packed authored-camera TAP")
 tap=blocks[0].encode();(e/"installed.tap").write_bytes(tap);r=g["web"](tap.decode(),0,"corrected");dump(e/"installed.receipt.json",r)
 need(markers==r["markers"] and packet==r["packet"] and markers[:2]==old["webHealthy"] and r["healthy"]==2 and r["intentionalMissing"]==0,"exact actual source/installed raw packet and healthy control")
 dump(e/"source.markers.json",markers);dump(e/"source.packet.json",packet);(e/"source.passes.txt").write_text("\n".join(titles)+"\n")
 report=load(rep.read_bytes());w=report[WITNESS]
 expected=dict(sourceFixtureSha256=pair((a.repo/FIXTURE).read_bytes())["sha256"],installedFixtureSha256=old["installedFixtureSha"],literalReplacements=6,inverseExact=True,tests=8,cases=markers,packet=packet,authoredMetadataOnly=True,sourceBindingGenerationChecked=True,queryCap=2097152,recordCap=16384,nameByteCap=1048576,baseNotAssets=True,retainedOldReferenceExact=True,types=dict(fixtureSha256=pair((a.repo/TYPES).read_bytes())["sha256"],resolutions=["Bundler","NodeNext"]))
 need(w==expected==prior_witness,"exact canonical packed witness and retained literal V1 scoped camera evidence, no second package")
 need(c.count("Packed strict declarations passed: Bundler")==c.count("Packed strict declarations passed: NodeNext")==1,"both actual installed strict modes")
 need(len([k for k in report if k.endswith("Witness")])==54 and len([k for k,v in report.items()if k.endswith("Witness")and "types"in v])==45,"all current canonical54/45")
 archive=arc.read_bytes();emission=emit.read_bytes();need(report["archiveSha256"]==pair(archive)["sha256"] and report["archiveBytes"]==len(archive),"canonical archive report exact")
 files={}
 with tarfile.open(fileobj=io.BytesIO(archive),mode="r:gz")as t:
  for m in t:
   n=m.name.removeprefix("package/");need(m.isfile() and m.name.startswith("package/") and n not in files and not PurePosixPath(n).is_absolute() and "\\"not in n and all(x not in ("",".","..")for x in n.split("/")),"safe canonical member");files[n]=t.extractfile(m).read()
 need(len(files)==len({n.casefold()for n in files})==70 and report["files"]==[dict(path=n,**pair(b))for n,b in sorted(files.items())],"all70 exact canonical package files")
 for n,b in files.items():
  if not n.startswith("dist/"):need(b==(a.repo/"packages/tria-web"/n).read_bytes(),"canonical source/output "+n)
  else:need(pair(b)["sha256"]==load(emission)["outputHashes"][n],"same exact canonical emission "+n)
 need(b"model_authored_camera_snapshot" not in files["wasm/tria_wasm.d.ts"] and re.search(rb"(?m)^\s*model_authored_camera_snapshot\(id: number, max_bytes: number\): Uint8Array;",files["wasm/tria_wasm_gpu.d.ts"])is not None,"asset-only additive raw binding")
 compiler=a.compiler_dir/"node_modules/typescript/bin/tsc";need(compiler.is_file(),"same already installed compiler")
 rc,b,t=capture(e,"typescript-version",["node",compiler,"--version"],a.repo);need(rc==0 and not t and b==b"Version 6.0.2\n","actual pinned TypeScript")
 for mode,res in (("ESNext","Bundler"),("NodeNext","NodeNext")):
  cfg=dict(compilerOptions=dict(target="ES2022",module=mode,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=["ES2022","DOM"],allowImportingTsExtensions=True,paths={"@tria-rs/web":[str(a.repo/"packages/tria-web/src/index.ts")],"@tria-rs/web/gpu":[str(a.repo/"packages/tria-web/src/gpu.ts")]}),files=[str(a.repo/TYPES)])
  n="source-type-"+res;q=e/(n+".json");dump(q,cfg);result=capture(e,n,["node",compiler,"--project",q,"--pretty","false"],a.repo);rc,b,t=result
  need(not t,"actual corrected strict stderr empty");row=g["types"](b.decode(),rc,"corrected");receipt(e,n,row,result)
 dump(e/"authored-cameras-join.json",dict(allExact=True,allEightCases=True,priorExactControls=True,sourceMarkers=markers,installedMarkers=markers,sourcePacket=packet,installedPacket=packet,canonicalWitness=w,strictModes=["Bundler","NodeNext"],sourceStrictModes=["Bundler","NodeNext"],installedStrictModes=["Bundler","NodeNext"],sdkLog=pair(sdkraw),consumerLog=pair(consraw),archive=pair(archive),report=pair(rep.read_bytes()),emission=pair(emission),priorNativeReceipt=old["nativeReceipt"],priorNodeReceipt=old["nodeReceipt"],priorOfficialReceipt=old["officialReceipt"],priorOfficialRows=old["officialRows"],priorFailedWebV1=pair((e/"prior-web-v1.json").read_bytes()),priorV1FailureRetained=True))
def main():
 p=argparse.ArgumentParser();p.add_argument("--lane",choices=("web",),required=True)
 for n in ("repo","out","fresh-dir","compiler-dir","prior-v1"):p.add_argument("--"+n,type=Path,required=True)
 a=p.parse_args()
 for n in ("repo","out","fresh_dir","compiler_dir","prior_v1"):
  v=getattr(a,n)
  if v is not None:setattr(a,n,v.resolve())
 need(not a.out.exists(),"new scoped evidence directory");a.out.mkdir(parents=True);rc=1
 try:
  pins,old=source(a,a.out);g=runpy.run_path(str(a.repo/GUARD))
  if a.lane=="native":native(a,a.out,g,old)
  else:web(a,a.out,g,pins,old)
  dump(a.out/"summary.json",dict(classification="no_gap_observed",lane=a.lane,failedGuards=[]));rc=0
 except Exception as x:dump(a.out/"summary.json",dict(classification="inconclusive",lane=a.lane,errorType=type(x).__name__,error=str(x)))
 finally:dump(a.out/"manifest.json",dict(files={q.relative_to(a.out).as_posix():pair(q.read_bytes())for q in sorted(a.out.rglob("*"))if q.is_file() and q.name!="manifest.json"}))
 print((a.out/"summary.json").read_text(),end="");raise SystemExit(rc)
if __name__=="__main__":main()

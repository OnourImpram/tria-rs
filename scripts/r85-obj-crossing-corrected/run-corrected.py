#!/usr/bin/env python3
"""R85 corrected OBJ native and shared actual fresh SDK owner evidence; no duplicate package/compile in Web lane."""
import argparse,hashlib,json,re,subprocess,sys,tarfile
from pathlib import Path,PurePosixPath
HERE=Path(__file__).resolve().parent
BASE="457442ffcc8a72b912d4af3f8e7e06dae65bce15"
BASE_TREE="1655d5948d62fb8326de259f311009637efb0588"
CANONICAL="e00dd0023de51a1d83e3312cd6192a28834837be"
CANONICAL_TREE="417aad37655f39eddec0a234da9860e6936208c7"
GUARD="scripts/verify-r85-obj-crossing.py"
def need(v,msg):
 if not v:raise ValueError(msg)
def H(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {"bytes":len(b),"sha256":H(b)}
def literal(b,p):return pair(b)=={k:p[k] for k in ("bytes","sha256")}
def exact(b,p):return (len(b),H(b))==tuple(p)
def canon(o):return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def unique(rows):
 d={}
 for k,v in rows:
  need(k not in d,"duplicate JSON "+k);d[k]=v
 return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def dump(p,v):
 need(not p.exists(),"never overwrite evidence "+str(p));p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def inventory_git(r,rev):return set(git(r,"ls-tree","-r","--name-only",rev).decode().splitlines())
def capture(e,n,cmd,cwd):
 cmd=[str(v)for v in cmd]
 try:p=subprocess.run(cmd,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);rc,b,s=p.returncode,p.stdout,p.stderr
 except OSError as x:rc,b,s=127,b"",str(x).encode()
 for ext,data in (("stdout",b),("stderr",s),("exit",(str(rc)+"\n").encode())):
  f=e/(n+"."+ext);need(not f.exists(),"immutable raw output");f.write_bytes(data)
 dump(e/(n+".command.json"),dict(argv=cmd,cwd=str(cwd),exit=rc))
 return rc,b,s
def classify(e,n,fn,z,*args):
 rc,b,s=z
 row=fn(b.decode(),s.decode(),rc,*args)
 dump(e/(n+".receipt.json"),{"semantic":row,"stdout":pair(b),"stderr":pair(s),"exitFile":pair((e/(n+".exit")).read_bytes())})
 return row
def retained_native(e,n,z,ret):
 rc,b,s=z;text=b.decode();names=sorted(re.findall(r"(?m)^test (.+) \.\.\. ok$",text))
 need(rc==0 and not re.search(r"(?m)^error",s.decode())and names==ret["names"]and re.findall(r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored;",text)==[str(len(names))],"all exact named retained native "+n)
 markers=sorted(line for line in text.splitlines()if ret["marker"]and line.startswith(ret["marker"]))
 need(not ret["marker"]or len(markers)>0,"actual retained raw markers "+n)
 # R65 and R68 used underscore-delimited source markers, never "R65 "/"R68 ".
 # The V1 raw R65 case actually passed but its incorrect marker prefix aborted
 # before R68 and release. Require all exact R65 V1 rows, and exact source-
 # defined R68 role/case cardinality, before accepting either retained lane.
 if ret["marker"]=="R65_MTL_CPU_":
  need(markers==['R65_MTL_CPU_EXACT glb_bytes=5584 four_emissive_slots=true transform_exact=true workers_exact=true rgba_depth_exact=true', 'R65_MTL_CPU_PRIOR coverage=2400 white_diff=2400 endpoints_exact=true workers_exact=true glb_exact=true', 'R65_MTL_CPU_TARGET old=false selected=true coverage=2400 baked_diff=0 plain_diff=2400 depth_exact=true', 'R65_MTL_CPU_ZERO coverage=2400 no_factor_promotion=true rgba_depth_exact=true glb_exact=true'],"all four literal actual retained R65 native markers "+n)
 if ret["marker"]=="R68_NORM_":
  roles=[x.split()[0]for x in markers]
  need(len(markers)==7 and {k:roles.count(k)for k in set(roles)}=={"R68_NORM_AXIS":2,"R68_NORM_CPU_PRIOR":1,"R68_NORM_CPU":3,"R68_NORM_STAGE_LIMIT":1},"exact seven source-defined retained R68 native marker roles "+n)
  need({x.split()[1]for x in markers if x.startswith("R68_NORM_AXIS ")}=={"case=identity","case=reflected"} and all("linear=true analytic_center=true depth_exact=true rgba=" in x for x in markers if x.startswith("R68_NORM_AXIS ")),"both retained R68 analytic axes "+n)
  need({x.split()[1]for x in markers if x.startswith("R68_NORM_CPU ")}=={"case=plain","case=triplet","case=reflected"} and all("old=false selected=true" in x and "desired_diff=0" in x and x.endswith("workers_exact=true glb_exact=true") for x in markers if x.startswith("R68_NORM_CPU ")),"all three retained selected R68 CPU cases "+n)
  need(any(re.fullmatch(r"R68_NORM_CPU_PRIOR coverage=[1-9][0-9]* plain_exact=true glb_exact=true",x)for x in markers) and "R68_NORM_STAGE_LIMIT old=false selected=true byte_boundary=true missing_boundary=true" in markers,"retained R68 plain and exact stage limits "+n)
 if ret["package"]=="tria-wasm":need(len(markers)==5,"all 5 retained R74 raw native markers")
 row=dict(passed=len(names),names=names,markers=markers)
 dump(e/(n+".receipt.json"),dict(semantic=row,stdout=pair(b),stderr=pair(s),exitFile=pair((e/(n+".exit")).read_bytes())))
 return row


def lineage(a,e):
 p=load((HERE/"source-pins.json").read_bytes());r=a.repo
 h,ht,n,nt,pre,pt,can,ct,base,bt=git(r,"rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD^1^{tree}","HEAD~2","HEAD~2^{tree}","HEAD~3","HEAD~3^{tree}","HEAD~4","HEAD~4^{tree}").decode().splitlines()
 need((n,nt,pre,pt,can,ct,base,bt)==(p["normalized"],p["normalizedTree"],p["preformat"],p["preformatTree"],CANONICAL,CANONICAL_TREE,BASE,BASE_TREE),"exact corrected direct lineage")
 need((a.normalized,a.normalized_tree)==(n,nt) and p["canonical"]==can and p["canonicalTree"]==ct and p["base"]==base and p["baseTree"]==bt and re.fullmatch("[0-9a-f]{64}",p["formatReceipt"]),"exact canonical/formatter pins")
 for child,parent in ((h,n),(n,pre),(pre,can),(can,base)):
  need(git(r,"show","-s","--format=%P",child).decode().split()==[parent],"single-parent corrected lineage")
 status=git(r,"status","--porcelain","--untracked-files=normal").decode().splitlines()
 if a.lane=="native":need(not status,"clean native source helper checkout")
 else:
  generated={"packages/tria-web/wasm/"+name for name in ("BUILD_BINDING.json","SOURCES.sha256","tria_wasm.d.ts","tria_wasm.js","tria_wasm_bg.wasm","tria_wasm_bg.wasm.d.ts","tria_wasm_gpu.d.ts","tria_wasm_gpu.js","tria_wasm_gpu_bg.wasm","tria_wasm_gpu_bg.wasm.d.ts")}
  need(all(row.startswith(" M ")and row[3:]in generated for row in status),"only exact unstaged same-host generated Web files may differ")
 dump(e/"checkout-status.json",status)
 need(isinstance(p["sourceClosure"],dict) and len(p["sourceClosure"])>=20 and isinstance(p["formatOnlyTestPaths"],list),"bound exact corrected source map")
 for path,row in p["sourceClosure"].items():
  b=direct(r,n,path);need(pair(b)=={k:row[k] for k in ("bytes","sha256")} and direct(r,h,path)==b==(r/path).read_bytes(),"exact current direct product path "+path)
  need(git(r,"rev-parse",n+":"+path).decode().strip()==row["blob"],"normalized Git blob "+path)
 actual_test_delta=[]
 for path,row in p["frozenTestFiles"].items():
  early=direct(r,can,path);need(literal(early,row["after"]),"frozen V2 owner fixture "+path)
  need(early==direct(r,pre,path),"no preformat edit to frozen owner fixture "+path)
  if early!=direct(r,n,path):actual_test_delta.append(path)
  need(path in p["sourceClosure"],"bound current owner fixture")
 need(sorted(actual_test_delta)==p["formatOnlyTestPaths"],"only independently admitted formatter fixture bytes")
 for name,ret in p["retainedNative"].items():
  for path,v in (ret.get("paths")or{ret["path"]:ret["file"]}).items():
   old=direct(r,BASE,path);need(literal(old,v) and old==direct(r,can,path)==direct(r,pre,path)==direct(r,n,path),"all retained old source unchanged "+name+"/"+path)
 prior=load((HERE/"prior-actual.json").read_bytes())
 need(prior["v1"]["nativeFailure"]["classification"]=="inconclusive" and prior["v1"]["nativeFailure"]["error"]=="actual retained raw markers debug-retained-r65_mtl_emissive_map" and prior["v1"]["independent"]=={"bytes":539629,"sha256":"9e0844a0efc13b7b88540fbc564a10a9838906b3cb23e8f8fb5b1f946c51eff0"} and prior["v2"]["independent"]=={"bytes":527752,"sha256":"5cf5587fbea6ff1df1a756f75cf27d4f1be24303b9e49531a8a74096a7f95f29"} and prior["v2"]["canonical"]==can and prior["v2"]["canonicalTree"]==ct,"exact separate V1 failure and V2 full actual old pins")
 dump(e/"source-pin.json",dict(head=h,tree=ht,normalized=n,normalizedTree=nt,preformat=pre,preformatTree=pt,canonical=can,canonicalTree=ct,base=base,baseTree=bt,sourcePins=pair((HERE/"source-pins.json").read_bytes()),priorActual=pair((HERE/"prior-actual.json").read_bytes()),closure=p["sourceClosure"],formatOnlyTestPaths=actual_test_delta))
 dump(e/"prior-actual.json",prior)
 g={"__name__":"r85_corrected_obj_guard"};exec(compile((r/GUARD).read_bytes(),GUARD,"exec"),g)
 need(g["analytic"]()==prior["oracle"],"immutable independent integer and literal source oracle")
 return p,prior,g

def native(a,e,p,prior,g):
 for name,cmd,prefix in (("rustc",["rustc","-vV"],b"rustc 1.101.0 "),("cargo",["cargo","--version"],b"cargo 1.101.0 ")):
  rc,b,s=capture(e,name,cmd,a.repo);need(rc==0 and b.startswith(prefix)and not s,"actual pinned Rust")
 profiles={}
 for profile in ("debug","release"):
  flags=[]if profile=="debug"else["--release"];observed=["--","--nocapture","--test-threads=1"];kept=["--","--show-output","--test-threads=1"]
  rootcmd=["cargo","test","--locked","-p","tria","--test","r85_obj_proper_crossing",*flags]
  wasmcmd=["cargo","test","--locked","--manifest-path","crates/tria-wasm/Cargo.toml","--lib","--no-default-features","--features","assets",*flags]
  n="native-"+profile+"-crossing";root=classify(e,n,g["native"],capture(e,n,rootcmd+observed,a.repo),"corrected")
  n="raw-"+profile+"-crossing";raw=classify(e,n,g["raw"],capture(e,n,wasmcmd+["r85_obj_raw_"]+observed,a.repo),"corrected")
  need(root["passed"]==6 and root["failed"]==0 and len(root["markers"])==17 and raw["passed"]==2 and raw["failed"]==0 and len(raw["markers"])==3,"all six root and two raw current")
  need(H(canon(sorted(root["healthy"])))==prior["native"]["healthyRootSha256"] and H(canon(raw["healthy"]))==prior["native"]["healthyRawSha256"],"all actual old healthy meshes, sidecar wire, complete CPU/GLB retained")
  ret={}
  for key,definition in p["retainedNative"].items():
   cmd=wasmcmd+[key]if definition["package"]=="tria-wasm"else["cargo","test","--locked","-p",definition["package"],"--test",key,*flags]
   n=profile+"-retained-"+key.rstrip("_");row=retained_native(e,n,capture(e,n,cmd+kept,a.repo),definition)
   need(dict(passed=row["passed"],names=row["names"],markerCount=len(row["markers"]),markerSha256=H(canon(row["markers"])))==prior["native"]["rawPrior"][key],"every retained actual old marker exact "+n)
   ret[key]=row
  need(sum(v["passed"]for v in ret.values())==44,"all 44 retained/profile")
  profiles[profile]=dict(native=root,raw=raw,retained=ret)
 def stable(row):
  if isinstance(row,list):return sorted(row)if all(isinstance(x,str)for x in row)else row
  if isinstance(row,dict):return {k:stable(v)for k,v in row.items()}
  return row
 need(stable(profiles["debug"])==stable(profiles["release"]),"exact current debug/release complete semantic raw")
 need(not git(a.repo,"status","--porcelain","--untracked-files=normal"),"native checkout remains exact")
 dump(e/"native-join.json",dict(allExact=True,allSixRootAndTwoRawBoth=True,profiles=profiles,priorNativeEach=44,priorNativeHealthyExact=True,priorV1NativeFailureRetained=True,priorV2NativeActualExact=True,priorOfficialPositiveOnlyRetained=True))

def marker_rows(text,prefix):
 return [load(x.removeprefix(prefix))for x in text.splitlines()if x.startswith(prefix)]
def tap_block(text,title):
 ls=text.splitlines()
 idx=[i for i,x in enumerate(ls)if x=="ok 1 - "+title]
 need(len(idx)==1,"exact unique actual canonical TAP "+title);i=idx[0]
 begins=[j for j in range(i)if ls[j]=="TAP version 13"];need(begins,"TAP start")
 start=begins[-1];ends=[j for j in range(i+1,len(ls))if ls[j].startswith("# duration_ms ")]
 need(ends,"TAP end");end=ends[0]
 need("TAP version 13"not in ls[start+1:end],"single TAP block")
 return "\n".join(ls[start:end+1])+"\n"

def web(a,e,p,prior,g):
 w=a.fresh;need(w and w.is_dir(),"canonical actual shared fresh output")
 for n in ("sdk.exit","sdk-tee.exit","npm-consumer.exit","npm-consumer-tee.exit"):
  need((w/n).read_bytes()==b"0\n","actual successful shared fresh process/tee "+n)
 sd=(w/"sdk.log").read_bytes();nd=(w/"npm-consumer.log").read_bytes();source=sd.decode();installed=nd.decode()
 for k,v in (("tests",789),("suites",0),("pass",789),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
  need(re.findall(r"(?m)^ℹ "+k+r" (\d+)$",source)==[str(v)],"exact current whole source SDK count "+k)
 titles=g["TITLES"]
 for title in titles:
  need(len(re.findall(r"(?m)^✔ "+re.escape(title)+r" \([0-9.]+ms\)$",source))==1,"exact actual successful source case "+title)
 source_rows=marker_rows(source,"R85_OBJ_WEB ")
 source_observed=g["web_rows"](source_rows,"corrected")
 block=tap_block(installed,titles[0]);packed_observed=g["web"](block,"",0,"corrected")
 need(source_observed==packed_observed and len(source_rows)==6,"all source/installed corrected raw exact")
 need(H(canon(source_rows[:2]))==prior["web"]["healthySha256"] and [dict(case=x["case"],sha256=H(canon({k:x[k]for k in ("case","wire","before","rgba")})))for x in source_rows[2:]]==prior["web"]["priorStates"],"exact genuine old complete healthy and pre-denial raw state/bytes")
 oldsource=marker_rows(source,"R74_OBJ_WEB ");oldinstalled=marker_rows(installed,"# R74_OBJ_WEB ")
 need(oldsource==oldinstalled and len(oldsource)==5 and H(canon(oldsource))==prior["web"]["retainedR74Sha256"],"all five prior R74 canonical retained source+installed")
 reportpath=w/"npm/web-package-report.json";archive=w/"npm/tria-rs-web-1.0.0.tgz";emission=w/"sdk-emission.json"
 rb=reportpath.read_bytes();report=load(rb);ab=archive.read_bytes();em=load(emission.read_bytes())
 need(report["archiveSha256"]==H(ab) and report["archiveBytes"]==len(ab),"canonical actual package report")
 files={}
 with tarfile.open(archive,"r:gz")as t:
  for m in t:
   n=m.name.removeprefix("package/")
   need(m.isfile()and m.name.startswith("package/")and not PurePosixPath(n).is_absolute()and "\\" not in n and all(x not in ("",".","..")for x in n.split("/"))and n.casefold()not in {k.casefold()for k in files},"canonical safe unique package")
   b=t.extractfile(m).read();need(len(b)==m.size,"complete actual package member");files[n]=b
 need(len(files)==70 and report["files"]==[dict(path=n,**pair(b))for n,b in sorted(files.items())]and report["unpackedBytes"]==sum(map(len,files.values())),"all70 canonical actual package inventory")
 for n,b in files.items():
  if n.startswith("dist/"):need(H(b)==em["outputHashes"][n],"exact emitted package member")
  else:
   # Generated WASM members belong to the freshly-built package on this host,
   # not the normalized pre-build Git tree; compare exact same-host bytes.
   need(b==(a.repo/"packages/tria-web"/n).read_bytes(),"literal current actual package "+n)
 witness=report["objCrossingWitness"]
 need(witness==dict(sourceFixtureSha256="f2cd35fff83af6039b2a5e7e02052b662eabd242ed7933f4d31230b9d59d7bc3",installedFixtureSha256="45f61b82e2aa67b0b560faa453d7847e2624ca0749d1f71d2d5c8b6eebc29a8d",literalReplacements=6,inverseExact=True,tests=4,cases=source_rows,nativeProperCrossingRejection=True,physicalDiagnosticLines=[6,20],priorHealthyAndRetainedStateExact=True,atomicRawAndWrapper=True,assetOnly=True,noNewAbiOrTypeFixture=True),"actual canonical witness exact")
 need(report["objSidecarsWitness"]["cases"]==oldsource,"canonical all five retained R74 witness exact")
 dump(e/"source-observed.json",source_observed);dump(e/"installed-observed.json",packed_observed)
 (e/"installed-tap.log").write_text(block)
 dump(e/"obj-crossing-join.json",dict(allExact=True,allFourCases=True,sourceMarkers=source_rows,installedMarkers=packed_observed["markers"],canonicalWitness=witness,priorV1NodeExact=True,priorV1NativeFailureRetained=True,priorV2NativeActualRetained=True,priorOfficialPositiveOnlyRetained=True,retainedR74Exact=True,sourceLog=pair(sd),installedLog=pair(nd),canonicalArchive=pair(ab),canonicalReport=pair(rb),emission=pair(emission.read_bytes()),noNewAbiOrTypeFixture=True,oneFreshProducer=True))

def manifest(e):
 rows={}
 for p in sorted(e.rglob("*")):
  need(not p.is_symlink(),"no evidence symlink")
  if p.is_file():rows[p.relative_to(e).as_posix()]=pair(p.read_bytes())
 dump(e/"manifest.json",dict(scope="R85 corrected native or shared actual fresh OBJ proof",files=rows))
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--repo",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--fresh",type=Path);p.add_argument("--normalized",required=True);p.add_argument("--normalized-tree",required=True);p.add_argument("--lane",choices=("native","web"),required=True)
 a=p.parse_args();a.repo=a.repo.resolve();a.out=a.out.resolve()
 if a.fresh:a.fresh=a.fresh.resolve()
 need(not a.out.exists(),"new immutable corrected owner output")
 a.out.mkdir(parents=True);rc=1
 try:
  p,prior,g=lineage(a,a.out)
  globals()[a.lane](a,a.out,p,prior,g)
  dump(a.out/"summary.json",dict(classification="no_gap_observed",lane=a.lane,failedGuards=[]));rc=0
 except Exception as x:dump(a.out/"summary.json",dict(classification="inconclusive",lane=a.lane,error=str(x),errorType=type(x).__name__))
 finally:manifest(a.out)
 print((a.out/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()

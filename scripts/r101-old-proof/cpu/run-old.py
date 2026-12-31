#!/usr/bin/env python3
"""R101 CPU old proof: actual prior work, intact outputs, and sole intended RED."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

BASE="04604566bb3818e2dc8721cf27d21734ddabc000"
TREE="067aa0537c9001a71e2251ed8ae2c8a498906c2a"
RASTER="crates/tria-render/src/raster.rs"
FIXTURE="crates/tria-render/src/r101_static_rest_stream_tests.rs"
EXPECTED={
 RASTER:"dd68e8d6bc8ca13243994b3b78d2bb8da4b8e53384a3da95ca9204b2fe2e5468",
 FIXTURE:"d383e8ae19a50ce83fddec7cf8320607a761f36ca4262e2e2bab98db1d797752",
 "crates/tria-render/src/frame.rs":"80bc024c03db59de77f047648b6f3396a337ed709610db1396fe0f1a5022df78",
 "crates/tria-render/src/bands.rs":"c2c51144e1f4cdd040c82772fc6e94ee9eaba0bf23d594f1c4e63da796ca6ea9",
 "crates/tria-render/src/software.rs":"e83f4d25d86c95edb4e23080487d34129860c68a385f3cfcee1b755d506e87e0",
 "crates/tria-geometry/src/mesh.rs":"abc1cf4660d390093426372521a09965303e35911422d6a82132465ce052e453",
 "crates/tria-render/tests/r98_static_frustum_support/mod.rs":"7dc35b9b11710c79a050a546c18c49ac9936e0e7268312ac43a59233e94a1f02",
 "crates/tria-render/tests/r98_static_frustum_support/dense.rs":"0653115d116809f88a7a98655e8e44892d4aad6d7936cde40744aeee6dac9482",
}
TESTS={"r101_rest_stream_actual_work","r101_rest_stream_error_controls","r101_rest_stream_historical_positive_controls"}
HISTORY={"all-culled","boundary-uncertain","perspective-cross","unreferenced-bounds","posed","styled","transparent","outline-global","shadow-global","jitter-global","lit"}
ERRORS={"early-transform","late-transform","invalid-camera"}
WORKERS={0,1,4,17}
# literal old work receipts: actual Vec count, tuple count, bytes requested,
# actual main successful constructor count and pushed screen corners.
OLD={"dense":(1,66049,2641960,1,66049),"shared":(12,199692,7987680,12,199692),
     "fallback":(6,24,960,6,24),"mixed":(6,24,960,6,24)}
SIZES={"dense":(128,128),"shared":(256,192),"fallback":(96,64),"mixed":(128,128),
       **{"history-"+n:(64,64) for n in HISTORY},**{"error-"+n:(64,64) for n in ERRORS}}
CONTROL_PREFIX="scripts/r101-rest-stream-old-proof/"

def sha(raw):return hashlib.sha256(raw).hexdigest()
def rec(path):
 raw=path.read_bytes();return {"bytes":len(raw),"sha256":sha(raw)}
def git(repo,*argv):return subprocess.check_output(["git","-C",str(repo),*argv])
def txt(repo,*argv):return git(repo,*argv).decode().strip()
def dump(path,obj):path.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
def exact_source(repo,out):
 assert txt(repo,"rev-parse",BASE+"^{tree}")==TREE
 head=txt(repo,"rev-parse","HEAD");tree=txt(repo,"rev-parse","HEAD^{tree}")
 assert txt(repo,"show","-s","--format=%P","HEAD").split()==[BASE]
 assert not txt(repo,"status","--porcelain","--untracked-files=all")
 changed=set(txt(repo,"diff","--name-only",BASE,head).splitlines())
 assert {RASTER,FIXTURE} <= changed and all(n in {RASTER,FIXTURE} or n.startswith(CONTROL_PREFIX) for n in changed),changed
 assert sha(git(repo,"show",BASE+":"+RASTER))=="26ddb57e8996b38cfac6bd57762755477dc6e4d311781b224c8603af2e46ab1d"
 files={}
 for name,h in sorted(EXPECTED.items()):
  data=(repo/name).read_bytes();assert sha(data)==h and data==git(repo,"show",head+":"+name)
  files[name]={**rec(repo/name),"gitBlob":txt(repo,"rev-parse","HEAD:"+name)}
 controls={}
 for name in sorted(changed-{RASTER,FIXTURE}):
  data=(repo/name).read_bytes();assert data==git(repo,"show",head+":"+name)
  controls[name]={**rec(repo/name),"gitBlob":txt(repo,"rev-parse","HEAD:"+name)}
 if str(Path(__file__).resolve()).startswith(str(repo)+"/"):
  rel=Path(__file__).resolve().relative_to(repo).as_posix();assert rel in controls
 obj={"base":BASE,"baseTree":TREE,"proofCommit":head,"proofTree":tree,"soleParent":BASE,
      "sourceFiles":files,"controlFiles":controls,"hostCommit":os.getenv("GITHUB_SHA"),"hostRef":os.getenv("GITHUB_REF"),
      "scope":"actual ordinary CPU debug/release, old observer only; no product changes, no timings or physical GPU claims"}
 dump(out/"source.json",obj)
 print("R101_REST_SOURCE",json.dumps(obj,sort_keys=True),flush=True)

def capture(repo,out,name,argv,extra):
 env={**os.environ,"CARGO_TERM_COLOR":"never"}
 env.pop("TRIA_R101_REST_STREAM_EXPECT_OLD",None);env.pop("TRIA_R101_REST_STREAM_RAW",None)
 env.update(extra)
 print("R101_REST_COMMAND",name,json.dumps(argv),json.dumps(extra,sort_keys=True),flush=True)
 p=subprocess.run(argv,cwd=repo,env=env,capture_output=True)
 (out/(name+".stdout")).write_bytes(p.stdout)
 (out/(name+".stderr")).write_bytes(p.stderr)
 (out/(name+".exit")).write_text(str(p.returncode)+"\n")
 row={"argv":argv,"env":extra,"exit":p.returncode,"stdout":rec(out/(name+".stdout")),"stderr":rec(out/(name+".stderr"))}
 dump(out/(name+".json"),row)
 print(p.stdout.decode(errors="replace"),end="",flush=True);print(p.stderr.decode(errors="replace"),end="",flush=True)
 print("R101_REST_EXIT",name,p.returncode,flush=True)
 return p,row

def actual_work(text):
 regex=r"R101_REST_WORK case=([a-z]+) workers=(\d+) actual_vecs=(\d+) actual_tuples=(\d+) actual_capacity=(\d+) requested_tuples=(\d+) logical_requested_bytes=(\d+) prepared_draws=(\d+) prepared_corners=(\d+)"
 result={}
 for n,w,v,t,c,q,b,d,k in re.findall(regex,text):
  w,v,t,c,q,b,d,k=map(int,(w,v,t,c,q,b,d,k))
  assert n in OLD and w in WORKERS and (n,w) not in result
  assert (v,t,b,d,k)==OLD[n],(n,w,v,t,b,d,k,OLD[n])
  assert q==t and c>=t
  result[(n,w)]={"case":n,"workers":w,"actualVecs":v,"actualTuples":t,"actualCapacity":c,"requestedTuples":q,
                 "logicalRequestedBytes":b,"preparedDraws":d,"preparedCorners":k}
 assert set(result)=={(n,w) for n in OLD for w in WORKERS},sorted(result)
 return [result[key] for key in sorted(result)]

def positive(p):
 assert p.returncode==0
 text=p.stdout.decode()
 assert re.findall(r"(?m)^running (\d+) tests$",text)==["3"]
 names=re.findall(r"(?m)^test (?:raster::r101_static_rest_stream_tests::)?(r101_rest_stream_[a-z_]+) \.\.\. ",text)
 assert set(names)==TESTS and len(names)==3,names
 assert re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;",text)==[("3","0","0")]
 assert text.count("R101_REST_WORK_COMPLETE old_expected=true")==1
 assert set(re.findall(r"R101_REST_HISTORY case=([a-z-]+) worker_bits_exact=true analytic=true",text))==HISTORY
 assert len(re.findall(r"R101_REST_HISTORY case=",text))==len(HISTORY)
 assert set(re.findall(r"R101_REST_ERROR case=([a-z-]+) error_and_partial_attachments_exact=true",text))==ERRORS
 assert len(re.findall(r"R101_REST_ERROR case=",text))==len(ERRORS)
 return actual_work(text)

def negative(p):
 assert p.returncode==101,p.returncode
 text=(p.stdout+b"\n"+p.stderr).decode()
 assert "R101_REST_STREAM_REQUIRED: main static preparation retained actual full temporary deformation tuples:" in text
 assert re.findall(r"test result: FAILED\. (\d+) passed; (\d+) failed; (\d+) ignored;",text)==[("0","1","0")]
 # Nocapture can place the first work marker after the libtest name and
 # append FAILED on its own line; verify the actual named invocation and
 # one explicit FAIL line alongside the exact aggregate and panic marker.
 assert len(re.findall(r"(?m)^test (?:raster::r101_static_rest_stream_tests::)?r101_rest_stream_actual_work \.\.\. ",text))==1
 assert len(re.findall(r"(?m)^(?:test (?:raster::r101_static_rest_stream_tests::)?r101_rest_stream_actual_work \.\.\. )?FAILED$",text))==1
 assert "R101_REST_WORK_COMPLETE" not in text
 assert not re.search(r"(?m)^error\[[A-Z0-9]+\]:",text),"compile failure is not a RED"
 assert len(re.findall(r"panicked at ",text))==1
 return actual_work(text)

def raw_receipt(path):
 expected={}
 for name,(w,h) in SIZES.items():
  for worker in (1,4):
   for ext in ("rgba","depth"):
    expected[f"{name}-w{worker}.{ext}"]=w*h*4
 for worker in (1,4):
  expected[f"corners-mixed-w{worker}.bits"]=2184
 assert len(expected)==74
 names={p.name for p in path.iterdir() if p.is_file()}
 assert names==set(expected),sorted(names^set(expected))
 for name,n in expected.items():assert (path/name).stat().st_size==n,(name,n)
 for name in SIZES:
  for ext in ("rgba","depth"):
   assert (path/f"{name}-w1.{ext}").read_bytes()==(path/f"{name}-w4.{ext}").read_bytes(),name
 assert (path/"corners-mixed-w1.bits").read_bytes()==(path/"corners-mixed-w4.bits").read_bytes()
 return {name:rec(path/name) for name in sorted(expected)}

def main():
 if len(sys.argv)!=3:raise SystemExit("usage: run-old.py ISOLATED_COMMITTED_SOURCE FRESH_EVIDENCE_DIR")
 repo,out=(Path(s).resolve() for s in sys.argv[1:])
 out.mkdir(parents=True,exist_ok=False)
 summary={}
 try:
  exact_source(repo,out)
  tool,_=capture(repo,out,"rustc-version",["rustc","-Vv"],{})
  assert tool.returncode==0
  for profile in ("debug","release"):
   folder=out/profile;folder.mkdir()
   raw=folder/"raw";raw.mkdir()
   common=["cargo","test","--locked","-p","tria-render","--lib"]
   if profile=="release":common+=["--release"]
   p,row=capture(repo,folder,"positive",common+["r101_rest_stream_","--","--nocapture","--test-threads=1"],
                 {"TRIA_R101_REST_STREAM_EXPECT_OLD":"1","TRIA_R101_REST_STREAM_RAW":str(raw)})
   pos=positive(p);files=raw_receipt(raw)
   q,red_row=capture(repo,folder,"desired-red",common+["r101_rest_stream_actual_work","--","--nocapture","--test-threads=1"],{})
   red=negative(q)
   assert [{k:v for k,v in n.items() if k!="actualCapacity"} for n in pos]==[{k:v for k,v in n.items() if k!="actualCapacity"} for n in red]
   summary[profile]={"positive":row,"desiredRed":red_row,"actualWork":pos,
     "actualPositiveTests":3,"actualExpectedRedTests":1,"raw":files,"onlyIntendedRed":True}
  assert [{k:v for k,v in n.items() if k!="actualCapacity"} for n in summary["debug"]["actualWork"]]==[{k:v for k,v in n.items() if k!="actualCapacity"} for n in summary["release"]["actualWork"]]
  assert summary["debug"]["raw"]==summary["release"]["raw"],"complete debug/release attachments differ"
  assert not txt(repo,"status","--porcelain","--untracked-files=no")
  dump(out/"verification.json",{"source":json.loads((out/"source.json").read_text()),"profiles":summary,
    "actualOldWitness":True,"actualNamedDesiredRed":True,"identicalWorkerAndProfileRawFiles":74,
    "scope":"old test-first proof only; no product implementation"})
  print("R101_REST_OLD_VERIFIED profiles=2 old_positive_tests=6 intentional_red_tests=2 full_raw_each=74",flush=True)
 except Exception as e:
  dump(out/"integrity-error.json",{"type":type(e).__name__,"message":str(e),"finishedProfiles":list(summary)})
  raise
 finally:
  manifest=out/"SHA256SUMS"
  manifest.write_text("".join(f"{sha(p.read_bytes())}  ./{p.relative_to(out).as_posix()}\n" for p in sorted(out.rglob("*")) if p.is_file() and p!=manifest))
 return 0
if __name__=="__main__":raise SystemExit(main())

#!/usr/bin/env python3
"""Strict corrected native runtime, old literal raw comparison and current complete manifest."""
import ast,hashlib,json,os,re,runpy,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
O=runpy.run_path(str(HERE/"previous/verify.py"))
PRE=runpy.run_path(str(HERE/"verify-old-replay.py"))
P=json.loads((HERE/"current-pins.json").read_bytes());PRIOR=PRE["P"]
EXPECTED=O["EXPECTED"];BY=O["BY"];NAMES=O["NAMES"];TESTS=O["TESTS"];PROFILES=O["PROFILES"];GROUPS=O["GROUPS"]
CAPTURES=["versions","source","old-replay","oracle","fetch"]+[p+"-"+t for p in PROFILES for t in ["compile",*TESTS,*GROUPS]]+["verify"]
ARTIFACT_NAMES={n+s for n in CAPTURES for s in (".log",".exit",".tee.exit")}
ARTIFACT_NAMES|={"official-source.json","official.stdout","official.stderr","official.exit","runner.exit","SHA256SUMS"}
assert len(CAPTURES)==32 and len(ARTIFACT_NAMES)==102
info=O["info"];log=O["log"];exact_exit=O["exact_exit"];summary=O["summary"];words=O["words"];opt=O["opt"];classify=O["classify_row"]
def corrected_rows(t,want,prior):
 hits=list(O["ROW"].finditer(t))
 assert len(hits)==t.count("R89_QUATERNION ")==len(want) and [m[1]for m in hits]==want
 out=[]
 for m in hits:
  n=m[1];e=BY[n];row=dict(name=n,qInput=words(ast.literal_eval(m[2]),4),vInput=words(ast.literal_eval(m[3]),3),
   normalized=opt(m[4],4),legacyTwiceCross=opt(m[5],3),legacyRaw=opt(m[6],3),old=opt(m[7],3),actual=opt(m[8],3))
  intended={k:e[k]for k in ("name","qInput","vInput","normalized","legacyTwiceCross","legacyRaw","old")}
  intended["actual"]=e["desired"];assert classify(row)==intended,n
  old=classify(prior[n]);new=classify(row)
  assert {k:v for k,v in old.items()if k!="actual"}=={k:v for k,v in new.items()if k!="actual"},n
  assert old["actual"]==e["old"] and new["actual"]==e["desired"]
  assert (old["actual"]!=new["actual"])==(n in NAMES[:7])
  out.append(row)
 return out
def verify(root):
 s,sh=log(root,"source",0);source=json.loads(s)
 assert source["classification"]=="actual_corrected_exact_focused_source" and source["actualHostedSource"] is True
 keys=("base","baseTree","canonical","canonicalTree","oldHelper","oldHelperTree","preformat","preformatTree","normalized","normalizedTree","formatter")
 assert all(source[k]==P[k]for k in keys) and source["focusedClosure"]==P["normalizedFocus"]["closure"] and source["focusedFiles"]==P["normalizedFocus"]["files"]
 assert re.fullmatch("[0-9a-f]{40}",source["helper"])and re.fullmatch("[0-9a-f]{40}",source["helperTree"])
 if "GITHUB_SHA"in os.environ:assert source["helper"]==os.environ["GITHUB_SHA"]
 v,vh=log(root,"versions",0)
 assert "rustc 1.101.0 "in v and "cargo 1.101.0 "in v and "rustfmt "in v and "clippy "in v
 assert re.search(r"^v24\.22\.3$",v,re.M)and re.search(r"^Python 3\.\d+\.\d+",v,re.M)
 prior,ph=log(root,"old-replay",0);assert json.loads(prior)==PRE["expected_report"]()
 _,oh=log(root,"oracle",0);assert(root/"oracle.log").read_bytes()==(HERE/"previous/expected.json").read_bytes()
 _,fh=log(root,"fetch",0)
 profiles={}
 for p in PROFILES:
  t,h=log(root,p+"-compile",0);assert "Executable tests/r89_quaternion_rotation.rs"in t and not O["SUMMARY"].search(t)
  profile=dict(compile=h,actualRows=[],namedTests={},retained={})
  oldprofile=PRIOR["profiles"][p];prior_by={r["name"]:r for r in oldprofile["actualRows"]};assert len(prior_by)==24
  for n,rows in TESTS.items():
   t,h=log(root,p+"-"+n,0);s=summary(t,[n],filtered=8)
   assert "panicked at "not in t and "R89_QUATERNION_REQUIRED"not in t
   profile["actualRows"].extend(corrected_rows(t,rows,prior_by));profile["namedTests"][n]=dict(log=h,exit=0,summary=s)
  assert len(profile["actualRows"])==24 and [r["name"]for r in profile["actualRows"]]==NAMES
  assert sum(r["actual"]is not None for r in profile["actualRows"])==14
  for group in GROUPS:
   prior_group=oldprofile["retained"][group];names=[x[0]for x in prior_group["summary"]["actualNamed"]]
   assert all(x[1]=="ok"for x in prior_group["summary"]["actualNamed"])
   t,h=log(root,p+"-"+group,0);assert "panicked at "not in t
   s=summary(t,names,filtered=12 if group=="quat"else 0)
   assert json.loads(json.dumps(s))==prior_group["summary"]
   g=dict(log=h,exit=0,summary=s)
   if group=="r88-homogeneous":g["actualRows"]=O["retained_rows"](t,prior_group["actualRows"])
   else:assert "R88_HOMOGENEOUS "not in t and "R89_QUATERNION "not in t
   profile["retained"][group]=g
  assert sum(len(x["summary"]["actualNamed"])for x in profile["retained"].values())==17
  profiles[p]=profile
 assert [classify(r)for r in profiles["debug"]["actualRows"]]==[classify(r)for r in profiles["release"]["actualRows"]]
 exact_exit(root/"official.exit",0);assert(root/"official.stderr").read_bytes()==b""
 assert info((root/"official-source.json").read_bytes())==PRIOR["archiveMembers"]["official-source.json"] and json.loads((root/"official-source.json").read_bytes())==PRIOR["officialSource"]
 assert info((root/"official.stdout").read_bytes())==PRIOR["archiveMembers"]["official.stdout"]
 official=[json.loads(l)for l in(root/"official.stdout").read_text().splitlines()]
 assert official==PRIOR["official"] and len(official)==3 and official[0]["resultF32"]==BY["ordinary_cycle"]["desired"]
 return dict(classification="actual_corrected_all_native_targets_and_literal_old_raw_retained_profiles_verified",source=source,
   setup=dict(source=sh,versions=vh,oldReplay=ph,oracle=oh,fetch=fh),profiles=profiles,
   actualSelected=18,actualFormerRedRecovered=14,actualHealthy=4,actualRetained=34,actualRows=48,retainedR88Rows=36,
   oldFiniteAndDenialsLiteral=34,official=official,officialSource=PRIOR["officialSource"],officialScope="ordinary only; no extreme f32 or invalid Option equivalence",
   oldPrior=PRE["expected_report"](),actualNativeRuntime=True,oracleRuntime=False,oldRuntimeRepeated=False)
def receipt_bytes(root):return(json.dumps(verify(root),sort_keys=True,indent=2)+"\n").encode()
def manifest(root):
 entries=list(root.iterdir());assert len(entries)==len(ARTIFACT_NAMES)==102 and {p.name for p in entries}==ARTIFACT_NAMES
 assert all(p.is_file()and not p.is_symlink()for p in entries)
 raw={p.name:p.read_bytes()for p in entries};listed={}
 for line in raw["SHA256SUMS"].decode("ascii").splitlines():
  m=re.fullmatch(r"([0-9a-f]{64})  \./([a-zA-Z0-9_.-]+)",line);assert m and m[2]not in listed;listed[m[2]]=m[1]
 assert len(listed)==101 and listed=={k:info(v)["sha256"]for k,v in raw.items()if k!="SHA256SUMS"}
 assert raw["runner.exit"]==raw["verify.exit"]==raw["verify.tee.exit"]==b"0\n"
 assert raw["verify.log"]==receipt_bytes(root)
 return dict(manifestRows=101,artifactMembers=102,literalReceiptReplay=True,receipt=info(raw["verify.log"]),allExpectationsVerified=True)
if __name__=="__main__":
 if len(sys.argv)==2:sys.stdout.buffer.write(receipt_bytes(Path(sys.argv[1])))
 else:
  assert len(sys.argv)==3 and sys.argv[1]=="--manifest"
  print(json.dumps(manifest(Path(sys.argv[2])),sort_keys=True))

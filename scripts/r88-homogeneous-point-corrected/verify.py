#!/usr/bin/env python3
"""Strict corrected actual named runtime/profile/direct previous raw comparison; no unverified result."""
import json,re,sys,runpy,ast
from pathlib import Path
HERE=Path(__file__).resolve().parent
old=runpy.run_path(str(HERE/"old-verify.py"))
prior_ns=runpy.run_path(str(HERE/"replay-prior.py"))
M=prior_ns["M"];strict=prior_ns["strict"];prior=prior_ns["prior"]
RED=old["RED"];HEALTHY=old["HEALTHY"];GROUPS=old["GROUPS"];BY_NAME=old["BY_NAME"]
ROW=old["ROW"];words=old["words"];norm_nan=old["norm_nan"];opt=old["opt"];log=old["log"];summary=old["summary"];number=old["number"]
def rows(t,wanted):
 got=list(ROW.finditer(t));assert len(got)==t.count("R88_HOMOGENEOUS ")==len(wanted)and [r[1]for r in got]==wanted
 out=[]
 for r in got:
  n=r[1];c,e=BY_NAME[n];mat,p,raw=[words(ast.literal_eval(r[i]),k)for i,k in [(2,16),(3,3),(4,4)]]
  h,b=opt(r[5]),opt(r[6]);h=None if h is None else words(h,3)
  bound=None if b is None else [words(v,3)for v in b]
  assert mat==c["matrix"]and p==c["point"]and [norm_nan(v)for v in raw]==e["rawWords"]and h==e["expectedDesired"]and (r[7]=="true")==e["affine"]
  assert bound==(None if e["desiredBounds"]is None else [e["desiredBounds"]]*2)
  out.append(dict(name=n,matrix=mat,point=p,actualRawWords=raw,actualHit=h,actualBound=bound,affine=r[7]=="true"))
 return out
def normalize(r):return {**r,"actualRawWords":[norm_nan(w)for w in r["actualRawWords"]]}
def main(root,oldroot):
 root=Path(root);oldroot=Path(oldroot);p,previous=prior(oldroot)
 assert number(root/"prior.exit")==number(root/"prior.tee.exit")==0 and strict((root/"prior.log").read_bytes())==previous
 assert number(root/"source.exit")==number(root/"source.tee.exit")==0
 src=strict((root/"source.log").read_bytes());assert src["classification"]=="corrected_normalized_owner_exact_source"and src["oldHelper"]=="246c56639c9040018415219f203e41f2070e6739"
 assert number(root/"oracle.exit")==number(root/"oracle.tee.exit")==0 and (root/"oracle.log").read_bytes()==(HERE/"expected.json").read_bytes()
 assert number(root/"versions.exit")==number(root/"versions.tee.exit")==0
 v=(root/"versions.log").read_text();assert "rustc 1.101.0 "in v and "cargo 1.101.0 "in v and "rustfmt "in v and "clippy "in v and "v24.24.0"in v
 result={}
 for profile in ("debug","release"):
  actual=[];tests={};ret={}
  for name in RED+list(HEALTHY):
   wanted=[name.removeprefix("r88_")]if name in RED else HEALTHY[name]
   t,h=log(root,profile+"-"+name,0)
   assert len(re.findall(r"^running 1 test$",t,re.M))==1 and len(re.findall(r"^test "+re.escape(name)+r" \.\.\.",t,re.M))==1
   assert "panicked at "not in t and "R88_HOMOGENEOUS_REQUIRED"not in t and "R88_HOMOGENEOUS_BOUND_REQUIRED"not in t
   s=summary(t,"ok",1,0,7);actual.extend(rows(t,wanted));tests[name]=dict(log=h,exit=0,summary=s)
  assert len(actual)==len({r["name"]for r in actual})==18
  past=p["proof"]["profiles"][profile]["actualRows"];changes=[];bounds=[]
  assert [x["name"]for x in past]==[x["name"]for x in actual]
  for a,b in zip(past,actual):
   a=normalize(a);b=normalize(b)
   assert {k:v for k,v in a.items()if k not in ("actualHit","actualBound")}=={k:v for k,v in b.items()if k not in ("actualHit","actualBound")}
   if a["actualHit"]!=b["actualHit"]:assert a["actualHit"]is None and b["actualHit"]is not None;changes.append(b["name"])
   if a["actualBound"]!=b["actualBound"]:assert a["actualBound"]is None and b["actualBound"]is not None;bounds.append(b["name"])
  assert changes==[x.removeprefix("r88_")for x in RED]and bounds==["affine_cancel_overflow"]
  assert sum(x["actualHit"]is not None for x in actual)==10
  for label,names in GROUPS.items():
   t,h=log(root,profile+"-"+label,0);got=re.findall(r"^test ([^\s]+) \.\.\. ok$",t,re.M);assert sorted(got)==sorted(names)and len(got)==len(names)and "panicked at "not in t
   s=summary(t,"ok",len(names),0)
   old_kept=p["proof"]["profiles"][profile]["retained"][label]
   assert got==old_kept["actualNames"]and s==old_kept["summary"]
   ret[label]=dict(actualNames=got,log=h,summary=s,exactPriorNamesAndCounts=True)
  result[profile]=dict(actualRows=actual,namedTests=tests,retained=ret,exactRecoveredCases=changes,exactRecoveredBounds=bounds,allOtherOldRawLiteralIncludingNaNClassification=True)
 assert [normalize(r)for r in result["debug"]["actualRows"]]==[normalize(r)for r in result["release"]["actualRows"]]
 assert number(root/"official.exit")==0 and (root/"official.stderr").read_bytes()==b""
 assert (root/"official.stdout").read_bytes()==(oldroot/"official.stdout").read_bytes()and (root/"official-source.json").read_bytes()==(oldroot/"official-source.json").read_bytes()
 print(json.dumps(dict(classification="actual_corrected_homogeneous_point_all_named_green_retained_exact",source=src,prior=previous,profiles=result,actualNativePass=16,actualRetainedPass=32,actualRawRows=36,exactRecoveredHits=12,exactRecoveredSingletonBounds=2,actualOfficialOrdinaryRows=p["proof"]["official"],actualOfficialSource=p["proof"]["officialSource"],officialScope="ordinary only",allOtherOldRawExact=True,oldRuntimeReexecuted=False),sort_keys=True,indent=2))
if __name__=="__main__":main(sys.argv[1],sys.argv[2])

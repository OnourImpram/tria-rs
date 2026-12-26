#!/usr/bin/env python3
"""Bind corrected R73 actual receipts to independently admitted immutable old rows."""
import argparse,gzip,hashlib,json,re
from pathlib import Path
OLD={
"old-native.json.gz":("native.json","e14b790c842172f9c4176b9c4ac137ea54241deab59e176b717e01e6041dea02"),
"old-retained.json":("retained.json","3efc41be8392c657284408051539f79a8936d760c87cdac1789661ec8d3e2792"),
"old-reference.json":("reference.json","a45dac0e450aff63964567aaf688e31f150e41cbcc763dbbb76aea32154c57e9"),
"old-reference-source.json":("reference-source.json","efb26f6a3323987eb74a8f4861ea1d81974ee6f47c42716d4614871061a83551"),
}
def need(ok,m):
 if not ok:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def rec(b):return dict(bytes=len(b),sha256=sha(b))
def rows(profile):
 grouped=profile["rows"]
 out={}
 for group,items in grouped.items():
  for line in items:
   q=re.match(r"R73_PLY_(?:ROW|FACADE) case=([^ ]+) ",line)
   need(q and q[1] not in out,"unique exact row key")
   out[q[1]]=(group,line)
 return out
def marker(x):return sha("\n".join(sorted(x)).encode())
def main():
 p=argparse.ArgumentParser();p.add_argument("--old-dir",type=Path,required=True);p.add_argument("--new-dir",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
 before={};before_rec={}
 for src,(name,expected) in OLD.items():
  raw=(a.old_dir/src).read_bytes()
  if src.endswith(".gz"):raw=gzip.decompress(raw)
  need(sha(raw)==expected,"exact admitted old receipt "+name);before[name]=json.loads(raw);before_rec[name]=rec(raw)
 after={};after_rec={}
 for name in before:
  b=(a.new_dir/name).read_bytes();after[name]=json.loads(b);after_rec[name]=rec(b)
 old,new=before["native.json"],after["native.json"];o=json.loads((a.old_dir/"wire-oracle.json").read_bytes())
 need(old["classification"]=="guarded_actual_r73_ply_vertex_aliases_old" and old["actualPass"]==6 and old["actualFail"]==10 and old["markers"]==104,"admitted old native proof")
 need(new["classification"]=="guarded_actual_r73_ply_vertex_aliases_corrected" and new["actualPass"]==16 and new["actualFail"]==0 and new["markers"]==104,"actual corrected native proof")
 need(old["oracleSha256"]==new["oracleSha256"]==sha((a.old_dir/"wire-oracle.json").read_bytes()),"same independently authored exact input oracle")
 expect={x["case"]:x for x in o["rows"]};need(len(expect)==50,"all frozen cases")
 retained_cases={k for k,x in expect.items() if x["old"]==x["corrected"]}
 target_cases=set(expect)-retained_cases
 need(len(retained_cases)==19 and len(target_cases)==31,"exact old/new geometry partition")
 out={}
 for p in ("debug","release"):
  geo=f"geometry-{p}";fac=f"facade-{p}"
  oldg,newg=rows(old["profiles"][geo]),rows(new["profiles"][geo])
  need(set(oldg)==set(newg)==set(expect),"all geometry case IDs")
  same={k for k in oldg if oldg[k]==newg[k]};need(same==retained_cases,"exact retained geometry rows and only intended target rows change")
  for k in target_cases:
   need(oldg[k][0]==newg[k][0]==expect[k]["test"] and oldg[k][1].endswith(" wire="+expect[k]["wire"]) and newg[k][1].endswith(" wire="+expect[k]["wire"]),"same target test and wire "+k)
  oldf,newf=rows(old["profiles"][fac]),rows(new["profiles"][fac])
  need(set(oldf)==set(newf)=={"canonical","aliases"} and oldf["canonical"]==newf["canonical"] and oldf["aliases"]!=newf["aliases"],"exact canonical facade and sole changed target")
  for key in ("coverage","glbBytes"):
   need(old["profiles"][fac][key]==new["profiles"][fac][key],"same observed positive reference "+key)
  out[p]=dict(retainedGeometry=sorted(same),changedGeometry=sorted(target_cases),retainedDigest=marker([oldg[k][1] for k in same]),oldGeometryDigest=old["profiles"][geo]["markerDigest"],newGeometryDigest=new["profiles"][geo]["markerDigest"],oldFacadeDigest=old["profiles"][fac]["markerDigest"],newFacadeDigest=new["profiles"][fac]["markerDigest"],positiveCpuCoverage=new["profiles"][fac]["coverage"],positiveGlbBytes=new["profiles"][fac]["glbBytes"])
 prior,new_prior=before["retained.json"],after["retained.json"]
 need(prior["actualPass"]==new_prior["actualPass"]==56,"56 exact retained test terminals")
 need(prior["profiles"].keys()==new_prior["profiles"].keys(),"same retained profiles")
 for k,v in prior["profiles"].items():
  need(v["targets"]==new_prior["profiles"][k]["targets"] and v["passed"]==new_prior["profiles"][k]["passed"],"same retained names/counts "+k)
 ref,ref2=before["reference.json"],after["reference.json"]
 need(ref["nativeReceiptSha256"]==before_rec["native.json"]["sha256"] and ref2["nativeReceiptSha256"]==after_rec["native.json"]["sha256"],"both actual official/native joins")
 need(ref["revision"]==ref2["revision"]=="188" and len(ref["rows"])==len(ref2["rows"])==24 and {k:v for k,v in ref.items() if k!="nativeReceiptSha256"}=={k:v for k,v in ref2.items() if k!="nativeReceiptSha256"},"identical24 actual upstream valid references")
 need(before_rec["reference-source.json"]==after_rec["reference-source.json"],"same exact official tar/member receipt")
 result=dict(classification="R73_actual_old_to_corrected_PLY_exact_retention",oldProviderArtifact=17931640698,oldProviderSha256="4c576d87a0bf0db1a68eadc2dbcd9b25002a5628c445c04b2dc791f5a81dcb95",oldReceipts=before_rec,newReceipts=after_rec,profiles=out,correctedNativePass=16,oldHealthy=6,oldIntendedRed=10,retainedTests=56,retainedGeometryMarkers=38,changedGeometryMarkers=62,retainedFacadeMarkers=2,changedFacadeMarkers=2,officialRows=24)
 a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
if __name__=="__main__":main()

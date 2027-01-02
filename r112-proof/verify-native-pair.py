#!/usr/bin/env python3
"""Pure comparison of actual already-guarded OLD/NEW native receipts."""
import hashlib,json,pathlib,sys
P=pathlib.Path(__file__).resolve().parent;kind=sys.argv[1];D=pathlib.Path(sys.argv[2]);assert kind in ("geometry","assets")
h=lambda b:hashlib.sha256(b).hexdigest()
old_raw=(P/kind/"actual-old-receipt.json").read_bytes()
assert h(old_raw)=={"geometry": "7abdab8e72a1fa5fd9f47ff53b9599207ba60c0dc9205db6e68fbbb54f5b8608", "assets": "a0eb32f822858a30a270c4984b6fde9c975bf591b6f07a856d1b2d64c6994c2c"}[kind]
old=json.loads(old_raw);new_raw=(D/"receipt.json").read_bytes();new=json.loads(new_raw)
if kind=="geometry":
 assert old["phase"]=="old" and old["status"]==101 and new["phase"]=="new" and new["status"]==0
 assert set(old["rows"])==set(new["rows"]) and len(old["rows"])==5
 targets={"anisotropic_planar_dual_slope":8,"two_by_two_reflected_single_slope":4}
 for n,a in old["rows"].items():
  b=new["rows"][n]
  if n in targets:
   assert a[0]==b[0] and a[2]=="FAILED" and b[2]=="ok"
   av=a[1].split();bv=b[1].split()
   assert av[:2]==bv[:2] and av[2:4]==[str(targets[n]),"0"] and bv[2:4]==["0","0"] and av[4:]!=bv[4:]
  else:assert a==b
 result={"targetRows":2,"healthyRows":3}
else:
 assert old["tests"]==new["tests"]==3 and old["rows"]==new["rows"]==18
 assert (old["passed"],old["failed"],old["divergences"],new["passed"],new["failed"],new["divergences"])==(2,1,6,3,0,0)
 old_stdout=(P/kind/"actual-old-stdout.log").read_bytes();assert h(old_stdout)=="e931c247dad758ac79144799feaacf920fd82a1f8e602ff3e8d7d2165dfb3a3e"
 def markers(raw):
  return [l.split("R112_STL_NATIVE ",1)[1] for l in raw.decode().splitlines() if "R112_STL_NATIVE " in l]
 a=markers(old_stdout);b=markers((D/"stdout").read_bytes());assert len(a)==len(b)==18
 assert h("\n".join(a).encode())==old["markerSha256"] and h("\n".join(b).encode())==new["markerSha256"]
 changed=retained=0
 for x,y in zip(a,b,strict=True):
  xs=x.split("\t");ys=y.split("\t");assert xs[:4]==ys[:4] and len(xs)==len(ys)==5
  if xs[1]=="target":assert x!=y and ys[4].startswith("deny:");changed+=1
  else:assert x==y;retained+=1
 assert (changed,retained)==(6,12)
 result={"targetRows":changed,"healthyRows":retained}
print(json.dumps({"scope":kind,"oldReceiptSha256":h(old_raw),"newReceiptSha256":h(new_raw),**result},sort_keys=True))

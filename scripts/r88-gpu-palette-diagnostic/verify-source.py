#!/usr/bin/env python3
"""R88 exact diagnostic child: two append-only TEST fixture changes, no product."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
if not __debug__:raise RuntimeError("strict assertions required")
C="aa6745582393a57601a5a215efc0b27f58df373a";CT="81a3644cbd13ceb0e0b00961fcdef7059f8646f3"
M="e5ab42d05b891e39f356ba754d6b190f7b034cad";MT="692c4c20b5714f2a889e74ec76c55338cfce6603"
DC="107213ab9bee77a9961a8a83b739fdc07d2f2c1a";DT="97edff7b6dc787b39e83a85511b6389d0c9f4abc"
D=Path("scripts/r88-gpu-palette-diagnostic")
H=lambda b:hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":H(b)}
def git(*a):return subprocess.check_output(["git",*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def header(c):
 h=git("cat-file","commit",c).split(b"\n\n",1)[0].decode().splitlines()
 return h[0][5:],[x[7:] for x in h if x.startswith("parent ")]
def tree(c):
 d={}
 for r in git("ls-tree","-r","-z",c).split(b"\0"):
  if not r:continue
  t,n=r.split(b"\t",1);m,k,b=t.decode().split();n=n.decode()
  assert k=="blob" and m in ("100644","100755") and n not in d,n
  d[n]=(m,b)
 return d
def unique(rows):
 d={}
 for k,v in rows:assert k not in d,k;d[k]=v
 return d
def load(p):return json.loads(p.read_bytes(),object_pairs_hook=unique)
assert len(sys.argv)==2
head=git("rev-parse","HEAD").decode().strip();ht,parents=header(head)
assert os.environ["GITHUB_SHA"]==head and os.environ["GITHUB_REF"]=="refs/heads/dot/r88-gpu-palette-diagnostic"
assert parents==[DC] and header(DC)==(DT,[C]) and header(C)==(CT,[M]) and header(M)[0]==MT
assert not git("status","--porcelain","--untracked-files=all")
source=(D/"source-pins.json").read_bytes()
assert row(source)=={"bytes":193337,"sha256":"4918b6d07075531b0f71c975bbd14f2bca09914f5d6d52978fadbe1577df9c1c"}
pins=load(D/"source-pins.json");assert len(pins)==940 and sum(v["bytes"] for v in pins.values())==12897390
fix=load(D/"fixture-pins.json")
assert set(fix)=={"crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs","crates/tria-wgpu/tests/r88_gpu_depth_resolve_legacy.rs"}
assert all(fix[n]["before"]==pins[n] for n in fix)
allowed={".github/workflows/ci.yml"}|{str(D/n) for n in ("run.sh","verify-source.py","verify-observation.py","select-icd.py","source-pins.json","fixture-pins.json","owner.sha256")}
ct,dc,hh=tree(C),tree(DC),tree(head)
assert {n for n in set(ct)|set(dc) if ct.get(n)!=dc.get(n)}==set(fix)
assert {n for n in set(dc)|set(hh) if dc.get(n)!=hh.get(n)}==allowed
assert all(n in ct and n in dc for n in fix) and all(n not in dc for n in allowed-{".github/workflows/ci.yml"})
required={"Cargo.toml","Cargo.lock","rust-toolchain.toml","rustfmt.toml",".gitattributes","scripts/r88-gpu-depth-resolve/verify.py","scripts/r86-gpu-depth-capture/verify-depth.py"}
def picked(n):return n.startswith("crates/") or n in required
assert set(pins)=={n for n in ct if picked(n)}=={n for n in dc if picked(n)}=={n for n in hh if picked(n)}
for n,old in pins.items():
 b=git("show",C+":"+n);assert {**row(b),"mode":ct[n][0],"blob":ct[n][1]}==old
 p=Path(n);assert p.is_file() and not p.is_symlink()
 v=p.read_bytes();assert v==git("show",DC+":"+n)==git("show",head+":"+n)
 now={**row(v),"mode":hh[n][0],"blob":hh[n][1]}
 if n in fix:
  assert now==fix[n]["after"] and v.startswith(b) and len(v)>len(b)
 else:assert v==b and now==old
owner=(D/"owner.sha256").read_bytes();listed={}
for line in owner.decode().splitlines():
 h,n=line.split("  ",1);assert n not in listed
 listed[n]=h
assert set(listed)=={str(D/n) for n in ("run.sh","verify-source.py","verify-observation.py","select-icd.py","source-pins.json","fixture-pins.json")}
for n,h in listed.items():assert H(Path(n).read_bytes())==h and Path(n).read_bytes()==git("show",head+":"+n)
out={"schema":"r88-gpu-palette-diagnostic-source-v1","head":head,"headTree":ht,"canonical":C,"canonicalTree":CT,"diagnosticChild":DC,"diagnosticChildTree":DT,"acceptedMain":M,"acceptedMainTree":MT,"sourceRows":940,"canonicalSourceBytes":12897390,"fixtureDelta":fix,"ownerManifest":row(owner),"workflow":row(Path(".github/workflows/ci.yml").read_bytes()),"allProductLiteral":True,"diagnosticOnly":True,"trackedClean":True}
Path(sys.argv[1]).write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
print("R88_PALETTE_DIAGNOSTIC_SOURCE_PASS 940 native closure, two append-only test fixtures, no product changes")

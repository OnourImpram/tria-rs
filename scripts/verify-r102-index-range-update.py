#!/usr/bin/env python3
"""Frozen R102 selected-index editing source/installed proof. No compilation or builds."""
import hashlib,json,re
from pathlib import Path

BASE="b81ccdda7a5fadb7279e458c78d9221f6ff46bf8"
TREE="657013538b8b25164c4825a58be728d27a81737f"
CANONICAL_BYTES=3445401
CANONICAL_SHA="7e795c4bf8b5f9d8d4d93ee1ced6de767fd26d3a39494e60af4d670c29b03ca7"
SOURCE_SHA="e9df20e57ec3daf8a1831626bef1c20087acd316b00b9a02d1f6f6536eca7c89"
INSTALLED_SHA="4b2b86a3d2eb7dcb3fefeb94b0f9acb152a5c8368720f2413ba62b8105b31cab"
SOURCE_TYPE_SHA="04145144bfe05c8bdb1882d24f470f3c7b021dd0954be5e2ebebe979c98fc1df"
INSTALLED_TYPE_SHA="da6ff6e9d7819d3c0c9718cbbc994c597603c9b5433f0d180c99f6ed89d79822"
OLD_RAW_SHA="ec74e393e7f2ceb87328d3143a25c90de5c15ce4250129f2575a1495c858328b"
PREFIX="# R102_INDEX_RANGE_UPDATE "
ENTRIES=("CPU","GPU-capable CPU")
TITLES=[entry+": R102 "+name for entry in ENTRIES for name in (
 "legacy whole-update gap and healthy reference",
 "bounded selected connectivity update preserves identity and streams")]
CONTROLS={1,3}
RUNTIME_REPLACEMENTS=[
 ("../src/index.ts","@tria-rs/web"),("../src/gpu.ts","@tria-rs/web/gpu"),
 ("../wasm/tria_wasm.js","@tria-rs/web/wasm/tria_wasm.js"),
 ("../wasm/tria_wasm_gpu.js","@tria-rs/web/wasm/tria_wasm_gpu.js"),
 ('new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
 ('new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
TYPE_REPLACEMENTS=RUNTIME_REPLACEMENTS[:2]
def H(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)
def pairs(xs):
 d={}
 for k,v in xs:
  assert k not in d,"duplicate JSON key"
  d[k]=v
 return d
def strict_json(s):return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def convert(s,replacements):
 for a,b in replacements:
  assert s.count(a)==1 and b not in s,("literal replacement not unique",a)
  s=s.replace(a,b)
 return s
def installed(source:bytes,types=False):
 assert H(source)==(SOURCE_TYPE_SHA if types else SOURCE_SHA)
 repl=TYPE_REPLACEMENTS if types else RUNTIME_REPLACEMENTS
 out=convert(source.decode("utf-8"),repl).encode("utf-8")
 assert H(out)==(INSTALLED_TYPE_SHA if types else INSTALLED_SHA)
 assert convert(out.decode("utf-8"),[(b,a)for a,b in reversed(repl)]).encode("utf-8")==source
 return out
def expected(mode):
 before=[3,0,1,1,2,3,3,0,2];after=[3,0,2,0,2,3,3,0,2]
 old=dict(before=before,selected=[1,1],patch=[2,0],after=after,payload=164,
          partialWholeDenied=True,legacyWholeUpdate=True,unusedNormal=[0,0,0],
          sharedBindingsUnchanged=True,cloneUnchanged=True,ownedRead=True)
 result=dict(after=after,rawCalls=1,wholeCalls=0,metadataTouches=0,
             unchangedCardinality=True,referenceExact=True,cloneUnchanged=True,
             sharedBindingsUnchanged=True,ownedInput=True,oldSnapshotOwned=True,
             noOp=True,rawTyped=True)
 rejections=dict(js=77,rawCalls=0,coercions=0,native=8,rawTyped=11,
                 disposedPrecall=True,reentrantDisposed=True,wholeCapNoOpDenied=True,unchanged=True)
 extra=dict(line=[0,3,1,3],point=[0,2,1],wide=[65536,65536,65535,65536],
            widePayload=2097200,authoredPayload=324,authoredNormalsAndStreamsExact=True,negativeZeroCanonical=True)
 rows=[]
 for entry in ENTRIES:
  rows.append(dict(entry=entry,case="control",old=old))
  if mode=="old":
   rows.append(dict(entry=entry,case="update-absent",types=["undefined","undefined"],
                    errorClass="TypeError",rawErrorClass="TypeError",unchanged=True))
  else:
   rows.append(dict(entry=entry,case="update",result=result,rejections=rejections,extra=extra,
                    morph=True if entry=="GPU-capable CPU" else None))
 return rows
def validate(stdout,mode,exit_code=None,stderr=""):
 assert mode in ("old","green")
 if exit_code is not None:assert exit_code==(1 if mode=="old"else 0)
 assert not stderr,"nonempty stderr invalidates scoped witness"
 lines=stdout.splitlines()
 assert lines.count("TAP version 13")==lines.count("1..4")==1
 want={"tests":4,"suites":0,"pass":2 if mode=="old"else 4,"fail":2 if mode=="old"else 0,"cancelled":0,"skipped":0,"todo":0}
 for k,v in want.items():assert [l for l in lines if l.startswith("# "+k+" ")]==["# "+k+" "+str(v)]
 assert [l.removeprefix("# Subtest: ")for l in lines if l.startswith("# Subtest: ")]==TITLES
 found=[(i,m.groups())for i,l in enumerate(lines)if (m:=re.fullmatch(r"(ok|not ok) (\d+) - (.+)",l))]
 assert len(found)==4
 for j,(i,(status,num,title))in enumerate(found,1):
  red=mode=="old"and j not in CONTROLS
  assert (status,num,title)==("not ok"if red else "ok",str(j),TITLES[j-1])
  block=lines[i:(found[j][0]if j<len(found)else len(lines))]
  if red:
   for sentinel in ("  error: 'R102_INDEX_RANGE_UPDATE_REQUIRED'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  operator: 'fail'"):
    assert block.count(sentinel)==1
   assert any("requireApi ("in l for l in block)
  else:assert not any("failureType:"in l or "R102_INDEX_RANGE_UPDATE_REQUIRED"in l for l in block)
 raw=[l.removeprefix(PREFIX)for l in lines if l.startswith(PREFIX)]
 rows=[strict_json(l)for l in raw];want_rows=expected(mode)
 assert len(rows)==4 and canon(rows)==canon(want_rows)
 assert all(l==json.dumps(x,separators=(",",":"),ensure_ascii=False)for l,x in zip(raw,want_rows))
 digest=H("\n".join(raw).encode())
 if mode=="old":assert digest==OLD_RAW_SHA
 return dict(mode=mode,tests=4,passes=want["pass"],requiredRed=want["fail"],markerSha256=digest,rows=rows)
def validate_types(stdout,stderr,exit_code,mode):
 assert mode in ("old","green")
 if mode=="green":
  assert exit_code==0 and not stdout and not stderr
  return dict(mode=mode,diagnostics=[])
 assert exit_code!=0 and not stderr
 found=[]
 for l in stdout.splitlines():
  m=re.fullmatch(r"(.*r102-index-range-update\.types\.ts)\((\d+),(\d+)\): error TS(\d+): (.+)",l)
  assert m,("unexpected TypeScript compiler output",l)
  _,line,col,code,msg=m.groups();found.append((int(line),int(col),int(code)))
  assert int(code)==2339 and "Property 'updateIndexRange' does not exist on type 'Geometries'" in msg
 assert found==[(6,36,2339),(7,37,2339)],found
 return dict(mode=mode,diagnostics=[{"line":n,"column":col,"code":c}for n,col,c in found])
if __name__=="__main__":
 import argparse
 p=argparse.ArgumentParser();p.add_argument("mode",choices=["old","green"])
 p.add_argument("stdout",type=Path);p.add_argument("stderr",type=Path);p.add_argument("exit",type=int);p.add_argument("--types",action="store_true")
 a=p.parse_args();s=a.stdout.read_text();e=a.stderr.read_text()
 out=validate_types(s,e,a.exit,a.mode)if a.types else validate(s,a.mode,a.exit,e)
 print(json.dumps(out,sort_keys=True,indent=2))

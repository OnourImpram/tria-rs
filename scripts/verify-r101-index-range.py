#!/usr/bin/env python3
"""R101 selected stored-index range frozen source/installed evidence parser. No builds."""
import hashlib,json,re,sys
from pathlib import Path

SOURCE_SHA="20cddf62b85a757a7531ffca0294115df5cefca53300ab2074ce35553df38eec"
INSTALLED_SHA="103dba4d4d33cfcdc39cbaf86efdcae10a787ccc5b927e22498e690b58466b91"
SOURCE_TYPE_SHA="eb97d9606bf68bcd68368ca99cb9028951dc95f91c61379282ecc7124dfff2a9"
INSTALLED_TYPE_SHA="e3ff8a78e891193b32d8cb10b8599786883215b0cf77971147b48b8760ec986b"
OLD_RAW_SHA="afeacdae3f3b2aa115fd9c46b69c9c28f981a03504f82ac999e116f99b2579c6"
BASE="04604566bb3818e2dc8721cf27d21734ddabc000"
TREE="067aa0537c9001a71e2251ed8ae2c8a498906c2a"
CANONICAL_SHA="5bbb8a3ceb93480582bdaf2401aab368acc1d2e58681f7c4222939e4afb0b2fe"
CANONICAL_BYTES=3438572
TITLE_SUFFIXES=[
 "existing full-read and attribute-selector gap controls",
 "exact arbitrary item intervals, fixed packet and ownership",
 "line, point, empty, omitted indices, wide u32 and live lifetime",
 "strict primitive and raw transport denials before/after WASM",
]
ENTRIES=("CPU","GPU-capable CPU")
TITLES=[entry+": R101 "+s for entry in ENTRIES for s in TITLE_SUFFIXES]+[
 "GPU-capable CPU: R101 existing morph authored connectivity control",
 "GPU-capable CPU: R101 authored connectivity ignores imported morph pose"]
CONTROLS={1,5,9}
PREFIX="# R101_INDEX_RANGE "
RUNTIME_REPLACEMENTS=[["../src/index.ts","@tria-rs/web"],["../src/gpu.ts","@tria-rs/web/gpu"],["../wasm/tria_wasm.js","@tria-rs/web/wasm/tria_wasm.js"],["../wasm/tria_wasm_gpu.js","@tria-rs/web/wasm/tria_wasm_gpu.js"],["new URL(\"../wasm/tria_wasm_bg.wasm\",import.meta.url)","new URL(import.meta.resolve(\"@tria-rs/web/wasm/tria_wasm_bg.wasm\"))"],["new URL(\"../wasm/tria_wasm_gpu_bg.wasm\",import.meta.url)","new URL(import.meta.resolve(\"@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm\"))"]]
TYPE_REPLACEMENTS=[["../src/index.ts","@tria-rs/web"],["../src/gpu.ts","@tria-rs/web/gpu"]]

def H(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False)
def pairs(xs):
 d={}
 for k,v in xs:
  assert k not in d,"duplicate JSON key"
  d[k]=v
 return d
def read_json(s):return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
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
 old={"vertices":4,"indices":9,"wanted":[1,1,2],"wantedBytes":12,"wholeMeshBytes":84,"wholeAttributesBytes":164,"indexSelectorDenied":True,"ownedLegacy":True}
 morph={"vertices":4,"indices":6,"authored":[3,0,1,1,2,3],"morphWeight":.75,"wholeSmallDenied":True,"attributesDenied":True,"vertexRangeDenied":True}
 ind=[3,0,1,1,2,3,3,0,2]
 rows=[]
 def red(entry,case,extra=None):
  return dict(entry=entry,case=case+"-absent",types=["undefined","undefined"],errorClass="TypeError",rawErrorClass="TypeError",old=old,unchanged=True,**({"extra":extra}if extra else {}))
 for entry in ENTRIES:
  rows.append(dict(entry=entry,case="control",old=old))
  if mode=="old":
   rows.extend(red(entry,x)for x in ("ranges","lifetime","denials"))
  else:
   rows.extend([
    dict(entry=entry,case="ranges",result=[ind[a:a+n]for a,n in ((0,1),(2,3),(8,1),(3,0),(9,0),(0,9))],rawCalls=12,wholeCalls=0,unchanged=True,owned=True),
    dict(entry=entry,case="lifetime",line=[0,2],point=[0,2],identity=[1,2],empty=True,wide=[65536,0,65535,65536],cloneBefore=[1,1,2],updated=[2,2,1],ownedAfterDispose=True,wholeWideDenied=True),
    dict(entry=entry,case="denials",invalidJs=63,rawCalls=0,coercions=0,malformedPackets=19,metadataTouches=0,nativeDenials=4,rawDenials=7,crossRealmOffsetOwned=True,subclassIntrinsic=True,highU32Metadata=True,disposedPrePost=True,unchanged=True),
   ])
 rows.append(dict(entry="GPU-capable CPU",case="morph-control",old=morph))
 rows.append(red("GPU-capable CPU","morph",morph)if mode=="old"else dict(entry="GPU-capable CPU",case="morph",old=morph,result=[0,1],authoredUnchanged=True,weightsChanged=True))
 return rows

def validate(stdout:str,mode,exit_code=None,stderr=""):
 assert mode in ("old","green")
 if exit_code is not None:assert exit_code==(1 if mode=="old"else 0)
 assert not stderr,"nonempty stderr invalidates scoped witness"
 lines=stdout.splitlines()
 assert lines.count("TAP version 13")==lines.count("1..10")==1
 want_summary={"tests":10,"suites":0,"pass":3 if mode=="old"else 10,"fail":7 if mode=="old"else 0,"cancelled":0,"skipped":0,"todo":0}
 for k,v in want_summary.items():assert [l for l in lines if l.startswith("# "+k+" ")]==["# "+k+" "+str(v)]
 subtests=[l.removeprefix("# Subtest: ")for l in lines if l.startswith("# Subtest: ")]
 assert subtests==TITLES
 found=[(i,m.groups())for i,l in enumerate(lines)if (m:=re.fullmatch(r"(ok|not ok) (\d+) - (.+)",l))]
 assert len(found)==10
 for j,(line,(status,num,title))in enumerate(found,1):
  red=mode=="old"and j not in CONTROLS
  assert (status,num,title)==("not ok"if red else "ok",str(j),TITLES[j-1])
  block=lines[line:(found[j][0]if j<len(found)else len(lines))]
  if red:
   for sentinel in ("  error: 'R101_INDEX_RANGE_REQUIRED'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  operator: 'fail'"):
    assert block.count(sentinel)==1
   assert any("requireApi ("in l for l in block)
  else:assert not any("failureType:"in l or "R101_INDEX_RANGE_REQUIRED"in l for l in block)
 raw=[l.removeprefix(PREFIX)for l in lines if l.startswith(PREFIX)]
 rows=[read_json(l)for l in raw]
 assert len(rows)==10 and canon(rows)==canon(expected(mode))
 digest=H("\n".join(raw).encode())
 if mode=="old":assert digest==OLD_RAW_SHA
 else:assert all(l==json.dumps(x,separators=(",",":"),ensure_ascii=False)for l,x in zip(raw,expected(mode))),"literal green marker schema"
 return dict(mode=mode,tests=10,passes=want_summary["pass"],requiredRed=want_summary["fail"],markerSha256=digest,rows=rows)

def validate_types(stdout,stderr,exit_code,mode):
 assert mode in ("old","green")
 if mode=="green":assert exit_code==0 and not stdout and not stderr;return dict(mode=mode,diagnostics=[])
 assert exit_code!=0 and not stderr
 lines=stdout.splitlines();found=[]
 for l in lines:
  m=re.fullmatch(r"(.*r101-index-range\.types\.ts)\((\d+),(\d+)\): error TS(\d+): (.+)",l)
  assert m,("unexpected TypeScript compiler output",l)
  _,line,col,code,msg=m.groups()
  found.append((int(line),int(code)))
  if int(code)==2305:assert "GeometryIndexRange" in msg and "no exported member" in msg
  else:assert int(code)==2339 and "readIndexRange" in msg and "does not exist" in msg
 assert found==[(1,2305),(2,2305),(4,2339),(5,2339)],found
 return dict(mode=mode,diagnostics=[{"line":n,"code":c}for n,c in found])

if __name__=="__main__":
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument("mode",choices=["old","green"])
 p.add_argument("stdout",type=Path)
 p.add_argument("stderr",type=Path)
 p.add_argument("exit",type=int)
 p.add_argument("--types",action="store_true")
 a=p.parse_args()
 s=a.stdout.read_text();e=a.stderr.read_text()
 out=validate_types(s,e,a.exit,a.mode)if a.types else validate(s,a.mode,a.exit,e)
 print(json.dumps(out,sort_keys=True,indent=2))

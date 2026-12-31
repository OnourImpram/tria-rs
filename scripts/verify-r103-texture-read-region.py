#!/usr/bin/env python3
"""Frozen R103 stored texture rectangle witness. Strict source/installed OLD and prospective NEW validation; no builds."""
import hashlib,json,re
from pathlib import Path

BASE="ac966eebf065259d76d2672d8a2316fd93d3de56"
TREE="45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096"
CANONICAL_BYTES=3451976
CANONICAL_SHA="ac68a6440c1e871f45f600f5ed8f6da78a08b9c1ed1b84e09c6b07a6122bd695"
SOURCE_SHA="e0e632bc08941c51e6c03b528d3cf32d64c1245c702e5dd0fc709bdfc9017297"
INSTALLED_SHA="b28ab785068aa1e78a79246ef651e900e495fc7764c306a1cf8e5beba95e142a"
SOURCE_TYPE_SHA="20e30410d475bebc23f1ed3b508c593b589a154c6fe00203ebef02640f92428a"
INSTALLED_TYPE_SHA="734b8cc5360ccc4a5c0a74095cdbecb117c7fd2533a02816f0fa348eb4d04d0d"
NATIVE_CONTROL_SHA="2cf1d99326ab526ca81a2933c6e1a38e36d7f874e5effd0376545ce6af6ac5ab"
OLD_RAW_SHA="95a3cd484c06e073b3f70da51b9f625406e0f2d41b03a475f7642a7d00f9620c"
PREFIX="# R103_TEXTURE_READ_REGION "
ENTRIES=("CPU","GPU-capable CPU")
TITLES=[entry+": R103 "+name for entry in ENTRIES for name in (
 "legacy whole-read cap and rectangular edit controls",
 "selected top-first RGBA rectangle and ownership",
 "numeric range and malformed packet denials")]
CONTROLS={1,4}
RUNTIME_REPLACEMENTS=[
 ("../src/index.ts","@tria-rs/web"),("../src/gpu.ts","@tria-rs/web/gpu"),
 ("../wasm/tria_wasm.js","@tria-rs/web/wasm/tria_wasm.js"),
 ("../wasm/tria_wasm_gpu.js","@tria-rs/web/wasm/tria_wasm_gpu.js"),
 ('new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
 ('new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
TYPE_REPLACEMENTS=RUNTIME_REPLACEMENTS[:2]
NATIVE_TITLE="r103_existing_whole_snapshot_cannot_inspect_large_legal_atlas"
NATIVE_MARK="R103_TEXTURE_READ_REGION_NATIVE_LEGACY legal_atlas=4097x4096 rgba=67125248 whole_cap=67108864 tiny_caps=true no_absent_symbol=true"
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
 assert convert(out.decode("utf-8"),[(b,a) for a,b in reversed(repl)]).encode("utf-8")==source
 return out
def expected(mode):
 crop=[51,52,53,0,61,62,63,85,91,92,93,17,101,102,103,33]
 old=dict(fullBytes=48,selectedBytes=16,crop=crop,fullAndRawCapsDenied=True,editStillWholeCap=True,
          oldRawExact=True,legacyEdit=True,ownedRead=True,cloneUnchanged=True,bindingsUnchanged=True,noRender=True)
 region=dict(crop=crop,edge=[111,112,113,49],column=[11,12,13,0,51,52,53,0,91,92,93,17],
             rawHeaderWords=11,rawPacketBytes=60,rawCalls=1,wholeCalls=0,fullExact=True,negativeZeroCanonical=True,
             colorAndSamplerExact=True,rawExact=True,ownedOutput=True,unchangedRead=True,cloneUnchanged=True,
             bindingsUnchanged=True,afterRemoveDispose=True,patch=[219,31,202,0,7,9,11,255,177,44,91,13,2,4,6,128],noRender=True)
 denials=dict(js=94,rawCalls=0,coercions=0,native=6,rawTyped=14,disposedPrecall=True,unchanged=True)
 wrapper=dict(invalidPackets=30,rawCalls=33,metadataTouches=0,prototypeTouches=0,foreignOffset=True,
              ownedCopy=True,disposedDuringCall=True,unchanged=True)
 rows=[]
 for entry in ENTRIES:
  rows.append(dict(entry=entry,case="control",old=old))
  if mode=="old":
   for case in ("region-absent","denials-absent"):
    rows.append(dict(entry=entry,case=case,types=["undefined","undefined"],errorClass="TypeError",rawErrorClass="TypeError",unchanged=True))
  else:
   rows.append(dict(entry=entry,case="region",result=region))
   rows.append(dict(entry=entry,case="denials",result=denials,wrapper=wrapper))
 return rows
def validate(stdout,mode,exit_code=None,stderr=""):
 assert mode in ("old","green")
 if exit_code is not None:assert exit_code==(1 if mode=="old" else 0)
 assert not stderr,"nonempty stderr invalidates scoped witness"
 lines=stdout.splitlines()
 assert lines.count("TAP version 13")==lines.count("1..6")==1
 want={"tests":6,"suites":0,"pass":2 if mode=="old" else 6,"fail":4 if mode=="old" else 0,"cancelled":0,"skipped":0,"todo":0}
 for k,v in want.items():assert [l for l in lines if l.startswith("# "+k+" ")]==["# "+k+" "+str(v)]
 assert [l.removeprefix("# Subtest: ") for l in lines if l.startswith("# Subtest: ")]==TITLES
 found=[(i,m.groups()) for i,l in enumerate(lines) if (m:=re.fullmatch(r"(ok|not ok) (\d+) - (.+)",l))]
 assert len(found)==6
 for j,(i,(status,num,title)) in enumerate(found,1):
  red=mode=="old" and j not in CONTROLS
  assert (status,num,title)==("not ok" if red else "ok",str(j),TITLES[j-1])
  block=lines[i:(found[j][0] if j<len(found) else len(lines))]
  if red:
   for sentinel in ("  error: 'R103_TEXTURE_READ_REGION_REQUIRED'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  operator: 'fail'"):
    assert block.count(sentinel)==1
   assert any("requireApi (" in l for l in block)
  else:assert not any("failureType:" in l or "R103_TEXTURE_READ_REGION_REQUIRED" in l for l in block)
 raw=[l.removeprefix(PREFIX) for l in lines if l.startswith(PREFIX)]
 rows=[strict_json(l) for l in raw];want_rows=expected(mode)
 assert len(rows)==6 and canon(rows)==canon(want_rows)
 assert all(l==json.dumps(x,separators=(",",":"),ensure_ascii=False) for l,x in zip(raw,want_rows))
 digest=H("\n".join(raw).encode())
 if mode=="old":assert digest==OLD_RAW_SHA
 return dict(mode=mode,tests=6,passes=want["pass"],requiredRed=want["fail"],markerSha256=digest,rows=rows)
def validate_types(stdout,stderr,exit_code,mode):
 assert mode in ("old","green")
 if mode=="green":
  assert exit_code==0 and not stdout and not stderr
  return dict(mode=mode,diagnostics=[])
 assert exit_code!=0 and not stderr
 found=[]
 for l in stdout.splitlines():
  m=re.fullmatch(r"(.*r103-texture-read-region\.types\.ts)\((\d+),(\d+)\): error TS(\d+): (.+)",l)
  assert m,("unexpected TypeScript compiler output",l)
  _,line,col,code,msg=m.groups();line,col,code=map(int,(line,col,code));found.append((line,col,code))
  # Compiler suggestion variants are permitted only at these exact missing-name spans;
  # no other error, typo, module resolution mismatch or declaration diagnostic is valid.
  if line in (1,2):
   assert code in (2305,2724) and "no exported member" in msg and "'TexturePixelRegion'" in msg
   if code==2724:assert "Did you mean 'TexturePixelSnapshot'" in msg
  else:
   assert code in (2339,2551) and "Property 'readRegion' does not exist on type 'Textures'" in msg
   if code==2551:assert "Did you mean 'updateRegion'" in msg or "Did you mean 'readPixels'" in msg
 assert [(line,col) for line,col,_ in found]==[(1,64),(2,34),(6,42),(7,36)],found
 return dict(mode=mode,diagnostics=[{"line":line,"column":col,"code":code} for line,col,code in found])
def validate_native(stdout,stderr,exit_code):
 assert exit_code==0
 # Cargo compiler progress can be on stderr; do not admit a failed compile.
 assert not re.search(r"(^|\n)error(?:\[|:)",stderr)
 assert stdout.count(NATIVE_MARK)==1
 assert re.search(r"(?:^|\n)test "+NATIVE_TITLE+r" \.\.\. (?:"+re.escape(NATIVE_MARK)+r"\n)?ok(?:\n|$)",stdout)
 assert re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;",stdout)
 return dict(legacyNativeTests=1,marker=NATIVE_MARK,noAbsentSymbol=True,largeAtlasBytes=67125248,wholeCap=67108864)
if __name__=="__main__":
 import argparse
 p=argparse.ArgumentParser();p.add_argument("mode",choices=["old","green"])
 p.add_argument("stdout",type=Path);p.add_argument("stderr",type=Path);p.add_argument("exit",type=int)
 g=p.add_mutually_exclusive_group();g.add_argument("--types",action="store_true");g.add_argument("--native",action="store_true")
 a=p.parse_args();s=a.stdout.read_text();e=a.stderr.read_text()
 out=validate_native(s,e,a.exit) if a.native else validate_types(s,e,a.exit,a.mode) if a.types else validate(s,a.mode,a.exit,e)
 print(json.dumps(out,sort_keys=True,indent=2))

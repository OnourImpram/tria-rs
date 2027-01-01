#!/usr/bin/env python3
"""R107 OLD-first existing batch write transport witness; strict raw observations, no fixture replay."""
import argparse,hashlib,json,re
from pathlib import Path
SOURCE_SHA="02df87685d31efdc1f6316ecf3b865730fc625cadca9d58c3f53dc846c11cc8c"
INSTALLED_SHA="48f6b923fc8d40200f6849d513caffdccdfe42389f38e9a4e51b402b46afc000"
SOURCE_TYPE_SHA="e4f84d58909000c67c0ab8fc0e05d8d383afa2758a584e3b43e8ccf299171244"
INSTALLED_TYPE_SHA="01be54c30625576218310cefcb866154ac52f5a06f69c6223ea83a557358d394"
NATIVE_SOURCE_SHA="5005ba128d6a8734a1ce1c572d873e2f4a835f951eee2181d49d910efbb15de7"
OLD_RAW_SHA="e7aa0bb1f167dd9b7c4ad7935427befe99dcce65827552de04f3b8d40ea2e903"
PREFIX="# R107_BATCH_TRANSPORT "
ENTRIES=("CPU","GPU-capable CPU")
CASES=("fixed-control","detached-control","large-control","mixed","storage","malformed","lifetime")
TITLE_SUFFIXES=(
 "fixed typed offsets, own metadata and atomic packed controls",
 "detached buffers reject before any partner read or native call",
 "ten thousand fixed typed batch records retain both real update routes",
 "mixed typed partner snapshot precedes every ordinary array read",
 "shared and resizable backing storage is denied before native mutation",
 "hostile primitive conversion and inherited array holes are never read",
 "disposed owner stops all later caller reads before any raw call",
)
TITLES=[entry+": R107 "+title for entry in ENTRIES for title in TITLE_SUFFIXES]
MODES=(("matrix",16),("trs",10))
MIXED=("typed-id-index","typed-id-length","typed-value-index","typed-value-length")
STORAGE=("sab-id","sab-value","rab-id","rab-value","rab-oob-pair","sab-empty","rab-empty")
MALFORMED=("id-coercion","value-coercion","inherited-id","inherited-value")
LIFETIME=("already-disposed","id-accessor","value-accessor","length-accessor")
REPLACE=[
 ("../src/index.ts","@tria-rs/web"),("../src/gpu.ts","@tria-rs/web/gpu"),
 ("../wasm/tria_wasm.js","@tria-rs/web/wasm/tria_wasm.js"),("../wasm/tria_wasm_gpu.js","@tria-rs/web/wasm/tria_wasm_gpu.js"),
 ('new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
 ('new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)','new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
]
NATIVE_NAMES=("r107_existing_matrix_packed_atomic_order_and_exact_position","r107_existing_trs_packed_atomic_order_and_exact_bits")
NATIVE_MARKERS=(
 "R107_BATCH_NATIVE_LEGACY matrix exact_position=true duplicate_last=true invalid_later=true unknown_later=true stale_later=true empty=true",
 "R107_BATCH_NATIVE_LEGACY trs exact_bits=true duplicate_last=true invalid_later=true unknown_later=true stale_later=true empty=true",
)

def sha(b):return hashlib.sha256(b).hexdigest()
def literal(value):return json.dumps(value,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def strict_json(s):
 def pairs(items):
  d={}
  for k,v in items:
   assert k not in d,"duplicate JSON key"
   d[k]=v
  return d
 return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def convert(source,rr):
 for a,b in rr:
  assert source.count(a)==1 and b not in source,("wrong replacement",a)
  source=source.replace(a,b)
 return source
def installed(source,types=False):
 assert sha(source)==(SOURCE_TYPE_SHA if types else SOURCE_SHA)
 rr=REPLACE[:2] if types else REPLACE;b=convert(source.decode(),rr).encode()
 assert sha(b)==(INSTALLED_TYPE_SHA if types else INSTALLED_SHA)
 assert convert(b.decode(),[(y,x) for x,y in reversed(rr)]).encode()==source
 return b

def returned(n):return {"rejected":False,"count":n,"error":"none"}
def rejected(error="rejected"):return {"rejected":True,"count":None,"error":error}

def expected(phase):
 assert phase in ("old","new");old=phase=="old"
 results=[]
 for entry in ENTRIES:
  results.extend([
   {"entry":entry,"case":"fixed-control","modes":2,"crossRealmOffset":True,"metadataReads":0,
    "duplicateLast":True,"dense":True,"atomicLater":True,"unknownLater":True,"staleLater":True,"ordinaryEmpty":True,"exactTrsBits":True},
   {"entry":entry,"case":"detached-control","modes":2,"cases":8,"detachedIncludingEmpty":True,"partnerReads":0,"rawCalls":0,"unchanged":True},
   {"entry":entry,"case":"large-control","records":10000,"trs":10000,"matrix":10000,"authoredExact":True,"matrixExact":True},
  ])
  rows=[]
  for mode,_ in MODES:
   for kind in MIXED:
    id_partner=kind.startswith("typed-id")
    rows.append({"mode":mode,"kind":kind,**returned(1),"reads":1,"rawCalls":1,"external":1 if id_partner else 99,
                 "positions":([1,9] if id_partner else [99,2]) if old else [9,2]})
  results.append({"entry":entry,"case":"mixed","rows":rows})
  rows=[]
  for mode,stride in MODES:
   for kind in STORAGE:
    empty=kind.endswith("empty") or kind=="rab-oob-pair"
    rows.append({"mode":mode,"kind":kind,"lens":[0,0] if empty else [1,stride],
                 **(returned(0 if empty else 1) if old else rejected()),"rawCalls":int(old),
                 "positions":[9,2] if old and not empty else [1,2]})
  results.append({"entry":entry,"case":"storage","rows":rows})
  rows=[]
  for mode,_ in MODES:
   for kind in MALFORMED:
    inherited=kind.startswith("inherited")
    rows.append({"mode":mode,"kind":kind,**(returned(1) if old and inherited else rejected()),
                 "hook":int(old),"rawCalls":int(old and inherited),"positions":[9,2] if old and inherited else [1,2]})
  results.append({"entry":entry,"case":"malformed","rows":rows})
  rows=[]
  for mode,_ in MODES:
   for kind in LIFETIME:
    rows.append({"mode":mode,"kind":kind,**rejected("raw-after-dispose" if old else "disposed"),
                 "disposed":1,"laterReads":int(old),"rawCalls":int(old)})
  results.append({"entry":entry,"case":"lifetime","rows":rows})
 return results

def validate(stdout,stderr,rc,phase):
 old=phase=="old";assert phase in ("old","new") and rc==(1 if old else 0) and stderr==""
 lines=stdout.splitlines()
 assert lines.count("TAP version 13")==lines.count("1..14")==1
 assert [l.removeprefix("# Subtest: ") for l in lines if l.startswith("# Subtest: ")]==TITLES
 results=[(i,l) for i,l in enumerate(lines) if re.match(r"^(ok|not ok) [1-9][0-9]* - ",l)]
 healthy=(1,2,3,8,9,10)
 want=[f"{'not ok' if old and i not in healthy else 'ok'} {i} - {name}" for i,name in enumerate(TITLES,1)]
 assert [l for i,l in results]==want
 for j,(i,l) in enumerate(results):
  tail=results[j+1][0] if j+1<len(results) else len(lines);block=lines[i:tail]
  issues=[x for x in block if x.startswith(("  failureType:","  error:","  code:","  name:","  operator:"))]
  if old and j+1 not in healthy:
   assert issues==["  failureType: 'testCodeFailure'","  error: |-","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  operator: 'deepStrictEqual'"],issues
   assert block.count("    R107_BATCH_TRANSPORT_REQUIRED "+CASES[j%7])==1
   assert any("target (" in s and "r107-batch-transport.test.mjs:" in s for s in block)
  else:assert not issues
 assert [l for l in lines if l.startswith(("# tests ","# suites ","# pass ","# fail ","# cancelled ","# skipped ","# todo "))]==[
  "# tests 14","# suites 0",f"# pass {6 if old else 14}",f"# fail {8 if old else 0}","# cancelled 0","# skipped 0","# todo 0"]
 raw=[l.removeprefix(PREFIX) for l in lines if l.startswith(PREFIX)]
 assert len(raw)==sum("R107_BATCH_TRANSPORT " in l for l in lines)==14
 rows=expected(phase);assert [strict_json(s) for s in raw]==rows and raw==[literal(r) for r in rows]
 digest=sha("\n".join(raw).encode());assert digest==sha("\n".join(literal(r) for r in rows).encode())
 if old:assert digest==OLD_RAW_SHA
 assert sum("R107_BATCH_TRANSPORT_REQUIRED " in l for l in lines)==(8 if old else 0)
 return {"phase":phase,"tests":14,"passed":6 if old else 14,"requiredRed":8 if old else 0,
         "markerRows":14,"markerSha256":digest,"literalRows":raw,"sourceFixtureSha256":SOURCE_SHA,"installedFixtureSha256":INSTALLED_SHA}

def validate_types(stdout,stderr,rc,phase):
 assert phase in ("old","new") and rc==0 and stdout==stderr==""
 return {"phase":phase,"diagnostics":[]}

def validate_native(stdout,stderr,rc,phase):
 assert phase in ("old","new") and rc==0 and not re.search(r"(^|\n)error(?:\[|:)",stderr)
 lines=stdout.splitlines();assert lines.count("running 2 tests")==1
 names=[];markers=[]
 for line in lines:
  m=re.fullmatch(r"test (r107_existing_[a-z_]+) \.\.\. (R107_BATCH_NATIVE_LEGACY .+)",line)
  if m:names.append(m[1]);markers.append(m[2])
  elif line.startswith("test r107_existing_"):
   m=re.fullmatch(r"test (r107_existing_[a-z_]+) \.\.\. (?:ok)?",line);assert m;names.append(m[1])
  elif line.startswith("R107_BATCH_NATIVE_LEGACY "):markers.append(line)
 assert tuple(names)==NATIVE_NAMES and tuple(markers)==NATIVE_MARKERS
 assert sum("R107_BATCH_NATIVE_LEGACY " in l for l in lines)==2
 summaries=[l for l in lines if l.startswith("test result:")]
 assert len(summaries)==1 and re.fullmatch(r"test result: ok\. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [\d.]+s",summaries[0])
 return {"phase":phase,"tests":2,"passed":2,"markers":markers,"markerSha256":sha("\n".join(markers).encode()),"nativeSourceSha256":NATIVE_SOURCE_SHA}

if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest="cmd",required=True)
 q=sp.add_parser("installed");q.add_argument("source",type=Path);q.add_argument("target",type=Path);q.add_argument("--types",action="store_true")
 for n in ("runtime","types","native"):
  q=sp.add_parser(n);q.add_argument("phase",choices=("old","new"));q.add_argument("stdout",type=Path);q.add_argument("stderr",type=Path);q.add_argument("exit",type=Path)
 a=p.parse_args()
 if a.cmd=="installed":a.target.write_bytes(installed(a.source.read_bytes(),a.types))
 else:
  fn={"runtime":validate,"types":validate_types,"native":validate_native}[a.cmd]
  print(json.dumps(fn(a.stdout.read_text(),a.stderr.read_text(),int(a.exit.read_text()),a.phase),sort_keys=True,separators=(",",":")))

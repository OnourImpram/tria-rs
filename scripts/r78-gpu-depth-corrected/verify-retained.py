#!/usr/bin/env python3
"""No historical tolerance. Current actual assertions and literal prior raw maps join separately."""
import argparse,hashlib,json,re
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("evidence");p.add_argument("anchors");p.add_argument("out");a=p.parse_args()
d=Path(a.evidence);anchors=json.loads(Path(a.anchors).read_bytes())
H=lambda b:hashlib.sha256(b).hexdigest()
m=lambda b:dict(bytes=len(b),sha256=H(b))
out={"scope":"Actual native software Vulkan controls with strict prior complete raw map; no physical performance claim.","verified":False,"current":{},"historicalDifferences":{}}
try:
 assert set(anchors)=={"r77","r76"}
 for lane,prior in anchors.items():
  folder=d/lane;log=(d/(lane+".log")).read_bytes();s=log.decode()
  assert (d/(lane+".exit")).read_bytes()==b"0\n"
  assert "panicked at" not in s and re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;",s),lane
  lines=re.findall(r"^(?:test \w+ \.\.\. )?("+prior["marker"]+r"[^\n]+)",s,re.M)
  ads=[x for x in lines if prior["marker"]+"ADAPTER "in x]
  rows=[x for x in lines if prior["marker"]+"ADAPTER "not in x]
  assert rows==prior["markers"],lane
  assert len(ads)==6 and [x.split(" AdapterInfo {")[0]for x in ads]==prior["adapterPrefixes"],lane
  assert all("llvmpipe"in x.lower()and "device_type: Cpu"in x and "backend: Vulkan"in x for x in ads),lane
  assert folder.is_dir()and not folder.is_symlink()and all(q.is_file()and not q.is_symlink()for q in folder.iterdir()),lane
  raw={q.name:m(q.read_bytes())for q in folder.iterdir()}
  assert len(raw)==234 and set(raw)==set(prior["raw"]),lane
  differs=[n for n in sorted(raw)if raw[n]!=prior["raw"][n]]
  out["current"][lane]={"actualLog":m(log),"adapters":ads,"markers":len(rows),"raw":raw,"currentOracleExact":True,"prior":{k:v for k,v in prior.items()if k in ("archive","artifact","run","receipt","oldManifest")},"historicalExact":not differs}
  out["historicalDifferences"][lane]=differs
 # Existing focused current runtime checks, no historical raw claim.
 for lane,terminal,count,ad in (("r68-pair","R68_PAIR_SUMMARY rows=12 gaps=0",3,"R68_PAIR_ADAPTER"),("r68-order","R68_ORDER_SUMMARY rows=2 gaps=0 raw=6",1,"R68_ORDER_ADAPTER"),("r54-bundle","R54_FINISHED rows=114 target_red=0",3,"R54_ADAPTER")):
  s=(d/(lane+".log")).read_text()
  assert (d/(lane+".exit")).read_bytes()==b"0\n"and terminal in s and s.count(terminal)==1 and "panicked at"not in s and re.search(r"test result: ok\. 1 passed; 0 failed;",s),lane
  ads=re.findall(r"^(?:test [^ ]+ \.\.\. )?("+ad+r"[^\n]+)",s,re.M)
  assert len(ads)==count and all("llvmpipe"in x.lower()and "device_type: Cpu"in x and "backend: Vulkan"in x for x in ads),lane
  out["current"][lane]={"actualLog":m(s.encode()),"selectedTestPassed":True,"terminal":terminal,"adapters":ads}
 assert sum(len(v)for v in out["historicalDifferences"].values())==0,"strict prior raw mismatch"
 out["verified"]=True
finally:
 Path(a.out).write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
assert out["verified"]
print(json.dumps(dict(verified=True,currentRaw=468,historicalExact=468,focusedNativeTests=3),sort_keys=True))

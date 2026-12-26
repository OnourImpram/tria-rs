#!/usr/bin/env python3
"""Extract only exact official r188 OBJ/MTL module members from root-provided tar."""
import argparse,hashlib,json,tarfile
from pathlib import Path
TAR_SHA="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
PINS={
"examples/jsm/loaders/OBJLoader.js":"355484026ac163fdeceececaa943b0473a2e169444015cd2209cc7d27b5b894d",
"examples/jsm/loaders/MTLLoader.js":"19ea5563d215d4b2bb4ac2f8d84a6f2cb208d0ef560c7c4946e09ac6c29a919e",
"build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
"build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
"package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
"LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc",
}
def H(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
 if not ok:raise ValueError(msg)
def main():
 p=argparse.ArgumentParser();p.add_argument("--tar",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
 raw=a.tar.read_bytes();need(len(raw)==4490394 and H(raw)==TAR_SHA,"exact official npm tar")
 chosen={}
 with tarfile.open(a.tar,"r:gz") as tf:
  members=tf.getmembers()
  for name,d in PINS.items():
   m=[m for m in members if m.name=="package/"+name]
   need(len(m)==1 and m[0].isfile(),"exact regular selected member "+name)
   f=tf.extractfile(m[0]);need(f is not None,"read member")
   with f:b=f.read()
   need(len(b)==m[0].size and H(b)==d,"exact selected member pin "+name);chosen[name]=b
 a.out.mkdir(parents=True,exist_ok=False)
 for name,b in chosen.items():
  target=a.out/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
 report=dict(classification="exact_official_three_r188_OBJ_MTL_loader_members",archive=dict(bytes=len(raw),sha256=TAR_SHA),files={n:dict(bytes=len(b),sha256=H(b)) for n,b in chosen.items()})
 a.receipt.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()

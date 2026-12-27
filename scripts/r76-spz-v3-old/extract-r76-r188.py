#!/usr/bin/env python3
"""Exact safe official npm r188 SPZ-loader closure, only root-provided archive."""
import argparse,hashlib,json,tarfile
from pathlib import Path
PINS={
"package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
"LICENSE":(1081,"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc"),
"build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
"build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
"examples/jsm/loaders/SPZLoader.js":(16941,"bc83c94d96c69a939d77dd7d9d8db2431ba24f441a41718d70e98bd99c2f1f48"),
"examples/jsm/libs/fflate.module.js":(95583,"51f7e38ab3b2c7b4bb55f54922c4a1adbd2d634423671b73334e52b39c3501cd"),
"examples/jsm/libs/zstddec.module.js":(84751,"43e472ea4faae0f3c28b28ed3fb0da9771e526f9d9be70d2c93d906c16718d16"),
"examples/jsm/utils/GaussianSplatUtils.js":(5586,"4b9b010149b3e1a7673de37638365e937e005a03ba706e4cd81301b717d30f54")}
def digest(b):return hashlib.sha256(b).hexdigest()
def req(v,m):
 if not v:raise ValueError(m)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ("tar","out","receipt"):p.add_argument("--"+n,type=Path,required=True)
 a=p.parse_args();b=a.tar.read_bytes();req(len(b)==4490394 and digest(b)=="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9","exact immutable official archive")
 req(not a.out.exists() and not a.receipt.exists(),"fresh upstream extraction")
 a.out.mkdir(parents=True);files={}
 with tarfile.open(a.tar,"r:gz") as t:
  members=t.getmembers()
  for n,(size,sha) in PINS.items():
   ms=[m for m in members if m.name=="package/"+n];req(len(ms)==1 and ms[0].isfile() and ms[0].size==size,"unique exact safe official member "+n)
   b=t.extractfile(ms[0]).read();req(len(b)==size and digest(b)==sha,"exact official member bytes "+n)
   dst=a.out/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(b);files[n]=dict(bytes=size,sha256=sha)
 req(json.loads((a.out/"package.json").read_bytes())["version"]=="0.188.0","official version")
 a.receipt.write_text(json.dumps(dict(archive=dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),files=files),sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()

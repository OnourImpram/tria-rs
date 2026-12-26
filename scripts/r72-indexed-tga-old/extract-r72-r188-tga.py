#!/usr/bin/env python3
"""Extract only the five exact official r188 members from a root-provided tar."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile

TAR_SHA="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
PINS={
"examples/jsm/loaders/TGALoader.js":"034c95f0a27380ec2ce14aa0a5eb2a937444fd90ccc95f6be58c4cf3c283a2b4",
"build/three.module.js":"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d",
"build/three.core.js":"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7",
"package.json":"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196",
"LICENSE":"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc",
}
def H(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def main():
    p=argparse.ArgumentParser();p.add_argument("--tar",type=Path,required=True);p.add_argument("--out",type=Path,required=True);p.add_argument("--receipt",type=Path,required=True);p.add_argument("--check-existing",action="store_true");a=p.parse_args()
    raw=a.tar.read_bytes();need(len(raw)==4490394 and H(raw)==TAR_SHA,"official npm tar exact")
    chosen={}
    with tarfile.open(a.tar,"r:gz") as tf:
        members=tf.getmembers()
        for name,sha in PINS.items():
            matches=[m for m in members if m.name=="package/"+name]
            need(len(matches)==1 and matches[0].isfile(),"exact regular single member "+name)
            f=tf.extractfile(matches[0]);need(f is not None,"member readable "+name)
            with f:b=f.read()
            need(len(b)==matches[0].size and H(b)==sha,"exact member pin "+name)
            chosen[name]=b
    if a.check_existing:
        need(a.out.is_dir(),"shared exact reference must exist")
        for name,b in chosen.items():
            target=a.out/name
            need(target.is_file() and not target.is_symlink() and target.read_bytes()==b,"shared member differs from root tar: "+name)
    else:
        a.out.mkdir(parents=True,exist_ok=False)
        for name,b in chosen.items():
            target=a.out/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
    report={"classification":"exact_official_three_r188_loader_members",
            "mode":"verified-existing" if a.check_existing else "extracted-five-members",
            "archive":{"bytes":len(raw),"sha256":TAR_SHA},"files":{n:{"bytes":len(b),"sha256":H(b)} for n,b in chosen.items()}}
    a.receipt.write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()

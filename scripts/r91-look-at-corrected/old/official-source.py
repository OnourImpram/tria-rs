#!/usr/bin/env python3
"""Verify exact genuine r188 source tar and actual extracted modules before Node."""
import hashlib,json,sys,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/"official-source-pins.json").read_bytes())
def info(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def verify(path,root):
    b=path.read_bytes();assert info(b)==PINS["tar"]
    with tarfile.open(path,"r:gz")as t:
        names=t.getmembers();seen={}
        for n,w in PINS["modules"].items():
            matches=[m for m in names if m.name==n];assert len(matches)==1 and matches[0].isfile()
            data=t.extractfile(matches[0]).read();f=root/n
            assert info(data)==w and f.is_file()and not f.is_symlink()and f.read_bytes()==data
            seen[n]=info(data)
        package=json.loads((root/"package/package.json").read_bytes())
        assert package["name"]=="three"and package["version"]==PINS["version"]
    print(json.dumps(dict(tar=info(b),modules=seen,version=PINS["version"],revision=PINS["revision"],scope=PINS["scope"]),sort_keys=True,indent=2))
if __name__=="__main__":verify(Path(sys.argv[1]),Path(sys.argv[2]))

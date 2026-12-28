#!/usr/bin/env python3
"""R89 genuine pinned Three.js r188 positive PCD parser-only reference."""
import argparse,io,tarfile
from common import *
TAR=dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9")
SELECTED={
 "package/package.json":dict(bytes=3818,sha256="6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
 "package/build/three.core.js":dict(bytes=1500994,sha256="d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
 "package/build/three.module.js":dict(bytes=675006,sha256="39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
 "package/examples/jsm/loaders/PCDLoader.js":dict(bytes=16733,sha256="5931640bfcba801effbf6d6c5e73fdb318488d310dff14bf46aea016e867bf79")
}
def main():
    ap=argparse.ArgumentParser()
    for n in ("repo","tar","out","work"):ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args();r=a.repo.resolve();o=a.out.resolve();w=a.work.resolve()
    need(not o.exists()and not o.is_relative_to(r)and not w.exists()and not w.is_relative_to(r),"isolated fresh official evidence")
    o.mkdir(parents=True);w.mkdir(parents=True);rc=1
    try:
        p,src=source(r);dump(o/"source-pin.json",src);g=guard(r);raw=a.tar.read_bytes();need(M(raw)==TAR,"exact prior official shared tar")
        with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
            for n,pin in SELECTED.items():
                ms=[m for m in t.getmembers()if m.name==n];need(len(ms)==1 and ms[0].isfile()and ms[0].size==pin["bytes"],"one exact regular official member "+n)
                b=t.extractfile(ms[0]).read();need(M(b)==pin,"exact selected source "+n)
                dest=w/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
                if n=="package/package.json":need(load(b)["version"]=="0.188.0","exact package version")
        dump(o/"official-source.json",dict(tar=TAR,members=SELECTED,selectionOnly=True))
        b,e,c=capture(o,"node-version",["node","--version"],r);need(c==0 and b==b"v24.22.3\n"and not e,"actual pinned Node")
        b,e,c=capture(o,"oracle",["node",r/"scripts/r89-pcd-export-official.mjs",w/"package"],r)
        v=g["official"](b.decode(),e.decode(),c);dump(o/"oracle.receipt.json",v)
        need(not status(r),"canonical source unchanged")
        dump(o/"official-join.json",dict(allExact=True,actualTwoPositiveParserRows=True,noExporterParityClaim=True,noRendererParityClaim=True,tar=TAR,members=SELECTED,receipt=v))
        dump(o/"summary.json",dict(classification="official_positive_reference",lane="official",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="official",type=type(exc).__name__,error=str(exc)))
    finally:
        (o/"final-status.txt").write_bytes(status(r));finalize(o,"official")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()

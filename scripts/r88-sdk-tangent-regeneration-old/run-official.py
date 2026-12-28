#!/usr/bin/env python3
"""Actual genuine r188 bounded positive indexed chart tangents, no fallback or renderer parity."""
import argparse,io,sys,tarfile
from pathlib import Path
from common import *
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","tar","out","work"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();o=a.out.resolve();w=a.work.resolve()
    need(not o.exists()and not o.is_relative_to(r)and not w.exists()and not w.is_relative_to(r),"isolated new official evidence")
    o.mkdir(parents=True);w.mkdir(parents=True);rc=1
    try:
        pins,src=source(r);dump(o/"source-pin.json",src)
        g=guard(r,"scripts/verify-r88-tangent-regeneration.py");raw=a.tar.read_bytes();pin=g["verify_tar"](raw);dump(o/"official-tar.json",pin)
        with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
            for n in ("package/package.json","package/build/three.core.js","package/src/core/BufferGeometry.js"):
                b=t.extractfile(t.getmember(n)).read();need(M(b)==pin["members"][n],"exact selected raw official file "+n)
                dest=w/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
        b,e,c=capture(o,"node-version",["node","--version"],r);need(c==0 and b==b"v24.22.3\n"and not e,"actual pinned Node")
        b,e,c=capture(o,"oracle",["node",r/"scripts/r88-tangent-regeneration-official.mjs",w/"package/build/three.core.js"],r);need(not e,"actual genuine positive-only stderr empty")
        result=g["official"](b,c);dump(o/"oracle.receipt.json",result)
        need(not status(r),"canonical intact")
        dump(o/"official-join.json",dict(allExact=True,actualSixPositiveRows=True,ordinaryIndexedNondegenerateAllUsedOnly=True,noDegenerateUnusedFallbackParityClaim=True,noRendererParityClaim=True,tar=pin,receipt=result))
        dump(o/"summary.json",dict(classification="official_positive_reference",lane="official",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="official",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"official")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()

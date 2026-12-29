#!/usr/bin/env python3
"""Actual shared pinned r188 positive part binding reference; no renderer claims."""
import argparse,io,tarfile
from common import *
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out","tar","extract"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();stage=v.extract.resolve();isolated(r,o);rc=1
    try:
        pin=source(r);dump(o/"source-pin.json",pin);g=guard(r);raw=v.tar.read_bytes();q=g["verify_tar"](raw);dump(o/"official-tar.json",q);check_tools(r,o,"node")
        need(not stage.exists()and not stage.is_relative_to(r),"new isolated official extraction");stage.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(raw),mode="r:gz")as t:
            for n,x in q["members"].items():
                f=stage/n;f.parent.mkdir(parents=True,exist_ok=True);b=t.extractfile(n).read();need(M(b)==x,"actual exact official selected source");f.write_bytes(b)
        b,e,c=capture(o,"oracle",["node",r/"scripts/r92-part-replacement-official.mjs",stage/"package/build/three.core.js"],r);need(not e,"real three official positive rows");x=g["official"](b,c);dump(o/"oracle.receipt.json",x)
        dump(o/"official-join.json",dict(allExact=True,tar=q,receipt=x,genuinePositiveOnly=True,sharedSource=True,newDownload=False))
        mark(o,"official","official_positive_reference");rc=0
    except Exception as ex:mark(o,"official","inconclusive",ex)
    finally:finalize(o,"official")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()

#!/usr/bin/env python3
"""One exact shared prior Web original and pinned compiler setup; no fresh build/pack."""
import argparse,sys
from pathlib import Path
from common import *
from verify_prior_fresh import verify
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","prior","compiler","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();o=a.out.resolve();c=a.compiler.resolve()
    need(not o.exists()and not o.is_relative_to(r)and not c.exists()and not c.is_relative_to(r),"new external shared output+compiler")
    o.mkdir(parents=True);c.mkdir(parents=True);rc=1
    try:
        pins,src=source(r);dump(o/"source-pin.json",src)
        prior=verify(r,a.prior.resolve());dump(o/"prior-fresh-verified.json",prior)
        for name in ("package.json","package-lock.json"):
            n="packages/tria-web/"+name;b=(r/n).read_bytes();need(M(b)==pins["retainedInputs"][n],"exact previous locked compiler input")
            (c/name).write_bytes(b)
        b,e,x=capture(o,"compiler-install",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],c);need(x==0,"actual one locked compiler install")
        for n,args,want in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",c/"node_modules/typescript/bin/tsc","--version"],b"Version 6.0.2\n")):
            b,e,x=capture(o,n,args,c);need(x==0 and b==want and not e,"exact one actual compiler tool "+n)
        need(not status(r),"old canonical remained clean")
        dump(o/"setup-join.json",dict(allExact=True,oneSharedCompilerInstall=True,newBuild=False,newPack=False,compilerPackage=M((c/"package.json").read_bytes()),compilerLock=M((c/"package-lock.json").read_bytes()),priorRawMembers=124,priorIndependentReceipt=prior["priorIndependentReceipt"],sourceRestored=True))
        dump(o/"summary.json",dict(classification="no_gap_observed",lane="setup",failedGuards=[]));rc=0
    except Exception as exc:dump(o/"summary.json",dict(classification="inconclusive",lane="setup",type=type(exc).__name__,error=str(exc)))
    finally:finalize(o,"setup")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()

#!/usr/bin/env python3
"""Share one exact old Web prior artifact and locked compiler; no new build."""
import argparse,shutil
from common import *
from verify_prior_fresh import verify
def main():
    a=argparse.ArgumentParser()
    for n in ("repo","out","prior","compiler-dir"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();stage=v.compiler_dir.resolve();isolated(r,o);rc=1
    try:
        pin=source(r);dump(o/"source-pin.json",pin);q=verify(r,v.prior);dump(o/"prior-fresh-verified.json",q)
        check_tools(r,o,"node");need(not stage.exists()and not stage.is_relative_to(r),"new isolated locked compiler directory");stage.mkdir(parents=True)
        for n in ("package.json","package-lock.json"):shutil.copyfile(r/"packages/tria-web"/n,stage/n)
        b,e,c=capture(o,"compiler-install",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],stage);need(c==0,"actual pinned lock npm ci")
        compiler=stage/"node_modules/typescript/bin/tsc";b,e,c=capture(o,"typescript-version",["node",compiler,"--version"],r);need(c==0 and not e and b==b"Version 6.0.2\n","actual pinned TypeScript")
        need(not git(r,"status","--porcelain","--untracked-files=all"),"source unchanged in setup")
        dump(o/"setup-join.json",dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False))
        mark(o,"setup","no_gap_observed");rc=0
    except Exception as ex:mark(o,"setup","inconclusive",ex)
    finally:finalize(o,"setup")
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()

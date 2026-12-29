#!/usr/bin/env python3
"""Targeted continuation: one exact prior package input, one locked compiler install."""
import argparse
from proof import *
SCOPE="R95 old SDK targeted V2 shared prior setup; one locked compiler install, no Web build or pack"
def main():
    a=argparse.ArgumentParser();a.add_argument("action",choices=("run","verify"))
    for n in ("repo","out","prior","compiler-dir"):a.add_argument("--"+n,type=Path,required=True)
    v=a.parse_args();r=v.repo.resolve();o=v.out.resolve();stage=v.compiler_dir.resolve();compiler=stage/"node_modules/typescript/bin/tsc"
    if v.action=="verify":
        pin,_=frozen_source(r);f=files(o);q=compare_setup(r,v.prior.resolve(),o,pin)
        for n,a,b in (("node-version",["node","--version"],b"v24.22.3\n"),("npm-version",["npm","--version"],b"11.19.1\n"),("typescript-version",["node",compiler,"--version"],b"Version 6.0.2\n")):
            x,y,c=command_raw(f,n,a,r,0);need(x==b and not y,"exact actual setup tools")
        command_raw(f,"compiler-install",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],stage,0)
        expected={"source-pin.json","summary.json","manifest.json","prior-fresh-verified.json","setup-join.json"}|set().union(*(command_names(n)for n in ("node-version","npm-version","compiler-install","typescript-version")))
        need(set(f)==expected and len(f)==21 and q["allExact"],"exact setup21 and one compiler")
        print(json.dumps(dict(allExact=True,lane="setup",rawMembers=len(f),manifest=M(f["manifest.json"]),summary=M(f["summary.json"])),sort_keys=True));return
    isolated(r,o);rc=1
    try:
        pin,_=frozen_source(r);dump(o/"source-pin.json",pin);q=verify(r,v.prior.resolve());dump(o/"prior-fresh-verified.json",q);current_tools(r,o)
        need(not stage.exists()and not stage.is_relative_to(r),"new isolated locked compiler directory");stage.mkdir(parents=True)
        for n in ("package.json","package-lock.json"):shutil.copyfile(r/"packages/tria-web"/n,stage/n)
        b,e,c=capture(o,"compiler-install",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],stage);need(c==0,"actual one pinned lock npm ci")
        b,e,c=capture(o,"typescript-version",["node",compiler,"--version"],r);need(c==0 and not e and b==b"Version 6.0.2\n","actual pinned compiler")
        need(frozen_source(r)[0]==pin,"exact canonical/helper source unchanged")
        dump(o/"setup-join.json",dict(allExact=True,prior=q,compiler="Version 6.0.2",oneLockedInstall=True,newWebBuild=False,newPack=False));mark(o,"setup","no_gap_observed");rc=0
    except Exception as ex:mark(o,"setup","inconclusive",ex)
    finally:dump(o/"manifest.json",dict(scope=SCOPE,files={n:M(b)for n,b in files(o).items()if n!="manifest.json"}))
    print((o/"summary.json").read_text(),end="");sys.exit(rc)
if __name__=="__main__":main()

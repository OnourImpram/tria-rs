#!/usr/bin/env python3
"""Require the exact already-admitted original downloaded by the hosted action."""
import argparse,json,runpy
from pathlib import Path

def replay(prior,old_source):
    d=old_source/"scripts/r69-baked-lightmap-old"
    v=runpy.run_path(str(d/"verify-old-manifest.py"))
    need=v["need"];sha=v["sha"];dump=v["dump"];g=lambda *a:v["git"](old_source,*a).decode().strip()
    need(g("rev-parse","HEAD")=="a87a1270af7c6ff58bcf5552d38e9f8cbf612d61" and
         g("rev-parse","HEAD^{tree}")=="b058fcb8d7baa419b424526e77bc59067abb54be" and
         g("rev-parse","HEAD^")=="3b08a9041c998178bad8d8633e04759ef608f528","literal admitted old helper source")
    manifest=prior/"scope-manifest.json"
    b=manifest.read_bytes();need(sha(b)=="e080eb8f1aa7bd6f4a95f6574891ef158512d74474d4e42e84c3800ff5ce22a7","literal admitted old manifest")
    need(sha((prior/"verified.json").read_bytes())=="1e56114ccdbe7bddc627a8cfab2a8e1b36a0d7a0b0bed332da38378674c07071",
         "literal admitted old primary")
    files={}
    for p in prior.rglob("*"):
        need(not p.is_symlink(),"no prior symlink")
        if p.is_dir() or p==manifest:continue
        need(p.is_file(),"regular prior original")
        files[p.relative_to(prior).as_posix()]=v["row"](p.read_bytes())
    files=dict(sorted(files.items()))
    proof=v["verify"](prior,old_source,d/"source-and-helper.sha256",files)
    need(b==dump(dict(verified=True,complete=True,proof=proof,files=files)),"all419 old literal members and exact replay")
    return dict(verified=True,oldHelper=g("rev-parse","HEAD"),oldTree=g("rev-parse","HEAD^{tree}"),
                oldManifestSha256=sha(b),oldPrimarySha256=proof["primaryReceiptSha256"],oldRows=proof["rawCount"],
                oldRed=proof["fullOldRed"],originalRun=51954335793,artifact=17914088470)

def main():
    p=argparse.ArgumentParser()
    for k in ("prior","old-source","out"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args()
    if a.out.exists():raise AssertionError("fresh old replay receipt")
    r=replay(a.prior,a.old_source)
    a.out.write_text(json.dumps(r,indent=2,sort_keys=True)+"\n")
    print("R69_BAKED_OLD_LITERAL_REPLAY_PASS 419 393 22")

if __name__=="__main__":main()

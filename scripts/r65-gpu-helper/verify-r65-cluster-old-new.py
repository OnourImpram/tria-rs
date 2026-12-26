#!/usr/bin/env python3
"""Exact old/current bridge; any unexplained cross-run drift remains failure."""
import argparse
import hashlib
import json
from pathlib import Path

MODES=("full1","full4","tier1")
KINDS=("point","spot")
TARGETS=("x_pos","x_neg","y_pos","y_neg","corner","edge","outer_corner")
CONTROLS=("interior","same_cell","reset","ortho")
ROLES=("dark","all","clustered","repeat")
BYTES=257*257*4
PIN="54d2e3ed066d61b3230a5011a42c781a44b25deea3327bdb5b93ec7dc0d91ef7"
def need(x,msg):
    if not x: raise AssertionError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def compare(old,new):
    need(old["oldProviderArtifact"]==17897820821 and old["oldProviderSha256"]==
        "6523337f1d53b8aa8a847b9abe3bb3b7eb51bd22b37493ff909f9614425a6625"
        and old["oldGuardSha256"]==PIN,"historical exact provider")
    need(new["verified"] is True and new["phase"]=="corrected" and new["targets"]==42
         and new["controls"]==24 and new["exact_omissions"]==0 and new["native_rows"]==66
         and new["raw_count"]==264 and new["raw_bytes"]==264*BYTES,"actual corrected guard scope")
    paths={f"{m}-{k}-{c}-{s}.rgba" for m in MODES for k in KINDS for c in (*TARGETS,*CONTROLS) for s in ROLES}
    o=old["raw"];n=new["raw"]
    need(set(o)==set(n)==paths,"complete exact raw inventory")
    need(all(v["bytes"]==BYTES and len(v["sha256"])==64 for d in (o,n) for v in d.values()),"all complete raw lengths")
    unexpected=[];changed=[];retained=[]
    for m in MODES:
        for k in KINDS:
            for c in (*TARGETS,*CONTROLS):
                stem=f"{m}-{k}-{c}-"
                name=lambda s:stem+s+".rgba"
                d,l=o[name("dark")],o[name("all")]
                need(d!=l,"old independently lit distinct")
                bad=c in TARGETS
                need(o[name("clustered")]==(d if bad else l)==o[name("repeat")],"old exact classified raw")
                need(n[name("clustered")]==n[name("all")]==n[name("repeat")],"corrected exact same-run reference")
                for role in ROLES:
                    file=name(role);target=bad and role in ("clustered","repeat")
                    want=l if target else o[file]
                    if n[file]!=want:
                        unexpected.append(dict(path=file,old=o[file],expected=want,corrected=n[file],target=target))
                    elif target:
                        need(n[file]!=o[file],"target genuinely changed")
                        changed.append(file)
                    else:
                        retained.append(file)
    exact=not unexpected and len(changed)==84 and len(retained)==180
    return dict(exact_historical_parity=exact,expected_changed_count=84,expected_retained_count=180,
                verified_changed_count=len(changed),verified_retained_count=len(retained),
                expected_changed=changed,exact_retained=retained,unexpected=unexpected,
                note="Any unexpected historical difference requires diagnosis/paired proof, not tolerance.")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--baseline",type=Path,required=True)
    p.add_argument("--corrected",type=Path,required=True)
    p.add_argument("--receipt",type=Path,required=True)
    a=p.parse_args();ob=a.baseline.read_bytes();nb=a.corrected.read_bytes()
    r=compare(json.loads(ob),json.loads(nb))
    r.update(baselineMapSha256=sha(ob),correctedGuardSha256=sha(nb))
    a.receipt.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print("R65 exact historical old/current parity",r["exact_historical_parity"],
          r["verified_changed_count"],r["verified_retained_count"],"unexpected",len(r["unexpected"]))
    if not r["exact_historical_parity"]:raise SystemExit(2)

#!/usr/bin/env python3
"""Replay the exact admitted immutable R78 old raw provider artifact members."""
import argparse,hashlib,json,re,runpy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
def row(b):return {"bytes":len(b),"sha256":H(b)}
def need(v,m):
    if not v:raise AssertionError(m)
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--helper",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    E=a.root.resolve();manifest=(E/"SHA256SUMS").read_bytes()
    need(row(manifest)=={"bytes":3153,"sha256":"72a92e3480515cab0c6838bdda418a4680e89fc688f2666c4205725c9531eb09"},"original admitted old manifest exact")
    mm={}
    for l in manifest.decode().splitlines():
        h,n=l.split("  ./",1);need(re.fullmatch(r"[0-9a-f]{64}",h) is not None and n not in mm and not Path(n).is_absolute() and ".." not in Path(n).parts,"manifest safe");mm[n]=h
    present={p.relative_to(E).as_posix() for p in E.rglob("*") if p.is_file()}
    need(len(mm)==37 and present==set(mm)|{"SHA256SUMS"} and all(not p.is_symlink() for p in E.rglob("*")),"all38 old original members")
    need(all(H((E/n).read_bytes())==v for n,v in mm.items()),"every original old member hash")
    source=(E/"source-before.json").read_bytes();need(source==(E/"source-after.json").read_bytes() and H(source)=="64304eef2116f58e74bbd152c64e4a7427d91483a66e786472f001be1671490d","actual old native source unchanged")
    s=json.loads(source);need(s["head"]==["852510dd2fe567d0c9301e93a5dcdfc63bafdf33","ee6ca9b2df41a226f304a5490faf7f735e453f6d","a7a4923eb165f427b27b9c55055a26b60f91ec64"] and s["test"]==["a7a4923eb165f427b27b9c55055a26b60f91ec64","2afcc2ff2b523959bb059eafebf3351a3fc7ac91","860977d59977eb43b973dde5b2b6e5995aa0b95c"],"old actual V1 lineage")
    need(s["nativeCount"]==574 and s["nativeSHA256"]=="861871ed83170bdc20aadafd894f09b349738a8af16c0236e58398aebff6f188" and s["baseNativeCount"]==560 and s["baseNativeSHA256"]=="aef91cfdf22217716c91c87092b03a6e2498012df46d88a401299e952c91fad2","old actual complete native closure")
    need((E/"guard.exit").read_bytes()==(E/"wrapper.exit").read_bytes()==b"0\n","old actual guard/wrapper success")
    joined=(E/"joined.json").read_bytes();need(row(joined)=={"bytes":10931,"sha256":"da8c6a1b3a2cc74c6c295da3155052f6ec095103dd5d39dc418946983a60c913"},"original actual old receipt exact")
    need((E/"oracle.actual.json").read_bytes()==(a.helper/"oracle.expected.json").read_bytes(),"exact independent Fraction raw oracle")
    guard=runpy.run_path(str(a.helper/"verify-r78-tangent.py"));oracle=guard["oracle"](a.helper/"oracle.expected.json")
    replay=guard["audit"](E,"old",oracle);need((json.dumps(replay,sort_keys=True,indent=2)+"\n").encode()==joined,"byte-exact old native strict raw guard replay")
    a.out.write_text(json.dumps({"status":"actual_old_replay_exact","run":52066671758,"job":160991843116,"artifact":17958303982,"original":{"bytes":21394,"sha256":"356a84b72e0ba38fc6d491d0956a6fb6a44ed801b8be3e63fe3f2d772fd3bf1d"},"manifest":row(manifest),"members":38,"joined":row(joined),"originalSource":row(source),"actualNineIntendedRedAnd28MismatchesEach":True,"actualHealthyAndRetainedBothProfiles":True},sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()

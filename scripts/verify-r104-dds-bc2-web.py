#!/usr/bin/env python3
"""Strict observer for actual R104 source or installed Web GPU-entry CPU proof."""
import argparse,hashlib,json,re,runpy
from pathlib import Path

def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def hex64(v):return isinstance(v,str) and re.fullmatch(r"[0-9a-f]{64}",v) is not None
def ids(v):
    return isinstance(v,dict) and set(v)=={"root","node","geometry","material","texture"} and all(type(x)is int and x>=0 for x in v.values())
def unique(rows):
    d={}
    for k,v in rows:
        need(k not in d,"duplicate JSON key "+k);d[k]=v
    return d
def accept(receipt,expected,keys):
    need(set(receipt)==set(keys) and all(receipt[k]==v for k,v in expected.items()),"exact marker "+str(receipt.get("case")))

TITLES=[
"R104 DDS BC2 base entry remains model-free and existing owned textures work",
"R104 DDS BC2 retained TGA sidecar controls preserve exact RGBA and GLB",
"R104 DDS BC2 actual GPU-capable OBJ sidecar import",
"R104 DDS BC2 malformed sidecars deny atomically with exact diagnostics",
]
OLD="asset: unsupported asset feature: DDS supports only the legacy DXT5/BC3 FourCC"

def guard(repo,phase,stdout,stderr,rc):
    g=runpy.run_path(str(repo/"scripts/verify-r104-dds-bc2.py"),run_name="r104_fixture_reference")
    valid=g["valid_cases"](repo);h,_=g["prior"](repo,valid);old=phase=="old"
    need(rc==(1 if old else 0) and not stderr,"actual completed test exit and empty stderr")
    lines=stdout.splitlines()
    need(lines[0]=="TAP version 13" and lines.count("1..4")==1,"TAP inventory")
    results=[m.groups() for l in lines if(m:=re.fullmatch(r"(ok|not ok) (\d+) - (.*)",l))]
    need(results==[("not ok" if old and i>=2 else "ok",str(i+1),n)for i,n in enumerate(TITLES)],"exact ordered tests")
    for k,v in [("tests",4),("suites",0),("pass",2 if old else 4),("fail",2 if old else 0),("cancelled",0),("skipped",0),("todo",0)]:
        need([l for l in lines if l.startswith("# "+k+" ")]==[f"# {k} {v}"],"exact TAP total "+k)
    for sent in ("valid","typed-negative"):
        need(("R104_BC2_WEB_REQUIRED "+sent in stdout)==old,"exact expected sentinel "+sent)
    literal=[l[len("# R104_BC2_WEB "):]for l in lines if l.startswith("# R104_BC2_WEB ")]
    allmarker=[l for l in lines if "R104_BC2_WEB " in l]
    need(len(literal)==len(allmarker)==21,"exact complete marker inventory")
    seq=[json.loads(s,object_pairs_hook=unique)for s in literal]
    deny_names=["short-header","dxt2","truncated-block","wrong-linear-size","zero-width","huge-width"]
    expected_cases=["base"]+[f"healthy-{n}"for n in valid]+[f"target-{n}"for n in valid]+["deny-"+n for n in deny_names]
    need([v["case"]for v in seq]==expected_cases,"exact marker order")
    rows={v["case"]:v for v in seq}
    want=valid["ascending-alpha-low-first"][3]
    need(rows["base"]==dict(case="base",modelFree=True,rgba=want.hex(),owned=True),"exact base owned control")
    controls={}
    for n,(w,height,wire,rgba) in valid.items():
        c=rows["healthy-"+n];t=rows["target-"+n]
        visibility=any(rgba[3::4])
        accept(c,dict(case="healthy-"+n,wire=h["tga"](w,height,rgba).hex(),width=w,height=height,rgba=rgba.hex(),visible=visibility,owned=True),["case","wire","width","height","rgba","ids","frame","glb","state","visible","owned"])
        need(ids(c["ids"]) and hex64(c["frame"]) and hex64(c["state"]),"owned exact identities/digests")
        glb=h["binary"](c,"glb");controls[n]=h["glb_info"](glb,w,height,rgba)
        if old:
            accept(t,dict(case="target-"+n,wire=wire.hex(),width=w,height=height,old=True,error=OLD,expected=c["ids"],next=c["ids"],atomic=True,recovered=True),["case","wire","width","height","old","error","before","after","next","expected","atomic","recovered"])
            need(hex64(t["before"]) and t["before"]==t["after"],"atomic legacy failure")
        else:
            need(t=={**c,"case":"target-"+n,"wire":wire.hex(),"old":False,"referenceExact":True},"literal control versus corrected DDS "+n)
    b=valid["ascending-alpha-low-first"][2];patch=g["patch"]
    expected_denials=[
        (b[:127],"asset: decoding failed: invalid or truncated DDS header",False),
        (b[:84]+b"DXT2"+b[88:],OLD,False),
        (b[:-1],"asset: decoding failed: DDS block payload length mismatch",True),
        (patch(b,20,8),"asset: decoding failed: DDS block payload length mismatch",True),
        (patch(b,16,0),"asset: decoding failed: zero-sized DDS image",True),
        (patch(b,16,2**32-1),"asset: asset limit exceeded: DDS image dimensions",True),
    ]
    for n,(wire,error,changed)in zip(deny_names,expected_denials):
        d=rows["deny-"+n];historical=old and changed
        accept(d,dict(case="deny-"+n,wire=wire.hex(),error=OLD if historical else error,old=historical,atomic=True,recovered=True),["case","wire","error","old","before","after","seed","next","expectedNext","atomic","recovered"])
        need(hex64(d["before"]) and d["before"]==d["after"] and ids(d["seed"]) and ids(d["next"]) and d["next"]==d["expectedNext"] and d["next"]!=d["seed"],"nonempty retained state and next identity")
    return dict(phase=phase,tests=4,passed=2 if old else 4,failed=2 if old else 0,markers=21,literalMarkerSha256=sha("\n".join(literal).encode()),rawLogSha256=sha(stdout.encode()),rawLogBytes=len(stdout.encode()),glbControls=controls,desiredTypedNegativeChanges=4)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True);p.add_argument("--phase",choices=("old","new"),required=True)
    p.add_argument("--stdout",type=Path,required=True);p.add_argument("--stderr",type=Path,required=True);p.add_argument("--exit",type=int,dest="rc",required=True)
    a=p.parse_args();print(json.dumps(guard(a.repo,a.phase,a.stdout.read_text(),a.stderr.read_text(),a.rc),sort_keys=True))
if __name__=="__main__":main()

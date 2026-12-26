#!/usr/bin/env python3
"""Strict actual old/new baked-only descriptor, same Arc promotion and 180 raw buffers."""
import argparse,hashlib,json
from pathlib import Path

MODES=(("full1","WebGpuFull",1),("full4","WebGpuFull",4),("tier1","WebGl2Downlevel",1))
CASES=(("linear-stored",7,7,True),("linear-autogen",1,7,True),
       ("nearest-stored",7,7,False),("linear-explicit-stored",7,7,False),
       ("linear-explicit-baseonly",1,1,False))
ROLES=("dark","lod-reference","ordinary-reference","zero","baked-cold","baked-warm",
       "ordinary-after-baked","ordinary-warm","baked-after-ordinary","ordinary-first",
       "baked-after-ordinary-first","retired")
N=96*96*4
FAIL="R70 baked-only LOD0 texture retains an unnecessary ordinary mip pyramid"

def need(ok,w):
    if not ok:raise AssertionError(w)
def sha(b):return hashlib.sha256(b).hexdigest()
def mark(log,prefix):
    out=[]
    for l in log.splitlines():
        if prefix in l:
            need(l.count(prefix)==1,"exact marker framing")
            out.append(l.split(prefix,1)[1].strip())
    return out
def row(s):
    d={}
    for token in s.split():
        k,sep,v=token.partition("=");need(k and sep and v and k not in d,"strict marker fields")
        d[k]=v
    return d
def exact(s,d):
    need(row(s)=={k:str(v) for k,v in d.items()},"actual marker "+s)
def diff(a,b):
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,N,4))
def names():
    return {f"{m}-{c}-{r}.rgba" for m,_,_ in MODES for c,*_ in CASES for r in ROLES}
def read(root):
    paths=names();need(len(paths)==180 and root.is_dir() and not root.is_symlink() and
         {p.name for p in root.iterdir()}==paths,"exact raw inventory")
    d={}
    for n in sorted(paths):
        p=root/n;need(p.is_file() and not p.is_symlink(),"regular raw")
        b=p.read_bytes();need(len(b)==N and b[:4]==bytes(4) and b[(48*96+48)*4+3]==255,"complete RGBA clear/opaque panel")
        d[n]=b
    return d

def verify(log,exit_code,raw,phase):
    old=phase=="old";need(exit_code==(101 if old else 0),"exact selected exit")
    result=[l for l in log.splitlines() if l.startswith("test result:")]
    need(len(result)==1 and (("FAILED. 0 passed; 1 failed;" if old else "ok. 1 passed; 0 failed;") in result[0])
         and "0 ignored; 0 measured;" in result[0],"exact selected test terminal")
    a=mark(log,"R70_BAKED_MIP_ADAPTER ");rs=mark(log,"R70_BAKED_MIP_ROW ");cs=mark(log,"R70_BAKED_MIP_CASE ")
    need((len(a),len(rs),len(cs))==(3,180,15),"all actual marker rows")
    fail_count=log.count(FAIL)
    need(fail_count==(1 if old else 0),"only intended old terminal assertion")
    ri=ci=total=0;out=[]
    for idx,(m,tier,samples) in enumerate(MODES):
        tier1=m=="tier1"
        need(a[idx].startswith(f"mode={m} tier={tier} samples={samples} ") and "llvmpipe" in a[idx].lower() and
             "backend: Vulkan" in a[idx] and "device_type: Cpu" in a[idx],"actual software Vulkan adapter")
        for c,authored,M,implicit in CASES:
            d={r:raw[f"{m}-{c}-{r}.rgba"] for r in ROLES}
            dark,lod,ordinary=(d[r] for r in ROLES[:3])
            need(all(dark[3::4]==b[3::4] for b in d.values()),"whole alpha exact")
            need(diff(dark,lod)>100,"actual nonvacuous level-zero contribution")
            implicit_diff=diff(lod,ordinary);need((implicit_diff>0)==implicit,"actual mip sampling oracle")
            need(dark==d["zero"]==d["retired"],"zero and retirement ordinary complete bytes")
            expect=dark if tier1 else lod
            need(all(d[r]==expect for r in ("baked-cold","baked-warm","baked-after-ordinary","baked-after-ordinary-first")),
                 "all actual baked/fallback buffers exact")
            need(all(d[r]==ordinary for r in ("ordinary-after-baked","ordinary-warm","ordinary-first")),
                 "same Arc ordinary full mip promotion and ordinary-first exact")
            active=0 if tier1 else M if old else 1
            promoted=int(not old and not tier1 and M>1)
            was_old=int(old and not tier1 and M>1);total+=was_old
            seen=0 if tier1 else 1
            # Exact observed ordinary reference resident count includes the
            # separate cloned LOD0 reference, before explicit cache clear.
            expected=[
                (0,1,0,0),(0,0,1,1),(M,0,1,2),(0,1,0,0),
                (active,0,seen,seen),(active,0,0,seen),
                (M,0,int(tier1)+promoted,1),(M,0,0,1),(M,0,0,1),
                (M,1,1,1),(M,0,0,1),(0,0,0,0),
            ]
            for role,(mips,mesh_up,tex_up,resident) in zip(ROLES,expected):
                exact(rs[ri],dict(mode=m,case=c,role=role,mips=mips,logical_bytes={0:0,1:16384,7:21844}[mips],
                                  mesh_uploads=mesh_up,texture_uploads=tex_up,resident_textures=resident))
                ri+=1
            exact(cs[ci],dict(mode=m,case=c,authored_mips=authored,ordinary_mips=M,baked_mips=active,
                               implicit_diff=implicit_diff,old=was_old,promoted=promoted,
                               handle_exact="true",retirement_exact="true",invalid_zero_exact="true"))
            ci+=1
            out.append(dict(mode=m,case=c,authoredMips=authored,ordinaryMips=M,bakedOnlyMips=active,
                old=was_old,promoted=promoted,implicitDifferentPixels=implicit_diff,actualHandleLifecycleExact=True))
    need((ri,ci,total)==(180,15,8 if old else 0),"exact actual old target/native control totals")
    need(mark(log,"R70_BAKED_MIP_DONE ")==[f"modes=3 cases=15 raw=180 old={total}"],"exact terminal old classification")
    return dict(verified=True,phase=phase,rawCount=180,oldRed=total,rows=out,adapters=a,
         actualDescriptorLogicalBytesOnly=True,raw={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(raw.items())},
         qualification="Actual native software Vulkan descriptors and complete render bytes, not driver allocation, physical capacity, or speed.")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phase",choices=("old","corrected"),required=True)
    p.add_argument("--log",type=Path,required=True);p.add_argument("--exit-code",type=int,required=True)
    p.add_argument("--raw",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--prior-raw",type=Path);p.add_argument("--prior-receipt",type=Path)
    a=p.parse_args();need(not a.out.exists(),"fresh exact receipt")
    raw=read(a.raw);r=verify(a.log.read_text(),a.exit_code,raw,a.phase)
    if a.phase=="corrected":
        need(a.prior_raw and a.prior_receipt,"strict old actual needed")
        old=read(a.prior_raw);old_r=json.loads(a.prior_receipt.read_bytes())
        need(old_r["verified"] is True and old_r["phase"]=="old" and old_r["oldRed"]==8 and
             old_r["raw"]=={n:dict(bytes=len(b),sha256=sha(b)) for n,b in sorted(old.items())},"literal previously admitted old raw")
        need(old==raw,"ALL180 complete prior/current RGBA exact")
        r["priorReceiptSha256"]=sha(a.prior_receipt.read_bytes());r["all180PriorExact"]=True
    else:need(not a.prior_raw and not a.prior_receipt,"old actual only")
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print("R70_BAKED_MIP_INDEPENDENT_PASS",a.phase,r["oldRed"],180)

if __name__=="__main__":main()

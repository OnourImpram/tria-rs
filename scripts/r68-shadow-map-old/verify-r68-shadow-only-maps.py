#!/usr/bin/env python3
"""Independent exact old/corrected native shadow-only map resource scope."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import tempfile

SIZE=97
N=SIZE*SIZE*4
MIP_BYTES=4*sum((64>>l)**2 for l in range(7))
ALL_SIDE_BYTES=64*MIP_BYTES
MODES=(("full1","WebGpuFull",1),("full4","WebGpuFull",4),("tier1","WebGl2Downlevel",1))
ROLES=(
    "bare","mask-ref","opaque-ref","fallback-ref","reveal-ref","reveal-no-normal",
    "reveal-no-mr","reveal-no-ao","reveal-no-emissive","shared-visible-ref",
    "shared-particle-ref","rich-cold","rich-warm","rich-reversed","reveal",
    "shadow-only-again","reveal-again","shared-visible","shared-visible-again",
    "shared-particle","shared-particle-again","filtered","rich-cold-again",
    "extent-recovery","pre-retire-reveal","retired",
)
FAIL="R68 caster-only color resources were uploaded without a consumer"

def need(ok, why):
    if not ok: raise AssertionError(why)

def sha(b): return hashlib.sha256(b).hexdigest()

def row(s):
    d={}
    for t in s.split():
        k,sep,v=t.partition("=")
        need(k and sep and v and k not in d,"malformed marker")
        d[k]=v
    return d

def markers(log,prefix):
    out=[]
    for line in log.splitlines():
        if prefix in line:
            need(line.count(prefix)==1,"duplicate marker")
            out.append(line.split(prefix,1)[1].strip())
    return out

def exact(a,b):
    need(a=={k:str(v) for k,v in b.items()},("exact row",a,b))

def resources(old,role):
    # (actual uploads, actual resident textures, actual side descriptors,
    # complete five-slot group count, single texture groups, rich groups).
    # All sizes are computed from real allocation descriptors in Rust; no
    # driver memory estimate, upload timing, or unverified physical claim.
    pair={
      "bare":((0,0,0,1,0,0),)*2,
      "mask-ref":((1,1,0,2,1,0),(1,1,0,1,1,0)),
      "opaque-ref":((1,1,0,2,1,0),(1,1,0,1,1,0)),
      "fallback-ref":((0,0,0,1,0,0),)*2,
      "reveal-ref":((5,5,4,3,1,1),(5,5,4,2,1,1)),
      "shared-visible-ref":((2,2,1,3,2,0),(2,2,1,2,2,0)),
      "shared-particle-ref":((2,2,1,2,2,0),(2,2,1,1,2,0)),
      "rich-cold":((65,65,64,17,1,16),(1,1,0,1,1,0)),
      "rich-warm":((0,65,64,17,1,16),(0,1,0,1,1,0)),
      "rich-reversed":((0,65,64,17,1,16),(0,1,0,1,1,0)),
      "reveal":((0,65,64,17,1,16),(4,5,4,2,1,1)),
      "shadow-only-again":((0,65,64,17,1,16),(0,5,4,2,1,1)),
      "reveal-again":((0,65,64,17,1,16),(0,5,4,2,1,1)),
      "shared-visible":((0,65,64,18,2,16),(1,6,5,3,2,1)),
      "shared-visible-again":((0,65,64,18,2,16),(0,6,5,3,2,1)),
      "shared-particle":((0,65,64,18,3,16),(1,7,6,3,3,1)),
      "shared-particle-again":((0,65,64,18,3,16),(0,7,6,3,3,1)),
      "filtered":((0,65,64,18,3,16),(0,7,6,3,3,1)),
      "rich-cold-again":((65,65,64,17,1,16),(1,1,0,1,1,0)),
      "extent-recovery":((0,65,64,17,1,16),(0,1,0,1,1,0)),
      "pre-retire-reveal":((0,65,64,17,1,16),(4,5,4,2,1,1)),
      "retired":((0,0,0,1,0,0),)*2,
    }
    if role.startswith("reveal-no-"): pair[role]=((4,4,3,3,1,0),(4,4,3,2,1,0))
    u,r,s,g,b,p=pair[role][0 if old else 1]
    return dict(tu=u,tr=r,sides=s,logical=s*MIP_BYTES,groups=g,singles=b,rich_groups=p)

def draws(role):
    vis=2 if role.startswith("reveal") or role in (
        "shared-visible-ref","shared-visible","shared-visible-again","pre-retire-reveal") else 1
    layers=0 if role in ("bare","retired") else 11
    mesh_uploads=0
    meshes=17
    if role=="bare": mesh_uploads=1;meshes=1
    elif role=="retired": meshes=1
    elif role=="shared-visible-ref": mesh_uploads=18;meshes=18
    elif role=="shared-visible": mesh_uploads=1;meshes=18
    elif role in ("shared-visible-again","shared-particle","shared-particle-again","filtered"): meshes=18
    elif role in ROLES[1:12] or role=="rich-cold-again": mesh_uploads=17
    return dict(mesh_uploads=mesh_uploads,meshes=meshes,instances=vis,triangles=vis*2,
                color_draws=vis,shadow_draws=16*layers,layers=layers)

def pixels(b):
    need(len(b)==N,"complete RGBA size")
    return [b[i:i+4] for i in range(0,N,4)]

def diff(a,b):
    need(len(a)==len(b)==N,"exact complete comparison size")
    return sum(a[i:i+4]!=b[i:i+4] for i in range(0,N,4))

def darker(a,b):
    return sum(any(a[i+k]-b[i+k]>=8 for k in range(3)) for i in range(0,N,4))

def classify_images(images):
    need(set(images)==set(ROLES),"all exact image roles")
    cover={}
    for n,b in images.items():
        p=pixels(b)
        need(all(x[3]==255 for x in p),"full opaque output alpha")
        cover[n]=sum(x[:3]!=b"\x00\x00\x00" for x in p)
        need(cover[n]>1000,"nonvacuous receiver")
    equal={
      "mask-ref":("rich-cold","rich-warm","rich-reversed","shadow-only-again","filtered","rich-cold-again","extent-recovery"),
      "opaque-ref":("fallback-ref",),
      "reveal-ref":("reveal","reveal-again","pre-retire-reveal"),
      "shared-visible-ref":("shared-visible","shared-visible-again"),
      "shared-particle-ref":("shared-particle","shared-particle-again"),
      "bare":("retired",),
    }
    for ref,others in equal.items():
        need(all(images[ref]==images[x] for x in others),"full exact same-backend role "+ref)
    shadow=dict(darker=darker(images["bare"],images["mask-ref"]),
                mask_diff=diff(images["mask-ref"],images["opaque-ref"]))
    need(shadow["darker"]>5 and shadow["mask_diff"]>5,"genuine shadow and MASK sampling")
    need(diff(images["reveal-ref"],images["mask-ref"])>20,"positive actual reveal")
    slots={k:diff(images["reveal-ref"],images["reveal-no-"+k])
           for k in ("normal","mr","ao","emissive")}
    need(all(x>5 for x in slots.values()),"all four genuine visible map effects")
    need(diff(images["shared-visible-ref"],images["mask-ref"])>10 and
         diff(images["shared-particle-ref"],images["mask-ref"])>10,
         "genuine shared color/particle source use")
    return cover,shadow,slots

def verify(log,raw,phase,exit_code):
    old=phase=="old"
    need(exit_code==(101 if old else 0),"expected exact selected old/new exit")
    need(len(ROLES)==26 and MIP_BYTES==21844 and ALL_SIDE_BYTES==1398016,
         "exact frozen geometry/resource arithmetic")
    files={f"{m}-{r}.rgba" for m,_,_ in MODES for r in ROLES}
    need(raw.is_dir() and not raw.is_symlink() and {p.name for p in raw.iterdir()}==files and
         all(p.is_file() and not p.is_symlink() for p in raw.iterdir()),
         "exact complete 78 raw paths")
    adapter=markers(log,"R68_SHADOW_MAP_ADAPTER ")
    rows=markers(log,"R68_SHADOW_MAP_ROW ")
    shadow=markers(log,"R68_SHADOW_MAP_SHADOW ")
    slots=markers(log,"R68_SHADOW_MAP_SLOT ")
    handles=markers(log,"R68_SHADOW_MAP_HANDLES ")
    extents=markers(log,"R68_SHADOW_MAP_EXTENT ")
    retire=markers(log,"R68_SHADOW_MAP_RETIRED ")
    done=markers(log,"R68_SHADOW_MAP_MODE_DONE ")
    need(len(rows)==78 and all(len(x)==3 for x in (adapter,shadow,slots,handles,extents,retire,done)),
         "exact actual markers all three tiers")
    allrows=[]; hashes={}
    for j,(mode,tier,samples) in enumerate(MODES):
        need(adapter[j].startswith(f"mode={mode} tier={tier} samples={samples} ") and
             "llvmpipe" in adapter[j].lower() and "backend: Vulkan" in adapter[j] and
             "device_type: Cpu" in adapter[j], "genuine native software Vulkan exact mode")
        images={}
        for r in ROLES:
            n=f"{mode}-{r}.rgba";b=(raw/n).read_bytes()
            images[r]=b;hashes[n]=dict(bytes=len(b),sha256=sha(b))
        cover,s,sl=classify_images(images)
        exact(row(shadow[j]),dict(mode=mode,**s));exact(row(slots[j]),dict(mode=mode,**sl))
        exact(row(handles[j]),dict(mode=mode,base_reused="true",revealed_reused="true",filtered_absent="true"))
        ext=row(extents[j]);limit=int(ext["max"])
        need(1<=limit<64*1024*1024,"positive bounded admitted device texture limit")
        exact(ext,dict(mode=mode,max=limit,width=limit+1,typed="true",absent="true",recovered="true"))
        exact(row(retire[j]),dict(mode=mode,dead_sources=65,live_maps=0,exact="true"))
        exact(row(done[j]),dict(mode=mode,old=int(old)))
        for k,r in enumerate(ROLES):
            expect=dict(mode=mode,role=r,**resources(old,r),**draws(r),coverage=cover[r])
            exact(row(rows[j*len(ROLES)+k]),expect)
            allrows.append(expect)
    need(markers(log,"R68_SHADOW_MAP_DONE ")==[f"modes=3 old={3 if old else 0}"],
         "exact terminal legacy mode signature")
    test=[l for l in log.splitlines() if l.startswith("test result:")]
    need(len(test)==1 and ("FAILED. 0 passed; 1 failed;" in test[0] if old else
                           "ok. 1 passed; 0 failed;" in test[0]) and
         ("0 ignored; 0 measured;" in test[0]),"only exact selected lib test result")
    need((FAIL in log)==old and (log.count(FAIL)==1 if old else True),"only intended old failure")
    return dict(verified=True,phase=phase,rawCount=len(files),rawBytes=len(files)*N,
                oldModes=3 if old else 0,logicalMipBytesPerMap=MIP_BYTES,
                coldSideMapCount=64 if old else 0,coldSideLogicalBytes=ALL_SIDE_BYTES if old else 0,
                rows=allrows,adapters=adapter,raw=hashes,expectedCorrectedRetained=78,
                qualification="Descriptor-derived logical decoded mip payload; actual native resources, not physical driver memory or latency. Exact current-mode pixel and shadow comparisons; old/new cross-host equality must be checked separately without tolerance.")

def prior_exact(current, prior, old_receipt, new_receipt):
    """Corrected phase requires all literal old complete RGBA, no tolerance."""
    need(old_receipt["verified"] is True and old_receipt["phase"]=="old" and
         old_receipt["oldModes"]==3 and old_receipt["rawCount"]==78 and
         new_receipt["verified"] is True and new_receipt["phase"]=="corrected" and
         new_receipt["oldModes"]==0 and new_receipt["rawCount"]==78,
         "genuine old/corrected receipt contracts")
    keys=set(old_receipt["raw"])
    need(keys==set(new_receipt["raw"]) and len(keys)==78 and prior.is_dir() and
         not prior.is_symlink() and {p.name for p in prior.iterdir()}==keys and
         all(p.is_file() and not p.is_symlink() for p in prior.iterdir()),
         "exact old raw inventory")
    for n in sorted(keys):
        a=(prior/n).read_bytes();b=(current/n).read_bytes()
        need(len(a)==len(b)==N and old_receipt["raw"][n]==dict(bytes=N,sha256=sha(a)) and
             new_receipt["raw"][n]==dict(bytes=N,sha256=sha(b)) and a==b,
             "exact full old-to-corrected retained raw "+n)
    return dict(exact=True,retained=78,bytes=78*N)

def synthetic():
    # Deliberately invented data for parser/math tests only. Never describe it
    # as actual native evidence.
    def image(v): return bytes((v,0,0,255))*SIZE*SIZE
    def changed(b,n,ch,delta):
        x=bytearray(b)
        for i in range(n): x[i*4+ch]=delta
        return bytes(x)
    b=image(80);mask=changed(b,15,0,30);opaque=changed(mask,25,0,10)
    reveal=changed(mask,35,1,150);sv=changed(mask,20,2,100);sp=changed(mask,20,1,100)
    imgs=dict.fromkeys(ROLES,mask)
    imgs.update({"bare":b,"retired":b,"opaque-ref":opaque,"fallback-ref":opaque,
                 "reveal-ref":reveal,"reveal":reveal,"reveal-again":reveal,"pre-retire-reveal":reveal,
                 "shared-visible-ref":sv,"shared-visible":sv,"shared-visible-again":sv,
                 "shared-particle-ref":sp,"shared-particle":sp,"shared-particle-again":sp})
    for k in ("normal","mr","ao","emissive"):
        imgs["reveal-no-"+k]=changed(reveal,10,2,90)
    classify_images(imgs)
    negatives=0
    for role,wrong in [("rich-warm",b),("reveal-no-normal",reveal),("shared-particle",mask),
                       ("opaque-ref",mask),("retired",mask),("mask-ref",b)]:
        a=dict(imgs);a[role]=wrong
        try: classify_images(a)
        except AssertionError: negatives+=1
        else: raise AssertionError("accepted invalid synthetic "+role)
    need(negatives==6 and resources(True,"rich-cold")["logical"]==1398016 and
         resources(False,"rich-cold")["logical"]==0 and draws("reveal")["shadow_draws"]==176,
         "pure static arithmetic and six negative controls")
    def line(prefix,d): return prefix+" "+" ".join(f"{k}={v}" for k,v in d.items())
    # Full marker, role and source-count parser control, using the invented
    # bytes above. This is explicitly NOT an observed renderer result.
    with tempfile.TemporaryDirectory(prefix="r68-synthetic-") as td:
        raw=Path(td)
        for mode,_,_ in MODES:
            for r,b in imgs.items(): (raw/f"{mode}-{r}.rgba").write_bytes(b)
        cover,shadow,slots=classify_images(imgs)
        def fake(old):
            log=[]
            for mode,tier,samples in MODES:
                log.append(f"R68_SHADOW_MAP_ADAPTER mode={mode} tier={tier} samples={samples} SYNTHETIC llvmpipe backend: Vulkan device_type: Cpu")
                for r in ROLES:
                    log.append(line("R68_SHADOW_MAP_ROW",dict(mode=mode,role=r,**resources(old,r),**draws(r),coverage=cover[r])))
                log.append(line("R68_SHADOW_MAP_SHADOW",dict(mode=mode,**shadow)))
                log.append(line("R68_SHADOW_MAP_SLOT",dict(mode=mode,**slots)))
                log.append(line("R68_SHADOW_MAP_HANDLES",dict(mode=mode,base_reused="true",revealed_reused="true",filtered_absent="true")))
                log.append(line("R68_SHADOW_MAP_EXTENT",dict(mode=mode,max=2048,width=2049,typed="true",absent="true",recovered="true")))
                log.append(line("R68_SHADOW_MAP_RETIRED",dict(mode=mode,dead_sources=65,live_maps=0,exact="true")))
                log.append(line("R68_SHADOW_MAP_MODE_DONE",dict(mode=mode,old=int(old))))
            log.append(f"R68_SHADOW_MAP_DONE modes=3 old={3 if old else 0}")
            if old: log.append(FAIL)
            log.append("test result: "+("FAILED. 0 passed; 1 failed;" if old else "ok. 1 passed; 0 failed;")+" 0 ignored; 0 measured; 999 filtered out; finished in 0.00s")
            return "\n".join(log)+"\n"
        results={}
        for old in (False,True):
            log=fake(old)
            result=verify(log,raw,"old" if old else "corrected",101 if old else 0)
            need(result["rawCount"]==78 and result["coldSideLogicalBytes"]==(1398016 if old else 0),"full synthetic marker positive")
            results[old]=result
        need(prior_exact(raw,raw,results[True],results[False])["retained"]==78,"synthetic prior positive")
        with tempfile.TemporaryDirectory(prefix="r68-synthetic-prior-") as pd:
            prior=Path(pd)
            for p in raw.iterdir(): (prior/p.name).write_bytes(p.read_bytes())
            n="full1-rich-warm.rgba"
            altered=bytearray((prior/n).read_bytes());altered[0]^=1;(prior/n).write_bytes(altered)
            import copy
            old_result=copy.deepcopy(results[True]);old_result["raw"][n]["sha256"]=sha(altered)
            try: prior_exact(raw,prior,old_result,results[False])
            except AssertionError: negatives+=1
            else: raise AssertionError("accepted changed old full raw even with truthful digest")
        log=fake(True)
        faults=(log.replace("tu=65","tu=1",1),log.replace("logical=1398016","logical=1398017",1),
                log.replace("base_reused=true","base_reused=false",1),
                log.replace("old=3","old=0"),log.replace("llvmpipe","unknown",1),
                "\n".join(l for l in log.splitlines() if "role=rich-cold " not in l))
        for bad in faults:
            try: verify(bad,raw,"old",101)
            except AssertionError: negatives+=1
            else: raise AssertionError("accepted wrong synthetic markers")
        missing=raw/"full1-rich-cold.rgba";missing.unlink()
        try: verify(log,raw,"old",101)
        except AssertionError: negatives+=1
        else: raise AssertionError("accepted missing complete file")
    need(negatives==14,"exact independent synthetic negative count")
    print("R68_SHADOW_MAP_SYNTHETIC_PASS positives=4 negatives=14; not native evidence")

def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true")
    p.add_argument("--phase",choices=("old","corrected"));p.add_argument("--exit-code",type=int)
    p.add_argument("--log",type=Path);p.add_argument("--raw",type=Path);p.add_argument("--out",type=Path)
    p.add_argument("--prior-raw",type=Path);p.add_argument("--prior-receipt",type=Path)
    a=p.parse_args()
    if a.self_test: synthetic();return
    need(a.phase is not None and a.exit_code is not None and a.log and a.raw and a.out and not a.out.exists(),"exact invocation and fresh receipt")
    r=verify(a.log.read_text(),a.raw,a.phase,a.exit_code)
    if a.phase=="corrected":
        need(a.prior_raw and a.prior_receipt,"corrected requires independently verified literal old raw receipt")
        old=json.loads(a.prior_receipt.read_bytes())
        r["priorParity"]=prior_exact(a.raw,a.prior_raw,old,r)
        r["priorReceiptSha256"]=sha(a.prior_receipt.read_bytes())
    else:
        need(a.prior_raw is None and a.prior_receipt is None,"old phase is an actual independent baseline")
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+"\n")
    print("R68_SHADOW_MAP_INDEPENDENT_PASS",r["phase"],r["oldModes"],r["rawCount"])

if __name__=="__main__": main()

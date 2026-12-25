#!/usr/bin/env python3
"""R42 baseline immutable original readback audit. No build/native execution.
Replays the exact source classifier, and independently checks every f32 texel.
"""
import hashlib,json,re,stat,struct,subprocess,sys,tempfile,zipfile
from pathlib import Path,PurePosixPath

SOURCE="3a8b5d6b5b1d90404e927c8458432b07c508cd1a"
TREE="beb35e3a445bb71d76314e043018ab9ed35c9475"
PARENT="8c53f92d245a8897a5bc6bcb58c927fa9e08a864"
HELPER="a11d764a2c85fb0bbb38e00be58eedec52e7baa1"
HELPER_TREE="fc410b29c4ae5a79132c228da13ccb2442aa8f6c"
RUN=51733787538
JOB=159928632511
GUARD="scripts/verify-r42-hiz-native.py"
GPU="crates/tria-wgpu/src/gpu.rs"
SHADER="crates/tria-wgpu/shaders/advanced_v6.wgsl"
GUARD_SHA="692725413ecea700421ac30a8fdec0df017050f144a77e6e7eb9d753883253d3"
GPU_SHA="d78c4b2b15ca955e8811f12854e4b4b4a7560b74318b6cee6958a42b726e2280"
SHADER_SHA="ee33bf933f867fd9ed97f1396767005f7eebfd79d2893ad51f3555bb50bb1cc8"

def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def need(x,m):
    if not x:raise ValueError(m)
def inspect(zip_path,repo,provider):
    orig=zip_path.read_bytes()
    need(len(orig)==provider["bytes"] and sha(orig)==provider["sha256"],"provider original exact")
    need(provider["run"]==RUN and provider["job"]==JOB and provider["helper"]==HELPER,"exact provider provenance")
    def git(*a):
        return subprocess.check_output(["git","-C",str(repo),*a])
    need(git("rev-parse",SOURCE+"^{tree}").decode().strip()==TREE,"exact source tree")
    need(git("rev-parse",SOURCE+"^").decode().strip()==PARENT,"exact source parent")
    guard=git("show",SOURCE+":"+GUARD)
    need(sha(guard)==GUARD_SHA and sha(git("show",SOURCE+":"+GPU))==GPU_SHA and sha(git("show",SOURCE+":"+SHADER))==SHADER_SHA,"exact relevant source SHA")
    with zipfile.ZipFile(zip_path)as z:
        need(z.testzip()is None,"ZIP CRC")
        infos=z.infolist()
        need(len({i.filename for i in infos})==len(infos),"no duplicate ZIP paths")
        for i in infos:
            p=PurePosixPath(i.filename)
            mode=i.external_attr>>16
            need(not p.is_absolute() and ".."not in p.parts and not stat.S_ISLNK(mode),"safe ZIP members")
        members={i.filename:z.read(i)for i in infos if not i.is_dir()}
    manifest=members["SHA256SUMS"]
    listed={}
    for row in manifest.decode("utf-8").splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  \./(.+)",row)
        need(m and m[2]not in listed,"exact unique manifest row")
        listed[m[2]]=m[1]
    need(set(listed)==set(members)-{"SHA256SUMS"}and list(listed)==sorted(listed),"manifest entire sorted inventory")
    need(all(sha(members[n])==v for n,v in listed.items()),"all original manifest file hashes")
    need(members["source.txt"].decode().splitlines()==[HELPER,HELPER_TREE,SOURCE,TREE,PARENT],"hosted helper/source lineage")
    need(members["helper-paths.txt"].decode().splitlines()==[".github/workflows/ci.yml",".github/workflows/r42-native-baseline.yml"],"helper-only changes")
    pinned={}
    for row in members["source-pins.tsv"].decode().splitlines():
        mode,oid,sh,size,p=row.split("\t")
        need(p not in pinned,"unique source pin")
        source=git("show",SOURCE+":"+p)
        need(len(source)==int(size) and sha(source)==sh and blob(source)==oid,"actual source pin "+p)
        need(git("ls-tree",SOURCE,"--",p).decode().strip()==f"{mode} blob {oid}\t{p}","actual Git mode/pin "+p)
        pinned[p]={"git":oid,"sha256":sh,"bytes":len(source),"mode":mode}
    for p,h in ((GUARD,GUARD_SHA),(GPU,GPU_SHA)):
        need(pinned[p]["sha256"]==h,"actual guard/fixture pin")
    icd=members["vulkan-icd.json"]
    need(sha(icd)==members["vulkan-icd.sha256"].decode().split()[0]and "lvp_icd"in members["vulkan-icd.sha256"].decode(),"exact selected lvp ICD")
    pure=json.loads(members["hiz-pure-classifier.log"])
    need(pure["positive"]==2 and pure["negative"]==9 and pure["cases"]==9 and pure["mips"]==32 and pure["scope"].startswith("Pure synthetic"),"actual prior pure synthetic controls")
    pure_rust=members["hiz-pure-rust.log"].decode()
    need("gpu::r42_hiz_tests::normalized_footprints_cover_every_fine_center ... ok"in pure_rust and "test result: ok. 1 passed; 0 failed;"in pure_rust,"actual pure Rust exact test")
    with tempfile.TemporaryDirectory(prefix="r42-hiz-original-audit-")as t:
        d=Path(t)
        # Only safe fixed names and exact mip paths are extracted for parser replay.
        selected=["hiz-native.log","hiz-native.exit"]+[n for n in members if n.startswith("hiz-native-raw/")]
        for n in selected:
            p=d/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(members[n])
        g=d/"guard.py";g.write_bytes(guard);out=d/"receipt.json"
        c=subprocess.run([sys.executable,"-B",str(g),str(d/"hiz-native-raw"),str(d/"hiz-native.log"),str(d/"hiz-native.exit"),str(out)],capture_output=True)
        need(c.returncode==0,"independent original guard exact replay: "+c.stderr.decode())
        replay=out.read_bytes()
    need(replay==members["hiz-native-receipt.json"],"exact byte hosted receipt inverse replay")
    receipt=json.loads(replay)
    cases=(
        ("even-control",96,72,((0,0,.625),(1,0,.375),(50,36,.375),(51,37,.625),(95,71,.25))),
        ("odd-clear-control",97,73,()),
        ("odd-x-interior",97,72,((4,4,.625),(50,36,.375))),
        ("odd-y-interior",96,73,((4,4,.625),(48,38,.375))),
        ("odd-xy-terminal",97,73,((4,4,.625),(96,72,.25))),
        ("tiny-three",3,3,((0,0,.625),(2,2,.375))),
        ("thin-vertical",1,7,((0,4,.625),(0,6,.25))),
        ("thin-horizontal",7,1,((4,0,.625),(6,0,.25))),
        ("even-then-odd",98,74,((4,4,.625),(52,40,.375),(97,73,.25))),
    )
    old_bad=new_bad=total=vtotal=0
    results=[];raw_files=set()
    def reduce(a,w,h,normalized):
        W,H=max(1,w//2),max(1,h//2)
        def indices(s,d,i):
            if normalized:
                return range(i*s//d,((i+1)*s+d-1)//d)
            return (min(i*2,s-1),min(i*2+1,s-1))
        out=[min(a[y*w+x]for y in indices(h,H,q)for x in indices(w,W,p))for q in range(H)for p in range(W)]
        return out,W,H
    for name,w,h,markers in cases:
        old=new=[1.]*(w*h)
        for x,y,v in markers:old[y*w+x]=v
        prior=None;sw,sh=w,h
        for level in range(min(4,max(w,h).bit_length())):
            if level:
                old,W,H=reduce(old,sw,sh,False)
                new,W2,H2=reduce(new,sw,sh,True)
                need((W,H)==(W2,H2),"independent mip shape")
            else:W,H=w,h
            n=f"hiz-native-raw/{name}-mip{level}.f32le";raw=members[n];raw_files.add(n)
            need(len(raw)==4*W*H,"exact f32 mip bytes")
            actual=list(struct.unpack(f"<{W*H}f",raw))
            def diff(b):
                return sum(raw[i*4:i*4+4]!=struct.pack("<f",v)for i,v in enumerate(b))
            a,b=diff(old),diff(new);old_bad+=a;new_bad+=b;total+=W*H
            bad=0
            if prior is not None:
                bad=sum(actual[((2*y+1)*H//(2*sh))*W+(2*x+1)*W//(2*sw)]>prior[y*sw+x]for y in range(sh)for x in range(sw))
            vtotal+=bad
            prior=actual;sw,sh=W,H
            results.append({"case":name,"mip":level,"extent":[W,H],"texels":W*H,"oldMismatches":a,"conservativeMismatches":b,"fineCenterViolations":bad,"sha256":sha(raw)})
    need(raw_files=={n for n in members if n.startswith("hiz-native-raw/")}and len(raw_files)==32 and total==56043,"exact independent 32 mips all texels")
    need((old_bad,new_bad,vtotal)==(receipt["oldMismatches"],receipt["conservativeMismatches"],receipt["fineCenterViolations"])and results==receipt["details"],"independent integer endpoint oracle agrees exact every raw result")
    need((receipt["classification"],old_bad,new_bad,vtotal)in (("confirmed_guarded_red",0,31,12),("no_gap_observed",31,0,0)),"specific independently verified terminal classification")
    return {"schema":1,"verified":True,"scope":"Immutable original actual native software Vulkan product Hi-Z downsample; independent raw exact oracle and original guard replay only, no native rerun, SSR frame or physical GPU claim.","provider":provider,"zipEntries":len(infos),"fileMembers":len(members),"manifestMembers":len(listed),"manifestSha256":sha(manifest),"source":{"commit":SOURCE,"tree":TREE,"helper":HELPER,"helperTree":HELPER_TREE,"pins":pinned,"advancedShaderSha256":SHADER_SHA},"pureClassifier":pure,"pureRustLogSha256":sha(members["hiz-pure-rust.log"]),"adapter":receipt["adapter"],"receiptSha256":sha(replay),"classification":receipt["classification"],"targetPass":receipt["targetPass"],"oldMismatches":old_bad,"conservativeMismatches":new_bad,"fineCenterViolations":vtotal,"cases":9,"mips":32,"texels":total,"results":results,"targets":receipt["targets"]}
if __name__=="__main__":
    need(len(sys.argv)==5,"usage: audit.py original.zip exact-source-repo provider.json receipt.json")
    z,repo,provider,out=map(Path,sys.argv[1:])
    result=inspect(z,repo,json.loads(provider.read_text()))
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k]for k in ("verified","classification","targetPass","cases","mips","texels","oldMismatches","conservativeMismatches","fineCenterViolations")}))

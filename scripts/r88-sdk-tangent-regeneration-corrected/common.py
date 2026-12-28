#!/usr/bin/env python3
"""R88 exact corrected SDK owner source and historical raw evidence helpers."""
import argparse,base64,hashlib,json,subprocess,sys,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,"duplicate "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique)
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a])
def direct(r,rev,n):return git(r,"show",rev+":"+n)
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe raw member "+str(p))
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold()for n in d}),"unique casefold raw members")
    return d
def capture(out,n,args,cwd):
    args=list(map(str,args));p=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    b,e,c=p.stdout,p.stderr,p.returncode
    (out/(n+".stdout")).write_bytes(b);(out/(n+".stderr")).write_bytes(e);(out/(n+".exit")).write_text(str(c)+"\n")
    dump(out/(n+".command.json"),dict(argv=args,cwd=str(cwd),exit=c))
    return b,e,c
def finalize(out,lane):
    dump(out/"manifest.json",dict(scope="R88 actual corrected "+lane+" complete or partial",files={n:M(b)for n,b in files(out).items()if n!="manifest.json"}))
def source(r,pre=False):
    here=r/"scripts/r88-sdk-tangent-regeneration-corrected";p=load((here/"source-pins.json").read_bytes());chain=p["chain"]
    need(len(chain)==6 and chain[0]==['057f9d254e72b9b4ea7118c803394faff1006c6f', '68e2e3d61130dc0e9fb95c6d756e0aca0169fd2c'] and chain[1]==p["normalizedV1"]==['e2c06144ba5352bed430f815bce0973006345aa9', '36abc6cbb59cd410586a1f6a809098649fa220cb'] and chain[-1]==['e5ab42d05b891e39f356ba754d6b190f7b034cad', '692c4c20b5714f2a889e74ec76c55338cfce6603'] and chain[-2]==p["originalCanonical"]==['aa6745582393a57601a5a215efc0b27f58df373a', '81a3644cbd13ceb0e0b00961fcdef7059f8646f3'] and chain[-3]==p["currentCanonical"]==['8973931060e66f2ab0b95d0a00552d02863a542f', '8dc3055c1b3f0f7d8c9f4d961db5d4ddbedff396'],"exact normalized/preformat/effective V2/original V1/accepted main")
    head,tree=git(r,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()
    need(git(r,"show","-s","--format=%P","HEAD").decode().strip()==chain[0][0],"helper sole exact normalized parent")
    for i,(c,t) in enumerate(chain):
        need(git(r,"rev-parse",c+"^{tree}").decode().strip()==t,"exact direct source tree")
        if i+1<len(chain):need(git(r,"show","-s","--format=%P",c).decode().strip()==chain[i+1][0],"exact direct ancestry")
    delta=git(r,"diff","--name-only","--no-renames",chain[-2][0],chain[-3][0]).decode().splitlines()
    need(delta==['crates/tria-wgpu/tests/r88_gpu_depth_resolve_support/mod.rs', 'scripts/r88-gpu-depth-resolve/verify.py'] and set(delta)==set(p["gpuFixtureOnlyV2"]),"exact calibration-only canonical V1 to V2 delta")
    for n,v in p["gpuFixtureOnlyV2"].items():
        need(M(direct(r,chain[-2][0],n))==v["v1"] and M(direct(r,chain[-3][0],n))==v["v2"],"exact original and calibrated GPU fixture bytes "+n)
    repair=p["docRepair"];n=repair["path"]
    need(n=="crates/tria-wgpu/tests/r88_gpu_depth_resolve_api.rs" and git(r,"diff","--name-only","--no-renames",chain[1][0],chain[0][0]).decode().splitlines()==[n],"only exact GPU integration test docs child")
    b=direct(r,chain[1][0],n);v=direct(r,chain[0][0],n);comment=repair["comment"].encode()
    need(comment==b"/// Type-check the explicit Full4 minimum-depth capture signature.\n" and M(b)==repair["before"] and M(v)==repair["after"] and v.count(comment)==1 and v.replace(comment,b"",1)==b and len(v)-len(b)==67,"literal one-line documentation-only inverse")
    if pre:need(not git(r,"status","--porcelain","--untracked-files=all"),"exact clean native source")
    for n,v in p["files"].items():
        b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),"current exact owner normalized source "+n)
    proof=dict(head=head,tree=tree,chain=chain,files=p["files"],oldProof=p["oldProof"])
    return p,proof
def guard(r,path):
    g={"__name__":"r87_corrected_guard"};p=r/path;exec(compile(p.read_bytes(),str(p),"exec"),g);return g
def old_receipt(r,pins):
    here=r/"scripts/r88-sdk-tangent-regeneration-corrected";raw=(here/"old-independent-actual.json").read_bytes()
    need(M(raw)==dict(bytes=106393,sha256="d1a14e4ee4e1cf7b2125742d26566c8bfa867f85fe2789d8f682bf027b235291")==pins["oldProof"]["independentReceipt"],"exact prior independently admitted scope")
    m=load(raw);o=m["actualPins"]
    need(m["allExact"] and m["run"]==o["run"]==52366770775 and m["head"]==o["head"]=="246c56639c9040018415219f203e41f2070e6739" and m["tree"]==o["tree"]=="ce868c86fcd32ed695943a3c137b6db44cd3f564" and m["canonical"]=="aa6745582393a57601a5a215efc0b27f58df373a" and m["base"]==pins["chain"][-1][0] and m["allCRC"]==dict(native=56,node=58,setup=21,official=14,tar=1),"exact prior direct actual original scoped producer")
    need(pins["oldProof"]["wholeProviderConclusion"]=="failure" and pins["oldProof"]["scopedConclusions"]=={n:"success"for n in ("native","node","setup","official","tar")} and all(o[n]["conclusion"]=="success"for n in ("native","node","setup","official","tar")),"prior whole failure retained, only independently admitted SDK scopes success")
    need(m["source"]==pins["oldProof"]["actualProofSource"] and m["canonical"]==pins["chain"][-2][0],"historical SDK actual identity remains original V1")
    for n,v in m["source"]["fixtures"].items():
        need(M(direct(r,pins["chain"][-2][0],n))==M(direct(r,pins["chain"][-3][0],n))==v,"old actual SDK fixture exact in V1 and calibrated V2 "+n)
    for n,v in m["source"]["retainedInputs"].items():
        need(M(direct(r,pins["chain"][-2][0],n))==M(direct(r,pins["chain"][-3][0],n))==v,"old actual SDK retained source exact in V1 and calibrated V2 "+n)
    return m
def admitted_old(r,oldpath,pins,lane):
    m=old_receipt(r,pins);old=files(oldpath)
    expect={"native":56,"node":58}[lane]
    need(len(old)==expect and {n:M(b)for n,b in old.items()}==m["members"][lane],"all complete exact independently admitted old raw ZIP members "+lane)
    need(load(old["manifest.json"])["files"]=={n:M(b)for n,b in old.items()if n!="manifest.json"} and load(old["summary.json"])==dict(classification="confirmed_guarded_red",lane=lane,failedGuards=[]),"exact historical raw manifest and summary "+lane)
    need(load(old["source-pin.json"])==m["source"],"literal old actual source projection "+lane)
    return old,m
def official_old(r,pins,g,m):
    here=r/"scripts/r88-sdk-tangent-regeneration-corrected";doc=load((here/"official-old-raw.json").read_bytes())
    rows={n:base64.b64decode(v,validate=True)for n,v in doc["membersBase64"].items()}
    need(len(rows)==14 and {n:M(b)for n,b in rows.items()}==m["members"]["official"],"all14 complete actual old official members")
    need(load(rows["manifest.json"])["files"]=={n:M(b)for n,b in rows.items()if n!="manifest.json"} and load(rows["source-pin.json"])==m["source"] and load(rows["summary.json"])==dict(classification="official_positive_reference",lane="official",failedGuards=[]),"exact old genuine official provenance")
    need(rows["oracle.exit"]==b"0\n" and not rows["oracle.stderr"] and g["official"](rows["oracle.stdout"],0)==load(rows["oracle.receipt.json"])==m["results"]["official"]["join"]["receipt"],"all six genuine ordinary positive rows purely replayed")
    need(load(rows["official-tar.json"])==m["results"]["official"]["join"]["tar"] and load(rows["official-tar.json"])["archive"]==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"),"exact actual original shared r188 tar pin")
    return dict(all14OriginalExact=True,priorWholeProviderFailureRetained=True,oldOfficialScopedSuccess=True,source=m["source"],producer=m["actualPins"]["official"],sharedTarProducer=m["actualPins"]["tar"],officialReceipt=load(rows["oracle.receipt.json"]),officialRawStdout=M(rows["oracle.stdout"]),noNewOfficialRuntime=True)

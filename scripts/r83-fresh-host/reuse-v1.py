#!/usr/bin/env python3
"""R83 V2: adopt only actual V1 WASM bytes after full immutable evidence/source closure verification. No compiler or test execution."""
import argparse,hashlib,io,json,runpy,subprocess,sys,tarfile
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
C=lambda x:json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
def need(v,m):
    if not v:raise ValueError(m)
def unique(rows):
    d={}
    for n,v in rows:need(n not in d,"duplicate JSON key "+n);d[n]=v
    return d
L=lambda b:json.loads(b,object_pairs_hook=unique)
def files(root):
    d={}
    for p in sorted(root.rglob("*")):
        need(not p.is_symlink(),"unsafe retained evidence")
        if p.is_file():
            n=p.relative_to(root).as_posix();need(n.casefold() not in {x.casefold() for x in d},"case alias");d[n]=p.read_bytes()
    return d
def main():
    a=argparse.ArgumentParser(description=__doc__)
    for name in ("repo","prior","out"):a.add_argument("--"+name,type=Path,required=True)
    args=a.parse_args();r=args.repo.resolve();old=args.prior.resolve();out=args.out.resolve()
    need(not old.is_relative_to(r) and old.is_dir() and out==r/"dist/r83-combined-fresh-web" and out.is_dir(),"exact external prior and new current output directory")
    h=r/"scripts/r83-fresh-host";p=L((h/"prior-v1-fresh.json").read_bytes())
    need(p["origin"]==dict(run=52176388837,job=161343301691,artifact=18002263496,conclusion="failure") and p["actualArchive"]==dict(bytes=6142989,sha256="443ed1681e113a7f1555fa1aa8bd5492b07fa761cbb45cc0a722d8c48a310995") and p["actualLog"]==dict(bytes=1868624,sha256="ac55a41632630c83a6fc0f9549e2bd863009dfe13aab8da7c90e039824ba968e") and p["independentPartialReceipt"]==dict(bytes=98432,sha256="a4078f3e59cdef5a4cbf1b1462f944c6c834143fc42612d8c1f9b035c436b108"),"exact actual historical failed V1 origin")
    d=files(old);need(len(d)==78 and {n:M(v) for n,v in d.items()}==p["all78Members"],"all78 prior V1 raw files identical")
    E="dist/r83-combined-fresh-web/";G="packages/tria-web/wasm/"
    need(p["strictPostNotRun"] is True and p["ownerFocusedNotRun"] is True and E+"strict-receipt.json" not in d and d[E+"sdk.exit"]==b"1\n" and d[E+"sdk-tee.exit"]==b"0\n","retain actual prior SDK failure, no fabricated prior strict or owner success")
    for n in ("build","verify","tsc","npm-consumer","dependency-fetch","dependency-cpu-tree","dependency-gpu-tree","notices","standalone-fmt","standalone-clippy","studio-fmt","studio-clippy","studio-wasm-clippy"):
        need(d[E+n+".exit"]==d[E+n+"-tee.exit"]==b"0\n","exact actual V1 successful unrelated raw gate "+n)
    need(M(d[E+"sdk.log"])==p["oldSdkLog"] and M(d[E+"npm-consumer.log"])==p["oldNpmLog"] and M(d[E+"npm/tria-rs-web-1.0.0.tgz"])==p["canonicalArchive"] and M(d[E+"npm/web-package-report.json"])==p["canonicalReport"] and M(d[E+"sdk-emission.json"])==p["emission"],"exact V1 partial actual source/installed raw")
    need(L(d[E+"part-layer/summary.json"])==dict(classification="inconclusive",error="successful complete canonical suite",lane="web",type="ValueError") and L(d[E+"authored-cameras/summary.json"])==dict(classification="inconclusive",error="shared actual green exit sdk.exit",errorType="ValueError",lane="web"),"actual owner blocked outcomes unchanged")
    git=lambda *a:subprocess.check_output(["git","-C",str(r),*a])
    head,tree=git("rev-parse","HEAD","HEAD^{tree}").decode().splitlines();source=p["currentDocSource"];norm=p["source"]
    need(source=="6df8dc0a5f2034927d093dcd409af57e624dccc9" and p["currentDocTree"]=="6cbb6e17140a090452fe7bf77ba5cd6a05c6deff" and norm=="624705c0e96131b8117d25a51feb50e0daea99e0" and p["sourceTree"]=="b26290c5dead8919cee55ffe2a260fe6dbe3e156" and p["helper"]=="aaca5088892bc1defc6b06cd85e59d40fc5ae402" and p["helperTree"]=="9bacbd2fcb99f4800330f46db2349fee0ae3290f","exact direct producer/current immutable identities")
    for rev,t,par in [(head,tree,source),(source,p["currentDocTree"],norm),(p["helper"],p["helperTree"],norm)]:
        raw=git("cat-file","commit",rev);need(hashlib.sha1(b"commit "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==rev and raw.splitlines()[0]==b"tree "+t.encode() and [x[7:].decode() for x in raw.split(b"\n\n",1)[0].splitlines() if x.startswith(b"parent ")]==[par],"exact immutable actual/direct lineage "+rev)
    need(not git("status","--porcelain","--untracked-files=all") and git("diff","--name-only",norm,source).decode().splitlines()==[p["onlyReadmePath"]],"current clean helper; one README-only source delta")
    readme=p["onlyReadmePath"]
    before=git("show",norm+":"+readme);after=git("show",source+":"+readme)
    need(M(before)==p["oldReadme"] and M(after)==p["newReadme"] and after==(r/readme).read_bytes(),"exact before and after README")
    need(after.replace(b'const panelNode = engine.scene.find("Panel");\nif (panelNode !== undefined && engine.scene.getDrawLayerMasks(panelNode).length >= 2) {\n  engine.scene.setDrawLayerMaskAt(panelNode, 0, 0x00000001);\n  engine.scene.setDrawLayerMaskAt(panelNode, 1, 0x80000000);\n}\n',b'engine.scene.setDrawLayerMaskAt(panelNode, 0, 0x00000001);\nengine.scene.setDrawLayerMaskAt(panelNode, 1, 0x80000000);\n',1)==before,"literal single README example inverse")
    strict=runpy.run_path(str(h/"strict.py"));strict["source"](True)
    sys.path.insert(0,str(r/"scripts"))
    from artifact_inputs import input_snapshot
    from package import project
    snaps={kind:input_snapshot(r,{n for n,_ in project(r,rebuilding_web=True)},kind) for kind in ("web","studio","crates")}
    for kind,s in snaps.items():
        need(dict(count=len(s["files"]),sha256=s["sha256"])==p["closures"][kind] and all(H(git("show",norm+":"+n))==v==H(git("show",source+":"+n))==H((r/n).read_bytes()) for n,v in s["files"].items()),"every direct prior and current compiler input byte "+kind)
    binding=L(d[G+"BUILD_BINDING.json"]);need(binding["mode"]=="fresh_build" and binding["inputs"]==snaps["web"] and binding["inputs"]["files"]==p["actualInputs"] and binding["outputs"]==p["actualOutputs"] and len(binding["outputs"])==11,"exact actual V1 binding valid for all current unchanged inputs")
    need(d[G+"SOURCES.sha256"]=="".join(f"{h}  {n}\n" for n,h in sorted({**binding["inputs"]["files"],**binding["outputs"]}.items())).encode(),"exact prior actual input/output stamp")
    generated={n:v for n,v in d.items() if n.startswith(G)};need(len(generated)==10 and set(generated)==set(p["actualWasmGenerated"]),"exact ten prior actual generated members")
    for n,v in generated.items():
        q=p["actualWasmGenerated"][n];need(M(v)=={k:q[k] for k in ("bytes","sha256")} and hashlib.sha1(b"blob "+str(len(v)).encode()+b"\0"+v).hexdigest()==q["gitBlob"],"exact immutable original generated "+n)
    need(all(H(generated[n] if n in generated else (r/n).read_bytes())==h for n,h in binding["outputs"].items()),"complete exact all11 generated and notices/license outputs")
    # Archive inventory itself was independently audited; compare full canonical
    # V1 package before adoption to every literal member, including fresh outputs.
    tar=d[E+"npm/tria-rs-web-1.0.0.tgz"];members={}
    with tarfile.open(fileobj=io.BytesIO(tar),mode="r:gz") as z:
        for i in z:
            n=i.name.removeprefix("package/");need(i.isfile() and i.name.startswith("package/") and n not in members and all(x not in ("",".","..") for x in n.split("/")),"exact prior package path")
            members[n]=M(z.extractfile(i).read())
    need(len(members)==70 and members==p["canonicalPackageMembers"],"prior V1 all70 canonical actual bytes")
    receipt=dict(allExact=True,newWasmCompile=False,priorV1JobFailed=True,priorV1SdkFailed=True,priorV1StrictNotRun=True,priorV1FocusedOwnersNotRun=True,origin=p["origin"],priorArchive=p["actualArchive"],priorIndependentReceipt=p["independentPartialReceipt"],priorMemberCount=78,priorMemberMapSha256=H(C(p["all78Members"])),source=source,tree=p["currentDocTree"],helper=head,helperTree=tree,originalCompiledSource=norm,originalCompiledTree=p["sourceTree"],allCompilerClosuresIdentical=p["closures"],actualGenerated=p["actualWasmGenerated"],actualBinding=M(generated[G+"BUILD_BINDING.json"]),canonicalPriorPackage=p["canonicalArchive"])
    path=out/"wasm-reused-v1.json";need(not path.exists(),"do not replace actual reuse receipt")
    for n,b in sorted(generated.items()):(r/n).write_bytes(b)
    need(all((r/n).read_bytes()==b for n,b in generated.items()) and set(git("diff","--name-only").decode().splitlines())<=set(generated),"only actual generated adoption; no source changes")
    path.write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n");print(path.read_text(),end="")
if __name__=="__main__":main()

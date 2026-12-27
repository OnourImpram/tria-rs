#!/usr/bin/env python3
"""Read the one exact restored official r188 tar; extract only five verified members."""
import argparse,hashlib,json,subprocess,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
MEMBERS={
 "package/examples/jsm/loaders/PCDLoader.js":(16733,"5931640bfcba801effbf6d6c5e73fdb318488d310dff14bf46aea016e867bf79"),
 "package/build/three.module.js":(675006,"39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d"),
 "package/build/three.core.js":(1500994,"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"),
 "package/package.json":(3818,"6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196"),
 "package/LICENSE":(1081,"8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc")}
def pair(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+"\n")
def main():
    p=argparse.ArgumentParser()
    for n in ("repo","tar","work","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();r,w,e,t=map(Path.resolve,(a.repo,a.work,a.out,a.tar));assert not w.exists() and not e.exists() and not w.is_relative_to(r) and not e.is_relative_to(r)
    w.mkdir(parents=True);e.mkdir(parents=True);rc=1
    try:
        pins=json.loads((HERE/"fixture-pins.json").read_bytes());g=lambda *v:subprocess.check_output(["git","-C",str(r),*v])
        head,tree,parent,pt,base,bt=g("rev-parse","HEAD","HEAD^{tree}","HEAD^","HEAD~1^{tree}","HEAD~2","HEAD~2^{tree}").decode().splitlines()
        assert (parent,pt,base,bt)==(pins["test"],pins["testTree"],pins["base"],pins["baseTree"]) and g("show","-s","--format=%P","HEAD").decode().split()==[parent] and not g("status","--porcelain","--untracked-files=all")
        guard="scripts/verify-r82-pcd-geometry.py";raw=(r/guard).read_bytes();pp=pins["files"][guard]
        assert raw==g("show",parent+":"+guard)==g("show",head+":"+guard) and pair(raw)=={k:pp[k] for k in ("bytes","sha256")}
        assert pair((HERE/"expected.json").read_bytes())==pins["expected"]
        tar=pair(t.read_bytes());assert tar==dict(bytes=4490394,sha256="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9")
        rows={}
        with tarfile.open(t,"r:gz") as z:
            all_members=z.getmembers()
            for n,(size,h) in MEMBERS.items():
                ms=[m for m in all_members if m.name==n];assert len(ms)==1 and ms[0].isfile() and ms[0].size==size
                b=z.extractfile(ms[0]).read();assert pair(b)==dict(bytes=size,sha256=h)
                q=w/"node_modules/three"/n.removeprefix("package/");q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b);rows[n]=pair(b)
        assert json.loads((w/"node_modules/three/package.json").read_bytes())["version"]=="0.188.0"
        assert (w/"node_modules/three/LICENSE").read_bytes().startswith(b"The MIT License")
        dump(e/"reference-source.json",dict(tar=tar,members=rows,version="0.188.0",sameSharedTar=True,scope="valid ordinary PCD ordered position/normal/linear RGB only",helper=head,helperTree=tree,test=parent,testTree=pt,base=base,baseTree=bt))
        version=subprocess.check_output(["node","--version"]);(e/"node-version.txt").write_bytes(version);assert version==b"v24.22.3\n"
        namespace={"__name__":"r82_official_guard"};exec(compile(raw,guard,"exec"),namespace)
        wire=w/"wire";wire.mkdir()
        for kind in ("ascii","binary","binary_compressed","plain"):
            b=namespace["PLAIN"] if kind=="plain" else namespace["wire"](kind)
            assert pair(b)==namespace["GOLD"][kind]
            (wire/(kind+".pcd")).write_bytes(b)
            (e/(kind+".pcd")).write_bytes(b)
        ref=w/"r82-official-pcd.mjs";ref.write_bytes((HERE/"r82-official-pcd.mjs").read_bytes())
        cmd=["node",str(ref),str(wire)]
        proc=subprocess.run(cmd,cwd=r,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for n,b in (("oracle.stdout",proc.stdout),("oracle.stderr",proc.stderr),("oracle.exit",(str(proc.returncode)+"\n").encode())):(e/n).write_bytes(b)
        dump(e/"oracle.command.json",dict(argv=cmd,exit=proc.returncode,cwd=str(r)))
        result=namespace["official_host"](proc.stdout,proc.stderr,proc.returncode)
        assert result["classification"]=="official_r188_actual_valid_pcd_attributes_only" and len(result["rows"])==4
        dump(e/"receipt.json",result);assert not g("status","--porcelain","--untracked-files=all");rc=0
    finally:
        (e/"SHA256SUMS").write_text("".join(f"{pair(p.read_bytes())['sha256']}  {p.name}\n" for p in sorted(e.iterdir()) if p.is_file() and p.name!="SHA256SUMS"))
    raise SystemExit(rc)
if __name__=="__main__":main()

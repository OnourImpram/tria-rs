#!/usr/bin/env python3
"""Read-only archive replay; no browser, product runtime, compiler or remote action."""
import hashlib,io,json,os,re,struct,subprocess,sys,tarfile,tempfile,zipfile
from pathlib import Path,PurePosixPath
D=lambda b:hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def safe(n):
    p=PurePosixPath(n);return bool(p.parts) and str(p)==n and not p.is_absolute() and all(c not in(".","..","") for c in p.parts)
def archive(path,size,sha,count,manifest_sha=None):
    b=path.read_bytes();need(len(b)==size and D(b)==sha,"exact provider digest "+str(path))
    z=zipfile.ZipFile(io.BytesIO(b));need(len(z.infolist())==count and len(set(z.namelist()))==count and z.testzip() is None,"ZIP count and CRC")
    files={n:z.read(n) for n in z.namelist() if not n.endswith("/")}
    need(all(safe(n) for n in files),"safe file paths")
    manifest=files["SHA256SUMS"]
    if manifest_sha:need(D(manifest)==manifest_sha,"exact previous immutable manifest")
    rows={}
    for l in manifest.decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  (?:\./)?(.+)",l);need(m and safe(m[2]) and m[2] not in rows,"manifest row")
        rows[m[2]]=m[1]
    need(set(rows)==set(files)-{"SHA256SUMS"} and all(D(files[k])==v for k,v in rows.items()),"all manifest byte digests")
    return files,D(manifest)
def main():
    need(len(sys.argv)==5,"joint.zip prior-fresh.zip original-guard.py audit.json")
    joint,fresh,guard,out=map(Path,sys.argv[1:])
    gp=guard.read_bytes();need(len(gp)==25790 and D(gp)=="8587f420d87484a3735f94d3b1dabbce7a15d329084c1323c870c9b20d1a2d24","exact original native temporal guard")
    files,manifest=archive(joint,271599,"4a1f4d318fca9354a3d53a371c9f9c1ea424dee579a25f7d99a6eb0ac1fddada",262,"dd2895e7c4f32422b6c937fc3b7eceb45558b37e246ea85c125d753270c7633d")
    prev,prior_manifest=archive(fresh,4969057,"59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d",227,"a9d5037297bef06b69b28b9c834ca2b9c48931da275d38d10e4ea20543f3b2e3")
    need(b"workflow_head=313839afd488da2ce173b99179c699c881538dab\nworkflow_run=51712240264\nworkflow_attempt=1\n" in files["workflow.txt"],"exact original workflow/run/attempt")
    need(files["npm-package-report.json"]==prev["npm/web-package-report.json"] and D(files["npm-package-report.json"])=="b2eb234194b975df7cbbc8670175408045f4b5dd3dff0e6605d1692e0e755655","actual producer npm report")
    npm=prev["npm/tria-rs-web-1.0.0.tgz"];need(len(npm)==2426951 and D(npm)=="9ad289284523729e57b30fb07013977c1c0d55e1a532ce80170411d36e75b7e7","exact producer npm tar")
    report=json.loads(files["npm-package-report.json"])
    with tarfile.open(fileobj=io.BytesIO(npm)) as t:
        need(len(t.getmembers())==65 and all(x.isfile() and safe(x.name) and x.name.startswith("package/") for x in t.getmembers()),"exact safe all65 regular package members")
        package={x.name.removeprefix("package/"):t.extractfile(x).read() for x in t.getmembers()}
    need(len(package)==65 and set(package)=={x["path"] for x in report["files"]} and all(len(package[x["path"]])==x["bytes"] and D(package[x["path"]])==x["sha256"] for x in report["files"]),"whole exact package member report")
    need(package["wasm/BUILD_BINDING.json"]==prev["wasm/BUILD_BINDING.json"] and package["wasm/tria_wasm_bg.wasm"]==prev["wasm/tria_wasm_bg.wasm"] and package["wasm/tria_wasm_gpu_bg.wasm"]==prev["wasm/tria_wasm_gpu_bg.wasm"],"separate original bound modules")
    binding=json.loads(package["wasm/BUILD_BINDING.json"]);need(len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="acab25971ba495884e6113e27c6d2a209d420861bf252f2f75e8dfa752c6d10c","bound input inventory")
    need(all(D(package[n.removeprefix("packages/tria-web/")])==h for n,h in binding["outputs"].items()),"all11 actual bound outputs")
    need(files["r40-helper-source.txt"].decode().splitlines()==["313839afd488da2ce173b99179c699c881538dab","32630eabc5d459a6a2ebc59f3f13e7cc953883c6","12a70298ada421ade8bb8428d5a25030a4567495","af6a5be69725e9318cd0a280c5febd655d60339a","1f5a977e8ba2483683a30eb0477fcaf36140da16"],"exact source/tree/parent receipt")
    pins=[line.split("\t") for line in files["r40-test-pins.tsv"].decode().splitlines()]
    need(all(row in pins for row in [
        ["100644","e2d9f0ecb7b9e0686ca2b914f460dd8acc51ffb9","ecb07a34818f13353c3fd31c94d670850d918ad84b9f09b7fb17458d9c29fff6","29844","scripts/verify-webgpu-temporal-owner.cjs"],
        ["100644","78f515192ed33a521c6c608bca2419f199ba0875","8587f420d87484a3735f94d3b1dabbce7a15d329084c1323c870c9b20d1a2d24","25790","scripts/verify-webgpu-temporal-owner-receipt.py"],
        ["100644","d4325d47f235bca4aace21e3e81805aa27b2eda4","83a89e7ab69b05e90320122f2f9c5a9de8a68aa70cdeff0230987c8c6b7af6d5","10862","docs/R40_TEMPORAL_ENGINE_OWNER.md"]]),"original runner/guard/document pins")
    receipts={}
    with tempfile.TemporaryDirectory(prefix="tria-r40-audit-v2-") as tmp:
        tmp=Path(tmp);installed=tmp/"installed"
        for name,content in package.items():
            p=installed/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
        p=tmp/"npm-report.json";p.write_bytes(files["npm-package-report.json"])
        for backend,expected_rc in (("webgpu",1),("webgl2",0)):
            lane="temporal-"+backend;raw=tmp/lane
            for name,content in files.items():
                if name.startswith(lane+"/"):
                    q=tmp/name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(content)
            rc=tmp/(lane+".exit");rc.write_bytes(files[lane+".exit"])
            need(int(rc.read_text().strip())==expected_rc and files[lane+"-guard.exit"].strip()==b"0","actual specific diagnostic exit "+backend)
            receipt=tmp/(lane+"-replay.json")
            replay=subprocess.run([sys.executable,"-B",str(guard.resolve()),str(raw),str(rc),str(receipt),str(p),str(installed)],capture_output=True,text=True)
            need(replay.returncode==0 and receipt.read_bytes()==files[lane+"-receipt.json"],"independent exact original raw guard and receipt byte equality "+backend)
            receipts[backend]=json.loads(receipt.read_bytes())
    gpu,gl2=receipts["webgpu"],receipts["webgl2"]
    need(gpu["classification"]=="confirmed_guarded_red" and gpu["targetPass"] is False and tuple(gpu[k] for k in ("cases","frames","png","rgba","uniforms","rawFiles"))==(5,19,19,19,19,63),"exact complete guarded red")
    need(gl2["classification"]=="healthy_control" and gl2["targetPass"] is True and tuple(gl2[k] for k in ("cases","frames","png","rgba","uniforms","rawFiles"))==(1,4,4,4,0,10),"exact actual complete GL2 lane")
    expected=dict(pixels=64,maxGain=229,totalGain=14656,wrong=0)
    need(gpu["result"]["sensitivity"]==gpu["result"]["target"]==expected,"actual native temporal visual sensitivity and cross-owner exact gain")
    g=json.loads(files["temporal-webgpu/report.json"])
    native={}
    for c in g["cases"]:
        for f in c["frames"]:
            name=f["name"];u=files["temporal-webgpu/"+c["case"]+"/"+name+".uniform.bin"];rgba=files["temporal-webgpu/"+c["case"]+"/"+name+".rgba"]
            native[name]={"owner":f["owner"],"frameBefore":f["before"][f["owner"]]["frame"],"frameAfter":f["after"][f["owner"]]["frame"],"flags":list(struct.unpack_from("<4I",u,432)),"blend":struct.unpack_from("<f",u,400)[0],"withoutHistorySha256":D(u[:432]),"rgbaSha256":D(rgba),"centerEdge":[list(rgba[(32*80+x)*4:(32*80+x+1)*4]) for x in range(38,43)]}
    a,b,s=(native[k] for k in ("cold-b1","switch-b1","same-black1"))
    need(a["flags"]==[0,0,0,0] and b["flags"]==s["flags"]==[1,0,0,0] and a["withoutHistorySha256"]==b["withoutHistorySha256"]==s["withoutHistorySha256"] and b["frameBefore"]==a["frameBefore"]==0 and b["rgbaSha256"]==s["rgbaSha256"]!=a["rgbaSha256"],"exact native first B owner/history/witness")
    cold=files["temporal-webgpu/cold/cold-b1.rgba"];target=files["temporal-webgpu/cross-owner/switch-b1.rgba"];same=files["temporal-webgpu/same-owner/same-black1.rgba"]
    diffs=[(i%80,i//80,list(cold[4*i:4*i+4]),list(target[4*i:4*i+4])) for i in range(80*64) if cold[4*i:4*i+4]!=target[4*i:4*i+4]]
    need(target==same and len(diffs)==64 and all(x==40 and p==[0,0,0,255] and q==[229,229,229,255] for x,y,p,q in diffs) and {x[1] for x in diffs}==set(range(64)),"exact all64 edge pixels differ; no other changed full RGBA")
    need(gl2["imageSha256"]["gl2-cold"]==gl2["imageSha256"]["gl2-b1"]=="479b611f73f68815fe556454f995e6972cbd5cb35f4155b77a52e8799066879a","actual GL2 independent target cold equality")
    result={"schema":1,"scope":"Actual existing hosted software browser archive only; no new product/browser run, no physical GPU or froxel claim","job":159858895502,"run":51712240264,"artifact":17820121091,"original":{"bytes":271599,"sha256":D(joint.read_bytes()),"zipEntries":262,"manifestEntries":261,"manifestSha256":manifest},"prior":{"bytes":len(fresh.read_bytes()),"sha256":D(fresh.read_bytes()),"zipEntries":227,"manifestSha256":prior_manifest,"npmMembers":65,"bindingInputs":208,"bindingOutputs":11},"guard":{"sha256":D(gp),"bothByteExactHostedReceipts":True},"runtime":{"browser":g["browser"],"node":g["node"],"launch":g["launch"]},"nativeFrames":native,"exactDiff":{"x":40,"y":[0,63],"cold":[0,0,0,255],"crossOwner":[229,229,229,255],"pixels":len(diffs),"sameOwnerEqualsCrossOwner":True},"webgpu":gpu,"webgl2":gl2}
    out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:result[k] for k in ("original","guard","runtime","exactDiff")}),json.dumps({"webgpu":{k:gpu[k] for k in ("classification","frames","png","rgba","uniforms","rawFiles","result")},"gl2":{k:gl2[k] for k in ("classification","frames","png","rgba","uniforms","rawFiles")}}))
if __name__=="__main__":main()

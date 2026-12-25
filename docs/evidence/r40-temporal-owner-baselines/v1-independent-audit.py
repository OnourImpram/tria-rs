#!/usr/bin/env python3
"""Read-only archive replay; no browser, product runtime, compiler or remote action."""
import hashlib,io,json,os,re,subprocess,sys,tarfile,tempfile,zipfile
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
    files,manifest=archive(joint,125992,"2618c6e7d0a600f5a1bb1ccff57dd77c13652268aea1ad18c859443cfaada622",87)
    prev,prior_manifest=archive(fresh,4969057,"59a7960afd5a57898a195c2312485d2008894ef3150b674ffab524e273b8ab9d",227,"a9d5037297bef06b69b28b9c834ca2b9c48931da275d38d10e4ea20543f3b2e3")
    need(b"workflow_head=5aee79a7a2ad575c51f8a7adedc7a70562129b5a\nworkflow_run=51711557231\nworkflow_attempt=1\n" in files["workflow.txt"],"exact original workflow/run/attempt")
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
    need(not any(n.startswith("temporal-webgpu/") for n in files),"no WebGPU actual raw frame/report")
    need(files["temporal-webgpu.exit"].strip()==b"2" and files["temporal-webgpu-guard.exit"].strip()==b"1","WebGPU inconclusive exact exits")
    log=files["temporal-webgpu.log"].decode();need("Headful software Vulkan uses Playwright full Chromium; unset CHROME_BIN/headless shell" in log and "R40_TEMPORAL_FRAME" not in log,"launch argument assertion precedes browser")
    failed=json.loads(files["temporal-webgpu-receipt.json"]);need(failed["classification"]=="inconclusive" and failed["classificationVerified"] is False and failed["targetPass"] is False and "temporal-webgpu/report.json" in failed["error"],"retained exact failed receipt")
    with tempfile.TemporaryDirectory(prefix="tria-r40-audit-") as tmp:
        tmp=Path(tmp);installed=tmp/"installed";raw=tmp/"temporal-webgl2"
        for name,content in package.items():
            p=installed/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
        for name,content in files.items():
            if name.startswith("temporal-webgl2/"):
                p=tmp/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
        p=tmp/"npm-report.json";p.write_bytes(files["npm-package-report.json"])
        rc=tmp/"exit.txt";rc.write_bytes(files["temporal-webgl2.exit"])
        receipt=tmp/"gl2-replay.json"
        result=subprocess.run([sys.executable,"-B",str(guard.resolve()),str(raw),str(rc),str(receipt),str(p),str(installed)],capture_output=True,text=True)
        need(result.returncode==0 and receipt.read_bytes()==files["temporal-webgl2-receipt.json"],"independent exact original GL2 raw guard and receipt byte equality")
        # Guard must reject actual incomplete WebGPU. Replayed error path differs
        # locally, so compare classification only and preserve hosted raw text.
        rc.write_bytes(files["temporal-webgpu.exit"]);rejection=tmp/"gpu-replay.json";empty=tmp/"temporal-webgpu";empty.mkdir()
        gpu=subprocess.run([sys.executable,"-B",str(guard.resolve()),str(empty),str(rc),str(rejection),str(p),str(installed)],capture_output=True,text=True)
        rejected=json.loads(rejection.read_bytes());need(gpu.returncode==1 and rejected["classification"]=="inconclusive" and rejected["classificationVerified"] is False and rejected["targetPass"] is False,"independent incomplete GPU guard negative")
    actual=json.loads(files["temporal-webgl2-receipt.json"])
    need(actual["backend"]=="webgl2" and actual["classification"]=="healthy_control" and actual["targetPass"] is True and (actual["cases"],actual["frames"],actual["png"],actual["rgba"],actual["uniforms"],actual["rawFiles"])==(1,4,4,4,0,10),"exact actual complete GL2 lane")
    need(actual["imageSha256"]["gl2-cold"]==actual["imageSha256"]["gl2-b1"]=="479b611f73f68815fe556454f995e6972cbd5cb35f4155b77a52e8799066879a","actual GL2 independent target cold equality")
    need(actual["imageSha256"]["gl2-a1"]==actual["imageSha256"]["gl2-a2"]=="1f55ffcddc1fce4d4ab43d09da1f8e58730a19bf3aadd78331c3eaaa8b9b4410","actual GL2 white warm controls")
    result={"schema":1,"scope":"Actual existing diagnostic archive only; no new product/browser run, no WebGPU observation","job":159856692444,"run":51711557231,"artifact":17819850749,"original":{"bytes":125992,"sha256":D(joint.read_bytes()),"zipEntries":87,"manifestEntries":86,"manifestSha256":manifest},"prior":{"bytes":len(fresh.read_bytes()),"sha256":D(fresh.read_bytes()),"zipEntries":227,"manifestSha256":prior_manifest,"npmMembers":65,"bindingInputs":208,"bindingOutputs":11},"guard":{"sha256":D(gp),"gl2ByteExactHostedReceipt":True,"gpuIncompleteRejected":True},"webgpu":{"classification":"inconclusive","stage":"before browser launch; inherited CHROME_BIN explicitly rejected by existing headed profile","frames":0,"png":0,"rgba":0,"uniforms":0,"runnerExit":2,"guardExit":1,"hostedReceipt":failed},"webgl2":actual}
    out.write_text(json.dumps(result,indent=2)+"\n");print(json.dumps({k:result[k] for k in ("original","guard","webgpu")}),json.dumps({"gl2":{k:actual[k] for k in ("classification","frames","png","rgba","uniforms","rawFiles","imageSha256")}}))
if __name__=="__main__":main()

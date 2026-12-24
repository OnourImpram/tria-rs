#!/usr/bin/env python3
"""Independent R34 joint baseline archive and CPU canvas audit (no renderer)."""
import collections,hashlib,json,sys,zipfile
from pathlib import Path,PurePosixPath
D=lambda b:hashlib.sha256(b).hexdigest()
raw=Path(sys.argv[1]).read_bytes()
assert len(raw)==114906 and D(raw)=="b2cc523b431ee269c0a1c1f1c8e94518053605b7fbf3caea25750e833f7e48f3"
with zipfile.ZipFile(sys.argv[1]) as z:
    names=z.namelist()
    assert len(names)==len(set(names))==85 and z.testzip() is None
    for i in z.infolist():
        p=PurePosixPath(i.filename)
        assert not i.is_dir() and not p.is_absolute() and ".." not in p.parts and (i.external_attr>>16)&0o170000!=0o120000
    manifest={}
    for line in z.read("SHA256SUMS").decode().splitlines():
        digest,name=line.split("  ",1)
        assert name not in manifest and D(z.read(name))==digest
        manifest[name]=digest
    assert len(manifest)==84 and set(manifest)==set(names)-{"SHA256SUMS"}
    report=json.loads(z.read("canvas/report.json"))
    receipt=json.loads(z.read("canvas-receipt.json"))
    joint=json.loads(z.read("joint-receipt.json"))
    inp=json.loads(z.read("input-receipt.json"))
    assert joint["workflowHead"]=="2ecfc6993e22d05c54247e8d4c186fedfa7fc914" and joint["workflowRun"]=="51654300264"
    assert joint["auditVerified"] is True and joint["bothTargetsPass"] is False
    assert all(v=="success" for v in joint["outcomes"].values())
    assert joint["boundCommit"]=="24bcced9a118e8e28f3cd8eefd10a0324347a1a2" and joint["boundTree"]=="c4ba52bca66eb2f57af3b8b81946d25cc8683bb2"
    assert inp["buildRunId"]==51647747491 and inp["buildJobId"]==159645814208 and inp["artifactId"]==17792872916
    assert inp["artifactSha256"]=="e636013a08206adc908f42e8d46971948d88214a2d3dfaf32c6d4a3ea0493e99"
    assert inp["npmArchiveSha256"]=="fd756c096b89a607ae0a689325fb3ad2f7065285c8616d94dcd60bd25fd1f52b"
    assert inp["bindingSha256"]==D(z.read("BUILD_BINDING.json"))=="2adf1bd4358a617d0fbc9b1489eb1b7e9b276a96b82f32765c1470e1deab16ab"
    assert inp["archiveManifestFiles"]==101 and inp["npmFiles"]==65 and inp["bindingInputs"]==208 and inp["bindingOutputs"]==11
    assert inp["freshBuildReceipt"] is True and inp["recompiledInThisJob"] is False
    assert joint["inputReceiptSha256"]==D(z.read("input-receipt.json"))
    for lane,file in (("canvas","canvas-receipt.json"),("orbit","orbit-receipt.json")):
        assert joint["lanes"][lane]["receiptSha256"]==D(z.read(file))
        assert joint["lanes"][lane]["classificationVerified"] is True and joint["lanes"][lane]["targetPass"] is False
    assert z.read("canvas.exit")==b"1\n" and z.read("orbit-exit.txt")==b"1\n"
    assert not report["pageErrors"] and report["browser"]=="151.0.7922.34"
    assert report["status"]=="OBSERVED_INCOMPATIBLE_TARGET_MUTATION" and report["pass"] is False
    rows=[]
    def rgba(prefix,suffix,size,counts,expected_hash=None):
        name=f"canvas/{prefix}-{suffix}.rgba"; b=z.read(name)
        actual=dict(collections.Counter(b[i:i+4].hex() for i in range(0,len(b),4)))
        assert len(b)==size*4 and actual==counts,(name,actual)
        if expected_hash:assert D(b)==expected_hash
        return {"file":name,"bytes":len(b),"sha256":D(b),"colors":actual}
    refsha="b8b3ee74bf0b8f2881521ee85e33eefde07750f4d1f9a04936898a5eb6e15fcb"
    scenesha="3f9533493c024b808044c5b7795f8c2402b7d1cb34a2edbb6596736cd5f66788"
    assert [m["module"] for m in report["modules"]]==["cpu","gpu-entry-cpu"]
    for m in report["modules"]:
        prefix=m["module"]; pixels=[]
        for phase in ("reference","validInitial","validFinal"):
            pixels.append(rgba(prefix,phase,4096,{"000000ff":3840,"0000ffff":256},refsha))
        for case,extent,after,frames in (("changed",(97,65),(64,64),(2,3)),("same",(64,64),(64,64),(3,4))):
            v=m[case]
            assert v["error"]=={"name":"Error","message":"Failed to acquire 2D blit context","code":None}
            assert v["twoDContextNull"] is True and "SwiftShader" in v["adapter"]["unmaskedRenderer"]
            for phase,dim,frame in (("before",extent,frames[0]),("after",after,frames[1]),("recovered",after,frames[1])):
                r=v[phase]
                assert (r["width"],r["height"])==dim==(r["bufferWidth"],r["bufferHeight"])
                assert r["webgl2"] and r["sameContext"] and not r["lost"] and r["error"]==0 and r["alpha"] and r["preserveDrawingBuffer"]
                assert r["engine"]=={"width":64,"height":64,"nodes":1,"frameCount":frame,"sceneSha256":scenesha}
                color="ff0000ff" if phase=="before" or (phase=="after" and case=="same") else "00000000" if phase=="after" else "00ff00ff"
                pic=rgba(prefix,case+"-"+phase,dim[0]*dim[1],{color:dim[0]*dim[1]},r["picture"]["sha256"]);pixels.append(pic)
        for phase,extent,frames in (("validInitial",[97,65],(1,2)),("validFinal",[64,64],(4,5))):
            r=m[phase]
            assert r["error"] is None and r["contextSame"] is True and r["before"]["canvas"]==extent and r["after"]["canvas"]==[64,64]
            assert (r["before"]["engine"]["frameCount"],r["after"]["engine"]["frameCount"])==frames
            assert r["picture"]["sha256"]==refsha
        scene_names=[n for n in names if n.startswith("canvas/"+prefix+"-") and n.endswith(".scene.json")]
        assert len(scene_names)==11 and all(D(z.read(n))==scenesha and isinstance(json.loads(z.read(n)),dict) for n in scene_names)
        rows.append({"module":prefix,"adapter":m["changed"]["adapter"],"rawImages":pixels,"scenes":11,"sceneSha256":scenesha,"validFramePairs":[[1,2],[4,5]],"rejectedFramePairs":[[2,3],[3,4]],"changedExtent":[[97,65],[64,64]],"sameExtent":[[64,64],[64,64]]})
    assert len([n for n in names if n.endswith(".rgba")])==18 and len([n for n in names if n.endswith(".scene.json")])==22
    assert receipt["classificationVerified"] and not receipt["targetPass"] and receipt["rawReportSha256"]==D(z.read("canvas/report.json"))
    log=z.read("canvas.log").decode().splitlines()
    assert [json.loads(l.split("CPU_CANVAS_CASE ",1)[1]) for l in log if l.startswith("CPU_CANVAS_CASE ")]==report["modules"]
    assert json.loads(next(l for l in reversed(log) if l.strip()))=={"status":report["status"],"pass":report["pass"],"classifications":report["classifications"]}
    out={"schema":1,"verified":True,"scope":"actual R33 baseline native WebGL2 rejected CPU blits, software Chromium; no fixed target or hardware claim","archiveBytes":len(raw),"archiveSha256":D(raw),"manifestSha256":D(z.read("SHA256SUMS")),"files":len(names),"manifestFiles":len(manifest),"workflowRun":51654300264,"job":159667736517,"artifact":17796630959,"jointReceiptSha256":D(z.read("joint-receipt.json")),"canvasReceiptSha256":D(z.read("canvas-receipt.json")),"orbitReceiptSha256":D(z.read("orbit-receipt.json")),"inputReceiptSha256":D(z.read("input-receipt.json")),"canvasReportSha256":D(z.read("canvas/report.json")),"canvasLogSha256":D(z.read("canvas.log")),"browser":report["browser"],"canvasClassification":"OBSERVED_INCOMPATIBLE_TARGET_MUTATION","canvasTargetPass":False,"rawRgbaFiles":18,"sceneFiles":22,"cases":rows}
    print(json.dumps(out,indent=2))

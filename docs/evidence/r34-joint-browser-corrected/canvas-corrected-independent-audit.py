#!/usr/bin/env python3
"""Independent R34 corrected joint archive and CPU canvas audit (no renderer)."""
import collections,hashlib,json,sys,zipfile
from pathlib import Path,PurePosixPath
D=lambda b:hashlib.sha256(b).hexdigest()
raw=Path(sys.argv[1]).read_bytes()
assert len(raw)==122267 and D(raw)=="0db1f1d868ecd89f0e5dce3efc48ecbae4656e9c129e5f9c3fff82f24ee4a2eb"
with zipfile.ZipFile(sys.argv[1]) as z:
    names=z.namelist()
    assert len(names)==len(set(names))==90 and z.testzip() is None
    for i in z.infolist():
        p=PurePosixPath(i.filename)
        assert not i.is_dir() and not p.is_absolute() and ".." not in p.parts and (i.external_attr>>16)&0o170000!=0o120000
    manifest={}
    for line in z.read("SHA256SUMS").decode().splitlines():
        digest,name=line.split("  ",1)
        assert name not in manifest and D(z.read(name))==digest
        manifest[name]=digest
    assert len(manifest)==89 and set(manifest)==set(names)-{"SHA256SUMS"}
    report=json.loads(z.read("canvas/report.json"))
    receipt=json.loads(z.read("canvas-receipt.json"))
    joint=json.loads(z.read("joint-receipt.json"))
    inp=json.loads(z.read("input-receipt.json"))
    assert joint["workflowHead"]=="8f6fb8f9627f424c15db4a2ef6c5625963d9e90f" and joint["workflowRun"]=="51656380628"
    assert joint["auditVerified"] is True and joint["bothTargetsPass"] is True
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
        assert joint["lanes"][lane]["classificationVerified"] is True and joint["lanes"][lane]["targetPass"] is True
    assert z.read("canvas.exit")==b"0\n" and z.read("orbit-exit.txt")==b"0\n"
    assert not report["pageErrors"] and report["browser"]=="151.0.7922.34"
    assert report["status"]=="OBSERVED_NO_HARM" and report["pass"] is True
    assert joint['correctedCommit']=='d6525df317d3167b90aeca771b3cca11b731350b' and joint['correctedTree']=='1dbe4071195290346b70370f15b2d2598d5a0ee0'
    assert joint['verifiedAfterBrowserViews'] is True and joint['nodeControls']==17
    compile_raw=z.read('compile-receipt.json');comp=json.loads(compile_raw)
    assert D(compile_raw)==joint['compileReceiptSha256']=='ac120ca0e2ebeda0c0a658705f32c124c26d85319b2456e4ac8e90e9b444702c'
    assert comp['strictSingleEmission'] is True and comp['typescript']=='Version 6.0.2'
    assert comp['correctedCommit']==joint['correctedCommit'] and comp['correctedTree']==joint['correctedTree']
    assert comp['originalNpmArchiveSha256']==inp['npmArchiveSha256'] and comp['originalBindingSha256']==inp['bindingSha256']
    assert comp['tscLogSha256']==D(z.read('strict-tsc.log'))
    npm=json.loads(z.read('npm-package-report.json'))
    original={r['path']:{'bytes':r['bytes'],'sha256':r['sha256']} for r in npm['files']}
    assert len(original)==65 and comp['originalInventory']==original
    expected={'canvas':{'src/engine.ts','dist/engine.js','dist/engine.js.map'},'orbit':{'src/controls.ts','dist/controls.js','dist/controls.js.map'}}
    combined=comp['combinedInventory'];assert set(combined)==set(original)
    assert {n for n in original if original[n]!=combined[n]}==expected['canvas']|expected['orbit']==set(comp['combinedChanges'])
    for lane,paths in expected.items():
        view=comp['views'][lane]
        assert set(view['changes'])==paths
        assert view['inventory']=={n:combined[n] if n in paths else original[n] for n in original}
    assert combined['src/engine.ts']=={'bytes':66494,'sha256':'5e4c7cbef1688482b915e993750db31c8e2accfcc7ff83acc14b354ff2b2883c'}
    assert combined['src/controls.ts']=={'bytes':11747,'sha256':'681b5004dc0d2b55cc9f3f6d2f206b6e73ec67ac96080bfe003e1d4cfe22fe3c'}
    assert combined['dist/engine.js']=={'bytes':62697,'sha256':'c182d89a0674b70115dde745a25ff745a0795391d5d07aa8b059051ebfc319bb'}
    assert combined['dist/controls.js']=={'bytes':11810,'sha256':'77418399bb0bca65e4a7974326349b69dc65e94199249c371d5af663ddb63000'}
    assert combined['dist/engine.js.map']=={'bytes':56059,'sha256':'3818c7a3638b3408b86e8fdcd49c2f9085d38737767d323bcdb5066fedb19cac'}
    assert combined['dist/controls.js.map']=={'bytes':10974,'sha256':'44609b468ab67b1cdd6595819e978c41ff3d3ff00edf17705aa7da345513496b'}
    wasm={n for n in original if n.startswith('wasm/')};assert len(wasm)==10 and all(original[n]==combined[n] for n in wasm)
    node=z.read('node-controls.log');assert D(node)==joint['nodeLogSha256']
    assert all(x in node.decode().splitlines() for x in ('# tests 17','# pass 17','# fail 0','# skipped 0'))
    # Independently verify original npm member map from the actual original archive too.
    import io,tarfile
    original_artifact=Path(sys.argv[2]).read_bytes()
    assert D(original_artifact)==inp['artifactSha256'] and len(original_artifact)==4799095
    with zipfile.ZipFile(io.BytesIO(original_artifact)) as parent_zip:
        assert parent_zip.testzip() is None
        original_npm=parent_zip.read('npm/tria-rs-web-1.0.0.tgz')
        assert D(original_npm)==inp['npmArchiveSha256']
        with tarfile.open(fileobj=io.BytesIO(original_npm),mode='r:gz') as tar:
            entries={}
            for member in tar.getmembers():
                if member.isdir():continue
                assert member.isfile() and member.name.startswith('package/')
                name=member.name.removeprefix('package/');assert name not in entries
                data=tar.extractfile(member).read()
                entries[name]={'bytes':len(data),'sha256':D(data)}
            assert entries==original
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
        for case,extent,after,frames in (("changed",(97,65),(97,65),(2,2)),("same",(64,64),(64,64),(2,2))):
            v=m[case]
            assert v["error"]=={"name":"Error","message":"Failed to acquire 2D blit context","code":None}
            assert v["twoDContextNull"] is True and "SwiftShader" in v["adapter"]["unmaskedRenderer"]
            for phase,dim,frame in (("before",extent,frames[0]),("after",after,frames[1]),("recovered",after,frames[1])):
                r=v[phase]
                assert (r["width"],r["height"])==dim==(r["bufferWidth"],r["bufferHeight"])
                assert r["webgl2"] and r["sameContext"] and not r["lost"] and r["error"]==0 and r["alpha"] and r["preserveDrawingBuffer"]
                assert r["engine"]=={"width":64,"height":64,"nodes":1,"frameCount":frame,"sceneSha256":scenesha}
                color="ff0000ff" if phase in ("before","after") else "00ff00ff"
                pic=rgba(prefix,case+"-"+phase,dim[0]*dim[1],{color:dim[0]*dim[1]},r["picture"]["sha256"]);pixels.append(pic)
        for phase,extent,frames in (("validInitial",[97,65],(1,2)),("validFinal",[64,64],(2,3))):
            r=m[phase]
            assert r["error"] is None and r["contextSame"] is True and r["before"]["canvas"]==extent and r["after"]["canvas"]==[64,64]
            assert (r["before"]["engine"]["frameCount"],r["after"]["engine"]["frameCount"])==frames
            assert r["picture"]["sha256"]==refsha
        scene_names=[n for n in names if n.startswith("canvas/"+prefix+"-") and n.endswith(".scene.json")]
        assert len(scene_names)==11 and all(D(z.read(n))==scenesha and isinstance(json.loads(z.read(n)),dict) for n in scene_names)
        rows.append({"module":prefix,"adapter":m["changed"]["adapter"],"rawImages":pixels,"scenes":11,"sceneSha256":scenesha,"validFramePairs":[[1,2],[2,3]],"rejectedFramePairs":[[2,2],[2,2]],"changedExtent":[[97,65],[97,65]],"sameExtent":[[64,64],[64,64]]})
    assert len([n for n in names if n.endswith(".rgba")])==18 and len([n for n in names if n.endswith(".scene.json")])==22
    assert receipt["classificationVerified"] and receipt["targetPass"] and receipt["rawReportSha256"]==D(z.read("canvas/report.json"))
    log=z.read("canvas.log").decode().splitlines()
    assert [json.loads(l.split("CPU_CANVAS_CASE ",1)[1]) for l in log if l.startswith("CPU_CANVAS_CASE ")]==report["modules"]
    assert json.loads(next(l for l in reversed(log) if l.strip()))=={"status":report["status"],"pass":report["pass"],"classifications":report["classifications"]}
    out={"schema":1,"verified":True,"scope":"actual isolated corrected TS canvas view on original R33 WASM, native WebGL2/CPU blit; no final integrated R34 or hardware claim","archiveBytes":len(raw),"archiveSha256":D(raw),"manifestSha256":D(z.read("SHA256SUMS")),"files":len(names),"manifestFiles":len(manifest),"workflowRun":51656380628,"job":159674670758,"artifact":17796288393,"jointReceiptSha256":D(z.read("joint-receipt.json")),"canvasReceiptSha256":D(z.read("canvas-receipt.json")),"orbitReceiptSha256":D(z.read("orbit-receipt.json")),"inputReceiptSha256":D(z.read("input-receipt.json")),"canvasReportSha256":D(z.read("canvas/report.json")),"canvasLogSha256":D(z.read("canvas.log")),"browser":report["browser"],"canvasClassification":"OBSERVED_NO_HARM","canvasTargetPass":True,"compileReceiptSha256":D(compile_raw),"combinedChanges":comp["combinedChanges"],"compiledMembers":{n:combined[n] for n in comp["combinedChanges"]},"verifiedOriginalNpmMembers":65,"verifiedUnchangedWasmMembers":10,"nodeControls":17,"rawRgbaFiles":18,"sceneFiles":22,"cases":rows}
    print(json.dumps(out,indent=2))

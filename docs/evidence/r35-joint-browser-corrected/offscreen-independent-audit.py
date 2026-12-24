#!/usr/bin/env python3
"""Independent byte-only R35 corrected-v2 archive Offscreen type/worker audit.

Reads original diagnostic ZIP and already-transferred original fresh R34 ZIP.
No extraction, install, compiler or browser execution. Replays known exact
guard module after verifying its digest and independently rechecks archived
TypeScript resolution strings at unavailable original hosted install path.
"""
import hashlib, io, json, re, stat, sys, tarfile, zipfile
from pathlib import Path, PurePosixPath

def sha(b): return hashlib.sha256(b).hexdigest()
def read_manifest(z, count):
    names=z.namelist()
    assert len(names)==len(set(names))==len(set(n.casefold() for n in names))==count and z.testzip() is None
    for n in names:
        i=z.getinfo(n)
        assert n==PurePosixPath(n).as_posix() and not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts and "\\" not in n
        assert not i.is_dir() and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG)
    rows=[(n.removeprefix("./"),h) for h,n in (l.split("  ",1) for l in z.read("SHA256SUMS").decode().splitlines())]
    m=dict(rows)
    assert len(rows)==len(m)==count-1 and set(m)==set(names)-{"SHA256SUMS"}
    assert all(re.fullmatch(r"[0-9a-f]{64}",h) and sha(z.read(n))==h for n,h in rows)
    return m

class ReadOnlyTree:
    def __init__(self, files, path=""):
        self.files=files
        self.path=path
    def __truediv__(self,name): return type(self)(self.files,(self.path+"/"+str(name)).lstrip("/"))
    @property
    def name(self): return PurePosixPath(self.path).name
    def is_file(self): return self.path in self.files
    def is_symlink(self): return False
    def is_dir(self): return any(n.startswith(self.path+"/" if self.path else "") for n in self.files)
    def iterdir(self):
        prefix=self.path+"/" if self.path else ""
        return (self/name for name in sorted({n[len(prefix):].split("/")[0] for n in self.files if n.startswith(prefix)}))
    def read_bytes(self): return self.files[self.path]
    def read_text(self): return self.read_bytes().decode()

def main(diagnostic, fresh, provider_sha, provider_size, artifact):
    db=Path(diagnostic).read_bytes();fb=Path(fresh).read_bytes()
    assert re.fullmatch(r"[0-9a-f]{64}", provider_sha) and len(db)==int(provider_size) and sha(db)==provider_sha
    assert len(fb)==4838628 and sha(fb)=="3d4c8cb8f4ac172a8a92ba3b99b57f5c64d833a31a808dd2d75d5b7b1da4441f"
    with zipfile.ZipFile(io.BytesIO(db)) as z,zipfile.ZipFile(io.BytesIO(fb)) as f:
        dm=read_manifest(z,len(z.namelist()));fm=read_manifest(f,116)
        d=ReadOnlyTree({n:z.read(n) for n in z.namelist()})
        report=json.loads(f.read("npm/web-package-report.json"))
        assert z.read("npm-web-package-report.json")==f.read("npm/web-package-report.json")
        npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2415282 and sha(npm)==report["archiveSha256"]=="18c0a92cb9769fcce483d6dd3d143d493a787ef2e9d5c9c96f6597c38bf8ae15"
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz") as t:
            ms=t.getmembers();assert len(ms)==65
            files={}
            for x in ms:
                assert x.isfile() and x.name.startswith("package/") and x.name==PurePosixPath(x.name).as_posix() and ".." not in PurePosixPath(x.name).parts
                n=x.name.removeprefix("package/");assert n not in files
                files[n]=t.extractfile(x).read()
        def item(b): return {"bytes":len(b),"sha256":sha(b)}
        def inv(data): return {n:item(b) for n,b in data.items()}
        actual=inv(files);expected={x["path"]:{"bytes":x["bytes"],"sha256":x["sha256"]} for x in report["files"]}
        assert len(expected)==len(report["files"])==65 and actual==expected
        assert sum(len(x) for x in files.values())==report["unpackedBytes"]
        installed=json.loads(z.read("installed-member-receipt.json"))
        assert installed["exactAllBytes"] is True and installed["members"]==65
        assert installed["packageMembers"]=={n:[v["bytes"],v["sha256"]] for n,v in actual.items()}
        assert installed["archiveSha256"]==sha(npm)
        # Independently reproduce the exact source and type-erased output edits.
        olddoc='''  /**
   * Renders one frame and blits pixels directly from WASM linear memory into a
   * browser `HTMLCanvasElement` via `putImageData` without extra JS pixel copies.
   */
'''
        newdoc='''  /**
   * Renders one CPU frame to a 2D `HTMLCanvasElement` or `OffscreenCanvas`,
   * including in a dedicated worker with OffscreenCanvas and ImageData support.
   * Resizes the canvas to the engine viewport if needed, copies RGBA bytes from
   * WASM linear memory into an ImageData buffer, and calls `putImageData`.
   * Rejects an incompatible canvas context before drawing or resizing.
   */
'''
        oldsig="renderToCanvas(canvas: HTMLCanvasElement): void"
        newsig="renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void"
        cast='    const ctx = canvas.getContext("2d") as CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D | null;'
        oldctx='    const ctx = canvas.getContext("2d");'
        def one(s,a,b):
            assert s.count(a)==1
            return s.replace(a,b)
        def indented(doc): return "".join("  "+l for l in doc.splitlines(keepends=True))
        source=one(one(one(files["src/engine.ts"].decode(),olddoc,newdoc),oldsig,newsig),oldctx,cast).encode()
        assert len(source)==66807 and sha(source)=="8d294be51c283e74e4ee82d644341bd12c4125260ddfddbdf56d35c4e2371592"
        assert hashlib.sha1(b"blob "+str(len(source)).encode()+b"\0"+source).hexdigest()=="3e3dce26cdabf2c98616b99c2d5f209b436b22d1"
        emission_names={"dist/engine.js","dist/engine.js.map","dist/engine.d.ts","dist/gpu.js","dist/gpu.js.map"}
        assert {n for n in z.namelist() if n.startswith("emission/")}=={"emission/"+Path(n).name for n in emission_names}
        emitted={n:z.read("emission/"+Path(n).name) for n in emission_names}
        assert one(files["dist/engine.js"].decode(),indented(olddoc),indented(newdoc)).encode()==emitted["dist/engine.js"]
        assert one(one(files["dist/engine.d.ts"].decode(),indented(olddoc),indented(newdoc)),oldsig,newsig).encode()==emitted["dist/engine.d.ts"]
        for name in ("engine","gpu"):
            n=f"dist/{name}.js.map";o=json.loads(files[n]);u=json.loads(emitted[n])
            assert o["file"]==u["file"] and o["sources"]==u["sources"] and u["mappings"] and o["mappings"]!=u["mappings"]
        assert all(emitted[n]!=files[n] for n in emission_names)
        compile_receipt=json.loads(z.read("causal-views-receipt.json"))
        assert compile_receipt["originalPackageMembers"]==65 and compile_receipt["fullEmittedDistMembers"]==30
        assert set(compile_receipt["fullDistChanged"])==emission_names
        assert all(compile_receipt[k] is True for k in ("engineSourceRuntimeBodyUnchanged","engineExecutableJSByteIdenticalWithoutJSDoc","engineDtsOnlyJSDocAndCanvasUnion"))
        full={n:actual[n] for n in actual if n.startswith("dist/")};full.update(inv(emitted));assert full==compile_receipt["fullDistInventory"]
        engine_files=dict(files);engine_files["src/engine.ts"]=source
        engine_files.update({n:b for n,b in emitted.items() if n.startswith("dist/engine.")})
        engine_inventory=inv(engine_files)
        gpu_inventory=dict(actual)
        gpu_inventory.update({n:item(b) for n,b in emitted.items() if n.startswith("dist/gpu.")})
        gpu_inventory["src/gpu.ts"]={"bytes":16666,"sha256":"bcc35bbf0acfd219c9e51e78dface3b4c091f9996cededcd4f1fa92487b60e65"}
        for view,inventory,delta in (("engine",engine_inventory,{"src/engine.ts","dist/engine.js","dist/engine.js.map","dist/engine.d.ts"}),("gpu",gpu_inventory,{"src/gpu.ts","dist/gpu.js","dist/gpu.js.map"})):
            v=compile_receipt["views"][view]
            assert len(inventory)==v["members"]==65 and v["packageMembers"]==inventory and set(v["changed"])==delta
            assert {n for n in inventory if inventory[n]!=actual[n]}==delta
        post=json.loads(z.read("post-causal-views-receipt.json"))
        assert post=={"originalMembers":65,"originalUnchanged":True,"engineCausalViewUnchangedAfter":True,"gl2CausalViewUnchangedAfter":True}
        assert z.read("engine-type-only-context-ast.log").decode().strip()=="Exact type-only 2D context AST verified"
        def tap(file,count):
            l=z.read(file).decode().splitlines()
            assert l.count("# tests "+str(count))==l.count("# pass "+str(count))==1
            assert all(l.count("# "+k+" 0")==1 for k in ("fail","cancelled","skipped","todo"))
        tap("focused-gl2-late-node.log",3);tap("combined-sdk.log",312)
        parser=z.read("offscreen-corrected-guard.py")
        assert len(parser)==23230 and sha(parser)=="99e7f94b727eeb8757fdb6b46b396db4cd998908a52887fd411d7094879e9e3f"
        g={"__name__":"r35_known_corrected_guard"};exec(compile(parser,"<known-r35-offscreen-corrected-v2-guard>","exec"),g)
        package=ReadOnlyTree(engine_files)
        identity=g["verify_package"](package,sha(emitted["dist/engine.js"]),sha(emitted["dist/engine.d.ts"]))
        # Original hosted absolute trace targets cannot be stat'ed locally.
        # Independently verify exact historical causal install paths and byte identity.
        historical=PurePosixPath("/home/runner/work/_temp/r35-engine-causal-consumer/node_modules/@tria-rs/web")
        assert compile_receipt["views"]["engine"]["package"]==str(historical)
        seen_res=[]
        def resolution(log,_package):
            expected={"@tria-rs/web":"dist/index.d.ts","@tria-rs/web/gpu":"dist/gpu.d.ts"}
            rows=g["REGEX_RES"].findall(log)
            assert len(rows)==2 and {r[0] for r in rows}==set(expected)
            for spec,p in rows:
                relative=expected[spec];assert p==str(historical/relative) and relative in engine_files
                assert f"with Package ID '@tria-rs/web/{relative}@1.0.0'." in log
                seen_res.append({"specifier":spec,"resolved":relative,"sha256":sha(engine_files[relative])})
            return [{"specifier":spec,"resolved":expected[spec]} for spec,_ in rows]
        g["resolution"]=resolution
        typ=g["type_lane"](d/"offscreen-types",int(z.read("offscreen-types-exit.txt")),package,identity)
        worker=g["worker_lane"](d/"offscreen-worker",int(z.read("offscreen-worker-exit.txt")),identity)
        receipt=json.loads(z.read("offscreen-receipt.json"))
        assert typ==receipt["type"] and worker==receipt["worker"] and len(seen_res)==12
        assert receipt["classification"]=="corrected_type_and_worker_verified" and receipt["classificationVerified"] is receipt["workerRuntimePass"] is receipt["typeTargetPass"] is True
        assert typ["node"]==worker["node"]=="v24.24.0" and worker["browser"]=="151.0.7922.34"
        assert typ["compiler"]=="Version 6.0.2" and len(typ["cases"])==6
        assert int(z.read("offscreen-parser-self-test.exit"))==int(z.read("offscreen-parser.exit"))==0
        joint=json.loads(z.read("joint-classification.json"))
        assert joint["verified"] is True
        assert "OFFSCREEN_TYPES_ACCEPTED" in z.read("offscreen-types.log").decode()
        assert "WORKER_CPU_OFFSCREEN_RUNTIME_SUPPORTED" in z.read("offscreen-worker.log").decode()
        assert z.read("fresh-binding-before.log")==z.read("fresh-binding-after.log")
        out={"schema":1,"verified":True,"scope":"Archive byte/guard replay only. No compiler/browser execution; original hosted resolution verified via exact historical causal install path and package identity.",
             "artifactId":int(artifact),"runId":51666216648,"jobId":159707221625,"archiveBytes":len(db),"archiveSha256":sha(db),
             "archiveEntries":len(dm)+1,"archiveDigests":len(dm),"freshArchiveEntries":len(fm)+1,"freshArchiveSha256":sha(fb),"npmMembers":len(actual),"npmSha256":sha(npm),
             "sourceBlob":"3e3dce26cdabf2c98616b99c2d5f209b436b22d1","sourceSha256":sha(source),"engineASTVerified":True,"engineExecutableJsByteExactWithoutDoc":True,"engineDtsExactDocUnionOnly":True,
             "fullCombinedDistChanged":sorted(emission_names),"emissionInventory":inv(emitted),"fullSdkCount":312,"focusedMockCount":3,"engineCausalMembers":len(engine_inventory),"gpuCausalMembers":len(gpu_inventory),
             "guardSha256":sha(parser),"receiptSha256":sha(z.read("offscreen-receipt.json")),"jointSha256":sha(z.read("joint-classification.json")),
             "typeStatus":typ["status"],"typeOriginalExit":typ["originalExit"],"compiler":typ["compiler"],"node":typ["node"],
             "typeCaseResults":[{k:r[k] for k in ("mode","kind","exit","diagnostics","stdoutSha256","stderrSha256")} for r in typ["cases"]],
             "actualInstalledResolutionRows":seen_res,"workerStatus":worker["status"],"workerOriginalExit":worker["originalExit"],"browser":worker["browser"],"workers":worker["workers"],"pixelPhases":worker["pixelPhases"],"rawRgbaFiles":worker["rawRgbaFiles"],"actualServerRequests":worker["actualServerRequests"],"workerCases":worker["cases"],"workerFileSha256":worker["fileSha256"],
             "classification":receipt["classification"],"typeTargetPass":receipt["typeTargetPass"],"workerRuntimePass":receipt["workerRuntimePass"],"originalPackageAndBothCausalViewsUnchanged":True}
        print(json.dumps(out,indent=2))
if __name__=="__main__":main(*sys.argv[1:])

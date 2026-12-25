#!/usr/bin/env python3
"""Independent R38 exact integrated fresh Web archive audit.
Usage: python3 audit.py FRESH_R38.zip FRESH_R37.zip JOINT_R38_BASELINE.zip
Pass JSON {"legacyGuard":..., "assetGuard":..., "typeSmoke":..., "npmConsumer":..., "adapterSpec":...} on stdin.
No new runtime, compiler, network, or installation. Inspect actual outputs/logs only.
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


def main(fresh_path,prior_path,baseline_path,inputs):
    raw=Path(fresh_path).read_bytes();prior=Path(prior_path).read_bytes();baseline=Path(baseline_path).read_bytes()
    assert len(raw)==4948876 and sha(raw)=="9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717"
    assert len(prior)==4916364 and sha(prior)=="61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5"
    assert len(baseline)==80841 and sha(baseline)=="d48150c4b20994ee725b2dc4f2acd0d1769d85a5746bba637fb8cbae40e200fe"
    with zipfile.ZipFile(io.BytesIO(raw))as z,zipfile.ZipFile(io.BytesIO(prior))as p,zipfile.ZipFile(io.BytesIO(baseline))as b:
        zm=read_manifest(z,215);pm=read_manifest(p,178);bm=read_manifest(b,71)
        assert z.read("source-commit.txt").decode().strip()=="d55de736fbfe953dd08545937e8ac6243c4eaf86"
        assert z.read("evidence/source.txt").decode().splitlines()[:4]==["79d73e9170681838342026eaca3f111929c739b1","f7bd95f72b77faf20d419b7a49da14e8e32a1341","d55de736fbfe953dd08545937e8ac6243c4eaf86","93c43269c3bad391630c75f351c78b0f9f8d1b44"]
        report_bytes=z.read("npm/web-package-report.json");report=json.loads(report_bytes);npm=z.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2426319 and sha(npm)==report["archiveSha256"]=="e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e"
        assert sha(report_bytes)=="7ad3ff60fc2a33ea046de2eff1446a620a0ee55936b07541eb49a1cc7988b852" and report["toolchain"]["typescript"]=="Version 6.0.2"
        def tarfiles(b):
            with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
                fs={}
                for x in t.getmembers():
                    assert x.isfile()and x.name.startswith("package/")and x.name==PurePosixPath(x.name).as_posix()and ".."not in PurePosixPath(x.name).parts
                    n=x.name.removeprefix("package/");assert n not in fs;fs[n]=t.extractfile(x).read()
                return fs
        files=tarfiles(npm);old=tarfiles(p.read("npm/tria-rs-web-1.0.0.tgz"));inventory={n:[len(v),sha(v)]for n,v in files.items()}
        assert len(files)==len(old)==65 and set(files)==set(old) and inventory=={x["path"]:[x["bytes"],x["sha256"]]for x in report["files"]}and sum(len(v)for v in files.values())==report["unpackedBytes"]
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert binding["mode"]=="fresh_build"and len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11
        assert binding["inputs"]["sha256"]=="47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf"==sha(json.dumps(binding["inputs"]["files"],sort_keys=True,separators=(",",":")).encode())
        assert sha(files["wasm/BUILD_BINDING.json"])=="085b32975d3772aed7dd4a85f03a1f1c788c226fc32ee7af1ffe9f58fa2257e0"
        for n,h in binding["outputs"].items():
            name=n.removeprefix("packages/tria-web/");assert inventory[name][1]==h==sha(z.read(name))
        assert inventory["wasm/tria_wasm_bg.wasm"]==[1538377,"577befb04d307b1da0beec97ea13bab7d82e21f66925e2615eed71316f48b389"] and inventory["wasm/tria_wasm_gpu_bg.wasm"]==[4696459,"576380640aebba194e2e91d8526268d26ec850b5d947a7d40fccf9e93e421905"]
        assert sha(files["src/engine.ts"])=="e6f63a63b12069b8f36db59d3830f82e0eb1d3545785b3ca3e3fcdd605ca9ea7"
        assert sha(files["src/gpu.ts"])=="8a71a7664891511868629f46fac1ba2802d5ff8b155e5215a1e834eb48c0c86c"
        # Exact emitted legacy fix predicted from previous compiled JS; require actual fresh output match.
        assert len(files["dist/engine.js"])==64629 and sha(files["dist/engine.js"])=="737384f728004f7773343328be99a8cbdd5a570b3e5c2e087a45b086559b9b7a"
        assert all(files[n]==old[n]for n in ("dist/engine.d.ts","dist/gpu.d.ts","dist/controls.d.ts"))
        assert all(files[n]!=old[n]for n in ("wasm/tria_wasm_bg.wasm","wasm/tria_wasm_gpu_bg.wasm","wasm/BUILD_BINDING.json","dist/engine.js","dist/gpu.js"))
        ti=json.loads(z.read("evidence/installed-transport-inventory.json"))
        assert ti["regularMembersVerified"]==65 and ti["allBytesMatchAuditedPackage"]is True and ti["archiveSha256"]==sha(npm) and ti["wasmSha256"]==inventory["wasm/tria_wasm_gpu_bg.wasm"][1]
        post=json.loads(z.read("evidence/installed-r38-post-inventory.json"))
        assert post=={"installedMembers":65,"sameAllBytesAfterAll84NodeCasesAndSixTypeCompilerCases":True,"archiveSha256":sha(npm)}
        prior_tests=[n for n in p.namelist()if n.startswith("evidence/installed-")and (n.endswith(".test.mjs")or n.endswith("-shared.mjs"))]
        assert len(prior_tests)==14
        retained={}
        for n in prior_tests:
            assert z.read(n)==p.read(n);retained[n.removeprefix("evidence/")]=sha(z.read(n))
        adaptation_files=[n for n in z.namelist()if n.startswith("evidence/installed-")and n.endswith("-adaptation.json")]
        expected=inputs["adapterSpec"]["installed"]
        assert sum(x["tests"]for x in expected)==14
        methods={}
        for n in adaptation_files:
            a=json.loads(z.read(n));assert a["archiveSha256"]==sha(npm)
            if n.endswith("r38-adaptation.json"):
                assert len(a["tests"])==3 and a["installedMembers"]==65
                for x,e in zip(a["tests"],expected):
                    assert all(x[k]==v for k,v in e.items())
                    name="installed-"+PurePosixPath(e["path"]).name
                    assert x["adapted"]==name and x["inverseExact"]is True
                    v=z.read("evidence/"+name)
                    assert len(v)==e["adaptedBytes"]and sha(v)==e["adaptedSha256"]
                    restored=v
                    pairs=[(o.encode(),q.encode())for o,q in e["pairs"]]
                    for o,q in reversed(pairs):assert restored.count(q)==1 and o not in restored;restored=restored.replace(q,o)
                    assert len(restored)==e["sourceBytes"]and sha(restored)==e["sourceSha256"]
                    rebuilt=restored
                    for o,q in pairs:assert rebuilt.count(o)==1 and q not in rebuilt;rebuilt=rebuilt.replace(o,q)
                    assert rebuilt==v and [i+1 for i,(a,b)in enumerate(zip(restored.splitlines(),v.splitlines()))if a!=b]==e["changedLines"]
                    if e["name"]!="reentrant-loss-resize":
                        assert restored==b.read(PurePosixPath(e["path"]).stem+".original.mjs") and v==b.read(PurePosixPath(e["path"]).stem+".installed.mjs")
                    methods[name]=x
            else:
                before=json.loads(p.read(n));assert {k:v for k,v in a.items()if k not in ("archiveSha256","archiveBytes")}=={k:v for k,v in before.items()if k not in ("archiveSha256","archiveBytes")}
        assert len(methods)==3
        counts={"transport":14,"r32-disposed":2,"r32-glb":7,"r32-glb-abi":2,"r33-texture":14,"r34-canvas":2,"r34-orbit":2,"r35-gl2-late":3,"r35-nearest":3,"r36-css":2,"r36-gpu":2,"r37-animation":7,"r37-sun-shadow":10,"r38-legacy-owner":8,"r38-default-material":4,"r38-reentrant-loss-resize":2}
        def tap(raw,count):
            data=raw.decode()
            for k,v in (("tests",count),("pass",count),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
                assert re.findall(r"(?m)^# "+k+r" (\d+)\s*$",data)==[str(v)],(k,count)
        for label,count in counts.items():tap(z.read("evidence/installed-"+label+".log"),count)
        assert sum(counts.values())==84 and sum(x for n,x in counts.items()if not n.startswith("r38"))==70
        for name,count in (("sdk.log",350),("focused-r38-legacy-owner.log",8),("focused-r38-default-material.log",4),("focused-r38-reentrant-loss-resize.log",2),("pure-lifecycle.log",15)):
            tap(z.read("evidence/"+name),count)
        guard=inputs["legacyGuard"].encode();assert len(guard)==5537 and sha(guard)=="e143ca79980576ab0ba915ac108fad5f5d22aee359737fa6128677bcc96665ca"
        g={"__name__":"known_r38_guard"};exec(compile(guard,"<known-r38-guard>","exec"),g)
        source_log=z.read("evidence/focused-r38-legacy-owner.log");installed=z.read("evidence/installed-r38-legacy-owner.log");rc=int(z.read("evidence/installed-r38-legacy-owner.exit"));assert rc==0 and int(z.read("evidence/focused-r38-legacy-owner.exit"))==0
        sr=g["classify"](source_log.decode(),0);ir=g["classify"](installed.decode(),rc)
        assert sr==ir and ir["classification"]=="no_gap_observed"and ir["targetPass"]is ir["classificationVerified"]is True
        aggregate=[json.loads(line.removeprefix("# R38_LEGACY_TEXTURE_OWNER_WITNESS "))for line in z.read("evidence/sdk.log").decode().splitlines()if line.startswith("# R38_LEGACY_TEXTURE_OWNER_WITNESS ")]
        assert aggregate==ir["witnesses"]
        for kind in ("focused","installed"):
            mocklog=z.read("evidence/"+kind+"-r38-reentrant-loss-resize.log").decode()
            mock_names=re.findall(r"(?m)^ok \d+ - (WebGPU typed loss resize keeps newer onLost resize during \w+ recovery)$",mocklog)
            assert mock_names==["WebGPU typed loss resize keeps newer onLost resize during manual recovery","WebGPU typed loss resize keeps newer onLost resize during automatic recovery"]
            assert int(z.read("evidence/"+kind+"-r38-reentrant-loss-resize.exit"))==0
        for kind,act,log in (("focused",sr,source_log),("installed",ir,installed)):
            receipt=json.loads(z.read("evidence/"+kind+"-r38-legacy-owner-receipt.json"))
            assert receipt=={"schema":1,**act,"logSha256":sha(log)}
        old_receipt=json.loads(b.read("legacy-texture-receipt.json"));assert old_receipt["classification"]=="confirmed_guarded_red" and old_receipt["originalExit"]==1
        old_rows={(w["entry"],w["phase"]):w for w in old_receipt["witnesses"]}
        for w in ir["witnesses"]:
            ow=old_rows[(w["entry"],w["phase"])]
            assert all(w[k]==ow[k]for k in ("targetInitialPixel","healthyBefore","healthyAfter","healthySceneBefore","healthySceneAfter","healthyFrames","healthyPickBefore","healthyPickAfter","liveUploadControl","nativeForwarded"))
            assert w["counts"]["rawAttempts"]==0 and w["nativeForwarded"]==0 and w["interceptedSentinel"]is False and w["errorMessage"]=="TriaEngine has been disposed"
        asset_guard=inputs["assetGuard"].encode();assert len(asset_guard)==8125 and sha(asset_guard)=="b39da4619e2ac2048e25a681dc86b9da80266bb1a628f47aa6d9c14143023b2f" and asset_guard==b.read("asset-material-guard.py")
        ag={"__name__":"known_r38_asset_guard"};exec(compile(asset_guard,"<known-r38-asset-guard>","exec"),ag)
        assets=[]
        for kind,classification_file in (("focused","focused-r38-guard-receipt.json"),("installed","installed-r38-corrected-classification.json")):
            a=ag["classify_raw"](z.read("evidence/"+kind+"-r38-default-material.log").decode(),int(z.read("evidence/"+kind+"-r38-default-material.exit")))
            # Classifier rows are tuples in memory and JSON arrays in archived receipts.
            a=json.loads(json.dumps(a))
            assert a==json.loads(z.read("evidence/"+classification_file))["asset"] and a==json.loads(b.read("default-material-receipt.json"))
            assets.append(a)
        # Enhanced generic packed declaration smoke is two actual compile
        # modes; it is not a new run of the prior 20-case mutation diagnostic.
        type_source=inputs["typeSmoke"].encode();consumer_source=inputs["npmConsumer"].encode()
        assert len(type_source)==1633 and sha(type_source)=="ab85d598d66a8068875ad1ec3980154b1ddff40eb02c290221d93c7001fc7f55"
        assert len(consumer_source)==8788 and sha(consumer_source)=="8d54ec0e293ba5ed549eaf4274dea991c473adcdc768dc4a1a6f63f85bce0ff7"
        text=type_source.decode()
        assert all(line in text for line in ("engine.renderToCanvas(html);","gpu.renderToCanvas(html);","engine.renderToCanvas(offscreen);","gpu.renderToCanvas(offscreen);","engine.renderToCanvas({ width: 32, height: 32 });","gpu.renderToCanvas({ width: 32, height: 32 });"))
        assert text.count("@ts-expect-error")==4 and "engine.models;"in text and "gpu.materials.create({ metalness: 1 });"in text
        import ast
        tree=ast.parse(consumer_source.decode());fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=="check_packed_types")
        body=ast.unparse(fn)
        assert "npm_consumer_types.ts" in body and "'strict': True" in body and "'skipLibCheck': False" in body and "'noEmit': True" in body and "check=True" in body
        assert "'Bundler'"in body and "'NodeNext'"in body and "Packed strict declarations passed:"in body
        expected_smoke=[sha(type_source)+"  scripts/npm_consumer_types.ts","Packed strict declarations passed: Bundler","Packed strict declarations passed: NodeNext"]
        assert z.read("evidence/enhanced-consumer-smoke.log").decode().splitlines()==expected_smoke
        npm_log=z.read("evidence/npm.log").decode().splitlines()
        assert [l for l in npm_log if l.startswith("Packed strict declarations passed:")]==expected_smoke[1:]
        assert [l for l in files["dist/engine.d.ts"].decode().splitlines()if "renderToCanvas("in l]==["    renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void;"]
        # Six focused actual strict public consumer compiles: raw trace rows
        # and diagnostics independently recovered, no claim of worker runtime.
        tr=json.loads(z.read("evidence/installed-r35-offscreen-types-receipt.json"))
        cases=tr["cases"];assert len(cases)==6 and tr["compiler"]=="6.0.2"and [tr[k]for k in ("positiveCases","negativeCases","publicResolutionRows")]==[4,2,12]
        assert [(v["mode"],v["kind"],v["exit"])for v in cases]==[(m,k,2 if k=="invalid"else 0)for m in ("bundler","nodenext")for k in ("html","offscreen","invalid")]
        checked_types=[]
        for v in cases:
            mode,kind=v["mode"],v["kind"];prefix="evidence/installed-r35-offscreen-"+mode+"-"+kind
            source=z.read("evidence/installed-r35-offscreen-type-"+kind+".ts");conf=z.read(prefix+".tsconfig.json");stdout=z.read(prefix+".stdout.log");stderr=z.read(prefix+".stderr.log")
            assert source==p.read("evidence/installed-r35-offscreen-type-"+kind+".ts")
            assert [sha(source),sha(conf),sha(stdout),sha(stderr)]==[v[k]for k in ("sourceSha256","configSha256","stdoutSha256","stderrSha256")]
            cfg=json.loads(conf)["compilerOptions"];assert cfg["strict"]is True and cfg["skipLibCheck"]is False and cfg["noEmit"]is True and cfg["types"]==[] and cfg["moduleResolution"].lower()==mode and stderr==b""
            pub=[{"specifier":spec,"member":member}for spec,member in re.findall(r"Module name '(@tria-rs/web(?:/gpu)?)' was successfully resolved to '[^']*/node_modules/@tria-rs/web/([^']+)'",stdout.decode())]
            assert pub==v["resolutions"]==[{"specifier":"@tria-rs/web","member":"dist/index.d.ts"},{"specifier":"@tria-rs/web/gpu","member":"dist/gpu.d.ts"}]
            diag=[{"file":file,"line":int(line),"column":int(col),"code":int(code),"message":msg}for file,line,col,code,msg in re.findall(r"(?m)^(r35-offscreen-type-\w+\.ts)\((\d+),(\d+)\): error TS(\d+): (.*)$",stdout.decode())]
            assert diag==v["diagnostics"] and len(diag)==(2 if kind=="invalid"else 0)
            assert all(x["code"]==2345 and "HTMLCanvasElement | OffscreenCanvas"in x["message"]for x in diag)
            checked_types.append({"mode":mode,"kind":kind,"exit":v["exit"],"publicResolutionRows":pub,"diagnostics":diag})

        print(json.dumps({"schema":1,"verified":True,"scope":"Independent exact R38 integrated fresh Web archive-only SDK/installed legacy correction, retained asset no-gap, prior installed fixture and type controls audit. No new product runtime or actual browser claim.","sourceCommit":"d55de736fbfe953dd08545937e8ac6243c4eaf86","sourceTree":"93c43269c3bad391630c75f351c78b0f9f8d1b44","workflowRun":51693804300,"job":159798443814,"artifact":17813265103,"archiveBytes":len(raw),"archiveSha256":sha(raw),"archiveEntries":len(zm)+1,"manifestRows":len(zm),"npmMembers":65,"npmArchiveSha256":sha(npm),"npmArchiveBytes":len(npm),"bindingInputs":208,"bindingOutputs":11,"nativeFreshModules":{n:inventory[n]for n in ("wasm/tria_wasm_bg.wasm","wasm/tria_wasm_gpu_bg.wasm")},"freshEngineJs":inventory["dist/engine.js"],"sdk350":True,"retained70PlusNew14Installed84":counts,"priorInstalledFixtureBytesRetained":retained,"newExactAdaptations":methods,"actualLegacyOwnerSource8":True,"actualLegacyOwnerInstalled8":True,"legacyBaselineSixInterceptedRedNowSixTypedBeforeRawRejection":True,"legacyActualWitnesses":ir["witnesses"],"actualAssetNoGapSource4AndInstalled4":assets,"actualControlledGPU2SourceAndInstalled":True,"enhancedGenericTypes":{"actualModes":["Bundler","NodeNext"],"sourceSha256":sha(type_source),"consumerSourceSha256":sha(consumer_source),"logSha256":sha(z.read("evidence/enhanced-consumer-smoke.log")),"scope":"actual strict packed compile only, not a repeat of prior mutation suite"},"sixStrictPublicTypeCases":checked_types,"postInventoryExact65":True},indent=2))
if __name__=="__main__":main(*sys.argv[1:],json.load(sys.stdin))

#!/usr/bin/env python3
"""Independent final R38 actual browser CSS/worker/Offscreen/orbit archive audit.

Usage: python3 audit.py FINAL_BROWSER.zip FRESH_WEB.zip ORIGINAL_ORBIT_RUNNER ORIGINAL_ORBIT_PARSER
Supply "-" "-" and JSON {"runner":..., "parser":...} on stdin instead.
Byte-only replay of exact prior guards; no extraction or new runtime.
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

def main(final_path,fresh_path,runner_path,parser_path):
    raw=Path(final_path).read_bytes();fresh=Path(fresh_path).read_bytes()
    assert len(raw)==759186 and sha(raw)=="fc33e30498d77fe8c599eae1e89893c37b17b93c7225e7aa1ba31b765726fc7a"
    assert len(fresh)==4948876 and sha(fresh)=="9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717"
    if (runner_path,parser_path)==("-","-"):
        s=json.load(sys.stdin);original_runner=s["runner"].encode();original_parser=s["parser"].encode()
    else:original_runner=Path(runner_path).read_bytes();original_parser=Path(parser_path).read_bytes()
    assert sha(original_runner)=="bf3b67a3086715ca9e0518107ee7b8d7285ed0d3c5402486afc6039e8d9a9320"
    assert sha(original_parser)=="8d3b5b4b360fff7a1f91bf5230b186c542f2568117d3317c587e10d7d15c42d5"
    with zipfile.ZipFile(io.BytesIO(raw)) as z,zipfile.ZipFile(io.BytesIO(fresh)) as f:
        zm=read_manifest(z,586);fm=read_manifest(f,215)
        assert z.read("fresh-archive-SHA256SUMS")==f.read("SHA256SUMS")
        d=ReadOnlyTree({n:z.read(n)for n in z.namelist()})
        report=json.loads(f.read("npm/web-package-report.json"))
        assert z.read("npm-package-report.json")==f.read("npm/web-package-report.json")
        npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2426319 and sha(npm)==report["archiveSha256"]=="e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e"
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz")as t:
            ms=t.getmembers();assert len(ms)==65
            files={}
            for x in ms:
                assert x.isfile()and x.name.startswith("package/")and x.name==PurePosixPath(x.name).as_posix()and ".."not in PurePosixPath(x.name).parts
                n=x.name.removeprefix("package/");assert n not in files;files[n]=t.extractfile(x).read()
        def item(b):return {"bytes":len(b),"sha256":sha(b)}
        inventory={n:item(b)for n,b in files.items()}
        assert inventory=={r["path"]:{"bytes":r["bytes"],"sha256":r["sha256"]}for r in report["files"]}and len(inventory)==65
        assert sum(len(b) for b in files.values())==report["unpackedBytes"]
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert binding["inputs"]["sha256"]=="47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf"
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11
        for n,h in binding["outputs"].items():assert inventory[n.removeprefix("packages/tria-web/")]["sha256"]==h==sha(f.read(n.removeprefix("packages/tria-web/")))
        assert z.read("BUILD_BINDING.json")==files["wasm/BUILD_BINDING.json"] and z.read("SOURCES.sha256")==files["wasm/SOURCES.sha256"]
        src=files["src/engine.ts"];assert hashlib.sha1(b"blob "+str(len(src)).encode()+b"\0"+src).hexdigest()=="968f7950e4753c96322593e6b04e1ae0a64d300b"
        ref={"commit":"69b8a755554b7fd90c144fede2c0e7d691866d0d","tree":"3890c8cd37ad6c0988068bda9f99a21178ca29c3","buildSource":"d55de736fbfe953dd08545937e8ac6243c4eaf86",
            "freshRun":51693804300,"freshJob":159798443814,"artifactId":17813265103,"zipSha256":sha(fresh),"npmSha256":sha(npm),"bindingInputs":208,"bindingOutputs":11,
            "bindingInputSha256":binding["inputs"]["sha256"],"engineBlob":"968f7950e4753c96322593e6b04e1ae0a64d300b","engineJs":"737384f728004f7773343328be99a8cbdd5a570b3e5c2e087a45b086559b9b7a","engineDts":"8785eab223850cf98f1daf71a392e19c0c850e98d14c8b1abc2a81a07e50f2c2"}
        inp=json.loads(z.read("input-receipt.json"));join=json.loads(z.read("replay-receipt.json"))
        assert inp["boundCommit"]==join["boundCommit"]==ref["commit"] and inp["boundTree"]==join["boundTree"]==ref["tree"]
        assert inp["buildSourceCommit"]==ref["buildSource"]and inp["buildRunId"]==ref["freshRun"]and inp["buildJobId"]==ref["freshJob"]and inp["artifactId"]==ref["artifactId"]
        assert inp["artifactSha256"]==join["freshArtifactSha256"]==sha(fresh) and inp["npmArchiveSha256"]==join["npmArchiveSha256"]==sha(npm)
        assert inp["bindingSha256"]==join["bindingSha256"]==inventory["wasm/BUILD_BINDING.json"]["sha256"]
        assert sha(f.read("npm/web-package-report.json"))=="7ad3ff60fc2a33ea046de2eff1446a620a0ee55936b07541eb49a1cc7988b852"
        assert inventory["wasm/BUILD_BINDING.json"]["sha256"]=="085b32975d3772aed7dd4a85f03a1f1c788c226fc32ee7af1ffe9f58fa2257e0"
        assert inp["buildSourceTree"]=="93c43269c3bad391630c75f351c78b0f9f8d1b44" and inp["buildRunHead"]=="79d73e9170681838342026eaca3f111929c739b1" and inp["buildHelperTree"]=="f7bd95f72b77faf20d419b7a49da14e8e32a1341"
        assert join["workflowRun"]=="51697336041" and join["workflowHead"]=="440879e44ac4ee1492a516c76b75321f3ac5aced"
        assert inp["boundParentCommit"]=="ba4386130c07d47457573a2be0f2dcd422e81285" and inp["boundParentTree"]=="fb87b78676b69c8ecdc9e561e033592b71c39ce6"
        assert inp["buildEvidenceCommit"]=="36b0213e7aebff362c7c97a38abf49a4dfa4f9df" and inp["buildEvidenceTree"]=="a1fb8cdf758be5d9f0b88319555043c2de3bd4a0"
        assert inp["buildEvidenceDiffSha256"]=="d2db6a1ddd78c97995e7aaf2350ec57d36109bb118136f409368faaa1b29d688" and inp["buildToParentDiffSha256"]=="36591037ca0876d4f02ed37e0d6e5e7b6f8a49c1edfe964b3b090a02ab3bba0e"
        assert inp["originalArchiveManifestSha256"]==sha(f.read("SHA256SUMS"))=="b13a6faff4f9437fd5269fb048833e66ff9b7e7a7428d86a9cb57218cd6c8ac7"
        assert inp["npmFiles"]==65 and inp["archiveFiles"]==215 and inp["archiveManifestFiles"]==214
        assert inp["modules"]=={n.removeprefix("wasm/"):v for n,v in inventory.items()if n.startswith("wasm/tria_wasm")}
        assert inp["dist"]=={n:v["sha256"]for n,v in inventory.items()if n.startswith("dist/")}
        assert join["expectedVisibleStages"]==sum(n.endswith(".png")for n in z.namelist())==98
        assert join["expectedRawRgbaFiles"]==sum(n.endswith(".rgba")for n in z.namelist())==259
        assert len(join["receipts"])==11 and all(x["pass"]is True for x in join["receipts"].values())
        assert inp["recompiledInThisJob"]is False and join["verifiedInstalledMembersAfterAllLanes"]==65
        assert join["pass"]is True and all(v=="success"for v in join["outcomes"].values())and join["inputReceiptSha256"]==sha(z.read("input-receipt.json"))
        # Offscreen: reconstruct exact three allowed provenance/type-assertion substitutions.
        ad=json.loads(z.read("offscreen-adapter/receipt.json"));actual_ref=json.loads(z.read("offscreen-adapter/reference.json"));pins=json.loads(z.read("offscreen-adapter/member-pins.json"))
        imm=["package.json","dist/index.d.ts","dist/gpu.d.ts","dist/index.js","dist/gpu.js","dist/controls.js","wasm/tria_wasm.js","wasm/tria_wasm_gpu.js","wasm/tria_wasm_bg.wasm","wasm/tria_wasm_gpu_bg.wasm","wasm/BUILD_BINDING.json","wasm/SOURCES.sha256"]
        expected_pins={n:inventory[n]for n in imm+["src/engine.ts","dist/engine.js","dist/engine.d.ts"]}
        assert actual_ref==ref and pins==expected_pins and len(pins)==15
        canonical=lambda x:(json.dumps(x,sort_keys=True,separators=(",",":"))+"\n").encode()
        assert z.read("offscreen-adapter/reference.json")==canonical(ref)and z.read("offscreen-adapter/member-pins.json")==canonical(expected_pins)
        assert inventory["dist/engine.js"]["sha256"]==ref["engineJs"]and inventory["dist/engine.d.ts"]["sha256"]==ref["engineDts"]
        assert [l.strip()for l in files["dist/engine.d.ts"].decode().splitlines()if l.strip().startswith("renderToCanvas(")]==["renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void;"]
        orig=z.read("offscreen-adapter/r35-cpu-offscreen-package.original.cjs");adapt=z.read("offscreen-adapter/r35-cpu-offscreen-package.cjs")
        assert sha(orig)=="651f212b0738a560ae4f17eda7a8ff04fd324ed6adb413d84697c4034e8ce6d6"
        atext=orig.decode();pairs=[]
        for name,values in (("REFERENCE",ref),("IMMUTABLE",{n:inventory[n]["sha256"]for n in imm})):
            pat=rf"(?m)^const {name} = Object.freeze\(\{{\n[^}}]*\n\}}\);$"
            matches=re.findall(pat,atext);assert len(matches)==1
            pairs.append((matches[0],"const "+name+" = Object.freeze("+json.dumps(values,indent=2)+");"))
        pairs.append(('assert.equal(signatures[0], "renderToCanvas(canvas: HTMLCanvasElement): void;")','assert.equal(signatures[0], "renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void;")'))
        def once(t,a,b):
            assert t.count(a)==1 and a!=b;return t.replace(a,b,1)
        for a,b in pairs:atext=once(atext,a,b)
        assert atext.encode()==adapt
        for a,b in reversed(pairs):atext=once(atext,b,a)
        assert atext.encode()==orig
        assert ad["originalHelperSha256"]==ad["inverseHelperSha256"]==sha(orig)and ad["adaptedHelperSha256"]==sha(adapt)
        assert ad["inverseByteExact"]is True and ad["recompiledInThisJob"]is False and ad["verifiedInstalledMembers"]==65
        assert ad["referenceSha256"]==sha(z.read("offscreen-adapter/reference.json"))and ad["memberPinsSha256"]==sha(z.read("offscreen-adapter/member-pins.json"))
        assert ad["inputReceiptSha256"]==sha(z.read("input-receipt.json"))
        originals={"verify-worker-cpu-offscreen.cjs":"eba6310271ba4c35d500db23c7feb6c8e977e39e36144535f3754d685e9e1225","worker-cpu-offscreen-fixture.mjs":"e5feec5929d6e164d61cbe8229013939da4242620950e78f01bb74480531daf5"}
        assert ad["runnerFixtureUnchanged"]==originals and all(sha(z.read("offscreen-adapter/"+n))==h for n,h in originals.items())
        identity={"reference":ref,"engineBlob":ref["engineBlob"],"engineJs":ref["engineJs"],"engineDts":ref["engineDts"],"publicSignature":"renderToCanvas(canvas: HTMLCanvasElement | OffscreenCanvas): void;","files":expected_pins}
        assert ad["identity"]==identity
        prior=z.read("offscreen-worker-original-guard.py")
        assert len(prior)==23230 and sha(prior)=="99e7f94b727eeb8757fdb6b46b396db4cd998908a52887fd411d7094879e9e3f"
        g={"__name__":"independent_known_prior_offscreen_guard"};exec(compile(prior,"<known-corrected-r35-guard>","exec"),g)
        worker=g["worker_lane"](d/"offscreen-worker",int(z.read("offscreen-worker-exit.txt")),identity)
        receipt=json.loads(z.read("offscreen-worker-receipt.json"))
        assert receipt["worker"]==worker and receipt["identity"]==identity and receipt["parserSha256"]==sha(prior)
        assert receipt["classification"]=="actual_final_offscreen_worker_verified" and receipt["classificationVerified"]is receipt["targetPass"]is True and receipt["originalExit"]==0
        assert receipt["installedPackageOnly"]is True and receipt["recompiledInThisJob"]is False and receipt["boundCommit"]==ref["commit"]and receipt["boundTree"]==ref["tree"]
        assert receipt["adapterReceiptSha256"]==sha(z.read("offscreen-adapter/receipt.json"))and receipt["inputReceiptSha256"]==sha(z.read("input-receipt.json"))
        assert receipt["rawReportSha256"]==sha(z.read("offscreen-worker/report.json"))and receipt["logSha256"]==sha(z.read("offscreen-worker.log"))
        assert join["receipts"]["offscreen-worker"]["sha256"]==sha(z.read("offscreen-worker-receipt.json"))and join["receipts"]["offscreen-worker"]["pass"]is True
        # Orbit: exact original runner and parser reverse-splice plus raw trusted-event replay.
        o=json.loads(z.read("orbit/adapter-receipt.json"));ar=z.read("orbit/adapted-runner.cjs");ap=z.read("orbit/adapted-parser.py");ore=json.loads(z.read("orbit/reference.json"));opins=json.loads(z.read("orbit/expected-files.json"))
        assert o["boundCommit"]==ref["commit"]and o["boundTree"]==ref["tree"]and o["artifactSha256"]==sha(fresh)and o["npmArchiveSha256"]==sha(npm)
        assert o["bindingSha256"]==inventory["wasm/BUILD_BINDING.json"]["sha256"]
        assert o["originalRunnerSha256"]==o["restoreRunnerSha256"]==sha(original_runner)and o["originalParserSha256"]==o["restoreParserSha256"]==sha(original_parser)
        assert o["adaptedRunnerSha256"]==sha(ar)and o["adaptedParserSha256"]==sha(ap)
        assert o["referenceSha256"]==sha(z.read("orbit/reference.json"))and o["expectedFilesSha256"]==sha(z.read("orbit/expected-files.json"))
        assert o["reference"]==ore and o["expectedFiles"]==opins and opins=={k:inventory[k]for k in opins}and len(opins)==12
        assert o["countSubstitutions"]==0 and o["bindingInputs"]==208 and o["bindingOutputs"]==11 and o["verifiedMembers"]==65 and o["recompiledInThisJob"]is False
        assert ore["commit"]==ref["commit"]and ore["tree"]==ref["tree"]and ore["controlsBlob"]=="0b4cc19433382ba47baa682c47049a60c1f15dce"
        controls=files["src/controls.ts"];assert hashlib.sha1(b"blob "+str(len(controls)).encode()+b"\0"+controls).hexdigest()==ore["controlsBlob"]
        assert ore["distControlsSha256"]==inventory["dist/controls.js"]["sha256"]and ore["bindingInputs"]==binding["inputs"]["sha256"]
        assert ore["cpuWasm"]==inventory["wasm/tria_wasm_bg.wasm"]["sha256"]and ore["assetWasm"]==inventory["wasm/tria_wasm_gpu_bg.wasm"]["sha256"]
        assert ore["unchangedPackageFiles"]=={k:inventory[k]["sha256"]for k in ore["unchangedPackageFiles"]}and ore["archiveSha256"]==sha(fresh)and ore["npmSha256"]==sha(npm)
        def region(b,start,end):
            assert b.count(start)==b.count(end)==1
            first=b.index(start);return first,b.index(end,first)
        rs,re_=region(original_runner,b"const REFERENCE = ",b"\nconst hash = ");as_,ae=region(ar,b"const REFERENCE = ",b"\nconst hash = ")
        rr=ar[as_:ae].removeprefix(b"const REFERENCE = ").strip();assert rr.endswith(b";")and json.loads(rr[:-1])==ore
        assert ar[:as_]+original_runner[rs:re_]+ar[ae:]==original_runner
        ps,pe=region(original_parser,b"EXPECTED_FILES = ",b"\nPOINTS = ");aps,ape=region(ap,b"EXPECTED_FILES = ",b"\nPOINTS = ")
        assert ap[:aps]+original_parser[ps:pe]+ap[ape:]==original_parser
        ns={"__name__":"independent_known_orbit_guard"};exec(compile(ap,"<known-orbit-adapter>","exec"),ns)
        assert ns["REFERENCE"]==ore and {n:{"bytes":b,"sha256":h}for n,(b,h)in ns["EXPECTED_FILES"].items()}==opins
        r=json.loads(z.read("orbit/probe/report.json"));oreceipt=json.loads(z.read("orbit/receipt.json"))
        assert join["receipts"]["orbit"]["sha256"]==sha(z.read("orbit/receipt.json"))and join["receipts"]["orbit"]["adapterSha256"]==sha(z.read("orbit/adapter-receipt.json"))
        assert r["reference"]==ore==oreceipt["reference"]and r["files"]==opins
        assert oreceipt["classification"]=="no_gap_observed"and oreceipt["classificationVerified"]is oreceipt["targetPass"]is True
        assert z.read("orbit/probe-exit.txt").strip()==b"0"and r["status"]=="ORBIT_CAPTURE_RELEASED"and r["pass"]is True
        assert len(oreceipt["fileSha256"])==11 and set(oreceipt["fileSha256"])=={n.removeprefix("orbit/probe/")for n in z.namelist()if n.startswith("orbit/probe/")}
        assert all(sha(z.read("orbit/probe/"+n))==h for n,h in oreceipt["fileSha256"].items())
        rows=[]
        for row in r["rows"]:
            name=row["entry"]+"-"+row["name"]+".json";case=z.read("orbit/probe/"+name);assert row==json.loads(case)
            outcome=ns["validate_case"](row,r["origin"]);move=next(e for e in row["cross"]["events"]if e["type"]=="pointermove")
            rows.append({"entry":row["entry"],"name":row["name"],"outcome":outcome,"immediateCapture":row["immediate"]["captures"],"afterHeldMoveCapture":row["cross"]["after"]["captures"],"physicalHit":move["hit"],"eventTarget":move["target"],"buttons":move["buttons"],"trusted":move["trusted"],"rawEvents":len(row["rawTrace"]),"sha256":sha(case)})
        assert len(rows)==10 and sum(x["outcome"]=="released-before-up"for x in rows)==8 and sum(x["outcome"]=="healthy-rejected-replacement"for x in rows)==2

        # R36 final CSS: independently rederive exact final package pin map
        # and regenerate both lanes' temporary references with the known adapter.
        bsha=inventory["wasm/BUILD_BINDING.json"]["sha256"]
        dual_raw=z.read("r36-final-dual-reference-adapter.py")
        assert len(dual_raw)==7015 and sha(dual_raw)=="6d06c32f98d4c976fe644692ec766d4a7201b1a81ee36c7faf8b870986938ddd"
        dual={"__name__":"known_final_dual_adapter"};exec(compile(dual_raw,"<known-final-dual-adapter>","exec"),dual)
        paths={"gl2-runner":"gl2-runner.cjs","gl2-guard":"gl2-guard.py","css-runner":"css-runner.cjs","css-guard":"css-guard.py"}
        original={k:z.read("r36-reference-originals/"+v)for k,v in paths.items()}
        assert all(sha(original[k])==h for k,h in dual["ORIGINAL"].items())
        pinraw=z.read("r36-reference-pins.json");pair=json.loads(pinraw);c=pair["css"];g2=pair["gl2"]
        gitblob=lambda x:hashlib.sha1(b"blob "+str(len(x)).encode()+b"\0"+x).hexdigest()
        cpu=inventory["wasm/tria_wasm_bg.wasm"]["sha256"];gpu=inventory["wasm/tria_wasm_gpu_bg.wasm"]["sha256"]
        assert c=={"sourceCommit":ref["buildSource"],"sourceTree":inp["buildSourceTree"],"engineBlob":gitblob(src),"engineSourceBytes":len(src),"engineSourceSha256":sha(src),
            "final":{"commit":ref["commit"],"tree":ref["tree"],"run":ref["freshRun"],"job":ref["freshJob"],"artifact":ref["artifactId"],"archiveBytes":len(fresh),"archiveSha256":sha(fresh),
                "npmBytes":len(npm),"npmSha256":sha(npm),"npmReportSha256":sha(f.read("npm/web-package-report.json")),"npmMembers":65,"bindingSha256":bsha,
                "bindingInputSha256":binding["inputs"]["sha256"],"bindingInputs":208,"bindingOutputs":11,"engineJsSha256":ref["engineJs"],"cpuWasmSha256":cpu,"assetWasmSha256":gpu}}
        assert g2["gpuBlob"]==gitblob(files["src/gpu.ts"])and g2["gpuSourceSha256"]==inventory["src/gpu.ts"]["sha256"]and g2["gpuSourceBytes"]==inventory["src/gpu.ts"]["bytes"]
        assert g2["typesBlob"]==gitblob(files["src/types.ts"])and g2["typesSourceSha256"]==inventory["src/types.ts"]["sha256"]and g2["typesSourceBytes"]==inventory["src/types.ts"]["bytes"]
        assert g2["gpuJsSha256"]==inventory["dist/gpu.js"]["sha256"]and g2["stampSha256"]==inventory["wasm/SOURCES.sha256"]["sha256"]and g2["unpackedBytes"]==report["unpackedBytes"]and g2["buildHelper"]==inp["buildRunHead"]
        assert inp["dualReferencePinSha256"]==sha(pinraw) and inp["dualReferenceAdapterSha256"]==sha(dual_raw)
        recreated,dr=dual["adapt"](original,pinraw,sha(pinraw))
        assert dr==json.loads(z.read("r36-reference-adapted/receipt.json")) and dr["allFourInverseExact"] is True
        for k,actual in recreated.items():
            lane,fn=dual["SPEC"][k][2:]
            assert actual==z.read("r36-reference-adapted/"+lane+"/"+fn)
        known_css=original["css-guard"];assert sha(known_css)=="d9c1baf6ec45492127a4ae9e2135a18eaf367e7c6551e044a66da1bb1e648c5c"
        cg={"__name__":"known_css_original_guard"};exec(compile(known_css,"<known-css-guard>","exec"),cg)
        fixture=z.read("r36-reference-adapted/css/r36-css-content-box-fixture.mjs")
        assert {"bytes":len(fixture),"sha256":sha(fixture)}==cg["FIXTURE"]
        css=json.loads(z.read("css-content-box/report.json"));cr=json.loads(z.read("css-content-box-receipt.json"));cf=c["final"]
        expected_identity={"reference":c,"npmMembers":65,"engineBlob":c["engineBlob"],"engineJs":cf["engineJsSha256"],"wasm":{"cpu":cpu,"asset":gpu},"binding":bsha}
        assert css["package"]==expected_identity and css["fixture"]==cg["FIXTURE"] and css["schema"]==1
        assert css["status"]=="CONTENT_BOX_QUERIES_SUPPORTED"and css["pass"]is True and css["errors"]==[]and not css.get("error")and not css.get("cleanupError")
        assert css["browser"]==cr["browser"]=="151.0.7922.34"and css["node"]==cr["node"]=="v24.22.3"
        assert int(z.read("css-content-box-exit.txt"))==cr["originalExit"]==0
        assert cr["classification"]=="no_gap_observed"and cr["classificationVerified"]is cr["targetPass"]is True
        assert [t["entry"]for t in css["cases"]]==list(cg["ENTRIES"])
        cssfiles={"report.json"}|{e+"-case.json"for e in cg["ENTRIES"]}|{e+"-"+k+".rgba"for e in cg["ENTRIES"]for k in cg["RAW"]}
        assert len(cssfiles)==17 and {n.removeprefix("css-content-box/")for n in z.namelist()if n.startswith("css-content-box/")}==cssfiles
        assert cr["fileSha256"]=={n:sha(z.read("css-content-box/"+n))for n in sorted(cssfiles)}
        cssguards=[];csscases=[]
        for e,row in zip(cg["ENTRIES"],css["cases"]):
            assert row==json.loads(z.read("css-content-box/"+e+"-case.json"))
            images={k:z.read("css-content-box/"+e+"-"+k+".rgba")for k in cg["RAW"]}
            result=cg["validate_case"](row,images,e,css["origin"]);cssguards.append(result)
            assert result["classification"]=="no_gap_observed" and result["nonblank"]==232
            assert all(len(v)==49152 and sha(v)=="41e120de5ccccbf16038fef62e15ca8b9699767e5dc1abe06b7bbbb7b68a18db"for v in images.values())
            assert all(x["good"]is True and x["old"]is False for x in result["rows"])
            csscases.append({"entry":e,"guard":result,"centerRay":row["queries"]["padded"]["centerRay"],"centerPick":row["queries"]["padded"]["centerPick"],"rightPick":row["queries"]["padded"]["rightPick"],"zeroContent":row["queries"]["zeroContent"],"frames":[row["before"]["frame"],row["afterQueries"]["frame"],row["afterRender"]["frame"]]})
        assert cssguards==cr["guards"]and cr["actualEntries"]==2 and cr["rawRgbaFiles"]==14 and cr["actualRequests"]==len(css["requests"])==23
        functional=lambda q:[r for r in q if r["url"]!="/favicon.ico"]
        assert functional(css["requests"])==functional([r for x in css["cases"]for r in x["requests"]])
        assert json.loads(z.read("css-content-box.log").decode().splitlines()[-1])=={"status":"CONTENT_BOX_QUERIES_SUPPORTED","pass":True,"cases":2}
        assert join["receipts"]["css-content-box"]["sha256"]==sha(z.read("css-content-box-receipt.json"))and join["receipts"]["css-content-box"]["pass"]is True and join["dualReferenceInverseVerified"]is True

        # R33 worker URL adoption: direct raw pixel, scene, URI/request and
        # boundary timeline rechecks on this same exact final whole package.
        wr=json.loads(z.read("worker/receipt.json"));wp=json.loads(z.read("worker/probe/report.json"));wb=json.loads(z.read("worker/boundary-receipt.json"))
        assert wr["boundCommit"]==ref["commit"]and wr["boundTree"]==ref["tree"]and wr["artifactSha256"]==sha(fresh)and wr["npmArchiveSha256"]==sha(npm)and wr["bindingSha256"]==bsha
        assert wr["classification"]=="OBSERVED_RELATIVE_WORKER_FIXED_ON_FINAL_PACKAGE"and wr["classificationVerified"]is wr["targetPass"]is True and wr["probeExit"]==0 and int(z.read("worker/probe-exit.txt"))==0
        assert wr["installedPackageOnly"]is True and wr["recompiledInThisJob"]is False and wr["rawStatus"]==wp["status"]=="RELATIVE_WORKER_GREEN"and wp["pass"]is True
        assert wr["rawReportSha256"]==sha(z.read("worker/probe/report.json"))and wr["boundaryReceiptSha256"]==sha(z.read("worker/boundary-receipt.json"))and wr["inputReceiptSha256"]==sha(z.read("input-receipt.json"))
        assert wr["browser"]==wp["browser"]=="151.0.7922.34"and wp["pageErrors"]==wp["workerErrors"]==[] and wp["reached"]=="verify-worker-cleanup"
        assert wp["worker"]["workerScope"]is True and wp["worker"]["windowType"]==wp["worker"]["documentType"]=="undefined" and wp["worker"]["href"]==wp["origin"]+"/worker/nested/engine-worker.mjs"
        assert wp["window"]["workerScope"]is False and wp["window"]["baseURI"]==wp["origin"]+"/page-base/" and wp["window"]["documentType"]=="object"
        assert len(wr["verifiedRawFiles"])==27 and set(wr["verifiedRawFiles"])=={n.removeprefix("worker/probe/")for n in z.namelist()if n.startswith("worker/probe/")and not n.endswith("/report.json")}
        assert all(sha(z.read("worker/probe/"+n))==h for n,h in wr["verifiedRawFiles"].items())
        old_rgba="7659e2e535150b1e922c10f0e4196b3b94a6fa14b8aed80734c53f6c7ae95738";new_rgba="5badc93b1f68aa4e5aec704b7840955677df535e3cb5fd618a7d7ad3af7dd62f"
        old_scene="85ea933f5daa9becbfdb3774922c2127e2296a528f55ed4d12734eddc5f97959";new_scene="15902760f4f046c457d794192d609e49af0748cfacfc612e3fd434f1a0c25a75"
        assert [x["name"]for x in wp["native"]]==["native-dot","native-root","native-absolute"]
        req=lambda url:{"method":"GET","url":url}
        requests=[]
        for row in wp["native"]:
            n=row["name"];source=z.read("worker/probe/"+n+"-source.json")
            assert len(source)==row["sourceBytes"]==1045 and sha(source)==row["sourceSha256"]==wp["fixture"]["sourceSha256"]=="80067e33a7eed08902dd26c2474a029957aa57429a6a7262df1c1fc0ec455188"
            assert row["ok"]is True and row["status"]==200 and row["redirected"]is True and row["responseUrl"]==wp["origin"]+"/resolved/"+n+"/model.gltf"
            expected=[req("/worker/nested/assets/entry.gltf?case="+n),req("/resolved/"+n+"/model.gltf")];assert row["requests"]==expected;requests+=expected
        assert [x["name"]for x in wp["models"]]==["absolute-object","absolute-string","window-base","worker-dot","worker-root","pre-abort"]
        modelrows=[]
        for row in wp["models"]:
            n=row["name"];good=n!="pre-abort"
            assert row["ok"]is good
            for phase in ("before","after"):
                v=row[phase];changed=good and phase=="after";p=z.read("worker/probe/"+n+"-"+phase+".rgba");s=z.read("worker/probe/"+n+"-"+phase+".scene.json")
                assert len(p)==64*64*4 and sha(p)==v["pixels"]["sha256"]==(new_rgba if changed else old_rgba)
                assert list(p[4*(32*64+32):4*(32*64+32)+4])==v["pixels"]["center"]==([0,0,255,255]if changed else[0,0,0,255])
                assert sum(p[i:i+3]!=b"\0\0\0"for i in range(0,len(p),4))==v["pixels"]["nonBlank"]==(180 if changed else 52)
                assert sha(s)==v["sceneSha256"]==(new_scene if changed else old_scene)and len(json.loads(s)["nodes"])==v["nodes"]==(3 if changed else 1)
                assert v["frameCount"]==(1 if phase=="before"else 2)and v["prior"]=="prior"
            if good:
                expected=[req(("/page-base/"if n=="window-base"else"/worker/nested/")+"assets/entry.gltf?case="+n),req("/resolved/"+n+"/model.gltf"),req("/resolved/"+n+"/mesh%20data.bin?rev=1"),req("/resolved/"+n+"/pixel.png?rev=1")]
                assert row["requests"]==expected and row["model"]=={"name":"entry.gltf","width":1,"childName":"triangle"}
                pr=row["progress"];assert pr[0]=={"phase":"source","sourceBytes":1045,"dependencyBytes":0,"resourcesCompleted":0,"resourcesTotal":0}
                assert pr[-1]=={"phase":"import","sourceBytes":1045,"dependencyBytes":166,"resourcesCompleted":2,"resourcesTotal":2}
                assert {v["uri"]for v in pr if "uri"in v}=={"./mesh%20data.bin?rev=1","pixel.png?rev=1"}
                assert all(a["dependencyBytes"]<=b["dependencyBytes"]and a["resourcesCompleted"]<=b["resourcesCompleted"]for a,b in zip(pr,pr[1:]))
            else:expected=[];assert row["rejection"]["name"]=="AbortError"and row["progress"]==row["requests"]==[]
            requests+=expected
            modelrows.append({"case":n,"ok":good,"before":row["before"],"after":row["after"],"requests":expected,"progress":row["progress"],"rejection":row.get("rejection")})
        assert requests==wp["requests"]and len(requests)==wr["actualRequestCount"]==26
        assert [wr[k]for k in ("verifiedNativeControls","verifiedSDKAbsoluteWindowControls","verifiedRelativeTargets","verifiedPreAbortControl","verifiedRgbaFiles","verifiedSceneFiles","verifiedNativeSourceFiles")]==[3,3,2,1,12,12,3]
        assert wb["pass"]is wb["node"]["pass"]is wb["opaqueWorker"]["pass"]is True and wb["opaqueWorker"]["workerErrors"]==wb["opaqueWorker"]["pageErrors"]==[]
        assert wb["opaqueWorker"]["scope"]["href"].startswith("blob:")and wb["opaqueWorker"]["scope"]["workerScope"]is True and wb["opaqueWorker"]["scope"]["documentType"]=="undefined"
        node_names=["node-no-base","node-polyfill-dot","node-polyfill-root","absolute-object","absolute-string"]
        opaque_names=["native-dot","native-root","native-absolute","sdk-dot","sdk-root","sdk-absolute-object","sdk-absolute-string"]
        brequests=[]
        for label,names in (("node",node_names),("opaqueWorker",opaque_names)):
            cases=wb[label]["cases"];assert [v["name"]for v in cases]==names
            for row in cases:
                n=row["name"];is_absolute=n in ("absolute-object","absolute-string","native-absolute","sdk-absolute-object","sdk-absolute-string")
                want=[req(("/node/"if label=="node"else"/opaque/")+n+".gltf")]if is_absolute else []
                assert row["requests"]==want;brequests+=want
                if n=="native-absolute":assert row["status"]==404
                elif is_absolute:assert row["error"]["name"]=="Error"and "404 Not Found"in row["error"]["message"]
                else:assert row["error"]["name"]=="TypeError"
                if "before"in row:
                    before=row["before"];after=row["after"];assert before["pixels"]==after["pixels"]==old_rgba and before["scene"]==after["scene"]==old_scene and before["nodes"]==after["nodes"]==1 and after["frame"]==before["frame"]+1 and row["progress"]==[]
        assert brequests==wb["requests"]and len(brequests)==wr["actualBoundaryRequestCount"]==5 and wr["verifiedBoundaryCases"]==12
        assert join["receipts"]["worker"]["sha256"]==sha(z.read("worker/receipt.json"))and join["receipts"]["worker"]["pass"]is True
        css_evidence={"classification":cr["classification"],"targetPass":True,"originalExit":0,"actualEntries":2,"rawRgba":14,"baselineExactSha256":"41e120de5ccccbf16038fef62e15ca8b9699767e5dc1abe06b7bbbb7b68a18db","requests":23,"browser":cr["browser"],"node":cr["node"],"guardSha256":sha(known_css),"dualAdapterSha256":sha(dual_raw),"dualInverseExact":True,"pinSha256":sha(pinraw),"receiptSha256":sha(z.read("css-content-box-receipt.json")),"cases":csscases}
        model_evidence={"classification":wr["classification"],"targetPass":True,"actualHttpCaseCount":9,"actualBoundaryCases":12,"actualRequests":26,"boundaryRequests":5,"rgba":12,"sceneFiles":12,"nativeSources":3,"receiptSha256":sha(z.read("worker/receipt.json")),"boundaryReceiptSha256":sha(z.read("worker/boundary-receipt.json")),"cases":modelrows}

        out={"schema":1,"verified":True,"scope":"Independent archive-only final R38 CSS content-box, model worker, Offscreen and orbit actual raw replay; provenance inverse exact; no compiler, browser or new product runtime.",
          "boundCommit":ref["commit"],"boundTree":ref["tree"],"workflowRun":51697336041,"job":159810116855,"artifact":17812988779,"zipBytes":len(raw),"zipSha256":sha(raw),"zipFiles":len(zm)+1,"manifestRows":len(zm),
          "freshZipSha256":sha(fresh),"freshZipFiles":len(fm)+1,"npmSha256":sha(npm),"npmMembers":len(inventory),"bindingInputs":208,"bindingOutputs":11,
          "offscreen":{"classification":receipt["classification"],"targetPass":True,"originalExit":0,"originalGuardSha256":sha(prior),"originalHelperSha256":sha(orig),"adaptedHelperSha256":sha(adapt),"inverseRestoreExact":True,"runnerFixtureUnchanged":originals,
            "adapterReceiptSha256":sha(z.read("offscreen-adapter/receipt.json")),"inputReceiptSha256":sha(z.read("input-receipt.json")),"rawReportSha256":receipt["rawReportSha256"],"workerReceiptSha256":sha(z.read("offscreen-worker-receipt.json")),"workerLogSha256":receipt["logSha256"],"actual":worker},
          "orbit":{"classification":oreceipt["classification"],"targetPass":True,"originalExit":0,"originalRunnerSha256":sha(original_runner),"originalParserSha256":sha(original_parser),"adaptedRunnerSha256":sha(ar),"adaptedParserSha256":sha(ap),"inverseRestoreExact":True,"countSubstitutions":0,
            "adapterReceiptSha256":sha(z.read("orbit/adapter-receipt.json")),"rawReportSha256":sha(z.read("orbit/probe/report.json")),"receiptSha256":sha(z.read("orbit/receipt.json")),"logSha256":sha(z.read("orbit/probe.log")),"browser":oreceipt["browser"],"node":oreceipt["node"],"actualServerRequests":oreceipt["actualServerRequests"],"heldTargetsReleased":8,"healthyControls":2,"rawFiles":11,"cases":rows},
          "cssContentBox":css_evidence,"relativeWorker":model_evidence,"joinReceiptSha256":sha(z.read("replay-receipt.json")),"actualInstalledMembersAfterAllLanes":65}
        print(json.dumps(out,indent=2))
if __name__=="__main__":main(*sys.argv[1:])

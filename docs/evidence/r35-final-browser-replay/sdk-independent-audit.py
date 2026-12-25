#!/usr/bin/env python3
"""Independent final R35 actual browser Offscreen and orbit archive audit.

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
    assert len(raw)==498286 and sha(raw)=="26b520326a978d23f2e16bd3faac74e0585029780213608a8c580e5e68097d00"
    assert len(fresh)==4872600 and sha(fresh)=="a0e8db3228bf7ef3ea221a9efa83b741f6a99234112d98d12534adfc336853db"
    if (runner_path,parser_path)==("-","-"):
        s=json.load(sys.stdin);original_runner=s["runner"].encode();original_parser=s["parser"].encode()
    else:original_runner=Path(runner_path).read_bytes();original_parser=Path(parser_path).read_bytes()
    assert sha(original_runner)=="bf3b67a3086715ca9e0518107ee7b8d7285ed0d3c5402486afc6039e8d9a9320"
    assert sha(original_parser)=="8d3b5b4b360fff7a1f91bf5230b186c542f2568117d3317c587e10d7d15c42d5"
    with zipfile.ZipFile(io.BytesIO(raw)) as z,zipfile.ZipFile(io.BytesIO(fresh)) as f:
        zm=read_manifest(z,418);fm=read_manifest(f,153)
        assert z.read("fresh-archive-SHA256SUMS")==f.read("SHA256SUMS")
        d=ReadOnlyTree({n:z.read(n)for n in z.namelist()})
        report=json.loads(f.read("npm/web-package-report.json"))
        assert z.read("npm-package-report.json")==f.read("npm/web-package-report.json")
        npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2417726 and sha(npm)==report["archiveSha256"]=="3ea3fd123000b83b670d0c7d937e215ef593d95be9a2deb8e1a13b8d0543747a"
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
        assert binding["inputs"]["sha256"]=="7e0fa5a5094841c0eef5a87693b0516e927624ebdd26e1509030347c682c1790"
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11
        for n,h in binding["outputs"].items():assert inventory[n.removeprefix("packages/tria-web/")]["sha256"]==h==sha(f.read(n.removeprefix("packages/tria-web/")))
        assert z.read("BUILD_BINDING.json")==files["wasm/BUILD_BINDING.json"] and z.read("SOURCES.sha256")==files["wasm/SOURCES.sha256"]
        src=files["src/engine.ts"];assert hashlib.sha1(b"blob "+str(len(src)).encode()+b"\0"+src).hexdigest()=="3e3dce26cdabf2c98616b99c2d5f209b436b22d1"
        ref={"commit":"8ddb7fa709a0bbf0122143e6a5ab8f1b3995a54b","tree":"63c88f31b2bdd3512353b1bf6251c839c90cd92e","buildSource":"a33a6c9db66edbfacb0b170a12b2d2a06b3ab32a",
            "freshRun":51667174298,"freshJob":159710371133,"artifactId":17801893627,"zipSha256":sha(fresh),"npmSha256":sha(npm),"bindingInputs":208,"bindingOutputs":11,
            "bindingInputSha256":binding["inputs"]["sha256"],"engineBlob":"3e3dce26cdabf2c98616b99c2d5f209b436b22d1","engineJs":"91d8bcb1235b12a0b6a63601d2d76ec8f2c5d97db49e53eeb4aaa87b1cfd2ed6","engineDts":"4760c1816760db109be7280471f05c3adc4ad8216456599562ee421ef09fb148"}
        inp=json.loads(z.read("input-receipt.json"));join=json.loads(z.read("replay-receipt.json"))
        assert inp["boundCommit"]==join["boundCommit"]==ref["commit"] and inp["boundTree"]==join["boundTree"]==ref["tree"]
        assert inp["buildSourceCommit"]==ref["buildSource"]and inp["buildRunId"]==ref["freshRun"]and inp["buildJobId"]==ref["freshJob"]and inp["artifactId"]==ref["artifactId"]
        assert inp["artifactSha256"]==join["freshArtifactSha256"]==sha(fresh) and inp["npmArchiveSha256"]==join["npmArchiveSha256"]==sha(npm)
        assert inp["bindingSha256"]==join["bindingSha256"]==inventory["wasm/BUILD_BINDING.json"]["sha256"]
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
        assert ore["commit"]==ref["commit"]and ore["tree"]==ref["tree"]and ore["controlsBlob"]=="17f42897f8044c6ce11e2307c65d4d5ae2d75eae"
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
        out={"schema":1,"verified":True,"scope":"Independent archive-only final R35 Offscreen worker and orbit actual raw replay; provenance inverse exact; no compiler, browser or new product runtime.",
          "boundCommit":ref["commit"],"boundTree":ref["tree"],"workflowRun":51670429091,"job":159721200824,"artifact":17802701613,"zipBytes":len(raw),"zipSha256":sha(raw),"zipFiles":len(zm)+1,"manifestRows":len(zm),
          "freshZipSha256":sha(fresh),"freshZipFiles":len(fm)+1,"npmSha256":sha(npm),"npmMembers":len(inventory),"bindingInputs":208,"bindingOutputs":11,
          "offscreen":{"classification":receipt["classification"],"targetPass":True,"originalExit":0,"originalGuardSha256":sha(prior),"originalHelperSha256":sha(orig),"adaptedHelperSha256":sha(adapt),"inverseRestoreExact":True,"runnerFixtureUnchanged":originals,
            "adapterReceiptSha256":sha(z.read("offscreen-adapter/receipt.json")),"inputReceiptSha256":sha(z.read("input-receipt.json")),"rawReportSha256":receipt["rawReportSha256"],"workerReceiptSha256":sha(z.read("offscreen-worker-receipt.json")),"workerLogSha256":receipt["logSha256"],"actual":worker},
          "orbit":{"classification":oreceipt["classification"],"targetPass":True,"originalExit":0,"originalRunnerSha256":sha(original_runner),"originalParserSha256":sha(original_parser),"adaptedRunnerSha256":sha(ar),"adaptedParserSha256":sha(ap),"inverseRestoreExact":True,"countSubstitutions":0,
            "adapterReceiptSha256":sha(z.read("orbit/adapter-receipt.json")),"rawReportSha256":sha(z.read("orbit/probe/report.json")),"receiptSha256":sha(z.read("orbit/receipt.json")),"logSha256":sha(z.read("orbit/probe.log")),"browser":oreceipt["browser"],"node":oreceipt["node"],"actualServerRequests":oreceipt["actualServerRequests"],"heldTargetsReleased":8,"healthyControls":2,"rawFiles":11,"cases":rows},
          "joinReceiptSha256":sha(z.read("replay-receipt.json")),"actualInstalledMembersAfterAllLanes":65}
        print(json.dumps(out,indent=2))
if __name__=="__main__":main(*sys.argv[1:])

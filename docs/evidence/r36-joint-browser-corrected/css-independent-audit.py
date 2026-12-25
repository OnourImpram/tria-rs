#!/usr/bin/env python3
"""Independent byte-only R36 actual corrected CSS content-box audit.
Usage: python3 audit.py R36_CORRECTED.zip R35_FRESH_WEB.zip R36_BASELINE.zip
Reads exact known archive and parser bytes only; no new product/browser execution.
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


ENGINE_PIN={"path":"src/engine.ts","blob":"4e6685a3c27908c31343e6fb436e7858ce62012e","bytes":67859,"sha256":"c04498877b3c3a1a9ce61c0c40dc4b4ab89d6ba270e757fc9597ea22f1bd08c5"}
SOURCE="9b11bea39b2264d47f4dad8816fd25cdb64fb87d"
TREE="4c92a8d9ecc34e578ccfb5ef445a52c28b5ad4a9"
BASE_RGBA="41e120de5ccccbf16038fef62e15ca8b9699767e5dc1abe06b7bbbb7b68a18db"
DIST={"dist/engine.js","dist/engine.js.map","dist/engine.d.ts","dist/gpu.js","dist/gpu.js.map"}
DELTAS={"engine":{"src/engine.ts","dist/engine.js","dist/engine.js.map","dist/engine.d.ts"},"gpu":{"src/gpu.ts","dist/gpu.js","dist/gpu.js.map"}}

def item(b):return {"bytes":len(b),"sha256":sha(b)}
def known(raw,h,size,name):
    assert len(raw)==size and sha(raw)==h,name
    mod={"__name__":name}
    exec(compile(raw,"<"+name+">","exec"),mod)
    return mod

def main(diag,fresh_path,baseline_path):
    raw=Path(diag).read_bytes();fresh=Path(fresh_path).read_bytes();base=Path(baseline_path).read_bytes()
    assert len(raw)==242440 and sha(raw)=="1cbcfcdf99670e750b8a8df3de979d1a5d2e997847ef0c08c19b69cf1c77dd11"
    assert len(fresh)==4872600 and sha(fresh)=="a0e8db3228bf7ef3ea221a9efa83b741f6a99234112d98d12534adfc336853db"
    assert len(base)==93580 and sha(base)=="85717b45f544ce1596f7cab44cafd685734262568d8c901b4f0577e09871331e"
    with zipfile.ZipFile(io.BytesIO(raw))as z,zipfile.ZipFile(io.BytesIO(fresh))as f,zipfile.ZipFile(io.BytesIO(base))as b:
        zm=read_manifest(z,126);fm=read_manifest(f,153);bm=read_manifest(b,95)
        assert z.read("source.txt").decode().splitlines()==["cd417d272e8fc0f26f9dadca9c331f07f6b53899","1e20a28d19d6bfb885bea70b19a7d9f47a7c5815",SOURCE,TREE,"b147f80f88aa0726df056dbc18d115a2f7241a69","8ddb7fa709a0bbf0122143e6a5ab8f1b3995a54b"]
        original_report=f.read("npm/web-package-report.json");report=json.loads(original_report)
        assert z.read("npm-web-package-report.json")==original_report and sha(original_report)=="0cb0a1b7c7fbcbcd7a35540fd773816e757f293b33a4d1b84f10e30d582f994d"
        npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2417726 and sha(npm)==report["archiveSha256"]=="3ea3fd123000b83b670d0c7d937e215ef593d95be9a2deb8e1a13b8d0543747a"
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz")as t:
            ms=t.getmembers();assert len(ms)==65
            files={}
            for x in ms:
                assert x.isfile() and x.name.startswith("package/") and x.name==PurePosixPath(x.name).as_posix() and ".."not in PurePosixPath(x.name).parts
                n=x.name.removeprefix("package/");assert n not in files;files[n]=t.extractfile(x).read()
        iv={n:item(v)for n,v in files.items()}
        assert iv=={r["path"]:{"bytes":r["bytes"],"sha256":r["sha256"]}for r in report["files"]}and len(iv)==65
        assert sum(v["bytes"]for v in iv.values())==report["unpackedBytes"]
        base_receipt=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
        assert base_receipt["packageMembers"]=={n:[v["bytes"],v["sha256"]]for n,v in iv.items()}
        assert base_receipt["exactAllBytes"]is post["exactAllBytes"]is True and base_receipt["members"]==post["members"]==65 and base_receipt["archiveSha256"]==post["archiveSha256"]==sha(npm)
        assert z.read("fresh-binding-before.log")==z.read("fresh-binding-after.log")
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="7e0fa5a5094841c0eef5a87693b0516e927624ebdd26e1509030347c682c1790"
        for n,h in binding["outputs"].items():assert iv[n.removeprefix("packages/tria-web/")]["sha256"]==h==sha(f.read(n.removeprefix("packages/tria-web/")))
        # Reconstruct all emitted/derived rows from exact original npm + actual emitted file bytes.
        causal=json.loads(z.read("causal-views-receipt.json"))
        assert causal["strictOneCombinedTypeScriptEmission"]is True and causal["sourceCommit"]==SOURCE and causal["sourceTree"]==TREE
        assert causal["originalMembers"]==iv and causal["baseArchiveSha256"]==sha(npm) and causal["baseReportSha256"]==sha(original_report) and set(causal["distChangedMembers"])==DIST
        emit={n:z.read("emission/"+PurePosixPath(n).name)for n in DIST}
        assert {n for n in z.namelist()if n.startswith("emission/")}=={"emission/"+PurePosixPath(n).name for n in DIST}
        assert all(item(emit[n])!=iv[n]for n in DIST)
        assert b"function contentBoxSize(element)" in emit["dist/engine.js"] and emit["dist/engine.js"].count(b"contentBoxSize(element)")==3
        old_decl=files["dist/engine.d.ts"].decode();new_decl=emit["dist/engine.d.ts"].decode()
        assert old_decl!=new_decl and re.sub(r"/\*\*[\s\S]*?\*/","",old_decl)==re.sub(r"/\*\*[\s\S]*?\*/","",new_decl)
        assert "client dimensions minus resolved" in new_decl and "client-size rounding applies" in new_decl
        assert "Exact public engine declaration AST unchanged" in z.read("engine-declaration-doc-only-ast.log").decode()
        views={}
        assert set(causal["views"])==set(DELTAS)
        for label,delta in DELTAS.items():
            v=causal["views"][label]
            assert set(v["changedMembers"])==delta and v["baseArchiveSha256"]==sha(npm)
            pin=v["sourcePin"]
            assert pin["path"]=="src/"+label+".ts"
            if label=="engine":assert pin==ENGINE_PIN
            else:assert pin=={"path":"src/gpu.ts","blob":"5d13aaccd8306b60e07ba05398bff786a3af91fb","bytes":17214,"sha256":"bd3085b089a026536029d79a33e62f653fe462edbf94d9ecf275c6070dd0f2be"}
            expected=dict(iv)
            for n in delta:expected[n]=item(emit[n])if n in emit else {"bytes":pin["bytes"],"sha256":pin["sha256"]}
            assert len(expected)==65 and expected==v["members"] and {n for n in expected if expected[n]!=iv[n]}==delta
            rb=z.read(label+"-derived-member-report.json");r=json.loads(rb)
            assert sha(rb)==v["derivedReportSha256"] and r["archiveSha256"]==sha(npm) and r["archiveBytes"]==len(npm)
            assert r["files"]==[{**x,**expected[x["path"]]}for x in report["files"]]
            assert r["unpackedBytes"]==v["derivedUnpackedBytes"]==sum(x["bytes"]for x in expected.values())
            assert r["causalOverlay"]=={"kind":"verified-derived-member-view-not-an-npm-archive","scope":label+"-only","baseArchiveSha256":sha(npm),"baseArchiveBytes":len(npm),"baseReportSha256":sha(original_report),"sourceCommit":SOURCE,"sourceTree":TREE,"changedMembers":sorted(delta)}
            assert {k:x for k,x in r.items()if k not in ("files","unpackedBytes","causalOverlay")}=={k:x for k,x in report.items()if k not in ("files","unpackedBytes")}
            assert v["emittedJs"]==item(emit["dist/"+label+".js"])
            views[label]={"derivedReportSha256":sha(rb),"members":65,"changedMembers":sorted(delta),"emittedJs":v["emittedJs"],"sourcePin":pin}
        assert json.loads(z.read("post-causal-views-receipt.json"))=={"exactOriginal65":True,"exactBothCausal65":True,"derivedReportsUnchanged":True,"adaptedProvenanceCopiesUnchangedIfPresent":True}
        for name,count in (("focused-css-node.log",2),("focused-gpu-node.log",2),("combined-sdk.log",319)):
            lines=z.read(name).decode().splitlines()
            assert all("# "+k+" "+str(v) in lines for k,v in (("tests",count),("pass",count),("fail",0),("cancelled",0),("skipped",0),("todo",0)))
        # Independent exact original-only adapter and guard, replay against actual emission.
        parser=z.read("original-css-guard.py")
        assert parser==b.read("css-content-box-guard.py")
        g=known(parser,"d9c1baf6ec45492127a4ae9e2135a18eaf367e7c6551e044a66da1bb1e648c5c",15978,"known_css_guard")
        adapter=known(z.read("css-provenance-adapter.py"),"161b650d89fa0a13a2cfefa3f7353b7f4f64efbdc31943347be26276cb467e12",7149,"known_css_adapter")
        runner=z.read("original-css-runner.cjs")
        assert len(runner)==21467 and sha(runner)=="ddb6d169ed8c98f2a9d42af114fc385fc46f3b82974f7a36996c61a45bf07bcf"
        a,p,reference,proof=adapter["adapt"](runner,parser,SOURCE,TREE,ENGINE_PIN["blob"],ENGINE_PIN["sha256"],ENGINE_PIN["bytes"],views["engine"]["emittedJs"]["sha256"],views["engine"]["derivedReportSha256"])
        assert a==z.read("css-adapted/verify-css-content-box-queries.cjs") and p==z.read("css-adapted/css-content-box-guard.py")
        assert adapter["canonical"](reference)==z.read("css-adapted/reference.json") and adapter["canonical"](proof)==z.read("css-adapted/receipt.json") and proof["inverseByteExact"]is True
        assert sha(z.read("css-adapted/r36-css-content-box-fixture.mjs"))==g["FIXTURE"]["sha256"] and len(z.read("css-adapted/r36-css-content-box-fixture.mjs"))==g["FIXTURE"]["bytes"]
        p=reference["final"];pins={"reference":reference,"npmMembers":65,"engineBlob":reference["engineBlob"],"engineJs":p["engineJsSha256"],"wasm":{"cpu":p["cpuWasmSha256"],"asset":p["assetWasmSha256"]},"binding":p["bindingSha256"]}
        assert p["cpuWasmSha256"]==iv["wasm/tria_wasm_bg.wasm"]["sha256"] and p["assetWasmSha256"]==iv["wasm/tria_wasm_gpu_bg.wasm"]["sha256"] and p["bindingSha256"]==iv["wasm/BUILD_BINDING.json"]["sha256"]
        css=json.loads(z.read("css-content-box/report.json"));receipt=json.loads(z.read("css-content-box-receipt.json"));joint=json.loads(z.read("joint-classification.json"))
        assert css["package"]==pins and css["fixture"]==g["FIXTURE"]
        assert css["status"]=="CONTENT_BOX_QUERIES_SUPPORTED"and css["pass"]is True and css["errors"]==[]and not css.get("error")and not css.get("cleanupError")
        assert css["browser"]==receipt["browser"]=="151.0.7922.34"and css["node"]==receipt["node"]=="v24.24.0"
        assert int(z.read("css-content-box-exit.txt"))==receipt["originalExit"]==0 and int(z.read("css-guard-exit.txt"))==0
        assert receipt["classification"]=="no_gap_observed"and receipt["classificationVerified"]is True and receipt["targetPass"]is True
        assert [r["entry"]for r in css["cases"]]==list(g["ENTRIES"])
        expected_raw={"report.json"}|{e+"-case.json"for e in g["ENTRIES"]}|{e+"-"+k+".rgba"for e in g["ENTRIES"]for k in g["RAW"]}
        assert len(expected_raw)==17 and {n.removeprefix("css-content-box/")for n in z.namelist()if n.startswith("css-content-box/")}==expected_raw
        assert receipt["fileSha256"]=={n:sha(z.read("css-content-box/"+n))for n in sorted(expected_raw)}
        guards=[];cases=[]
        for e,row in zip(g["ENTRIES"],css["cases"]):
            assert row==json.loads(z.read("css-content-box/"+e+"-case.json"))
            images={k:z.read("css-content-box/"+e+"-"+k+".rgba")for k in g["RAW"]}
            guard=g["validate_case"](row,images,e,css["origin"]);guards.append(guard)
            assert guard["classification"]=="no_gap_observed" and guard["nonblank"]==232
            assert all(sha(v)==BASE_RGBA and v==b.read("css-content-box/"+e+"-"+k+".rgba")for k,v in images.items())
            assert all(x["old"]is False and x["good"]is True for x in guard["rows"])
            cases.append({"entry":e,"layout":row["layouts"],"direct":row["direct"],"queries":row["queries"],"frameBefore":row["before"]["frame"],"frameAfterQueries":row["afterQueries"]["frame"],"frameAfterExplicitRender":row["afterRender"]["frame"],"guard":guard})
        assert guards==receipt["guards"] and receipt["actualEntries"]==2 and receipt["rawRgbaFiles"]==14 and receipt["actualRequests"]==len(css["requests"])==23
        functional=lambda rows:[x for x in rows if x["url"]!="/favicon.ico"]
        assert functional(css["requests"])==functional([r for c in css["cases"]for r in c["requests"]])
        assert json.loads(z.read("css-content-box.log").decode().splitlines()[-1])=={"status":"CONTENT_BOX_QUERIES_SUPPORTED","pass":True,"cases":2}
        assert joint["cssContentBox"]=={"classification":"no_gap_observed","targetPass":True,"actualExit":0,"entries":2,"fullRgbaRawExact":14}
        result={"schema":1,"verified":True,"classification":"no_gap_observed","targetPass":True,"originalExit":0,"scope":"Independent corrected scoped causal overlay archive-only replay; no new npm archive/native build or product/browser execution","sourceCommit":SOURCE,"sourceTree":TREE,"run":51673988910,"job":159732984880,"artifact":17804885078,"archiveBytes":len(raw),"archiveSha256":sha(raw),"archiveEntries":len(zm)+1,"manifestDigests":len(zm),"freshArchiveEntries":len(fm)+1,"originalBaselineEntries":len(bm)+1,"npmMembers":65,"npmArchiveSha256":sha(npm),"bindingInputs":208,"bindingOutputs":11,"distChangedMembers":sorted(DIST),"views":views,"inverseByteExact":True,"adapterSha256":sha(z.read("css-provenance-adapter.py")),"sdkTests":319,"focusedCss":2,"focusedGpu":2,"actualEntries":2,"rawRgbaFiles":14,"fullRgbaExactBaselineSha256":BASE_RGBA,"actualServerRequests":23,"browser":css["browser"],"node":css["node"],"guardSha256":sha(parser),"adaptedGuardSha256":proof["adaptedGuardSha256"],"receiptSha256":sha(z.read("css-content-box-receipt.json")),"jointSha256":sha(z.read("joint-classification.json")),"caseResults":cases}
        print(json.dumps(result,indent=2))
if __name__=="__main__":main(*sys.argv[1:])

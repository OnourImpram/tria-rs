#!/usr/bin/env python3
"""Archive-only R39 fresh integrated SDK independent verifier.
Usage: audit.py R39_FRESH.zip R38_FRESH.zip R39_BASELINE.zip < pins-and-exact-sources.json
Inputs include independent provider artifact metadata and exact repository guard/test source.
No product execution, compiler, browser, npm installation, or network.
"""
import hashlib, io, json, re, stat, sys, tarfile, zipfile
from pathlib import Path,PurePosixPath

def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(f"blob {len(b)}\0".encode()+b).hexdigest()
def manifest(z,count):
    names=z.namelist()
    assert len(names)==len(set(names))==len(set(n.casefold()for n in names))==count and z.testzip() is None
    for n in names:
        e=z.getinfo(n)
        assert n==PurePosixPath(n).as_posix() and not PurePosixPath(n).is_absolute() and ".."not in PurePosixPath(n).parts and "\\"not in n
        assert not e.is_dir() and stat.S_IFMT(e.external_attr>>16)in(0,stat.S_IFREG)
    rows=[(n.removeprefix("./"),h)for h,n in (l.split("  ",1)for l in z.read("SHA256SUMS").decode().splitlines())]
    m=dict(rows)
    assert len(rows)==len(m)==count-1 and set(m)==set(names)-{"SHA256SUMS"}
    assert all(re.fullmatch(r"[0-9a-f]{64}",h)and sha(z.read(n))==h for n,h in rows)
    return m
def tarfiles(b):
    with tarfile.open(fileobj=io.BytesIO(b),mode="r:gz")as t:
        fs={}
        for x in t.getmembers():
            n=x.name
            assert x.isfile()and n.startswith("package/") and n==PurePosixPath(n).as_posix()and ".."not in PurePosixPath(n).parts and "\\"not in n
            name=n.removeprefix("package/");assert name not in fs;fs[name]=t.extractfile(x).read()
        assert len(fs)==len(set(n.casefold()for n in fs))==65
        return fs
def tap(raw,n):
    for k,v in (("tests",n),("pass",n),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
        assert re.findall(r"(?m)^# "+k+r" (\d+)\s*$",raw.decode())==[str(v)],(k,n)
def witness(log,prefix):
    return [json.loads(l.removeprefix(prefix))for l in log.decode().splitlines()if l.startswith(prefix)]

def main(fresh_path,prior_path,baseline_path,inputs):
    pmeta=inputs["provider"]
    raw=Path(fresh_path).read_bytes();prior=Path(prior_path).read_bytes();oldjoint=Path(baseline_path).read_bytes()
    assert len(raw)==pmeta["bytes"]and sha(raw)==pmeta["sha256"]
    assert len(prior)==4948876 and sha(prior)=="9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717"
    assert len(oldjoint)==125349 and sha(oldjoint)=="fd12434c660ee871dba740045965775385dcf3ab425a43268978480aa300de5c"
    with zipfile.ZipFile(io.BytesIO(raw))as z,zipfile.ZipFile(io.BytesIO(prior))as p,zipfile.ZipFile(io.BytesIO(oldjoint))as b:
        zm=manifest(z,pmeta["archiveEntries"]);pm=manifest(p,215);bm=manifest(b,113)
        assert z.read("source-commit.txt").decode().strip()==pmeta["sourceCommit"]
        assert z.read("evidence/source.txt").decode().splitlines()[:4]==[pmeta["helperCommit"],pmeta["helperTree"],pmeta["sourceCommit"],pmeta["sourceTree"]]
        npm=z.read("npm/tria-rs-web-1.0.0.tgz");report_bytes=z.read("npm/web-package-report.json");report=json.loads(report_bytes)
        assert len(npm)==report["archiveBytes"]and sha(npm)==report["archiveSha256"]and report["toolchain"]["typescript"]=="Version 6.0.2"
        if "npmSha256"in pmeta:assert sha(npm)==pmeta["npmSha256"]
        if "npmReportSha256"in pmeta:assert sha(report_bytes)==pmeta["npmReportSha256"]
        files=tarfiles(npm);old=tarfiles(p.read("npm/tria-rs-web-1.0.0.tgz"))
        inventory={n:[len(v),sha(v)]for n,v in files.items()}
        assert set(files)==set(old) and inventory=={x["path"]:[x["bytes"],x["sha256"]]for x in report["files"]}and sum(len(v)for v in files.values())==report["unpackedBytes"]
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert binding["mode"]=="fresh_build"and len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11
        assert binding["inputs"]["sha256"]==pmeta["webInputSha256"]==sha(json.dumps(binding["inputs"]["files"],sort_keys=True,separators=(",",":")).encode())
        if "bindingSha256"in pmeta:assert sha(files["wasm/BUILD_BINDING.json"])==pmeta["bindingSha256"]
        for n,h in binding["outputs"].items():
            name=n.removeprefix("packages/tria-web/");assert inventory[name][1]==h==sha(z.read(name))
        assert files["wasm/BUILD_BINDING.json"]==z.read("wasm/BUILD_BINDING.json")
        assert files["wasm/SOURCES.sha256"]==z.read("wasm/SOURCES.sha256")
        stamp={n.removeprefix("./"):h for h,n in (l.split("  ",1)for l in files["wasm/SOURCES.sha256"].decode().splitlines())}
        assert stamp=={**binding["inputs"]["files"],**binding["outputs"]}and len(stamp)==219
        dist={k for k in files if k.startswith("dist/")}
        assert len(dist)==30
        delta=sorted(k for k in dist if files[k]!=old[k])
        assert delta==["dist/asset-transport.js","dist/asset-transport.js.map","dist/types.d.ts"]
        changed_members=sorted(k for k in files if files[k]!=old[k])
        assert changed_members==["README.md",*delta,"src/asset-transport.ts","src/types.ts","wasm/BUILD_BINDING.json","wasm/SOURCES.sha256","wasm/tria_wasm_bg.wasm","wasm/tria_wasm_gpu.d.ts","wasm/tria_wasm_gpu.js","wasm/tria_wasm_gpu_bg.wasm","wasm/tria_wasm_gpu_bg.wasm.d.ts"]
        assert inventory["wasm/tria_wasm_bg.wasm"]==[1538838,"53558547f5fa7703bd9942abb3492cd430c6f990449b13bf9817e9187556185c"]
        assert inventory["wasm/tria_wasm_gpu_bg.wasm"]==[4697673,"b8ddec1339a747f54088311d371a25c4be2164aa0336ed753f850efa398fa5ee"]
        assert inventory["dist/asset-transport.js.map"]==[14271,"582fcd1acf7304f29a41758f7df43944ddd031094189746e309bbe1742437a43"]
        assert inventory["dist/asset-transport.js"]==[17042,"81148d9f68b58537eddd5ea48dab4292afc1def0231e630278efe097c5507c45"]
        assert inventory["dist/types.d.ts"]==[30356,"6129f2d1dca6997d1f69e1c758b46f18e7af7611a225e26729f05bc878fd8ad1"]
        assert len(files["src/asset-transport.ts"])==16040 and git(files["src/asset-transport.ts"])=="3b9e6b90068c0d32a772a7d161d5536894fa698e"
        assert len(files["src/types.ts"])==29543 and git(files["src/types.ts"])=="bccc6bd6b011e13f48655e0a6fc29bfa6512ea6c"
        assert len(files["README.md"])==41887 and git(files["README.md"])=="9ea1a9e0d4a025f97fa870d04d3a535b14c74ced"
        # Explicit reversible content predictions from prior actual output.
        for row in inputs["emissionPredictions"]:
            name=row["path"];a=row["old"].encode();c=row["new"].encode()
            assert old[name].count(a)==1 and c not in old[name]
            assert old[name].replace(a,c)==files[name] and files[name].replace(c,a)==old[name]
        assert all(files[n]==old[n]for n in files if n.startswith("src/")and n not in ("src/asset-transport.ts","src/types.ts"))
        ti=json.loads(z.read("evidence/installed-transport-inventory.json"))
        assert ti["regularMembersVerified"]==65 and ti["allBytesMatchAuditedPackage"]is True and ti["archiveSha256"]==sha(npm)and ti["wasmSha256"]==inventory["wasm/tria_wasm_gpu_bg.wasm"][1]
        assert json.loads(z.read("evidence/installed-r38-post-inventory.json"))=={"installedMembers":65,"sameAllBytesAfterAll84NodeCasesAndSixTypeCompilerCases":True,"archiveSha256":sha(npm)}
        post=json.loads(z.read("evidence/installed-r39-post-inventory.json"))
        assert post=={"installedMembers":65,"sameAllBytesAfterAll88NodeCasesAndSixTypeCompilerCases":True,"newR39NodeCases":4,"sourceAndInstalledR39WitnessesExact":True,"archiveSha256":sha(npm)}
        oldfixtures=sorted(n for n in p.namelist()if n.startswith("evidence/installed-")and(n.endswith(".test.mjs")or n.endswith("-shared.mjs")))
        assert len(oldfixtures)==17 and all(z.read(n)==p.read(n)for n in oldfixtures)
        adaptations=sorted(n for n in p.namelist()if n.startswith("evidence/installed-")and n.endswith("-adaptation.json"))
        for n in adaptations:
            a=json.loads(z.read(n));q=json.loads(p.read(n))
            assert a["archiveSha256"]==sha(npm)
            assert {k:v for k,v in a.items()if k not in ("archiveSha256","archiveBytes")}=={k:v for k,v in q.items()if k not in ("archiveSha256","archiveBytes")}
        adapted=z.read("evidence/installed-r39-custom-resolver-buffer-ownership.test.mjs")
        original=inputs["test"].encode();guard=inputs["guard"].encode()
        assert len(original)==11013 and sha(original)=="fb80146ea4513332d4b4163c0a46217ba6f6a1964b2c775ccf25d8ec30e1e39f"
        assert len(guard)==14068 and sha(guard)=="d6949987e464a1a673d180946d33329c6dbfa2186894a4ed397393f95cca009a"
        assert original==b.read("r39-custom-resolver-buffer-ownership.test.original.mjs") and adapted==b.read("r39-custom-resolver-buffer-ownership.test.installed.mjs")
        assert len(adapted)==11040 and sha(adapted)=="c42db62edb615731baec157d988ee8b6c557ee72864ade04282d6e277984c063"
        pin=json.loads(z.read("evidence/installed-r39-adaptation.json"))
        assert pin["archiveSha256"]==sha(npm)and pin["installedMembers"]==65 and pin["test"]["changedLines"]==[8,9,13]
        a=original;r=adapted
        pairs=[
            (b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
            (b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
            (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
        ]
        assert pin["test"]["pairs"]==[[x.decode(),y.decode()]for x,y in pairs] and pin["test"]["inverseExact"]is True
        for x,y in pairs:assert a.count(x)==1 and y not in a;a=a.replace(x,y)
        for x,y in reversed(pairs):assert r.count(y)==1 and x not in r;r=r.replace(y,x)
        assert a==adapted and r==original
        assert [i+1 for i,(x,y)in enumerate(zip(original.splitlines(),adapted.splitlines()))if x!=y]==[8,9,13]
        counts={"transport":14,"r32-disposed":2,"r32-glb":7,"r32-glb-abi":2,"r33-texture":14,"r34-canvas":2,"r34-orbit":2,"r35-gl2-late":3,"r35-nearest":3,"r36-css":2,"r36-gpu":2,"r37-animation":7,"r37-sun-shadow":10,"r38-legacy-owner":8,"r38-default-material":4,"r38-reentrant-loss-resize":2,"r39-resolver-buffer":4}
        assert sum(counts.values())==88 and sum(v for k,v in counts.items()if k!="r39-resolver-buffer")==84
        for n,c in counts.items():tap(z.read("evidence/installed-"+n+".log"),c)
        for n,c in (("sdk.log",354),("pure-lifecycle.log",15),("focused-transport.log",14),("focused-transport-helper.log",11),("focused-r39-resolver-buffer.log",4)):tap(z.read("evidence/"+n),c)
        g={"__name__":"known_exact_r39_guard"};exec(compile(guard,"<R39 exact guard>","exec"),g)
        receipts=[]
        for lane in ("focused","installed"):
            stem="evidence/"+lane+"-r39-resolver-buffer";log=z.read(stem+".log");rc=int(z.read(stem+".exit"));assert rc==0
            r=g["classify"](log.decode(),rc)
            assert r["classificationVerified"]is True and (r["classification"],r["targetPass"],r["originalExit"])==("no_gap_observed",True,0)
            assert json.loads(z.read(stem+"-receipt.json"))=={"schema":1,**r,"logSha256":sha(log)}
            receipts.append(r)
        assert receipts[0]==receipts[1]
        r=receipts[0];w=r["witnesses"];assert witness(z.read("evidence/sdk.log"),"# R39_RESOLVER_OWNERSHIP_WITNESS ")==w
        prev=json.loads(b.read("resolver-buffer-receipt.json"));assert (prev["classification"],prev["originalExit"])==("confirmed_guarded_red",1)
        oldw=prev["witnesses"];assert r["fixtureHashes"]==prev["fixtureHashes"]and r["returnedBytesTotal"]==72
        for v in (w[0]["value"],w[1]["reference"],w[1]["target"],w[2]["reference"],w[2]["target"]):
            assert v["raw"]=={"hashes":r["fixtureHashes"],"lengths":[36,36],"offsets":[0,0],"sameBacking":False}
            assert v["observed"]==oldw[0]["value"]["observed"]
        assert w[1]["target"]["returned"]==oldw[1]["target"]["returned"] and w[2]["target"]["returned"]==oldw[2]["target"]["returned"]
        assert w[3]==oldw[3] and w[3]["rawAttempts"]==0 and w[3]["error"]=={"name":"RangeError","message":"asset dependency byte limit exceeded"}
        assert w[3]["progress"]==g["PROGRESS"][:4]
        # Retain previous legacy and asset/CSM/animation witnesses, actual logs again.
        for lane in ("focused","installed"):
            for label,prefix,count in (("r38-legacy-owner","# R38_LEGACY_TEXTURE_OWNER_WITNESS ",8),):
                name="evidence/"+lane+"-"+label+".log";tap(z.read(name),count)
                assert witness(z.read(name),prefix)==witness(p.read(name),prefix)
        for ln in ("focused-r38-default-material.log","installed-r38-default-material.log","focused-r38-reentrant-loss-resize.log","installed-r38-reentrant-loss-resize.log"):
            tap(z.read("evidence/"+ln),4 if "material"in ln else 2)
        # Retain exact previous actual semantic receipts; only raw per-run log hashes may differ.
        def semantic(v):
            if isinstance(v,dict):return {k:semantic(x)for k,x in v.items()if k!="logSha256"}
            if isinstance(v,list):return [semantic(x)for x in v]
            return v
        prev_receipts=[n for n in p.namelist()if ("receipt"in n or "classification"in n)and("r37"in n or "r38"in n)]
        assert len(prev_receipts)==7
        for n in prev_receipts:
            assert semantic(json.loads(z.read(n)))==semantic(json.loads(p.read(n)))
        # Two enhanced generic exact packed declaration checks and six retained actual type cases.
        type_source=inputs["typeSmoke"].encode();consumer_source=inputs["npmConsumer"].encode()
        assert len(type_source)==1633 and sha(type_source)=="ab85d598d66a8068875ad1ec3980154b1ddff40eb02c290221d93c7001fc7f55"
        assert len(consumer_source)==8788 and sha(consumer_source)=="8d54ec0e293ba5ed549eaf4274dea991c473adcdc768dc4a1a6f63f85bce0ff7"
        assert z.read("evidence/enhanced-consumer-smoke.log")==p.read("evidence/enhanced-consumer-smoke.log")
        assert z.read("evidence/enhanced-consumer-smoke.log").decode().splitlines()==[sha(type_source)+"  scripts/npm_consumer_types.ts","Packed strict declarations passed: Bundler","Packed strict declarations passed: NodeNext"]
        tr=json.loads(z.read("evidence/installed-r35-offscreen-types-receipt.json"));cases=tr["cases"]
        assert len(cases)==6 and tr["compiler"]=="6.0.2"and [tr[k]for k in ("positiveCases","negativeCases","publicResolutionRows")]==[4,2,12]
        assert [(v["mode"],v["kind"],v["exit"])for v in cases]==[(m,k,2 if k=="invalid"else 0)for m in ("bundler","nodenext")for k in ("html","offscreen","invalid")]
        checked=[]
        for v in cases:
            mode,kind=v["mode"],v["kind"];prefix="evidence/installed-r35-offscreen-"+mode+"-"+kind
            s=z.read("evidence/installed-r35-offscreen-type-"+kind+".ts");conf=z.read(prefix+".tsconfig.json");stdout=z.read(prefix+".stdout.log");stderr=z.read(prefix+".stderr.log")
            assert s==p.read("evidence/installed-r35-offscreen-type-"+kind+".ts")
            assert [sha(s),sha(conf),sha(stdout),sha(stderr)]==[v[k]for k in ("sourceSha256","configSha256","stdoutSha256","stderrSha256")]
            cfg=json.loads(conf)["compilerOptions"];assert cfg["strict"]is True and cfg["skipLibCheck"]is False and cfg["noEmit"]is True and cfg["types"]==[]and cfg["moduleResolution"].lower()==mode and stderr==b""
            pub=[{"specifier":spec,"member":member}for spec,member in re.findall(r"Module name '(@tria-rs/web(?:/gpu)?)' was successfully resolved to '[^']*/node_modules/@tria-rs/web/([^']+)'",stdout.decode())]
            assert pub==v["resolutions"]==[{"specifier":"@tria-rs/web","member":"dist/index.d.ts"},{"specifier":"@tria-rs/web/gpu","member":"dist/gpu.d.ts"}]
            diag=[{"file":file,"line":int(line),"column":int(col),"code":int(code),"message":msg}for file,line,col,code,msg in re.findall(r"(?m)^(r35-offscreen-type-\w+\.ts)\((\d+),(\d+)\): error TS(\d+): (.*)$",stdout.decode())]
            assert diag==v["diagnostics"]and len(diag)==(2 if kind=="invalid"else 0)
            assert all(x["code"]==2345 and "HTMLCanvasElement | OffscreenCanvas"in x["message"]for x in diag)
            checked.append({"mode":mode,"kind":kind,"exit":v["exit"],"resolutions":pub,"diagnostics":diag})
        print(json.dumps({"verified":True,"schema":1,"scope":"Independent actual fresh producer archive-only SDK, installed output, corrected resolver ownership, prior controls and strict declaration audit. No browser or product rerun.",**pmeta,
            "archiveEntries":len(zm)+1,"manifestRows":len(zm),"archiveSha256":sha(raw),"npmMembers":65,"npmSha256":sha(npm),"npmReportSha256":sha(report_bytes),
            "bindingSha256":sha(files["wasm/BUILD_BINDING.json"]),"bindingInputs":208,"bindingOutputs":11,"distDelta":{k:inventory[k]for k in delta},"allPackageDelta":{k:inventory[k]for k in changed_members},"retainedSemanticReceipts":prev_receipts,
            "source350PlusFour":354,"prior84PlusFourInstalled":counts,"priorInstalledFixtureHashes":{n:sha(z.read(n))for n in oldfixtures},
            "correctedSourceAndInstalledExact":True,"actualR39Witnesses":w,"retainedBudget71NoAdoption":True,"exactOriginalGuardReplay":True,
            "typeSmokeModes":["Bundler","NodeNext"],"sixActualStrictTypeCases":checked,"postInstalledExact65":True},indent=2))
if __name__=="__main__":main(*sys.argv[1:],json.load(sys.stdin))

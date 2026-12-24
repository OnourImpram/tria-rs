#!/usr/bin/env python3
"""Independent R37 corrected CSM causal audit from immutable actual archives.
Usage: python3 audit.py CORRECTED_WEB.zip R36_FRESH_WEB.zip ORIGINAL_BASELINE.zip
Known exact classifier replay only; no new Tria/runtime/compiler.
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



def main(joint,fresh_path,baseline_path):
    raw=Path(joint).read_bytes();fresh=Path(fresh_path).read_bytes();baseline=Path(baseline_path).read_bytes()
    assert len(raw)==180025 and sha(raw)=="11cc8def4386b894ef0cf3eace858c88ede62e21b1fb3b26572ccdf9d7ef6b16"
    assert len(fresh)==4890750 and sha(fresh)=="c26383e055851427ad6c04386182870ea53ece055fab133b3213924d7da5c55d"
    assert len(baseline)==128655 and sha(baseline)=="1c3106f7d8f6d649181acfd609084152dd122578b183e86ad47caf78df22f748"
    with zipfile.ZipFile(io.BytesIO(raw))as z,zipfile.ZipFile(io.BytesIO(fresh))as f,zipfile.ZipFile(io.BytesIO(baseline))as b:
        zm=read_manifest(z,53);fm=read_manifest(f,163);bm=read_manifest(b,123)
        assert z.read("source.txt").decode().splitlines()==["18579cabd2ceaa8c2f70aed940f83c27e4bde3e1","7c150399141d46137b70649b6a4fce2c92b0eb1c","55722ea35e09b5c10ec070fceae349b58b337aa1","da14781747e1e2be46cd0e40638613fdebd8784a","0452a76e5a617618cebd054131260fe559488fc9"]
        assert z.read("test-toolchain.log").decode().splitlines()[:3]==["v24.24.0","11.21.3","Version 6.0.2"]
        assert "100644 blob 14e6ac4049608b564931f1fc33fc0b191598c3d4\tpackages/tria-web/src/engine.ts" in z.read("source-fixtures.git-tree.txt").decode()
        assert "100644 blob 0b4cc19433382ba47baa682c47049a60c1f15dce\tpackages/tria-web/src/controls.ts" in z.read("source-fixtures.git-tree.txt").decode()
        rfile=f.read("npm/web-package-report.json");assert z.read("npm-web-package-report.json")==b.read("npm-web-package-report.json")==rfile and sha(rfile)=="c6466ae3b0af720be210f058f6629077dff860078692e3ad62479ccc8a66abc6"
        report=json.loads(rfile);npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2422382 and sha(npm)==report["archiveSha256"]=="075339f5278e96e95086ccba356adc4d8c68c3cf12f49d6d598a89eaa05c859a"
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz")as t:
            ms=t.getmembers();assert len(ms)==65
            files={}
            for x in ms:
                assert x.isfile()and x.name.startswith("package/")and x.name==PurePosixPath(x.name).as_posix()and ".."not in PurePosixPath(x.name).parts
                n=x.name.removeprefix("package/");assert n not in files;files[n]=t.extractfile(x).read()
        pin=lambda v:[len(v),sha(v)]
        inventory={n:pin(v)for n,v in files.items()}
        assert inventory=={x["path"]:[x["bytes"],x["sha256"]]for x in report["files"]} and len(inventory)==65
        assert sum(len(v)for v in files.values())==report["unpackedBytes"]
        pre=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
        assert pre["packageMembers"]==inventory and pre["members"]==65 and pre["exactAllBytes"] is True and pre["archiveSha256"]==sha(npm)
        assert post=={"originalMembers":65,"originalExactBeforeAfter":True,"causalViewsPostExact":{"csm":65,"animation":65},"originalNpmSha256":sha(npm)}
        assert z.read("fresh-binding-before.log")==z.read("fresh-binding-after.log")
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="346d0ae8ffbc572ab543cb9cf4c40af9944f8fb5d94fcc9327445c8dd7b1452c"
        assert sha(files["wasm/BUILD_BINDING.json"])=="4f92f62642db28168a9d7ead7640e14d6aa05bc029ad3f10bed1eaf40fcb06e0"
        for n,h in binding["outputs"].items():assert inventory[n.removeprefix("packages/tria-web/")][1]==h==sha(f.read(n.removeprefix("packages/tria-web/")))
        # Reconstruct the exact approved disjoint source and actual emitted JS sibling changes.
        old=files["src/engine.ts"];assert pin(old)==[67859,"c04498877b3c3a1a9ce61c0c40dc4b4ab89d6ba270e757fc9597ea22f1bd08c5"]
        old_csm=b"    this.raw.set_csm(\n      chosen.cascades ?? 4,\n      chosen.resolution ?? 1024,"
        new_csm=(
            b"    // Reject values that would be truncated or wrapped by wasm-bindgen's u32\n"
            b"    // conversion. Native validation still owns the admitted integer ranges.\n"
            b"    const count = (name: string, value: number): number => {\n"
            b"      if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {\n"
            b"        throw new TypeError(`\\`${name}\\` must be an integer between 0 and 4294967295`);\n"
            b"      }\n"
            b"      return value;\n"
            b"    };\n"
            b"    this.raw.set_csm(\n"
            b'      count("csm.cascade_count", chosen.cascades ?? 4),\n'
            b'      count("csm.resolution", chosen.resolution ?? 1024),')
        old_anim=b"  animate(frame: (dt: number, time: number) => void, options: AnimateOptions<this> = {}): FrameLoop {\n"
        new_anim=old_anim+b"    assertEngineLive(this.raw);\n"
        def once(raw,a,b):
            assert raw.count(a)==1
            return raw.replace(a,b,1)
        csm_src=once(old,old_csm,new_csm);anim_src=once(old,old_anim,new_anim);combined_src=once(csm_src,old_anim,new_anim)
        assert csm_src==z.read("actual-csm-engine.ts") and pin(csm_src)==[68324,"1ce309b5e3d03881479273a3312b353291bb24f9fcc08952879cedc43f7ac61e"]
        assert anim_src==z.read("actual-animation-engine.ts")and pin(anim_src)==[67891,"b8aec372327142684e652317330c6b4f02a460126aeb1f693328270772c9a681"]
        assert pin(combined_src)==[68356,"84c2e6d88b5804a832a637cbadf4496e03b6750dec358523479f0acd531dd45a"]
        assert once(combined_src,new_anim,old_anim)==csm_src and once(combined_src,new_csm,old_csm)==anim_src and once(csm_src,new_csm,old_csm)==once(anim_src,new_anim,old_anim)==old
        old_js=files["dist/engine.js"];assert sha(old_js)=="8a266f29ccb17a00ce02734634cc3ce44044009f2b4878be3977a6531744a037"
        old_light=b"        this.raw.set_csm(chosen.cascades ?? 4, chosen.resolution ?? 1024, chosen.maxDistance ?? 120, chosen.lambda ?? 0.65, chosen.depthBias ?? 0.0015, chosen.normalBias ?? 0.02);\n"
        new_light=(
            b"        // Reject values that would be truncated or wrapped by wasm-bindgen's u32\n"
            b"        // conversion. Native validation still owns the admitted integer ranges.\n"
            b"        const count = (name, value) => {\n"
            b"            if (!Number.isInteger(value) || value < 0 || value > 0xffffffff) {\n"
            b"                throw new TypeError(`\\`${name}\\` must be an integer between 0 and 4294967295`);\n"
            b"            }\n"
            b"            return value;\n"
            b"        };\n"
            b'        this.raw.set_csm(count("csm.cascade_count", chosen.cascades ?? 4), count("csm.resolution", chosen.resolution ?? 1024), chosen.maxDistance ?? 120, chosen.lambda ?? 0.65, chosen.depthBias ?? 0.0015, chosen.normalBias ?? 0.02);\n')
        old_anim_js=b"    animate(frame, options = {}) {\n";new_anim_js=old_anim_js+b"        assertEngineLive(this.raw);\n"
        combined_js=z.read("actual-combined-engine.js")
        assert once(once(old_js,old_light,new_light),old_anim_js,new_anim_js)==combined_js
        csm_js=once(combined_js,new_anim_js,old_anim_js);anim_js=once(combined_js,new_light,old_light)
        assert once(csm_js,new_light,old_light)==once(anim_js,new_anim_js,old_anim_js)==old_js
        assert once(old_js,old_light,new_light)==csm_js==z.read("actual-csm-engine.js") and once(old_js,old_anim_js,new_anim_js)==anim_js==z.read("actual-animation-engine.js")
        assert pin(csm_js)==[64452,"39fc2b47929f5d55fc78ffcc015bd1b4838cfac8550fc08e291bb75e925d3440"]
        causal=json.loads(z.read("causal-views.json"));dist={n:v for n,v in inventory.items()if n.startswith("dist/")}
        emit={n:z.read("actual-combined-"+PurePosixPath(n).name)for n in ("dist/engine.js","dist/engine.js.map","dist/controls.js","dist/controls.js.map")}
        assert len(dist)==30 and set(causal["combinedChangedDistMembers"])==set(emit) and all(pin(v)!=dist[n]for n,v in emit.items())
        assert causal["combinedDistMembers"]=={**dist,**{n:pin(v)for n,v in emit.items()}}
        assert causal["engineDeclarationsUnchanged"]is causal["sourceInverseExact"]is causal["actualCombinedJavaScriptInverseExact"]is causal["originalInstalledUnchanged"]is True
        deltas={"csm":{"src/engine.ts":pin(csm_src),"dist/engine.js":pin(csm_js)},
                "animation":{"src/engine.ts":pin(anim_src),"dist/engine.js":pin(anim_js),"src/controls.ts":[11997,"056288abad7c1a680fcc79683518612a51153fc4844373bcb46a3c49c2d5f98d"],
                "dist/controls.js":pin(emit["dist/controls.js"]),"dist/controls.js.map":pin(emit["dist/controls.js.map"])}}
        for label,delta in deltas.items():
            v=causal["views"][label];assert v["changedMembers"]==sorted(delta) and v["all65"]=={**inventory,**delta}
            assert all(v["all65"][n]==p for n,p in inventory.items()if n.startswith("wasm/")or n.endswith(".d.ts")or n=="dist/engine.js.map")
            assert v["baseArchiveSha256"]==sha(npm)and v["originalEngineSourceMapRetainedNonexecuted"]is True and v["isolatedCompilerEmissionClaim"]is v["npmRepackClaim"]is False
        # Exact original/adapted fixture bytes match the independently verified baseline.
        orig=z.read("r37-sun-shadow-integers.test.original.mjs");adapted=z.read("r37-sun-shadow-integers.test.installed.mjs")
        assert orig==b.read("r37-sun-shadow-integers.test.original.mjs")and adapted==b.read("r37-sun-shadow-integers.test.installed.mjs")
        assert pin(orig)==[10887,"d05e599afa4d30fa3a231df44d8cb315c42cb87921f3e6e46ae0011a8bb9b751"]and pin(adapted)==[10922,"2280d37edec95c2f833e15638980003af878abf7b30d09bc06c6835a5517c7b7"]
        pairs=[(b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
               (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
               (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
               (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
        expected=orig
        for a,v in pairs:expected=once(expected,a,v)
        assert expected==adapted
        for a,v in reversed(pairs):expected=once(expected,v,a)
        assert expected==orig
        ar=json.loads(z.read("installed-adaptation.json"));ad=next(x for x in ar["tests"]if "sun-shadow"in x["path"]);prior=next(x for x in json.loads(b.read("installed-adaptation.json"))["tests"]if "sun-shadow"in x["path"])
        assert ad=={**prior,"view":"csm"}
        guard=GUARD_BYTES;assert pin(guard)==[5873,"b9f044064eda1efdb6020434ecf55f1d27737ba7f7d487c2ee3faaec08686228"]
        ns={"__name__":"known_r37_csm_guard"};exec(compile(guard,"<known-r37-csm-guard>","exec"),ns)
        logs=z.read("sun-shadow.log");rc=int(z.read("sun-shadow-exit.txt"));assert rc==0 and int(z.read("sun-shadow-guard-exit.txt"))==0
        actual=ns["classify"](logs.decode(),rc);r=json.loads(z.read("sun-shadow-receipt.json"))
        assert r=={"schema":1,**actual,"logSha256":sha(logs)}and r["classification"]=="no_gap_observed"and r["classificationVerified"]is r["targetPass"]is True
        old_log=b.read("sun-shadow.log");old_rc=int(b.read("sun-shadow-exit.txt"));old_actual=ns["classify"](old_log.decode(),old_rc)
        assert old_actual["classification"]=="confirmed_guarded_red"and old_actual["targetPass"]is False and old_rc==1
        oldrows={(x["entry"],x["name"]):x for x in old_actual["witnesses"]}
        for witness in r["witnesses"]:
            before=oldrows[(witness["entry"],witness["name"])]
            assert all(witness[k]==before[k]for k in ("provided","expectedAlias","sceneBefore","sceneAlias","rgbaBefore","rgbaAfter","frameBefore","frameAfter","originalPick","actualPick","beforeCsm","aliasCsm"))
            assert witness["rgbaBefore"]==witness["rgbaAfter"]=="7bbdcac997d379abbc9d40a7fc840aaa3145ff61bdb598831beed1fb3ea35676"
            assert witness["rawCalls"]==0 and witness["rawFirstPair"]is None and witness["sceneUnchanged"]is True and witness["rejected"]is True and witness["errorName"]=="TypeError"and witness["exactAliasState"]is False
            assert witness["errorMessage"]=="`csm."+witness["field"]+"` must be an integer between 0 and 4294967295"
        for label,count in (("sdk",336),("retained-renderer-loop",5),("sun-shadow",10),("animation",7)):
            assert int(z.read(label+"-exit.txt"))==0
            data=z.read(label+".log").decode()
            for k,v in (("tests",count),("pass",count),("fail",0),("cancelled",0),("skipped",0),("todo",0)):
                assert re.findall(r"(?m)^# "+k+r" (\d+)\s*$",data)==[str(v)]
        j=json.loads(z.read("joint-classification.json"))
        assert j["combinedSdk"]==336 and j["retainedRendererLoop"]==5 and j["csm"]=={"classification":"no_gap_observed","actualTests":10,"beforeRawCalls":0,"allEightPriorRgbaExact":True}
        print(json.dumps({"schema":1,"verified":True,"scope":"Independent actual corrected CSM executable-only causal view of exact R36 installed npm; no Tria rerun, compiler, new npm archive or isolated source-map claim.","workflowRun":51683246090,"job":159763534656,"artifact":17807723431,
            "archiveBytes":len(raw),"archiveSha256":sha(raw),"archiveEntries":len(zm)+1,"manifestRows":len(zm),"freshEntries":len(fm)+1,"originalBaselineEntries":len(bm)+1,"npmMembers":65,"npmArchiveSha256":sha(npm),"bindingInputs":208,"bindingOutputs":11,
            "combinedDistMembers":causal["combinedChangedDistMembers"],"csmCausalMembers":causal["views"]["csm"]["changedMembers"],"actualCsmSource":pin(csm_src),"actualCsmJs":pin(csm_js),"actualCombinedJavaScript":pin(combined_js),"sourceAndJavaScriptInverseExact":True,"originalTestSha256":sha(orig),"adaptedTestSha256":sha(adapted),"guardSha256":sha(guard),"receiptSha256":sha(z.read("sun-shadow-receipt.json")),"sdk336":True,"retained5":True,"csm10":True,"animation7":True,"originalExit":rc,"allEightPriorRgbaExact":True,"actual":r},indent=2))
if __name__=="__main__":
    GUARD_BYTES=sys.stdin.read().encode()
    main(*sys.argv[1:])

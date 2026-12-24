#!/usr/bin/env python3
"""Independent R37 guarded baseline CSM audit from immutable actual archives.
Usage: python3 audit.py JOINT_WEB.zip R36_FRESH_WEB.zip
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


def main(joint,fresh_path):
    raw=Path(joint).read_bytes();fresh=Path(fresh_path).read_bytes()
    assert len(raw)==128655 and sha(raw)=="1c3106f7d8f6d649181acfd609084152dd122578b183e86ad47caf78df22f748"
    assert len(fresh)==4890750 and sha(fresh)=="c26383e055851427ad6c04386182870ea53ece055fab133b3213924d7da5c55d"
    with zipfile.ZipFile(io.BytesIO(raw)) as z,zipfile.ZipFile(io.BytesIO(fresh)) as f:
        zm=read_manifest(z,123);fm=read_manifest(f,163)
        assert z.read("source.txt").decode().splitlines()==["02c14e02a2a83387bc603fda462336be6822149b","b9e11e4c836c3945cae22338bba99643d3d31277","0452a76e5a617618cebd054131260fe559488fc9","2dce55f41dd7decbf8aa7cd63d679f1ef79fc663","adba2a2cb25644afb3b2635ae07ba8c3d5adbd02"]
        assert "100644 blob ef0befc1d2abe944dbc5d2454aba3acefa7f6591\tpackages/tria-web/test/r37-sun-shadow-integers.test.mjs" in z.read("source-fixtures.git-tree.txt").decode()
        assert "100644 blob a8a2f9740945c7db2fd4dc25fea07dd45fa2cacb\tscripts/verify-r37-sun-shadow-integers.py" in z.read("source-fixtures.git-tree.txt").decode()
        rfile=f.read("npm/web-package-report.json")
        assert z.read("npm-web-package-report.json")==rfile and sha(rfile)=="c6466ae3b0af720be210f058f6629077dff860078692e3ad62479ccc8a66abc6"
        report=json.loads(rfile);npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2422382 and sha(npm)==report["archiveSha256"]=="075339f5278e96e95086ccba356adc4d8c68c3cf12f49d6d598a89eaa05c859a"
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz")as t:
            ms=t.getmembers();assert len(ms)==65
            files={}
            for x in ms:
                assert x.isfile()and x.name.startswith("package/")and x.name==PurePosixPath(x.name).as_posix()and ".."not in PurePosixPath(x.name).parts
                n=x.name.removeprefix("package/");assert n not in files;files[n]=t.extractfile(x).read()
        inventory={n:[len(v),sha(v)]for n,v in files.items()}
        assert inventory=={x["path"]:[x["bytes"],x["sha256"]]for x in report["files"]}and len(inventory)==65
        assert sum(len(b)for b in files.values())==report["unpackedBytes"]
        pre=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
        assert pre["packageMembers"]==inventory and pre["members"]==post["members"]==65 and pre["exactAllBytes"]is post["exactAllBytes"]is True and pre["archiveSha256"]==post["archiveSha256"]==sha(npm)
        assert z.read("fresh-binding-before.log")==z.read("fresh-binding-after.log")
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="346d0ae8ffbc572ab543cb9cf4c40af9944f8fb5d94fcc9327445c8dd7b1452c"
        assert sha(files["wasm/BUILD_BINDING.json"])=="4f92f62642db28168a9d7ead7640e14d6aa05bc029ad3f10bed1eaf40fcb06e0"
        for n,h in binding["outputs"].items():assert inventory[n.removeprefix("packages/tria-web/")][1]==h==sha(f.read(n.removeprefix("packages/tria-web/")))
        assert inventory["wasm/tria_wasm_bg.wasm"]==[1534758,"04b8574c498bd041fe235924b03ae4b5b5f70ac988b06b0bf99b950a615740f4"]
        assert inventory["wasm/tria_wasm_gpu_bg.wasm"]==[4691300,"ff8c23f40323a2c38f954bd737b0ecac0efa778d84ecc55e01a5daceedcf934e"]
        src=files["src/engine.ts"];assert len(src)==67859 and sha(src)=="c04498877b3c3a1a9ce61c0c40dc4b4ab89d6ba270e757fc9597ea22f1bd08c5"
        assert b"this.raw.set_csm(\n      chosen.cascades ?? 4,\n      chosen.resolution ?? 1024,"in src
        for n in ("wasm/tria_wasm.js","wasm/tria_wasm_gpu.js"):
            glue=files[n].decode();body=re.search(r"(?m)^    set_csm\([^\n]+\) \{\n([\s\S]*?)^    \}",glue).group()
            assert "cascades, resolution, max_distance, lambda, depth_bias, normal_bias);"in body
        # Independently recreate installed variant from exact six literal import/URL replacements.
        orig=z.read("r37-sun-shadow-integers.test.original.mjs");adapted=z.read("r37-sun-shadow-integers.test.installed.mjs")
        assert len(orig)==10887 and sha(orig)=="d05e599afa4d30fa3a231df44d8cb315c42cb87921f3e6e46ae0011a8bb9b751"
        pairs=[(b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
               (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
               (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
               (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
        expected=orig
        for a,b in pairs:assert expected.count(a)==1 and b not in expected;expected=expected.replace(a,b)
        assert expected==adapted and len(adapted)==10922 and sha(adapted)=="2280d37edec95c2f833e15638980003af878abf7b30d09bc06c6835a5517c7b7"
        for a,b in reversed(pairs):assert expected.count(b)==1 and a not in expected;expected=expected.replace(b,a)
        assert expected==orig and [i+1 for i,(a,b)in enumerate(zip(orig.splitlines(),adapted.splitlines()))if a!=b]==[8,9,10,11,14,15]
        ar=json.loads(z.read("installed-adaptation.json"));pin=next(x for x in ar["tests"]if "sun-shadow"in x["path"])
        assert pin=={"path":"packages/tria-web/test/r37-sun-shadow-integers.test.mjs","changedLines":[8,9,10,11,14,15],"sourceBytes":len(orig),"sourceSha256":sha(orig),"adaptedBytes":len(adapted),"adaptedSha256":sha(adapted),"changedLiteralImportsAndWasmUrlsOnly":True,"inverseExact":True}
        exports=json.loads(files["package.json"])["exports"];assert exports["."]["import"]=="./dist/index.js"and exports["./gpu"]["import"]=="./dist/gpu.js"and exports["./wasm"]["import"]=="./wasm/tria_wasm.js"and exports["./wasm/*"]=="./wasm/*"
        guard=GUARD_BYTES
        assert len(guard)==5873 and sha(guard)=="b9f044064eda1efdb6020434ecf55f1d27737ba7f7d487c2ee3faaec08686228"
        ns={"__name__":"known_r37_csm_guard"};exec(compile(guard,"<known-r37-csm-guard>","exec"),ns)
        logs=z.read("sun-shadow.log");rc=int(z.read("sun-shadow-exit.txt"));assert rc==1 and int(z.read("sun-shadow-guard-exit.txt"))==0
        actual=ns["classify"](logs.decode(),rc);r=json.loads(z.read("sun-shadow-receipt.json"))
        assert r=={"schema":1,**actual,"logSha256":sha(logs)}
        assert r["classification"]=="confirmed_guarded_red"and r["classificationVerified"]is True and r["targetPass"]is False and r["tapSummary"]=={"tests":10,"pass":2,"fail":8,"cancelled":0,"skipped":0,"todo":0}
        for witness in r["witnesses"]:
            assert witness["rgbaBefore"]==witness["rgbaAfter"]=="7bbdcac997d379abbc9d40a7fc840aaa3145ff61bdb598831beed1fb3ea35676"
            assert witness["rawCalls"]==1 and witness["rawFirstPair"]==witness["provided"]and witness["exactAliasState"]is True and witness["sceneUnchanged"]is False and witness["returnedLights"]is True and witness["errorName"]is None
        j=json.loads(z.read("joint-classification.json"))["sunShadow"]
        assert j=={"classification":"confirmed_guarded_red","targetPass":False,"originalExit":1,"entries":2,"positiveTests":2,"targetTests":8}
        print(json.dumps({"schema":1,"verified":True,"scope":"Independent actual installed R36 CPU-capable module CSM guarded baseline byte-only replay; no Tria rerun or compiler.","workflowRun":51681406889,"job":159757482921,"artifact":17806794126,"archiveBytes":len(raw),"archiveSha256":sha(raw),"archiveEntries":len(zm)+1,"manifestRows":len(zm),"freshEntries":len(fm)+1,"npmMembers":65,"npmArchiveSha256":sha(npm),"bindingInputs":208,"bindingOutputs":11,"originalTestSha256":sha(orig),"adaptedTestSha256":sha(adapted),"inverseExact":True,"guardSha256":sha(guard),"receiptSha256":sha(z.read("sun-shadow-receipt.json")),"originalExit":rc,"actual":r},indent=2))
if __name__=="__main__":
    # The exact known classifier is provided as UTF-8 source on stdin.
    GUARD_BYTES=sys.stdin.read().encode()
    main(*sys.argv[1:])

#!/usr/bin/env python3
"""Independent R38 legacy texture owner guarded-baseline audit of immutable actual archives.
Usage: python3 audit.py JOINT_WEB.zip R37_FRESH_WEB.zip < exact-known-guard.py
No new WASM, renderer, network or compiler execution.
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

def main(joint, fresh_path):
    raw=Path(joint).read_bytes();fresh=Path(fresh_path).read_bytes()
    assert len(raw)==80841 and sha(raw)=="d48150c4b20994ee725b2dc4f2acd0d1769d85a5746bba637fb8cbae40e200fe"
    assert len(fresh)==4916364 and sha(fresh)=="61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5"
    with zipfile.ZipFile(io.BytesIO(raw)) as z,zipfile.ZipFile(io.BytesIO(fresh)) as f:
        zm=read_manifest(z, 71);fm=read_manifest(f,178)
        assert z.read("source.txt").decode().splitlines()==["e5ee9e3d38a7b7359feb46d0dfe262b6eab6fefe","1a8a033f70a2bc79ac18af7a025ad04400ac7fc8","58eaa7fb9463174b0f5016a80c0ca83383078588","53d497e44c8118fd09dfbd5014df9d9d7f082819","ad9391c249681ae1e474d73f525ccce0743fa429"]
        assert "100644 blob 9710d68872b43877c567a8880acd5509593116f3\tpackages/tria-web/test/r38-legacy-texture-owner.test.mjs" in z.read("source-fixtures.git-tree.txt").decode()
        assert "100644 blob 2118742ede3787869a58e8dadc4f1a8a889a756b\tscripts/verify-r38-legacy-texture-owner.py" in z.read("source-fixtures.git-tree.txt").decode()
        assert z.read("build-original-SHA256SUMS")==f.read("SHA256SUMS") and sha(f.read("SHA256SUMS"))=="6eef04e83c0302e9e0b2d7a3405b8285780b736b07dba62875004e45413fe648"
        build_run=json.loads(z.read("build-run.json"));build_job=json.loads(z.read("build-job.json"));artifact=json.loads(z.read("build-artifact.json"));build_src=json.loads(z.read("build-source-object.json"));build_helper=json.loads(z.read("build-helper-object.json"))
        assert build_run["id"]==51684138710 and build_job["id"]==159766459222 and artifact["id"]==17809170179 and artifact["digest"]=="sha256:"+sha(fresh)
        assert build_run["head_sha"]==build_job["head_sha"]==build_helper["sha"]=="7ae746a367127d71fccc25dc877a98ed3ccf87aa"
        assert build_run["conclusion"]==build_job["conclusion"]=="success" and build_job["run_id"]==build_run["id"]==artifact["workflow_run"]["id"]
        assert build_helper["tree"]["sha"]=="6f23459ca152f18c565e82a1ffa7c8ee389bd1c8" and build_helper["parents"][0]["sha"]==build_src["sha"]=="3866ea578f4c166d902fecfe8b968daa84f5b159"
        assert build_src["tree"]["sha"]=="6fc8b6d04b781771c5269cdb4d7a71ef0aa1a0bc"
        rfile=f.read("npm/web-package-report.json")
        assert z.read("npm-web-package-report.json")==rfile and sha(rfile)=="71d6725b1d4bfbc44fd4edbab71a9113bbf33a7275c1f5e492714de8fffadc5d"
        report=json.loads(rfile);npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2424756 and sha(npm)==report["archiveSha256"]=="f9d87a9b4f9ad3603427730bc4a7f260a1a1690e01fb970a8ac0363fd67dceae"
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
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="b6e4fcd16123fee4e7b167b13b4fd8394f09a17f8c87544efb7fe50272f191e3"
        assert sha(files["wasm/BUILD_BINDING.json"])=="ed71c6dd20b1fb5a2e983e9853bdb2e2e08978de0d37d445b762e0449fab58b4"
        for n,h in binding["outputs"].items():assert inventory[n.removeprefix("packages/tria-web/")][1]==h==sha(f.read(n.removeprefix("packages/tria-web/")))
        assert inventory["wasm/tria_wasm_bg.wasm"]==[1536848,"a9c20d7aff576db1136fd2c4c7e50a8d820d2989a72a702121887d522f992b6b"]
        assert inventory["wasm/tria_wasm_gpu_bg.wasm"]==[4693881,"ca595b7f53195c27a80097debdaeeb29e4d7c56e3bb5f51030516119f216a568"]
        src=files["src/engine.ts"];assert len(src)==68356 and sha(src)=="84c2e6d88b5804a832a637cbadf4496e03b6750dec358523479f0acd531dd45a"
        assert sha(files["dist/engine.js"])=="fe90a785aee325f4631d143ce8559e5f4078fbfed8791ab20ecc66253d72078f"
        # Independently recreate installed variant from exact six literal import/URL replacements.
        orig=z.read("r38-legacy-texture-owner.test.original.mjs");adapted=z.read("r38-legacy-texture-owner.test.installed.mjs")
        assert len(orig)==12961 and sha(orig)=="b30a1fc881d42d24dde0314e9e68aaebbb3c3d04e28a7cc2d273f6098f77bb2d"
        pairs=[(b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
               (b'"../wasm/tria_wasm.js"',b'"@tria-rs/web/wasm"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
               (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
               (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
        expected=orig
        for a,b in pairs:assert expected.count(a)==1 and b not in expected;expected=expected.replace(a,b)
        assert expected==adapted and len(adapted)==12996 and sha(adapted)=="35a16a54f8fc89343761bfc5704a3207b3ad3e73d713fc4783e6786ba1d319f3"
        for a,b in reversed(pairs):assert expected.count(b)==1 and a not in expected;expected=expected.replace(b,a)
        assert expected==orig and [i+1 for i,(a,b)in enumerate(zip(orig.splitlines(),adapted.splitlines()))if a!=b]==[9,10,11,12,15,16]
        ar=json.loads(z.read("installed-adaptation.json"));pin=next(x for x in ar["tests"]if "legacy-texture"in x["path"])
        assert pin=={"path":"packages/tria-web/test/r38-legacy-texture-owner.test.mjs","changedLines":[9,10,11,12,15,16],"sourceBytes":len(orig),"sourceSha256":sha(orig),"adaptedBytes":len(adapted),"adaptedSha256":sha(adapted),"changedLiteralImportsAndWasmUrlsOnly":True,"inverseExact":True}
        exports=json.loads(files["package.json"])["exports"];assert exports["."]["import"]=="./dist/index.js"and exports["./gpu"]["import"]=="./dist/gpu.js"and exports["./wasm"]["import"]=="./wasm/tria_wasm.js"and exports["./wasm/*"]=="./wasm/*"
        guard=GUARD_BYTES
        assert len(guard)==5537 and sha(guard)=="e143ca79980576ab0ba915ac108fad5f5d22aee359737fa6128677bcc96665ca"
        ns={"__name__":"known_r38_legacy_owner_guard"};exec(compile(guard,"<known-r38-legacy-owner-guard>","exec"),ns)
        logs=z.read("legacy-texture.log");rc=int(z.read("legacy-texture-exit.txt"));assert rc==1 and int(z.read("legacy-texture-guard-exit.txt"))==0
        actual=ns["classify"](logs.decode(),rc);r=json.loads(z.read("legacy-texture-receipt.json"))
        assert r=={"schema":1,**actual,"logSha256":sha(logs)} and sha(logs)=="3acfb61d6da5e105ae33e1285093ddcd38e477f5fb516a3e685572c80c8558b1"
        assert r["classification"]=="confirmed_guarded_red"and r["classificationVerified"]is True and r["targetPass"]is False and r["tapSummary"]=={"tests":8,"pass":2,"fail":6,"cancelled":0,"skipped":0,"todo":0}
        for witness in r["witnesses"]:
            assert witness["healthyBefore"]==witness["healthyAfter"]=="cf6ec47faa19773d2799e600cf177b80ad952384954ad34188d958b23df16374"
            assert witness["healthySceneBefore"]==witness["healthySceneAfter"]=="98d42dbce76bb8d9cb541adc3a8d991780d9e7329de3ff01881a444716b66544"
            assert witness["nativeForwarded"]==0 and witness["healthyPickBefore"]==witness["healthyPickAfter"]==0 and witness["healthyFrames"]==[1,2]and witness["liveUploadControl"] is True
        # Separate browser setup/classifier insufficiency does not invalidate the completed
        # exact owner lane. Do not represent the entire joint job as passing.
        bro=json.loads(z.read("loss-resize-receipt.json"));assert bro["classification"]=="inconclusive"and bro["classificationVerified"]is False
        print(json.dumps({"schema":1,"verified":True,"scope":"Independent actual R38 legacy texture owner guarded baseline on both installed CPU-capable R37 modules; safe spy blocked all attempts before native glue; no new runtime, no crash/leak claim. Separate joint browser classification inconclusive, overall job failed, completed owner lane independently valid.","workflowRun":51689154057,"job":159783046540,"artifact":17809318397,"archiveBytes":len(raw),"archiveSha256":sha(raw),"archiveEntries":len(zm)+1,"manifestRows":len(zm),"freshEntries":len(fm)+1,"npmMembers":65,"npmArchiveSha256":sha(npm),"bindingInputs":208,"bindingOutputs":11,"originalTestSha256":sha(orig),"adaptedTestSha256":sha(adapted),"inverseExact":True,"guardSha256":sha(guard),"receiptSha256":sha(z.read("legacy-texture-receipt.json")),"originalExit":rc,"actual":r},indent=2))
if __name__=="__main__":
    GUARD_BYTES=sys.stdin.read().encode()
    main(*sys.argv[1:])

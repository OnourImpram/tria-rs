#!/usr/bin/env python3
"""Independent R39 installed custom resolver ownership guard replay.
Usage: python3 audit.py R39_JOINT.zip R38_FRESH.zip < exact_original_guard.py
Read-only actual archive bytes, no product runtime.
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


def main(joint,fresh_path):
    raw=Path(joint).read_bytes();fresh=Path(fresh_path).read_bytes()
    assert len(raw)==125349 and sha(raw)=="fd12434c660ee871dba740045965775385dcf3ab425a43268978480aa300de5c"
    assert len(fresh)==4948876 and sha(fresh)=="9e89646818cfc176154f9df75863dd8f21bd68958161175456143d3934f63717"
    with zipfile.ZipFile(io.BytesIO(raw)) as z,zipfile.ZipFile(io.BytesIO(fresh)) as f:
        zm=read_manifest(z,113);fm=read_manifest(f,215)
        assert z.read("source.txt").decode().splitlines()==["397e15c777e526f4bfe377f99be3bb4522ec3467","8e4a62138f30b8734327613a0d73b1c819dd0d02","3bfd1795e5d2c843474b5c2f6d169a2cefe3a0e5","7c1d520f60fd7ade6941143da52e050afc9df4a6","69b8a755554b7fd90c144fede2c0e7d691866d0d"]
        assert "100644 blob 22eaf6b688f9a933f2bf72ea06e9b2118dcfb5be\tpackages/tria-web/test/r39-custom-resolver-buffer-ownership.test.mjs"in z.read("source-fixtures.git-tree.txt").decode()
        assert "100644 blob 2c952cb47aba6836298eb2ddaab904348bbd7024\tscripts/verify-r39-custom-resolver-buffer-ownership.py"in z.read("source-fixtures.git-tree.txt").decode()
        assert z.read("build-original-SHA256SUMS")==f.read("SHA256SUMS") and sha(f.read("SHA256SUMS"))=="b13a6faff4f9437fd5269fb048833e66ff9b7e7a7428d86a9cb57218cd6c8ac7"
        build_run=json.loads(z.read("build-run.json"));build_job=json.loads(z.read("build-job.json"));artifact=json.loads(z.read("build-artifact.json"));build_src=json.loads(z.read("build-source-object.json"));build_helper=json.loads(z.read("build-helper-object.json"))
        assert build_run["id"]==51693804300 and build_job["id"]==159798443814 and artifact["id"]==17813265103 and artifact["digest"]=="sha256:"+sha(fresh)
        assert build_run["head_sha"]==build_job["head_sha"]==build_helper["sha"]=="79d73e9170681838342026eaca3f111929c739b1"
        assert build_run["conclusion"]==build_job["conclusion"]=="success" and build_job["run_id"]==build_run["id"]==artifact["workflow_run"]["id"]
        assert build_helper["tree"]["sha"]=="f7bd95f72b77faf20d419b7a49da14e8e32a1341" and build_helper["parents"][0]["sha"]==build_src["sha"]=="d55de736fbfe953dd08545937e8ac6243c4eaf86"
        assert build_src["tree"]["sha"]=="93c43269c3bad391630c75f351c78b0f9f8d1b44"
        rfile=f.read("npm/web-package-report.json")
        assert z.read("npm-web-package-report.json")==rfile and sha(rfile)=="7ad3ff60fc2a33ea046de2eff1446a620a0ee55936b07541eb49a1cc7988b852"
        report=json.loads(rfile);npm=f.read("npm/tria-rs-web-1.0.0.tgz")
        assert len(npm)==2426319 and sha(npm)==report["archiveSha256"]=="e1f6cc2ad9b1a134519dae8f8243911c184d24f5805e6e9165e471758b20521e"
        with tarfile.open(fileobj=io.BytesIO(npm),mode="r:gz")as t:
            ms=t.getmembers();assert len(ms)==65
            files={}
            for x in ms:
                assert x.isfile()and x.name.startswith("package/")and x.name==PurePosixPath(x.name).as_posix()and ".."not in PurePosixPath(x.name).parts
                n=x.name.removeprefix("package/");assert n not in files;files[n]=t.extractfile(x).read()
        inventory={n:[len(v),sha(v)]for n,v in files.items()}
        assert inventory=={x["path"]:[x["bytes"],x["sha256"]]for x in report["files"]}and len(inventory)==65 and sum(len(b)for b in files.values())==report["unpackedBytes"]
        pre=json.loads(z.read("installed-member-receipt.json"));post=json.loads(z.read("post-installed-member-receipt.json"))
        assert pre["packageMembers"]==inventory and pre["members"]==post["members"]==65 and pre["exactAllBytes"]is post["exactAllBytes"]is True and pre["archiveSha256"]==post["archiveSha256"]==sha(npm)
        assert z.read("fresh-binding-before.log")==z.read("fresh-binding-after.log")
        binding=json.loads(files["wasm/BUILD_BINDING.json"])
        assert len(binding["inputs"]["files"])==208 and len(binding["outputs"])==11 and binding["inputs"]["sha256"]=="47ec9dcb6d391851d61045ad5f1c570b7940813def47ac6318d985382c7c4dbf"
        assert sha(files["wasm/BUILD_BINDING.json"])=="085b32975d3772aed7dd4a85f03a1f1c788c226fc32ee7af1ffe9f58fa2257e0"
        for n,h in binding["outputs"].items():assert inventory[n.removeprefix("packages/tria-web/")][1]==h==sha(f.read(n.removeprefix("packages/tria-web/")))
        assert inventory["wasm/tria_wasm_bg.wasm"]==[1538377,"577befb04d307b1da0beec97ea13bab7d82e21f66925e2615eed71316f48b389"]
        assert inventory["wasm/tria_wasm_gpu_bg.wasm"]==[4696459,"576380640aebba194e2e91d8526268d26ec850b5d947a7d40fccf9e93e421905"]
        transport=files["src/asset-transport.ts"];assert hashlib.sha1(b"blob "+str(len(transport)).encode()+b"\0"+transport).hexdigest()=="f795347482a6d43af4bc4cd0b3418a5219e34e6e"
        assert b"this.chargeDependency(bytes.byteLength, bytes.byteLength);\n      this.emit(\"dependencies\", uri);\n      return bytes;"in transport
        # Exact public import and raw ABI adapter inverse.
        orig=z.read("r39-custom-resolver-buffer-ownership.test.original.mjs");adapted=z.read("r39-custom-resolver-buffer-ownership.test.installed.mjs")
        assert len(orig)==11013 and sha(orig)=="fb80146ea4513332d4b4163c0a46217ba6f6a1964b2c775ccf25d8ec30e1e39f"
        pairs=[(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),(b'"../wasm/tria_wasm_gpu.js"',b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
               (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
        expected=orig
        for a,b in pairs:assert expected.count(a)==1 and b not in expected;expected=expected.replace(a,b)
        assert expected==adapted and len(adapted)==11040 and sha(adapted)=="c42db62edb615731baec157d988ee8b6c557ee72864ade04282d6e277984c063"
        for a,b in reversed(pairs):assert expected.count(b)==1 and a not in expected;expected=expected.replace(b,a)
        assert expected==orig and [i+1 for i,(a,b)in enumerate(zip(orig.splitlines(),adapted.splitlines()))if a!=b]==[8,9,13]
        ar=json.loads(z.read("installed-adaptation.json"));pin=ar["test"]
        assert ar["inverseExact"]is True and pin=={"path":"packages/tria-web/test/r39-custom-resolver-buffer-ownership.test.mjs","guard":"scripts/verify-r39-custom-resolver-buffer-ownership.py","changedLines":[8,9,13],"sourceBytes":len(orig),"sourceSha256":sha(orig),"adaptedBytes":len(adapted),"adaptedSha256":sha(adapted),"inverseExact":True,"pairs":[[a.decode(),b.decode()]for a,b in pairs],"inputHashes":["916b56ccae8c5fb1d487f04ce5b615e9e2548347c900307ac75d7553d031efed","d641a8eb392fc8779894f486f63c6081e4357c51849d37290f83247e9e794bc7"]}
        exports=json.loads(files["package.json"])["exports"];assert exports["./gpu"]["import"]=="./dist/gpu.js"and exports["./wasm/*"]=="./wasm/*"
        guard=GUARD_BYTES
        assert len(guard)==14068 and sha(guard)=="d6949987e464a1a673d180946d33329c6dbfa2186894a4ed397393f95cca009a"
        ns={"__name__":"known_r39_resolver_guard"};exec(compile(guard,"<known-r39-resolver-guard>","exec"),ns)
        logs=z.read("resolver-buffer.log");rc=int(z.read("resolver-buffer-exit.txt"));assert rc==1
        actual=ns["classify"](logs.decode(),rc);r=json.loads(z.read("resolver-buffer-receipt.json"))
        assert r=={"schema":1,**actual,"logSha256":sha(logs)} and int(z.read("resolver-buffer-guard-exit.txt"))==0
        assert r["classificationVerified"]is True and (r["classification"],r["targetPass"],r["originalExit"])==("confirmed_guarded_red",False,1)
        assert r["actualPositiveTests"]==3 and r["actualTargetTests"]==1
        reference=r["witnesses"][1]["reference"];target=r["witnesses"][1]["target"];budget=r["witnesses"][3]
        assert reference["observed"]["rgba"]=="2907c675e42b76f8b7c3ee0898ecb6a4e00909aac3000ed71be1b375cd5f1fe6" and reference["observed"]["scene"]=="75112384971908f00ad50390f9bb8aaeea0145045b5377abcd8a777b64c76374" and reference["observed"]["picks"]==[1,2] and reference["observed"]["nonblank"]==256
        assert target["observed"]["rgba"]=="e6ee99d3564460ea3256b0c841f37b9197506189c450f2a544656f1cc174f474" and target["observed"]["scene"]=="9650fa05d9bba552209d2932fa6573fc44f4a9124b09dfb0369147c694ac82be" and target["observed"]["picks"]==[None,1] and target["observed"]["nonblank"]==128
        assert budget["before"]["rgba"]==budget["after"]["rgba"]=="b86cdfc6dbfa3b9344ccf675a8ba0f075db192d2a9eea9647268b1d779d38700" and budget["before"]["scene"]==budget["after"]["scene"]=="0d807d457d7edd1c285cdcef76286b03bb9371d3e5aa96fc7d9218af478b0653"
        print(json.dumps({"schema":1,"verified":True,"scope":"Independent actual installed R38 custom resolver returned-buffer observable alias witness. Exact test-only R39 source; no product rerun or claim of previously explicit snapshot guarantee.","workflowRun":51700362327,"job":159820023566,"artifact":17815390741,"archiveBytes":len(raw),"archiveSha256":sha(raw),"archiveEntries":len(zm)+1,"manifestRows":len(zm),"freshEntries":len(fm)+1,"npmMembers":65,"npmArchiveSha256":sha(npm),"bindingInputs":208,"bindingOutputs":11,"originalTestSha256":sha(orig),"adaptedTestSha256":sha(adapted),"inverseExact":True,"guardSha256":sha(guard),"receiptSha256":sha(z.read("resolver-buffer-receipt.json")),"originalExit":rc,"actual":r},indent=2))
if __name__=="__main__":
    GUARD_BYTES=sys.stdin.read().encode()
    main(*sys.argv[1:])

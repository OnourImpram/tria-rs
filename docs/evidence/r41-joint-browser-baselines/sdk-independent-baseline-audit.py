#!/usr/bin/env python3
"""Parser-only independent audit of R41 original joint archive and SDK lanes.
Usage: script ORIGINAL_R41.zip PRIOR_FRESH_R40.zip FIXTURE ORIGINAL_GUARD CORRECTED_GUARD PROVIDER.json
The provider receipt is external workflow/artifact metadata, not a replacement
for actual raw logs. No browser/Node/TypeScript/Tria execution or download.
"""
import base64,hashlib,io,json,re,stat,sys,tarfile,tempfile,types,zipfile
from pathlib import Path,PurePosixPath
BASE="f1a6e00d47c88a5ac8b476ac9e2e0ef4707595a9";BASE_TREE="aebc9276aad0ab4cf0e75bda904a1238936015f0"
COMMON="cc4b0416584433fa969c2c157b7c2186e0380450";COMMON_TREE="6fc0072e637a23d0b6cca0f9b419d14191c4d7ba"
HELPER="178e529d4c2c0c54bf96f45570141888c5baa51e";RUN=51723206495;JOB=159894575491
PRIOR_SHA="c94cb25ed6bee875bfe6ee76c4e839df98a48c1877785d8dedbe299be990097a"
NPM_SHA="e743e641a575b38215aba157d3c839aae2cd02f7ff0be4ac03a9d827f9bc7727"
REPORT_SHA="0cbbeba174c06bb76796952fa8bed9a0204e7ddd70d2b644ca0c3329e4c7b365"
BIND_SHA="a9dd24518d1feab25468dffc14f1019b7d805fb1a970456cdc9a7419aaac3977"
INPUT_SHA="c29567d1746da38da5e914ddbe5d3b65a2e1049768c15f15dfab1077d077fd63"
CPU_SHA="72881aadce7522c65d67d54b7ba86c5a9be51a5bac2bf4c0863dabc721f251fe"
GPU_SHA="d81de271f7b13b721a9d45915c7615b9b5951a823c2a78cefebc4fe80e7934a5"
FIX_SHA="c43dece92ee56d9ff65f3d7456203fdc7f103ec5efeb8c07a8bf5112e5e50f1a"
GUARD_SHA="40b0db33496bfb05d1c940e23e8598b0099846cfe3144f763f5e1d3387c5ca38"
def sha(b):return hashlib.sha256(b).hexdigest()
def git(b):return hashlib.sha1(f"blob {len(b)}\x00".encode()+b).hexdigest()
def need(v,why):
    if not v:raise AssertionError(why)
def load(b):return json.loads(b,parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def safe(n):return n==PurePosixPath(n).as_posix() and not n.startswith("/") and ".."not in n.split("/") and "\\"not in n
def archive(raw):
    z=zipfile.ZipFile(io.BytesIO(raw));names=z.namelist()
    need(len(names)==len(set(names)) and all(safe(n)for n in names)and all(not i.is_dir()and not stat.S_ISLNK(i.external_attr>>16)for i in z.infolist()),"exact unique safe original ZIP files")
    need(z.testzip()is None,"full ZIP CRC")
    out={n:z.read(n)for n in names}
    rows={}
    for line in out["SHA256SUMS"].decode().splitlines():
        m=re.fullmatch(r"([0-9a-f]{64})  (?:\./)?(.+)",line);need(m is not None,"complete SHA256SUMS")
        n=m[2];need(safe(n)and n not in rows,"unique manifest path");rows[n]=m[1]
    need(set(rows)==set(out)-{"SHA256SUMS"}and all(sha(out[n])==h for n,h in rows.items()),"every archive manifest row independently matches actual bytes")
    return out,dict(files=len(out),manifestFiles=len(rows),manifestSha256=sha(out["SHA256SUMS"]),allExact=True)
def prior_fresh(p):
    raw=p.read_bytes();need(len(raw)==5001634 and sha(raw)==PRIOR_SHA,"exact accepted original fresh archive")
    files,inv=archive(raw);need(inv["files"]==239 and inv["manifestFiles"]==238 and inv["manifestSha256"]=="07442de0e1337165e29080005368db4e3af42483f6b95fbb10af6fa5eebb43c6","exact accepted manifest")
    tar=files["npm/tria-rs-web-1.0.0.tgz"];report_raw=files["npm/web-package-report.json"]
    need(len(tar)==2431698 and sha(tar)==NPM_SHA and sha(report_raw)==REPORT_SHA,"exact accepted npm tar/report")
    report=load(report_raw);need(report["archiveSha256"]==NPM_SHA and report["archiveBytes"]==len(tar) and report["unpackedBytes"]==7535399,"exact npm declaration")
    package={}
    with tarfile.open(fileobj=io.BytesIO(tar),mode="r:gz")as tf:
        for m in tf.getmembers():
            n=m.name.removeprefix("package/");need(m.isfile()and m.name=="package/"+n and safe(n)and n not in package,"exact safe regular npm member")
            package[n]=tf.extractfile(m).read()
    rows={x["path"]:x for x in report["files"]}
    need(len(rows)==len(report["files"])==len(package)==65 and set(rows)==set(package),"exact npm65 inventory")
    for n,b in package.items():need(rows[n]=={"path":n,"bytes":len(b),"sha256":sha(b)},"exact npm member "+n)
    need(sum(map(len,package.values()))==7535399,"unpacked size")
    binding_raw=package["wasm/BUILD_BINDING.json"];need(sha(binding_raw)==BIND_SHA and binding_raw==files["wasm/BUILD_BINDING.json"],"generated exact binding")
    binding=load(binding_raw);ins=binding["inputs"];outs=binding["outputs"]
    need(binding["schema"]=="tria-build-input-binding-v1"and binding["mode"]=="fresh_build"and ins["sha256"]==INPUT_SHA and len(ins["files"])==208 and len(outs)==11,"fresh binding 208/11")
    need(sha(json.dumps(dict(sorted(ins["files"].items())),separators=(",",":")).encode())==INPUT_SHA,"canonical binding input digest")
    for path,h in outs.items():need(path.startswith("packages/tria-web/")and sha(package[path.removeprefix("packages/tria-web/")])==h,"11 exact bound outputs")
    need(sha(package["wasm/tria_wasm_bg.wasm"])==CPU_SHA and sha(package["wasm/tria_wasm_gpu_bg.wasm"])==GPU_SHA,"both independent modules")
    # Existing package truly lacks the proposed API, including emitted class
    # declaration. This source/ABI fact complements actual runtime/types, not
    # an alternative to either execution receipt.
    body=package["dist/engine.js"].decode().split("class Geometries",1)[1].split("const TEXTURE_KEYS",1)[0]
    declaration=package["dist/engine.d.ts"].decode().split("class Geometries",1)[1].split("export declare class Textures",1)[0]
    need(not re.search(r"\bedges\s*\(",body)and not re.search(r"\bedges\s*\(",declaration),"actual accepted emitted method and declaration absence")
    return files,package,report,{**inv,"archiveBytes":len(raw),"archiveSha256":sha(raw),"npmBytes":len(tar),"npmSha256":sha(tar),"npmReportSha256":sha(report_raw),"members":65,"bindingInputs":208,"bindingOutputs":11,"bindingSha256":BIND_SHA}
def adaptation(src):
    pairs=[(b'"../src/index.ts"',b'"@tria-rs/web"'),(b'"../src/gpu.ts"',b'"@tria-rs/web/gpu"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))')]
    a=src
    for x,y in pairs:need(a.count(x)==1 and a.count(y)==0,"exact four source anchors");a=a.replace(x,y)
    back=a
    for x,y in reversed(pairs):need(back.count(y)==1,"unique inverse anchors");back=back.replace(y,x)
    need(back==src and len(a)==11492 and sha(a)=="2739e8a04ab68a04c73a647b888a2e54e2cf5049ae435833b495eccd2cde990a","reversible installed adaptation")
    return dict(source=sha(src),adapted=sha(a),inverseExact=True,literalReplacements=4)
def main(args):
    jp,fp,fixture,guard,corrected_guard,provider=map(Path,args)
    meta=load(provider.read_bytes())
    need(meta["run"]==RUN and meta["job"]==JOB and meta["head"]==HELPER and meta["attempt"]==1,"exact actual provider workflow")
    raw=jp.read_bytes();need(len(raw)==meta["bytes"]and sha(raw)==meta["sha256"],"exact provider original shared artifact")
    files,inv=archive(raw)
    f,pkg,report,prior=prior_fresh(fp)
    for n,src in (("npm-package-report.json","npm/web-package-report.json"),("BUILD_BINDING.json","wasm/BUILD_BINDING.json"),("SOURCES.sha256","wasm/SOURCES.sha256")):need(files[n]==f[src],"same exact accepted producer record "+n)
    receipt=load(files["input-receipt.json"])
    expected={"boundCommit":BASE,"boundTree":BASE_TREE,"buildSourceCommit":"42b72ee86f9f196d18907980d4de66056026e03c","buildSourceTree":"f959b0595333e811af9968dfc07052afda35e2da","buildRunHead":"aed21f77f92d67c2e9e47584dc682fc06a76712a","buildRunId":51714735741,"buildJobId":159866950292,"artifactId":17820588441,"artifactSha256":PRIOR_SHA,"npmFiles":65,"npmArchiveSha256":NPM_SHA,"bindingSha256":BIND_SHA,"bindingInputSha256":INPUT_SHA,"archiveManifestFiles":238,"freshBuildReceipt":True,"recompiledInThisJob":False}
    need(all(receipt.get(k)==v for k,v in expected.items()),"exact actual accepted package provenance")
    build=load(files["build-artifact.json"]);need(build["id"]==17820588441 and build["size_in_bytes"]==5001634 and build["digest"]=="sha256:"+PRIOR_SHA,"exact immutable producer artifact record")
    workflow=files["workflow.txt"].decode();need(f"workflow_head={HELPER}\n"in workflow and f"workflow_run={RUN}\n"in workflow and "workflow_attempt=1\n"in workflow,"actual sole joint diagnostic identity")
    lineage=files["r41-helper-source.txt"].decode().splitlines();need(len(lineage)==5 and lineage[0]==HELPER and re.fullmatch("[0-9a-f]{40}",lineage[1])and lineage[2:]==[COMMON,COMMON_TREE,BASE],"exact no-source-mutation common ancestry")
    need(files["r41-helper-paths.txt"].decode().splitlines()==[".github/workflows/ci.yml",".github/workflows/r41-joint-browser-baselines.yml"],"only temporary helper paths")
    pins={}
    for line in files["r41-test-pins.tsv"].decode().splitlines():
        mode,blob,digest,size,path=line.split("\t");need(mode=="100644"and path not in pins and safe(path),"exact unique test-only source pin");pins[path]=(blob,digest,int(size))
    need(len(pins)==21 and sorted(pins)==files["r41-test-paths.txt"].decode().splitlines(),"exact 21 test-only additions")
    s=fixture.read_bytes();g=guard.read_bytes();g2=corrected_guard.read_bytes()
    need(sha(g2)=="cd238856286c471d9845d807bf714a30da07e71a13199d1deae974b80344eabf","exact parser-only corrected guard")
    for path,b,expected_sha in (("packages/tria-web/test/r41-geometry-edges.test.mjs",s,FIX_SHA),("scripts/verify-r41-geometry-edges.py",g,GUARD_SHA)):
        need(sha(b)==expected_sha and pins[path]==(git(b),sha(b),len(b)),"exact original owner test/guard bytes")
    need(load(files["edges-adapter.json"])==adaptation(s),"independent installed fixture reverse equality")
    post=load(files["r41-package-post.json"]);need(post==dict(count=65,allExact=True,members=report["files"]),"every actual installed package member retained post-run")
    # Original guard fails strictly due to Node TAP framing, not lost bytes.
    old=types.ModuleType("r41_original_guard");exec(compile(g,"r41-original-geometry-edges-guard.py","exec"),old.__dict__)
    module=types.ModuleType("r41_guard");exec(compile(g2,"r41-corrected-geometry-edges-guard.py","exec"),module.__dict__)
    log=files["edges.log"];rrc=int(files["edges-exit.txt"])
    need(len(log)==230958 and sha(log)=="65e852f0a9cff39f3ba9680bf825123543c6ac3cd6eb11946aedeac2f1dfcb82","exact original uninterrupted raw log")
    original={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
    try:original.update(old.runtime(log.decode(),rrc),logSha256=sha(log))
    except Exception as x:original["error"]=str(x)or type(x).__name__
    need(files["edges-receipt.json"]==old.jsonbytes(original) and original["classification"]=="inconclusive"
        and original["error"]=="Unterminated string starting at: line 1 column 46075 (char 46074)","byte-exact original guard-only inconclusive receipt")
    # Independently strip precisely the two observed inserted TAP comment
    # framing delimiters. No omitted, guessed, padded, or reordered data.
    physical=log.decode().splitlines();logical=[];folds=[]
    for i,line in enumerate(physical):
        if line.startswith("# ")and not line.startswith(old.PREFIX) and logical and logical[-1].startswith(old.PREFIX) and len(logical[-1].encode())==65538:
            prev=logical.pop();joined=prev+line[2:]
            row=load(joined[len(old.PREFIX):].encode());need(row["case"]=="manual","actual manual full raw witness")
            folds.append(dict(line=i+1,previousBytes=len(prev.encode()),continuationBytes=len(line.encode()),entry=row["entry"],joinedSha256=sha(joined.encode())))
            logical.append(joined)
        else:logical.append(line)
    normalized=("\n".join(logical)+"\n").encode()
    need([(v["line"],v["previousBytes"],v["continuationBytes"],v["entry"])for v in folds]==[(3,65538,3100,"base"),(6,65538,3108,"asset-module")],"only two exact TAP continuations")
    old_normalized=old.runtime(normalized.decode(),rrc);new_direct=module.runtime(log.decode(),rrc)
    need(old_normalized==new_direct and new_direct["classification"]=="confirmed_guarded_red"and new_direct["fullRgbaBuffers"]==10,"old oracle unchanged over complete recovered raw")
    rr={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False}
    rr.update(new_direct,logSha256=sha(log))
    # Hosted guard step stopped before creating independent types receipt;
    # actual original compiler runner still completed all six cases.
    need("edges-types-receipt.json"not in files,"preserve skipped independent hosted type guard precisely")
    compiler_files={n.removeprefix("edges-types/"):b for n,b in files.items()if n.startswith("edges-types/")}
    need(len(compiler_files)==29,"complete actual compiler logs and configs")
    with tempfile.TemporaryDirectory()as tmp:
        dst=Path(tmp)
        for n,b in compiler_files.items():need(safe(n)and "/"not in n,"safe compiler evidence");(dst/n).write_bytes(b)
        trc=int(files["edges-types-exit.txt"]);result=module.types(dst)
        need(trc==1 and result["classification"]=="confirmed_guarded_red" and result==old.types(dst),"same exact six-case compiler oracle on both guard versions")
        tr={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False};tr.update(result,originalExit=trc)
    runner={"schema":1,"classification":"inconclusive","classificationVerified":False,"targetPass":False};runner.update(result)
    need(compiler_files["run-summary.json"]==module.jsonbytes(runner) and files["edges-types.log"]==compiler_files["run-summary.json"],"actual type runner receipt reproduced byte-identically")
    return dict(schema=1,scope="Parser-only independent actual R41 SDK baseline receipts, prior exact package; no repeated runtime, compiler or browser. Prior absent additive method, not a regression claim.",
        provider=meta,jointArchive={**inv,"bytes":len(raw),"sha256":sha(raw)},priorFresh=prior,common=COMMON,commonTree=COMMON_TREE,
        sourcePins=21,fixture=FIX_SHA,originalGuard=GUARD_SHA,correctedGuard=sha(g2),adapter=adaptation(s),packagePostMembers=65,
        originalRuntimeGuard=original,originalRuntimeReceiptSha256=sha(files["edges-receipt.json"]),originalIndependentTypesGuard="skipped after runtime parser framing failure",
        framing=dict(originalLogSha256=sha(log),originalBytes=len(log),normalizedSha256=sha(normalized),normalizedBytes=len(normalized),folds=folds,unchangedOriginalOracleMatchesCorrectedDirect=True),
        runtime=rr,types=tr,independentReceiptHashes={"runtime":sha(module.jsonbytes(rr)),"types":sha(module.jsonbytes(tr)),"originalTypeRunner":sha(compiler_files["run-summary.json"])},allExact=True)

if __name__=="__main__":
    try:result=main(sys.argv[1:]);print(json.dumps(result,indent=2));sys.exit(0 if result["allExact"]else 1)
    except Exception as e:print(json.dumps({"allExact":False,"error":str(e)or type(e).__name__},indent=2));raise

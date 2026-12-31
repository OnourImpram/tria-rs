#!/usr/bin/env python3
"""R101 isolated corrected CPU proof, compared against original old bytes."""
import hashlib,json,os,re,stat,subprocess,sys,zipfile
from pathlib import Path
BASE="04604566bb3818e2dc8721cf27d21734ddabc000"
TREE="067aa0537c9001a71e2251ed8ae2c8a498906c2a"
PROOF_TREE="cbd7e4d5dd02ea919f71b29dfa51305068cf4d8e"
RASTER="crates/tria-render/src/raster.rs"
FIXTURE="crates/tria-render/src/r101_static_rest_stream_tests.rs"
DOC="docs/CPU_STATIC_REST_STREAM.md"
EXPECTED={
 RASTER:"ee560f0171efff32da3f5b5273cd937efbb9d3a2b250f25f0e442833b645fba3",
 FIXTURE:"d383e8ae19a50ce83fddec7cf8320607a761f36ca4262e2e2bab98db1d797752",
 DOC:"3973a69fe4caefd992f9dcbb761069f6250237788589f23851014ddf4f79fce1",
 "crates/tria-render/src/frame.rs":"80bc024c03db59de77f047648b6f3396a337ed709610db1396fe0f1a5022df78",
 "crates/tria-render/src/bands.rs":"c2c51144e1f4cdd040c82772fc6e94ee9eaba0bf23d594f1c4e63da796ca6ea9",
 "crates/tria-render/src/software.rs":"e83f4d25d86c95edb4e23080487d34129860c68a385f3cfcee1b755d506e87e0",
 "crates/tria-geometry/src/mesh.rs":"abc1cf4660d390093426372521a09965303e35911422d6a82132465ce052e453",
 "crates/tria-render/tests/r98_static_frustum_support/mod.rs":"7dc35b9b11710c79a050a546c18c49ac9936e0e7268312ac43a59233e94a1f02",
 "crates/tria-render/tests/r98_static_frustum_support/dense.rs":"0653115d116809f88a7a98655e8e44892d4aad6d7936cde40744aeee6dac9482",
}
OLD_ZIP={"bytes":94321,"sha256":"9de36fdfbb6b15ee19a063e16cf3aea28721b493fe53a1584be7b0e78918a78c"}
OLD_HOST="800eeeb660e0c1d19b29ad6135836a70e3d25a29"
OLD_LANE="94c73241cc89416aba0146ac4cd2649db944c2ec"
OLD_TREE="b0a8d56533431a3dd9cf86da320a79cb76757bac"
TESTS={"r101_rest_stream_actual_work","r101_rest_stream_error_controls","r101_rest_stream_historical_positive_controls"}
HISTORY={"all-culled","boundary-uncertain","perspective-cross","unreferenced-bounds","posed","styled","transparent","outline-global","shadow-global","jitter-global","lit"}
ERRORS={"early-transform","late-transform","invalid-camera"}
WORKERS={0,1,4,17}
# actual Vecs, tuples, capacity, requests, tuple bytes, draws, corners
DESIRED={
 "dense":(0,0,0,0,0,1,66049),
 "shared":(0,0,0,0,0,12,199692),
 "fallback":(6,24,24,24,960,6,24),
 "mixed":(0,0,0,0,0,6,24),
}
OLD={
 "dense":(1,66049,66049,66049,2641960,1,66049),
 "shared":(12,199692,199692,199692,7987680,12,199692),
 "fallback":(6,24,24,24,960,6,24),
 "mixed":(6,24,24,24,960,6,24),
}
SIZES={"dense":(128,128),"shared":(256,192),"fallback":(96,64),"mixed":(128,128),
       **{"history-"+n:(64,64) for n in HISTORY},**{"error-"+n:(64,64) for n in ERRORS}}
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(b):return {"bytes":len(b),"sha256":sha(b)}
def rec(p):return pin(p.read_bytes())
def git(repo,*args):return subprocess.check_output(["git","-C",str(repo),*args])
def txt(repo,*args):return git(repo,*args).decode().strip()
def dump(p,obj):p.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
def source(repo,out):
    assert txt(repo,"rev-parse",BASE+"^{tree}")==TREE
    head=txt(repo,"rev-parse","HEAD");tree=txt(repo,"rev-parse","HEAD^{tree}")
    assert tree==PROOF_TREE
    assert txt(repo,"show","-s","--format=%P","HEAD").split()==[BASE]
    assert not txt(repo,"status","--porcelain","--untracked-files=all")
    assert set(txt(repo,"diff","--name-only",BASE,head).splitlines())=={RASTER,FIXTURE,DOC}
    files={}
    for name,h in sorted(EXPECTED.items()):
        b=(repo/name).read_bytes()
        assert sha(b)==h and b==git(repo,"show",head+":"+name),name
        files[name]={**pin(b),"gitBlob":txt(repo,"rev-parse","HEAD:"+name)}
    obj={"base":BASE,"baseTree":TREE,"proofCommit":head,"proofTree":tree,"soleParent":BASE,
         "sourceFiles":files,"hostCommit":os.getenv("GITHUB_SHA"),"hostRef":os.getenv("GITHUB_REF"),
         "scope":"actual corrected ordinary CPU source, test-only work observer; no elapsed/RSS/physical GPU claim"}
    dump(out/"source.json",obj)
    print("R101_REST_CORRECTED_SOURCE",json.dumps(obj,sort_keys=True),flush=True)
    return obj
def commands(repo,out,name,argv,extra):
    env={**os.environ,"CARGO_TERM_COLOR":"never"}
    for k in ("TRIA_R101_REST_STREAM_EXPECT_OLD","TRIA_R101_REST_STREAM_RAW"):env.pop(k,None)
    env.update(extra)
    print("R101_REST_CORRECTED_COMMAND",name,json.dumps(argv),json.dumps(extra,sort_keys=True),flush=True)
    p=subprocess.run(argv,cwd=repo,env=env,capture_output=True)
    (out/(name+".stdout")).write_bytes(p.stdout);(out/(name+".stderr")).write_bytes(p.stderr)
    (out/(name+".exit")).write_text(str(p.returncode)+"\n")
    row={"argv":argv,"env":extra,"exit":p.returncode,"stdout":pin(p.stdout),"stderr":pin(p.stderr)}
    dump(out/(name+".json"),row)
    print(p.stdout.decode(errors="replace"),end="",flush=True);print(p.stderr.decode(errors="replace"),end="",flush=True)
    print("R101_REST_CORRECTED_EXIT",name,p.returncode,flush=True)
    return p,row
def actual_work(s,expected):
    pat=r"R101_REST_WORK case=([a-z]+) workers=(\d+) actual_vecs=(\d+) actual_tuples=(\d+) actual_capacity=(\d+) requested_tuples=(\d+) logical_requested_bytes=(\d+) prepared_draws=(\d+) prepared_corners=(\d+)"
    result={}
    for n,w,*v in re.findall(pat,s):
        w=int(w);v=tuple(map(int,v))
        assert n in expected and w in WORKERS and (n,w) not in result
        if n=="fallback" and expected is DESIRED:
            # Vec may choose a greater real capacity than the request;
            # retain the exact allocation count, tuples and request.
            assert v[2]>=v[1] and v[:2]+v[3:]==expected[n][:2]+expected[n][3:]
        else:assert v==expected[n],(n,w,v,expected[n])
        result[(n,w)]={"case":n,"workers":w,"actualVecs":v[0],"actualTuples":v[1],
                       "actualCapacity":v[2],"requestedTuples":v[3],"logicalRequestedBytes":v[4],
                       "preparedDraws":v[5],"preparedCorners":v[6]}
    assert set(result)=={(n,w) for n in expected for w in WORKERS}
    return [result[k] for k in sorted(result)]
def positive(p):
    assert p.returncode==0
    s=p.stdout.decode();e=p.stderr.decode()
    assert re.findall(r"(?m)^running (\d+) tests$",s)==["3"]
    names=re.findall(r"(?m)^test raster::r101_static_rest_stream_tests::(r101_rest_stream_[a-z_]+) \.\.\. ",s)
    assert len(names)==3 and set(names)==TESTS
    assert re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;",s)==[("3","0","0")]
    assert s.count("R101_REST_WORK_COMPLETE old_expected=false")==1
    assert "panicked at " not in s+e and "R101_REST_STREAM_REQUIRED" not in s+e
    assert set(re.findall(r"R101_REST_HISTORY case=([a-z-]+) worker_bits_exact=true analytic=true",s))==HISTORY
    assert len(re.findall(r"R101_REST_HISTORY case=",s))==len(HISTORY)
    assert set(re.findall(r"R101_REST_ERROR case=([a-z-]+) error_and_partial_attachments_exact=true",s))==ERRORS
    assert len(re.findall(r"R101_REST_ERROR case=",s))==len(ERRORS)
    return actual_work(s,DESIRED)
def raw_inventory():
    r={f"{name}-w{w}.{ext}":a*b*4 for name,(a,b) in SIZES.items() for w in (1,4) for ext in ("depth","rgba")}
    r.update({f"corners-mixed-w{w}.bits":2184 for w in (1,4)})
    assert len(r)==74
    return r
def open_original(path,out):
    assert rec(path)==OLD_ZIP
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();assert len(infos)==171 and len({i.filename for i in infos})==171 and z.testzip() is None
        assert all(not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16) and ".." not in Path(i.filename).parts and not i.filename.startswith("/") for i in infos)
        files={i.filename:z.read(i) for i in infos}
    assert sum(map(len,files.values()))==4768399
    manifest={}
    for line in files["SHA256SUMS"].decode().splitlines():
        h,name=line.split("  ./");assert name not in manifest;manifest[name]=h
    assert manifest=={n:sha(b) for n,b in files.items() if n!="SHA256SUMS"}
    s=json.loads(files["source.json"])
    assert (s["base"],s["soleParent"],s["baseTree"],s["hostCommit"],s["proofCommit"],s["proofTree"])==(BASE,BASE,TREE,OLD_HOST,OLD_LANE,OLD_TREE)
    v=json.loads(files["verification.json"])
    assert v["source"]==s and v["actualOldWitness"] and v["actualNamedDesiredRed"] and v["identicalWorkerAndProfileRawFiles"]==74
    raws={};reports={}
    inventory=raw_inventory()
    for profile in ("debug","release"):
        prefix=profile+"/raw/"
        old_work=actual_work(files[profile+"/positive.stdout"].decode(),OLD)
        assert old_work==actual_work(files[profile+"/desired-red.stdout"].decode(),OLD)
        assert files[profile+"/positive.exit"]==b"0\n" and files[profile+"/desired-red.exit"]==b"101\n"
        assert files[profile+"/desired-red.stderr"].count(b"R101_REST_STREAM_REQUIRED")==1
        rr={n.removeprefix(prefix):b for n,b in files.items() if n.startswith(prefix)}
        assert set(rr)==set(inventory) and all(len(rr[n])==size for n,size in inventory.items())
        assert v["profiles"][profile]["raw"]=={n:pin(b) for n,b in rr.items()}
        raws[profile]=rr;reports[profile]=old_work
    assert raws["debug"]==raws["release"]
    dump(out/"old-source.json",{"artifact":18301672475,"run":52897759391,"job":163764918748,"original":OLD_ZIP,"source":s,
                                "ledger":pin(files["SHA256SUMS"]),"rawEachProfile":{n:pin(b) for n,b in raws["debug"].items()}})
    return raws,reports
def compare(raw,old):
    inventory=raw_inventory()
    entries=list(raw.iterdir())
    assert all(p.is_file() and not p.is_symlink() for p in entries)
    assert {p.name for p in entries}==set(inventory)
    report={}
    for name,size in inventory.items():
        b=(raw/name).read_bytes();assert len(b)==size and b==old[name],"old actual attachment mismatch "+name
        report[name]=pin(b)
    return report
def main():
    if len(sys.argv)!=4:raise SystemExit("usage: run-corrected.py LANE FRESH_EVIDENCE ORIGINAL_OLD_ZIP")
    repo,out,old_path=(Path(x).resolve() for x in sys.argv[1:])
    out.mkdir(parents=True,exist_ok=False)
    summaries={}
    try:
        meta=source(repo,out)
        old,old_work=open_original(old_path,out)
        tool,_=commands(repo,out,"rustc-version",["rustc","-Vv"],{})
        assert tool.returncode==0
        for profile in ("debug","release"):
            folder=out/profile;folder.mkdir();raw=folder/"raw";raw.mkdir()
            argv=["cargo","test","--locked","-p","tria-render","--lib"]
            if profile=="release":argv+=["--release"]
            p,row=commands(repo,folder,"desired",argv+["r101_rest_stream_","--","--nocapture","--test-threads=1"],{"TRIA_R101_REST_STREAM_RAW":str(raw)})
            work=positive(p)
            for a,b in zip(work,old_work[profile]):
                assert (a["case"],a["workers"],a["preparedDraws"],a["preparedCorners"])==(b["case"],b["workers"],b["preparedDraws"],b["preparedCorners"])
                if a["case"]=="fallback":assert a==b
            raw_reports=compare(raw,old[profile])
            summaries[profile]={"command":row,"actualTestsPassed":3,"actualWork":work,"oldWork":old_work[profile],"raw":raw_reports,"actualBitExactOldAttachments":74}
        assert summaries["debug"]["raw"]==summaries["release"]["raw"]
        assert summaries["debug"]["actualWork"]==summaries["release"]["actualWork"]
        assert not txt(repo,"status","--porcelain","--untracked-files=no")
        dump(out/"verification.json",{"classification":"strict_corrected_cpu_actual","source":meta,"originalOldArtifact":OLD_ZIP,"profiles":summaries,
            "actualPositiveTests":6,"identicalOldRawFilesAcrossProfiles":148,"scope":"actual explicit Vec/tuple requests and exact attachments; no timing/RSS claim"})
        print("R101_REST_CORRECTED_VERIFIED profiles=2 actual_tests=6 old_raw_equal=148 fallback_preserved=true",flush=True)
    except Exception as e:
        dump(out/"integrity-error.json",{"type":type(e).__name__,"message":str(e),"finishedProfiles":list(summaries)})
        raise
    finally:
        ledger=out/"SHA256SUMS"
        ledger.write_text("".join(f"{sha(p.read_bytes())}  ./{p.relative_to(out).as_posix()}\n" for p in sorted(out.rglob("*")) if p.is_file() and p!=ledger))
if __name__=="__main__":main()

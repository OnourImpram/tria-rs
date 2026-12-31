#!/usr/bin/env python3
"""R101 V2 narrow lint-fixture proof on the actual committed source, no build/package mutation."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path
V1="a6797cff1a262e7023f34a30f41a503abf89a98f"
V1_TREE="a15229701d7d7c811144a81a5c7f425af7fa4aa1"
CORE_PATCH_PINS={
 "crates/tria-render/src/r101_static_rest_stream_tests.rs":"6a4c7692e046415e9870bba204f2589753c4eb798f2429c42658487299ecc232",
 "crates/tria-render/src/r98_static_frustum_tests.rs":"19f4566b78913c376a80178a23e33264a9b06a78e5339ea681b5185bf3b63834",
 "crates/tria-render/tests/r98_static_frustum_support/mod.rs":"b70c94f12900b89f32194e260355f4db5bbcf3fe02147c92978b88feae13ebbe",
 "scripts/check.py":"ba844cfc72dc2eb4a4967c4336fa2da0b7260b6199aa5700239b33b91839c1d4",
 "scripts/test_release_quality.py":"24c98a1b2fc323d174803c1bd11d00f4b5e98cc629f396842b4475f50360116c",
 ".github/workflows/pages.yml":"14d25813e64db85532971f19ed0c401c01ae3c07074ae59e57a54d75c335e0f8",
 "scripts/test_build_pages.py":"5f4154c0787dd6d36bcbac888b26e0cb0431adeb2924fdf79536fd1d75ab8ceb",
 "scripts/r87-studio-local-visibility/verify-visibility-r101.py":"02e48a183b721df9969be467c80b0ca91b6060e928f8e7fb4423f96b340396f0",
}
UNCHANGED={
 "crates/tria-render/src/raster.rs":"ee560f0171efff32da3f5b5273cd937efbb9d3a2b250f25f0e442833b645fba3",
 "crates/tria-render/src/frame.rs":"80bc024c03db59de77f047648b6f3396a337ed709610db1396fe0f1a5022df78",
 "crates/tria-render/src/bands.rs":"c2c51144e1f4cdd040c82772fc6e94ee9eaba0bf23d594f1c4e63da796ca6ea9",
 "crates/tria-render/src/software.rs":"e83f4d25d86c95edb4e23080487d34129860c68a385f3cfcee1b755d506e87e0",
 "crates/tria-geometry/src/mesh.rs":"abc1cf4660d390093426372521a09965303e35911422d6a82132465ce052e453",
 "crates/tria-render/tests/r98_static_frustum_support/dense.rs":"0653115d116809f88a7a98655e8e44892d4aad6d7936cde40744aeee6dac9482",
}
INTEGRATIONS={"crates/tria-render/tests/r98_static_frustum_legacy.rs","crates/tria-render/tests/r98_static_frustum_desired.rs"}
ORIGINAL={"bytes":92882,"sha256":"f2a6c028caa196884cf84be479b8d8b9563a6b313b523d26e47ed450567dcbf8"}
ORIGINAL_RUN=52899567028;ORIGINAL_JOB=163770779682;ORIGINAL_ART=18302986761
COMPACT_SHA="24d750b5dec5fa3e3cdd607a1341ecc39013c564267b73ecdd6c8f78fbe55106"
COMPACT_LEDGER_SHA="67538089612da102dcb1149dfd4de952cafa57297d9a4808393deb9c29ca7d54"
COMPACT_INDEPENDENT_SHA="5d928388a59d6f39e6caf5400cfa022ff164aa674ce796765276c2281c971b29"
OLD_HOST="3e69190aba6c4b7f4f716194c02c7e9ab21fd150"
OLD_PROOF="f86df78f3b8afb74c7d9ae31c8160f6ecb867635"
OLD_TREE="cbd7e4d5dd02ea919f71b29dfa51305068cf4d8e"
TESTS={"r101_rest_stream_actual_work","r101_rest_stream_error_controls","r101_rest_stream_historical_positive_controls"}
HISTORY={"all-culled","boundary-uncertain","perspective-cross","unreferenced-bounds","posed","styled","transparent","outline-global","shadow-global","jitter-global","lit"}
ERRORS={"early-transform","late-transform","invalid-camera"}
WORKERS={0,1,4,17}
DESIRED={"dense":(0,0,0,0,0,1,66049),"shared":(0,0,0,0,0,12,199692),"fallback":(6,24,24,24,960,6,24),"mixed":(0,0,0,0,0,6,24)}
SIZES={"dense":(128,128),"shared":(256,192),"fallback":(96,64),"mixed":(128,128),
       **{"history-"+n:(64,64) for n in HISTORY},**{"error-"+n:(64,64) for n in ERRORS}}
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(b):return {"bytes":len(b),"sha256":sha(b)}
def git(repo,*args):return subprocess.check_output(["git","-C",str(repo),*args])
def txt(repo,*args):return git(repo,*args).decode().strip()
def dump(p,obj):p.write_text(json.dumps(obj,indent=2,sort_keys=True)+"\n")
def source(repo,out,commit,tree):
    assert re.fullmatch("[0-9a-f]{40}",commit) and re.fullmatch("[0-9a-f]{40}",tree)
    assert txt(repo,"rev-parse",V1+"^{tree}")==V1_TREE
    assert txt(repo,"rev-parse","HEAD")==commit and txt(repo,"rev-parse","HEAD^{tree}")==tree
    assert txt(repo,"show","-s","--format=%P",commit).split()==[V1]
    assert not txt(repo,"status","--porcelain","--untracked-files=all")
    changed=set(txt(repo,"diff","--name-only",V1,commit).splitlines())
    assert changed==set(CORE_PATCH_PINS)|{"BUNDLE.json","SHA256SUMS","CHANGELOG.md"},changed
    pins={}
    for name,expected in sorted({**CORE_PATCH_PINS,**UNCHANGED}.items()):
        data=(repo/name).read_bytes();assert sha(data)==expected and data==git(repo,"show",commit+":"+name),name
        pins[name]={**pin(data),"gitBlob":txt(repo,"rev-parse",commit+":"+name)}
    for name in INTEGRATIONS:
        data=(repo/name).read_bytes()
        assert data==git(repo,"show",V1+":"+name)==git(repo,"show",commit+":"+name)
        pins[name]={**pin(data),"gitBlob":txt(repo,"rev-parse",commit+":"+name)}
    obj={"sourceCommit":commit,"sourceTree":tree,"soleParent":V1,"parentTree":V1_TREE,"changedPaths":sorted(changed),"pins":pins,
         "hostCommit":os.getenv("GITHUB_SHA"),"hostRef":os.getenv("GITHUB_REF"),
         "scope":"exact V2 CPU fixture-only strict format/Clippy and targeted R101/R98 actual tests; no Web generated build"}
    dump(out/"source.json",obj)
    print("R101_CPU_STRICT_SOURCE",json.dumps(obj,sort_keys=True),flush=True)
    return obj
def command(repo,folder,name,argv,extra=None):
    env={**os.environ,"CARGO_TERM_COLOR":"never"}
    for k in ("TRIA_R101_REST_STREAM_EXPECT_OLD","TRIA_R101_REST_STREAM_RAW","TRIA_R98_STATIC_FRUSTUM_RAW"):env.pop(k,None)
    extra=extra or {};env.update(extra)
    print("R101_CPU_STRICT_COMMAND",name,json.dumps(argv),json.dumps(extra,sort_keys=True),flush=True)
    p=subprocess.run(argv,cwd=repo,env=env,capture_output=True)
    (folder/(name+".stdout")).write_bytes(p.stdout);(folder/(name+".stderr")).write_bytes(p.stderr)
    (folder/(name+".exit")).write_text(str(p.returncode)+"\n")
    row={"argv":argv,"env":extra,"exit":p.returncode,"stdout":pin(p.stdout),"stderr":pin(p.stderr)}
    dump(folder/(name+".json"),row)
    print(p.stdout.decode(errors="replace"),end="",flush=True);print(p.stderr.decode(errors="replace"),end="",flush=True)
    print("R101_CPU_STRICT_EXIT",name,p.returncode,flush=True)
    return p,row
def inventory():
    r={f"{name}-w{w}.{ext}":a*b*4 for name,(a,b) in SIZES.items() for w in (1,4) for ext in ("depth","rgba")}
    r.update({f"corners-mixed-w{w}.bits":2184 for w in (1,4)})
    assert len(r)==74
    return r
def actual_work(s):
    pat=r"R101_REST_WORK case=([a-z]+) workers=(\d+) actual_vecs=(\d+) actual_tuples=(\d+) actual_capacity=(\d+) requested_tuples=(\d+) logical_requested_bytes=(\d+) prepared_draws=(\d+) prepared_corners=(\d+)"
    rows={}
    for n,w,*values in re.findall(pat,s):
        w=int(w);v=tuple(map(int,values))
        assert n in DESIRED and w in WORKERS and (n,w) not in rows
        assert v==DESIRED[n],(n,w,v,DESIRED[n])
        rows[(n,w)]=v
    assert set(rows)=={(n,w) for n in DESIRED for w in WORKERS}
    return {f"{n}-w{w}":v for (n,w),v in sorted(rows.items())}
def positive(p,tests,module):
    assert p.returncode==0
    s=p.stdout.decode();err=p.stderr.decode();n=len(tests)
    assert re.findall(r"(?m)^running (\d+) tests?$",s)==[str(n)]
    assert set(re.findall(r"(?m)^test "+re.escape(module)+r"([a-z0-9_]+) \.\.\. ",s))==tests
    assert re.findall(r"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored;",s)==[(str(n),"0","0")]
    assert "panicked at " not in s+err and "could not compile" not in s+err
    return s
def check_r101(p):
    s=positive(p,TESTS,"raster::r101_static_rest_stream_tests::")
    assert s.count("R101_REST_WORK_COMPLETE old_expected=false")==1
    assert set(re.findall(r"R101_REST_HISTORY case=([a-z-]+) worker_bits_exact=true analytic=true",s))==HISTORY
    assert len(re.findall(r"R101_REST_HISTORY case=",s))==len(HISTORY)
    assert set(re.findall(r"R101_REST_ERROR case=([a-z-]+) error_and_partial_attachments_exact=true",s))==ERRORS
    assert len(re.findall(r"R101_REST_ERROR case=",s))==len(ERRORS)
    assert "R101_REST_STREAM_REQUIRED" not in s
    return actual_work(s)
def open_prior(path,out):
    contents=path.read_bytes()
    assert sha(contents)==COMPACT_SHA
    v=json.loads(contents)
    assert v["schema"]=="tria-r101-immutable-original-corrected-cpu-compact-v1"
    assert v["originalArtifact"]=={"id":ORIGINAL_ART,"job":ORIGINAL_JOB,"run":ORIGINAL_RUN,**ORIGINAL}
    assert v["originalLedger"]["sha256"]==COMPACT_LEDGER_SHA
    assert v["independentOriginalReceipt"]["sha256"]==COMPACT_INDEPENDENT_SHA
    s=v["source"]
    assert (s["hostCommit"],s["proofCommit"],s["proofTree"],s["soleParent"])==(OLD_HOST,OLD_PROOF,OLD_TREE,"04604566bb3818e2dc8721cf27d21734ddabc000")
    assert (v["originalActualPositiveTests"],v["originalRawFilesEachProfile"],v["originalRawFileInstances"])==(6,74,148)
    assert set(v["profiles"])=={"debug","release"} and all(x["actualTestsPassed"]==3 for x in v["profiles"].values())
    raw=v["rawEachProfile"];expected=inventory()
    assert set(raw)==set(expected)
    assert all(value["bytes"]==expected[name] and re.fullmatch("[0-9a-f]{64}",value["sha256"]) for name,value in raw.items())
    actual={f"{n}-w{w}":list(vals) for n,vals in DESIRED.items() for w in WORKERS}
    assert v["workEachProfile"]==actual
    dump(out/"original-corrected-source.json",{"originalCompact":pin(contents),"originalProviderArchive":v["originalArtifact"],
        "originalLedger":v["originalLedger"],"originalVerification":v["originalVerification"],
        "independentOriginalReceipt":v["independentOriginalReceipt"],"source":s,"rawEachProfile":raw,
        "workEachProfile":actual,"scope":"all original raw name/length/hash pins; original archive retained externally and never regenerated"})
    return {profile:raw for profile in ("debug","release")},{profile:{k:tuple(vals) for k,vals in actual.items()} for profile in ("debug","release")}
def rawdir(path):
    entries=list(path.iterdir());assert all(p.is_file() and not p.is_symlink() for p in entries)
    return {p.name:p.read_bytes() for p in entries}
def compare_r101(path,old):
    got=rawdir(path);assert set(got)==set(inventory())
    pins={n:pin(b) for n,b in got.items()}
    assert pins==old,"full original corrected R101 attachment SHA/length mismatch"
    return pins
def compare_r98(path,prior):
    got=rawdir(path);cases=HISTORY|ERRORS|{"ortho-six","persp-six"}
    expected={f"{mode}-{case}-w{w}.{ext}" for mode in ("legacy","desired") for case in cases for w in (1,4) for ext in ("depth","rgba")}
    assert len(expected)==128 and set(got)==expected
    historical_matches=0
    for case in cases:
        for ext in ("depth","rgba"):
            base=got[f"legacy-{case}-w1.{ext}"];assert len(base)==64*64*4
            assert all(got[f"{mode}-{case}-w{w}.{ext}"]==base for mode in ("legacy","desired") for w in (1,4))
            if case in HISTORY|ERRORS:
                prefix="history-" if case in HISTORY else "error-"
                for worker in (1,4):
                    assert pin(base)==prior[f"{prefix}{case}-w{worker}.{ext}"]
                    historical_matches+=2
    assert historical_matches==112
    return {"raw":{n:pin(b) for n,b in got.items()},"legacyDesiredWorkerBitEqual":128,"matchedPriorR101Overlap":historical_matches}
def main():
    if len(sys.argv)!=6:raise SystemExit("usage: run-cpu-strict.py EXACT_V2_CHECKOUT FRESH_EVIDENCE PINNED_PRIOR_COMPACT_JSON EXPECTED_COMMIT EXPECTED_TREE")
    repo,out,compact=(Path(x).resolve() for x in sys.argv[1:4]);commit,tree=sys.argv[4:]
    out.mkdir(parents=True,exist_ok=False)
    summary={}
    try:
        meta=source(repo,out,commit,tree);prior,prior_work=open_prior(compact,out)
        tool,_=command(repo,out,"rustc-version",["rustc","-Vv"]);assert tool.returncode==0
        fmt,fmt_row=command(repo,out,"core-format",["cargo","fmt","--manifest-path","Cargo.toml","--all","--","--check"])
        clippy,clippy_row=command(repo,out,"core-clippy",["cargo","clippy","--manifest-path","Cargo.toml","--locked","--workspace","--all-features","--all-targets","--","-D","warnings"])
        summary["strict"]={"format":fmt_row,"clippy":clippy_row}
        assert fmt.returncode==clippy.returncode==0,"strict format/Clippy preflight failed; no redundant targeted test run"
        base=["cargo","test","--locked","-p","tria-render"]
        suffix=["--","--nocapture","--test-threads=1"]
        for profile in ("debug","release"):
            folder=out/profile;folder.mkdir();raw=folder/"raw";raw.mkdir()
            argv=base+["--lib"]+(["--release"] if profile=="release" else [])+["r101_rest_stream_"]+suffix
            p,row=command(repo,folder,"r101",argv,{"TRIA_R101_REST_STREAM_RAW":str(raw)})
            observed=check_r101(p);assert observed==prior_work[profile]
            summary[profile]={"actualR101TestsPassed":3,"command":row,"actualWork":observed,"raw":compare_r101(raw,prior[profile])}
        assert summary["debug"]["raw"]==summary["release"]["raw"]
        p,row=command(repo,out,"r98-direct",base+["--lib","r98_static_frustum_"]+suffix)
        s=positive(p,{"r98_static_frustum_old_screenmesh_observation","r98_static_frustum_corner_margin_observation"},"raster::r98_static_frustum_tests::")
        assert set(re.findall(r"R98_FRUSTUM_SCREENMESH case=([a-z-]+) actual_constructor_calls=26 actual_prepared_corners=109850",s))=={"ortho-six","persp-six"}
        assert s.count("R98_FRUSTUM_MARGIN initial_far=negative-epsilon mixed_far=positive-zero actual_corner_mix=true")==1
        folder=out/"r98-integration";folder.mkdir();raw=folder/"raw";raw.mkdir()
        rr={}
        for mode in ("legacy","desired"):
            p,row_in=command(repo,folder,mode,base+["--test","r98_static_frustum_"+mode]+suffix,{"TRIA_R98_STATIC_FRUSTUM_RAW":str(raw)})
            st=positive(p,{"r98_static_frustum_"+mode+"_observation"},"")
            assert f"R98_FRUSTUM_{mode.upper()}_COMPLETE charts=13 errors=3 profiles_workers=2" in st
            assert set(re.findall(r"R98_FRUSTUM_"+mode.upper()+r" case=([a-z-]+) workers=[14] ",st))==HISTORY|{"ortho-six","persp-six"}
            assert set(re.findall(r"R98_FRUSTUM_"+mode.upper()+r"_ERROR case=([a-z-]+) workers=[14] ",st))==ERRORS
            assert len(re.findall(r"R98_FRUSTUM_"+mode.upper()+r" case=",st))==26
            assert len(re.findall(r"R98_FRUSTUM_"+mode.upper()+r"_ERROR case=",st))==6
            rr[mode]=row_in
        summary["r98"]={"actualDirectTestsPassed":2,"actualIntegrationTestsPassed":2,"directCommand":row,"integrationCommands":rr,**compare_r98(raw,prior["debug"])}
        assert not txt(repo,"status","--porcelain","--untracked-files=no")
        dump(out/"verification.json",{"classification":"strict_R101_CPU_V2_fixture_actual","source":meta,"originalCorrected":ORIGINAL,"originalCompactSha256":COMPACT_SHA,"summary":summary,
             "actualStrictChecksPassed":2,"actualR101TestsPassed":6,"actualR98TestsPassed":4,"actualR101RawEqualsOriginal":148,"actualR98RawPairs":128})
        print("R101_CPU_STRICT_VERIFIED format=1 clippy=1 r101_tests=6 r101_prior_raw=148 r98_tests=4 r98_raw=128 r98_prior_overlap=112",flush=True)
    except Exception as e:
        dump(out/"integrity-error.json",{"type":type(e).__name__,"message":str(e),"completed":list(summary)})
        raise
    finally:
        ledger=out/"SHA256SUMS"
        ledger.write_text("".join(f"{sha(p.read_bytes())}  ./{p.relative_to(out).as_posix()}\n" for p in sorted(out.rglob("*")) if p.is_file() and p!=ledger))
if __name__=="__main__":main()

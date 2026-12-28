#!/usr/bin/env python3
"""Replay immutable R86 V1 actual old evidence; no Rust/Node runtime or original mutation."""
import hashlib,io,json,os,pathlib,re,subprocess,sys,tarfile,zipfile
if not __debug__:
    raise RuntimeError("strict assertions mandatory")
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{"bytes":len(b),"sha256":H(b)}
V1="f4a8e895fb8ddf7d55810cbcee267da9c5c220ad"
V1_TREE="acfbbe9f9c61327bf6937cab10243ada08dd4f92"
CANON="fcd97a0697c7ab134dd668456ab0715a26687915"
CANON_TREE="32c810e002afdd05c056697ace9c76b45eb68275"
BASE="3f928c115d7b200ce60cceada805025ab216a18b"
BASE_TREE="e3b972e1166dc280f12ffde8afb1cb370a3fd9de"
RUN=52294348168
JOB=161725611452
ART=18049891995
OFFICIAL_ART=18050205757
ORIGINAL={"bytes":36028,"sha256":"78e39b24904006edb9056a2c96c42767ca8092ac4117e51e23548a1b7a2083a4"}
OFFICIAL={"bytes":4489862,"sha256":"00a50949f52e92c89f8406263001beca59073c3bc3214031d669ff3b6647f54c"}
INNER={"bytes":4490394,"sha256":"6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"}
ROOTS=["Cargo.toml","Cargo.lock","rust-toolchain.toml","rustfmt.toml","crates/tria-geometry","crates/tria-math"]
OLD_SCOPE="scripts/r86-closest-zero-old"
REPLAY_SCOPE="scripts/r86-closest-zero-old-replay"
def git(repo,*args):
    return subprocess.check_output(["git","-C",str(repo),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def strict(b):
    def pairs(items):
        out={}
        for k,v in items:
            assert k not in out
            out[k]=v
        return out
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def scope(b,name):
    s={"__name__":"replay_only"}
    exec(compile(b,name,"exec"),s)
    return s
def zip_members(b,pin,count):
    assert R(b)==pin
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        rows=z.infolist()
        assert len(rows)==count and len({i.filename for i in rows})==count
        assert all(not i.is_dir() and re.fullmatch(r"[A-Za-z0-9_.-]+",i.filename) and i.filename not in (".","..") and not i.flag_bits&1 for i in rows)
        assert sum(i.file_size for i in rows)<=5_000_000 and z.testzip() is None
        return {i.filename:z.read(i) for i in rows}
class MemoryPath:
    def __init__(self,rows,key=""):
        self.rows=rows
        self.key=key
    def __truediv__(self,n):
        return MemoryPath(self.rows,self.key+n)
    def read_bytes(self):
        return self.rows[self.key]
    def read_text(self):
        return self.read_bytes().decode()
def source_and_raw(old_source,old_zip,official_zip,repaired):
    old_source=pathlib.Path(old_source).resolve()
    assert git(old_source,"show","-s","--format=%H%n%T%n%P").decode().splitlines()==[V1,V1_TREE,CANON]
    assert git(old_source,"show","-s","--format=%H%n%T%n%P",CANON).decode().splitlines()==[CANON,CANON_TREE,BASE]
    assert git(old_source,"show","-s","--format=%T",BASE).decode().strip()==BASE_TREE
    assert not git(old_source,"status","--porcelain","--untracked-files=no")
    old_dir=old_source/OLD_SCOPE
    before=(old_dir/"verify-old.py").read_bytes()
    oracle=(old_dir/"expected.json").read_bytes()
    assert H(before)=="6f0f2384d2420e53c89070a950cd582878b1f852401b7ffb07d6779ea31f471d"
    assert H(oracle)=="8dee8f431862886de5912c1fac6585082fc385338ea36e4e6a89c61c6f2824fe"
    for f in ("verify-old.py","expected.json","verify-source.py","source-pins.sha256","official.mjs","run.sh","helper-pins.sha256"):
        assert (old_dir/f).read_bytes()==git(old_source,"show",V1+":"+OLD_SCOPE+"/"+f)
    assert R(repaired)=={"bytes":12839,"sha256":"950771e835bd85cf6250d1e78c54efe5a489cdffb34468e6e33cb0bf392dbb86"}
    expected=before.replace(
        b"want.extend([f'R63_SURFACE_RESULT",
        b"want.extend([f'R63_SURFACE_REFERENCE case={name} point={words(p)} bary={words(w)} distance={word(math.sqrt(d2))} triangle=0',\n               f'R63_SURFACE_RESULT"
    ).replace(b"assert len(want)==45",b"assert len(want)==58").replace(b"45 retained marker rows",b"58 retained marker rows")
    assert repaired==expected and before!=repaired
    rows=zip_members(old_zip,ORIGINAL,54)
    assert R(rows["manifest.json"])=={"bytes":7964,"sha256":"38522d2cb0cd2e02f0e8faefdf6fffdd85d3d0b8d86f56de74c87238531cf174"}
    assert strict(rows["manifest.json"])=={k:R(v) for k,v in rows.items() if k!="manifest.json"}
    assert rows["guard.exit"]==b"1\n" and "receipt.json" not in rows
    assert R(rows["guard.log"])=={"bytes":7503,"sha256":"858a249aedfb1635db5bd80e205394729bc4eec604931cae25656778238913ea"}
    assert b"retained==retained_markers()" in rows["guard.log"]
    actual_source=subprocess.check_output([sys.executable,"-B",str(old_dir/"verify-source.py")],cwd=old_source,env={**os.environ,"GITHUB_SHA":V1,"GIT_NO_LAZY_FETCH":"1"})
    assert actual_source==rows["source.log"] and H(actual_source)=="4402c455aa73d0311b206085b39561c5b84e2578e991fb8281983801b53cc471"
    official=zip_members(official_zip,OFFICIAL,1)
    assert list(official)==["three-0.188.0.tgz"] and R(official["three-0.188.0.tgz"])==INNER
    with tarfile.open(fileobj=io.BytesIO(official["three-0.188.0.tgz"]),mode="r:gz") as tar:
        assert strict(tar.extractfile("package/package.json").read())["version"]=="0.188.0"
    assert R(rows["official.log"])=={"bytes":660,"sha256":"8c20f5f6c4ec34c395b5002fa25c0595b03c641f3f5096b803665d30e438677b"}
    old=scope(before,"immutable-original-verify-old.py")
    try:
        old["check_old"](MemoryPath(rows),strict(oracle))
    except AssertionError as exc:
        assert len(exc.args)==1 and isinstance(exc.args[0],tuple) and exc.args[0][0]=="debug"
        observed=exc.args[0][1]
        assert len(observed)==58 and len(old["retained_markers"]())==45
        assert sorted(set(observed)-set(old["retained_markers"]()))==sorted(x for x in observed if x.startswith("R63_SURFACE_REFERENCE "))
        assert set(old["retained_markers"]())<=set(observed)
    else:
        raise AssertionError("V1 pure replay must reproduce the precise original guard failure")
    fixed=scope(repaired,"complete-reference-verify-old.py")
    result=fixed["check_old"](MemoryPath(rows),strict(oracle))
    receipt=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
    assert R(receipt)=={"bytes":120987,"sha256":"2840f42cba1259fd404fc3a63183f601bb881b351db46647a9a971ef8632e54c"}
    for p in ("debug","release"):
        o=result["profiles"][p]
        assert (o["actual_runtime_reds"],o["actual_healthy_tests"],o["actual_retained_tests"],len(o["exact_rows"]),len(o["source_markers"]),len(o["retained_markers"]))==(6,3,14,274,41,58)
    negatives=[]
    for name,key,change in (
        ("omitted-reference","debug-retained.log",lambda b:b.replace(next(l for l in b.splitlines() if b"R63_SURFACE_REFERENCE " in l)+b"\n",b"",1)),
        ("mutated-reference","release-retained.log",lambda b:b.replace(b"R63_SURFACE_REFERENCE case=edge-ab",b"R63_SURFACE_REFERENCE case=edge-xx",1)),
        ("duplicated-reference","debug-retained.log",lambda b:b+next(l for l in b.splitlines() if b"R63_SURFACE_REFERENCE " in l)+b"\n"),
        ("changed-runtime-miss","debug-r86_desired_exact_axis_edge.log",lambda b:b.replace(b"observed=none",b"observed=tri:0;point:00000000,00000000,00000000;distance:00000000;bary:3f800000,00000000,00000000",1)),
    ):
        modified=dict(rows);modified[key]=change(rows[key]);assert modified[key]!=rows[key]
        try:
            fixed["check_old"](MemoryPath(modified),strict(oracle))
        except AssertionError:
            negatives.append(name)
        else:
            raise AssertionError(name)
    assert len(negatives)==4
    return receipt,{"original_guard_exit":1,"original_guard_reproduced":True,"original_manifest":R(rows["manifest.json"]),"original_crc_members":54,"official_inner":INNER,"official_crc_members":1,"source_log":R(actual_source),"repaired_receipt":R(receipt),"negative_controls_rejected":negatives,"profiles":{"debug":[6,3,14,274,41,58],"release":[6,3,14,274,41,58]},"actual_runtime_repeated":False}
def origin_metadata(run,job,old_art,official_art):
    assert run["id"]==RUN and run["head_sha"]==V1 and run["run_attempt"]==1 and run["head_branch"]=="dot/r86-old-proof" and run["status"]=="completed" and run["conclusion"]=="failure"
    assert job["id"]==JOB and job["name"]=="physics-old" and job["run_id"]==RUN and job["head_sha"]==V1 and job["status"]=="completed" and job["conclusion"]=="failure"
    steps=job["steps"]
    assert all(x["status"]=="completed" for x in steps)
    failed=[x for x in steps if x["conclusion"]=="failure"]
    assert len(failed)==1 and failed[0]["name"]=="Actual complete old runtime-red and healthy proof"
    by_name={x["name"]:x["conclusion"] for x in steps}
    for name in ("Exact combined root guard","Exact owner helper manifest","Run actions/upload-artifact@v4"):
        assert by_name[name]=="success",name
    for a,ident,name,pin in ((old_art,ART,"r86-closest-zero-old-proof",ORIGINAL),(official_art,OFFICIAL_ART,"r86-official-three-188",OFFICIAL)):
        assert a["id"]==ident and a["name"]==name and a["size_in_bytes"]==pin["bytes"] and a["digest"]=="sha256:"+pin["sha256"] and not a["expired"]
        assert a["workflow_run"]["id"]==RUN and a["workflow_run"]["head_sha"]==V1
    return {"run":RUN,"job":JOB,"head":V1,"original_artifact":ART,"official_artifact":OFFICIAL_ART,"original_job_conclusion":"failure","original_run_conclusion":"failure"}
def main():
    root=pathlib.Path.cwd().resolve()
    oldsrc,e=map(lambda s:pathlib.Path(s).resolve(),sys.argv[1:])
    assert root!=oldsrc and e.is_dir() and not (e/"replayed-receipt.json").exists()
    assert git(root,"rev-parse","HEAD").decode().strip()==os.environ["GITHUB_SHA"]
    assert git(root,"show","-s","--format=%P").decode().split()==[V1]
    assert not git(root,"status","--porcelain","--untracked-files=no")
    assert git(root,"ls-tree","-r","HEAD","--",*ROOTS)==git(root,"ls-tree","-r",V1,"--",*ROOTS)
    delta=git(root,"diff","--name-status",V1,"HEAD").decode().splitlines()
    assert delta==["M\t.github/workflows/ci.yml"]+["A\t"+REPLAY_SCOPE+"/"+f for f in ("download-origin.py","owner.sha256","replay.py","verify-old.py")]
    meta=origin_metadata(*(strict((e/n).read_bytes()) for n in ("run.json","job.json","physics-artifact.json","official-artifact.json")))
    repaired=(root/REPLAY_SCOPE/"verify-old.py").read_bytes()
    receipt,evidence=source_and_raw(oldsrc,(e/"original-physics.zip").read_bytes(),(e/"original-official.zip").read_bytes(),repaired)
    (e/"replayed-receipt.json").write_bytes(receipt)
    summary={"origin":meta,"evidence":evidence,"current_helper":os.environ["GITHUB_SHA"],"current_helper_tree":git(root,"rev-parse","HEAD^{tree}").decode().strip(),"helper_only_delta":delta,"scope":"Immutable V1 actual raw replay only; original failed hosted gate remains failed. No native or official runtime repeated."}
    (e/"replay-summary.json").write_text(json.dumps(summary,sort_keys=True,indent=2)+"\n")
    manifest={p.name:R(p.read_bytes()) for p in sorted(e.iterdir()) if p.is_file()}
    (e/"manifest.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
    print(json.dumps(summary,sort_keys=True))
if __name__=="__main__":
    main()

#!/usr/bin/env python3
"""R106 native NEW proof: exact old controls plus three real selected local TRS ABI tests in both profiles."""
import argparse,hashlib,json,os,re,runpy,subprocess,sys
from pathlib import Path
sys.dont_write_bytecode=True
BASE="827fcf19ead697b1dbd6f53f69fdf1b98658bb22"
BASE_TREE="63e7d0e4fb8154e955d89b589541c2beff28cde1"
TREE="d068f265236a1fd502357b96d8c8117a44fb2ded"
ADDED={
 "crates/tria-wasm/src/graph/r106_transform_batch_tests.rs":"0908b41eac5d6baea7c550470f7e65cf206fb7709fb5abae04b00e4d2c251504",
 "crates/tria-wasm/tests/r106_transform_batch_legacy.rs":"fc1cf16b79f50ed9b26e09660090929bcd7fa6f1568bd3338a7b61c62b1c2f8a",
 "packages/tria-web/test/r106-transform-batch.test.mjs":"85ce18f92db1d5656f35f4cf6cfc6319f3b14aea40492d430694fe13be5a8777",
 "packages/tria-web/test/r106-transform-batch.types.ts":"e39b5e3b8037703ddb4a1e7869361276a705ab889c5a90e5d6d4a0758b3ec48d",
 "scripts/verify-r106-transform-batch.py":"5970a7da8db1af18ed022aeb0348bc82978de6f029c19f1b58b5ca9031d2dbcd",
}
PRODUCT={
 "crates/tria-wasm/src/graph.rs":"fcf04afcc6c8bc88aa74839a93a620a40e15e08377f00dc5836cf1624f5af526",
 "packages/tria-web/src/engine.ts":"9176203eebcf4f4b00a3b50b94bf12acb6b91c07ba6b77d93e7e98a3f1fda125",
 "packages/tria-web/src/types.ts":"9df3a1b9348c49ea3cdbe34befd4282b7bfa09ea781ae04da040933860b63303",
 "packages/tria-web/src/views.ts":"342b9371c2d2d2c771b0939824807a51893ab8951fa081385ef0c43d14390303",
}
NAMES=["r106_transform_batch_native_bounds_stale_and_invalid_world",
       "r106_transform_batch_native_order_owned_and_exact_authored_bits",
       "r106_transform_batch_native_registry_and_corrupt_local_denials"]
MARKERS=[
 "R106_TRANSFORM_BATCH_NATIVE selected=1024 payload=45056 cap_exact=true one_short=true empty_max=true stale_later=true unknown_later=true invalid_world_local=true no_read_mutation=true",
 "R106_TRANSFORM_BATCH_NATIVE ordered=3 id_zero=true duplicates=true signed_zero=true subnormal=true nonunit=true round_trip=true owned=true no_read_mutation=true",
 "R106_TRANSFORM_BATCH_NATIVE reverse_missing=true reverse_wrong=true corrupt_local=true unrelated_peer_retained=true exact_restore=true no_read_mutation=true",
]
OLD_NATIVE_MARKER="a3fb722d2fd69dca218e00bdec2135997a319d21c40f4553a273b2fdca77da90"
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def dump(p,q):p.write_bytes((json.dumps(q,indent=2,sort_keys=True)+"\n").encode())
def git(lane,*args):
    return subprocess.check_output(["git","-C",str(lane),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
def gt(lane,*args):return git(lane,*args).decode().strip()
def origin(lane,tree):
    assert tree==TREE and gt(lane,"rev-parse","HEAD^{tree}")==tree and gt(lane,"rev-parse","HEAD^^{tree}")==BASE_TREE
    assert [l[7:] for l in gt(lane,"cat-file","-p","HEAD").splitlines() if l.startswith("parent ")]==[BASE]
    assert gt(lane,"status","--porcelain")==""
    diff=gt(lane,"diff","--name-status",BASE,"HEAD").splitlines()
    pins={**ADDED,**PRODUCT}
    assert diff==[("A\t" if n in ADDED else "M\t")+n for n in sorted(pins)],diff
    for n,h in pins.items():assert sha(read(lane/n))==h==sha(git(lane,"show","HEAD:"+n)),n
    return {"head":gt(lane,"rev-parse","HEAD"),"tree":tree,"parent":BASE,"parentTree":BASE_TREE,"diff":diff,"pins":pins}
def capture(out,label,args,cwd):
    command=[str(v) for v in args]
    dump(out/(label+".argv.json"),{"argv":command,"cwd":str(cwd)})
    r=subprocess.run(command,cwd=cwd,check=False,capture_output=True,env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"})
    (out/(label+".stdout")).write_bytes(r.stdout)
    (out/(label+".stderr")).write_bytes(r.stderr)
    (out/(label+".exit")).write_text(str(r.returncode)+"\n")
    return r
def verify_new(stdout,stderr,rc):
    assert rc==0 and not re.search(r"(^|\n)error(?:\[|:)",stderr)
    lines=stdout.splitlines()
    assert lines.count("running 3 tests")==1
    summary=[l for l in lines if l.startswith("test result:")]
    assert len(summary)==1 and re.fullmatch(r"test result: ok\. 3 passed; 0 failed; 0 ignored; 0 measured; [0-9]+ filtered out; finished in [\d.]+s",summary[0]),summary
    names=[];markers=[];positions=[]
    for i,l in enumerate(lines):
        if l.startswith("test ") and not l.startswith("test result:"):
            m=re.fullmatch(r"test graph::r106_transform_batch_tests::(r106_transform_batch_native_[a-z_]+) \.\.\. (.*)",l)
            assert m,l
            names.append(m[1]);positions.append(i)
        if "R106_TRANSFORM_BATCH_NATIVE " in l:
            assert l.count("R106_TRANSFORM_BATCH_NATIVE ")==1
            markers.append(l[l.index("R106_TRANSFORM_BATCH_NATIVE "):])
    assert names==NAMES and markers==MARKERS,(names,markers)
    for j,i in enumerate(positions):
        block=lines[i:positions[j+1] if j+1<len(positions) else lines.index(summary[0])]
        assert sum(l=="ok" or l.endswith(" ... ok") for l in block)==1,block
    return {"phase":"new","tests":3,"passed":3,"names":names,"markers":markers,
            "markerSha256":sha("\n".join(markers).encode()),
            "nativeSourceSha256":ADDED["crates/tria-wasm/src/graph/r106_transform_batch_tests.rs"]}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lane",required=True,type=Path);p.add_argument("--tree",required=True);p.add_argument("--out",required=True,type=Path)
    a=p.parse_args();lane,out=a.lane.resolve(),a.out.resolve()
    assert not out.exists() and out!=lane and lane not in out.parents
    out.mkdir(parents=True)
    o=origin(lane,a.tree);dump(out/"origin.json",o)
    for k,args,prefix in [("rustc",["rustc","+1.101.0","--version"],b"rustc 1.101.0 "),("cargo",["cargo","+1.101.0","--version"],b"cargo 1.101.0 ")]:
        r=capture(out,k+"-version",args,lane)
        assert r.returncode==0 and r.stdout.startswith(prefix) and not r.stderr,k
    guard=runpy.run_path(str(lane/"scripts/verify-r106-transform-batch.py"),run_name="r106_native_new_legacy_guard")
    for n in ("crates/tria-wasm/src/graph/r106_transform_batch_tests.rs","crates/tria-wasm/tests/r106_transform_batch_legacy.rs"):
        (out/Path(n).name).write_bytes(read(lane/n))
    results={}
    for profile,flags in (("debug",[]),("release",["--release"])):
        args=["cargo","+1.101.0","test","--locked","--manifest-path",lane/"crates/tria-wasm/Cargo.toml","-p","tria-wasm"]
        legacy=args+["--test","r106_transform_batch_legacy",*flags,"--","--nocapture","--test-threads=1"]
        new=args+["--lib",*flags,"graph::r106_transform_batch_tests::","--","--nocapture","--test-threads=1"]
        results[profile+"-legacy"]=capture(out,profile+"-legacy",legacy,lane)
        results[profile+"-new"]=capture(out,profile+"-new",new,lane)
    receipts={}
    for label,r in results.items():
        if label.endswith("-legacy"):
            q=guard["validate_native"](r.stdout.decode(),r.stderr.decode(),r.returncode,"old")
            assert q["tests"]==q["passed"]==2 and q["markerSha256"]==OLD_NATIVE_MARKER
        else:
            q=verify_new(r.stdout.decode(),r.stderr.decode(),r.returncode)
        dump(out/(label+".receipt.json"),q);receipts[label]=q
    for kind in ("legacy","new"): assert receipts["debug-"+kind]==receipts["release-"+kind]
    assert origin(lane,a.tree)==o
    joined={"schema":"tria-r106-sdk-native-new-v1","origin":o,"actualProfiles":receipts,
            "legacyTestsPerProfile":2,"newTestsPerProfile":3,"legacyMarkerSha256":OLD_NATIVE_MARKER,
            "newMarkerSha256":receipts["debug-new"]["markerSha256"],"testInvocations":4}
    dump(out/"joined.json",joined)
    paths=sorted(p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file())
    (out/"SHA256SUMS").write_text("".join(f"{sha(read(out/n))}  {n}\n" for n in paths))
    print(json.dumps({"schema":joined["schema"],"status":"PASS","head":o["head"],"tree":a.tree,
                      "profiles":["debug","release"],"legacyTestsPerProfile":2,"newTestsPerProfile":3,
                      "legacyMarkerSha256":OLD_NATIVE_MARKER,"newMarkerSha256":joined["newMarkerSha256"],
                      "manifestRows":len(paths)},sort_keys=True,separators=(",",":")))
if __name__=="__main__":main()

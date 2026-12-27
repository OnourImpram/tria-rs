#!/usr/bin/env python3
"""Exact accepted R79 source + R80 test-only lineage, no runtime assertion."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
BASE="aee7c37ea6ec578dee799097fe0ab5b569d3ded1"
BASE_TREE="d8b9a8181076afda566c9b29bdca7289424b5d82"
BASE_PARENTS=["8fd6b8092151333c07eede2b0e9185e54edaaa2d","d356a2dccc2e3958cf548f953f3e53f3b37dd589"]
TEST="945b3df848d97765d74be01420bf1ff7710e8a65"
TEST_TREE="97136e91257989af5ece48be139bc3da79e54884"
FIXTURE="crates/tria-geometry/tests/r80_sampled_tube_transport.rs"
FIXTURE_SHA="1c87f1faacbf72a025634db1abfb5b860e7dd618f89d5053348d987d9736c22e"
FIXTURE_BLOB="f0a2569a5d6910d5bc9df1da2aeb7ec5df4a498e"
ROOTS=("tria","tria-animation","tria-assets","tria-audio","tria-camera","tria-extras","tria-geometry","tria-lod","tria-math","tria-particles","tria-physics","tria-render","tria-scene","tria-shader","tria-shadows","tria-splats","tria-text")
PATHS=["Cargo.toml","Cargo.lock"]+[x for r in ROOTS for x in (f"crates/{r}/Cargo.toml",f"crates/{r}/src")]+["crates/tria-geometry/tests/facing.rs","crates/tria/tests/v04_integration.rs"]
OLD_SOURCE_SHA="a66c8fc347368083fc0b5ff853b38de1504fa0648b3086979a8d30da2d5bb6b0"
DIRECT={
    "crates/tria-geometry/src/advanced.rs":"3e4a33852bf035d37b4bd1273813be7774539c91d66af9895eb097f1c0a04608",
    "crates/tria-math/src/vec3.rs":"d5929c091070495c80bb399a8060d02057e47697b08b1d4dc57bf5c931842629",
    "crates/tria-geometry/tests/facing.rs":"c289294242668c10192056aa4ad5df4fd164f456b34338750d3cacbe7190f545",
    "crates/tria/tests/v04_integration.rs":"f9b588de59217d6da5c22cca4219915015fae47ca99eb04324d6f624118e8e9c",
}
def git(repo,*a):return subprocess.check_output(["git","-C",str(repo),*a])
def identity(repo,c):
    b,t=git(repo,"show","-s","--format=%H %T",c).decode().split()
    header=git(repo,"cat-file","-p",c).split(b"\n\n",1)[0].decode().splitlines()
    return [b,t,*[v.split()[1] for v in header if v.startswith("parent ")]]
def verify(repo):
    assert all(re.fullmatch("[0-9a-f]{40}",v) for v in (TEST,TEST_TREE)), "unbound exact canonical test identity"
    assert identity(repo,BASE)==[BASE,BASE_TREE,*BASE_PARENTS]
    assert identity(repo,TEST)==[TEST,TEST_TREE,BASE]
    head=identity(repo,"HEAD")
    assert head[2:]==[TEST] and not git(repo,"status","--porcelain","--untracked-files=no")
    old=git(repo,"ls-tree","-r",BASE,"--",*PATHS)
    assert len(old.splitlines())==163 and H(old)==OLD_SOURCE_SHA
    assert old==git(repo,"ls-tree","-r",TEST,"--",*PATHS)==git(repo,"ls-tree","-r","HEAD","--",*PATHS)
    fixture=(repo/FIXTURE).read_bytes()
    assert H(fixture)==FIXTURE_SHA and git(repo,"rev-parse",TEST+":"+FIXTURE,"HEAD:"+FIXTURE).decode().split()==[FIXTURE_BLOB,FIXTURE_BLOB]
    assert fixture==git(repo,"show",TEST+":"+FIXTURE)
    assert not git(repo,"ls-tree",BASE,"--",FIXTURE)
    for p,h in DIRECT.items():assert H((repo/p).read_bytes())==h and (repo/p).read_bytes()==git(repo,"show",BASE+":"+p)
    changes=git(repo,"diff","--name-status",TEST,"HEAD").decode().splitlines()
    assert changes and all(len(l.split("\t"))==2 and (l.split("\t")[1]==".github/workflows/ci.yml" or l.split("\t")[1].startswith(("scripts/r80-","scripts/verify-r80-",".github/workflows/r80-"))) for l in changes)
    return {"classification":"exact_old_product_and_frozen_test_source","head":head,"test":[TEST,TEST_TREE,BASE],"base":[BASE,BASE_TREE,*BASE_PARENTS],"native_source_entries":163,"native_source_inventory_sha256":OLD_SOURCE_SHA,"fixture":{"path":FIXTURE,"bytes":len(fixture),"sha256":FIXTURE_SHA,"blob":FIXTURE_BLOB},"direct":DIRECT,"helper_only_changes":changes}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,default=Path.cwd());p.add_argument("--out",type=Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(verify(a.repo),sort_keys=True,indent=2)+"\n")

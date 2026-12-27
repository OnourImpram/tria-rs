#!/usr/bin/env python3
"""R81 exact accepted base, test-only canonical and owner closure before/after actual old."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
BASE="32835f0edf17eb1a71c06105e9f91d9aaa6988f6"
BASE_TREE="aa8c62c586e302ab0bf677187e331edd0d0d49ce"
BASE_PARENTS=["aee7c37ea6ec578dee799097fe0ab5b569d3ded1","f67ed5d07ccdd48ddd05ff20739476b0cc6cc5f8"]
TEST="d9e7b5799c7ae1612655d5f03c4a16dc47c623c7"
TEST_TREE="cfda85cf5d4a15a0f163c89bc3591a0a2304d715"
TEST_INVENTORY_SHA="dc80dbafe0254ac551571915cdfeba8d3346a9ad36a559af23a9ad492277907f"
TEST_INVENTORY_COUNT=174
FIXTURE="crates/tria-geometry/tests/r81_world_ray_point.rs"
FIXTURE_SHA="6d636b3953dc5c3e3a0432b3e71005981773126d214606a8f08b8024d90b136b"
FIXTURE_BLOB="07a159171a1180d4be2c9cbf959c31952cca934a"
ROOTS=("tria","tria-animation","tria-assets","tria-audio","tria-camera","tria-extras","tria-geometry","tria-lod","tria-math","tria-particles","tria-physics","tria-render","tria-scene","tria-shader","tria-shadows","tria-splats","tria-text")
PATHS=["Cargo.toml","Cargo.lock"]+[x for r in ROOTS for x in (f"crates/{r}/Cargo.toml",f"crates/{r}/src")]+[
 "crates/tria-geometry/tests/r75_wide_ray_nearest.rs",
 "crates/tria-geometry/tests/r76_all_triangle_ray_legacy.rs",
 "crates/tria-geometry/tests/r76_all_triangle_ray_desired.rs",
 "crates/tria-geometry/tests/r76_all_ray_max_distance_legacy.rs",
 "crates/tria-geometry/tests/r76_all_ray_max_distance_desired.rs",
 "crates/tria-geometry/tests/r76_all_ray_midpoint_legacy.rs",
 "crates/tria-geometry/tests/r76_all_ray_midpoint_desired.rs",
 "crates/tria-geometry/tests/r76_all_ray_support",
 "crates/tria-geometry/tests/r76_all_ray_max_support",
 "crates/tria-geometry/tests/r76_all_ray_midpoint_support",
 "crates/tria-geometry/tests/spatial.rs",
 "crates/tria-render/tests/r49_relative_ray_origin.rs",
]
BASE_INVENTORY_SHA="dc80dbafe0254ac551571915cdfeba8d3346a9ad36a559af23a9ad492277907f"
def git(repo,*a):return subprocess.check_output(["git","-C",str(repo),*a])
def identity(repo,c):
    b,t=git(repo,"show","-s","--format=%H %T",c).decode().split()
    hdr=git(repo,"cat-file","-p",c).split(b"\n\n",1)[0].decode().splitlines()
    return [b,t,*[v.split()[1] for v in hdr if v.startswith("parent ")]]
def verify(repo):
    assert all(re.fullmatch("[0-9a-f]{40}",x) for x in (TEST,TEST_TREE)) and re.fullmatch("[0-9a-f]{64}",TEST_INVENTORY_SHA)
    assert identity(repo,BASE)==[BASE,BASE_TREE,*BASE_PARENTS] and identity(repo,TEST)==[TEST,TEST_TREE,BASE]
    head=identity(repo,"HEAD");assert head[2:]==[TEST] and not git(repo,"status","--porcelain","--untracked-files=no")
    base=git(repo,"ls-tree","-r",BASE,"--",*PATHS)
    assert len(base.splitlines())==174 and H(base)==BASE_INVENTORY_SHA
    current=git(repo,"ls-tree","-r",TEST,"--",*PATHS)
    assert len(current.splitlines())==TEST_INVENTORY_COUNT and H(current)==TEST_INVENTORY_SHA and current==git(repo,"ls-tree","-r","HEAD","--",*PATHS)
    old_core=["crates/tria-geometry/src","crates/tria-math/src","crates/tria-render/src","Cargo.toml","Cargo.lock",*PATHS[-12:]]
    assert not git(repo,"diff","--name-only",BASE,TEST,"--",*old_core)
    assert not git(repo,"ls-tree",BASE,"--",FIXTURE)
    f=(repo/FIXTURE).read_bytes();assert H(f)==FIXTURE_SHA and f==git(repo,"show",TEST+":"+FIXTURE)
    assert git(repo,"rev-parse","HEAD:"+FIXTURE).decode().strip()==FIXTURE_BLOB
    changes=git(repo,"diff","--name-status",TEST,"HEAD").decode().splitlines()
    assert changes and all(len(l.split("\t"))==2 and (l.split("\t")[1]==".github/workflows/ci.yml" or l.split("\t")[1].startswith(("scripts/r81-","scripts/verify-r81-",".github/workflows/r81-"))) for l in changes)
    return {"classification":"exact_old_accepted_R80_plus_R81_test_only","head":head,"base":[BASE,BASE_TREE,*BASE_PARENTS],"test":[TEST,TEST_TREE,BASE],"accepted_native_source_entries":174,"accepted_native_source_sha256":BASE_INVENTORY_SHA,"test_native_source_entries":TEST_INVENTORY_COUNT,"test_native_source_sha256":TEST_INVENTORY_SHA,"legacy_geometry_math_render_and_retained_test_sources_exact":True,"fixture":{"path":FIXTURE,"bytes":len(f),"sha256":FIXTURE_SHA,"blob":FIXTURE_BLOB},"helper_only_changes":changes}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,default=Path.cwd());p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    a.out.write_text(json.dumps(verify(a.repo),sort_keys=True,indent=2)+"\n")

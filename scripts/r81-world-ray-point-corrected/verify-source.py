#!/usr/bin/env python3
"""R81 exact corrected normalized source and owner closure before/after actual runtime."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
BASE="32835f0edf17eb1a71c06105e9f91d9aaa6988f6"
BASE_TREE="aa8c62c586e302ab0bf677187e331edd0d0d49ce"
BASE_PARENTS=["aee7c37ea6ec578dee799097fe0ab5b569d3ded1","f67ed5d07ccdd48ddd05ff20739476b0cc6cc5f8"]
TEST="3c6b96eb204e0041b2ae92e89238d4cfae2fe370"
TEST_TREE="a4bc06de49527b4c6703930db4d67ff8a77d046b"
TEST_INVENTORY_SHA="dc80dbafe0254ac551571915cdfeba8d3346a9ad36a559af23a9ad492277907f"
TEST_INVENTORY_COUNT=174
PRE="78c03de006801007fd8378047c15c28550dc6dbe"
PRE_TREE="9e98fcf779d551fc98b8bb85cc436b2de536c00b"
PRODUCT="1fe374a18ba13f3590b6e0ca8857a9f15de38d47"
PRODUCT_TREE="44bf13489d9e15454b459cf1d1894efe545d73d0"
PRE_INVENTORY_SHA="acb858e841b26e134c718d827302da430434675a808458603f4aa66ab671fbae"
PRE_INVENTORY_COUNT=175
PRODUCT_INVENTORY_SHA="11dbd4bd3f13787fbc801c29bae4a893663d8cc683a09c88a171372ac3c8b533"
PRODUCT_INVENTORY_COUNT=175
FORMAT_ORIGINAL_SHA="e1209d844bf7669a8ae49309255c2ea7ef044a767e265e3d7d2c5d3e82525b31"
FORMAT_ROWS_SHA="7990b2fb95c3f282a64f98e50648a2bce6c79084053dcffb862f8f80ebaa4a32"
CURRENT_FIXTURE_SHA="00590587565b3b08454035d368cc1a1db13da9ffd80aa186c9441cde2dfb6e94"
CURRENT_FIXTURE_BLOB="2f5b4a67767dac7890fb9c7b9152e3083b462f00"
FIXTURE="crates/tria-geometry/tests/r81_world_ray_point.rs"
FIXTURE_SHA="f9827b4319f031e5aee0fc8dbec957eed7f5b6eda58fd89fdccd52f67c313d33"
FIXTURE_BLOB="5a01d245951187d7387ef5fbffd40173b044c830"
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
    assert all(re.fullmatch("[0-9a-f]{40}",x) for x in (BASE,BASE_TREE,TEST,TEST_TREE,PRE,PRE_TREE,PRODUCT,PRODUCT_TREE,CURRENT_FIXTURE_BLOB))
    assert all(re.fullmatch("[0-9a-f]{64}",x) for x in (BASE_INVENTORY_SHA,TEST_INVENTORY_SHA,PRE_INVENTORY_SHA,PRODUCT_INVENTORY_SHA,FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,CURRENT_FIXTURE_SHA))
    assert identity(repo,BASE)==[BASE,BASE_TREE,*BASE_PARENTS]
    assert identity(repo,TEST)==[TEST,TEST_TREE,BASE] and identity(repo,PRE)==[PRE,PRE_TREE,TEST] and identity(repo,PRODUCT)==[PRODUCT,PRODUCT_TREE,PRE]
    head=identity(repo,"HEAD");assert head[2:]==[PRODUCT] and not git(repo,"status","--porcelain","--untracked-files=no")
    records=[]
    for commit,tree,count,sha in ((BASE,BASE_TREE,174,BASE_INVENTORY_SHA),(TEST,TEST_TREE,TEST_INVENTORY_COUNT,TEST_INVENTORY_SHA),(PRE,PRE_TREE,PRE_INVENTORY_COUNT,PRE_INVENTORY_SHA),(PRODUCT,PRODUCT_TREE,PRODUCT_INVENTORY_COUNT,PRODUCT_INVENTORY_SHA)):
        b=git(repo,"ls-tree","-r",commit,"--",*PATHS);assert len(b.splitlines())==count and H(b)==sha
        records.append(dict(commit=commit,tree=tree,source_entries=count,source_sha256=sha))
    assert git(repo,"ls-tree","-r",PRODUCT,"--",*PATHS)==git(repo,"ls-tree","-r","HEAD","--",*PATHS)
    assert H(git(repo,"show",TEST+":"+FIXTURE))==FIXTURE_SHA and git(repo,"rev-parse",TEST+":"+FIXTURE).decode().strip()==FIXTURE_BLOB
    assert git(repo,"show",TEST+":"+FIXTURE)==git(repo,"show",PRE+":"+FIXTURE)
    f=(repo/FIXTURE).read_bytes();assert H(f)==CURRENT_FIXTURE_SHA and f==git(repo,"show",PRODUCT+":"+FIXTURE)
    assert git(repo,"rev-parse","HEAD:"+FIXTURE).decode().strip()==CURRENT_FIXTURE_BLOB
    assert not git(repo,"diff","--name-only",BASE,PRODUCT,"--",*PATHS[-12:])
    assert not git(repo,"diff","--name-only","--diff-filter=ADR",PRE,PRODUCT,"--",*PATHS,FIXTURE)
    changes=git(repo,"diff","--name-status",PRODUCT,"HEAD").decode().splitlines()
    assert changes and all(len(l.split("\t"))==2 and (l.split("\t")[1]==".github/workflows/ci.yml" or l.split("\t")[1].startswith(("scripts/r81-","scripts/verify-r81-",".github/workflows/r81-"))) for l in changes)
    return {"classification":"exact_R81_corrected_product_and_normalized_fixture","head":head,"source_chain":records,"formatter":{"original_sha256":FORMAT_ORIGINAL_SHA,"rows_sha256":FORMAT_ROWS_SHA},"old_fixture":{"path":FIXTURE,"bytes":11126,"sha256":FIXTURE_SHA,"blob":FIXTURE_BLOB},"current_fixture":{"path":FIXTURE,"bytes":len(f),"sha256":CURRENT_FIXTURE_SHA,"blob":CURRENT_FIXTURE_BLOB},"legacy_retained_test_sources_exact":True,"helper_only_changes":changes}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,default=Path.cwd());p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    a.out.write_text(json.dumps(verify(a.repo),sort_keys=True,indent=2)+"\n")

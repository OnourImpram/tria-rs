#!/usr/bin/env python3
"""Exact canonical/actual normalized R80 source and helper lineage."""
import argparse,hashlib,json,re,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
BASE="aee7c37ea6ec578dee799097fe0ab5b569d3ded1"
BASE_TREE="d8b9a8181076afda566c9b29bdca7289424b5d82"
BASE_PARENTS=["8fd6b8092151333c07eede2b0e9185e54edaaa2d","d356a2dccc2e3958cf548f953f3e53f3b37dd589"]
TEST="945b3df848d97765d74be01420bf1ff7710e8a65"
TEST_TREE="97136e91257989af5ece48be139bc3da79e54884"
OLD_HELPER="838d547445bb869769c242b3ccc2e8f65d4208c9"
OLD_HELPER_TREE="efc9fbb52e9895115d954ec7892850e0a8fee253"
PRE="bde819bc5e7f62cba13189f6cc0b0e7b6e95d9d6";PRE_TREE="2a5f9b3b77d925d8238afae3d64aa02055bf6455"
PRODUCT="3655496ad184d278b2dc80e9c1e6fb333362ca32";PRODUCT_TREE="db72a6df632e4ffb3c33490a935333c59c2b65f8"
FORMAT_ORIGINAL_SHA="b34ca8c11f0f12ac3055b4bce8d00b0f1125ab0ad0edbcfa453d9796c2490211";FORMAT_ROWS_SHA="b8e3fe8fc417d57cd13fcc9ad6a0f9c703759476e6526036a10e9a1207079172"
CURRENT_SOURCE_SHA="e12e0816fdc1d556a4b61656e595d780e56dbaa22e068718ccc684f5258f29a8";CURRENT_SOURCE_COUNT=164
FIXTURE="crates/tria-geometry/tests/r80_sampled_tube_transport.rs"
PRODUCT_PATH="crates/tria-geometry/src/advanced.rs"
DOC_PATH="docs/SAMPLED_TUBE_TRANSPORT.md"
OLD_FIXTURE_SHA="1c87f1faacbf72a025634db1abfb5b860e7dd618f89d5053348d987d9736c22e"
OLD_PRODUCT_SHA="3e4a33852bf035d37b4bd1273813be7774539c91d66af9895eb097f1c0a04608"
PRE_PRODUCT_SHA="7e7bdbc1586ff73037beb96046e7027524e4e2c60f12eb8d593f62dc596559df"
CURRENT_FIXTURE_SHA="a7e4c90280383bb2dfa952180608f2bb1510a1b6590d780f56f7d1664a833ff4"
CURRENT_PRODUCT_SHA="ff179763d7e329ada39dfbe43889e55520c01d9cf81172a613a6ab3e4e46997a"
DOC_SHA="2ce806d394d5ea764f48c65d12ee8211edd672451c7ab3f75e94e484d4407825"
ROOTS=("tria","tria-animation","tria-assets","tria-audio","tria-camera","tria-extras","tria-geometry","tria-lod","tria-math","tria-particles","tria-physics","tria-render","tria-scene","tria-shader","tria-shadows","tria-splats","tria-text")
PATHS=["Cargo.toml","Cargo.lock"]+[x for r in ROOTS for x in (f"crates/{r}/Cargo.toml",f"crates/{r}/src")]+["crates/tria-geometry/tests/facing.rs","crates/tria/tests/v04_integration.rs"]
OLD_SOURCE_SHA="a66c8fc347368083fc0b5ff853b38de1504fa0648b3086979a8d30da2d5bb6b0"
def git(repo,*a):return subprocess.check_output(["git","-C",str(repo),*a])
def identity(repo,c):
    b,t=git(repo,"show","-s","--format=%H %T",c).decode().split()
    hdr=git(repo,"cat-file","-p",c).split(b"\n\n",1)[0].decode().splitlines()
    return [b,t,*[v.split()[1] for v in hdr if v.startswith("parent ")]]
def verify(repo):
    assert all(re.fullmatch("[0-9a-f]{40}",x) for x in (PRE,PRE_TREE,PRODUCT,PRODUCT_TREE))
    assert all(re.fullmatch("[0-9a-f]{64}",x) for x in (FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,CURRENT_SOURCE_SHA,CURRENT_FIXTURE_SHA,CURRENT_PRODUCT_SHA))
    assert identity(repo,BASE)==[BASE,BASE_TREE,*BASE_PARENTS]
    assert identity(repo,TEST)==[TEST,TEST_TREE,BASE]
    assert identity(repo,OLD_HELPER)==[OLD_HELPER,OLD_HELPER_TREE,TEST]
    assert identity(repo,PRE)==[PRE,PRE_TREE,TEST]
    assert identity(repo,PRODUCT)==[PRODUCT,PRODUCT_TREE,PRE]
    head=identity(repo,"HEAD")
    assert head[2:]==[PRODUCT] and not git(repo,"status","--porcelain","--untracked-files=no")
    before=git(repo,"ls-tree","-r",BASE,"--",*PATHS)
    assert len(before.splitlines())==163 and H(before)==OLD_SOURCE_SHA
    assert before==git(repo,"ls-tree","-r",TEST,"--",*PATHS)==git(repo,"ls-tree","-r",OLD_HELPER,"--",*PATHS)
    current=git(repo,"ls-tree","-r",PRODUCT,"--",*PATHS)
    assert len(current.splitlines())==CURRENT_SOURCE_COUNT and H(current)==CURRENT_SOURCE_SHA and current==git(repo,"ls-tree","-r","HEAD","--",*PATHS)
    assert H(git(repo,"show",TEST+":"+FIXTURE))==OLD_FIXTURE_SHA and H(git(repo,"show",PRE+":"+FIXTURE))==OLD_FIXTURE_SHA
    assert H(git(repo,"show",TEST+":"+PRODUCT_PATH))==OLD_PRODUCT_SHA and H(git(repo,"show",PRE+":"+PRODUCT_PATH))==PRE_PRODUCT_SHA
    direct={}
    for p,h in [(FIXTURE,CURRENT_FIXTURE_SHA),(PRODUCT_PATH,CURRENT_PRODUCT_SHA),(DOC_PATH,DOC_SHA)]:
        b=(repo/p).read_bytes();assert H(b)==h and b==git(repo,"show",PRODUCT+":"+p)
        direct[p]={"bytes":len(b),"sha256":h,"blob":git(repo,"rev-parse","HEAD:"+p).decode().strip()}
    changes=git(repo,"diff","--name-status",PRODUCT,"HEAD").decode().splitlines()
    assert changes and all(len(l.split("\t"))==2 and (l.split("\t")[1]==".github/workflows/ci.yml" or l.split("\t")[1].startswith(("scripts/r80-","scripts/verify-r80-",".github/workflows/r80-"))) for l in changes)
    return {"classification":"exact_corrected_product_and_frozen_actual_old_source","head":head,"normalized":[PRODUCT,PRODUCT_TREE,PRE],"preformat":[PRE,PRE_TREE,TEST],"old_helper":[OLD_HELPER,OLD_HELPER_TREE,TEST],"test":[TEST,TEST_TREE,BASE],"base":[BASE,BASE_TREE,*BASE_PARENTS],"actual_formatter_original_sha256":FORMAT_ORIGINAL_SHA,"actual_formatter_rows_sha256":FORMAT_ROWS_SHA,"old_native_source_entries":163,"old_native_source_sha256":OLD_SOURCE_SHA,"current_native_source_entries":CURRENT_SOURCE_COUNT,"current_native_source_sha256":CURRENT_SOURCE_SHA,"direct":direct,"helper_only_changes":changes}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,default=Path.cwd());p.add_argument("--out",type=Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(verify(a.repo),sort_keys=True,indent=2)+"\n")

#!/usr/bin/env python3
"""Exact R86 corrected owner source closure; bind normalized Git and byte pins only after formatter."""
import hashlib,json,os,pathlib,re,subprocess
if not __debug__:raise RuntimeError("strict assertions mandatory")
ROOT=pathlib.Path.cwd().resolve();HERE=pathlib.Path(__file__).resolve().parent
BASE="3f928c115d7b200ce60cceada805025ab216a18b";BASE_TREE="e3b972e1166dc280f12ffde8afb1cb370a3fd9de"
V1="fcd97a0697c7ab134dd668456ab0715a26687915";V1_TREE="32c810e002afdd05c056697ace9c76b45eb68275"
V2="d8573f7b834a13e6554901a1245949b29e8a1321";V2_TREE="becb30780ec7e5c486c7fef65b3529b1d1ad405d"
PRE="cd582de0d97fb8ed2efcf78179603b5876836671";PRE_TREE="be21b23230b4f159e2d31ef2e67f74517d1a2f8d"
NORM="bc802e78a9ed8dee4db80cac616c31d847eb4355";NORM_TREE="abecdbf5c032a81491cd16e432d6b3d6de65e1ce";NORM_CLOSURE="e0b9a40f4ed6d5ae1d7b8bfa1909a2b1deaf01529838cc5d70c63297ed223c8a"
FIXTURE="crates/tria-geometry/tests/r86_closest_surface_exact_zero.rs"
PRODUCT="crates/tria-geometry/src/bvh/closest_surface.rs"
ROOTS=["Cargo.toml","Cargo.lock","rust-toolchain.toml","rustfmt.toml","crates/tria-geometry","crates/tria-math"]
H=lambda b:hashlib.sha256(b).hexdigest()
def git(*a):return subprocess.check_output(["git","-C",str(ROOT),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def bound(ref,tree,parent):
    assert all(re.fullmatch("[0-9a-f]{40}",x) for x in (ref,tree,parent))
    assert git("show","-s","--format=%H%n%T%n%P",ref).decode().splitlines()==[ref,tree,parent]
bound(V1,V1_TREE,BASE);bound(V2,V2_TREE,BASE);bound(PRE,PRE_TREE,V2);bound(NORM,NORM_TREE,PRE)
assert git("show","-s","--format=%T",BASE).decode().strip()==BASE_TREE
helper=os.environ["GITHUB_SHA"];assert re.fullmatch("[0-9a-f]{40}",helper)
assert git("rev-parse","HEAD","HEAD^").decode().splitlines()==[helper,NORM]
assert git("show","-s","--format=%P",helper).decode().split()==[NORM]
assert not git("status","--porcelain","--untracked-files=no")
assert git("diff","--name-status",V1,V2).decode().splitlines()==["M\tapps/studio/src/r86_local_ibl_tests.rs"]
old=git("ls-tree","-r",V1,"--",*ROOTS)
assert len(old.splitlines())==90 and H(old)=="0f948e4a5d0d6a8b956c7ddced44e8b9ab9b7cff2b82a6cf24d107186e264553" and old==git("ls-tree","-r",V2,"--",*ROOTS)
assert git("diff","--name-status",V2,PRE,"--",*ROOTS).decode().splitlines()==["M\t"+PRODUCT]
assert H(git("show",PRE+":"+PRODUCT))=="e983492f81811c3a0c5e83b9a0a3fef8ca1ea660f4321375b2326e913a7081f8"
assert H(git("show",PRE+":"+FIXTURE))=="ba21537634bba12c320730bfd250ed60351f394e9add6d7d91322356388ea5e4"
norm=git("ls-tree","-r",NORM,"--",*ROOTS)
assert len(norm.splitlines())==90 and H(norm)==NORM_CLOSURE and norm==git("ls-tree","-r",helper,"--",*ROOTS)
delta=git("diff","--name-status",NORM,helper).decode().splitlines()
assert delta and all(len(x.split("\t"))==2 and (x.split("\t")[1]==".github/workflows/ci.yml" or x.split("\t")[1].startswith((".github/workflows/r86-","scripts/r86-","scripts/verify-r86-"))) for x in delta)
pins=(HERE/"source-pins.sha256").read_bytes();wanted={}
for line in pins.decode().splitlines():
    m=re.fullmatch(r"([0-9a-f]{64})  (.+)",line);assert m and m[2] not in wanted;wanted[m[2]]=m[1]
assert set(wanted)=={x.split("\t")[1] for x in norm.decode().splitlines()}
for p,h in wanted.items():
    f=ROOT/p;assert f.is_file() and not f.is_symlink() and f.resolve()==f
    raw=f.read_bytes();assert H(raw)==h and raw==git("show",NORM+":"+p)
    if p not in (FIXTURE,PRODUCT):assert raw==git("show",V2+":"+p)
assert wanted[FIXTURE]=="f721d5c8525c3853cce1cfb3a2f9dc343bbb4248add203696bb6df6c275f0cf3" and wanted[PRODUCT]=="39ec4f32f3481db9b53741957956bacaaea3ae5f63eb9abedbb727c0d3813cbe"
print(json.dumps({"base":BASE,"base_tree":BASE_TREE,"canonical_v1":V1,"canonical_v1_tree":V1_TREE,"canonical_v2":V2,"canonical_v2_tree":V2_TREE,"preformat":PRE,"preformat_tree":PRE_TREE,"normalized":NORM,"normalized_tree":NORM_TREE,"closure_sha":H(norm),"old_scope_v1_v2_equal":True,"current_pins_exact":True,"source_manifest_sha":H(pins),"fixture_sha":wanted[FIXTURE],"product_sha":wanted[PRODUCT],"actual_helper":helper,"actual_helper_tree":git("rev-parse","HEAD^{tree}").decode().strip(),"helper_only_delta":delta},sort_keys=True))

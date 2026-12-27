#!/usr/bin/env python3
"""Pin corrected exact formatted R78 source and unchanged admitted old witness."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
BASE="860977d59977eb43b973dde5b2b6e5995aa0b95c";BASE_TREE="fd949c44a2362553485cae86de718d832626a163"
TEST_V1="a7a4923eb165f427b27b9c55055a26b60f91ec64";TEST_V1_TREE="2afcc2ff2b523959bb059eafebf3351a3fc7ac91"
TEST="23be97ba7bf73a95b1c237712fbca968f81b9129";TEST_TREE="3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa"
PRE="e403ee71bb84074e0be9cdc7a53a1937520e26aa";PRE_TREE="174b9c3d692a9625befd116214b84792417cc4e0"
CURRENT="ca01ede01161b7949b21c2042e667687a916ae67";CURRENT_TREE="9a8198cc405fcd0783657d3a115e530511329fdd"
CURRENT_NATIVE_DIGEST="bf39bf389d896e0b15ee2edfce88de090df2be52ac4c7a17a1b50ea847904e8d"
PRE_NATIVE_DIGEST="e4075874d33338b64206189b7c53abfcf124a2f1d17971db61924cf4b1fc65dc"
FORMAT_ORIGINAL_SHA="0f814c970a5b71e6fecceb38f535449f69ca2da83c1a3be799873cfa63fa6a2c";FORMAT_ROWS_SHA="94000a1f34f58c0f12cfd10191e163a8be605286d0149dcab9649b89cb706ed1"
CURRENT_FIXTURE_SHA="f176c4a67b9bcce704ade36dd0faaa57720d90650172772a99e62962170119ac"
CURRENT_TANGENT_SHA="f05735631684a6129ec8c9f5b034213e30314fdf260eec9b91558443b55bfbf6"
FIXTURE="crates/tria-geometry/tests/r78_uv_chart_tangents.rs"
TANGENT="crates/tria-geometry/src/tangent.rs"
NATIVE_ROOTS=["Cargo.toml","Cargo.lock"]+["crates/"+v for v in ("tria","tria-animation","tria-assets","tria-audio","tria-camera","tria-extras","tria-geometry","tria-lod","tria-math","tria-particles","tria-physics","tria-render","tria-scene","tria-shader","tria-shadows","tria-splats","tria-text")]
def H(raw):return hashlib.sha256(raw).hexdigest()
def row(b):return {"bytes":len(b),"sha256":H(b)}
def need(v,msg):
    if not v:raise AssertionError(msg)
def pin(root,out):
    need(all(re.fullmatch("[0-9a-f]{40}",x) for x in (PRE,PRE_TREE,CURRENT,CURRENT_TREE)) and all(re.fullmatch("[0-9a-f]{64}",x) for x in (CURRENT_NATIVE_DIGEST,PRE_NATIVE_DIGEST,FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,CURRENT_FIXTURE_SHA,CURRENT_TANGENT_SHA)),"bound actual normalization pins")
    def git(*a):return subprocess.check_output(["git","-C",str(root),*a])
    def lineage(v):return git("show","-s","--format=%H %T %P",v).decode().split()
    head=lineage("HEAD");base=lineage(BASE);v1=lineage(TEST_V1);test=lineage(TEST);pre=lineage(PRE);current=lineage(CURRENT)
    need(base[:2]==[BASE,BASE_TREE] and v1==[TEST_V1,TEST_V1_TREE,BASE] and test==[TEST,TEST_TREE,BASE] and pre==[PRE,PRE_TREE,TEST] and current==[CURRENT,CURRENT_TREE,PRE] and head[2:]==[CURRENT],"exact accepted/test sibling/preformat/normalized/helper lineage")
    need(head[0]==os.environ.get("GITHUB_SHA",head[0]) and not git("status","--porcelain","--untracked-files=no"),"exact clean event helper source")
    chain=[]
    for c,n,h in [(BASE,560,"aef91cfdf22217716c91c87092b03a6e2498012df46d88a401299e952c91fad2"),(TEST_V1,574,"861871ed83170bdc20aadafd894f09b349738a8af16c0236e58398aebff6f188"),(TEST,574,"861871ed83170bdc20aadafd894f09b349738a8af16c0236e58398aebff6f188"),(PRE,576,PRE_NATIVE_DIGEST),(CURRENT,576,CURRENT_NATIVE_DIGEST)]:
        b=git("ls-tree","-r",c,"--",*NATIVE_ROOTS);need(len(b.splitlines())==n and H(b)==h,"exact native inventory "+c);chain.append({"lineage":lineage(c),"nativeEntries":n,"nativeSHA256":h})
    need(not git("diff","--name-only",TEST_V1,TEST,"--",*NATIVE_ROOTS),"old V1->V2 whole native closure unchanged")
    need(git("ls-tree","-r","HEAD","--",*NATIVE_ROOTS)==git("ls-tree","-r",CURRENT,"--",*NATIVE_ROOTS),"helper only, corrected native source unchanged")
    f=git("show",TEST_V1+":"+FIXTURE);need(row(f)=={"bytes":8806,"sha256":"f5034d0acdbf5236b5cf11442f9e937bd104bc2096137c7aca43c19f858e417f"} and f==git("show",TEST+":"+FIXTURE)==git("show",PRE+":"+FIXTURE),"old exact frozen fixture until proven formatter")
    need(H(git("show",TEST+":"+TANGENT))=="9b4792e6ff4a0fd8d1827edcfbd6182083bf5bfa2cdb93e86a6430256de948ff" and H(git("show",PRE+":"+TANGENT))=="866002472ae41697568f31096e4b1180c7fb228b05c4d43fe51f42f02ef51561","exact old and owner product before formatter")
    paths=[TANGENT,FIXTURE,"crates/tria-geometry/src/mesh.rs","crates/tria-geometry/src/lib.rs","crates/tria-math/src/vec3.rs","crates/tria/tests/v04_integration.rs"]
    direct={p:row((root/p).read_bytes()) for p in paths};need(all((root/p).read_bytes()==git("show",CURRENT+":"+p) for p in paths),"direct exact corrected native files")
    need(direct[FIXTURE]["sha256"]==CURRENT_FIXTURE_SHA and direct[TANGENT]["sha256"]==CURRENT_TANGENT_SHA,"exact actual normalized tangent implementation and fixture")
    out.write_text(json.dumps({"head":head,"sourceChain":chain,"formatterOriginalSHA256":FORMAT_ORIGINAL_SHA,"formatterRowsSHA256":FORMAT_ROWS_SHA,"direct":direct},sort_keys=True,indent=2)+"\n")
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--out",type=Path,required=True);a=p.parse_args();pin(a.root.resolve(),a.out.resolve())

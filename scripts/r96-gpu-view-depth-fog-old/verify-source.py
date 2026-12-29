#!/usr/bin/env python3
"""Exact old R96 native GPU source closure against root-admitted R95 main."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
MAIN="d7da43f150bd43a88bb3b0325ce34152840814c6"
MAIN_TREE="db55b58e6f302ae1adfcb36ed650deeb72778d31"
PRIOR_NORMALIZED="bfae96e64d42de842e57aca5f409b1b2f1ca1697"
PRIOR_NORMALIZED_TREE="395df1fc5e709a960ad18cbec401bad2360fab70"
CANONICAL="7b95a74b82483605d5a48d68efc9426ca6cbc601"
CANONICAL_TREE="2d93a058a61005eedf65e9984d922b32a26387ca"
SOURCE_MAP_SHA="68e71ea3ededc5333f27fd842a8d86a820ae3d6492ed7f85d0d279786fcd0981"
SOURCE_COUNT=1084
SOURCE_BYTES=14942075
STUDIO="scripts/r96-studio-import-recovery/verify-recovery.py"
STUDIO_SHA="5b4407ce7f907f0ea3b0f4974f43d60b56c44f0bcf6a985e175b513862a6f3be"
FROZEN={
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_api.rs": {
    "bytes": 618,
    "sha256": "f8d0f495c6f63a8c7bda39da7ac7f63e38bd3e1c3d2ef339c254eb909393804f",
    "blob": "f42139e84416a34f3948b9ba452b825c5bf3ac59",
    "mode": "100644"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_desired.rs": {
    "bytes": 2113,
    "sha256": "ee69a3aaa69814642f51eb348fa95dc1656711b23dad79385543d15acb1bc262",
    "blob": "be8ff31191c45bcb3fbd1f48b7af9e4ef7999765",
    "mode": "100644"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_legacy.rs": {
    "bytes": 296,
    "sha256": "31abaa0465f78c2dabb001e9e40c1bb8e1b8a9a96a59a6e86af5633ee18fc57c",
    "blob": "07a7cd439831792b3efb2fbb3c702fd623f0e461",
    "mode": "100644"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs": {
    "bytes": 43978,
    "sha256": "e09dcb9443497ac2654d25cbfc64f6cf2777d073bef325971c0632447b1ff6bc",
    "blob": "6a6ffc7e23f2a6972364effdc60ed109efbc3a61",
    "mode": "100644"
  },
  "scripts/r96-gpu-view-depth-fog/verify.py": {
    "bytes": 24201,
    "sha256": "41144fbc1834c78aed6aa0c4e8c42e5fa81194470b99eddd7e2b169942a04b74",
    "blob": "e56197d5c48fda95528f5342250170fd9704ccb7",
    "mode": "100644"
  }
}
RETAINED_R95={
  "crates/tria-wgpu/README.md": {
    "blob": "89675822d9badce8685bedbd3e515323b2d46b48",
    "bytes": 14417,
    "mode": "100644",
    "sha256": "b77a2c3ef2c3c5aae6334a5d4dc0ff3946f8254024ea7d6c727cb1f00e78fca1"
  },
  "crates/tria-wgpu/shaders/anisotropy_maps.wgsl": {
    "blob": "7418ede85669bbaae19f2483824fcf265969ef6e",
    "bytes": 3112,
    "mode": "100644",
    "sha256": "99cd97abfcfe208d3d70c61390014297e0bf24ecf6bd2143432f1591988f89dc"
  },
  "crates/tria-wgpu/src/anisotropy_maps.rs": {
    "blob": "4d26a5d6ca9d71380158464defa81d38687480c8",
    "bytes": 21940,
    "mode": "100644",
    "sha256": "213596a024c8094b64fe62110be9915440c5aabefa0598cfaa184b5b9a1ab7d4"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "blob": "20d936c56bc8dc1175191ce4960a7f7d201f36ad",
    "bytes": 314225,
    "mode": "100644",
    "sha256": "168efa195f606ca96bcc6941fc65af2740fe2204f966b2692dfb7c58e5774c13"
  },
  "crates/tria-wgpu/src/lib.rs": {
    "blob": "2e76b680c3ab591df8036b3fceef3b38171e2aa4",
    "bytes": 3354,
    "mode": "100644",
    "sha256": "cce48250946e2074f6772384f5e67c5f2b9de8a5d08b1179184dc54291f3729a"
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "blob": "e4b627041abcece7a17e678fd9efdce325751576",
    "bytes": 24815,
    "mode": "100644",
    "sha256": "0b63931f330d3fbda4f8aecdece02f498079efca367da35605d93d8e00ec8720"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_api.rs": {
    "blob": "344c62bdc2a806d4464c75e0b3113aa1fbba8ccc",
    "bytes": 778,
    "mode": "100644",
    "sha256": "2a208b8362c6f4fe26feb2f5edb5e5740ce6ad7691db66171fd7bcc5e6886462"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_desired.rs": {
    "blob": "d63df6db2d9f1eeafb339306bc7e3d2adc0cf5f1",
    "bytes": 2035,
    "mode": "100644",
    "sha256": "8f45ff721ff479bee4a0c3d4ce628b60fb3378ffe4dcaafba3011595fdb5562d"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_legacy.rs": {
    "blob": "9cfebf51f826e3ec3f173900c85042982b0a4c89",
    "bytes": 312,
    "mode": "100644",
    "sha256": "09a83091f28c3acdf81d76565f039afbf6ea55aecab93863e8d34055bfc3c7dc"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_support/mod.rs": {
    "blob": "43c53bffa64b62e114bd8bbb71300c8a9840f842",
    "bytes": 51811,
    "mode": "100644",
    "sha256": "0d6fc6f4e4bdb2030891ad922597087cf01db147ed366476f607505741ace106"
  },
  "scripts/r95-gpu-anisotropy-maps/verify.py": {
    "blob": "21d0b2292fe0dbc62e20fb1b2cfd246793618f20",
    "bytes": 29386,
    "mode": "100644",
    "sha256": "a91587050f0c6260a2fbfd7753ca1db8fb0f33be2217960df33abad99d230d31"
  }
}
OLD_TOP={".gitattributes","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml",
    "scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py",
    "scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py",
    "scripts/r93-gpu-ibl-occlusion/verify.py","scripts/r94-gpu-sheen-maps/verify.py",
    "scripts/r95-gpu-anisotropy-maps/verify.py"}
TOP=OLD_TOP|{"scripts/r96-gpu-view-depth-fog/verify.py",STUDIO}
def need(x,m):
    if not x:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def git(*args):
    return subprocess.check_output(["git",*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def identity(commit):
    need(git("rev-parse",commit).decode().strip()==commit,"exact Git commit")
    raw=git("cat-file","commit",commit)
    need(hashlib.sha1(b"commit "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==commit,"raw Git commit identity "+commit)
    head=raw.split(b"\n\n",1)[0].splitlines();trees=[x[5:].decode()for x in head if x.startswith(b"tree ")]
    parents=[x[7:].decode()for x in head if x.startswith(b"parent ")]
    need(len(trees)==1,"one exact commit tree")
    return trees[0],parents
def closure(commit):
    rows={}
    for entry in git("ls-tree","-r","-z",commit).split(b"\0"):
        if not entry:continue
        spec,p=entry.split(b"\t",1);p=p.decode()
        if not(p.startswith("crates/")or p in TOP):continue
        mode,typ,blob=spec.decode().split()
        need(typ=="blob"and mode in ("100644","100755")and p not in rows,"unique regular full native crate source "+p)
        rows[p]=(mode,blob)
    return rows
def row(p,b,mode,blob):
    need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==blob,"exact reconstructed Git blob "+p)
    return {"mode":mode,"blob":blob,"bytes":len(b),"sha256":sha(b)}
def main():
    need(len(sys.argv)==2,"usage: verify-source.py exact-helper-head")
    helper=sys.argv[1];need(git("rev-parse","HEAD").decode().strip()==helper,"exact checked helper")
    t,parents=identity(helper);need(parents==[CANONICAL],"helper sole exact test-only canonical parent")
    need(identity(CANONICAL)==(CANONICAL_TREE,[MAIN]),"canonical sole root-admitted main parent")
    need(identity(MAIN)[0]==MAIN_TREE,"exact root-admitted R95 main tree")
    need(identity(PRIOR_NORMALIZED)[0]==PRIOR_NORMALIZED_TREE,"exact previous native actual normalized source")
    need(not git("status","--porcelain","--untracked-files=all"),"clean helper checkout")
    b=Path(__file__).with_name("source-pins.json").read_bytes()
    need(sha(b)==SOURCE_MAP_SHA,"literal owner source map")
    pins=strict(b);actual=closure(CANONICAL);prior=closure(MAIN)
    need(prior==closure(PRIOR_NORMALIZED),"entire native crates and retained official guard source literal from actual normalized R95 through main")
    need(closure(helper)==actual and set(pins)==set(actual) and TOP<=set(actual),"whole canonical crate closure and exact helper source")
    need(SOURCE_COUNT==len(pins)and SOURCE_BYTES==sum(d["bytes"]for d in pins.values()),"complete owner source inventory")
    own={n for n in set(actual)|set(prior) if (n.startswith("crates/tria-wgpu/")or n.startswith("scripts/r96-gpu-view-depth-fog/"))and actual.get(n)!=prior.get(n)}
    need(own==set(FROZEN)and not(set(FROZEN)&set(prior)) and all(pins[n]==v for n,v in FROZEN.items()),"only exact five additive GPU test/guard paths; no product edit")
    need(all(actual.get(n)==prior.get(n) and n in prior for n in OLD_TOP),"unchanged old Cargo and GPU verifier source rows")
    need(all(pins[n]==v and actual[n]==prior[n] for n,v in RETAINED_R95.items()),"exact prior normalized/admitted R95 product and fixtures unchanged")
    need(pins[STUDIO]["sha256"]==STUDIO_SHA,"final exact combined Studio test guard")
    index={}
    for ent in git("ls-files","--stage","-z").split(b"\0"):
        if not ent:continue
        spec,name=ent.split(b"\t",1);mode,blob,stage=spec.decode().split();name=name.decode()
        if name in actual:
            need(name not in index and stage=="0","unique tracked source stage "+name)
            index[name]=(mode,blob)
    need(index==actual,"complete tracked source index same canonical tree")
    for n,(mode,blob) in actual.items():
        path=Path(n);root=Path.cwd().resolve()
        need(path.is_file() and not path.is_symlink() and path.resolve()==root/path,"regular checkout source "+n)
        need(row(n,path.read_bytes(),mode,blob)==pins[n],"complete tracked direct source bytes "+n)
    for n,v in RETAINED_R95.items():
        need(row(n,git("show",MAIN+":"+n),*prior[n])==v,"historical root-admitted R95 direct Git bytes "+n)
    print(json.dumps({"schema":"tria-r96-native-gpu-old-source-v1","helper":helper,"helperTree":t,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"main":MAIN,"mainTree":MAIN_TREE,"previousNormalized":PRIOR_NORMALIZED,"previousNormalizedTree":PRIOR_NORMALIZED_TREE,"priorWholeClosureLiteral":True,"paths":len(pins),"sourceBytes":SOURCE_BYTES,"sourceMap":{"bytes":len(b),"sha256":sha(b)},"frozenFixturePaths":len(FROZEN),"retainedR95ExactPaths":len(RETAINED_R95),"combinedStudioGuard":{"path":STUDIO,"sha256":STUDIO_SHA},"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

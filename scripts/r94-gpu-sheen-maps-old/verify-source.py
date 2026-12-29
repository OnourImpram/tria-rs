#!/usr/bin/env python3
"""Exact old R94 helper source closure against accepted R93 main and canonical."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
MAIN="3b525c95b7b272b73f0997abf4ec4d05ad6b2012"
MAIN_TREE="cf855da086c16c0bd4e1155e61cb7d9a460918e1"
CANONICAL="d3a90af81661d5ac10ca9b97020cd17813b21905"
CANONICAL_TREE="2d1863b594547b0ccc7e087f597107ce52704a9c"
SOURCE_MAP_SHA="7b7d1e020223e21f24149d2de40fb31a3c1d7dd1f6bd1b6116a2268af4de9977"
SOURCE_COUNT=1043
SOURCE_BYTES=14252437
STUDIO="scripts/r94-studio-selected-branch-glb/verify-selected-branch.py"
STUDIO_SHA="32fe6985f53d42e5914f132aaed7137bfa5e4debc47aabf99d089f38d5a7720b"
FROZEN={
  "crates/tria-wgpu/tests/r94_gpu_sheen_maps_api.rs": {
    "blob": "e0b755b445ab7e266c811c00d469655ea5e33f7a",
    "mode": "100644",
    "bytes": 686,
    "sha256": "df3f2edbd64959fffced529baabada23447c4d77e6f270c33a21dd239adf12c4"
  },
  "crates/tria-wgpu/tests/r94_gpu_sheen_maps_desired.rs": {
    "blob": "f70e74c02dda747e4711d39a5e8ce1edaf47e5df",
    "mode": "100644",
    "bytes": 2283,
    "sha256": "8bc281b0ed48bcd83a80495c70d4774c2735f51749b0adc930490208d413e242"
  },
  "crates/tria-wgpu/tests/r94_gpu_sheen_maps_legacy.rs": {
    "blob": "1cd3ba08ecf1be6aca9e973f10516af8accbf55c",
    "mode": "100644",
    "bytes": 290,
    "sha256": "c9db71f225dfdbacd0a1829ec960026282e8b094b2eb96bb8810ee5ba6b796f1"
  },
  "crates/tria-wgpu/tests/r94_gpu_sheen_maps_support/mod.rs": {
    "blob": "608e7f84e5790c39d2338f60f35e808165243d0c",
    "mode": "100644",
    "bytes": 50084,
    "sha256": "6976624e4126c381292a5d86f10533903bfeededf88ec35049bb9777aae6b28b"
  },
  "scripts/r94-gpu-sheen-maps/verify.py": {
    "blob": "46ab552d9d73de4abd551d2b43580f3f5c2b1c31",
    "mode": "100644",
    "bytes": 27353,
    "sha256": "e48f87a25a64268cd16ddef4e090cc3e330739875d3b6f5b3b47e9568c1f5b3b"
  }
}
RETAINED_R93={
  "crates/tria-wgpu/README.md": {
    "blob": "a224309f7b71253272613c84f71a37ab1093758f",
    "bytes": 11545,
    "mode": "100644",
    "sha256": "04067b77d23214c42f6cb52c68ddd7a4e0364b6da33c67535887a18f7de0e082"
  },
  "crates/tria-wgpu/shaders/ibl_occlusion.wgsl": {
    "blob": "b776bf7ffe3e4484d44edab63567317340fd3db5",
    "bytes": 710,
    "mode": "100644",
    "sha256": "277b7a69944b8c0f9a22cf0f52c75b44244f592cce3e0d34af1bc71a809b7922"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "blob": "a8947d9f6f848ecc280baa362eeaa3eb32095902",
    "bytes": 304210,
    "mode": "100644",
    "sha256": "9fb9632bb8aca0043f8a4ccd4b8c518253faece6866536676ec2524f92585535"
  },
  "crates/tria-wgpu/src/ibl_occlusion.rs": {
    "blob": "5e56986fbbc90e51446763664cfd19b51670f8d9",
    "bytes": 22594,
    "mode": "100644",
    "sha256": "eb0e3fca201a242bdce03e06698a124c7bd88e3606da99b794554461cf923aa3"
  },
  "crates/tria-wgpu/src/lib.rs": {
    "blob": "2b00b25d2b03c812110715da52f66bacabf6410d",
    "bytes": 3028,
    "mode": "100644",
    "sha256": "aadfbe9da2cfec1abbaa156d8b13c3422962f9dbabd3a02d0dc6e9f675fc5250"
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "blob": "99e6191686e63d66582b67800099aae4b8307154",
    "bytes": 21196,
    "mode": "100644",
    "sha256": "1b514bd040479985ebc2c705548da9aded884fd3edf8015ea55e31ca58b373ab"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_api.rs": {
    "blob": "616f555c5397a3c41e3bd6a4f6e74b1afd2785ae",
    "bytes": 502,
    "mode": "100644",
    "sha256": "ecbc6ed705b68df492382f30e7fad42efc3d2b14b21ed0bdd90bbd4751e1be25"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_desired.rs": {
    "blob": "06fb51ff148b61ed34f47c038c1c541d6cbef85c",
    "bytes": 1595,
    "mode": "100644",
    "sha256": "28cb82ff422b03c8f7b07739030bedeaaca6a782df2ca2e04a885d98a418492b"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_legacy.rs": {
    "blob": "17a65a318d3c3f411da362cc4c0a434fc4a6f70a",
    "bytes": 298,
    "mode": "100644",
    "sha256": "ed2b3c91362e276c178739b27b53ce82a48967cc72369be36cc52a256c9b9470"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_support/mod.rs": {
    "blob": "41000f82c8f004eed87b6598ca63e5e688199627",
    "bytes": 44794,
    "mode": "100644",
    "sha256": "76e51fceb973871435d903fe45579820c91e5d97c7571eeab6eb458099c957b2"
  },
  "scripts/r93-gpu-ibl-occlusion/verify.py": {
    "blob": "d58b1d98f3577fb5e64b49c1bc55a89578cf6931",
    "bytes": 23160,
    "mode": "100644",
    "sha256": "96abe3b9f89f8529f5913b6994d664f15cd8d62eec5a35182f6767fd216c02b3"
  }
}
OLD_TOP={".gitattributes","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml",
    "scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py",
    "scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py",
    "scripts/r93-gpu-ibl-occlusion/verify.py"}
TOP=OLD_TOP|{"scripts/r94-gpu-sheen-maps/verify.py",STUDIO}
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
    need(identity(CANONICAL)==(CANONICAL_TREE,[MAIN]),"canonical sole accepted main parent")
    need(identity(MAIN)[0]==MAIN_TREE,"exact accepted prior R93 tree")
    need(not git("status","--porcelain","--untracked-files=all"),"clean helper checkout")
    b=Path(__file__).with_name("source-pins.json").read_bytes()
    need(sha(b)==SOURCE_MAP_SHA,"literal owner source map")
    pins=strict(b);actual=closure(CANONICAL);prior=closure(MAIN)
    need(closure(helper)==actual and set(pins)==set(actual) and TOP<=set(actual),"whole canonical crate closure and exact helper source")
    need(SOURCE_COUNT==len(pins)and SOURCE_BYTES==sum(d["bytes"]for d in pins.values()),"complete owner source inventory")
    own={n for n in set(actual)|set(prior) if (n.startswith("crates/tria-wgpu/")or n.startswith("scripts/r94-gpu-sheen-maps/"))and actual.get(n)!=prior.get(n)}
    need(own==set(FROZEN)and not(set(FROZEN)&set(prior)) and all(pins[n]==v for n,v in FROZEN.items()),"only exact five additive GPU test/guard paths; no product edit")
    need(all(actual.get(n)==prior.get(n) and n in prior for n in OLD_TOP),"unchanged old Cargo and GPU verifier source rows")
    need(all(pins[n]==v and actual[n]==prior[n] for n,v in RETAINED_R93.items()),"exact prior normalized/admitted R93 product and fixtures unchanged")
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
        # Exact reconstructed SHA1 of the tracked blob, plus separate expected
        # SHA256 and byte-length; canonical/helper tree pins checked above.
        need(row(n,path.read_bytes(),mode,blob)==pins[n],"complete tracked direct source bytes "+n)
    for n,v in RETAINED_R93.items():
        need(row(n,git("show",MAIN+":"+n),*prior[n])==v,"historical accepted R93 direct Git bytes "+n)
    print(json.dumps({"schema":"tria-r94-native-gpu-old-source-v1","helper":helper,"helperTree":t,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"main":MAIN,"mainTree":MAIN_TREE,"paths":len(pins),"sourceBytes":SOURCE_BYTES,"sourceMap":{"bytes":len(b),"sha256":sha(b)},"frozenFixturePaths":len(FROZEN),"retainedR93ExactPaths":len(RETAINED_R93),"combinedStudioGuard":{"path":STUDIO,"sha256":STUDIO_SHA},"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

#!/usr/bin/env python3
"""Exact old R95 helper source closure against accepted R94 main and canonical."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
MAIN="0731e1a952ef822f22d5fb06f9b22034133d00d1"
MAIN_TREE="fba0c244d55cec7f75e333a726ad1a1f27dfd27b"
CANONICAL="e0ac98b310f71cc1a9965a564c9c57d208a52043"
CANONICAL_TREE="fbc1d1b15370dd1ee43030f994654a14009f5b40"
SOURCE_MAP_SHA="1fc5b1eb53210013d2de0598d46cc83e3fecece43b5d6e181e2c3b65625682ae"
SOURCE_COUNT=1063
SOURCE_BYTES=14522377
STUDIO="scripts/r95-studio-imported-transform/verify-imported-transform.py"
STUDIO_SHA="807fa859cda6e060ecfdf28fee0983103db1aeef93c48fa043dab27426ee8b5e"
FROZEN={
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_api.rs": {
    "blob": "b9e9d45299480a0a524bc18bf68e8340c0c832de",
    "mode": "100644",
    "bytes": 711,
    "sha256": "11a85eadd7d3c27a6835037d77ca9680ce7491fa12a4e559c2159a523773b630"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_desired.rs": {
    "blob": "edd524f97ab5c3a56beda00c9ea4d4048fdc9eda",
    "mode": "100644",
    "bytes": 1856,
    "sha256": "a188dba13ee56bc62f746112e7a694b903a06fc5e5fa2c69233e1e5c3aa2d19f"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_legacy.rs": {
    "blob": "07220827d39df09160a2309869cbfa80b0cbf44e",
    "mode": "100644",
    "bytes": 311,
    "sha256": "a149e9d5fbdf34a13282b7a6442f601f381154c4b82bacbf8429add2bf745023"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_support/mod.rs": {
    "blob": "72ab3e3c9d56aab4bc983fe1b0ee2446a1085468",
    "mode": "100644",
    "bytes": 42509,
    "sha256": "add65bee6512faa31eadd9c8cb1e08aed1bf7740ae69ebca4852b52f156273b5"
  },
  "scripts/r95-gpu-anisotropy-maps/verify.py": {
    "blob": "21d0b2292fe0dbc62e20fb1b2cfd246793618f20",
    "mode": "100644",
    "bytes": 29386,
    "sha256": "a91587050f0c6260a2fbfd7753ca1db8fb0f33be2217960df33abad99d230d31"
  }
}
RETAINED_R94={
  "crates/tria-wgpu/README.md": {
    "blob": "9f6130c852c86446aac035033f9df5b2cde2a213",
    "bytes": 12687,
    "mode": "100644",
    "sha256": "68413ec35910dc537db0d7299d5d90996126abce548f720eaeef7bf23160dfc0"
  },
  "crates/tria-wgpu/shaders/sheen_maps.wgsl": {
    "blob": "e597b090cf9e799a68cc1cd89b0e0b87d115ba1f",
    "bytes": 1782,
    "mode": "100644",
    "sha256": "be87619568a30228a29d8d3a8d206bc39ae548ba9c569465cb4507b640687fea"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "blob": "11605b57f24f106146b64718a09378ed8e2ea2c7",
    "bytes": 309291,
    "mode": "100644",
    "sha256": "17cf26650fea59613ef8e1067967de06e5cd868d952d8cab8a165580821b3bb9"
  },
  "crates/tria-wgpu/src/lib.rs": {
    "blob": "fa1519bbdd9ca8e9a963d9b32fd53ec048d7d190",
    "bytes": 3188,
    "mode": "100644",
    "sha256": "8a8940bd3db691cff811a21514c84bf27a15be2b66b489c567d8f20086c3f4ca"
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "blob": "7a7ce89fbfbc7426a61e8f5575263c3e9781c056",
    "bytes": 23857,
    "mode": "100644",
    "sha256": "dc2d38715ab9f4768030bc93591232a84770bf64a4b6bbc644a78f6e2e02e165"
  },
  "crates/tria-wgpu/src/sheen_maps.rs": {
    "blob": "1bd10eafee37ddabc118690353382c98432dfba5",
    "bytes": 18395,
    "mode": "100644",
    "sha256": "958418c35375bf37594209ebb11698a51e5a091e700d00625a492605e31ae30d"
  },
  "crates/tria-wgpu/tests/r94_gpu_sheen_maps_api.rs": {
    "blob": "e0b755b445ab7e266c811c00d469655ea5e33f7a",
    "bytes": 686,
    "mode": "100644",
    "sha256": "df3f2edbd64959fffced529baabada23447c4d77e6f270c33a21dd239adf12c4"
  },
  "crates/tria-wgpu/tests/r94_gpu_sheen_maps_desired.rs": {
    "blob": "f70e74c02dda747e4711d39a5e8ce1edaf47e5df",
    "bytes": 2283,
    "mode": "100644",
    "sha256": "8bc281b0ed48bcd83a80495c70d4774c2735f51749b0adc930490208d413e242"
  },
  "crates/tria-wgpu/tests/r94_gpu_sheen_maps_legacy.rs": {
    "blob": "1cd3ba08ecf1be6aca9e973f10516af8accbf55c",
    "bytes": 290,
    "mode": "100644",
    "sha256": "c9db71f225dfdbacd0a1829ec960026282e8b094b2eb96bb8810ee5ba6b796f1"
  },
  "crates/tria-wgpu/tests/r94_gpu_sheen_maps_support/mod.rs": {
    "blob": "16d9934aae6d0a3637dde29590dfbb3c748b7b6b",
    "bytes": 50701,
    "mode": "100644",
    "sha256": "68c1e3fb979f36b799e261923bbdc9cdcbd23d16921da39cf4a19429c4db0291"
  },
  "scripts/r94-gpu-sheen-maps/verify.py": {
    "blob": "46ab552d9d73de4abd551d2b43580f3f5c2b1c31",
    "bytes": 27353,
    "mode": "100644",
    "sha256": "e48f87a25a64268cd16ddef4e090cc3e330739875d3b6f5b3b47e9568c1f5b3b"
  }
}
OLD_TOP={".gitattributes","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml",
    "scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py",
    "scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py",
    "scripts/r93-gpu-ibl-occlusion/verify.py","scripts/r94-gpu-sheen-maps/verify.py"}
TOP=OLD_TOP|{"scripts/r95-gpu-anisotropy-maps/verify.py",STUDIO}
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
    need(identity(MAIN)[0]==MAIN_TREE,"exact accepted prior R94 tree")
    need(not git("status","--porcelain","--untracked-files=all"),"clean helper checkout")
    b=Path(__file__).with_name("source-pins.json").read_bytes()
    need(sha(b)==SOURCE_MAP_SHA,"literal owner source map")
    pins=strict(b);actual=closure(CANONICAL);prior=closure(MAIN)
    need(closure(helper)==actual and set(pins)==set(actual) and TOP<=set(actual),"whole canonical crate closure and exact helper source")
    need(SOURCE_COUNT==len(pins)and SOURCE_BYTES==sum(d["bytes"]for d in pins.values()),"complete owner source inventory")
    own={n for n in set(actual)|set(prior) if (n.startswith("crates/tria-wgpu/")or n.startswith("scripts/r95-gpu-anisotropy-maps/"))and actual.get(n)!=prior.get(n)}
    need(own==set(FROZEN)and not(set(FROZEN)&set(prior)) and all(pins[n]==v for n,v in FROZEN.items()),"only exact five additive GPU test/guard paths; no product edit")
    need(all(actual.get(n)==prior.get(n) and n in prior for n in OLD_TOP),"unchanged old Cargo and GPU verifier source rows")
    need(all(pins[n]==v and actual[n]==prior[n] for n,v in RETAINED_R94.items()),"exact prior normalized/admitted R94 product and fixtures unchanged")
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
    for n,v in RETAINED_R94.items():
        need(row(n,git("show",MAIN+":"+n),*prior[n])==v,"historical accepted R94 direct Git bytes "+n)
    print(json.dumps({"schema":"tria-r95-native-gpu-old-source-v1","helper":helper,"helperTree":t,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"main":MAIN,"mainTree":MAIN_TREE,"paths":len(pins),"sourceBytes":SOURCE_BYTES,"sourceMap":{"bytes":len(b),"sha256":sha(b)},"frozenFixturePaths":len(FROZEN),"retainedR94ExactPaths":len(RETAINED_R94),"combinedStudioGuard":{"path":STUDIO,"sha256":STUDIO_SHA},"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

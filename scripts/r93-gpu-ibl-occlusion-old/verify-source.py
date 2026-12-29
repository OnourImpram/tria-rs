#!/usr/bin/env python3
"""Fail-closed exact test-only native R93 GPU source closure."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

MAIN = "5bfa7b5177bfd65b0f041a8860b88cca199b2974"
MAIN_TREE = "ba5f3385d6c52e75049a7021a6c65dd2a2d8e965"
CANONICAL = "da298ef4f01571925a1e71f38a782f47030ff03f"
CANONICAL_TREE = "545014c84392f1eb0de5906ec31ccf88ab3a7e4e"
SOURCE_MAP_SHA = "0f8e3aa1e0a7af7a66fb3f5dbb03509387d0fff9af97e14a79e8dc09a0138d9a"
STUDIO = "scripts/r93-studio-frame-group/verify-frame-group.py"
STUDIO_SHA = "30ad9903924536b40c7d5ebed2db671f063b4def16b47687aedf2a570bb798e4"

def need(condition, message):
    if not condition:
        raise AssertionError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def strict(data):
    def obj(rows):
        result = {}
        for key, val in rows:
            need(key not in result, "duplicate JSON key: " + key)
            result[key] = val
        return result
    return json.loads(data, object_pairs_hook=obj,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))

def git(*args):
    return subprocess.check_output(["git", *args], env={**os.environ, "GIT_NO_LAZY_FETCH":"1"})

def identity(commit):
    need(git("rev-parse", commit).decode().strip() == commit, "literal commit identity")
    raw = git("cat-file", "commit", commit)
    need(hashlib.sha1(("commit " + str(len(raw)) + "\0").encode()+raw).hexdigest()==commit,
         "direct raw Git commit object "+commit)
    lines = raw.split(b"\n\n", 1)[0].splitlines()
    tree = [line[5:].decode() for line in lines if line.startswith(b"tree ")]
    parents = [line[7:].decode() for line in lines if line.startswith(b"parent ")]
    need(len(tree) == 1, "single commit tree")
    return tree[0], parents

TOP = {".gitattributes", "Cargo.lock", "Cargo.toml", "rust-toolchain.toml", "rustfmt.toml",
       "scripts/r89-gpu-clearcoat-factors/verify.py",
       "scripts/r90-gpu-specular-maps/verify.py",
       "scripts/r91-gpu-screen-absorption/verify.py",
       "scripts/r92-gpu-diffuse-roughness/verify.py",
       "scripts/r93-gpu-ibl-occlusion/verify.py", STUDIO}

# Immutable exact test-only fixture. No helper-only overlay or product source.
FROZEN = {
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_api.rs": {
    "mode": "100644",
    "blob": "616f555c5397a3c41e3bd6a4f6e74b1afd2785ae",
    "bytes": 502,
    "sha256": "ecbc6ed705b68df492382f30e7fad42efc3d2b14b21ed0bdd90bbd4751e1be25"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_desired.rs": {
    "mode": "100644",
    "blob": "779f67c41f62913bb01932ce041457acd7bf1133",
    "bytes": 1540,
    "sha256": "1e708b97d11d51687f0462254bccf2016f580ffd9c4aa306d3b30f9f3476a902"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_legacy.rs": {
    "mode": "100644",
    "blob": "17a65a318d3c3f411da362cc4c0a434fc4a6f70a",
    "bytes": 298,
    "sha256": "ed2b3c91362e276c178739b27b53ce82a48967cc72369be36cc52a256c9b9470"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_support/mod.rs": {
    "mode": "100644",
    "blob": "a235ec00e36c5e0d7a071a0541f131bc14f17722",
    "bytes": 37656,
    "sha256": "e2c262aa23475c9a7f4667ac3903c6daf1d25ac8f6c419df69a4aacc4527ad31"
  },
  "scripts/r93-gpu-ibl-occlusion/verify.py": {
    "mode": "100644",
    "blob": "d58b1d98f3577fb5e64b49c1bc55a89578cf6931",
    "bytes": 23160,
    "sha256": "96abe3b9f89f8529f5913b6994d664f15cd8d62eec5a35182f6767fd216c02b3"
  }
}

# Exact accepted R92 adjacent scope and native IBL trust/render source.
RETAINED = {
  "crates/tria-wgpu/shaders/clustered_pbr_v5.wgsl": "6efe48b65980e4a755ef9c950b48a990918e74eacc9e1fdf9b52bd327624c98b",
  "crates/tria-wgpu/shaders/diffuse_roughness.wgsl": "43f044521843fbf5fa31c7b9e989eb1e6ea15e311b54ae817cf105434881b785",
  "crates/tria-wgpu/src/baked_lightmap.rs": "7d3be0c1632f8a7084bfe386e6be20eaefddf0abb4da3f18e5857028e088dae3",
  "crates/tria-wgpu/src/cache.rs": "23c078197807ee2e05fece1c7342694f9cb5cbbe448eec785f2470702bef1625",
  "crates/tria-wgpu/src/diffuse_roughness.rs": "8c057e6e6662e51c5942e856e52c6f35944ba20ede5386f057dad9a1142daf83",
  "crates/tria-wgpu/src/gpu.rs": "6165db1460efc76465ca95b9e0f9a33a0c8cd7dee37abf78ad9b0092aef3979d",
  "crates/tria-wgpu/src/ibl.rs": "882bf1b97684d43adcf55dbefe2101375bce5259cd1b0a641b8d2a7e4019bf4e",
  "crates/tria-wgpu/src/lib.rs": "6a8a144d5c0d40d1bd9b51cc07eb3ab09d26a056241eb52fefa47df16dd73f64",
  "crates/tria-wgpu/src/lighting_yaw.rs": "70e4676fbabc8f30f94427fad5ed40d09b3537697593e16a734db4c464e18934",
  "crates/tria-wgpu/src/opacity_map.rs": "e9f3e4edc0b929732b62316a3415a6fb6aa3e9606af139c9f4165ba3b02f626e",
  "crates/tria-wgpu/src/scene.rs": "b8cee47713948f8ca2319aa847c85ba4318d76c5866c22c60b21736391d92d47",
  "crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_api.rs": "dbb8cd056b148bd2a1bf550ead54ad3c961aad311209c6961b14ab39178a4653",
  "crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_desired.rs": "36e23998b3f845a0c406bb470e1ae18039d717afd284be579ea1b929eb5f7b85",
  "crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_legacy.rs": "3943b9448e7ccf395fc95229075a0c0bdb3cae7a5a0107b8427211759e9ebc1d",
  "crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_support/mod.rs": "396c6f1458ca350ced56561faf8e596960e4012b1d7bdaf22248325c4caae7fa",
  "scripts/r90-gpu-specular-maps/verify.py": "d63cc3855cdf1a6f6448dca312ec64683997b1f4794d4718a9bdc01096632275",
  "scripts/r91-gpu-screen-absorption/verify.py": "6e7a94ec725f69850b6469d867789258efbd32724e95465a8112f3a38a06df3c",
  "scripts/r92-gpu-diffuse-roughness/verify.py": "7cfedfe4ea5d6f0e936340aaf053abbec4fb1f3828cd60c08dc7d8f9c695c606"
}

def closure(commit):
    rows = {}
    for entry in git("ls-tree", "-r", "-z", commit).split(b"\0"):
        if not entry:
            continue
        spec, path = entry.split(b"\t", 1)
        path = path.decode()
        if not (path.startswith("crates/") or path in TOP):
            continue
        mode, typ, blob = spec.decode().split()
        need(typ == "blob" and mode in ("100644", "100755"), "regular tracked source: " + path)
        need(path not in rows, "unique tracked source: " + path)
        rows[path] = (mode, blob)
    return rows

def main():
    need(len(sys.argv)==2,"usage: verify-source.py expected-helper-head")
    helper=sys.argv[1]
    need(git("rev-parse","HEAD").decode().strip()==helper,"exact checked out helper")
    tree,parents=identity(helper)
    need(parents==[CANONICAL],"sole exact test-only canonical parent")
    need(identity(CANONICAL)==(CANONICAL_TREE,[MAIN]),"exact old canonical lineage")
    need(identity(MAIN)[0]==MAIN_TREE,"accepted exact old main tree")
    need(not git("status","--porcelain","--untracked-files=all"),"clean checkout")
    p=Path(__file__).with_name("source-pins.json")
    source=p.read_bytes()
    need(sha(source)==SOURCE_MAP_SHA,"owner source-map literal SHA")
    pins=strict(source)
    actual=closure(CANONICAL)
    need(set(TOP)<=set(actual) and closure(helper)==actual,"complete canonical source closure and unchanged helper source")
    need(set(pins)==set(actual),"exact pinned source path set")
    need(all(pins.get(n)==row for n,row in FROZEN.items()),"literal immutable five-path independent IBL occlusion fixture and guard")
    need(pins[STUDIO]["sha256"]==STUDIO_SHA,"exact final Studio cross-owner guard")
    base=closure(MAIN)
    for n,digest in RETAINED.items():
        need(n in base and actual.get(n)==base[n] and pins[n]["sha256"]==digest,
             "unchanged literal existing native adjacent/historical source "+n)
    delta={}
    for line in git("diff","--name-status","--no-renames",MAIN,CANONICAL).decode().splitlines():
        status,n=line.split("\t",1)
        need(n not in delta,"unique canonical delta "+n)
        delta[n]=status
    need({n:s for n,s in delta.items() if n.startswith("crates/tria-wgpu/") or n=="scripts/r93-gpu-ibl-occlusion/verify.py"}
         ==dict.fromkeys(FROZEN,"A"),"exact GPU test-only additions; no production mutation")
    total=0
    for n,row in sorted(pins.items()):
        mode,blob=actual[n];path=Path(n)
        need(path.is_file() and not path.is_symlink() and path.resolve()==Path.cwd()/n,
             "regular checkout source "+n)
        data=path.read_bytes()
        observed={"mode":mode,"blob":blob,"bytes":len(data),"sha256":sha(data)}
        need(observed==row and hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()==blob,
             "direct exact Git mode/blob and checkout bytes "+n)
        total+=len(data)
    print(json.dumps({"schema":"tria-r93-native-gpu-old-source-v1",
         "helper":helper,"helperTree":tree,"main":MAIN,"mainTree":MAIN_TREE,
         "canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"paths":len(pins),
         "sourceBytes":total,"sourceMap":{"bytes":len(source),"sha256":sha(source)},
         "retainedR92AndIblExactSource":len(RETAINED),"allLiteral":True,"trackedClean":True},
         sort_keys=True,indent=2))

if __name__=="__main__":
    main()

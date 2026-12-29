#!/usr/bin/env python3
"""Fail-closed exact test-only native R92 GPU source closure."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

MAIN = "c7e8fea3f25f7da723e5d6bace0705e51477e938"
MAIN_TREE = "c183a6b1cc7fc305577f00715cd0dd7b9eea922c"
CANONICAL = "6fa18a528349902be0112bae40bcda8cfa517d0a"
CANONICAL_TREE = "5efb9162115d33554ab0dbb077ab8cc842a6c008"
SOURCE_MAP_SHA = "f8cd5b0b7e8b2e3a6d7fbbee5a4b0f5cf30baae8a547340cceb7837aad7371e7"
STUDIO = "scripts/r92-studio-hierarchy-disclosure/verify.py"
STUDIO_SHA = "cc3a478b765379d1edc25644a00841ae4bf00eccb30eb888f252fc72cbf950ab"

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
       "scripts/r92-gpu-diffuse-roughness/verify.py", STUDIO}

# Immutable exact test-only fixture. No helper-only overlay or product source.
FROZEN = {
  "crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_api.rs": {
    "blob": "839de3499d5e27589acac1f7c75542bf8b7436bb",
    "bytes": 689,
    "mode": "100644",
    "sha256": "2ee8f98f1f75087c87702bbfd94fca68542ad49a8329fe2fb09449c24dec79c3"
  },
  "crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_desired.rs": {
    "blob": "8404276e67596fea2e66824e5fdb7722c225c5ad",
    "bytes": 2028,
    "mode": "100644",
    "sha256": "6d466745e980cc701adb110659a470e7df1f7ed0c4d71c61ce6ddae2e21ac150"
  },
  "crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_legacy.rs": {
    "blob": "b4647dc12141b129d5c6f8ca4a7006becce51d82",
    "bytes": 316,
    "mode": "100644",
    "sha256": "3943b9448e7ccf395fc95229075a0c0bdb3cae7a5a0107b8427211759e9ebc1d"
  },
  "crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_support/mod.rs": {
    "blob": "3cd30075d235a8fc491e53fc9294ea0b50c5266f",
    "bytes": 35339,
    "mode": "100644",
    "sha256": "19a656536fa8ae81ff76503b6492b9e56012cf1e4cee356dc3cf54ca6b635d95"
  },
  "scripts/r92-gpu-diffuse-roughness/verify.py": {
    "blob": "22017decfdb5e86c0454728c57b91f5af449c986",
    "bytes": 22836,
    "mode": "100644",
    "sha256": "7cfedfe4ea5d6f0e936340aaf053abbec4fb1f3828cd60c08dc7d8f9c695c606"
  }
}

# Exact prior R90 adjacent sidecar and historical R91 optics source pins,
# all provisionally observed direct R91 ordinary tree. Final bind rechecks
# accepted main and the test-only canonical; no product change permitted.
RETAINED = {
  "crates/tria-wgpu/shaders/clustered_pbr_v5.wgsl": "6efe48b65980e4a755ef9c950b48a990918e74eacc9e1fdf9b52bd327624c98b",
  "crates/tria-wgpu/shaders/screen_refraction.wgsl": "28e43aeae99ec959b5d78d93a7d378f98a6a8f25c5b222b359ddb07a20c31d5a",
  "crates/tria-wgpu/src/baked_lightmap.rs": "322c364b85fb3ed065cb3f53d05593e2eda0f405752b9130f73bbd7b72b54648",
  "crates/tria-wgpu/src/clearcoat_factors.rs": "a37b38c1d0ce83bc840018d547f8488e361a1476be641802e76f2596bb88e2cc",
  "crates/tria-wgpu/src/gpu.rs": "8c44255695291e029953b145a49b16bd555631330da830d25859c1994e0b955f",
  "crates/tria-wgpu/src/lib.rs": "90b8ca07c5b2105fdde3dfb6004f1e468da19ad8e0be2e06d2de5dd33f722450",
  "crates/tria-wgpu/src/opacity_map.rs": "1c88d754c028f56a929c54ef89cbd63195239115b068e8e88e0633ccdad9ea76",
  "crates/tria-wgpu/src/scene.rs": "b8cee47713948f8ca2319aa847c85ba4318d76c5866c22c60b21736391d92d47",
  "crates/tria-wgpu/src/screen_refraction.rs": "9c1d5f6c9ed94845e5ff3a026c56c19d8c352d92cab4af1d3d85a3a2a045c821",
  "crates/tria-wgpu/src/specular_maps.rs": "c04cf7ddd14b7dedabcb95da5aa9a7f80c6d1891bc5dc71c734a91fdc41704c4",
  "crates/tria-wgpu/tests/r90_gpu_specular_maps_api.rs": "f94cc9c6b64311da162766e5b23f11d7d6cb549de10b3525478d5f143c33d443",
  "crates/tria-wgpu/tests/r90_gpu_specular_maps_desired.rs": "ce810f4d77cebb83850aff8c6218cdc432abe7d08df5aef94f1dd934cf2e6ab8",
  "crates/tria-wgpu/tests/r90_gpu_specular_maps_legacy.rs": "9e0699a158bf26d2dd6809145a1c4a5ee158a820d4ad6d148a42c166a3d3cbca",
  "crates/tria-wgpu/tests/r90_gpu_specular_maps_support/mod.rs": "3751c23a5a2abb97eedf9ce9423e250c674e32d2ed17ad635e6d77a43ba7934f",
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_api.rs": "81938184c9d28662ffc3e9f0febc2f178dac046591457b8f6c2c1b7bb21badbd",
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_desired.rs": "ff04109d5625e76788189ac1b9d1392e5d3095097937c86d26d623b452723686",
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_legacy.rs": "3752ebbff506c633c0d038ed11bb7bd5eae75c3f908e62163556ebbdb0e0f20f",
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_support/mod.rs": "a413f438206522cb85bd130fdb8f0304622f9823fe223a5b10f1a526cf3eac4c",
  "scripts/r90-gpu-specular-maps/verify.py": "d63cc3855cdf1a6f6448dca312ec64683997b1f4794d4718a9bdc01096632275",
  "scripts/r91-gpu-screen-absorption/verify.py": "6e7a94ec725f69850b6469d867789258efbd32724e95465a8112f3a38a06df3c"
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
    need(all(pins.get(n)==row for n,row in FROZEN.items()),"literal immutable five-path independent diffuse fixture and guard")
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
    need({n:s for n,s in delta.items() if n.startswith("crates/tria-wgpu/") or n=="scripts/r92-gpu-diffuse-roughness/verify.py"}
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
    print(json.dumps({"schema":"tria-r92-native-gpu-old-source-v1",
         "helper":helper,"helperTree":tree,"main":MAIN,"mainTree":MAIN_TREE,
         "canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"paths":len(pins),
         "sourceBytes":total,"sourceMap":{"bytes":len(source),"sha256":sha(source)},
         "retainedR90R91ExactSource":len(RETAINED),"allLiteral":True,"trackedClean":True},
         sort_keys=True,indent=2))

if __name__=="__main__":
    main()

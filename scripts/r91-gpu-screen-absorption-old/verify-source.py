#!/usr/bin/env python3
"""Fail-closed exact test-only native R91 GPU source closure."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

MAIN = "eee52470ff5aa435c6b93271e918ae0a86987125"
MAIN_TREE = "81e16a1d91f1b251d0292625295209d85ab0b5db"
CANONICAL = "dee476c85ab76c98053fdf0529093257949a8a63"
CANONICAL_TREE = "e01d3a1850afb16f3da15b0e9f7fc6e1f38e4361"
SOURCE_MAP_SHA = "8028706d07876f74e585f31fbe3f7c91f82142d4ba83cf5e0ca95b74934744c6"
STUDIO = "scripts/r91-studio-authored-base-color/verify.py"
STUDIO_SHA = "02ad62faede3254d970df70a50e5ffdd3a2309608ac45f63f01843546b473283"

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
       "scripts/r91-gpu-screen-absorption/verify.py", STUDIO}

# Immutable exact test-only fixture. No helper-only overlay or product source.
FROZEN = {
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_api.rs": {
    "mode": "100644",
    "blob": "c9c0f57618967f81a8c037b063671d2e79bab5c6",
    "bytes": 711,
    "sha256": "430605521ebc3948e7b8013383a826d741bf3c8692e4f300f76881f6d81801be"
  },
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_desired.rs": {
    "mode": "100644",
    "blob": "563cb0f3f95d008edc2da627f4bcbd797060c671",
    "bytes": 1358,
    "sha256": "057e5b46c6046a0a5aa2ca63359b3550505ade71193be4143dbfe84585836ee6"
  },
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_legacy.rs": {
    "mode": "100644",
    "blob": "777c18c9b08696e23437a770dd4181f64c9ac05f",
    "bytes": 339,
    "sha256": "3752ebbff506c633c0d038ed11bb7bd5eae75c3f908e62163556ebbdb0e0f20f"
  },
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_support/mod.rs": {
    "mode": "100644",
    "blob": "f1c3610e9516c58a82569c2161419cbeba2f6e6a",
    "bytes": 35937,
    "sha256": "eb77c5c3573081bc7c92681fe0136ed15704a420e522214eb05bd09110a79cc9"
  },
  "scripts/r91-gpu-screen-absorption/verify.py": {
    "mode": "100644",
    "blob": "74a6d53a3f8c2ec31563cc979f33fc00d74dff5a",
    "bytes": 29101,
    "sha256": "6e7a94ec725f69850b6469d867789258efbd32724e95465a8112f3a38a06df3c"
  }
}

# Independently source-grounded R55 old optical mechanism and retained controls
# from exact provisional R90 normalized; binder requires accepted R90 same bytes.
RETAINED = {
    "crates/tria-wgpu/src/gpu.rs":"1758f09153139e54ee9924aca6545ce077a8d0077301e64e39be976ec22e66f9",
    "crates/tria-wgpu/src/screen_refraction.rs":"926617c8f5b0432d01d813e49e0246fd84fc4f6cf79001f8c9e6187b7cd504da",
    "crates/tria-wgpu/src/r54_static_bundle_tests.rs":"7632fcf6d93f206ec39752e4bdc90573117e4bdc398fae5ca5a3ce47e0ba33cd",
    "crates/tria-wgpu/src/transient.rs":"27c888fb1788ff5cef6d424783eb74c361ab7c62ce80482cb4f7876926c64951",
    "crates/tria-wgpu/src/readback.rs":"f90b903717f4ab785cde281a36aec25b69ba1ea9c79db9115b1c2b9ea00a60b6",
    "crates/tria-wgpu/shaders/screen_refraction.wgsl":"28e43aeae99ec959b5d78d93a7d378f98a6a8f25c5b222b359ddb07a20c31d5a",
    "crates/tria-wgpu/tests/r55_screen_refraction_gpu.rs":"2cad8674abec9cec38afdc0a7144ce40a2fafab1bc81e1f8dd088f61a0c9a725",
    "crates/tria-render/src/refraction.rs":"997362dbe6370346a2cefd4f4f3379b8af80ba7f2c6fb7459ec93ac22e433e97",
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
    need(all(pins.get(n)==row for n,row in FROZEN.items()),"literal immutable five-path optical fixture and guard")
    need(pins[STUDIO]["sha256"]==STUDIO_SHA,"exact final Studio cross-owner guard")
    base=closure(MAIN)
    for n,digest in RETAINED.items():
        need(n in base and actual.get(n)==base[n] and pins[n]["sha256"]==digest,
             "unchanged literal existing R55 optical product/test "+n)
    delta={}
    for line in git("diff","--name-status","--no-renames",MAIN,CANONICAL).decode().splitlines():
        status,n=line.split("\t",1)
        need(n not in delta,"unique canonical delta "+n)
        delta[n]=status
    need({n:s for n,s in delta.items() if n.startswith("crates/tria-wgpu/") or n=="scripts/r91-gpu-screen-absorption/verify.py"}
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
    print(json.dumps({"schema":"tria-r91-native-gpu-old-source-v1",
         "helper":helper,"helperTree":tree,"main":MAIN,"mainTree":MAIN_TREE,
         "canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"paths":len(pins),
         "sourceBytes":total,"sourceMap":{"bytes":len(source),"sha256":sha(source)},
         "retainedR55ExactSource":len(RETAINED),"allLiteral":True,"trackedClean":True},
         sort_keys=True,indent=2))

if __name__=="__main__":
    main()

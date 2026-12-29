#!/usr/bin/env python3
"""Fail-closed exact corrected native R91 GPU source/formatter lineage."""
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
PREFORMAT = "a5901c41ca44644df596aa4f90c440eb9e766b1a"
PREFORMAT_TREE = "7123f3254fcf1cea20ce711161fbf3f1a0985809"
NORMALIZED = "0fcb0f198f3a6fd2eff02341a44e7ed19f1e5ebb"
NORMALIZED_TREE = "7d0d16e693e654b9d43104a35dd1425d287dbabe"
SOURCE_MAP_SHA = "f24673ee936a338d6c071aa39bd0919ca32732004d5dfb2a47c61330bad3d691"
FORMATTER_ROWS_SHA = "a0efeb841f0135e658137b602a06bbfd1272fb67b45e4226996917665e4cbdb8"
STUDIO_NORMALIZED_SHA = "02ad62faede3254d970df70a50e5ffdd3a2309608ac45f63f01843546b473283"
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

# The exact actual normalized fixture rows are bound after root admits the
# independent hosted formatter. The Python oracle is still literal canonical.
FORMATTED_FIXTURE = {
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_api.rs": {
    "blob": "281fa62770ec4e97f01d99424fcb04efeac516d2",
    "bytes": 718,
    "mode": "100644",
    "sha256": "81938184c9d28662ffc3e9f0febc2f178dac046591457b8f6c2c1b7bb21badbd"
  },
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_desired.rs": {
    "blob": "b4166829ba5e221ee8cb7c29c56c9d5859a2fbaa",
    "bytes": 1367,
    "mode": "100644",
    "sha256": "ff04109d5625e76788189ac1b9d1392e5d3095097937c86d26d623b452723686"
  },
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_legacy.rs": {
    "blob": "777c18c9b08696e23437a770dd4181f64c9ac05f",
    "bytes": 339,
    "mode": "100644",
    "sha256": "3752ebbff506c633c0d038ed11bb7bd5eae75c3f908e62163556ebbdb0e0f20f"
  },
  "crates/tria-wgpu/tests/r91_gpu_screen_absorption_support/mod.rs": {
    "blob": "ae3be6853c1adb7c71d774ac94d6cbdb6e67f73f",
    "bytes": 39490,
    "mode": "100644",
    "sha256": "a413f438206522cb85bd130fdb8f0304622f9823fe223a5b10f1a526cf3eac4c"
  },
  "scripts/r91-gpu-screen-absorption/verify.py": {
    "blob": "74a6d53a3f8c2ec31563cc979f33fc00d74dff5a",
    "bytes": 29101,
    "mode": "100644",
    "sha256": "6e7a94ec725f69850b6469d867789258efbd32724e95465a8112f3a38a06df3c"
  }
}
PRODUCT = {
  "crates/tria-wgpu/README.md": {
    "after": {
      "blob": "3fad11548ce3e1e672b9180d834b4c7e40c673b2",
      "bytes": 9079,
      "mode": "100644",
      "sha256": "b7af52ffaa9eabeeb96be120e1983e1c7fccf37c7aad759acf35023963fd138b"
    },
    "before": {
      "blob": "069e22737fde8d4698b93b86017068ebef92a852",
      "bytes": 7980,
      "mode": "100644",
      "sha256": "ebbccaed50205cf9baa31cf6c7891ea4ff7069446e66ab94b691f0a2c05b0667"
    }
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "after": {
      "blob": "1c0a0d32a787eb996cd48fbe9dfdfc1a636e4ad7",
      "bytes": 290048,
      "mode": "100644",
      "sha256": "9863352aa113b9d8d530e2b741976ceaacf32f37de8b1d38f0dee7617d560a35"
    },
    "before": {
      "blob": "410b0c3cf376f17ddf6e0f83435ca7e93aa5314b",
      "bytes": 283811,
      "mode": "100644",
      "sha256": "1758f09153139e54ee9924aca6545ce077a8d0077301e64e39be976ec22e66f9"
    }
  },
  "crates/tria-wgpu/src/lib.rs": {
    "after": {
      "blob": "b0367ab3cf51536e7fb461c10cf8dfa7d41eac51",
      "bytes": 2686,
      "mode": "100644",
      "sha256": "90b8ca07c5b2105fdde3dfb6004f1e468da19ad8e0be2e06d2de5dd33f722450"
    },
    "before": {
      "blob": "4b1a8e85c90ac8fc050c6d685eeac3273fbc0b5e",
      "bytes": 2587,
      "mode": "100644",
      "sha256": "7f49e2c3f5229695ef698a21ddce709bc2d95c0b4cedaf959d132c5073e44b83"
    }
  },
  "crates/tria-wgpu/src/screen_refraction.rs": {
    "after": {
      "blob": "a3dd63d84ecfad163c72a89709c23a09162256a2",
      "bytes": 20989,
      "mode": "100644",
      "sha256": "88817a87f2bd61e0858e31a9417e63e678e4a2f00544644bf1d696dcb6343a72"
    },
    "before": {
      "blob": "f93922108c268ea199a0dd152a6515e7069cd931",
      "bytes": 17113,
      "mode": "100644",
      "sha256": "926617c8f5b0432d01d813e49e0246fd84fc4f6cf79001f8c9e6187b7cd504da"
    }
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
    need(parents==[NORMALIZED],"sole exact normalized parent")
    need(identity(NORMALIZED)==(NORMALIZED_TREE,[PREFORMAT]),"exact normalized lineage")
    need(identity(PREFORMAT)==(PREFORMAT_TREE,[CANONICAL]),"exact preformat lineage")
    need(identity(CANONICAL)==(CANONICAL_TREE,[MAIN]),"exact old canonical lineage")
    need(identity(MAIN)[0]==MAIN_TREE,"accepted exact old main tree")
    need(not git("status","--porcelain","--untracked-files=all"),"clean checkout")
    p=Path(__file__).with_name("source-pins.json")
    source=p.read_bytes()
    need(sha(source)==SOURCE_MAP_SHA,"owner normalized source-map literal SHA")
    pins=strict(source)
    actual=closure(NORMALIZED)
    canonical=closure(CANONICAL)
    preformat=closure(PREFORMAT)
    need(set(TOP)<=set(actual) and closure(helper)==actual,"complete normalized source closure and unchanged helper source")
    need(set(pins)==set(actual),"exact pinned source path set")
    need(set(FORMATTED_FIXTURE)==set(FROZEN) and all(pins.get(n)==row for n,row in FORMATTED_FIXTURE.items()),"literal actual normalized five-path fixture")
    need(FORMATTED_FIXTURE["scripts/r91-gpu-screen-absorption/verify.py"]==FROZEN["scripts/r91-gpu-screen-absorption/verify.py"],"unchanged independent oracle")
    need(pins[STUDIO]["sha256"]==STUDIO_NORMALIZED_SHA,"exact final normalized Studio cross-owner guard")
    need(sha(Path("scripts/r91-corrected-root/formatter-rows.json").read_bytes())==FORMATTER_ROWS_SHA,"actual root formatter scope rows")
    def direct(commit, table, n):
        mode,blob=table[n]
        data=git("show",commit+":"+n)
        need(hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()==blob,
             "direct source blob "+n)
        return {"mode":mode,"blob":blob,"bytes":len(data),"sha256":sha(data)}
    for n,row in FROZEN.items():
        need(direct(CANONICAL,canonical,n)==row and direct(PREFORMAT,preformat,n)==row,
             "immutable canonical and preformat fixture "+n)
    need(direct(CANONICAL,canonical,STUDIO)["sha256"]==STUDIO_SHA,"old exact Studio guard")
    base=closure(MAIN)
    modified={"crates/tria-wgpu/src/gpu.rs","crates/tria-wgpu/src/screen_refraction.rs"}
    for n,digest in RETAINED.items():
        need(direct(MAIN,base,n)["sha256"]==digest and canonical[n]==base[n],
             "unchanged accepted R55 source at actual old canonical "+n)
        if n not in modified:
            need(actual[n]==canonical[n] and pins[n]["sha256"]==digest,
                 "literal retained R55 graph/shader/readback/test "+n)
    need(set(PRODUCT)=={"crates/tria-wgpu/README.md","crates/tria-wgpu/src/gpu.rs",
                        "crates/tria-wgpu/src/lib.rs","crates/tria-wgpu/src/screen_refraction.rs"},
         "exact isolated native product path set")
    for n,row in PRODUCT.items():
        need(direct(CANONICAL,canonical,n)==row["before"] and direct(PREFORMAT,preformat,n)==row["after"],
             "exact reviewed isolated product preformat "+n)
        if not n.endswith(".rs"):
            need(actual[n]==preformat[n],"non-Rust GPU product retained literal")
    def scoped_delta(a,b):
        rows={}
        for line in git("diff","--name-status","--no-renames",a,b).decode().splitlines():
            status,n=line.split("\t",1)
            if n.startswith("crates/tria-wgpu/") or n=="scripts/r91-gpu-screen-absorption/verify.py":
                need(n not in rows,"unique exact GPU delta "+n)
                rows[n]=status
        return rows
    need(scoped_delta(MAIN,CANONICAL)==dict.fromkeys(FROZEN,"A"),"literal old test-only GPU additions")
    need(scoped_delta(CANONICAL,PREFORMAT)==dict.fromkeys(PRODUCT,"M"),"only four exact reviewed GPU product files preformat")
    fmt=scoped_delta(PREFORMAT,NORMALIZED)
    allowed={n for n in set(FROZEN)|set(PRODUCT) if n.endswith(".rs")}
    need(set(fmt)<=allowed and set(fmt.values())<={"M"},"only actual root-admitted Rust formatting in GPU scope")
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
    print(json.dumps({"schema":"tria-r91-native-gpu-corrected-source-v1",
         "helper":helper,"helperTree":tree,"main":MAIN,"mainTree":MAIN_TREE,
         "canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,
         "preformat":PREFORMAT,"preformatTree":PREFORMAT_TREE,
         "normalized":NORMALIZED,"normalizedTree":NORMALIZED_TREE,"paths":len(pins),
         "formatterRowsSha256":FORMATTER_ROWS_SHA,"nativeProductPaths":len(PRODUCT),
         "oldFrozenFixturePaths":len(FROZEN),"formattedFixturePaths":len(FORMATTED_FIXTURE),
         "sourceBytes":total,"sourceMap":{"bytes":len(source),"sha256":sha(source)},
         "retainedR55OldExactSource":len(RETAINED),"retainedR55CurrentLiteral":len(RETAINED)-len(modified),"allLiteral":True,"trackedClean":True},
         sort_keys=True,indent=2))

if __name__=="__main__":
    main()

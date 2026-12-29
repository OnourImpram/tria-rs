#!/usr/bin/env python3
"""Fail-closed exact corrected native R93 GPU source closure."""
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
PREFORMAT = "3072031c3a5fe9d6f51536fbb5ae01f523f7ac5b"
PREFORMAT_TREE = "9a88416d696a8870c6d2370b924a192014511809"
NORMALIZED = "08f95888fa998e71b53ec1f8126ebb83161a8c0d"
NORMALIZED_TREE = "c11579e969636ab19bb39c03b2a3ba5d9b100351"
SOURCE_MAP_SHA = "93c338317a54c5abd6882dafa1cdb147c59a190d5e365d78491e8982a7288ef2"
FORMATTER_ROWS_SHA = "99aa1242a8cb9f3c9dbc6fdd64a867e4581f8336aa1c0552e0556a2c84840352"
STUDIO_NORMALIZED_SHA = "30ad9903924536b40c7d5ebed2db671f063b4def16b47687aedf2a570bb798e4"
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

# Exact independently reviewed R93 frozen/retained and GPU product preformat.
FROZEN = {
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_api.rs": {
    "blob": "616f555c5397a3c41e3bd6a4f6e74b1afd2785ae",
    "bytes": 502,
    "mode": "100644",
    "sha256": "ecbc6ed705b68df492382f30e7fad42efc3d2b14b21ed0bdd90bbd4751e1be25"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_desired.rs": {
    "blob": "779f67c41f62913bb01932ce041457acd7bf1133",
    "bytes": 1540,
    "mode": "100644",
    "sha256": "1e708b97d11d51687f0462254bccf2016f580ffd9c4aa306d3b30f9f3476a902"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_legacy.rs": {
    "blob": "17a65a318d3c3f411da362cc4c0a434fc4a6f70a",
    "bytes": 298,
    "mode": "100644",
    "sha256": "ed2b3c91362e276c178739b27b53ce82a48967cc72369be36cc52a256c9b9470"
  },
  "crates/tria-wgpu/tests/r93_gpu_ibl_occlusion_support/mod.rs": {
    "blob": "a235ec00e36c5e0d7a071a0541f131bc14f17722",
    "bytes": 37656,
    "mode": "100644",
    "sha256": "e2c262aa23475c9a7f4667ac3903c6daf1d25ac8f6c419df69a4aacc4527ad31"
  },
  "scripts/r93-gpu-ibl-occlusion/verify.py": {
    "blob": "d58b1d98f3577fb5e64b49c1bc55a89578cf6931",
    "bytes": 23160,
    "mode": "100644",
    "sha256": "96abe3b9f89f8529f5913b6994d664f15cd8d62eec5a35182f6767fd216c02b3"
  }
}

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

PRODUCT = {'crates/tria-wgpu/README.md': {'status': 'M', 'after': {'blob': 'a224309f7b71253272613c84f71a37ab1093758f', 'bytes': 11545, 'sha256': '04067b77d23214c42f6cb52c68ddd7a4e0364b6da33c67535887a18f7de0e082', 'mode': '100644'}, 'before': {'blob': 'b5e72b72dfa4317f32b9f5fdceabd0a164f05487', 'bytes': 10260, 'sha256': '05caab4ea831141ddb9d3fffd71f104afa98bf6be97b87845cfeac5e82f8420f', 'mode': '100644'}}, 'crates/tria-wgpu/shaders/ibl_occlusion.wgsl': {'status': 'A', 'after': {'blob': 'b776bf7ffe3e4484d44edab63567317340fd3db5', 'bytes': 710, 'sha256': '277b7a69944b8c0f9a22cf0f52c75b44244f592cce3e0d34af1bc71a809b7922', 'mode': '100644'}, 'before': None}, 'crates/tria-wgpu/src/gpu.rs': {'status': 'M', 'after': {'blob': '6658f6609db1eab5ff9d13d62fdab4870df8df59', 'bytes': 303150, 'sha256': '2738e45ac05741844063d8af9bee1a5857921f8f853400068f670e08bb8b3711', 'mode': '100644'}, 'before': {'blob': '73322640b7db9fd8f675344932861919b5a8c08e', 'bytes': 295369, 'sha256': '6165db1460efc76465ca95b9e0f9a33a0c8cd7dee37abf78ad9b0092aef3979d', 'mode': '100644'}}, 'crates/tria-wgpu/src/ibl_occlusion.rs': {'status': 'A', 'after': {'blob': 'ecf7336853ac8419f110c80fa995324e6324decc', 'bytes': 21210, 'sha256': 'e2f479edc67a8255ba32c7957efce69e66c16ccc933753e4977555d8911555cf', 'mode': '100644'}, 'before': None}, 'crates/tria-wgpu/src/lib.rs': {'status': 'M', 'after': {'blob': '2b00b25d2b03c812110715da52f66bacabf6410d', 'bytes': 3028, 'sha256': 'aadfbe9da2cfec1abbaa156d8b13c3422962f9dbabd3a02d0dc6e9f675fc5250', 'mode': '100644'}, 'before': {'blob': '572dd116cfe6993a31bcb10caaaf0a8f10e1a77a', 'bytes': 2892, 'sha256': '6a8a144d5c0d40d1bd9b51cc07eb3ab09d26a056241eb52fefa47df16dd73f64', 'mode': '100644'}}, 'crates/tria-wgpu/src/opacity_map.rs': {'status': 'M', 'after': {'blob': '832d26ec983603b7bedc4ac1f14ee208d58b8139', 'bytes': 21114, 'sha256': '2d8aa58a62921538b6e156d195d3d769c1340994e2697bddd908b63390a0d885', 'mode': '100644'}, 'before': {'blob': 'eb20ac94ba1401214155d4ba1229b69c0f2c2c04', 'bytes': 19495, 'sha256': 'e9f3e4edc0b929732b62316a3415a6fb6aa3e9606af139c9f4165ba3b02f626e', 'mode': '100644'}}}

FORMATTED_FIXTURE = {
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
PRODUCT_NORMALIZED = {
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
  }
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
    source=Path(__file__).with_name("source-pins.json").read_bytes()
    need(sha(source)==SOURCE_MAP_SHA,"owner normalized source-map literal SHA")
    pins=strict(source)
    actual=closure(NORMALIZED)
    canonical=closure(CANONICAL)
    preformat=closure(PREFORMAT)
    need(set(TOP)<=set(actual) and closure(helper)==actual,"complete normalized source closure and unchanged helper source")
    need(set(pins)==set(actual),"exact pinned source path set")
    need(set(FORMATTED_FIXTURE)==set(FROZEN) and all(pins.get(n)==row for n,row in FORMATTED_FIXTURE.items()),"literal actual normalized five-path fixture")
    oracle="scripts/r93-gpu-ibl-occlusion/verify.py"
    need(FORMATTED_FIXTURE[oracle]==FROZEN[oracle],"unchanged independent oracle")
    need(pins[STUDIO]["sha256"]==STUDIO_NORMALIZED_SHA,"exact final normalized Studio cross-owner guard")
    need(sha(Path("scripts/r93-corrected-root/formatter-rows.json").read_bytes())==FORMATTER_ROWS_SHA,"actual root formatter scope rows")
    def direct(commit, table, n):
        if n not in table:
            return None
        mode,blob=table[n]
        data=git("show",commit+":"+n)
        need(hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()==blob,
             "direct source blob "+n)
        return {"mode":mode,"blob":blob,"bytes":len(data),"sha256":sha(data)}
    for n,row in FROZEN.items():
        need(direct(CANONICAL,canonical,n)==row and direct(PREFORMAT,preformat,n)==row,
             "immutable canonical and preformat fixture "+n)
    need(direct(CANONICAL,canonical,STUDIO)["sha256"]==STUDIO_SHA,"old exact final Studio guard")
    base=closure(MAIN)
    modified={n for n in RETAINED if n in PRODUCT}
    need(len(modified)==3,"exact three shared GPU implementation paths changed")
    for n,digest in RETAINED.items():
        need(direct(MAIN,base,n)["sha256"]==digest and canonical[n]==base[n],
             "unchanged accepted adjacent/historical source at actual old canonical "+n)
        if n not in modified:
            need(actual[n]==canonical[n] and pins[n]["sha256"]==digest,
                 "literal retained shader/implementation/test/oracle "+n)
    need(len(PRODUCT)==6 and set(PRODUCT)==set(PRODUCT_NORMALIZED),"exact isolated six native product paths")
    for n,row in PRODUCT.items():
        need(direct(CANONICAL,canonical,n)==row["before"] and direct(PREFORMAT,preformat,n)==row["after"],
             "exact reviewed isolated product preformat "+n)
        need(pins[n]==PRODUCT_NORMALIZED[n],"exact normalized product "+n)
        if not n.endswith(".rs"):
            need(actual[n]==preformat[n],"non-Rust GPU product retained literal")
    def scoped_delta(a,b):
        rows={}
        for line in git("diff","--name-status","--no-renames",a,b).decode().splitlines():
            status,n=line.split("\t",1)
            if n.startswith("crates/tria-wgpu/") or n==oracle:
                need(n not in rows,"unique exact GPU delta "+n)
                rows[n]=status
        return rows
    need(scoped_delta(MAIN,CANONICAL)==dict.fromkeys(FROZEN,"A"),"literal old test-only GPU additions")
    need(scoped_delta(CANONICAL,PREFORMAT)=={n:r["status"] for n,r in PRODUCT.items()},"only six exact reviewed GPU product files preformat")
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
    print(json.dumps({"schema":"tria-r93-native-gpu-corrected-source-v1",
         "helper":helper,"helperTree":tree,"main":MAIN,"mainTree":MAIN_TREE,
         "canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,
         "preformat":PREFORMAT,"preformatTree":PREFORMAT_TREE,
         "normalized":NORMALIZED,"normalizedTree":NORMALIZED_TREE,"paths":len(pins),
         "formatterRowsSha256":FORMATTER_ROWS_SHA,"nativeProductPaths":len(PRODUCT),
         "oldFrozenFixturePaths":len(FROZEN),"formattedFixturePaths":len(FORMATTED_FIXTURE),
         "sourceBytes":total,"sourceMap":{"bytes":len(source),"sha256":sha(source)},
         "retainedR92AndIblOldExactSource":len(RETAINED),"retainedR92AndIblCurrentLiteral":len(RETAINED)-len(modified),"allLiteral":True,"trackedClean":True},
         sort_keys=True,indent=2))

if __name__=="__main__":
    main()

#!/usr/bin/env python3
"""Fail-closed exact corrected native R92 GPU source closure."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

MAIN = "c7e8fea3f25f7da723e5d6bace0705e51477e938"
MAIN_TREE = "c183a6b1cc7fc305577f00715cd0dd7b9eea922c"
CANONICAL = "d6c2759fecc70320cc7bdc379a10a1a08e05f797"
CANONICAL_TREE = "0b739c16001e50cd5afcc187ed6bfce886ecacb8"
PREFORMAT = "036feecfc4a1b3cf7fd43d2291bbb44d9c8d7389"
PREFORMAT_TREE = "b0391d3e93968875385edafc25b37316f1fcfc0b"
NORMALIZED = "89e33ade523c23ad17bd229116fc4e3b187abe44"
NORMALIZED_TREE = "d1301d8f498b53ce85dc319356cc100c7bd6440e"
SOURCE_MAP_SHA = "37c677c7e4a00baca5c4c6c033031badd4c9f81426ea2c8bb0e51d57e80bac3a"
FORMATTER_ROWS_SHA = "0a5db4d2b4bbf6e1e4da33b034963d6d3b4e5ff901054e8e589cd7f1ffa8ef1b"
STUDIO_NORMALIZED_SHA = "806103e9f98031f2dbaacaadade47ea37a094c45aeac60a4f4f03bea53d9c75b"
STUDIO = "scripts/r92-studio-hierarchy-disclosure/verify.py"
STUDIO_SHA = "806103e9f98031f2dbaacaadade47ea37a094c45aeac60a4f4f03bea53d9c75b"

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
    "blob": "d07c59eac0701ae3e7d03390d38bb696479f4284",
    "bytes": 35343,
    "mode": "100644",
    "sha256": "a1b52d65ec2b17cd89fd6a635af77ded02860537f88388df53310a7f7496bddd"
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

PRODUCT = {'crates/tria-wgpu/README.md': {'status': 'M', 'before': {'mode': '100644', 'blob': '3fad11548ce3e1e672b9180d834b4c7e40c673b2', 'bytes': 9079, 'sha256': 'b7af52ffaa9eabeeb96be120e1983e1c7fccf37c7aad759acf35023963fd138b'}, 'after': {'mode': '100644', 'blob': 'b5e72b72dfa4317f32b9f5fdceabd0a164f05487', 'bytes': 10260, 'sha256': '05caab4ea831141ddb9d3fffd71f104afa98bf6be97b87845cfeac5e82f8420f'}}, 'crates/tria-wgpu/shaders/diffuse_roughness.wgsl': {'status': 'A', 'before': None, 'after': {'mode': '100644', 'blob': 'c1d1e3c0dbc407a330717a20a4a04a92b2f3088c', 'bytes': 2592, 'sha256': '43f044521843fbf5fa31c7b9e989eb1e6ea15e311b54ae817cf105434881b785'}}, 'crates/tria-wgpu/src/baked_lightmap.rs': {'status': 'M', 'before': {'mode': '100644', 'blob': '1c2cb7dbd606d31698b4bfdc1151a658cf354c4d', 'bytes': 28623, 'sha256': '322c364b85fb3ed065cb3f53d05593e2eda0f405752b9130f73bbd7b72b54648'}, 'after': {'mode': '100644', 'blob': '4a6680b0541c0afcc3a6c86d749ee3b247342998', 'bytes': 32546, 'sha256': '9e77bccc0c7a3a187325bb5d4dacd89379fd8286a53e7d65f1a7c6ab442e04da'}}, 'crates/tria-wgpu/src/diffuse_roughness.rs': {'status': 'A', 'before': None, 'after': {'mode': '100644', 'blob': '4ac66935452c764ba29c8d03b155bb3c233e2916', 'bytes': 13484, 'sha256': '8eb2c92816962022771121fa0e6d7a341e04948296145843624553b282901952'}}, 'crates/tria-wgpu/src/gpu.rs': {'status': 'M', 'before': {'mode': '100644', 'blob': '88ab8f819cbbc1357b1655db1aef3ec1ce3d0a62', 'bytes': 290083, 'sha256': '8c44255695291e029953b145a49b16bd555631330da830d25859c1994e0b955f'}, 'after': {'mode': '100644', 'blob': '261f3a1c4377b1e8afd27f06763f8c1a2e75ac2a', 'bytes': 295274, 'sha256': '568470728352d2bad5ee0f7dbe4186e104a09a555cf1d6f139e4a73405232a94'}}, 'crates/tria-wgpu/src/lib.rs': {'status': 'M', 'before': {'mode': '100644', 'blob': 'b0367ab3cf51536e7fb461c10cf8dfa7d41eac51', 'bytes': 2686, 'sha256': '90b8ca07c5b2105fdde3dfb6004f1e468da19ad8e0be2e06d2de5dd33f722450'}, 'after': {'mode': '100644', 'blob': '874253cb555d7b7185679d376699b7004f20fc3e', 'bytes': 2885, 'sha256': '39345a67d296eff7247a85c88087f38e7b8283b6905a9d39db111a9e450cf805'}}, 'crates/tria-wgpu/src/opacity_map.rs': {'status': 'M', 'before': {'mode': '100644', 'blob': 'b7a67c215dd6b77f0b97f27a2d6c213ac6476113', 'bytes': 16805, 'sha256': '1c88d754c028f56a929c54ef89cbd63195239115b068e8e88e0633ccdad9ea76'}, 'after': {'mode': '100644', 'blob': 'bdd0a401d4f333854962b1de712f179f1048e3a8', 'bytes': 19448, 'sha256': 'dc9c625798fea678642396d248bbbe4481e4c5c53caa09ab517ae7ba9a54cc54'}}}
FORMATTED_FIXTURE = {'crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_api.rs': {'mode': '100644', 'blob': 'cd8ce5c43836088e26a909477c9dca8b50ccbaa9', 'bytes': 745, 'sha256': 'dbb8cd056b148bd2a1bf550ead54ad3c961aad311209c6961b14ab39178a4653'}, 'crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_desired.rs': {'mode': '100644', 'blob': '5f8190bcfed5ab588e0f91629b09bec479ba8171', 'bytes': 2156, 'sha256': '36e23998b3f845a0c406bb470e1ae18039d717afd284be579ea1b929eb5f7b85'}, 'crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_legacy.rs': {'mode': '100644', 'blob': 'b4647dc12141b129d5c6f8ca4a7006becce51d82', 'bytes': 316, 'sha256': '3943b9448e7ccf395fc95229075a0c0bdb3cae7a5a0107b8427211759e9ebc1d'}, 'crates/tria-wgpu/tests/r92_gpu_diffuse_roughness_support/mod.rs': {'mode': '100644', 'blob': '773de11f7ab573dc54420d31aa049a0fd805152f', 'bytes': 43373, 'sha256': '396c6f1458ca350ced56561faf8e596960e4012b1d7bdaf22248325c4caae7fa'}, 'scripts/r92-gpu-diffuse-roughness/verify.py': {'mode': '100644', 'blob': '22017decfdb5e86c0454728c57b91f5af449c986', 'bytes': 22836, 'sha256': '7cfedfe4ea5d6f0e936340aaf053abbec4fb1f3828cd60c08dc7d8f9c695c606'}}
PRODUCT_NORMALIZED = {'crates/tria-wgpu/README.md': {'mode': '100644', 'blob': 'b5e72b72dfa4317f32b9f5fdceabd0a164f05487', 'bytes': 10260, 'sha256': '05caab4ea831141ddb9d3fffd71f104afa98bf6be97b87845cfeac5e82f8420f'}, 'crates/tria-wgpu/shaders/diffuse_roughness.wgsl': {'mode': '100644', 'blob': 'c1d1e3c0dbc407a330717a20a4a04a92b2f3088c', 'bytes': 2592, 'sha256': '43f044521843fbf5fa31c7b9e989eb1e6ea15e311b54ae817cf105434881b785'}, 'crates/tria-wgpu/src/baked_lightmap.rs': {'mode': '100644', 'blob': '7462876146143bde3cd3d2dbb59c9549e74f4333', 'bytes': 32588, 'sha256': '7d3be0c1632f8a7084bfe386e6be20eaefddf0abb4da3f18e5857028e088dae3'}, 'crates/tria-wgpu/src/diffuse_roughness.rs': {'mode': '100644', 'blob': '1e794dc6655b82066de15e32eb440dc15fc02f45', 'bytes': 13705, 'sha256': '8c057e6e6662e51c5942e856e52c6f35944ba20ede5386f057dad9a1142daf83'}, 'crates/tria-wgpu/src/gpu.rs': {'mode': '100644', 'blob': '73322640b7db9fd8f675344932861919b5a8c08e', 'bytes': 295369, 'sha256': '6165db1460efc76465ca95b9e0f9a33a0c8cd7dee37abf78ad9b0092aef3979d'}, 'crates/tria-wgpu/src/lib.rs': {'mode': '100644', 'blob': '572dd116cfe6993a31bcb10caaaf0a8f10e1a77a', 'bytes': 2892, 'sha256': '6a8a144d5c0d40d1bd9b51cc07eb3ab09d26a056241eb52fefa47df16dd73f64'}, 'crates/tria-wgpu/src/opacity_map.rs': {'mode': '100644', 'blob': 'eb20ac94ba1401214155d4ba1229b69c0f2c2c04', 'bytes': 19495, 'sha256': 'e9f3e4edc0b929732b62316a3415a6fb6aa3e9606af139c9f4165ba3b02f626e'}}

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
    oracle="scripts/r92-gpu-diffuse-roughness/verify.py"
    need(FORMATTED_FIXTURE[oracle]==FROZEN[oracle],"unchanged independent oracle")
    need(pins[STUDIO]["sha256"]==STUDIO_NORMALIZED_SHA,"exact final normalized Studio cross-owner guard")
    need(sha(Path("scripts/r92-corrected-root/formatter-rows.json").read_bytes())==FORMATTER_ROWS_SHA,"actual root formatter scope rows")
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
    need(direct(CANONICAL,canonical,STUDIO)["sha256"]==STUDIO_SHA,"old exact final V2 Studio guard")
    base=closure(MAIN)
    modified={n for n in RETAINED if n in PRODUCT}
    need(len(modified)==4,"exact four shared GPU implementation paths changed")
    for n,digest in RETAINED.items():
        need(direct(MAIN,base,n)["sha256"]==digest and canonical[n]==base[n],
             "unchanged accepted adjacent/historical source at actual old canonical "+n)
        if n not in modified:
            need(actual[n]==canonical[n] and pins[n]["sha256"]==digest,
                 "literal retained shader/implementation/test/oracle "+n)
    need(len(PRODUCT)==7 and set(PRODUCT)==set(PRODUCT_NORMALIZED),"exact isolated seven native product paths")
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
    need(scoped_delta(CANONICAL,PREFORMAT)=={n:r["status"] for n,r in PRODUCT.items()},"only seven exact reviewed GPU product files preformat")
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
    print(json.dumps({"schema":"tria-r92-native-gpu-corrected-source-v1",
         "helper":helper,"helperTree":tree,"main":MAIN,"mainTree":MAIN_TREE,
         "canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,
         "preformat":PREFORMAT,"preformatTree":PREFORMAT_TREE,
         "normalized":NORMALIZED,"normalizedTree":NORMALIZED_TREE,"paths":len(pins),
         "formatterRowsSha256":FORMATTER_ROWS_SHA,"nativeProductPaths":len(PRODUCT),
         "oldFrozenFixturePaths":len(FROZEN),"formattedFixturePaths":len(FORMATTED_FIXTURE),
         "sourceBytes":total,"sourceMap":{"bytes":len(source),"sha256":sha(source)},
         "retainedR90R91OldExactSource":len(RETAINED),"retainedR90R91CurrentLiteral":len(RETAINED)-len(modified),"allLiteral":True,"trackedClean":True},
         sort_keys=True,indent=2))

if __name__=="__main__":
    main()

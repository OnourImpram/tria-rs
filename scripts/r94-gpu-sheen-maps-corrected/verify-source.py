#!/usr/bin/env python3
"""Exact corrected R94 GPU source, genuine V1 old carryforward into V2 canonical."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

MAIN="3b525c95b7b272b73f0997abf4ec4d05ad6b2012"
MAIN_TREE="cf855da086c16c0bd4e1155e61cb7d9a460918e1"
OLD_CANONICAL="d3a90af81661d5ac10ca9b97020cd17813b21905"
OLD_CANONICAL_TREE="2d1863b594547b0ccc7e087f597107ce52704a9c"
CANONICAL="47822bead80a53b0fcc87c689fd6da8e2aef0507"
CANONICAL_TREE="007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2"
PREFORMAT="0552894606e4dd8cc866a47a5c5e21cd0e2738ab"
PREFORMAT_TREE="59cc6a500eb202373ddf4483c1d78708afc41c65"
NORMALIZED="e00163c1a66841b53da345f77080dd4bcaa7f4b2"
NORMALIZED_TREE="11523de2f607d22a468859e495087d206b6a9c2e"
SOURCE_MAP_SHA="a7fdbbfe0622f81d0088b55831ab6e0b54481e31b9c6347b5caaefe6e5fa266d"
SOURCE_COUNT="1046"
SOURCE_BYTES="14327102"
FORMATTER_ROWS_SHA="224c968685e53c75a553af0dce0675d7ea45858cc65bcdbbb9aa92f801cb656d"
STUDIO_NORMALIZED_SHA="cf6d2333cbc29f6b3ddaa3d50e6f5d159e74207b23df9b8b624365bdb1d6ae7c"
STUDIO="scripts/r94-studio-selected-branch-glb/verify-selected-branch.py"
STUDIO_OLD_SHA="32fe6985f53d42e5914f132aaed7137bfa5e4debc47aabf99d089f38d5a7720b"
STUDIO_SHA="cf6d2333cbc29f6b3ddaa3d50e6f5d159e74207b23df9b8b624365bdb1d6ae7c"
SDK_FIXTURE="crates/tria-wasm/src/textures/r94_texture_material_uses_tests.rs"
CARRYFORWARD="228c627c5f8f3c6f17ee87051a4d346632bc67fb80bb039ec7b36dbbf4c81c6b"
FROZEN = {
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
    "blob": "608e7f84e5790c39d2338f60f35e808165243d0c",
    "bytes": 50084,
    "mode": "100644",
    "sha256": "6976624e4126c381292a5d86f10533903bfeededf88ec35049bb9777aae6b28b"
  },
  "scripts/r94-gpu-sheen-maps/verify.py": {
    "blob": "46ab552d9d73de4abd551d2b43580f3f5c2b1c31",
    "bytes": 27353,
    "mode": "100644",
    "sha256": "e48f87a25a64268cd16ddef4e090cc3e330739875d3b6f5b3b47e9568c1f5b3b"
  }
}
RETAINED = {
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
PRODUCT = {
  "crates/tria-wgpu/README.md": {
    "status": "M",
    "before": {
      "blob": "a224309f7b71253272613c84f71a37ab1093758f",
      "bytes": 11545,
      "sha256": "04067b77d23214c42f6cb52c68ddd7a4e0364b6da33c67535887a18f7de0e082",
      "mode": "100644"
    },
    "after": {
      "blob": "9f6130c852c86446aac035033f9df5b2cde2a213",
      "bytes": 12687,
      "sha256": "68413ec35910dc537db0d7299d5d90996126abce548f720eaeef7bf23160dfc0",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/shaders/sheen_maps.wgsl": {
    "status": "A",
    "before": None,
    "after": {
      "blob": "e597b090cf9e799a68cc1cd89b0e0b87d115ba1f",
      "bytes": 1782,
      "sha256": "be87619568a30228a29d8d3a8d206bc39ae548ba9c569465cb4507b640687fea",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "status": "M",
    "before": {
      "blob": "a8947d9f6f848ecc280baa362eeaa3eb32095902",
      "bytes": 304210,
      "sha256": "9fb9632bb8aca0043f8a4ccd4b8c518253faece6866536676ec2524f92585535",
      "mode": "100644"
    },
    "after": {
      "blob": "11605b57f24f106146b64718a09378ed8e2ea2c7",
      "bytes": 309291,
      "sha256": "17cf26650fea59613ef8e1067967de06e5cd868d952d8cab8a165580821b3bb9",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/lib.rs": {
    "status": "M",
    "before": {
      "blob": "2b00b25d2b03c812110715da52f66bacabf6410d",
      "bytes": 3028,
      "sha256": "aadfbe9da2cfec1abbaa156d8b13c3422962f9dbabd3a02d0dc6e9f675fc5250",
      "mode": "100644"
    },
    "after": {
      "blob": "fa1519bbdd9ca8e9a963d9b32fd53ec048d7d190",
      "bytes": 3188,
      "sha256": "8a8940bd3db691cff811a21514c84bf27a15be2b66b489c567d8f20086c3f4ca",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "status": "M",
    "before": {
      "blob": "99e6191686e63d66582b67800099aae4b8307154",
      "bytes": 21196,
      "sha256": "1b514bd040479985ebc2c705548da9aded884fd3edf8015ea55e31ca58b373ab",
      "mode": "100644"
    },
    "after": {
      "blob": "7a7ce89fbfbc7426a61e8f5575263c3e9781c056",
      "bytes": 23857,
      "sha256": "dc2d38715ab9f4768030bc93591232a84770bf64a4b6bbc644a78f6e2e02e165",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/sheen_maps.rs": {
    "status": "A",
    "before": None,
    "after": {
      "blob": "5aa81e5e0fe4544f54559ef1eea4b89926e2e628",
      "bytes": 18366,
      "sha256": "ad5a6e987ede0c08d1eddc2adb1cecc080d743db50b8edd206a1f0d1454a7a70",
      "mode": "100644"
    }
  }
}
FORMATTED_FIXTURE = {'crates/tria-wgpu/tests/r94_gpu_sheen_maps_api.rs': {'mode': '100644', 'blob': 'e0b755b445ab7e266c811c00d469655ea5e33f7a', 'bytes': 686, 'sha256': 'df3f2edbd64959fffced529baabada23447c4d77e6f270c33a21dd239adf12c4'}, 'crates/tria-wgpu/tests/r94_gpu_sheen_maps_desired.rs': {'mode': '100644', 'blob': 'f70e74c02dda747e4711d39a5e8ce1edaf47e5df', 'bytes': 2283, 'sha256': '8bc281b0ed48bcd83a80495c70d4774c2735f51749b0adc930490208d413e242'}, 'crates/tria-wgpu/tests/r94_gpu_sheen_maps_legacy.rs': {'mode': '100644', 'blob': '1cd3ba08ecf1be6aca9e973f10516af8accbf55c', 'bytes': 290, 'sha256': 'c9db71f225dfdbacd0a1829ec960026282e8b094b2eb96bb8810ee5ba6b796f1'}, 'crates/tria-wgpu/tests/r94_gpu_sheen_maps_support/mod.rs': {'mode': '100644', 'blob': '16d9934aae6d0a3637dde29590dfbb3c748b7b6b', 'bytes': 50701, 'sha256': '68c1e3fb979f36b799e261923bbdc9cdcbd23d16921da39cf4a19429c4db0291'}, 'scripts/r94-gpu-sheen-maps/verify.py': {'mode': '100644', 'blob': '46ab552d9d73de4abd551d2b43580f3f5c2b1c31', 'bytes': 27353, 'sha256': 'e48f87a25a64268cd16ddef4e090cc3e330739875d3b6f5b3b47e9568c1f5b3b'}}
PRODUCT_NORMALIZED = {'crates/tria-wgpu/README.md': {'mode': '100644', 'blob': '9f6130c852c86446aac035033f9df5b2cde2a213', 'bytes': 12687, 'sha256': '68413ec35910dc537db0d7299d5d90996126abce548f720eaeef7bf23160dfc0'}, 'crates/tria-wgpu/shaders/sheen_maps.wgsl': {'mode': '100644', 'blob': 'e597b090cf9e799a68cc1cd89b0e0b87d115ba1f', 'bytes': 1782, 'sha256': 'be87619568a30228a29d8d3a8d206bc39ae548ba9c569465cb4507b640687fea'}, 'crates/tria-wgpu/src/gpu.rs': {'mode': '100644', 'blob': '11605b57f24f106146b64718a09378ed8e2ea2c7', 'bytes': 309291, 'sha256': '17cf26650fea59613ef8e1067967de06e5cd868d952d8cab8a165580821b3bb9'}, 'crates/tria-wgpu/src/lib.rs': {'mode': '100644', 'blob': 'fa1519bbdd9ca8e9a963d9b32fd53ec048d7d190', 'bytes': 3188, 'sha256': '8a8940bd3db691cff811a21514c84bf27a15be2b66b489c567d8f20086c3f4ca'}, 'crates/tria-wgpu/src/opacity_map.rs': {'mode': '100644', 'blob': '7a7ce89fbfbc7426a61e8f5575263c3e9781c056', 'bytes': 23857, 'sha256': 'dc2d38715ab9f4768030bc93591232a84770bf64a4b6bbc644a78f6e2e02e165'}, 'crates/tria-wgpu/src/sheen_maps.rs': {'mode': '100644', 'blob': '1bd10eafee37ddabc118690353382c98432dfba5', 'bytes': 18395, 'sha256': '958418c35375bf37594209ebb11698a51e5a091e700d00625a492605e31ae30d'}}
TOP={".gitattributes","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml",
    "scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py",
    "scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py",
    "scripts/r93-gpu-ibl-occlusion/verify.py","scripts/r94-gpu-sheen-maps/verify.py",STUDIO}
def need(x,m):
    if not x:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON key "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def git(*a):
    return subprocess.check_output(["git",*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def objhash(t,b):return hashlib.sha1(t+b" "+str(len(b)).encode()+b"\0"+b).hexdigest()
def identity(c):
    need(git("rev-parse",c).decode().strip()==c,"exact Git commit")
    raw=git("cat-file","commit",c);need(objhash(b"commit",raw)==c,"direct Git commit "+c)
    h=raw.split(b"\n\n",1)[0].splitlines();t=[x[5:].decode()for x in h if x.startswith(b"tree ")]
    p=[x[7:].decode()for x in h if x.startswith(b"parent ")]
    need(len(t)==1,"one exact commit tree")
    return t[0],p
def closure(c):
    rows={}
    for e in git("ls-tree","-r","-z",c).split(b"\0"):
        if not e:continue
        spec,n=e.split(b"\t",1);n=n.decode();mode,typ,blob=spec.decode().split()
        if not(n.startswith("crates/")or n in TOP):continue
        need(typ=="blob"and mode in ("100644","100755")and n not in rows,"regular unique source "+n)
        rows[n]=(mode,blob)
    return rows
def direct(c,table,n):
    if n not in table:return None
    mode,blob=table[n];b=git("show",c+":"+n)
    need(objhash(b"blob",b)==blob,"direct previous source Git blob "+n)
    return {"mode":mode,"blob":blob,"bytes":len(b),"sha256":sha(b)}
def delta(a,b,scoped=False):
    rows={}
    for l in git("diff","--name-status","--no-renames",a,b).decode().splitlines():
        s,n=l.split("\t",1)
        if scoped and not(n.startswith("crates/tria-wgpu/")or n=="scripts/r94-gpu-sheen-maps/verify.py"):continue
        need(n not in rows,"unique Git delta "+n);rows[n]=s
    return rows
def main():
    need(len(sys.argv)==2,"usage verify-source.py exact helper")
    h=sys.argv[1];need(git("rev-parse","HEAD").decode().strip()==h,"exact helper checkout")
    ht,hp=identity(h);need(hp==[NORMALIZED],"helper sole normalized parent")
    need(identity(NORMALIZED)==(NORMALIZED_TREE,[PREFORMAT]),"normalized exact preformat parent")
    need(identity(PREFORMAT)==(PREFORMAT_TREE,[CANONICAL]),"preformat exact V2 canonical parent")
    need(identity(CANONICAL)==(CANONICAL_TREE,[OLD_CANONICAL]),"V2 direct V1 canonical child")
    need(identity(OLD_CANONICAL)==(OLD_CANONICAL_TREE,[MAIN]),"V1 sole accepted main parent")
    need(identity(MAIN)[0]==MAIN_TREE and not git("status","--porcelain","--untracked-files=all"),"exact accepted main and clean helper")
    need(delta(OLD_CANONICAL,CANONICAL)=={SDK_FIXTURE:"M",STUDIO:"M"},"V2 only two unrelated approved fixture/verifier corrections")
    b=Path(__file__).with_name("r94-old-v1-v2-carryforward.json").read_bytes()
    need(sha(b)==CARRYFORWARD,"exact independent V1 actual→V2 scoped carryforward")
    cf=strict(b);need(cf["identity"][CANONICAL]["parents"]==[OLD_CANONICAL] and cf["gpuCompleteCrateScope"]["allLiteral"] is True and cf["gpuCompleteCrateScope"]["rows"]==215 and cf["broadClosure"]["sameRows"]==1041,"actual old GPU source carried literally without V2 rerun")
    src=Path(__file__).with_name("source-pins.json").read_bytes();need(sha(src)==SOURCE_MAP_SHA,"literal owner full normalized source map")
    pins=strict(src);actual,pre,can,old,base=[closure(c)for c in (NORMALIZED,PREFORMAT,CANONICAL,OLD_CANONICAL,MAIN)]
    need(set(pins)==set(actual)==set(closure(h))and closure(h)==actual and TOP<=set(actual),"complete normalized source closure unchanged by helper")
    need(set(can)==set(old)and {n for n in can if can[n]!=old[n]}=={SDK_FIXTURE,STUDIO},"exact V1→V2 two broad source rows")
    need(len(can)==1043 and int(SOURCE_COUNT)==len(pins)and int(SOURCE_BYTES)==sum(v["bytes"] for v in pins.values()),"full pinned inventory")
    need(direct(OLD_CANONICAL,old,STUDIO)["sha256"]==STUDIO_OLD_SHA and direct(CANONICAL,can,STUDIO)["sha256"]==STUDIO_SHA and pins[STUDIO]["sha256"]==STUDIO_NORMALIZED_SHA,"exact Studio final current and old guard pins")
    need(sha(Path("scripts/r94-corrected-root/formatter-rows.json").read_bytes())==FORMATTER_ROWS_SHA,"exact root actual formatter row map")
    need(set(FORMATTED_FIXTURE)==set(FROZEN)and all(pins.get(n)==row for n,row in FORMATTED_FIXTURE.items()),"all five exact normalized frozen fixture rows")
    oracle="scripts/r94-gpu-sheen-maps/verify.py";need(FORMATTED_FIXTURE[oracle]==FROZEN[oracle],"independent Python oracle unmodified")
    for n,row in FROZEN.items():
        need(direct(OLD_CANONICAL,old,n)==direct(CANONICAL,can,n)==direct(PREFORMAT,pre,n)==row,"literal old V1/V2/preformat fixture "+n)
    need(len(PRODUCT)==6 and set(PRODUCT)==set(PRODUCT_NORMALIZED),"exact six reviewed native product paths")
    modified=set(RETAINED)&set(PRODUCT)
    need(modified=={"crates/tria-wgpu/README.md","crates/tria-wgpu/src/gpu.rs","crates/tria-wgpu/src/lib.rs","crates/tria-wgpu/src/opacity_map.rs"},"exact four shared old source implementation/documentation paths")
    for n,row in RETAINED.items():
        need(direct(MAIN,base,n)==direct(OLD_CANONICAL,old,n)==direct(CANONICAL,can,n)==row,"old accepted R93 source retained literally through V2 "+n)
        if n not in modified:need(actual[n]==can[n]and pins[n]==row,"literal retained R93 shader, implementation and frozen controls "+n)
    for n,row in PRODUCT.items():
        need(direct(CANONICAL,can,n)==row["before"]and direct(PREFORMAT,pre,n)==row["after"]and pins[n]==PRODUCT_NORMALIZED[n],"exact reviewed preformat and normalized product "+n)
        if not n.endswith(".rs"):need(actual[n]==pre[n],"non-Rust product remains literal")
    need(delta(MAIN,OLD_CANONICAL,True)==dict.fromkeys(FROZEN,"A") and not delta(OLD_CANONICAL,CANONICAL,True),"only five genuine old test additions, no V2 GPU edit")
    need(delta(CANONICAL,PREFORMAT,True)=={n:r["status"]for n,r in PRODUCT.items()},"exact six GPU product files")
    fmt=delta(PREFORMAT,NORMALIZED,True)
    need(set(fmt)<={n for n in set(FROZEN)|set(PRODUCT) if n.endswith(".rs")}and set(fmt.values())<={"M"},"only root-admitted Rust formatter delta in GPU scope")
    total=0
    for n,row in sorted(pins.items()):
        mode,blob=actual[n];path=Path(n)
        need(path.is_file()and not path.is_symlink()and path.resolve()==Path.cwd()/n,"regular source checkout "+n)
        data=path.read_bytes();need({"mode":mode,"blob":blob,"bytes":len(data),"sha256":sha(data)}==row and objhash(b"blob",data)==blob,"direct normalized Git blob/mode and disk bytes "+n)
        total+=len(data)
    print(json.dumps({"schema":"tria-r94-native-gpu-corrected-source-v1","helper":h,"helperTree":ht,"main":MAIN,"mainTree":MAIN_TREE,"oldActualCanonical":OLD_CANONICAL,"oldActualCanonicalTree":OLD_CANONICAL_TREE,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"preformat":PREFORMAT,"preformatTree":PREFORMAT_TREE,"normalized":NORMALIZED,"normalizedTree":NORMALIZED_TREE,"paths":len(pins),"sourceBytes":total,"sourceMap":{"bytes":len(src),"sha256":sha(src)},"formatterRowsSha256":FORMATTER_ROWS_SHA,"nativeProductPaths":6,"oldFrozenFixturePaths":5,"formattedFixturePaths":5,"retainedR93OldExactSource":len(RETAINED),"retainedR93CurrentLiteral":len(RETAINED)-len(modified),"oldV1V2Carryforward":CARRYFORWARD,"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

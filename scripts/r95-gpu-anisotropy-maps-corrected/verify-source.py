#!/usr/bin/env python3
"""Exact corrected R95 native source, admitted V1–V3 carryforward and root formatter."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
MAIN="0731e1a952ef822f22d5fb06f9b22034133d00d1"
MAIN_TREE="fba0c244d55cec7f75e333a726ad1a1f27dfd27b"
OLD_CANONICAL="e0ac98b310f71cc1a9965a564c9c57d208a52043"
OLD_CANONICAL_TREE="fbc1d1b15370dd1ee43030f994654a14009f5b40"
V2="7d15aded588f780d98c9562ab13826fd7a444203"
V2_TREE="c26c92f4cf0bc4837676e65caf8d18ca364766fb"
CANONICAL="d1d0e15deef285e73ecb1634e075e166db0b77f2"
CANONICAL_TREE="b51b12e7bb92079ed8352d8c01a7ec896a3c7f57"
PREFORMAT="ec0b4e36683425f7389351e8a9380bb0fb081468"
PREFORMAT_TREE="3c5d10305b62da9ebfcb57a9b0a1df0ef2df635b"
NORMALIZED="bfae96e64d42de842e57aca5f409b1b2f1ca1697"
NORMALIZED_TREE="395df1fc5e709a960ad18cbec401bad2360fab70"
SOURCE_MAP_SHA="ced44c3abe56a0e6ee13d845ee8843f7056647f3f4e9e4959bceee22a140b912"
SOURCE_COUNT=1067
SOURCE_BYTES=14615397
STUDIO="scripts/r95-studio-imported-transform/verify-imported-transform.py"
STUDIO_OLD_SHA="807fa859cda6e060ecfdf28fee0983103db1aeef93c48fa043dab27426ee8b5e"
STUDIO_SHA="eac38fbb8894e97001a5a535e4ed6556cc4120fe9b427bf118677a9df79fd3d0"
STUDIO_NORMALIZED_SHA="eac38fbb8894e97001a5a535e4ed6556cc4120fe9b427bf118677a9df79fd3d0"
FORMATTER_ROWS_SHA="4729d03019b5c985c1455da969b9abc026db069b714d051de9d030ba7b4c1fdc"
CARRYFORWARD="408951e6823245486f1b92c31a60e0a83b780b8e9839123b555cde854c2e11ae"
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
PRODUCT={
  "crates/tria-wgpu/README.md": {
    "status": "M",
    "before": {
      "bytes": 12687,
      "sha256": "68413ec35910dc537db0d7299d5d90996126abce548f720eaeef7bf23160dfc0",
      "blob": "9f6130c852c86446aac035033f9df5b2cde2a213",
      "mode": "100644"
    },
    "after": {
      "bytes": 14417,
      "sha256": "b77a2c3ef2c3c5aae6334a5d4dc0ff3946f8254024ea7d6c727cb1f00e78fca1",
      "blob": "89675822d9badce8685bedbd3e515323b2d46b48",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/shaders/anisotropy_maps.wgsl": {
    "status": "A",
    "before": None,
    "after": {
      "bytes": 3112,
      "sha256": "99cd97abfcfe208d3d70c61390014297e0bf24ecf6bd2143432f1591988f89dc",
      "blob": "7418ede85669bbaae19f2483824fcf265969ef6e",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/anisotropy_maps.rs": {
    "status": "A",
    "before": None,
    "after": {
      "bytes": 21362,
      "sha256": "179f56b5673a28cddc348dcb3c03eb390671ebd5c88dc263d0975633d6fcef21",
      "blob": "ba5ca4eaaa6b88e2ffce427ce4156be68f7ffc42",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "status": "M",
    "before": {
      "bytes": 309291,
      "sha256": "17cf26650fea59613ef8e1067967de06e5cd868d952d8cab8a165580821b3bb9",
      "blob": "11605b57f24f106146b64718a09378ed8e2ea2c7",
      "mode": "100644"
    },
    "after": {
      "bytes": 314225,
      "sha256": "168efa195f606ca96bcc6941fc65af2740fe2204f966b2692dfb7c58e5774c13",
      "blob": "20d936c56bc8dc1175191ce4960a7f7d201f36ad",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/lib.rs": {
    "status": "M",
    "before": {
      "bytes": 3188,
      "sha256": "8a8940bd3db691cff811a21514c84bf27a15be2b66b489c567d8f20086c3f4ca",
      "blob": "fa1519bbdd9ca8e9a963d9b32fd53ec048d7d190",
      "mode": "100644"
    },
    "after": {
      "bytes": 3354,
      "sha256": "cce48250946e2074f6772384f5e67c5f2b9de8a5d08b1179184dc54291f3729a",
      "blob": "2e76b680c3ab591df8036b3fceef3b38171e2aa4",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "status": "M",
    "before": {
      "bytes": 23857,
      "sha256": "dc2d38715ab9f4768030bc93591232a84770bf64a4b6bbc644a78f6e2e02e165",
      "blob": "7a7ce89fbfbc7426a61e8f5575263c3e9781c056",
      "mode": "100644"
    },
    "after": {
      "bytes": 24815,
      "sha256": "0b63931f330d3fbda4f8aecdece02f498079efca367da35605d93d8e00ec8720",
      "blob": "e4b627041abcece7a17e678fd9efdce325751576",
      "mode": "100644"
    }
  }
}
FORMATTED_FIXTURE={'crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_api.rs': {'mode': '100644', 'blob': '344c62bdc2a806d4464c75e0b3113aa1fbba8ccc', 'bytes': 778, 'sha256': '2a208b8362c6f4fe26feb2f5edb5e5740ce6ad7691db66171fd7bcc5e6886462'}, 'crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_desired.rs': {'mode': '100644', 'blob': 'd63df6db2d9f1eeafb339306bc7e3d2adc0cf5f1', 'bytes': 2035, 'sha256': '8f45ff721ff479bee4a0c3d4ce628b60fb3378ffe4dcaafba3011595fdb5562d'}, 'crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_legacy.rs': {'mode': '100644', 'blob': '9cfebf51f826e3ec3f173900c85042982b0a4c89', 'bytes': 312, 'sha256': '09a83091f28c3acdf81d76565f039afbf6ea55aecab93863e8d34055bfc3c7dc'}, 'crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_support/mod.rs': {'mode': '100644', 'blob': '43c53bffa64b62e114bd8bbb71300c8a9840f842', 'bytes': 51811, 'sha256': '0d6fc6f4e4bdb2030891ad922597087cf01db147ed366476f607505741ace106'}, 'scripts/r95-gpu-anisotropy-maps/verify.py': {'mode': '100644', 'blob': '21d0b2292fe0dbc62e20fb1b2cfd246793618f20', 'bytes': 29386, 'sha256': 'a91587050f0c6260a2fbfd7753ca1db8fb0f33be2217960df33abad99d230d31'}}
PRODUCT_NORMALIZED={'crates/tria-wgpu/README.md': {'mode': '100644', 'blob': '89675822d9badce8685bedbd3e515323b2d46b48', 'bytes': 14417, 'sha256': 'b77a2c3ef2c3c5aae6334a5d4dc0ff3946f8254024ea7d6c727cb1f00e78fca1'}, 'crates/tria-wgpu/shaders/anisotropy_maps.wgsl': {'mode': '100644', 'blob': '7418ede85669bbaae19f2483824fcf265969ef6e', 'bytes': 3112, 'sha256': '99cd97abfcfe208d3d70c61390014297e0bf24ecf6bd2143432f1591988f89dc'}, 'crates/tria-wgpu/src/anisotropy_maps.rs': {'mode': '100644', 'blob': '4d26a5d6ca9d71380158464defa81d38687480c8', 'bytes': 21940, 'sha256': '213596a024c8094b64fe62110be9915440c5aabefa0598cfaa184b5b9a1ab7d4'}, 'crates/tria-wgpu/src/gpu.rs': {'mode': '100644', 'blob': '20d936c56bc8dc1175191ce4960a7f7d201f36ad', 'bytes': 314225, 'sha256': '168efa195f606ca96bcc6941fc65af2740fe2204f966b2692dfb7c58e5774c13'}, 'crates/tria-wgpu/src/lib.rs': {'mode': '100644', 'blob': '2e76b680c3ab591df8036b3fceef3b38171e2aa4', 'bytes': 3354, 'sha256': 'cce48250946e2074f6772384f5e67c5f2b9de8a5d08b1179184dc54291f3729a'}, 'crates/tria-wgpu/src/opacity_map.rs': {'mode': '100644', 'blob': 'e4b627041abcece7a17e678fd9efdce325751576', 'bytes': 24815, 'sha256': '0b63931f330d3fbda4f8aecdece02f498079efca367da35605d93d8e00ec8720'}}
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
def direct(commit,table,n):
    if n not in table:return None
    return row(n,git("show",commit+":"+n),*table[n])
def delta(a,b,scoped=False):
    rows={}
    for l in git("diff","--name-status","--no-renames",a,b).decode().splitlines():
        s,n=l.split("\t",1)
        if scoped and not(n.startswith("crates/tria-wgpu/")or n=="scripts/r95-gpu-anisotropy-maps/verify.py"):continue
        need(n not in rows,"unique Git delta "+n);rows[n]=s
    return rows
def main():
    need(len(sys.argv)==2,"usage verify-source.py exact helper")
    h=sys.argv[1];need(git("rev-parse","HEAD").decode().strip()==h,"exact helper checkout")
    ht,hp=identity(h);need(hp==[NORMALIZED],"helper sole normalized parent")
    need(identity(NORMALIZED)==(NORMALIZED_TREE,[PREFORMAT]),"normalized exact preformat parent")
    need(identity(PREFORMAT)==(PREFORMAT_TREE,[CANONICAL]),"preformat exact V3 canonical parent")
    need(identity(CANONICAL)==(CANONICAL_TREE,[V2]),"V3 sole V2 canonical")
    need(identity(V2)==(V2_TREE,[OLD_CANONICAL]),"V2 sole V1 canonical")
    need(identity(OLD_CANONICAL)==(OLD_CANONICAL_TREE,[MAIN]),"V1 sole accepted main parent")
    need(identity(MAIN)[0]==MAIN_TREE and not git("status","--porcelain","--untracked-files=all"),"exact accepted main and clean helper")
    need(delta(OLD_CANONICAL,V2)=={"scripts/r95-studio-imported-transform/browser.cjs":"M",STUDIO:"M"},"V2 exact unrelated Studio corrections")
    need(delta(V2,CANONICAL)=={"apps/studio/src/r95_restore_imported_transform_tests.rs":"M",STUDIO:"M"},"V3 exact unrelated Studio corrections")
    b=Path(__file__).with_name("r95-old-v1-v2-v3-carryforward.json").read_bytes()
    need(sha(b)==CARRYFORWARD,"exact independent V1 actual to V3 carryforward")
    cf=strict(b);g=cf["gpu"]
    need(cf["V1"]==OLD_CANONICAL and cf["V2"]==V2 and cf["V3"]==CANONICAL and cf["soleV3Parent"]==V2 and cf["allCrateSourceLiteral"]==1050 and g["incoming1063"]==1063 and g["literalNativeAndOtherSourceRows"]==1062 and g["noGPUFixtureOrProductChanged"] is True and g["nativeRaw404Retained472AndOldNoCall115Carry"] is True,"actual old GPU source carried literally without V2/V3 rerun")
    src=Path(__file__).with_name("source-pins.json").read_bytes();need(sha(src)==SOURCE_MAP_SHA,"literal full normalized source map")
    pins=strict(src);actual,pre,can,v2,old,base=[closure(c)for c in (NORMALIZED,PREFORMAT,CANONICAL,V2,OLD_CANONICAL,MAIN)]
    need(set(pins)==set(actual)==set(closure(h))and closure(h)==actual and TOP<=set(actual),"complete normalized source closure unchanged by helper")
    need(set(can)==set(v2)==set(old)and {n for n in can if can[n]!=old[n]}=={STUDIO} and {n for n in v2 if v2[n]!=old[n]}=={STUDIO} and {n for n in can if can[n]!=v2[n]}=={STUDIO},"exact sole unrelated V1→V2→V3 broad source row")
    need(len(can)==1063 and SOURCE_COUNT==len(pins)and SOURCE_BYTES==sum(v["bytes"] for v in pins.values()),"whole normalized source inventory")
    need(direct(OLD_CANONICAL,old,STUDIO)["sha256"]==STUDIO_OLD_SHA and direct(CANONICAL,can,STUDIO)["sha256"]==STUDIO_SHA and pins[STUDIO]["sha256"]==STUDIO_NORMALIZED_SHA,"exact final Studio provenance")
    need(sha(Path("scripts/r95-corrected-root/formatter-rows.json").read_bytes())==FORMATTER_ROWS_SHA,"exact root actual formatter row map")
    need(set(FORMATTED_FIXTURE)==set(FROZEN)and all(pins.get(n)==v for n,v in FORMATTED_FIXTURE.items()),"all five exact normalized frozen fixtures")
    oracle="scripts/r95-gpu-anisotropy-maps/verify.py";need(FORMATTED_FIXTURE[oracle]==FROZEN[oracle],"independent Python oracle unmodified")
    for n,v in FROZEN.items():
        need(direct(OLD_CANONICAL,old,n)==direct(V2,v2,n)==direct(CANONICAL,can,n)==direct(PREFORMAT,pre,n)==v,"literal old V1/V2/V3/preformat fixture "+n)
    need(len(PRODUCT)==6 and set(PRODUCT)==set(PRODUCT_NORMALIZED),"exact six reviewed native product paths")
    modified=set(RETAINED_R94)&set(PRODUCT)
    need(modified=={"crates/tria-wgpu/README.md","crates/tria-wgpu/src/gpu.rs","crates/tria-wgpu/src/lib.rs","crates/tria-wgpu/src/opacity_map.rs"},"exact four shared R94 implementation/documentation paths")
    for n,v in RETAINED_R94.items():
        need(direct(MAIN,base,n)==direct(OLD_CANONICAL,old,n)==direct(V2,v2,n)==direct(CANONICAL,can,n)==v,"old accepted R94 source literal through V3 "+n)
        if n not in modified:need(actual[n]==can[n]and pins[n]==v,"literal retained R94 shader, implementation and frozen controls "+n)
    for n,v in PRODUCT.items():
        need(direct(CANONICAL,can,n)==v["before"]and direct(PREFORMAT,pre,n)==v["after"]and pins[n]==PRODUCT_NORMALIZED[n],"exact reviewed preformat and normalized product "+n)
        if not n.endswith(".rs"):need(actual[n]==pre[n],"non-Rust product remains literal")
    need(delta(MAIN,OLD_CANONICAL,True)==dict.fromkeys(FROZEN,"A") and not delta(OLD_CANONICAL,CANONICAL,True),"only five genuine old test additions, no V2/V3 GPU edit")
    need(delta(CANONICAL,PREFORMAT,True)=={n:v["status"]for n,v in PRODUCT.items()},"exact six GPU product files")
    fmt=delta(PREFORMAT,NORMALIZED,True)
    need(set(fmt)<={n for n in set(FROZEN)|set(PRODUCT) if n.endswith(".rs")}and set(fmt.values())<={"M"},"only root-admitted Rust formatter within GPU scope")
    index={}
    for e in git("ls-files","--stage","-z").split(b"\0"):
        if not e:continue
        spec,n=e.split(b"\t",1);mode,blob,stage=spec.decode().split();n=n.decode()
        if n in actual:
            need(n not in index and stage=="0","unique tracked scope index "+n);index[n]=(mode,blob)
    need(index==actual,"complete normalized tracked source index")
    total=0
    for n,v in sorted(pins.items()):
        mode,blob=actual[n];path=Path(n)
        need(path.is_file()and not path.is_symlink()and path.resolve()==Path.cwd()/n,"regular source checkout "+n)
        data=path.read_bytes();need(row(n,data,mode,blob)==v,"direct normalized Git blob/mode and disk bytes "+n)
        total+=len(data)
    print(json.dumps({"schema":"tria-r95-native-gpu-corrected-source-v1","helper":h,"helperTree":ht,"main":MAIN,"mainTree":MAIN_TREE,"oldActualCanonical":OLD_CANONICAL,"oldActualCanonicalTree":OLD_CANONICAL_TREE,"oldV2":V2,"oldV2Tree":V2_TREE,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"preformat":PREFORMAT,"preformatTree":PREFORMAT_TREE,"normalized":NORMALIZED,"normalizedTree":NORMALIZED_TREE,"paths":len(pins),"sourceBytes":total,"sourceMap":{"bytes":len(src),"sha256":sha(src)},"formatterRowsSha256":FORMATTER_ROWS_SHA,"nativeProductPaths":6,"oldFrozenFixturePaths":5,"formattedFixturePaths":5,"retainedR94OldExactSource":len(RETAINED_R94),"retainedR94CurrentLiteral":len(RETAINED_R94)-len(modified),"oldV1V2V3Carryforward":CARRYFORWARD,"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

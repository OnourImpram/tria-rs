#!/usr/bin/env python3
"""Exact corrected R96 native GPU source, genuine old V4 and actual root formatter."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
MAIN="d7da43f150bd43a88bb3b0325ce34152840814c6"
MAIN_TREE="db55b58e6f302ae1adfcb36ed650deeb72778d31"
PRIOR_NORMALIZED="bfae96e64d42de842e57aca5f409b1b2f1ca1697"
PRIOR_NORMALIZED_TREE="395df1fc5e709a960ad18cbec401bad2360fab70"
V1="7b95a74b82483605d5a48d68efc9426ca6cbc601"
V1_TREE="2d93a058a61005eedf65e9984d922b32a26387ca"
V3="16052fdee92c183db97ee680232a52a4716eabbf"
V3_TREE="7cce0fec5f1d722b681f9193cdd1e35ce343dfdc"
CANONICAL="bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79"
CANONICAL_TREE="a2e96d9635c45e06477097aca02c879badaf15ec"
PREFORMAT="9b67b4566b882fa39c8d4ab965faa7c73aa503d6"
PREFORMAT_TREE="a9957fe75eb76121aa26b753383ede95e4caadfa"
NORMALIZED="b05e8f90a4636aa6d782eca81d97be64c9bf6cf1"
NORMALIZED_TREE="34b96b47441748cd727ce4971a61f3b81d351295"
SOURCE_MAP_SHA="3a57a0d8871510e0d674dc031668fe15d4335236685f9e2af342f077b0d5c6a2"
SOURCE_COUNT=1088
SOURCE_BYTES=15078570
OLD_SOURCE_MAP_SHA="dd43a8565f320d6fdbb2666092c3ede63103f6f501b1c7fb64573d6c53192be8"
STUDIO="scripts/r96-studio-import-recovery/verify-recovery.py"
STUDIO_SHA="5b4407ce7f907f0ea3b0f4974f43d60b56c44f0bcf6a985e175b513862a6f3be"
STUDIO_NORMALIZED_SHA="5b4407ce7f907f0ea3b0f4974f43d60b56c44f0bcf6a985e175b513862a6f3be"
FORMATTER_ROWS_SHA="09e7fd3ceff8d01f69294d94f4aa4fbfce4a282297c0e53db9c221addb106a8b"
OLD_ORIGIN_SHA="017e910fdbbfdcac4a62528bb9eb83e3f4394465665c3c09a52772171983cb88"
FROZEN={
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_api.rs": {
    "bytes": 618,
    "sha256": "f8d0f495c6f63a8c7bda39da7ac7f63e38bd3e1c3d2ef339c254eb909393804f",
    "blob": "f42139e84416a34f3948b9ba452b825c5bf3ac59",
    "mode": "100644"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_desired.rs": {
    "bytes": 2113,
    "sha256": "ee69a3aaa69814642f51eb348fa95dc1656711b23dad79385543d15acb1bc262",
    "blob": "be8ff31191c45bcb3fbd1f48b7af9e4ef7999765",
    "mode": "100644"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_legacy.rs": {
    "bytes": 296,
    "sha256": "31abaa0465f78c2dabb001e9e40c1bb8e1b8a9a96a59a6e86af5633ee18fc57c",
    "blob": "07a7cd439831792b3efb2fbb3c702fd623f0e461",
    "mode": "100644"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs": {
    "bytes": 45857,
    "sha256": "e92fce3e99dd94a9b0c2802175be5ba0c3ba48c7d8746ce71f8fc7419b28e4a8",
    "blob": "cca4bf7061682b27794f3dbdad7b2fc6d070ebd6",
    "mode": "100644"
  },
  "scripts/r96-gpu-view-depth-fog/verify.py": {
    "bytes": 27266,
    "sha256": "0d9261ebed1f56eabb3f8d423d6a521a471ea93f94c52af644232ae5ddf0dba4",
    "blob": "23bdcd4349c568ec717f2119a641db26512e145f",
    "mode": "100644"
  }
}
RETAINED_R95={
  "crates/tria-wgpu/README.md": {
    "blob": "89675822d9badce8685bedbd3e515323b2d46b48",
    "bytes": 14417,
    "mode": "100644",
    "sha256": "b77a2c3ef2c3c5aae6334a5d4dc0ff3946f8254024ea7d6c727cb1f00e78fca1"
  },
  "crates/tria-wgpu/shaders/anisotropy_maps.wgsl": {
    "blob": "7418ede85669bbaae19f2483824fcf265969ef6e",
    "bytes": 3112,
    "mode": "100644",
    "sha256": "99cd97abfcfe208d3d70c61390014297e0bf24ecf6bd2143432f1591988f89dc"
  },
  "crates/tria-wgpu/src/anisotropy_maps.rs": {
    "blob": "4d26a5d6ca9d71380158464defa81d38687480c8",
    "bytes": 21940,
    "mode": "100644",
    "sha256": "213596a024c8094b64fe62110be9915440c5aabefa0598cfaa184b5b9a1ab7d4"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "blob": "20d936c56bc8dc1175191ce4960a7f7d201f36ad",
    "bytes": 314225,
    "mode": "100644",
    "sha256": "168efa195f606ca96bcc6941fc65af2740fe2204f966b2692dfb7c58e5774c13"
  },
  "crates/tria-wgpu/src/lib.rs": {
    "blob": "2e76b680c3ab591df8036b3fceef3b38171e2aa4",
    "bytes": 3354,
    "mode": "100644",
    "sha256": "cce48250946e2074f6772384f5e67c5f2b9de8a5d08b1179184dc54291f3729a"
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "blob": "e4b627041abcece7a17e678fd9efdce325751576",
    "bytes": 24815,
    "mode": "100644",
    "sha256": "0b63931f330d3fbda4f8aecdece02f498079efca367da35605d93d8e00ec8720"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_api.rs": {
    "blob": "344c62bdc2a806d4464c75e0b3113aa1fbba8ccc",
    "bytes": 778,
    "mode": "100644",
    "sha256": "2a208b8362c6f4fe26feb2f5edb5e5740ce6ad7691db66171fd7bcc5e6886462"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_desired.rs": {
    "blob": "d63df6db2d9f1eeafb339306bc7e3d2adc0cf5f1",
    "bytes": 2035,
    "mode": "100644",
    "sha256": "8f45ff721ff479bee4a0c3d4ce628b60fb3378ffe4dcaafba3011595fdb5562d"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_legacy.rs": {
    "blob": "9cfebf51f826e3ec3f173900c85042982b0a4c89",
    "bytes": 312,
    "mode": "100644",
    "sha256": "09a83091f28c3acdf81d76565f039afbf6ea55aecab93863e8d34055bfc3c7dc"
  },
  "crates/tria-wgpu/tests/r95_gpu_anisotropy_maps_support/mod.rs": {
    "blob": "43c53bffa64b62e114bd8bbb71300c8a9840f842",
    "bytes": 51811,
    "mode": "100644",
    "sha256": "0d6fc6f4e4bdb2030891ad922597087cf01db147ed366476f607505741ace106"
  },
  "scripts/r95-gpu-anisotropy-maps/verify.py": {
    "blob": "21d0b2292fe0dbc62e20fb1b2cfd246793618f20",
    "bytes": 29386,
    "mode": "100644",
    "sha256": "a91587050f0c6260a2fbfd7753ca1db8fb0f33be2217960df33abad99d230d31"
  }
}

PRODUCT={
  "crates/tria-wgpu/README.md": {
    "status": "M",
    "before": {
      "blob": "89675822d9badce8685bedbd3e515323b2d46b48",
      "bytes": 14417,
      "sha256": "b77a2c3ef2c3c5aae6334a5d4dc0ff3946f8254024ea7d6c727cb1f00e78fca1",
      "mode": "100644"
    },
    "after": {
      "blob": "6f5f1506c0900a438e0feb166822f87e99c66142",
      "bytes": 16317,
      "sha256": "24c3aa88eff1874953728cd09be520513f8866b2dde72c44b1b7cfd54e99cd7d",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/shaders/view_depth_fog.wgsl": {
    "status": "A",
    "before": None,
    "after": {
      "blob": "95c32c362aace45a4bf5663fdcb98202c0f27b5d",
      "bytes": 1728,
      "sha256": "4e767261dc35a757f5b0b1d9c64ab06a61a295bdf9d09b46f64124bd06841e86",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/baked_lightmap.rs": {
    "status": "M",
    "before": {
      "blob": "7462876146143bde3cd3d2dbb59c9549e74f4333",
      "bytes": 32588,
      "sha256": "7d3be0c1632f8a7084bfe386e6be20eaefddf0abb4da3f18e5857028e088dae3",
      "mode": "100644"
    },
    "after": {
      "blob": "888dc3d54984577051774b29fdb21eaa1a724508",
      "bytes": 36031,
      "sha256": "12cd4b96c3751db987c797911e8333b25bcd3944e87bb77535ae7e4cc261a176",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "status": "M",
    "before": {
      "blob": "20d936c56bc8dc1175191ce4960a7f7d201f36ad",
      "bytes": 314225,
      "sha256": "168efa195f606ca96bcc6941fc65af2740fe2204f966b2692dfb7c58e5774c13",
      "mode": "100644"
    },
    "after": {
      "blob": "d1fd6d33a39159378f27e9b63d2c5d458a7a8836",
      "bytes": 323314,
      "sha256": "4820c05b56b399fa0d7217c60b7bfecd138fab47c2ca4afd5c0fb3b6439bfe01",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/lib.rs": {
    "status": "M",
    "before": {
      "blob": "2e76b680c3ab591df8036b3fceef3b38171e2aa4",
      "bytes": 3354,
      "sha256": "cce48250946e2074f6772384f5e67c5f2b9de8a5d08b1179184dc54291f3729a",
      "mode": "100644"
    },
    "after": {
      "blob": "c493711325f69c6dde25ae1959f637f3a40e8005",
      "bytes": 3539,
      "sha256": "a8ad5abb0870ef884caf927359c36b36826cc8767c7dfa7c89404fc27476822c",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "status": "M",
    "before": {
      "blob": "e4b627041abcece7a17e678fd9efdce325751576",
      "bytes": 24815,
      "sha256": "0b63931f330d3fbda4f8aecdece02f498079efca367da35605d93d8e00ec8720",
      "mode": "100644"
    },
    "after": {
      "blob": "9e33e427b4b5f3953fabe9a354df00dab71a8946",
      "bytes": 27072,
      "sha256": "2ae66ded1134e6033d1f51db52af156f00d557a670c4f10884a003f01a17b327",
      "mode": "100644"
    }
  },
  "crates/tria-wgpu/src/view_depth_fog.rs": {
    "status": "A",
    "before": None,
    "after": {
      "blob": "8c53ac07008dc177fd71691ceec6621beebb9a0d",
      "bytes": 23229,
      "sha256": "7438c6f97bc228ad2d75a18b1eff59f84cdff4faccb7ebe5bbc7e981fe104bc6",
      "mode": "100644"
    }
  }
}
FORMATTED_FIXTURE={
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_api.rs": {
    "blob": "3060cf41aa5c8f79caeb5d8e8636f5af71c3a861",
    "bytes": 733,
    "mode": "100644",
    "sha256": "56f7ee65d98cd8b8c2edac13b5561a0c18db9ea7b1d5c239ca7e960438383f1f"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_desired.rs": {
    "blob": "a65a18f3cd33a50f1a7846ac540c4a16d84cfe74",
    "bytes": 2404,
    "mode": "100644",
    "sha256": "98f8cfa581595fe73f8cb3bc4255885cb43a0f918421ed3b9dd262f04b787636"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_legacy.rs": {
    "blob": "07a7cd439831792b3efb2fbb3c702fd623f0e461",
    "bytes": 296,
    "mode": "100644",
    "sha256": "31abaa0465f78c2dabb001e9e40c1bb8e1b8a9a96a59a6e86af5633ee18fc57c"
  },
  "crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs": {
    "blob": "0cf11bae66be69a751eaa9be2579930f24f4d7f5",
    "bytes": 57168,
    "mode": "100644",
    "sha256": "fae8169e18d02e134fe57807669a88faa52a3fce18569107f4b97894f8484c4b"
  },
  "scripts/r96-gpu-view-depth-fog/verify.py": {
    "blob": "23bdcd4349c568ec717f2119a641db26512e145f",
    "bytes": 27266,
    "mode": "100644",
    "sha256": "0d9261ebed1f56eabb3f8d423d6a521a471ea93f94c52af644232ae5ddf0dba4"
  }
}
PRODUCT_NORMALIZED={
  "crates/tria-wgpu/README.md": {
    "blob": "6f5f1506c0900a438e0feb166822f87e99c66142",
    "bytes": 16317,
    "mode": "100644",
    "sha256": "24c3aa88eff1874953728cd09be520513f8866b2dde72c44b1b7cfd54e99cd7d"
  },
  "crates/tria-wgpu/shaders/view_depth_fog.wgsl": {
    "blob": "95c32c362aace45a4bf5663fdcb98202c0f27b5d",
    "bytes": 1728,
    "mode": "100644",
    "sha256": "4e767261dc35a757f5b0b1d9c64ab06a61a295bdf9d09b46f64124bd06841e86"
  },
  "crates/tria-wgpu/src/baked_lightmap.rs": {
    "blob": "87a232a2a23a8dbfaa0ac1bb5b784251afba7e26",
    "bytes": 36159,
    "mode": "100644",
    "sha256": "fc86dc06986396cb875bb80c83cec8ccd8b06f9cfc8df13b4be335431997f6fb"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "blob": "8529320e655e646f8561c1236d12360d27dc0766",
    "bytes": 325044,
    "mode": "100644",
    "sha256": "6dab9b49c27309b4327d586e8b8b748791d79564d39d9773d836918ca7d2ccd5"
  },
  "crates/tria-wgpu/src/lib.rs": {
    "blob": "c493711325f69c6dde25ae1959f637f3a40e8005",
    "bytes": 3539,
    "mode": "100644",
    "sha256": "a8ad5abb0870ef884caf927359c36b36826cc8767c7dfa7c89404fc27476822c"
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "blob": "acbe24e82d29dcc2387870b15ef98d9ae23cbdce",
    "bytes": 27332,
    "mode": "100644",
    "sha256": "ce76e74f40bf8192d9dbbcafe68ac6a390451d2ba54c2b7d3cc1047c79078d61"
  },
  "crates/tria-wgpu/src/view_depth_fog.rs": {
    "blob": "ef9dd6dba3df743bda5ebc77cea19b149a0acc52",
    "bytes": 25321,
    "mode": "100644",
    "sha256": "c6488d0fd170f7831448153f40a992f4f02aae45839c45be6955f84cfd98cd2d"
  }
}
OLD_TOP={".gitattributes","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml",
    "scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py",
    "scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py",
    "scripts/r93-gpu-ibl-occlusion/verify.py","scripts/r94-gpu-sheen-maps/verify.py",
    "scripts/r95-gpu-anisotropy-maps/verify.py"}
TOP=OLD_TOP|{"scripts/r96-gpu-view-depth-fog/verify.py",STUDIO}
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
        if scoped and not(n.startswith("crates/tria-wgpu/")or n=="scripts/r96-gpu-view-depth-fog/verify.py"):continue
        need(n not in rows,"unique Git delta "+n);rows[n]=s
    return rows
def exact_map(table):
    # Reconstruct all historical Git blob bytes in one read-only batch.
    names=sorted(table)
    inputs="".join(table[n][1]+"\n"for n in names).encode()
    data=subprocess.check_output(["git","cat-file","--batch"],input=inputs,env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
    start=0;pins={}
    for n in names:
        mode,blob=table[n];end=data.index(b"\n",start);a,t,c=data[start:end].decode().split()
        need(a==blob and t=="blob"and c.isdecimal(),"exact canonical Git batch header "+n)
        count=int(c);begin=end+1;end=begin+count
        need(end<len(data)and data[end:end+1]==b"\n","complete Git batch blob "+n)
        pins[n]=row(n,data[begin:end],mode,blob);start=end+1
    need(start==len(data),"all canonical batch consumed")
    return pins
def main():
    need(len(sys.argv)==2,"usage verify-source.py exact helper")
    h=sys.argv[1];need(git("rev-parse","HEAD").decode().strip()==h,"exact helper checkout")
    ht,hp=identity(h);need(hp==[NORMALIZED],"helper sole normalized parent")
    need(identity(NORMALIZED)==(NORMALIZED_TREE,[PREFORMAT]),"normalized exact preformat parent")
    need(identity(PREFORMAT)==(PREFORMAT_TREE,[CANONICAL]),"preformat exact V4 canonical parent")
    need(identity(CANONICAL)==(CANONICAL_TREE,[MAIN]) and identity(V1)==(V1_TREE,[MAIN]) and identity(V3)==(V3_TREE,[MAIN]),"all exact canonical siblings sole accepted main")
    need(identity(MAIN)[0]==MAIN_TREE and identity(PRIOR_NORMALIZED)[0]==PRIOR_NORMALIZED_TREE and not git("status","--porcelain","--untracked-files=all"),"exact accepted main and clean helper")
    changed={"crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs":"M","scripts/r96-gpu-view-depth-fog/verify.py":"M"}
    need(delta(V1,V3)==changed and delta(V3,CANONICAL)==changed,"two exact V3 and V4 fixture-only corrections; old failures preserved")
    origin=Path(__file__).with_name("r96-old-v4-origin.json").read_bytes();need(sha(origin)==OLD_ORIGIN_SHA,"exact admitted V4 origin and failed ancestors")
    o=strict(origin);need(o["newCanonical"]["commit"]==CANONICAL and o["originalCanonical"]["commit"]==V1 and o["v3Canonical"]["commit"]==V3 and o["originalV1"]["gpuConclusion"]=="skipped" and o["originalV2"]["conclusion"]==o["originalV3"]["conclusion"]=="failure" and o["v3"]["observedFull1FirstBakedCell"]==[96,96,96,255],"explicit old source and partial prior failures")
    src=Path(__file__).with_name("source-pins.json").read_bytes();need(sha(src)==SOURCE_MAP_SHA,"literal full normalized source map")
    pins=strict(src);actual,pre,can,v3,v1,base=[closure(c)for c in (NORMALIZED,PREFORMAT,CANONICAL,V3,V1,MAIN)]
    need(closure(PRIOR_NORMALIZED)==base,"entire native crates and retained official guards literal R95 actual normalized to accepted main")
    need(set(pins)==set(actual)==set(closure(h))and closure(h)==actual and TOP<=set(actual),"complete normalized source closure unchanged by helper")
    need(set(can)==set(v3)==set(v1) and all({n for n in can if can[n]!=t[n]}==set(changed) for t in (v3,v1)),"exact two V1/V3/V4 broad source rows")
    oldpins=exact_map(can);oldbytes=(json.dumps(oldpins,sort_keys=True,indent=2)+"\n").encode()
    need(len(oldpins)==1084 and sum(v["bytes"]for v in oldpins.values())==14947019 and sha(oldbytes)==OLD_SOURCE_MAP_SHA,"entire genuine V4 hosted raw source map")
    need(SOURCE_COUNT==len(pins)and SOURCE_BYTES==sum(v["bytes"]for v in pins.values()),"whole normalized source inventory")
    need(oldpins[STUDIO]["sha256"]==STUDIO_SHA and pins[STUDIO]["sha256"]==STUDIO_NORMALIZED_SHA,"exact final Studio provenance")
    need(sha(Path("scripts/r96-corrected-root/formatter-rows.json").read_bytes())==FORMATTER_ROWS_SHA,"exact root actual formatter row map")
    need(set(FORMATTED_FIXTURE)==set(FROZEN)and all(pins.get(n)==v for n,v in FORMATTED_FIXTURE.items()),"all five exact normalized frozen fixtures")
    oracle="scripts/r96-gpu-view-depth-fog/verify.py";need(FORMATTED_FIXTURE[oracle]==FROZEN[oracle],"independent Python oracle unmodified")
    for n,v in FROZEN.items():need(oldpins[n]==direct(PREFORMAT,pre,n)==v,"exact genuine V4 preformat frozen fixture "+n)
    need(len(PRODUCT)==7 and set(PRODUCT)==set(PRODUCT_NORMALIZED),"exact seven reviewed native product paths")
    modified=set(RETAINED_R95)&set(PRODUCT)
    need(modified=={"crates/tria-wgpu/README.md","crates/tria-wgpu/src/gpu.rs","crates/tria-wgpu/src/lib.rs","crates/tria-wgpu/src/opacity_map.rs"},"exact four shared R95 paths")
    for n,v in RETAINED_R95.items():
        need(direct(MAIN,base,n)==oldpins[n]==v,"old admitted R95 source literal through V4 "+n)
        if n not in modified:need(actual[n]==can[n]and pins[n]==v,"literal retained R95 shader and controls "+n)
    for n,v in PRODUCT.items():
        need(oldpins.get(n)==v["before"]and direct(PREFORMAT,pre,n)==v["after"]and pins[n]==PRODUCT_NORMALIZED[n],"exact reviewed product "+n)
        if not n.endswith(".rs"):need(actual[n]==pre[n],"non-Rust product remains literal")
    need(delta(MAIN,CANONICAL,True)==dict.fromkeys(FROZEN,"A"),"only five canonical GPU fixture additions")
    need(delta(CANONICAL,PREFORMAT,True)=={n:v["status"]for n,v in PRODUCT.items()},"exact seven GPU product paths")
    fmt=delta(PREFORMAT,NORMALIZED,True)
    need(set(fmt)<={n for n in set(FROZEN)|set(PRODUCT) if n.endswith(".rs")}and set(fmt.values())<={"M"},"only root-admitted Rust formatter in scoped GPU")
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
    print(json.dumps({"schema":"tria-r96-native-gpu-corrected-source-v1","helper":h,"helperTree":ht,"main":MAIN,"mainTree":MAIN_TREE,"originalV1":V1,"originalV1Tree":V1_TREE,"originalV3":V3,"originalV3Tree":V3_TREE,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"preformat":PREFORMAT,"preformatTree":PREFORMAT_TREE,"normalized":NORMALIZED,"normalizedTree":NORMALIZED_TREE,"paths":len(pins),"sourceBytes":total,"sourceMap":{"bytes":len(src),"sha256":sha(src)},"oldV4SourceMap":{"bytes":len(oldbytes),"sha256":sha(oldbytes)},"formatterRowsSha256":FORMATTER_ROWS_SHA,"nativeProductPaths":7,"oldFrozenFixturePaths":5,"formattedFixturePaths":5,"retainedR95OldExactSource":len(RETAINED_R95),"retainedR95CurrentLiteral":len(RETAINED_R95)-len(modified),"oldV4OriginSha256":OLD_ORIGIN_SHA,"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

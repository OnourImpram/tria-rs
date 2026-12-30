#!/usr/bin/env python3
"""Exact R97 corrected native GPU canonical, original actual and root formatter source."""
import base64,gzip,hashlib,json,os,subprocess,sys
from pathlib import Path
MAIN="a6b6d623b1d6700176c7f730949b08021e738544"
MAIN_TREE="914acafaaec49b6c2f5b623f2e097f2ee1517e95"
CANONICAL="88ace41b801359808e66e1edaa4e25cb85cf5848"
CANONICAL_TREE="8f6e742a0816cb60a2cbcce993dddfeabd2cd237"
OLD_HELPER="fdb2253c1f7cd261e865985c56a2cdf737f4a3bc"
OLD_HELPER_TREE="f833a50fee93eec2bcf4474f76c8895723b43ff9"
OLD_SOURCE_MAP_SHA="6b5e6a2d860501614b1edfdf416e0e848f909c45b0d1475dfa411290d4cadb59"
OLD_OWNER_SHA="b205bbb5602bed57c4ed4481fa6593bcab3bdfc408de7d199b11c4eb5757cc94"
PREFORMAT="82e4c3c9fbce80db66112ffd624cdabd6d0e5c8a"
PREFORMAT_TREE="0b2003d2af47ccfda1d714dbef289820063f4e00"
NORMALIZED="f447f072e4205781967159376e2f8c1a2da1924d"
NORMALIZED_TREE="1a5bed471fcd28d43770f49044103bb993b0f2b7"
SOURCE_MAP_SHA="6e7796ef2774deeba1c997bdae89ebcf3cbbd8e810478cb3edc3f66cc65f6c15"
SOURCE_COUNT=1109
SOURCE_BYTES=15702146
FORMATTER_ROWS_SHA="a333db107e1b1236c41ff95e1bfbf53cdd6ef419516c052c43363063e4581f25"
STUDIO="scripts/r97-studio-history-preview/verify-history-preview.py"
STUDIO_OLD_SHA="1e12851cee9242b3e447be006cdeb8235c9ccfdd4249bb3af55d0ba55912b934"
STUDIO_NORMAL_SHA="1e12851cee9242b3e447be006cdeb8235c9ccfdd4249bb3af55d0ba55912b934"
FROZEN={
  "crates/tria-wgpu/tests/r97_gpu_flat_shading_api.rs": {
    "mode": "100644",
    "blob": "17f527789b81efa7979d25f5f1f9dc1216214f17",
    "bytes": 481,
    "sha256": "658fbb9bd864d4b834f57a655e1aa788e22b54e5e6c3d4d27fdb1efccc501852"
  },
  "crates/tria-wgpu/tests/r97_gpu_flat_shading_desired.rs": {
    "mode": "100644",
    "blob": "2b9914d99ba14ae51dc80b09425e83e6bde6d126",
    "bytes": 1824,
    "sha256": "51956c74d0dc085e4fcdd19102f90e875328f75a74ac3d6aa539b0481a3674a0"
  },
  "crates/tria-wgpu/tests/r97_gpu_flat_shading_legacy.rs": {
    "mode": "100644",
    "blob": "608b8dd483b27006b17c73918882d721010d0c75",
    "bytes": 293,
    "sha256": "5dad11ead28a5e59e93a5e0605235a538b04579f2f0aeae6681224c0687a7c29"
  },
  "crates/tria-wgpu/tests/r97_gpu_flat_shading_support/mod.rs": {
    "mode": "100644",
    "blob": "cdc6bc391b1266d9374d1c8f31099b860469087b",
    "bytes": 43243,
    "sha256": "32a6ce179d8f9041deb4ea43b71e35de09e85124f612ea5c9ae97e2c953eb318"
  },
  "scripts/r97-gpu-flat-shading/verify.py": {
    "mode": "100644",
    "blob": "b6ac8b9fd4d5c5497318fc0322e4cf24f0bf55c7",
    "bytes": 24884,
    "sha256": "b1e9b54cc7854f6f7cd58d4e0a3781c48b961d5d4edd9289c1d90415ebc77ca8"
  }
}
FOCUSED_R96={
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
  },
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
    "mode": "100644",
    "blob": "23bdcd4349c568ec717f2119a641db26512e145f",
    "sha256": "0d9261ebed1f56eabb3f8d423d6a521a471ea93f94c52af644232ae5ddf0dba4",
    "bytes": 27266
  }
}
OLD_TOP={".gitattributes","AGENTS.md","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml",
    "scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py",
    "scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py",
    "scripts/r93-gpu-ibl-occlusion/verify.py","scripts/r94-gpu-sheen-maps/verify.py",
    "scripts/r95-gpu-anisotropy-maps/verify.py","scripts/r96-gpu-view-depth-fog/verify.py"}

PRODUCT={
  "crates/tria-wgpu/README.md": {
    "status": "M",
    "before": {
      "mode": "100644",
      "blob": "6f5f1506c0900a438e0feb166822f87e99c66142",
      "bytes": 16317,
      "sha256": "24c3aa88eff1874953728cd09be520513f8866b2dde72c44b1b7cfd54e99cd7d"
    },
    "after": {
      "mode": "100644",
      "blob": "c3bd07d073abb236975f192b386f531e099bae40",
      "bytes": 18240,
      "sha256": "45e3071da66b54e9cffa293c6adb8094effdb6771aff87f070de757cb03143ea"
    }
  },
  "crates/tria-wgpu/src/flat_shading.rs": {
    "status": "A",
    "before": None,
    "after": {
      "mode": "100644",
      "blob": "8bdc550ffa1ae2b1b8380cd5524e77b17c10d034",
      "bytes": 29761,
      "sha256": "a7244582e5c3d75799197c4e132629c794e1f8f2803b1feba741e1e2836bf128"
    }
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "status": "M",
    "before": {
      "mode": "100644",
      "blob": "8529320e655e646f8561c1236d12360d27dc0766",
      "bytes": 325044,
      "sha256": "6dab9b49c27309b4327d586e8b8b748791d79564d39d9773d836918ca7d2ccd5"
    },
    "after": {
      "mode": "100644",
      "blob": "3cf2a43b19744133970b00fd291ebc6ab38b5e3b",
      "bytes": 333000,
      "sha256": "bc4966bbaeb1fceb9e9789e65c695ef985c9af86f430a75ac43b819da5fa0f3f"
    }
  },
  "crates/tria-wgpu/src/lib.rs": {
    "status": "M",
    "before": {
      "mode": "100644",
      "blob": "c493711325f69c6dde25ae1959f637f3a40e8005",
      "bytes": 3539,
      "sha256": "a8ad5abb0870ef884caf927359c36b36826cc8767c7dfa7c89404fc27476822c"
    },
    "after": {
      "mode": "100644",
      "blob": "2f09216102baefbd2550de21f50a0f5f17667c38",
      "bytes": 3694,
      "sha256": "b5c521ad20e77639332e80e64983745a4e459a73cb06c064a3889e584f71f9bd"
    }
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "status": "M",
    "before": {
      "mode": "100644",
      "blob": "acbe24e82d29dcc2387870b15ef98d9ae23cbdce",
      "bytes": 27332,
      "sha256": "ce76e74f40bf8192d9dbbcafe68ac6a390451d2ba54c2b7d3cc1047c79078d61"
    },
    "after": {
      "mode": "100644",
      "blob": "939507a1c8d8fa07f2262483d453e0314ed3fa36",
      "bytes": 29225,
      "sha256": "d3c545ec12e4e1a594d7cded560db01fc869359f0e474a73c795f97458562586"
    }
  }
}
NORMAL_PRODUCT={
  "crates/tria-wgpu/README.md": {
    "blob": "c3bd07d073abb236975f192b386f531e099bae40",
    "bytes": 18240,
    "mode": "100644",
    "sha256": "45e3071da66b54e9cffa293c6adb8094effdb6771aff87f070de757cb03143ea"
  },
  "crates/tria-wgpu/src/flat_shading.rs": {
    "blob": "80e500dd24c689ff351154f2371e944dc30428fa",
    "bytes": 31624,
    "mode": "100644",
    "sha256": "47337fc803a50d01ae89d085c394da60675b87078d5b02d3eaa3edf04d0e5b46"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "blob": "9750db601994fc40c4e422a397dd72c9f18c0685",
    "bytes": 333070,
    "mode": "100644",
    "sha256": "4cd1985ba856031f35a5eff85fd5f67a89a29f8fa8030084e5f9e9e892de1f8e"
  },
  "crates/tria-wgpu/src/lib.rs": {
    "blob": "2f09216102baefbd2550de21f50a0f5f17667c38",
    "bytes": 3694,
    "mode": "100644",
    "sha256": "b5c521ad20e77639332e80e64983745a4e459a73cb06c064a3889e584f71f9bd"
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "blob": "939507a1c8d8fa07f2262483d453e0314ed3fa36",
    "bytes": 29225,
    "mode": "100644",
    "sha256": "d3c545ec12e4e1a594d7cded560db01fc869359f0e474a73c795f97458562586"
  }
}
NORMAL_FROZEN={
  "crates/tria-wgpu/tests/r97_gpu_flat_shading_api.rs": {
    "blob": "17f527789b81efa7979d25f5f1f9dc1216214f17",
    "bytes": 481,
    "mode": "100644",
    "sha256": "658fbb9bd864d4b834f57a655e1aa788e22b54e5e6c3d4d27fdb1efccc501852"
  },
  "crates/tria-wgpu/tests/r97_gpu_flat_shading_desired.rs": {
    "blob": "532f4910c0e6b8362f912502dd9e5d2ac200f8f6",
    "bytes": 1966,
    "mode": "100644",
    "sha256": "4b9ff55eb5e8bf20e04166c0c7bb621ecf8d2683940a231e5dc1759d6b03262c"
  },
  "crates/tria-wgpu/tests/r97_gpu_flat_shading_legacy.rs": {
    "blob": "608b8dd483b27006b17c73918882d721010d0c75",
    "bytes": 293,
    "mode": "100644",
    "sha256": "5dad11ead28a5e59e93a5e0605235a538b04579f2f0aeae6681224c0687a7c29"
  },
  "crates/tria-wgpu/tests/r97_gpu_flat_shading_support/mod.rs": {
    "blob": "a6fa8566907de654f10b01bd3106fb374ec5c8ed",
    "bytes": 53283,
    "mode": "100644",
    "sha256": "78cd1c92f83b6adec4276040e38000b214c4ceee06e58e4e757152de889af011"
  },
  "scripts/r97-gpu-flat-shading/verify.py": {
    "blob": "b6ac8b9fd4d5c5497318fc0322e4cf24f0bf55c7",
    "bytes": 24884,
    "mode": "100644",
    "sha256": "b1e9b54cc7854f6f7cd58d4e0a3781c48b961d5d4edd9289c1d90415ebc77ca8"
  }
}
TOP=OLD_TOP|{"scripts/r97-gpu-flat-shading/verify.py",STUDIO}
BASE=Path(__file__).resolve().parent
def need(v,m):
    if not v:raise AssertionError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def rec(b):return {"bytes":len(b),"sha256":sha(b)}
def strict(b):
    def obj(rows):
        d={}
        for k,v in rows:need(k not in d,"duplicate JSON "+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))
def git(*a):
    return subprocess.check_output(["git",*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def identity(commit):
    need(git("rev-parse",commit).decode().strip()==commit,"exact Git commit")
    raw=git("cat-file","commit",commit)
    need(hashlib.sha1(b"commit "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==commit,"raw commit identity "+commit)
    h=raw.split(b"\n\n",1)[0].splitlines()
    ts=[x[5:].decode()for x in h if x.startswith(b"tree ")]
    ps=[x[7:].decode()for x in h if x.startswith(b"parent ")]
    need(len(ts)==1,"one exact tree")
    return ts[0],ps
def closure(commit):
    d={}
    for entry in git("ls-tree","-r","-z",commit).split(b"\0"):
        if not entry:continue
        spec,p=entry.split(b"\t",1);n=p.decode()
        if not(n.startswith("crates/")or n in TOP):continue
        mode,typ,blob=spec.decode().split()
        need(typ=="blob"and mode in("100644","100755")and n not in d,"regular unique tracked source "+n)
        d[n]=(mode,blob)
    return d
def row(n,b,mode,blob):
    need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==blob,"reconstructed Git blob "+n)
    return {"mode":mode,"blob":blob,"bytes":len(b),"sha256":sha(b)}
def historical_native_rows():
    enc=(BASE/"r96-final-ordinary-carry.gzip64").read_bytes()
    need(rec(enc)=={"bytes":79584,"sha256":"1c10e31a204019f147b19a640e3dea30b6ece5a5a4f72605c50437679a120c14"},"exact prior source receipt transport")
    z=base64.b64decode(enc,validate=True);raw=gzip.decompress(z)
    need(rec(z)=={"bytes":59686,"sha256":"b103c12ad9ca25ada0070a17706959a7707489e1825015b07984e2321d71af40"} and rec(raw)=={"bytes":172735,"sha256":"f793a09add7483bb49e45db44c846ca697a7d417ad7378d5947da811f4b3ab45"},"previously independently admitted final ordinary GPU source carry")
    p=strict(raw);q=p["gpuAllTarget"];rows=q["files"]
    need(p["ordinary"]["tree"]==MAIN_TREE and p["all18OutsideBothNativeGpuClosures"] and p["broadSource"]["knownFourUnrelatedNetChangesVsNormalized"] and q["all416Literal"] and q["all229GpuPackage"]and q["count"]==len(rows)==416 and q["bytes"]==sum(v["bytes"]for v in rows.values())==8350543,"prior actual source scoped carry, no broad normalized equality")
    b=json.dumps(rows,sort_keys=True,indent=2).encode()+b"\n"
    need(rec(b)==q["modeBlobMap"]=={"bytes":96600,"sha256":"f978636d57c6f6fae9dc022c957632c9c4ae503ed3bc6594457749d34a312026"},"literal previous relevant native map")
    return rows,rec(raw)

def git_row(commit,n,tree):
    if n not in tree:return None
    m,b=tree[n]
    return row(n,git("show",commit+":"+n),m,b)
def own_delta(a,b):
    return {n for n in set(a)|set(b) if (n.startswith("crates/tria-wgpu/")or n.startswith("scripts/r97-gpu-flat-shading/"))and a.get(n)!=b.get(n)}
def formatter_relation(n,pre,norm,rows):
    if pre==norm:
        if n not in rows:return
    need(n in rows,"exact formatter row for "+n)
    f=rows[n]
    need(f["before"]==pre["sha256"]and f["after"]==norm["sha256"]and f["before_bytes"]==pre["bytes"]and f["after_bytes"]==norm["bytes"]and f["before_blob"]==pre["blob"]and f["after_blob"]==norm["blob"]and f["changed"]==(pre!=norm) and pre["mode"]==norm["mode"],"literal formatter binding "+n)
def main():
    need(len(sys.argv)==2,"usage verify-source.py exact-helper-head")
    helper=sys.argv[1]
    need(git("rev-parse","HEAD").decode().strip()==helper,"exact helper checkout")
    t,parents=identity(helper)
    need(parents==[NORMALIZED] and identity(NORMALIZED)==(NORMALIZED_TREE,[PREFORMAT])and identity(PREFORMAT)==(PREFORMAT_TREE,[CANONICAL]) and identity(CANONICAL)==(CANONICAL_TREE,[MAIN]) and identity(MAIN)[0]==MAIN_TREE and identity(OLD_HELPER)==(OLD_HELPER_TREE,[CANONICAL]),"exact old/combined/preformat/normalized/helper source chain")
    need(not git("status","--porcelain","--untracked-files=all"),"clean exact helper")
    old=closure(CANONICAL);base=closure(MAIN);prior=closure(OLD_HELPER);pre=closure(PREFORMAT);norm=closure(NORMALIZED)
    need(prior==old and closure(helper)==norm,"exact old and new helper relevant source closures")
    oldpin=git("show",OLD_HELPER+":scripts/r97-gpu-flat-shading-old/source-pins.json");oldpins=strict(oldpin)
    need(rec(oldpin)=={"bytes":262766,"sha256":OLD_SOURCE_MAP_SHA}and len(oldpins)==1106 and sum(v["bytes"]for v in oldpins.values())==15585798 and set(oldpins)==set(old),"original actual old full source map")
    need(sha(git("show",OLD_HELPER+":scripts/r97-gpu-flat-shading-old/owner.sha256"))==OLD_OWNER_SHA,"literal original actual public V2 owner")
    need(all(git_row(CANONICAL,n,old)==v for n,v in oldpins.items()),"every original actual old canonical row")
    need(own_delta(base,old)==set(FROZEN) and not(set(FROZEN)&set(base)) and all(oldpins[n]==v for n,v in FROZEN.items()) and oldpins[STUDIO]["sha256"]==STUDIO_OLD_SHA,"five frozen literal old additions and original Studio guard")
    rows,carry=historical_native_rows()
    need(all(oldpins[n]==v and base[n]==old[n]==(v["mode"],v["blob"])for n,v in rows.items()),"all416 earlier actual native relevant before new product")
    need(all(oldpins[n]==v and old[n]==base[n]for n,v in FOCUSED_R96.items()),"all12 previous original actual before new product")
    need(own_delta(old,pre)==set(PRODUCT) and len(PRODUCT)==5,"exact five scoped new native product paths before formatting")
    need(set(NORMAL_PRODUCT)==set(PRODUCT)and set(NORMAL_FROZEN)==set(FROZEN),"exact final normalized product and fixture maps")
    b=(BASE/"source-pins.json").read_bytes();pins=strict(b)
    need(sha(b)==SOURCE_MAP_SHA and set(pins)==set(norm) and TOP<=set(norm) and len(pins)==SOURCE_COUNT and sum(v["bytes"]for v in pins.values())==SOURCE_BYTES,"complete normalized current source map")
    formatter=(Path("scripts/r97-corrected-root")/"formatter-rows.json").read_bytes()
    need(sha(formatter)==FORMATTER_ROWS_SHA,"exact root actual formatter rows")
    fr=strict(formatter);need(isinstance(fr,list),"root formatter rows list");fm={}
    for f in fr:
        n=f["path"];need(n not in fm,"unique root formatter row");fm[n]=f
    delta=own_delta(pre,norm)
    need(delta<=set(PRODUCT)|set(FROZEN) and delta=={n for n in set(PRODUCT)|set(FROZEN)if pre.get(n)!=norm.get(n)},"only own allowed formatter changes")
    for n,v in PRODUCT.items():
        need(git_row(CANONICAL,n,old)==v["before"]and git_row(PREFORMAT,n,pre)==v["after"]and pins[n]==NORMAL_PRODUCT[n]==git_row(NORMALIZED,n,norm),"exact three-stage product "+n)
        formatter_relation(n,v["after"],pins[n],fm)
    for n,v in FROZEN.items():
        need(git_row(PREFORMAT,n,pre)==v and pins[n]==NORMAL_FROZEN[n]==git_row(NORMALIZED,n,norm),"frozen preformat and actual normalized fixture "+n)
        formatter_relation(n,v,pins[n],fm)
    need(all(old.get(n)==pre.get(n)==norm.get(n)and pins[n]==v for n,v in FOCUSED_R96.items()if n not in PRODUCT),"all untouched focused previous GPU product/fixtures/guard literal")
    need(all(old.get(n)==pre.get(n)==norm.get(n)for n in OLD_TOP),"exact historic Cargo/guard source")
    need(pins[STUDIO]["sha256"]==STUDIO_NORMAL_SHA,"root-bound final Studio guard")
    idx={}
    for e in git("ls-files","--stage","-z").split(b"\0"):
        if not e:continue
        spec,name=e.split(b"\t",1);mode,bo,stage=spec.decode().split();n=name.decode()
        if n in norm:
            need(n not in idx and stage=="0","unique tracked stage "+n);idx[n]=(mode,bo)
    need(idx==norm,"full index exact normalized source")
    root=Path.cwd().resolve()
    for n,(mode,bo)in norm.items():
        f=root/n
        need(f.is_file()and not f.is_symlink()and f.resolve()==f and (f.stat().st_mode&0o111!=0)==(mode=="100755"),"regular tracked source mode "+n)
        need(row(n,f.read_bytes(),mode,bo)==pins[n],"complete literal normalized Git and disk "+n)
    print(json.dumps({"schema":"tria-r97-gpu-flat-shading-corrected-source-v1","helper":helper,"helperTree":t,"main":MAIN,"mainTree":MAIN_TREE,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"oldHelper":OLD_HELPER,"oldHelperTree":OLD_HELPER_TREE,"oldSourceMap":rec(oldpin),"preformat":PREFORMAT,"preformatTree":PREFORMAT_TREE,"normalized":NORMALIZED,"normalizedTree":NORMALIZED_TREE,"sourceMap":rec(b),"paths":len(pins),"sourceBytes":SOURCE_BYTES,"frozenFixturePaths":5,"productPaths":5,"formatterRows":rec(formatter),"oldActualSources416BeforeProduct":True,"retainedFocusedUnchanged":len(set(FOCUSED_R96)-set(PRODUCT)),"priorSourceCarryReceipt":carry,"previousBroadDependencyUniversalEqualityAfterProductNotClaimed":True,"combinedStudioGuard":{"path":STUDIO,"sha256":STUDIO_NORMAL_SHA},"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

#!/usr/bin/env python3
"""R97 old exact root-admitted R96 and full canonical source closure; no product edit."""
import base64,gzip,hashlib,json,os,subprocess,sys
from pathlib import Path
MAIN="a6b6d623b1d6700176c7f730949b08021e738544"
MAIN_TREE="914acafaaec49b6c2f5b623f2e097f2ee1517e95"
CANONICAL="88ace41b801359808e66e1edaa4e25cb85cf5848"
CANONICAL_TREE="8f6e742a0816cb60a2cbcce993dddfeabd2cd237"
SOURCE_MAP_SHA="6b5e6a2d860501614b1edfdf416e0e848f909c45b0d1475dfa411290d4cadb59"
SOURCE_COUNT=1106
SOURCE_BYTES=15585798
STUDIO="scripts/r97-studio-history-preview/verify-history-preview.py"
STUDIO_SHA="1e12851cee9242b3e447be006cdeb8235c9ccfdd4249bb3af55d0ba55912b934"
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
def main():
    need(len(sys.argv)==2,"usage verify-source.py exact-helper-head")
    helper=sys.argv[1]
    need(git("rev-parse","HEAD").decode().strip()==helper,"exact helper checkout")
    t,parents=identity(helper);need(parents==[CANONICAL],"sole exact test-only canonical helper parent")
    need(identity(CANONICAL)==(CANONICAL_TREE,[MAIN]) and identity(MAIN)[0]==MAIN_TREE,"exact source parent and accepted R96 tree")
    need(not git("status","--porcelain","--untracked-files=all"),"clean helper checkout")
    b=(BASE/"source-pins.json").read_bytes();need(sha(b)==SOURCE_MAP_SHA,"literal bound complete source map")
    pins=strict(b);actual=closure(CANONICAL);prior=closure(MAIN)
    need(closure(helper)==actual and set(pins)==set(actual)and TOP<=set(actual),"complete canonical and helper source closure")
    need(SOURCE_COUNT==len(pins)and SOURCE_BYTES==sum(v["bytes"]for v in pins.values()),"complete bound inventory")
    own={n for n in set(actual)|set(prior)if (n.startswith("crates/tria-wgpu/")or n.startswith("scripts/r97-gpu-flat-shading/"))and actual.get(n)!=prior.get(n)}
    need(own==set(FROZEN)and not(set(FROZEN)&set(prior))and all(pins[n]==v for n,v in FROZEN.items()),"five exact V2 test-only additions; no GPU product edit")
    need(all(actual.get(n)==prior.get(n)and n in prior for n in OLD_TOP),"unchanged historical Cargo/guard source")
    rows,carry=historical_native_rows()
    need(set(rows)<=set(prior)and set(rows)<=set(actual)and all(pins[n]==v and prior[n]==actual[n]==(v["mode"],v["blob"])for n,v in rows.items()),"all416 earlier tested actual native relevant source literal through current main/canonical")
    need(all(pins[n]==v and actual[n]==prior[n]for n,v in FOCUSED_R96.items()),"exact12 previous product/fixture/guard paths")
    need(pins[STUDIO]["sha256"]==STUDIO_SHA,"final combined Studio guard")
    idx={}
    for e in git("ls-files","--stage","-z").split(b"\0"):
        if not e:continue
        spec,name=e.split(b"\t",1);mode,blob,stage=spec.decode().split();n=name.decode()
        if n in actual:
            need(n not in idx and stage=="0","unique tracked stage "+n);idx[n]=(mode,blob)
    need(idx==actual,"full index exact canonical source")
    root=Path.cwd().resolve()
    for n,(mode,blob)in actual.items():
        f=root/n
        need(f.is_file()and not f.is_symlink()and f.resolve()==f and (f.stat().st_mode&0o111!=0)==(mode=="100755"),"regular tracked source mode "+n)
        need(row(n,f.read_bytes(),mode,blob)==pins[n],"complete literal Git and disk "+n)
    print(json.dumps({"schema":"tria-r97-native-gpu-old-source-v1","helper":helper,"helperTree":t,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"main":MAIN,"mainTree":MAIN_TREE,"sourceMap":rec(b),"paths":len(pins),"sourceBytes":SOURCE_BYTES,"frozenFixturePaths":len(FROZEN),"retainedR96FocusedExact":len(FOCUSED_R96),"retainedR96ActualSelectedDependencyClosure":416,"previousSourceCarryReceipt":carry,"previousBroadNormalizedSnapshotUniversalEqualityNotClaimed":True,"combinedStudioGuard":{"path":STUDIO,"sha256":STUDIO_SHA},"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

#!/usr/bin/env python3
"""Exact R98 corrected canonical, actual old, product and root formatter source closure."""
import base64,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path
MAIN="461e4883af1b18bb211d16abf94818899ffabd11"
MAIN_TREE="c61b7de3ba830896114483296b9b1de8b1bd1b1b"
MAIN_PARENTS=["a6b6d623b1d6700176c7f730949b08021e738544","625189850d364b0853a671a27b2bd8ef8a6f7da4"]
CANONICAL="072a357ee3d71b2f980ef3ae8e5e347e72c7f54d"
CANONICAL_TREE="fe6867b98237bd60ed9629ca2531130405c8c418"
OLD_HELPER="b1ad7322931e9406515616c0775e513cdc41e2f2"
OLD_HELPER_TREE="0baeed6780c149bbf3c62c69b78fe0dbd4545259"
OLD_SOURCE_MAP_SHA="97f9fde574e9d233e9b2aa8c5fa4958f2b8676b8215bc514ebd33412eaa9a97b"
OLD_OWNER_SHA="cfec2c509843694a2acdc63e13cda8e7e07426ec168a2941881290cd0da7a5f3"
PREFORMAT="09ec79a7e7a31827deeb7fd10734a077d6dc114d"
PREFORMAT_TREE="889fb9d78fcaca9afcf0f37de17dff8bf5d75aff"
NORMALIZED="5fee9f68b38a902ae0ed2933a1c351d7836522eb"
NORMALIZED_TREE="bb8a84331cca8269332ab41798222d20caa60cdb"
SOURCE_MAP_SHA="a490e39cb45a3003d66f2067c5a7d46f11a3a8576235dc2b7838deae4d493b6d"
SOURCE_COUNT=1136
SOURCE_BYTES=16160216
FORMATTER_ROWS_SHA="afbffdc6729b611842bf047f4321fe6769dc47ca691c256f4c4a261f0f371449"
STUDIO_NORMAL_SHA="ef8349f8c1234ccad46d58ec436ed917bc81f9008434749e335931af7ce17c79"
STUDIO="scripts/r98-studio-glb-readiness/verify.py"
STUDIO_SHA="ef8349f8c1234ccad46d58ec436ed917bc81f9008434749e335931af7ce17c79"
# Exact previously tracked source paths modified only by approved literal
# #[cfg(test)] registration. Bind records from the authoritative canonical,
# never waive a parent source hash. Empty unbound map is not launchable.
TEST_ONLY_SUFFIXES=json.loads("{\"crates/tria-render/src/raster.rs\": {\"additions\": [\"crates/tria-render/src/r98_static_frustum_tests.rs\"], \"after\": {\"blob\": \"0f83749957c0201a3cb2278847c3379b155c5d61\", \"bytes\": 295100, \"mode\": \"100644\", \"sha256\": \"33d7a5be0abe3a40c587ac2959e11319d2deccded5ee807b261b627cbcc00c66\"}, \"before\": {\"blob\": \"0a8c5cdb2015c3e92d1985e8a824fcd4b54cba79\", \"bytes\": 295016, \"mode\": \"100644\", \"sha256\": \"29280979168fe159078f168d598765756f6352b69029b66014f92165d59108b2\"}, \"suffix\": \"\\n#[cfg(test)]\\n#[path = \\\"r98_static_frustum_tests.rs\\\"]\\nmod r98_static_frustum_tests;\\n\"}, \"crates/tria-scene/src/scene.rs\": {\"additions\": [\"crates/tria-scene/src/scene/r98_world_matrix_controls.rs\", \"crates/tria-scene/src/scene/r98_world_matrix_tests.rs\"], \"after\": {\"blob\": \"873650622e1fc04d202195be6a14354e43c7752a\", \"bytes\": 30166, \"mode\": \"100644\", \"sha256\": \"2dfd97a12d2bd6ad6559879bff804215d417e5f678ff8b9f73c49b25ccc67abc\"}, \"before\": {\"blob\": \"551b5fe563fe0d8460f150f007a499410fee54d0\", \"bytes\": 30079, \"mode\": \"100644\", \"sha256\": \"8b72d34f41840b595885a227b0eeb772402ef50186dff1753fe0ee7a64a42519\"}, \"suffix\": \"\\n#[cfg(test)]\\nmod r98_world_matrix_controls;\\n\\n#[cfg(test)]\\nmod r98_world_matrix_tests;\\n\"}, \"crates/tria-wasm/src/graph.rs\": {\"additions\": [\"crates/tria-wasm/src/graph/r98_world_matrix_controls.rs\", \"crates/tria-wasm/src/graph/r98_world_matrix_tests.rs\"], \"after\": {\"blob\": \"45773eb37bba9afbd6d4df23e3e1d9c8a77c4b4c\", \"bytes\": 73573, \"mode\": \"100644\", \"sha256\": \"c9046f2883674394fe13fe958b4bbe090a440be4031438bb39cb14129a177584\"}, \"before\": {\"blob\": \"e5725c4edcac407d11632e2904783ca508576cc6\", \"bytes\": 73486, \"mode\": \"100644\", \"sha256\": \"5fd6e6b6d7313491ff15cdd6e8a9b9294285438d40130831c51997dee7540823\"}, \"suffix\": \"\\n#[cfg(test)]\\nmod r98_world_matrix_controls;\\n\\n#[cfg(test)]\\nmod r98_world_matrix_tests;\\n\"}, \"crates/tria-wasm/src/models.rs\": {\"additions\": [\"crates/tria-wasm/src/models/r98_scene_selection_controls.rs\", \"crates/tria-wasm/src/models/r98_scene_selection_tests.rs\"], \"after\": {\"blob\": \"aa4195e43fb2d39ac399c54e3d010a4a3dc5bcaf\", \"bytes\": 69499, \"mode\": \"100644\", \"sha256\": \"7ca01be6c31ccb2bc03bb633b9d936e8e88a46dd70276a637d1e3a0686d0191b\"}, \"before\": {\"blob\": \"70f4d7740a6e4ffeb809ce5eb3e02e992c190b08\", \"bytes\": 69406, \"mode\": \"100644\", \"sha256\": \"6cd8710c51b6fd27d980652a6dfff3597915c427a2cdba83da6736a349ce7136\"}, \"suffix\": \"\\n#[cfg(test)]\\nmod r98_scene_selection_controls;\\n\\n#[cfg(test)]\\nmod r98_scene_selection_tests;\\n\"}}")
APPROVED_TEST_REGISTRATIONS={
  "crates/tria-render/src/raster.rs": {
    "additions": [
      "crates/tria-render/src/r98_static_frustum_tests.rs"
    ],
    "after": {
      "blob": "0f83749957c0201a3cb2278847c3379b155c5d61",
      "bytes": 295100,
      "mode": "100644",
      "sha256": "33d7a5be0abe3a40c587ac2959e11319d2deccded5ee807b261b627cbcc00c66"
    },
    "before": {
      "blob": "0a8c5cdb2015c3e92d1985e8a824fcd4b54cba79",
      "bytes": 295016,
      "mode": "100644",
      "sha256": "29280979168fe159078f168d598765756f6352b69029b66014f92165d59108b2"
    },
    "suffix": "\n#[cfg(test)]\n#[path = \"r98_static_frustum_tests.rs\"]\nmod r98_static_frustum_tests;\n"
  },
  "crates/tria-scene/src/scene.rs": {
    "additions": [
      "crates/tria-scene/src/scene/r98_world_matrix_controls.rs",
      "crates/tria-scene/src/scene/r98_world_matrix_tests.rs"
    ],
    "after": {
      "blob": "873650622e1fc04d202195be6a14354e43c7752a",
      "bytes": 30166,
      "mode": "100644",
      "sha256": "2dfd97a12d2bd6ad6559879bff804215d417e5f678ff8b9f73c49b25ccc67abc"
    },
    "before": {
      "blob": "551b5fe563fe0d8460f150f007a499410fee54d0",
      "bytes": 30079,
      "mode": "100644",
      "sha256": "8b72d34f41840b595885a227b0eeb772402ef50186dff1753fe0ee7a64a42519"
    },
    "suffix": "\n#[cfg(test)]\nmod r98_world_matrix_controls;\n\n#[cfg(test)]\nmod r98_world_matrix_tests;\n"
  },
  "crates/tria-wasm/src/graph.rs": {
    "additions": [
      "crates/tria-wasm/src/graph/r98_world_matrix_controls.rs",
      "crates/tria-wasm/src/graph/r98_world_matrix_tests.rs"
    ],
    "after": {
      "blob": "45773eb37bba9afbd6d4df23e3e1d9c8a77c4b4c",
      "bytes": 73573,
      "mode": "100644",
      "sha256": "c9046f2883674394fe13fe958b4bbe090a440be4031438bb39cb14129a177584"
    },
    "before": {
      "blob": "e5725c4edcac407d11632e2904783ca508576cc6",
      "bytes": 73486,
      "mode": "100644",
      "sha256": "5fd6e6b6d7313491ff15cdd6e8a9b9294285438d40130831c51997dee7540823"
    },
    "suffix": "\n#[cfg(test)]\nmod r98_world_matrix_controls;\n\n#[cfg(test)]\nmod r98_world_matrix_tests;\n"
  },
  "crates/tria-wasm/src/models.rs": {
    "additions": [
      "crates/tria-wasm/src/models/r98_scene_selection_controls.rs",
      "crates/tria-wasm/src/models/r98_scene_selection_tests.rs"
    ],
    "after": {
      "blob": "aa4195e43fb2d39ac399c54e3d010a4a3dc5bcaf",
      "bytes": 69499,
      "mode": "100644",
      "sha256": "7ca01be6c31ccb2bc03bb633b9d936e8e88a46dd70276a637d1e3a0686d0191b"
    },
    "before": {
      "blob": "70f4d7740a6e4ffeb809ce5eb3e02e992c190b08",
      "bytes": 69406,
      "mode": "100644",
      "sha256": "6cd8710c51b6fd27d980652a6dfff3597915c427a2cdba83da6736a349ce7136"
    },
    "suffix": "\n#[cfg(test)]\nmod r98_scene_selection_controls;\n\n#[cfg(test)]\nmod r98_scene_selection_tests;\n"
  }
}
FROZEN={
  "crates/tria-wgpu/tests/r98_gpu_world_clip_api.rs": {
    "mode": "100644",
    "blob": "381398780b9573ac0d2cad314b504e204cc9dc2b",
    "bytes": 660,
    "sha256": "0dd5e185b72d9610e16b6f783b4df68e3b77f47fa48d6000a436e21ea1046eda"
  },
  "crates/tria-wgpu/tests/r98_gpu_world_clip_desired.rs": {
    "mode": "100644",
    "blob": "5ffc7d9144c743d3f5648f62ae04785921d34c7f",
    "bytes": 2344,
    "sha256": "2df223fa966b53b26f471fcc8b180374ca856753140072f89c53f45191f29df5"
  },
  "crates/tria-wgpu/tests/r98_gpu_world_clip_legacy.rs": {
    "mode": "100644",
    "blob": "db9bbfd706b48088a4ab3afbd38c41095e6c13bb",
    "bytes": 286,
    "sha256": "e8ed75c33258e19723ab8cb466624ae0961f414bf406a63cc4d2f62c3d8f6ff4"
  },
  "crates/tria-wgpu/tests/r98_gpu_world_clip_support/mod.rs": {
    "mode": "100644",
    "blob": "8f7a5189d11865294cd00d30e6251ed4689bfea8",
    "bytes": 46313,
    "sha256": "a677022e0410f6ec96f4179553253d2c62c05f83b8baff08a0382ebd322bf434"
  },
  "scripts/r98-gpu-world-clip/verify.py": {
    "mode": "100644",
    "blob": "ab190dba78964abf977297ea9a1c8179ab757ced",
    "bytes": 26939,
    "sha256": "6ade42abf533b222e121178bc8663697083dadbbc656c5d7fa5cceefd1f27d6e"
  }
}
TOP={".gitattributes","AGENTS.md","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml",
    "scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py",
    "scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py",
    "scripts/r93-gpu-ibl-occlusion/verify.py","scripts/r94-gpu-sheen-maps/verify.py",
    "scripts/r95-gpu-anisotropy-maps/verify.py","scripts/r96-gpu-view-depth-fog/verify.py",
    "scripts/r97-gpu-flat-shading/verify.py","scripts/r97-studio-history-preview/verify-history-preview.py",
    "scripts/r98-gpu-world-clip/verify.py",STUDIO}
PRIOR_SOURCE_MAP={"bytes":263452,"sha256":"6e7796ef2774deeba1c997bdae89ebcf3cbbd8e810478cb3edc3f66cc65f6c15"}
PRIOR_GZIP={"bytes":88947,"sha256":"c6c29f3ba04974b5a9581f4e16d4ffbebb2535689c5a1909d3ac1e5a1fe55a44"}
PRIOR_TRANSPORT={"bytes":118596,"sha256":"b8769ef9c6092a2c9ab7300f6c6871225eafb413d751858ffabf2946a0c18a1f"}
PRIOR_CARRY={"bytes":37978,"sha256":"290cf33024d6d5facbe2f713f9e9e2405b09cec49bc969a8f7e5ea8eee6b0253"}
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
def prior_rows(read):
    enc=read("r97-normalized-source.gzip64")
    need(rec(enc)==PRIOR_TRANSPORT,"literal previously tested normalized source transport")
    z=base64.b64decode(enc,validate=True);raw=gzip.decompress(z)
    need(rec(z)==PRIOR_GZIP and rec(raw)==PRIOR_SOURCE_MAP,"exact previous actual source map")
    rows=strict(raw);need(len(rows)==1109 and sum(v["bytes"]for v in rows.values())==15702146,"previous exact broad source inventory")
    old=read("r97-final-ordinary-gpu-carry.json");need(rec(old)==PRIOR_CARRY,"exact previous accepted ordinary source carry")
    c=strict(old)
    need(c["all1109Exact"]is True and c["normalized"]=="f447f072e4205781967159376e2f8c1a2da1924d" and c["rootRequestedTree"]==MAIN_TREE and c["actualGpuSourceMap"]==PRIOR_SOURCE_MAP and c["sourceBytes"]==15702146,"actual normalized to accepted ordinary literal closure")
    need(c["actualGpuArchiveHistoricalDigestChainOnly"]["raw407"] is c["actualGpuArchiveHistoricalDigestChainOnly"]["typed109"] is c["actualGpuArchiveHistoricalDigestChainOnly"]["old332"] is True and c["actualGpuArchiveHistoricalDigestChainOnly"]["independentReceipt"]=={"bytes":256439,"sha256":"9006c60e32ee926299c37149bc23df7a0de15af5ec7a4883a0873f688f1353d8"},"prior scoped actual joined independently, no new historical artifact reread")
    return rows
PRODUCT=json.loads("{\"crates/tria-wgpu/README.md\":{\"status\":\"M\",\"before\":{\"mode\":\"100644\",\"bytes\":18240,\"sha256\":\"45e3071da66b54e9cffa293c6adb8094effdb6771aff87f070de757cb03143ea\",\"blob\":\"c3bd07d073abb236975f192b386f531e099bae40\"},\"after\":{\"mode\":\"100644\",\"bytes\":20629,\"sha256\":\"fa96a165c86ff6003e6f910cb213fa21c07f8d15528faecf407a55197eee8b71\",\"blob\":\"f57195c5ccec8df75c478f144f0439285eb9f948\"}},\"crates/tria-wgpu/shaders/world_clip.wgsl\":{\"status\":\"A\",\"before\":null,\"after\":{\"mode\":\"100644\",\"bytes\":819,\"sha256\":\"9a874fccc88cb7e4f372bcf1bba9481aca5406901da42f7690b95c772e12697f\",\"blob\":\"80c6048f05150e9049e699d3ae70d600fce3c404\"}},\"crates/tria-wgpu/src/baked_lightmap.rs\":{\"status\":\"M\",\"before\":{\"mode\":\"100644\",\"bytes\":36159,\"sha256\":\"fc86dc06986396cb875bb80c83cec8ccd8b06f9cfc8df13b4be335431997f6fb\",\"blob\":\"87a232a2a23a8dbfaa0ac1bb5b784251afba7e26\"},\"after\":{\"mode\":\"100644\",\"bytes\":39720,\"sha256\":\"762fe8ebd2f90abf74dd5c11d680e6e4686b5875e6aa04d8300df71d42ed1532\",\"blob\":\"62aaaded4529680f7d0b01cddb63663744a44b47\"}},\"crates/tria-wgpu/src/gpu.rs\":{\"status\":\"M\",\"before\":{\"mode\":\"100644\",\"bytes\":333070,\"sha256\":\"4cd1985ba856031f35a5eff85fd5f67a89a29f8fa8030084e5f9e9e892de1f8e\",\"blob\":\"9750db601994fc40c4e422a397dd72c9f18c0685\"},\"after\":{\"mode\":\"100644\",\"bytes\":343993,\"sha256\":\"fa9e9fca130aa85481b9b1e954aeb637ef56ee87867661249c16c67ab3e6ae8f\",\"blob\":\"24cf7cb7d418b6f77fd8adc277ba08b14fed8e30\"}},\"crates/tria-wgpu/src/lib.rs\":{\"status\":\"M\",\"before\":{\"mode\":\"100644\",\"bytes\":3694,\"sha256\":\"b5c521ad20e77639332e80e64983745a4e459a73cb06c064a3889e584f71f9bd\",\"blob\":\"2f09216102baefbd2550de21f50a0f5f17667c38\"},\"after\":{\"mode\":\"100644\",\"bytes\":3880,\"sha256\":\"38d7e48a9f0d4235bcb801f46e761bbe87ab13f3d83446355ae62434704a05ea\",\"blob\":\"ff11e39151dcf608e53906b99dea4ead4b9cc385\"}},\"crates/tria-wgpu/src/opacity_map.rs\":{\"status\":\"M\",\"before\":{\"mode\":\"100644\",\"bytes\":29225,\"sha256\":\"d3c545ec12e4e1a594d7cded560db01fc869359f0e474a73c795f97458562586\",\"blob\":\"939507a1c8d8fa07f2262483d453e0314ed3fa36\"},\"after\":{\"mode\":\"100644\",\"bytes\":31801,\"sha256\":\"891be9ac79cccd90e3364cb40869d1755443d0d63c88dd6b4b0235efad2f8619\",\"blob\":\"594652e90c7b89c2b3fa77f1368abbda9ccad801\"}},\"crates/tria-wgpu/src/world_clip.rs\":{\"status\":\"A\",\"before\":null,\"after\":{\"mode\":\"100644\",\"bytes\":27385,\"sha256\":\"14201802db516917e7ab9d73bd69f1d519ee49cc8cc002c602c7ea31b60f75b8\",\"blob\":\"5e8c13e8bfe3d4259d26e3d5f98c4f3c3fca1450\"}}}")
NORMAL_PRODUCT={
  "crates/tria-wgpu/README.md": {
    "blob": "f57195c5ccec8df75c478f144f0439285eb9f948",
    "bytes": 20629,
    "mode": "100644",
    "sha256": "fa96a165c86ff6003e6f910cb213fa21c07f8d15528faecf407a55197eee8b71"
  },
  "crates/tria-wgpu/shaders/world_clip.wgsl": {
    "blob": "80c6048f05150e9049e699d3ae70d600fce3c404",
    "bytes": 819,
    "mode": "100644",
    "sha256": "9a874fccc88cb7e4f372bcf1bba9481aca5406901da42f7690b95c772e12697f"
  },
  "crates/tria-wgpu/src/baked_lightmap.rs": {
    "blob": "62aaaded4529680f7d0b01cddb63663744a44b47",
    "bytes": 39720,
    "mode": "100644",
    "sha256": "762fe8ebd2f90abf74dd5c11d680e6e4686b5875e6aa04d8300df71d42ed1532"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "blob": "438f54868cb396824204d6708aa7b3422e6ab3be",
    "bytes": 344039,
    "mode": "100644",
    "sha256": "54dcb612c855675ef077426be36e06f2ddb3f7e4fb5833fc6f20c02df5f3fe9a"
  },
  "crates/tria-wgpu/src/lib.rs": {
    "blob": "c57ebeb2f24e1c116efa15c8bb95a01390b1d455",
    "bytes": 3880,
    "mode": "100644",
    "sha256": "17cae5c4c37c9958d7ac9309291e0fce17a4a0278ee72954b428dbfbf0bc7d7d"
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "blob": "594652e90c7b89c2b3fa77f1368abbda9ccad801",
    "bytes": 31801,
    "mode": "100644",
    "sha256": "891be9ac79cccd90e3364cb40869d1755443d0d63c88dd6b4b0235efad2f8619"
  },
  "crates/tria-wgpu/src/world_clip.rs": {
    "blob": "b10ee4acd3be6e76f48094cf508f2b42774d4e99",
    "bytes": 28747,
    "mode": "100644",
    "sha256": "cb0d6e4055d67a13682dd0c8cd619865c8bcce550b994e6389acf08e28a9c0ca"
  }
}
NORMAL_FROZEN={
  "crates/tria-wgpu/tests/r98_gpu_world_clip_api.rs": {
    "blob": "2757559d7ba5bae6ea55a521baebb1da239f2e6f",
    "bytes": 768,
    "mode": "100644",
    "sha256": "37c56e112e04918c6b5beaa72fb1f09d89cb1e5286194054dc7ebdbb40d0cfbd"
  },
  "crates/tria-wgpu/tests/r98_gpu_world_clip_desired.rs": {
    "blob": "181b06f1a54fd9d4db61893567e20d8336a6d997",
    "bytes": 2780,
    "mode": "100644",
    "sha256": "6b4c758d572c521b12270b5b5e966669801c80617a2eebf202e271abb5801d8b"
  },
  "crates/tria-wgpu/tests/r98_gpu_world_clip_legacy.rs": {
    "blob": "db9bbfd706b48088a4ab3afbd38c41095e6c13bb",
    "bytes": 286,
    "mode": "100644",
    "sha256": "e8ed75c33258e19723ab8cb466624ae0961f414bf406a63cc4d2f62c3d8f6ff4"
  },
  "crates/tria-wgpu/tests/r98_gpu_world_clip_support/mod.rs": {
    "blob": "c34ed9dc741a67c6872af5732277a96a1b2fe6f7",
    "bytes": 57750,
    "mode": "100644",
    "sha256": "30e6ad1303137c39a9a967f166e2c374af2b1ebfc4f2b27b93c6dc41759c5152"
  },
  "scripts/r98-gpu-world-clip/verify.py": {
    "blob": "ab190dba78964abf977297ea9a1c8179ab757ced",
    "bytes": 26939,
    "mode": "100644",
    "sha256": "6ade42abf533b222e121178bc8663697083dadbbc656c5d7fa5cceefd1f27d6e"
  }
}
def git_row(commit,n,tree):
    if n not in tree:return None
    mode,blob=tree[n]
    return row(n,git("show",commit+":"+n),mode,blob)
def own_delta(a,b):
    return {n for n in set(a)|set(b)if (n.startswith("crates/tria-wgpu/")or n.startswith("scripts/r98-gpu-world-clip/"))and a.get(n)!=b.get(n)}
def formatter_relation(n,pre,norm,rows):
    if pre==norm and n not in rows:return
    need(n in rows,"exact root formatter row "+n)
    f=rows[n]
    need(f["before"]==pre["sha256"]and f["after"]==norm["sha256"]and f["before_bytes"]==pre["bytes"]and f["after_bytes"]==norm["bytes"]and f["before_blob"]==pre["blob"]and f["after_blob"]==norm["blob"]and f["changed"]==(pre!=norm)and pre["mode"]==norm["mode"],"literal actual formatter binding "+n)
def main():
    need(len(sys.argv)==2,"usage verify-source.py exact-helper-head")
    helper=sys.argv[1]
    need("UNBOUND_" not in PREFORMAT+PREFORMAT_TREE+NORMALIZED+NORMALIZED_TREE+SOURCE_MAP_SHA+FORMATTER_ROWS_SHA+STUDIO_NORMAL_SHA and SOURCE_COUNT>0 and SOURCE_BYTES>0,"all exact normalized/root bindings required")
    need(git("rev-parse","HEAD").decode().strip()==helper,"exact helper checkout")
    t,parents=identity(helper)
    need(parents==[NORMALIZED]and identity(NORMALIZED)==(NORMALIZED_TREE,[PREFORMAT])and identity(PREFORMAT)==(PREFORMAT_TREE,[CANONICAL])and identity(CANONICAL)==(CANONICAL_TREE,[MAIN])and identity(MAIN)==(MAIN_TREE,MAIN_PARENTS)and identity(OLD_HELPER)==(OLD_HELPER_TREE,[CANONICAL]),"exact accepted→canonical→preformat→normalized→helper and separate original old provider")
    need(not git("status","--porcelain","--untracked-files=all"),"clean exact helper")
    base=closure(MAIN);old=closure(CANONICAL);prior=closure(OLD_HELPER);pre=closure(PREFORMAT);norm=closure(NORMALIZED)
    need(prior==old and closure(helper)==norm,"complete exact original and corrected helper source closures")
    oldpin=git("show",OLD_HELPER+":scripts/r98-gpu-world-clip-old/source-pins.json");oldpins=strict(oldpin)
    need(rec(oldpin)=={"bytes":269306,"sha256":OLD_SOURCE_MAP_SHA}and len(oldpins)==1133 and sum(v["bytes"]for v in oldpins.values())==16050689 and set(oldpins)==set(old),"original actual complete old source map")
    need(sha(git("show",OLD_HELPER+":scripts/r98-gpu-world-clip-old/owner.sha256"))==OLD_OWNER_SHA,"literal original old owner")
    need(all(git_row(CANONICAL,n,old)==v for n,v in oldpins.items()),"all1133 original actual old Git source rows")
    need(own_delta(base,old)==set(FROZEN)and not(set(FROZEN)&set(base))and all(oldpins[n]==v for n,v in FROZEN.items())and oldpins[STUDIO]["sha256"]==STUDIO_SHA,"five exact old frozen fixtures and original combined Studio guard")
    rows=prior_rows(lambda n:(BASE/n).read_bytes())
    need(set(rows)==set(base)and all(base[n]==(v["mode"],v["blob"])for n,v in rows.items()),"all1109 previous actual source blobs literal accepted main")
    changed={n for n,v in rows.items()if oldpins.get(n)!=v}
    need(TEST_ONLY_SUFFIXES==APPROVED_TEST_REGISTRATIONS and changed==set(TEST_ONLY_SUFFIXES),"exact original four test-only registration differences")
    for n in changed:
        reg=TEST_ONLY_SUFFIXES[n];a=git("cat-file","blob",rows[n]["blob"]);b=git("cat-file","blob",oldpins[n]["blob"])
        need(row(n,a,*base[n])==reg["before"]==rows[n]and row(n,b,*old[n])==reg["after"]==oldpins[n]and b==a+reg["suffix"].encode()and all(x in old and x not in base for x in reg["additions"]),"literal prior registration and seven additions")
    need(own_delta(old,pre)==set(PRODUCT)and len(PRODUCT)==7 and sum(v["status"]=="A"for v in PRODUCT.values())==2,"exact seven native product paths before formatting")
    need(set(NORMAL_PRODUCT)==set(PRODUCT)and set(NORMAL_FROZEN)==set(FROZEN),"complete normalized product and frozen maps")
    b=(BASE/"source-pins.json").read_bytes();pins=strict(b)
    need(sha(b)==SOURCE_MAP_SHA and set(pins)==set(norm) and TOP<=set(norm) and len(pins)==SOURCE_COUNT and sum(v["bytes"]for v in pins.values())==SOURCE_BYTES,"complete normalized current source map")
    formatter=(Path("scripts/r98-corrected-root")/"formatter-rows.json").read_bytes()
    need(sha(formatter)==FORMATTER_ROWS_SHA,"exact actual root formatter rows")
    fr=strict(formatter);need(isinstance(fr,list),"root formatter rows list");fm={}
    for f in fr:
        n=f["path"];need(n not in fm,"unique formatter row");fm[n]=f
    delta=own_delta(pre,norm)
    need(delta<=set(PRODUCT)|set(FROZEN)and delta=={n for n in set(PRODUCT)|set(FROZEN)if pre.get(n)!=norm.get(n)},"only own allowed actual formatter changes")
    for n,v in PRODUCT.items():
        need(git_row(CANONICAL,n,old)==v["before"] and git_row(PREFORMAT,n,pre)==v["after"]and pins[n]==NORMAL_PRODUCT[n]==git_row(NORMALIZED,n,norm),"literal three-stage product "+n)
        formatter_relation(n,v["after"],pins[n],fm)
    for n,v in FROZEN.items():
        need(git_row(PREFORMAT,n,pre)==v and pins[n]==NORMAL_FROZEN[n]==git_row(NORMALIZED,n,norm),"literal frozen before and actual normalized "+n)
        formatter_relation(n,v,pins[n],fm)
    untouched={n for n in old if n.startswith("crates/tria-wgpu/")or n.startswith("scripts/r9")and "-gpu-" in n}-set(PRODUCT)-set(FROZEN)
    need(all(old.get(n)==pre.get(n)==norm.get(n)and pins[n]==oldpins[n]for n in untouched),"unchanged all other native GPU sources, R97 full retained fixture and private shader, earlier guards")
    need(pins[STUDIO]["sha256"]==STUDIO_NORMAL_SHA,"root-bound normalized combined Studio guard")
    idx={}
    for e in git("ls-files","--stage","-z").split(b"\0"):
        if not e:continue
        spec,name=e.split(b"\t",1);mode,bo,stage=spec.decode().split();n=name.decode()
        if n in norm:
            need(n not in idx and stage=="0","unique tracked stage "+n);idx[n]=(mode,bo)
    need(idx==norm,"full index literal normalized")
    root=Path.cwd().resolve()
    for n,(mode,bo)in norm.items():
        f=root/n;need(f.is_file()and not f.is_symlink()and f.resolve()==f and (f.stat().st_mode&0o111!=0)==(mode=="100755"),"regular tracked source "+n)
        need(row(n,f.read_bytes(),mode,bo)==pins[n],"complete normalized Git/disk literal "+n)
    print(json.dumps({"schema":"tria-r98-native-gpu-world-clip-corrected-source-v1","helper":helper,"helperTree":t,"main":MAIN,"mainTree":MAIN_TREE,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"oldHelper":OLD_HELPER,"oldHelperTree":OLD_HELPER_TREE,"oldSourceMap":rec(oldpin),"preformat":PREFORMAT,"preformatTree":PREFORMAT_TREE,"normalized":NORMALIZED,"normalizedTree":NORMALIZED_TREE,"sourceMap":rec(b),"paths":len(pins),"sourceBytes":SOURCE_BYTES,"frozenFixturePaths":5,"productPaths":7,"formatterRows":rec(formatter),"oldActual1133SourceRowsBeforeProduct":True,"previousR97All1109SourceRowsLiteralInMain":True,"retainedUntouchedGpuPaths":len(untouched),"previousBroadDependencyUniversalEqualityAfterProductNotClaimed":True,"combinedStudioGuard":{"path":STUDIO,"sha256":STUDIO_NORMAL_SHA},"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

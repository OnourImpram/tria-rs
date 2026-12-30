#!/usr/bin/env python3
"""R98 old exact root-admitted R97 and full canonical source closure; no product edit."""
import base64,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path
MAIN="461e4883af1b18bb211d16abf94818899ffabd11"
MAIN_TREE="c61b7de3ba830896114483296b9b1de8b1bd1b1b"
MAIN_PARENTS=["a6b6d623b1d6700176c7f730949b08021e738544","625189850d364b0853a671a27b2bd8ef8a6f7da4"]
CANONICAL="072a357ee3d71b2f980ef3ae8e5e347e72c7f54d"
CANONICAL_TREE="fe6867b98237bd60ed9629ca2531130405c8c418"
SOURCE_MAP_SHA="97f9fde574e9d233e9b2aa8c5fa4958f2b8676b8215bc514ebd33412eaa9a97b"
SOURCE_COUNT=1133
SOURCE_BYTES=16050689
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
def main():
    need(len(sys.argv)==2,"usage verify-source.py exact-helper-head")
    helper=sys.argv[1]
    need("UNBOUND_" not in CANONICAL+CANONICAL_TREE+SOURCE_MAP_SHA+STUDIO+STUDIO_SHA and SOURCE_COUNT>0 and SOURCE_BYTES>0,"all final canonical/source/root bindings required")
    need(git("rev-parse","HEAD").decode().strip()==helper,"exact helper checkout")
    t,parents=identity(helper);need(parents==[CANONICAL],"sole exact test-only canonical helper parent")
    need(identity(CANONICAL)==(CANONICAL_TREE,[MAIN]) and identity(MAIN)==(MAIN_TREE,MAIN_PARENTS),"exact canonical and admitted signed main source")
    need(not git("status","--porcelain","--untracked-files=all"),"clean helper checkout")
    b=(BASE/"source-pins.json").read_bytes();need(sha(b)==SOURCE_MAP_SHA,"literal bound complete source map")
    pins=strict(b);actual=closure(CANONICAL);prior=closure(MAIN)
    need(closure(helper)==actual and set(pins)==set(actual)and TOP<=set(actual),"complete canonical and helper source closure")
    need(SOURCE_COUNT==len(pins)and SOURCE_BYTES==sum(v["bytes"]for v in pins.values()),"complete bound inventory")
    own={n for n in set(actual)|set(prior)if (n.startswith("crates/tria-wgpu/")or n.startswith("scripts/r98-gpu-world-clip/"))and actual.get(n)!=prior.get(n)}
    need(own==set(FROZEN) and not(set(FROZEN)&set(prior))and all(pins[n]==v for n,v in FROZEN.items()),"five exact test-only additions; no GPU product edit")
    rows=prior_rows(lambda n:(BASE/n).read_bytes())
    need(set(rows)==set(prior) and all(prior[n]==(v["mode"],v["blob"])for n,v in rows.items()),"all1109 previously actual source blobs literal in accepted main")
    changed={n for n,v in rows.items()if pins.get(n)!=v}
    need(TEST_ONLY_SUFFIXES==APPROVED_TEST_REGISTRATIONS and changed==set(APPROVED_TEST_REGISTRATIONS) and not any(n.startswith("crates/tria-wgpu/")or n in TOP for n in changed),"only four independently approved cfg(test) registrations differ from previous actual broad source")
    for n in changed:
        c=TEST_ONLY_SUFFIXES[n];old=git("cat-file","blob",rows[n]["blob"]);new=git("cat-file","blob",pins[n]["blob"]);suffix=c["suffix"].encode()
        need(row(n,old,*prior[n])==c["before"]==rows[n] and row(n,new,*actual[n])==c["after"]==pins[n] and new==old+suffix,"literal original prefix and exact certified test-only suffix")
        need(c==APPROVED_TEST_REGISTRATIONS[n] and all(a in actual and a not in prior for a in c["additions"]),"literal exact independently approved registration body and all seven new module paths")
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
    print(json.dumps({"schema":"tria-r98-native-gpu-old-source-v1","helper":helper,"helperTree":t,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"main":MAIN,"mainTree":MAIN_TREE,"sourceMap":rec(b),"paths":len(pins),"sourceBytes":SOURCE_BYTES,"frozenFixturePaths":len(FROZEN),"previousR97All1109SourceRowsLiteralInMain":True,"previousSourceRowsLiteralExceptExactTestRegistrations":1109-len(changed),"testOnlyRegistrationPaths":sorted(changed),"previousActualMap":PRIOR_SOURCE_MAP,"previousOrdinarySourceCarry":PRIOR_CARRY,"noBroaderHistoricalRuntimeClaim":True,"combinedStudioGuard":{"path":STUDIO,"sha256":STUDIO_SHA},"allLiteral":True,"trackedClean":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

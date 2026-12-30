#!/usr/bin/env python3
"""Exact source-only R99 old native proof and adjacent R98 carry binding."""
import base64,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OWNER=Path(__file__).resolve().parent
MAIN="e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6"
MAIN_TREE="acf18318eb029c753c62fce635bb7348dee7d4f6"
MAIN_PARENTS=["461e4883af1b18bb211d16abf94818899ffabd11","098b16a45be88902898a82ba35cb9a5962af7d13"]
CANONICAL="5134efd9b883f93dea8a60bb6629c37dfccf39ee"
CANONICAL_TREE="3c7f7c348218fc70bccb0d522f438f1f5fbedce0"
SOURCE_MAP_SHA="9962c2f05bfb90abfd4b3138045b733359b924162ffce89529aaf6b6bd568cc3"
SOURCE_COUNT=1157
SOURCE_BYTES=16391908
STUDIO="scripts/r99-studio-textured-gltf-trio/verify.py"
STUDIO_SHA="407741a4ea812125be09539cea3692609c7807f81fd3536588a2c40851e07c7a"
TEST_ONLY_SUFFIXES=json.loads("{\"crates/tria-geometry/src/bvh/closest_surface.rs\": {\"additions\": [\"crates/tria-geometry/src/bvh/r99_closest_surface_pruning_tests.rs\"], \"after\": {\"blob\": \"c8793da1dde115aed87d2755033e65dd273a70ae\", \"bytes\": 21694, \"mode\": \"100644\", \"sha256\": \"f313b7aa2af97cf96103b8cc8fee97b74e17515ed45e36c463835cfa9a186fd9\"}, \"before\": {\"blob\": \"d196a3f3472f7925c8698e43cf1eb33b51238cb2\", \"bytes\": 21376, \"mode\": \"100644\", \"sha256\": \"39ec4f32f3481db9b53741957956bacaaea3ae5f63eb9abedbb727c0d3813cbe\"}, \"kind\": \"exact-cfg-test-bvh-projection-counter-and-registration\", \"suffix\": \"\\n#[cfg(test)]\\n#[path = \\\"r99_closest_surface_pruning_tests.rs\\\"]\\nmod r99_closest_surface_pruning_tests;\\n\"}, \"crates/tria-render/src/raster.rs\": {\"additions\": [\"crates/tria-render/src/r99_local_light_list_tests.rs\"], \"after\": {\"blob\": \"a441ead9fb1ea179fe7729a751fb1f6f978a7c15\", \"bytes\": 299006, \"mode\": \"100644\", \"sha256\": \"68cc847bb6bb8d60827aa3349df7aa6bf25513b8ea903c607f67602a7dd6ebb8\"}, \"before\": {\"blob\": \"df34954c11ea2452ef5603aa1b08acd4e8d9d23d\", \"bytes\": 298568, \"mode\": \"100644\", \"sha256\": \"6547163c78faed297e5875cdb6d35bdce2b7b3a1114257830593899875984d79\"}, \"kind\": \"exact-three-cfg-test-local-light-observers-and-registration\", \"suffix\": \"\\n#[cfg(test)]\\n#[path = \\\"r99_local_light_list_tests.rs\\\"]\\nmod r99_local_light_list_tests;\\n\"}, \"crates/tria-scene/src/scene.rs\": {\"additions\": [\"crates/tria-scene/src/scene/r99_hierarchy_controls.rs\", \"crates/tria-scene/src/scene/r99_hierarchy_tests.rs\"], \"after\": {\"blob\": \"a2cc66223ac70bc36fe0672a6f8d64ce31c3437d\", \"bytes\": 39007, \"mode\": \"100644\", \"sha256\": \"84418b7b4c436a7a59205211aecc0112242b5e8d2f7c31ff1a1a4d79a59bc1f5\"}, \"before\": {\"blob\": \"d5693187f5246a3b747deb2b126e67635d6c276b\", \"bytes\": 38926, \"mode\": \"100644\", \"sha256\": \"c9bdbb4b48328180be58f805d9f079a351b87d5826b4ae03f5db589aa35c1a7c\"}, \"suffix\": \"\\n#[cfg(test)]\\nmod r99_hierarchy_controls;\\n\\n#[cfg(test)]\\nmod r99_hierarchy_tests;\\n\"}, \"crates/tria-wasm/src/graph.rs\": {\"additions\": [\"crates/tria-wasm/src/graph/r99_hierarchy_controls.rs\", \"crates/tria-wasm/src/graph/r99_hierarchy_tests.rs\"], \"after\": {\"blob\": \"3e0f667aa4561e7f2159ad7dd45953909f4495e7\", \"bytes\": 75052, \"mode\": \"100644\", \"sha256\": \"8ed04f59126eac6dba0f7d51626e48dd4591f0576cc657d899d5121f942369ff\"}, \"before\": {\"blob\": \"6eb7d59f5f0bf35d641af9a534ddd1900b982c18\", \"bytes\": 74971, \"mode\": \"100644\", \"sha256\": \"0490a11a551bbc7e922c1d11334737cacc89e6e8f13e868cea50c2aabd3d2cd3\"}, \"suffix\": \"\\n#[cfg(test)]\\nmod r99_hierarchy_controls;\\n\\n#[cfg(test)]\\nmod r99_hierarchy_tests;\\n\"}, \"crates/tria-wasm/src/lib.rs\": {\"additions\": [\"crates/tria-wasm/src/r99_static_branch_glb_controls.rs\", \"crates/tria-wasm/src/r99_static_branch_glb_tests.rs\"], \"after\": {\"blob\": \"f97801cbac330c530e18417d4e42c9d3c5b516f0\", \"bytes\": 47068, \"mode\": \"100644\", \"sha256\": \"97e91f384fe66c136b9676268704dbf87a68594ee94560989bece63af264ebef\"}, \"before\": {\"blob\": \"3f0fd5a60b4cdb7a8f5db2d30134acabeec73c09\", \"bytes\": 46971, \"mode\": \"100644\", \"sha256\": \"196ac7ec8f30d4734665d13e27fcf74c1d04b368963318369e315eb30ec5b6ae\"}, \"suffix\": \"\\n#[cfg(test)]\\nmod r99_static_branch_glb_controls;\\n\\n#[cfg(test)]\\nmod r99_static_branch_glb_tests;\\n\"}}")
GUARD="scripts/r99-gpu-vertex-displacement/verify.py"
PREVIOUS_TOP={".gitattributes","AGENTS.md","Cargo.lock","Cargo.toml","rust-toolchain.toml","rustfmt.toml",
    "scripts/r89-gpu-clearcoat-factors/verify.py","scripts/r90-gpu-specular-maps/verify.py",
    "scripts/r91-gpu-screen-absorption/verify.py","scripts/r92-gpu-diffuse-roughness/verify.py",
    "scripts/r93-gpu-ibl-occlusion/verify.py","scripts/r94-gpu-sheen-maps/verify.py",
    "scripts/r95-gpu-anisotropy-maps/verify.py","scripts/r96-gpu-view-depth-fog/verify.py",
    "scripts/r97-gpu-flat-shading/verify.py","scripts/r97-studio-history-preview/verify-history-preview.py",
    "scripts/r98-gpu-world-clip/verify.py","scripts/r98-studio-glb-readiness/verify.py"}
FROZEN=json.loads("{\"crates/tria-wgpu/tests/r99_gpu_vertex_displacement_api.rs\":{\"blob\":\"f5d4889e8fbe76f23e10750f4ad694c9da245f02\",\"bytes\":836,\"mode\":\"100644\",\"sha256\":\"db49fba11442a5122c3887c86b860f2e9c2d9cc2efb5a3c7c99d4e2d77188fb3\"},\"crates/tria-wgpu/tests/r99_gpu_vertex_displacement_desired.rs\":{\"blob\":\"95f96aa30032a5d25952010dbade344518100168\",\"bytes\":2521,\"mode\":\"100644\",\"sha256\":\"20d65b9a0a25274e54a6f76473c585176ae0ccd7b4f793edb44812ab61f844a5\"},\"crates/tria-wgpu/tests/r99_gpu_vertex_displacement_legacy.rs\":{\"blob\":\"d83181649b1447308d9c5f3a80da1672782103db\",\"bytes\":318,\"mode\":\"100644\",\"sha256\":\"9c4c4e8a02f4e9e6f78fb8cfe56e2c76cf5a3ae1cc7c3f1eb01f9727a1dd176d\"},\"crates/tria-wgpu/tests/r99_gpu_vertex_displacement_support/mod.rs\":{\"blob\":\"cbbc120cc7928bef97f4bf6e35337319dea5c6a1\",\"bytes\":57945,\"mode\":\"100644\",\"sha256\":\"d083c113d464d846a04d57f46222ba569ead13058ff6b1d0f118b609742e5a57\"},\"scripts/r99-gpu-vertex-displacement/verify.py\":{\"blob\":\"5e47758b151c0f0858def716ee6f85be5bc3b8f5\",\"bytes\":31574,\"mode\":\"100644\",\"sha256\":\"5577391ff9012deb0cd29f665a6e9b3aa6018e960f397f11eb8681ece25203a7\"}}")
PRIOR_FIXTURE_DELTAS=json.loads("{\"crates/tria-wgpu/tests/r98_gpu_world_clip_support/mod.rs\":{\"old\":{\"bytes\":57750,\"sha256\":\"30e6ad1303137c39a9a967f166e2c374af2b1ebfc4f2b27b93c6dc41759c5152\",\"blob\":\"c34ed9dc741a67c6872af5732277a96a1b2fe6f7\",\"mode\":\"100644\"},\"new\":{\"bytes\":57868,\"sha256\":\"7114ef25f7ffcda4fc470d0f7d68b6092ee35e2128c4d2e5e60e177963e64cfc\",\"blob\":\"02fcfc22062813190c1f81ce3c7918258215c58b\",\"mode\":\"100644\"}},\"crates/tria-wasm/src/models/r98_scene_selection_tests.rs\":{\"old\":{\"bytes\":6515,\"sha256\":\"384c8f44006924a0f8f27aa98cffae9b5d325849492d5d3175f8d6e3581bd3d5\",\"blob\":\"97a30930b876ceb2c6b9f8516f7276a9f5f1dc90\",\"mode\":\"100644\"},\"new\":{\"bytes\":6545,\"sha256\":\"df1907412637d0ed2845395e9218260dc419c26f6dc3bdc660ff356795ab1110\",\"blob\":\"80ac4541468c3774b72d1e788e727d53831de804\",\"mode\":\"100644\"}}}")
CPU_RASTER="crates/tria-render/src/raster.rs"
CPU_TEST_MODULE="crates/tria-render/src/r99_local_light_list_tests.rs"
CPU_RASTER_TEST_ONLY={"before":{"mode":"100644","blob":"df34954c11ea2452ef5603aa1b08acd4e8d9d23d","bytes":298568,"sha256":"6547163c78faed297e5875cdb6d35bdce2b7b3a1114257830593899875984d79"},"after":{"mode":"100644","blob":"a441ead9fb1ea179fe7729a751fb1f6f978a7c15","bytes":299006,"sha256":"68cc847bb6bb8d60827aa3349df7aa6bf25513b8ea903c607f67602a7dd6ebb8"},"kind":"exact-three-cfg-test-local-light-observers-and-registration","suffix":"\n#[cfg(test)]\n#[path = \"r99_local_light_list_tests.rs\"]\nmod r99_local_light_list_tests;\n","additions":[CPU_TEST_MODULE]}
CPU_TEST_MODULE_PIN={"mode":"100644","blob":"83c60c9da16f71f595b8471642d04ca44bce66d4","bytes":6210,"sha256":"d111d43e20a1265e7259337d95fe3d5b0c357c4602cfc4abc88f0a392b7b95f5"}
PHYSICS_SURFACE="crates/tria-geometry/src/bvh/closest_surface.rs"
PHYSICS_TEST_MODULE="crates/tria-geometry/src/bvh/r99_closest_surface_pruning_tests.rs"
PHYSICS_TEST_MODULE_PIN={"mode":"100644","blob":"1414eb2094a480211b9377c1719a9c37f99b6ebd","bytes":17299,"sha256":"c0400fedfdf00b4f791c96bec5273278854880abd0b60dc13d9c8538d7929764"}
PHYSICS_TEST_ONLY={"before":{"mode":"100644","blob":"d196a3f3472f7925c8698e43cf1eb33b51238cb2","bytes":21376,"sha256":"39ec4f32f3481db9b53741957956bacaaea3ae5f63eb9abedbb727c0d3813cbe"},"after":{"mode":"100644","blob":"c8793da1dde115aed87d2755033e65dd273a70ae","bytes":21694,"sha256":"f313b7aa2af97cf96103b8cc8fee97b74e17515ed45e36c463835cfa9a186fd9"},"kind":"exact-cfg-test-bvh-projection-counter-and-registration","suffix":"\n#[cfg(test)]\n#[path = \"r99_closest_surface_pruning_tests.rs\"]\nmod r99_closest_surface_pruning_tests;\n","additions":[PHYSICS_TEST_MODULE]}
H=lambda b:hashlib.sha256(b).hexdigest()
def need(c,m):
    if not c:raise AssertionError(m)
def pin(b):return {"bytes":len(b),"sha256":H(b)}
def raw_json(v):return (json.dumps(v,sort_keys=True,indent=2)+"\n").encode()
def git(root,*a):return subprocess.check_output(["git","-C",str(root),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_OPTIONAL_LOCKS":"0"})
def blob(b):return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def raw_id(root,commit):
    b=git(root,"cat-file","commit",commit);need(hashlib.sha1(b"commit "+str(len(b)).encode()+b"\0"+b).hexdigest()==commit,"literal raw commit "+commit)
    lines=b.split(b"\n\n",1)[0].splitlines();t=[l[5:].decode()for l in lines if l.startswith(b"tree ")];p=[l[7:].decode()for l in lines if l.startswith(b"parent ")]
    need(len(t)==1,"one Git tree");return t[0],p
def tree(root,commit,top):
    out={}
    for e in git(root,"ls-tree","-rz",commit).split(b"\0"):
        if not e:continue
        h,n=e.split(b"\t",1);mode,typ,o=h.decode().split();n=n.decode()
        if not(n.startswith("crates/")or n in top):continue
        need(n not in out and typ=="blob"and mode in("100644","100755"),"exact regular unique tree source "+n);out[n]={"mode":mode,"blob":o}
    return out
def literal(root,n,row):
    p=root/n;b=p.read_bytes()
    need(p.is_file()and not p.is_symlink()and p.resolve()==p and (p.stat().st_mode&0o111!=0)==(row["mode"]=="100755"),"regular source mode "+n)
    need(blob(b)==row["blob"]and pin(b)=={k:row[k]for k in("bytes","sha256")},"literal source disk/Git "+n)
    return b
def disk_closure(root,commit,top):
    d=tree(root,commit,top);out={}
    for n,row in d.items():
        p=root/n;b=p.read_bytes();v={**row,**pin(b)};literal(root,n,v);out[n]=v
    return out
def prior_main(root,owner):
    origin=json.loads((owner/"prior-origin.json").read_bytes());o=origin["sourceCarry"]
    enc=(owner/"r98-normalized-source.gzip64").read_bytes();need(pin(enc)==o["previousNormalizedTransport"],"literal previous actual broad map transport")
    z=base64.b64decode(enc,validate=True);raw=gzip.decompress(z)
    need(pin(z)==o["previousNormalizedGzip"]and pin(raw)==o["previousNormalizedMap"]=={"bytes":269995,"sha256":"a490e39cb45a3003d66f2067c5a7d46f11a3a8576235dc2b7838deae4d493b6d"},"exact normalized actual source map")
    prior=json.loads(raw);need(len(prior)==1136 and sum(v["bytes"]for v in prior.values())==16160216 and set(n for n in prior if not n.startswith("crates/"))==PREVIOUS_TOP,"complete prior broad scope")
    main=dict(prior)
    for n,q in PRIOR_FIXTURE_DELTAS.items():
        need(prior[n]==q["old"],"exact former fixture pin")
        b=git(root,"show",MAIN+":"+n);need(blob(b)==q["new"]["blob"]and pin(b)=={k:q["new"][k]for k in("bytes","sha256")},"exact admitted current fixture fix")
        if n.startswith("crates/tria-wgpu/"):
            anchor=b"    let (f, qs) = chart(name, false);\n"
            ins=b'    assert_eq!(\n        qs[0].any,\n        matches!(name, "quadrant-any" | "disjoint-any" | "six-any-neutral")\n    );\n'
            before=anchor;after=anchor+ins
        else:
            before=b"    let _: fn(&mut TriaEngine, &[u8], &Files, &str, bool, u32) -> Result<u32> =\n        TriaEngine::load_glb_scene;\n"
            after=b"    type LoadGlbScene = fn(&mut TriaEngine, &[u8], &Files, &str, bool, u32) -> Result<u32>;\n    let _: LoadGlbScene = TriaEngine::load_glb_scene;\n"
        need(b.count(after)==1,"exact context fixture inverse")
        old=b.replace(after,before,1)
        need(old.count(before)==1 and old.replace(before,after,1)==b and blob(old)==q["old"]["blob"]and pin(old)=={k:q["old"][k]for k in("bytes","sha256")},"exact inverse to previously observed actual source")
        main[n]=q["new"]
    need(pin(raw_json(main))==o["acceptedMainSourceMap"]=={"bytes":269995,"sha256":"d883f8fa436de8095e674d6928ccabead4d62dddc6378d6ec9ffbb674ec289f9"}and len(main)==1136 and sum(v["bytes"]for v in main.values())==16160364,"all 1136 accepted main exact with two admitted fixture-only edits")
    need(raw_id(root,MAIN)==(MAIN_TREE,MAIN_PARENTS),"exact accepted R98 main raw identity")
    need(tree(root,MAIN,PREVIOUS_TOP)=={n:{k:v[k]for k in("mode","blob")}for n,v in main.items()},"entire accepted main direct Git closure")
    return main
def cpu_raster_observer(old,new,prior,current):
    r=CPU_RASTER_TEST_ONLY
    need(prior[CPU_RASTER]==r["before"]and current[CPU_RASTER]==r["after"]and current.get(CPU_TEST_MODULE)==CPU_TEST_MODULE_PIN and CPU_TEST_MODULE not in prior,"exact CPU V2 test-only observer and module pins")
    pairs=[
      (b"        let to_l = pt.position - pos;\n        let dist = to_l.length();\n        if OPT_LOCAL && outside_local_range(dist, pt.range) {\n",b"        #[cfg(test)]\n        if TRACK_LOCAL {\n            r99_local_light_list_tests::visit(0);\n        }\n"),
      (b"        let prepared = if OPT_LOCAL {\n            spot_cones[i].and_then(|cone| {\n                // Use the original attenuation_at subtraction, not a\n                // differently associated or approximate distance.\n",b"        #[cfg(test)]\n        if TRACK_LOCAL {\n            r99_local_light_list_tests::visit(1);\n        }\n"),
      (b"                let to_frag = pos - sp.position;\n                let dist = to_frag.length();\n                dist.is_finite().then_some((cone, to_frag, dist))\n",b"                #[cfg(test)]\n                if TRACK_LOCAL {\n                    r99_local_light_list_tests::visit(2);\n                }\n"),
    ]
    forward=old
    for anchor,hook in pairs:
        need(forward.count(anchor)==1,"exact named CPU old loop/closure context")
        forward=forward.replace(anchor,hook+anchor,1)
    suffix=r["suffix"].encode()
    need(forward+suffix==new and new.endswith(suffix),"exact CPU test-only forward, no ordinary runtime source changes")
    rev=new[:-len(suffix)]
    for anchor,hook in reversed(pairs):
        need(rev.count(hook+anchor)==1,"exact unique CPU cfg observer inverse")
        rev=rev.replace(hook+anchor,anchor,1)
    need(rev==old and blob(old)==r["before"]["blob"]and blob(new)==r["after"]["blob"] and pin(old)=={k:r["before"][k]for k in("bytes","sha256")}and pin(new)=={k:r["after"][k]for k in("bytes","sha256")},"byte-exact accepted R98 CPU raster inverse")
    return r
def physics_projection_observer(old,new,prior,current):
    r=PHYSICS_TEST_ONLY
    need(prior[PHYSICS_SURFACE]==r["before"]and current[PHYSICS_SURFACE]==r["after"]and current.get(PHYSICS_TEST_MODULE)==PHYSICS_TEST_MODULE_PIN and PHYSICS_TEST_MODULE not in prior,"exact Physics old test-only counter and module pins")
    anchor=b"fn closest_on_triangle(vertices: [Wide; 3], query: Wide) -> Option<Candidate> {\n"
    tls=b"#[cfg(test)]\nstd::thread_local! {\n    static R99_PROJECTION_COUNT: core::cell::Cell<usize> = const { core::cell::Cell::new(0) };\n}\n\n"
    hook=b"    #[cfg(test)]\n    R99_PROJECTION_COUNT.with(|count| count.set(count.get() + 1));\n"
    combined=tls+anchor+hook;suffix=r["suffix"].encode()
    need(old.count(anchor)==1 and new.count(combined)==1 and new.endswith(suffix) and old.replace(anchor,combined,1)+suffix==new and new[:-len(suffix)].replace(combined,anchor,1)==old,"literal named Physics projection observer forward/inverse, no ordinary runtime edit")
    need(blob(old)==r["before"]["blob"]and blob(new)==r["after"]["blob"]and pin(old)=={k:r["before"][k]for k in("bytes","sha256")}and pin(new)=={k:r["after"][k]for k in("bytes","sha256")},"byte-exact Physics old/new pins")
    return r
def registrations(root,main,current):
    changed={n for n,v in main.items()if current.get(n)!=v}
    need(changed==set(TEST_ONLY_SUFFIXES),"only final bound exact other test registration paths")
    for n in changed:
        r=TEST_ONLY_SUFFIXES[n];need(main[n]==r["before"]and current[n]==r["after"]and not n.startswith("crates/tria-wgpu/"),"only approved other lane registered tests")
        old=git(root,"show",MAIN+":"+n);new=literal(root,n,current[n]);suffix=r["suffix"].encode()
        if n==CPU_RASTER:
            need(r==cpu_raster_observer(old,new,main,current),"exact bound CPU V2 test-only observers")
        elif n==PHYSICS_SURFACE:
            need(r==physics_projection_observer(old,new,main,current),"exact bound Physics test-only observer")
        else:
            need(new==old+suffix and pin(old)=={k:main[n][k]for k in("bytes","sha256")}and blob(old)==main[n]["blob"],"exact registration append inverse")
        need(r["additions"]and all(k in current and k not in main for k in r["additions"]),"all exact registered test additions exist")
    own={n for n,v in current.items()if (n.startswith("crates/tria-wgpu/")or n==GUARD)and main.get(n)!=v}
    need(own==set(FROZEN)and all(n not in main and current[n]==v for n,v in FROZEN.items()),"every own new frozen file exact")
def main():
    helper=sys.argv[1]
    need(git(ROOT,"rev-parse","HEAD").decode().strip()==helper and not git(ROOT,"status","--porcelain","--untracked-files=no"),"exact clean helper")
    ht,hp=raw_id(ROOT,helper);need(hp==[CANONICAL] and raw_id(ROOT,CANONICAL)==(CANONICAL_TREE,[MAIN]),"exact helper sole canonical, canonical sole admitted main")
    raw=(OWNER/"source-pins.json").read_bytes();need(H(raw)==SOURCE_MAP_SHA,"exact complete bound source pin bytes")
    current=json.loads(raw);top=PREVIOUS_TOP|{GUARD,STUDIO}
    need(set(current)==set(tree(ROOT,CANONICAL,top))==set(tree(ROOT,helper,top)) and tree(ROOT,CANONICAL,top)==tree(ROOT,helper,top)=={n:{k:v[k]for k in("mode","blob")}for n,v in current.items()},"exact full canonical/helper native broad source")
    need(len(current)==SOURCE_COUNT and sum(v["bytes"]for v in current.values())==SOURCE_BYTES,"exact whole bound source count/bytes")
    for n,v in current.items():literal(ROOT,n,v)
    need(current[STUDIO]["sha256"]==STUDIO_SHA,"exact final combined Studio guard")
    prior=prior_main(ROOT,OWNER);registrations(ROOT,prior,current)
    print(json.dumps({"schema":"tria-r99-gpu-vertex-displacement-old-source-v1","helper":helper,"helperTree":ht,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"main":MAIN,"mainTree":MAIN_TREE,"paths":len(current),"sourceBytes":SOURCE_BYTES,"sourceMap":pin(raw),"allLiteral":True,"trackedClean":True,"frozenFixturePaths":sorted(FROZEN),"combinedStudioGuard":current[STUDIO],"testOnlyRegistrationPaths":sorted(TEST_ONLY_SUFFIXES),"previousActualNormalized1136TwoAdmittedFixtureOnlyInverse":True,"previousSourceRowsLiteralExceptExactTestRegistrations":True,"noBroaderHistoricalRuntimeClaim":True},sort_keys=True,indent=2))
if __name__=="__main__":main()

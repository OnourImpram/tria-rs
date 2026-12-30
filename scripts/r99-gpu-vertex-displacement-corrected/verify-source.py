#!/usr/bin/env python3
"""Exact R99 corrected native source, original observed old source and actual formatter relation."""
import base64,gzip,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OWNER=Path(__file__).resolve().parent
MAIN="e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6"
MAIN_TREE="acf18318eb029c753c62fce635bb7348dee7d4f6"
MAIN_PARENTS=["461e4883af1b18bb211d16abf94818899ffabd11","098b16a45be88902898a82ba35cb9a5962af7d13"]
CANONICAL="5134efd9b883f93dea8a60bb6629c37dfccf39ee"
CANONICAL_TREE="3c7f7c348218fc70bccb0d522f438f1f5fbedce0"
OLD_SOURCE_MAP_SHA="9962c2f05bfb90abfd4b3138045b733359b924162ffce89529aaf6b6bd568cc3"
OLD_SOURCE_COUNT=1157
OLD_SOURCE_BYTES=16391908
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
        old=git(root,"show",MAIN+":"+n);new=git(root,"show",CANONICAL+":"+n);need(blob(new)==current[n]["blob"] and pin(new)=={k:current[n][k]for k in ("bytes","sha256")},"actual original canonical registered source");suffix=r["suffix"].encode()
        if n==CPU_RASTER:
            need(r==cpu_raster_observer(old,new,main,current),"exact bound CPU V2 test-only observers")
        elif n==PHYSICS_SURFACE:
            need(r==physics_projection_observer(old,new,main,current),"exact bound Physics test-only observer")
        else:
            need(new==old+suffix and pin(old)=={k:main[n][k]for k in("bytes","sha256")}and blob(old)==main[n]["blob"],"exact registration append inverse")
        need(r["additions"]and all(k in current and k not in main for k in r["additions"]),"all exact registered test additions exist")
    own={n for n,v in current.items()if (n.startswith("crates/tria-wgpu/")or n==GUARD)and main.get(n)!=v}
    need(own==set(FROZEN)and all(n not in main and current[n]==v for n,v in FROZEN.items()),"every own new frozen file exact")

OLD_HELPER="a232e404c98605c06f14fa53a438f551a423cea3"
OLD_HELPER_TREE="d4c227a924414aba084e4178be423a6706bee7ad"
OLD_OWNER_SHA="465efba09207eb2b0e598b940f9a232ccde6266da45fbdf0127dfb059770ff4d"
OLD_ROOT_MAP_SHA="81048bb87fa407d1575fa8be2a12901947ed6a968a40835f4dbbaac2482bd9d6"
OLD_LEDGER_SHA="9d5400b3150f58bdee75b6943714030838641aa1c0d1b8d09bbe3a386f46d43d"
GPU_LEDGER=json.loads("{\"accepted\":true,\"independent\":{\"bytes\":763148,\"sha256\":\"ca7ca47630bf90fe95c7c73fa3166b3217992918f6b066949264771fd31cead8\"},\"jobs\":[163173987076,163173539298],\"artifacts\":[{\"id\":18229009484,\"name\":\"r99-gpu-vertex-displacement-old-proof\",\"bytes\":999261,\"sha256\":\"38f386f43dbba7cd35be4f83b888d4d6621e23c6583c57ae78f9e092cdcf8131\"},{\"id\":18227884334,\"name\":\"r99-official-three-188\",\"bytes\":4489862,\"sha256\":\"334acf9c63ed78ba4998395928c4e590849f04cbe3a3cf6fd33485bf290cf2fe\"}]}")
PRODUCT=json.loads("{\"crates/tria-wgpu/README.md\":{\"status\":\"M\",\"before\":{\"blob\":\"f57195c5ccec8df75c478f144f0439285eb9f948\",\"bytes\":20629,\"mode\":\"100644\",\"sha256\":\"fa96a165c86ff6003e6f910cb213fa21c07f8d15528faecf407a55197eee8b71\"},\"after\":{\"blob\":\"d1cdb6be6b701046ba4900e7de0fd15b9564953a\",\"bytes\":22812,\"mode\":\"100644\",\"sha256\":\"3f831a0ef656d3cd14f4d10b9d345fe7d2fb2ac2cc00989fbd8d3e9c04158c28\"}},\"crates/tria-wgpu/shaders/vertex_displacement.wgsl\":{\"status\":\"A\",\"before\":null,\"after\":{\"blob\":\"fbb231d0e2902277af39691cae7b2428394b4d0a\",\"bytes\":1762,\"mode\":\"100644\",\"sha256\":\"290e315bfd030a5fc6e8345990a96f8cc846959d50ea321944f17a3e9f776de6\"}},\"crates/tria-wgpu/src/baked_lightmap.rs\":{\"status\":\"M\",\"before\":{\"blob\":\"62aaaded4529680f7d0b01cddb63663744a44b47\",\"bytes\":39720,\"mode\":\"100644\",\"sha256\":\"762fe8ebd2f90abf74dd5c11d680e6e4686b5875e6aa04d8300df71d42ed1532\"},\"after\":{\"blob\":\"018568550804bb3e6442834ce51fcc925de80143\",\"bytes\":41098,\"mode\":\"100644\",\"sha256\":\"69f34040221db2ddef625afc728c2d38bfd5f4490ac3a31a26d1fabc1e9e117f\"}},\"crates/tria-wgpu/src/gpu.rs\":{\"status\":\"M\",\"before\":{\"blob\":\"438f54868cb396824204d6708aa7b3422e6ab3be\",\"bytes\":344039,\"mode\":\"100644\",\"sha256\":\"54dcb612c855675ef077426be36e06f2ddb3f7e4fb5833fc6f20c02df5f3fe9a\"},\"after\":{\"blob\":\"4315185b57699778266a1b2f02067955b970c38a\",\"bytes\":349887,\"mode\":\"100644\",\"sha256\":\"36ffa8039f4247a24c89d436bdfb3f00c2568b43dcd7dd08c5f0458e2a90beb6\"}},\"crates/tria-wgpu/src/lib.rs\":{\"status\":\"M\",\"before\":{\"blob\":\"c57ebeb2f24e1c116efa15c8bb95a01390b1d455\",\"bytes\":3880,\"mode\":\"100644\",\"sha256\":\"17cae5c4c37c9958d7ac9309291e0fce17a4a0278ee72954b428dbfbf0bc7d7d\"},\"after\":{\"blob\":\"deab8ff357d814926d91569425a5902d65c55279\",\"bytes\":4079,\"mode\":\"100644\",\"sha256\":\"c2257fd40b0ca7626a7c968152928d46e81ec80bedf5c58f58521b14eb3e755c\"}},\"crates/tria-wgpu/src/opacity_map.rs\":{\"status\":\"M\",\"before\":{\"blob\":\"594652e90c7b89c2b3fa77f1368abbda9ccad801\",\"bytes\":31801,\"mode\":\"100644\",\"sha256\":\"891be9ac79cccd90e3364cb40869d1755443d0d63c88dd6b4b0235efad2f8619\"},\"after\":{\"blob\":\"a824cc511438d7d4694968d8c3a9ddeaab7f4afd\",\"bytes\":34619,\"mode\":\"100644\",\"sha256\":\"0707d61664b8d491d07b673bf37e83f41ffe4a78902d096ddfdab268bd679896\"}},\"crates/tria-wgpu/src/vertex_displacement.rs\":{\"status\":\"A\",\"before\":null,\"after\":{\"blob\":\"e041d126e86ea275b7b61ed38cceaade8fb8b5c6\",\"bytes\":28131,\"mode\":\"100644\",\"sha256\":\"4b1a5a16632fd91241175b982bd1d5baa9a273c861e561c849400898da6f30bd\"}}}")
PREFORMAT="5d7bdfbb168c8b0b55fd1bcde1d4882b918f6f8a"
PREFORMAT_TREE="34fb58c68ab913917b7b955696ef1093b0f9e289"
NORMALIZED="916587ac3300eec4c49d3545fce81a18abf43c7e"
NORMALIZED_TREE="60ae356d5767b4daca8448a2b410e373cda1d6ad"
SOURCE_MAP_SHA="84019d11e1c70aa8c718dccf1ceb12667e5fca6ee5bf9996922cdb30e68dd2aa"
SOURCE_COUNT=1160
SOURCE_BYTES=16512095
FORMATTER_ROWS_SHA="3cedd42577a92c229646778cd735843fefcf388ac6c92d383ffeb43311625585"
STUDIO_NORMAL_SHA="407741a4ea812125be09539cea3692609c7807f81fd3536588a2c40851e07c7a"
NORMAL_PRODUCT={
  "crates/tria-wgpu/README.md": {
    "blob": "d1cdb6be6b701046ba4900e7de0fd15b9564953a",
    "bytes": 22812,
    "mode": "100644",
    "sha256": "3f831a0ef656d3cd14f4d10b9d345fe7d2fb2ac2cc00989fbd8d3e9c04158c28"
  },
  "crates/tria-wgpu/shaders/vertex_displacement.wgsl": {
    "blob": "fbb231d0e2902277af39691cae7b2428394b4d0a",
    "bytes": 1762,
    "mode": "100644",
    "sha256": "290e315bfd030a5fc6e8345990a96f8cc846959d50ea321944f17a3e9f776de6"
  },
  "crates/tria-wgpu/src/baked_lightmap.rs": {
    "blob": "018568550804bb3e6442834ce51fcc925de80143",
    "bytes": 41098,
    "mode": "100644",
    "sha256": "69f34040221db2ddef625afc728c2d38bfd5f4490ac3a31a26d1fabc1e9e117f"
  },
  "crates/tria-wgpu/src/gpu.rs": {
    "blob": "bde51d47efc67c893109f98fd662973d33f35a62",
    "bytes": 350095,
    "mode": "100644",
    "sha256": "63e6a43c148e15268a77caf93a5214dd5057deec4080936b665222787324a58f"
  },
  "crates/tria-wgpu/src/lib.rs": {
    "blob": "6db73f86fda6507bcc2b2b5478038bf68d21108a",
    "bytes": 4086,
    "mode": "100644",
    "sha256": "2a45587cf347adf2ee555a3c19ae17f491faf4dbbc6ed0f46da7fd9c6a4780cc"
  },
  "crates/tria-wgpu/src/opacity_map.rs": {
    "blob": "70816682b92979733571397b02c2993856058251",
    "bytes": 34718,
    "mode": "100644",
    "sha256": "887fc3d130c049c6d0eb4f379bf67e160ab19ad8a180728315192962edc3ff18"
  },
  "crates/tria-wgpu/src/vertex_displacement.rs": {
    "blob": "c4450d76afa2c93e1616c930b833f7e175fd8855",
    "bytes": 29054,
    "mode": "100644",
    "sha256": "9957658c158c2d717d31d54caf53d37a3be485cda1f1d07277b8a17e89324534"
  }
}
NORMAL_FROZEN={
  "crates/tria-wgpu/tests/r99_gpu_vertex_displacement_api.rs": {
    "blob": "071e037d2adead019bbe024c67ca2f28e36d7b32",
    "bytes": 843,
    "mode": "100644",
    "sha256": "bfdd31f272e539dabe079af43f10e2a2c1112e06e7f5e38d0c94cc26010dbf1f"
  },
  "crates/tria-wgpu/tests/r99_gpu_vertex_displacement_desired.rs": {
    "blob": "b6d1629fa503b60fd12c7e2796981b14235ffe87",
    "bytes": 2766,
    "mode": "100644",
    "sha256": "05f4e82512e49a460967c9c146fae8f88578e7e7b24a0456bae2db465eae3057"
  },
  "crates/tria-wgpu/tests/r99_gpu_vertex_displacement_legacy.rs": {
    "blob": "d83181649b1447308d9c5f3a80da1672782103db",
    "bytes": 318,
    "mode": "100644",
    "sha256": "9c4c4e8a02f4e9e6f78fb8cfe56e2c76cf5a3ae1cc7c3f1eb01f9727a1dd176d"
  },
  "crates/tria-wgpu/tests/r99_gpu_vertex_displacement_support/mod.rs": {
    "blob": "d429c454595be5d08e38988527efaa7b9130e076",
    "bytes": 72623,
    "mode": "100644",
    "sha256": "81bb9f467e1392913e71a08550d20f69d8557a2fe52accc9e685b5984a9d3f24"
  },
  "scripts/r99-gpu-vertex-displacement/verify.py": {
    "blob": "5e47758b151c0f0858def716ee6f85be5bc3b8f5",
    "bytes": 31574,
    "mode": "100644",
    "sha256": "5577391ff9012deb0cd29f665a6e9b3aa6018e960f397f11eb8681ece25203a7"
  }
}
TOP=PREVIOUS_TOP|{GUARD,STUDIO}
def git_row(root,commit,n,rows):
    if n not in rows:return None
    b=git(root,"show",commit+":"+n);v={**rows[n],**pin(b)}
    need(blob(b)==v["blob"],"direct actual Git blob "+n)
    return v
def own_delta(a,b):
    return {n for n in set(a)|set(b)if (n.startswith("crates/tria-wgpu/")or n==GUARD)and a.get(n)!=b.get(n)}
def formatter_relation(n,pre,norm,rows):
    if pre==norm and n not in rows:return
    need(n in rows,"exact actual formatter row "+n);f=rows[n]
    need(f["before"]==pre["sha256"]and f["after"]==norm["sha256"]and f["before_bytes"]==pre["bytes"]and f["after_bytes"]==norm["bytes"]and f["before_blob"]==pre["blob"]and f["after_blob"]==norm["blob"]and f["changed"]==(pre!=norm)and pre["mode"]==norm["mode"],"literal three-stage formatter binding "+n)
def inspect(root,owner,root_dir,normalized):
    nt,parents=raw_id(root,normalized);need(len(parents)==1,"normalized sole parent")
    preformat=parents[0];pt,parents=raw_id(root,preformat)
    need(parents==[CANONICAL]and raw_id(root,CANONICAL)==(CANONICAL_TREE,[MAIN])and raw_id(root,MAIN)==(MAIN_TREE,MAIN_PARENTS)and raw_id(root,OLD_HELPER)==(OLD_HELPER_TREE,[CANONICAL]),"exact corrected ancestry, separate genuine original old helper")
    # The old original is the provider's successful public V2 helper, not a
    # synthesized output or the earlier private locator-blacklist version.
    oldpin=git(root,"show",OLD_HELPER+":scripts/r99-gpu-vertex-displacement-old/source-pins.json");oldpins=json.loads(oldpin)
    need(pin(oldpin)=={"bytes":275141,"sha256":OLD_SOURCE_MAP_SHA}and len(oldpins)==OLD_SOURCE_COUNT==1157 and sum(v["bytes"]for v in oldpins.values())==OLD_SOURCE_BYTES==16391908,"original actual 1157 complete source rows")
    need(H(git(root,"show",OLD_HELPER+":scripts/r99-gpu-vertex-displacement-old/owner.sha256"))==OLD_OWNER_SHA and H(git(root,"show",OLD_HELPER+":scripts/r99-old-root/helper-pins.sha256"))==OLD_ROOT_MAP_SHA,"exact original public owner and common root")
    old=tree(root,CANONICAL,TOP);pre=tree(root,preformat,TOP);norm=tree(root,normalized,TOP)
    need(tree(root,OLD_HELPER,TOP)==old and set(oldpins)==set(old)and all(git_row(root,CANONICAL,n,old)==v for n,v in oldpins.items()),"entire original observed canonical exact Git blob/mode/source closure")
    previous=prior_main(root,owner);registrations(root,previous,oldpins)
    need(oldpins[STUDIO]["sha256"]==STUDIO_SHA,"exact original combined Studio test guard")
    ledger=(root_dir/"old-independent-ledger.json").read_bytes();l=json.loads(ledger)
    need(pin(ledger)=={"bytes":6464,"sha256":OLD_LEDGER_SHA} and l["accepted"]and l["allJobsSuccess"] and l["run"]==52723094718 and l["base"]=={"commit":MAIN,"tree":MAIN_TREE}and l["canonical"]=={"commit":CANONICAL,"tree":CANONICAL_TREE}and l["oldHelper"]=={"commit":OLD_HELPER,"tree":OLD_HELPER_TREE}and l["scopes"]["gpu"]==GPU_LEDGER,"root admitted exact original GPU and shared official")
    need(own_delta(old,pre)==set(PRODUCT)and len(PRODUCT)==7 and sum(v["status"]=="A"for v in PRODUCT.values())==2,"only exact seven own preformat native product paths")
    need(own_delta(pre,norm)<=set(PRODUCT)|set(FROZEN),"only own product/frozen actual formatter changes")
    formatter=(root_dir/"formatter-rows.json").read_bytes();fr=json.loads(formatter)
    need(type(fr)is list and len({f["path"]for f in fr})==len(fr),"actual root formatter rows")
    fm={f["path"]:f for f in fr}
    current=disk_closure(root,normalized,TOP)
    for n,v in PRODUCT.items():
        need(git_row(root,CANONICAL,n,old)==v["before"] and git_row(root,preformat,n,pre)==v["after"] and current[n]==git_row(root,normalized,n,norm),"exact isolated GPU product, preformat and normalized "+n)
        formatter_relation(n,v["after"],current[n],fm)
    for n,v in FROZEN.items():
        need(oldpins[n]==v==git_row(root,preformat,n,pre)and current[n]==git_row(root,normalized,n,norm),"literal frozen own fixtures before formatter "+n)
        formatter_relation(n,v,current[n],fm)
    # The retained R98 fixture, exact private tests, old ordinary shader and
    # all other untouched native files/older frozen guards remain literal.
    untouched={n for n in old if n.startswith("crates/tria-wgpu/")or (n.startswith("scripts/r9")and "-gpu-"in n)}-set(PRODUCT)-set(FROZEN)
    need(all(old.get(n)==pre.get(n)==norm.get(n)and current[n]==oldpins[n]for n in untouched),"exact all retained untouched native GPU files and adjacent frozen guards")
    need(untouched and STUDIO in current,"source scope nonempty")
    return {"preformat":preformat,"preformatTree":pt,"normalized":normalized,"normalizedTree":nt,"current":current,"oldSource":pin(oldpin),"formatterRows":pin(formatter),"oldLedger":pin(ledger),"retainedUntouchedGpuPaths":len(untouched),"studio":current[STUDIO]}
def main():
    need(len(sys.argv)==2,"exact corrected helper argument");helper=sys.argv[1]
    need("UNBOUND_"not in PREFORMAT+PREFORMAT_TREE+NORMALIZED+NORMALIZED_TREE+SOURCE_MAP_SHA+FORMATTER_ROWS_SHA+STUDIO_NORMAL_SHA and SOURCE_COUNT>0 and SOURCE_BYTES>0,"exact actual normalized source binding required")
    ht,hp=raw_id(ROOT,helper)
    need(git(ROOT,"rev-parse","HEAD").decode().strip()==helper and hp==[NORMALIZED]and not git(ROOT,"status","--porcelain","--untracked-files=all"),"exact clean corrected helper")
    need(tree(ROOT,helper,TOP)==tree(ROOT,NORMALIZED,TOP),"actual complete normalized and helper source")
    r=inspect(ROOT,OWNER,ROOT/"scripts/r99-corrected-root",NORMALIZED)
    need((r["preformat"],r["preformatTree"],r["normalizedTree"])==(PREFORMAT,PREFORMAT_TREE,NORMALIZED_TREE),"exact formatter normalization ancestry")
    current=r.pop("current");pins=(OWNER/"source-pins.json").read_bytes()
    need(pins==raw_json(current)and H(pins)==SOURCE_MAP_SHA and len(current)==SOURCE_COUNT and sum(v["bytes"]for v in current.values())==SOURCE_BYTES,"literal complete actual corrected Git/mode/disk source map")
    need(r["formatterRows"]["sha256"]==FORMATTER_ROWS_SHA and r["studio"]["sha256"]==STUDIO_NORMAL_SHA and NORMAL_PRODUCT=={n:current[n]for n in PRODUCT}and NORMAL_FROZEN=={n:current[n]for n in FROZEN},"exact bound actual formatter, own product and frozen")
    print(json.dumps({"schema":"tria-r99-native-gpu-vertex-displacement-corrected-source-v1","helper":helper,"helperTree":ht,"main":MAIN,"mainTree":MAIN_TREE,"canonical":CANONICAL,"canonicalTree":CANONICAL_TREE,"oldHelper":OLD_HELPER,"oldHelperTree":OLD_HELPER_TREE,"sourceMap":pin(pins),"paths":len(current),"sourceBytes":SOURCE_BYTES,"frozenFixturePaths":5,"productPaths":7,"previousActualNormalized1136TwoAdmittedFixtureOnlyInverse":True,"oldOriginal1157FullRowsLiteral":True,"retainedUntouchedGpuSourcesLiteral":True,"allLiteral":True,"trackedClean":True,**r},sort_keys=True,indent=2))
if __name__=="__main__":main()

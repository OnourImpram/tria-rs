//! R60 test-first KHR_meshopt_compression Release Candidate (not ratified).
//! No decoder change is proposed by these tests. Independently authored tiny
//! wire fixtures and the pinned CC0 Khronos MeshoptCubeTest are separate oracles.
//! Exact source and provenance: ../fixtures/r60-khr-meshopt-rc/README.md.

use serde_json::{Value, json};
use tria_assets::{Asset, AssetError, Limits, inspect_gltf_dependencies, load_gltf_with};

const KHR: &str = "KHR_meshopt_compression";
const EXT: &str = "EXT_meshopt_compression";
const WIRE: &str = "./meshopt%20wire.bin";
const FALLBACK: &str = "./meshopt%20fallback.bin";
const POS: [[f32; 3]; 3] = [[-0.5, -0.5, 0.25], [0.5, -0.5, 0.25], [0., 0.5, 0.25]];
const RGBA: [[u8; 4]; 3] = [
    [200, 100, 40, 255],
    [40, 160, 200, 128],
    [120, 100, 200, 67],
];
const DATA: &str = include_str!("../fixtures/r60-khr-meshopt-rc/authored.json");

fn fixture() -> Value {
    serde_json::from_str(DATA).unwrap()
}

fn document(name: &str) -> Value {
    let d = fixture()["cases"][name].clone();
    assert!(d.is_object(), "{name}");
    d
}

fn wire(name: &str) -> Vec<u8> {
    let f = fixture();
    let hex = f["binaryHex"][name].as_str().unwrap();
    let (pairs, tail) = hex.as_bytes().as_chunks::<2>();
    assert!(tail.is_empty());
    pairs
        .iter()
        .map(|pair| u8::from_str_radix(std::str::from_utf8(pair).unwrap(), 16).unwrap())
        .collect()
}

fn budget(max_buffer_bytes: usize) -> Limits {
    Limits {
        max_buffer_bytes,
        ..Limits::default()
    }
}

type Probe = (
    Result<Vec<String>, AssetError>,
    Result<Asset, AssetError>,
    Vec<String>,
);

fn status<T>(r: &Result<T, AssetError>) -> String {
    match r {
        Ok(_) => "Ok".into(),
        Err(e) => format!("{e:?}"),
    }
}

fn printed_probe(
    tag: &str,
    bytes: &[u8],
    limit: usize,
    mut resolve: impl FnMut(&str) -> Option<&'static [u8]>,
) -> Probe {
    let manifest = inspect_gltf_dependencies(bytes, budget(limit));
    let mut calls = Vec::new();
    let load = load_gltf_with(bytes, budget(limit), |uri| {
        calls.push(uri.to_owned());
        resolve(uri)
    });
    println!(
        "R60 probe {tag}: manifest={manifest:?}; load={}; calls={calls:?}",
        status(&load)
    );
    (manifest, load, calls)
}

fn tiny(tag: &str, doc: &Value, source: &[u8], fallback: Option<&[u8]>, limit: usize) -> Probe {
    // The same exact literal resource names are deliberately used by every
    // document. No filesystem, URI normalization, or networking is involved.
    let bytes = serde_json::to_vec(doc).unwrap();
    let manifest = inspect_gltf_dependencies(&bytes, budget(limit));
    let mut calls = Vec::new();
    let load = load_gltf_with(&bytes, budget(limit), |uri| {
        calls.push(uri.to_owned());
        match uri {
            WIRE => Some(source),
            FALLBACK => fallback,
            _ => None,
        }
    });
    println!(
        "R60 probe {tag}: manifest={manifest:?}; load={}; calls={calls:?}",
        status(&load)
    );
    (manifest, load, calls)
}

fn glb(mut doc: Value, source: &[u8]) -> Vec<u8> {
    doc["buffers"][0].as_object_mut().unwrap().remove("uri");
    let mut text = serde_json::to_vec(&doc).unwrap();
    while !text.len().is_multiple_of(4) {
        text.push(b' ');
    }
    let mut bin = source.to_vec();
    while !bin.len().is_multiple_of(4) {
        bin.push(0);
    }
    let mut bytes = b"glTF".to_vec();
    bytes.extend_from_slice(&2_u32.to_le_bytes());
    bytes.extend_from_slice(
        &u32::try_from(28 + text.len() + bin.len())
            .unwrap()
            .to_le_bytes(),
    );
    bytes.extend_from_slice(&u32::try_from(text.len()).unwrap().to_le_bytes());
    bytes.extend_from_slice(b"JSON");
    bytes.extend_from_slice(&text);
    bytes.extend_from_slice(&u32::try_from(bin.len()).unwrap().to_le_bytes());
    bytes.extend_from_slice(b"BIN\0");
    bytes.extend_from_slice(&bin);
    bytes
}

fn exact_triangle(asset: &Asset) {
    assert_eq!(asset.meshes.len(), 1);
    let mesh = &asset.meshes[0].primitives[0].mesh;
    let positions: Vec<_> = mesh
        .vertices()
        .iter()
        .map(|v| v.position.to_array())
        .collect();
    let colors = RGBA.map(|rgba| rgba.map(|x| f32::from(x) / 255.));
    assert_eq!(positions, POS);
    assert_eq!(mesh.indices(), &[0, 1, 2]);
    assert_eq!(mesh.colors().unwrap(), &colors);
    assert!(
        mesh.vertices()
            .iter()
            .all(|v| v.normal.to_array() == [0., 0., 1.])
    );
    assert_eq!(asset.instantiate().unwrap().bindings.len(), 1);
    assert!(asset.materials[0].unlit);
}

fn has_khr_warning(asset: &Asset) -> bool {
    asset
        .warnings
        .iter()
        .any(|w| w == "optional extension ignored: KHR_meshopt_compression")
}

fn expect_triangle(probe: Probe, names: &[&str], tag: &str) {
    let (manifest, load, calls) = probe;
    let asset = load.unwrap_or_else(|e| panic!("R60 desired {tag}: {e:?}"));
    exact_triangle(&asset);
    assert_eq!(
        manifest
            .unwrap()
            .iter()
            .map(String::as_str)
            .collect::<Vec<_>>(),
        names
    );
    assert_eq!(calls.iter().map(String::as_str).collect::<Vec<_>>(), names);
    assert!(!has_khr_warning(&asset));
    println!("R60 exact triangle {tag}: 3 vertices, 3 indices, 3 exact RGBA, 1 binding");
}

#[test]
fn r60_prior_plain_exact_triangle_and_budget() {
    let doc = document("plain");
    let fallback = wire("fallback");
    let (manifest, asset, calls) = tiny("plain", &doc, &[], Some(&fallback), 54);
    exact_triangle(&asset.unwrap());
    assert_eq!(manifest.unwrap(), [FALLBACK]);
    assert_eq!(calls, [FALLBACK]);
    let (manifest, asset, calls) = tiny("plain-cap", &doc, &[], Some(&fallback), 53);
    assert_eq!(
        manifest.unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    assert_eq!(
        asset.unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    assert!(calls.is_empty());
    println!("R60 exact prior plain: exact triangle and budget54/53");
}

#[test]
fn r60_prior_ext_v0_triangle_and_budget() {
    let doc = document("extPrior");
    let source = wire("dual");
    expect_triangle(
        tiny("ext-prior", &doc, &source, None, 134),
        &[WIRE],
        "ext-prior",
    );
    let (_, asset, calls) = tiny("ext-cap", &doc, &source, None, 133);
    assert_eq!(
        asset.unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
    assert_eq!(calls, [WIRE]);
    println!("R60 exact prior EXT: exact triangle and budget134/133");
}

#[test]
fn r60_prior_optional_complete_fallback_remains_valid() {
    let doc = document("optional");
    let source = wire("source");
    let fallback = wire("fallback");
    let (manifest, asset, calls) = tiny("optional-complete", &doc, &source, Some(&fallback), 166);
    let asset = asset.unwrap();
    exact_triangle(&asset);
    let names = manifest.unwrap();
    assert_eq!(names, calls);
    if has_khr_warning(&asset) {
        assert_eq!(calls, [WIRE, FALLBACK]); // old legal core fallback
    } else {
        assert_eq!(calls, [WIRE]); // supported KHR must not resolve fallback
    }
    println!(
        "R60 exact prior optional: triangle; ignored={}",
        has_khr_warning(&asset)
    );
}

#[test]
fn r60_desired_required_tagged_v1_color() {
    expect_triangle(
        tiny(
            "required-tagged",
            &document("required"),
            &wire("source"),
            None,
            166,
        ),
        &[WIRE],
        "required-tagged",
    );
}

#[test]
fn r60_desired_required_untagged_v1_color() {
    let mut doc = document("required");
    doc["buffers"][1]
        .as_object_mut()
        .unwrap()
        .remove("extensions");
    expect_triangle(
        tiny("required-untagged", &doc, &wire("source"), None, 166),
        &[WIRE],
        "required-untagged",
    );
}

#[test]
fn r60_desired_required_embedded_glb() {
    let bytes = glb(document("required"), &wire("source"));
    expect_triangle(
        printed_probe("required-glb", &bytes, 166, |_| None),
        &[],
        "required-glb",
    );
}

#[test]
fn r60_desired_optional_tagged_external_fallback_not_requested() {
    expect_triangle(
        tiny(
            "optional-source-only",
            &document("optional"),
            &wire("source"),
            None,
            166,
        ),
        &[WIRE],
        "optional-source-only",
    );
}

#[test]
fn r60_desired_disjoint_mixed_untagged() {
    expect_triangle(
        tiny(
            "mixed-untagged",
            &document("mixedUntagged"),
            &wire("mixed"),
            None,
            182,
        ),
        &[WIRE],
        "mixed-untagged",
    );
}

#[test]
fn r60_desired_disjoint_mixed_tagged() {
    expect_triangle(
        tiny(
            "mixed-tagged",
            &document("mixedTagged"),
            &wire("mixed"),
            None,
            182,
        ),
        &[WIRE],
        "mixed-tagged",
    );
}

fn reject_dual(tag: &str, doc: &Value) {
    let (manifest, asset, calls) = tiny(tag, doc, &wire("dual"), None, 134);
    // Old admission can parse the EXT representation despite the illegal
    // second declaration. Verify it was a healthy decoded triangle before
    // calling it a failure of the RC's namespace rule.
    if let Ok(old) = &asset {
        exact_triangle(old);
        assert!(has_khr_warning(old));
        println!("R60 old dual witness {tag}: exact triangle, ignored KHR");
    }
    assert!(
        matches!(manifest, Err(AssetError::Invalid(_)))
            && matches!(asset, Err(AssetError::Invalid(_)))
            && calls.is_empty(),
        "R60 desired {tag}: invalid dual namespace before resolver"
    );
}

#[test]
fn r60_desired_reject_dual_namespace_on_buffer_view() {
    reject_dual("dual-view", &document("dualView"));
}

#[test]
fn r60_desired_reject_dual_namespace_on_buffer() {
    reject_dual("dual-buffer", &document("dualBuffer"));
}

#[test]
fn r60_desired_exact_declared_and_decoded_budgets() {
    let doc = document("required");
    let source = wire("source");
    let (m111, a111, calls111) = tiny("budget111", &doc, &source, None, 111);
    let (m112, a112, calls112) = tiny("budget112", &doc, &source, None, 112);
    let (m165, a165, calls165) = tiny("budget165", &doc, &source, None, 165);
    let good = tiny("budget166", &doc, &source, None, 166);
    assert_eq!(
        m111.unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    assert_eq!(
        a111.unwrap_err(),
        AssetError::Limit("external buffer bytes")
    );
    assert!(calls111.is_empty());
    assert_eq!(m112.unwrap(), [WIRE]);
    assert_eq!(
        a112.unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
    assert_eq!(calls112, [WIRE]);
    assert_eq!(m165.unwrap(), [WIRE]);
    assert_eq!(
        a165.unwrap_err(),
        AssetError::Limit("meshopt decoded bytes")
    );
    assert_eq!(calls165, [WIRE]);
    expect_triangle(good, &[WIRE], "exact-budget");
}

#[test]
fn r60_desired_reject_malformed_descriptors_before_resolver() {
    let source = wire("source");
    let mut cases = Vec::new();
    let mut d = document("required");
    d["bufferViews"][0]["byteStride"] = json!(16);
    cases.push(("parent-stride", d));
    let mut d = document("required");
    d["bufferViews"][0]["byteOffset"] = json!(20);
    cases.push(("parent-span", d));
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR]["byteOffset"] = json!(53);
    cases.push(("source-span", d));
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR]["count"] = json!(4);
    cases.push(("output-count", d));
    let mut d = document("required");
    d["bufferViews"][2]["extensions"][KHR]["filter"] = json!("COLOR");
    cases.push(("index-filter", d));
    let mut d = document("required");
    d["bufferViews"][0]["extensions"][KHR]["buffer"] = json!(1);
    cases.push(("tagged-source", d));
    let mut d = document("required");
    d["buffers"][1]["extensions"] = json!({ (EXT): {"fallback": true} });
    cases.push(("wrong-flavor-tag", d));
    let mut d = document("required");
    d["buffers"][1]["extensions"] = json!({ (KHR): {"fallback": true} });
    d["bufferViews"][2]
        .as_object_mut()
        .unwrap()
        .remove("extensions");
    cases.push(("plain-tagged-parent", d));
    let outcomes: Vec<_> = cases
        .iter()
        .map(|(tag, d)| tiny(tag, d, &source, None, 166))
        .collect();
    // Collect every diagnostic on the old implementation before evaluating
    // desired future behavior. Mere unknown-required rejection is not the
    // descriptor-specific rejection promised by the candidate.
    for ((tag, _), (manifest, asset, calls)) in cases.iter().zip(outcomes) {
        assert!(
            matches!(manifest, Err(AssetError::Invalid(_)))
                && matches!(asset, Err(AssetError::Invalid(_)))
                && calls.is_empty(),
            "R60 desired {tag}: specific invalid layout before resolver"
        );
    }
}

#[test]
fn r60_desired_malformed_wire_fails_after_exact_dependency() {
    let doc = document("required");
    let mut source = wire("source");
    source[0] = 0;
    let (manifest, asset, calls) = tiny("bad-wire", &doc, &source, None, 166);
    assert_eq!(manifest.unwrap(), [WIRE]);
    assert!(matches!(
        asset,
        Err(AssetError::Invalid(_) | AssetError::Decode(_))
    ));
    assert_eq!(calls, [WIRE]);
}

#[test]
fn r60_prior_unknown_required_stops_before_resolver() {
    let mut doc = document("plain");
    doc["extensionsUsed"] = json!(["KHR_materials_unlit", "TRIA_TEST_unknown"]);
    doc["extensionsRequired"] = json!(["TRIA_TEST_unknown"]);
    let (manifest, asset, calls) = tiny("unknown-required", &doc, &[], Some(&wire("fallback")), 54);
    let expected = AssetError::Unsupported("required extension TRIA_TEST_unknown".into());
    assert_eq!(manifest.unwrap_err(), expected);
    assert_eq!(asset.unwrap_err(), expected);
    assert!(calls.is_empty());
}

#[test]
fn r60_desired_optional_tag_without_physical_fallback_rejected_early() {
    let mut doc = document("optional");
    doc["buffers"][1].as_object_mut().unwrap().remove("uri");
    let (manifest, asset, calls) = tiny("optional-no-physical", &doc, &wire("source"), None, 166);
    assert!(
        matches!(manifest, Err(AssetError::Invalid(_)))
            && matches!(asset, Err(AssetError::Invalid(_)))
            && calls.is_empty(),
        "R60 desired optional-no-physical: invalid absent optional fallback before resolver"
    );
}

const OFFICIAL_OPTIONAL: &[u8] = include_bytes!("../fixtures/r60-khr-meshopt-rc/Optional.gltf");
const OFFICIAL_REQUIRED: &[u8] = include_bytes!("../fixtures/r60-khr-meshopt-rc/Required.gltf");
const OFFICIAL_WIRE: &str = "MeshoptCubeTest.bin";
const OFFICIAL_FALLBACK: &str = "MeshoptCubeTestFallback.bin";
const OFFICIAL_IMAGES: [&str; 10] = [
    "row0.png", "row1.png", "row2.png", "row3.png", "row4.png", "col0.png", "col1.png", "col2.png",
    "col3.png", "col4.png",
];
const OFFICIAL_BUDGET: usize = 41_762;

fn official_bytes(uri: &str) -> Option<&'static [u8]> {
    // Match only the exact literal names in the two pinned source documents.
    match uri {
        "MeshoptCubeTest.bin" => Some(include_bytes!(
            "../fixtures/r60-khr-meshopt-rc/MeshoptCubeTest.bin"
        )),
        "MeshoptCubeTestFallback.bin" => Some(include_bytes!(
            "../fixtures/r60-khr-meshopt-rc/MeshoptCubeTestFallback.bin"
        )),
        "row0.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/row0.png")),
        "row1.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/row1.png")),
        "row2.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/row2.png")),
        "row3.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/row3.png")),
        "row4.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/row4.png")),
        "col0.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/col0.png")),
        "col1.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/col1.png")),
        "col2.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/col2.png")),
        "col3.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/col3.png")),
        "col4.png" => Some(include_bytes!("../fixtures/r60-khr-meshopt-rc/col4.png")),
        _ => None,
    }
}

fn official_names(with_fallback: bool) -> Vec<&'static str> {
    let mut names = vec![OFFICIAL_WIRE];
    if with_fallback {
        names.push(OFFICIAL_FALLBACK);
    }
    names.extend(OFFICIAL_IMAGES);
    names
}

fn official_core_source() -> Vec<u8> {
    // Independently stored uncompressed fallback records. No re-encoding and
    // no invocation of Tria's meshopt decoder to generate these bytes.
    let mut d: Value = serde_json::from_slice(OFFICIAL_OPTIONAL).unwrap();
    let views = d["bufferViews"].as_array_mut().unwrap();
    assert_eq!(views.len(), 99);
    let mut removed = 0;
    for view in views {
        if let Some(ext) = view.get_mut("extensions")
            && ext.as_object_mut().unwrap().remove(KHR).is_some()
        {
            removed += 1;
            if ext.as_object().unwrap().is_empty() {
                view.as_object_mut().unwrap().remove("extensions");
            }
        }
    }
    assert_eq!(removed, 60);
    d["extensionsUsed"]
        .as_array_mut()
        .unwrap()
        .retain(|v| v.as_str() != Some(KHR));
    d["buffers"][1]
        .as_object_mut()
        .unwrap()
        .remove("extensions");
    serde_json::to_vec(&d).unwrap()
}

fn official_shape(asset: &Asset, tag: &str) {
    assert_eq!(asset.meshes.len(), 35);
    assert_eq!(asset.nodes.len(), 35);
    assert_eq!(asset.animations.len(), 1);
    assert_eq!(asset.images.len(), 10);
    let mut vertices = 0;
    let mut indices = 0;
    let mut triangles = 0;
    let mut colors = 0;
    for mesh in &asset.meshes {
        assert_eq!(mesh.primitives.len(), 1);
        let p = &mesh.primitives[0];
        vertices += p.mesh.vertices().len();
        indices += p.mesh.indices().len();
        triangles += p.mesh.triangle_count();
        colors += usize::from(p.mesh.colors().is_some());
    }
    assert_eq!((vertices, indices, triangles, colors), (640, 960, 320, 20));
    for (image, name) in asset.images.iter().zip(OFFICIAL_IMAGES) {
        let tria_assets::Image::Encoded(bytes) = image else {
            panic!("R60 official expected exact encoded image {name}");
        };
        assert_eq!(bytes.as_slice(), official_bytes(name).unwrap());
    }
    let instance = asset.instantiate().unwrap();
    assert_eq!(instance.bindings.len(), 35);
    let clip = asset.animations[0].clip(&instance).unwrap().unwrap();
    assert_eq!(clip.tracks().len(), 5);
    assert_eq!(asset.animations[0].duration, 2.);
    println!(
        "R60 official shape {tag}: 35 meshes/nodes/bindings, 640 vertices, 960 indices, 320 triangles, 20 COLOR_0, 10 images, 5 tracks"
    );
}

fn close<const N: usize>(a: [f32; N], b: [f32; N], tol: f32, label: &str) {
    for (x, y) in a.into_iter().zip(b) {
        assert!((x - y).abs() <= tol, "{label}: {x} vs {y}, tol {tol}");
    }
}

// Actual independent Three r188 bundled meshoptimizer 1.3 decoder:
// module SHA256 09052bd8176290a56cc8fadae456c8a42b62d4d686f3d470aa78b368cf986e47.
// All 60 compressed views decoded in Node; the 12 TRIANGLES views alone
// differ from the authored fallback by cyclic rotations of six faces each.
// Preserve exact decoder-ordered indices for these views; do not sort
// triangle vertices or triangle order. See meshoptimizer v1.3 Index compression.
const OFFICIAL_TRIANGLE_VIEWS: [(usize, usize); 12] = [
    (20, 43),
    (21, 47),
    (22, 51),
    (23, 55),
    (25, 62),
    (26, 66),
    (27, 70),
    (28, 74),
    (30, 81),
    (31, 85),
    (32, 89),
    (33, 93),
];
const OFFICIAL_DECODED_TRIANGLES: [u32; 36] = [
    0, 2, 1, 2, 0, 3, 4, 6, 5, 6, 4, 7, 8, 10, 9, 10, 8, 11, 12, 14, 13, 14, 12, 15, 16, 18,
    17, 18, 16, 19, 20, 22, 21, 22, 20, 23,
];
const OFFICIAL_FALLBACK_TRIANGLES: [u32; 36] = [
    0, 2, 1, 0, 3, 2, 4, 6, 5, 4, 7, 6, 8, 10, 9, 8, 11, 10, 12, 14, 13, 12, 15, 14, 16, 18,
    17, 16, 19, 18, 20, 22, 21, 20, 23, 22,
];

fn official_triangle_codec_views(bytes: &[u8]) -> Vec<(usize, usize)> {
    let d: Value = serde_json::from_slice(bytes).unwrap();
    d["meshes"]
        .as_array()
        .unwrap()
        .iter()
        .enumerate()
        .filter_map(|(mesh, m)| {
            let accessor = usize::try_from(m["primitives"][0]["indices"].as_u64().unwrap()).unwrap();
            let view = usize::try_from(d["accessors"][accessor]["bufferView"].as_u64().unwrap())
                .unwrap();
            (d["bufferViews"][view]["extensions"][KHR]["mode"].as_str() == Some("TRIANGLES"))
                .then_some((mesh, view))
        })
        .collect()
}

fn ordered_cyclic_triangles(a: &[u32], b: &[u32]) -> bool {
    a.len() == b.len()
        && a.len().is_multiple_of(3)
        && a.as_chunks::<3>()
            .0
            .iter()
            .zip(b.as_chunks::<3>().0.iter())
            .all(|(x, y)| {
                (0..3).any(|rotation| (0..3).all(|i| x[i] == y[(i + rotation) % 3]))
            })
}

fn official_equivalent(a: &Asset, b: &Asset, decoded_khr: bool) {
    // The RC allows implementation-level final rounding variation in the
    // normalized filter outputs. Compare integer-scale tolerances in imported
    // attributes, not a visual or physical-GPU parity claim.
    assert_eq!(
        official_triangle_codec_views(OFFICIAL_OPTIONAL),
        OFFICIAL_TRIANGLE_VIEWS
    );
    assert_eq!(
        official_triangle_codec_views(OFFICIAL_REQUIRED),
        OFFICIAL_TRIANGLE_VIEWS
    );
    let faces = [0, 1, 2, 3, 4, 5];
    assert!(ordered_cyclic_triangles(&[2, 0, 1, 4, 5, 3], &faces));
    assert!(!ordered_cyclic_triangles(&[0, 2, 1, 3, 4, 5], &faces));
    assert!(!ordered_cyclic_triangles(&[3, 4, 5, 0, 1, 2], &faces));
    assert!(!ordered_cyclic_triangles(&[0, 1, 6, 3, 4, 5], &faces));
    assert!(!ordered_cyclic_triangles(&[0, 1, 2], &faces));
    assert!(!ordered_cyclic_triangles(&[0, 1], &[0, 1]));

    assert_eq!(a.meshes.len(), b.meshes.len());
    for (mesh, (ma, mb)) in a.meshes.iter().zip(&b.meshes).enumerate() {
        assert_eq!(ma.name, mb.name);
        let pa = &ma.primitives[0];
        let pb = &mb.primitives[0];
        assert_eq!(pa.material, pb.material);
        if OFFICIAL_TRIANGLE_VIEWS.iter().any(|&(id, _)| id == mesh) {
            assert_eq!(pb.mesh.indices(), &OFFICIAL_FALLBACK_TRIANGLES);
            if decoded_khr {
                assert_eq!(
                    pa.mesh.indices(),
                    &OFFICIAL_DECODED_TRIANGLES,
                    "official upstream decoder order for mesh {mesh}"
                );
                assert!(
                    ordered_cyclic_triangles(pa.mesh.indices(), pb.mesh.indices()),
                    "official fallback must preserve triangle ordinal and orientation for mesh {mesh}"
                );
            } else {
                assert_eq!(pa.mesh.indices(), pb.mesh.indices());
            }
        } else {
            assert_eq!(pa.mesh.indices(), pb.mesh.indices());
        }
        assert_eq!(pa.mesh.vertices().len(), pb.mesh.vertices().len());
        for (va, vb) in pa.mesh.vertices().iter().zip(pb.mesh.vertices()) {
            close(
                va.position.to_array(),
                vb.position.to_array(),
                1e-5,
                "position",
            );
            close(va.normal.to_array(), vb.normal.to_array(), 0.02, "normal");
            assert_eq!(va.uv, vb.uv);
        }
        match (pa.mesh.colors(), pb.mesh.colors()) {
            (Some(ca), Some(cb)) => {
                assert_eq!(ca.len(), cb.len());
                for (&x, &y) in ca.iter().zip(cb) {
                    close(x, y, 1.01 / 255., "color");
                }
            }
            (None, None) => {}
            _ => panic!("R60 official COLOR_0 presence differs"),
        }
    }
    for (na, nb) in a.nodes.iter().zip(&b.nodes) {
        assert_eq!(na.name, nb.name);
        assert_eq!(na.mesh, nb.mesh);
        assert_eq!(na.children, nb.children);
        assert_eq!(na.transform, nb.transform);
    }
    let ia = a.instantiate().unwrap();
    let ib = b.instantiate().unwrap();
    let ca = a.animations[0].clip(&ia).unwrap().unwrap();
    let cb = b.animations[0].clip(&ib).unwrap().unwrap();
    assert_eq!(ca.tracks().len(), cb.tracks().len());
    // Live NodeId values are process-local and never shared across scenes.
    // Compare each target through its own instance's authored source ordinal.
    let expected_sources = [14_usize, 19, 24, 29, 34];
    assert_eq!(ca.tracks().len(), expected_sources.len());
    for ((ta, tb), source_node) in ca.tracks().iter().zip(cb.tracks()).zip(expected_sources) {
        let source_a = ia.nodes.iter().position(|id| *id == Some(ta.target()));
        let source_b = ib.nodes.iter().position(|id| *id == Some(tb.target()));
        assert_eq!(source_a, Some(source_node));
        assert_eq!(source_b, Some(source_node));
        assert_eq!(ta.property(), tb.property());
        assert_eq!(ta.interpolation(), tb.interpolation());
        assert_eq!(ta.times(), tb.times());
        assert_eq!(ta.values().len(), tb.values().len());
        for (&x, &y) in ta.values().iter().zip(tb.values()) {
            let dot: f32 = x.iter().zip(y).map(|(&a, b)| a * b).sum();
            let sign = if dot < 0. { -1. } else { 1. };
            close(x, y.map(|q| q * sign), 0.000_2, "rotation key");
        }
    }
}

fn official_core() -> Asset {
    let bytes = official_core_source();
    let (manifest, asset, calls) =
        printed_probe("official-core", &bytes, OFFICIAL_BUDGET, official_bytes);
    let asset = asset.expect("official independent core fallback must load");
    assert_eq!(manifest.unwrap(), official_names(true));
    assert_eq!(calls, official_names(true));
    official_shape(&asset, "core");
    assert!(!has_khr_warning(&asset));
    asset
}

#[test]
fn r60_official_prior_optional_and_core_fallback() {
    let core = official_core();
    let (manifest, asset, calls) = printed_probe(
        "official-optional",
        OFFICIAL_OPTIONAL,
        OFFICIAL_BUDGET,
        official_bytes,
    );
    let asset = asset.expect("official optional fallback must remain usable");
    official_shape(&asset, "optional");
    let ignored = has_khr_warning(&asset);
    official_equivalent(&asset, &core, !ignored);
    assert_eq!(manifest.unwrap(), official_names(ignored));
    assert_eq!(calls, official_names(ignored));
    println!("R60 official optional comparison: attributes/tracks; ignored={ignored}");
}

#[test]
fn r60_official_desired_required_compressed_equivalent() {
    let core = official_core();
    let (manifest, asset, calls) = printed_probe(
        "official-required",
        OFFICIAL_REQUIRED,
        OFFICIAL_BUDGET,
        |uri| {
            if uri == OFFICIAL_FALLBACK {
                return None;
            }
            official_bytes(uri)
        },
    );
    let asset = asset.unwrap_or_else(|e| panic!("R60 desired official-required: {e:?}"));
    assert_eq!(manifest.unwrap(), official_names(false));
    assert_eq!(calls, official_names(false));
    official_shape(&asset, "required");
    official_equivalent(&asset, &core, true);
    assert!(!has_khr_warning(&asset));
    println!("R60 official required comparison: attributes/tracks; no fallback fetch");
}

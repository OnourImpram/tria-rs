//! Omitted glTF primitive materials mean the glTF material with no properties.
//! Preserve the generic source Asset/OBJ policy and compare format-aware
//! JSON, GLB and parsed-glTF adoption against explicit authored controls.
#![cfg(feature = "assets")]

use tria::{
    assets::{self, AlphaMode, Asset, Limits, ParsedGltf},
    export::GlbExport,
    geometry::Ray,
    prelude::*,
};

#[derive(Clone, Copy, Debug)]
enum Authored {
    Omitted,
    Empty,
    ExplicitOne,
    NativeLike,
    Nondefault,
}

const TEMPLATE: &str = r#"{"asset":{"version":"2.0"},"buffers":[{@URI@"byteLength":72}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":36,"target":34962},{"buffer":0,"byteOffset":36,"byteLength":36,"target":34962}],"accessors":[{"bufferView":0,"componentType":5126,"count":3,"type":"VEC3","min":[-0.75,-0.75,0.25],"max":[0.75,0.75,0.25]},{"bufferView":1,"componentType":5126,"count":3,"type":"VEC3"}]@MATERIALS@,"meshes":[{"primitives":[{"attributes":{"POSITION":0,"NORMAL":1}@ASSIGN@}]}],"nodes":[{"mesh":0,"name":"DefaultTriangle"}],"scenes":[{"nodes":[0]}],"scene":0}"#;

const GLTF_DEFAULT: [f32; 2] = [1., 1.];
const NATIVE_DEFAULT: [f32; 2] = [0., 0.55];
const NONDEFAULT: [f32; 2] = [0.25, 0.75];

fn document(kind: Authored, external: bool) -> String {
    let (materials, assignment) = match kind {
        Authored::Omitted => ("", ""),
        Authored::Empty => (r#","materials":[{}]"#, r#","material":0"#),
        Authored::ExplicitOne => (
            r#","materials":[{"pbrMetallicRoughness":{"metallicFactor":1,"roughnessFactor":1}}]"#,
            r#","material":0"#,
        ),
        Authored::NativeLike => (
            r#","materials":[{"pbrMetallicRoughness":{"metallicFactor":0,"roughnessFactor":0.55}}]"#,
            r#","material":0"#,
        ),
        Authored::Nondefault => (
            r#","materials":[{"pbrMetallicRoughness":{"metallicFactor":0.25,"roughnessFactor":0.75}}]"#,
            r#","material":0"#,
        ),
    };
    TEMPLATE
        .replace("@URI@", if external { r#""uri":"mesh.bin","# } else { "" })
        .replace("@MATERIALS@", materials)
        .replace("@ASSIGN@", assignment)
}

fn geometry() -> Vec<u8> {
    [
        -0.75_f32, -0.75, 0.25, 0.75, -0.75, 0.25, 0., 0.75, 0.25, 0., 0., 1., 0., 0., 1., 0., 0.,
        1.,
    ]
    .into_iter()
    .flat_map(f32::to_le_bytes)
    .collect()
}

fn glb(kind: Authored) -> Vec<u8> {
    let mut json = document(kind, false).into_bytes();
    json.resize(json.len().next_multiple_of(4), b' ');
    let bin = geometry();
    assert_eq!(bin.len(), 72);
    let mut out = b"glTF".to_vec();
    out.extend(2_u32.to_le_bytes());
    out.extend(((28 + json.len() + bin.len()) as u32).to_le_bytes());
    out.extend((json.len() as u32).to_le_bytes());
    out.extend(b"JSON");
    out.extend(json);
    out.extend((bin.len() as u32).to_le_bytes());
    out.extend(b"BIN\0");
    out.extend(bin);
    out
}

fn json_import(kind: Authored) -> Imported {
    let json = document(kind, true);
    let wire = geometry();
    let mut called = Vec::new();
    let model = Imported::gltf(&json, |uri| {
        called.push(uri.to_owned());
        (uri == "mesh.bin").then(|| wire.clone())
    })
    .unwrap();
    assert_eq!(called, ["mesh.bin"]);
    model
}

fn parsed_glb(kind: Authored) -> ParsedGltf {
    let bytes = glb(kind);
    let parsed = assets::load_gltf_with_sampler_filters(&bytes, Limits::default(), |uri| {
        panic!("standalone GLB unexpectedly resolved {uri}")
    })
    .unwrap();
    assert!(parsed.texture_filters().is_empty());
    parsed
}

fn source_json(kind: Authored) -> Asset {
    let json = document(kind, true);
    let wire = geometry();
    let mut called = Vec::new();
    let source = assets::load_gltf_with(json.as_bytes(), Limits::default(), |uri| {
        called.push(uri.to_owned());
        (uri == "mesh.bin").then_some(wire.as_slice())
    })
    .unwrap();
    assert_eq!(called, ["mesh.bin"]);
    source
}

fn assert_source_geometry(asset: &Asset) {
    assert_eq!(asset.meshes.len(), 1);
    let mut mesh_nodes = asset.nodes.iter().filter(|node| node.mesh.is_some());
    let node = mesh_nodes.next().unwrap();
    assert!(mesh_nodes.next().is_none(), "one geometry-bearing node");
    assert_eq!(node.name, "DefaultTriangle");
    assert_eq!(node.mesh, Some(0));
    let p = &asset.meshes[0].primitives[0];
    assert_eq!(p.mesh.vertices().len(), 3);
    assert_eq!(p.mesh.triangle_count(), 1);
    assert_eq!(p.mesh.vertices()[0].position, Vec3::new(-0.75, -0.75, 0.25));
    assert!(p.mesh.vertices().iter().all(|v| v.normal == Vec3::Z));
}

fn source_pair(asset: &Asset) -> [f32; 2] {
    let index = asset.meshes[0].primitives[0].material.unwrap();
    let material = &asset.materials[index];
    assert_eq!(material.base_color, [1.; 4]);
    assert_eq!(material.alpha_mode, AlphaMode::Opaque);
    assert!(!material.double_sided);
    assert!(!material.unlit);
    [material.metallic, material.roughness]
}

fn frame(model: &Imported) -> Frame {
    let mut frame = model.stage.frame(Mat4::IDENTITY, Vec3::Z * 2.).unwrap();
    frame.clear = [0., 0., 0., 0.];
    frame.ambient = [0.; 3];
    frame.sun.direction = Vec3::Z;
    frame.sun.color = [1.; 3];
    frame.post_process.tone_map = ToneMapMode::Linear;
    assert_eq!(frame.draws.len(), 1);
    assert_eq!(frame.draws[0].mesh.vertices().len(), 3);
    assert_eq!(frame.draws[0].mesh.triangle_count(), 1);
    assert_eq!(
        frame
            .pick(Ray::new(Vec3::Z * 2., -Vec3::Z).unwrap())
            .unwrap()
            .node,
        frame.draws[0].node
    );
    assert_eq!(
        model.stage.scene.node(frame.draws[0].node).unwrap().name(),
        "DefaultTriangle"
    );
    frame
}

fn pair(model: &Imported) -> [f32; 2] {
    let f = frame(model);
    let material = &f.draws[0].material;
    assert_eq!(material.base_color, [1.; 4]);
    assert!(!material.transparent());
    assert!(!material.unlit);
    assert!(material.alpha_cutoff.is_none());
    assert!(!material.double_sided);
    [material.metallic, material.roughness]
}

fn picture(model: &Imported) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(81, 63).unwrap();
    image.render(&frame(model)).unwrap();
    let i = 31 * 81 + 40;
    assert!(image.depth()[i] < 1., "center must cover the triangle");
    assert_eq!(image.pixels()[i][3], 255, "opaque center must be painted");
    image
}

fn exported(model: &Imported) -> Asset {
    let bytes = GlbExport::new(&model.stage).to_bytes().unwrap();
    let back = assets::load_glb(&bytes).unwrap();
    assert_source_geometry(&back);
    back
}

#[test]
fn r38_gltf_default_material_legacy_asset_and_obj_defaults_unchanged() {
    let source = source_json(Authored::Omitted);
    let binary = assets::load_glb(&glb(Authored::Omitted)).unwrap();
    let parsed = parsed_glb(Authored::Omitted);
    // glTF material indices are resolved by the existing loader: one
    // implicit glTF default is appended for material-less primitives.
    for asset in [&source, &binary, parsed.asset()] {
        assert_source_geometry(asset);
        assert_eq!(asset.nodes.len(), 1);
        assert_eq!(asset.materials.len(), 1);
        assert_eq!(asset.meshes[0].primitives[0].material, Some(0));
        assert_eq!(source_pair(asset), GLTF_DEFAULT);
        assert_eq!(pair(&Imported::from_asset(asset).unwrap()), GLTF_DEFAULT);
    }
    // A genuinely unspecified generic Asset material, here from OBJ,
    // still uses the native fallback. Do not change the OBJ/native policy.
    const OBJ: &str = "o DefaultTriangle\nv -0.75 -0.75 0.25\nv 0.75 -0.75 0.25\nv 0 0.75 0.25\nvn 0 0 1\nf 1//1 2//1 3//1\n";
    let obj_source = assets::load_obj(OBJ).unwrap();
    assert_source_geometry(&obj_source);
    assert!(obj_source.materials.is_empty());
    assert!(obj_source.meshes[0].primitives[0].material.is_none());
    assert_eq!(
        pair(&Imported::from_asset(&obj_source).unwrap()),
        NATIVE_DEFAULT
    );
    assert_eq!(pair(&Imported::obj(OBJ).unwrap()), NATIVE_DEFAULT);
}

#[test]
fn r38_gltf_default_material_explicit_empty_and_nondefault_controls() {
    for (kind, want) in [
        (Authored::Empty, GLTF_DEFAULT),
        (Authored::ExplicitOne, GLTF_DEFAULT),
        (Authored::NativeLike, NATIVE_DEFAULT),
        (Authored::Nondefault, NONDEFAULT),
    ] {
        let source = source_json(kind);
        assert_source_geometry(&source);
        assert_eq!(source_pair(&source), want, "{kind:?}");
        assert_eq!(pair(&json_import(kind)), want, "{kind:?}");
        assert_eq!(pair(&Imported::glb(&glb(kind)).unwrap()), want, "{kind:?}");
        assert_eq!(
            pair(&Imported::from_parsed_gltf(&parsed_glb(kind)).unwrap()),
            want,
            "{kind:?}"
        );
    }
}

#[test]
fn r38_gltf_default_material_explicit_pbr_frame_and_export_control() {
    let explicit = json_import(Authored::Empty);
    let numeric = json_import(Authored::ExplicitOne);
    let legacy_like = json_import(Authored::NativeLike);
    let reference = picture(&explicit);
    assert_eq!(reference.pixels(), picture(&numeric).pixels());
    assert_ne!(
        reference.pixels(),
        picture(&legacy_like).pixels(),
        "actual PBR witness must distinguish the two factor pairs"
    );
    let back = exported(&explicit);
    assert_eq!(source_pair(&back), GLTF_DEFAULT);
    let reimport = Imported::from_asset(&back).unwrap();
    assert_eq!(reference.pixels(), picture(&reimport).pixels());
}

#[test]
fn r38_gltf_default_material_json_omission_matches_empty() {
    let actual = json_import(Authored::Omitted);
    let reference = json_import(Authored::Empty);
    assert_eq!(pair(&reference), GLTF_DEFAULT);
    assert_eq!(
        pair(&actual),
        pair(&reference),
        "JSON glTF omitted material used native defaults"
    );
}

#[test]
fn r38_gltf_default_material_glb_omission_matches_empty() {
    let actual = Imported::glb(&glb(Authored::Omitted)).unwrap();
    let reference = Imported::glb(&glb(Authored::Empty)).unwrap();
    assert_eq!(pair(&reference), GLTF_DEFAULT);
    assert_eq!(
        pair(&actual),
        pair(&reference),
        "GLB omitted material used native defaults"
    );
}

#[test]
fn r38_gltf_default_material_parsed_omission_matches_empty() {
    let actual = Imported::from_parsed_gltf(&parsed_glb(Authored::Omitted)).unwrap();
    let reference = Imported::from_parsed_gltf(&parsed_glb(Authored::Empty)).unwrap();
    assert_eq!(pair(&reference), GLTF_DEFAULT);
    assert_eq!(
        pair(&actual),
        pair(&reference),
        "filter-aware parsed glTF omitted material used native defaults"
    );
}

#[test]
fn r38_gltf_default_material_omitted_pbr_frame_matches_empty() {
    let actual = picture(&json_import(Authored::Omitted));
    let reference = picture(&json_import(Authored::Empty));
    assert_eq!(
        actual.depth(),
        reference.depth(),
        "same geometry depth control"
    );
    if let Some(i) = actual
        .pixels()
        .iter()
        .zip(reference.pixels())
        .position(|(a, b)| a != b)
    {
        assert!(
            actual.depth()[i] < 1. && reference.depth()[i] < 1.,
            "differing pixel must cover the same geometry"
        );
        assert_eq!(actual.pixels()[i][3], 255);
        assert_eq!(reference.pixels()[i][3], 255);
        panic!(
            "glTF implicit material changed covered CPU PBR frame at pixel {i}; omitted {:?}; empty {:?}",
            actual.pixels()[i],
            reference.pixels()[i]
        );
    }
}

#[test]
fn r38_gltf_default_material_omitted_export_matches_empty() {
    let actual = exported(&json_import(Authored::Omitted));
    let reference = exported(&json_import(Authored::Empty));
    assert_eq!(source_pair(&reference), GLTF_DEFAULT);
    assert_eq!(
        source_pair(&actual),
        source_pair(&reference),
        "glTF implicit material became incorrect authored GLB factors"
    );
    assert_eq!(
        picture(&Imported::from_asset(&actual).unwrap()).pixels(),
        picture(&Imported::from_asset(&reference).unwrap()).pixels()
    );
}

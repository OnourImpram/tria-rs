//! Self-authored OBJ RGB(A) fidelity through the native rendering mesh and GLB.
//! RGB is the documented extension; imported alpha is checked as vertex data,
//! not as a claim about OBJ alpha blending or original OBJ writer capabilities.
#![cfg(feature = "assets")]

use tria::{
    assets::{Asset, AssetError, Limits, Primitive, load_glb, load_obj, load_obj_with},
    export::GlbExport,
    prelude::*,
};

const MIXED: &str = r#"o Chromatic
v -0.5 -0.5 0 1 0 0
v 0.5 -0.5 0 0.5 0.25 1 0.4
v 0.5 0.5 0
v -0.5 0.5 0 0 1 0
vt 0 0
vt 1 0
vt 1 1
vt 0 1
vt 0.25 0.25
vn 0 0 1
s 1
f 1/1/1 2/2/1 3/3/1
f 1/5/1 3/3/1 4/4/1
g Plain
v 2 0 0
v 3 0 0
v 2 1 0
f 5//1 6//1 7//1
"#;
const RED: &str = r#"o Red
v -0.5 -0.5 0 1 0 0
v 0.5 -0.5 0 1 0 0
v 0 0.5 0 1 0 0
vn 0 0 1
f 1//1 2//1 3//1
"#;
const PLAIN: &str = r#"o Plain
v -0.5 -0.5 0
v 0.5 -0.5 0
v 0 0.5 0
vn 0 0 1
f 1//1 2//1 3//1
"#;
const MIXED_COLORS: [[f32; 4]; 5] = [
    [1., 0., 0., 1.],
    [0.21404114, 0.05087609, 1., 0.4],
    [1.; 4],
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
];
const RED_COLOR: [f32; 4] = [1., 0., 0., 1.];
const RED_PIXEL: [u8; 4] = [255, 0, 0, 255];

fn source_primitive<'a>(asset: &'a Asset, name: &str) -> &'a Primitive {
    let source = asset.nodes.iter().find(|n| n.name == name).unwrap();
    let mesh = &asset.meshes[source.mesh.unwrap()];
    assert_eq!(mesh.primitives.len(), 1, "one primitive for {name}");
    &mesh.primitives[0]
}

fn stage_node(model: &Imported, name: &str) -> NodeId {
    let nodes: Vec<_> = model
        .nodes
        .iter()
        .flatten()
        .copied()
        .filter(|&id| model.stage.scene.node(id).unwrap().name() == name)
        .collect();
    assert_eq!(nodes.len(), 1, "one source node named {name}");
    nodes[0]
}

fn stage_mesh<'a>(model: &'a Imported, name: &str) -> &'a MeshData {
    let node = stage_node(model, name);
    let bindings = model.stage.node_bindings(node);
    assert_eq!(bindings.len(), 1);
    model.stage.meshes.get(bindings[0].mesh).unwrap().as_ref()
}

fn assert_mixed_colors(colors: &[[f32; 4]]) {
    assert_eq!(colors.len(), MIXED_COLORS.len());
    for (got, expected) in colors.iter().flatten().zip(MIXED_COLORS.iter().flatten()) {
        assert!(
            (got - expected).abs() < 1e-6,
            "linear RGB(A) and white fill differ: {colors:?}"
        );
    }
}

fn assert_mixed_geometry(mesh: &MeshData) {
    assert_eq!(mesh.triangle_count(), 2);
    let vertices = mesh.vertices();
    assert_eq!(vertices.len(), 5, "one duplicated UV seam vertex");
    assert_eq!(vertices[0].position, Vec3::new(-0.5, -0.5, 0.));
    assert_eq!(vertices[0].position, vertices[3].position);
    assert_eq!(vertices[0].uv, [0., 1.]);
    assert_eq!(vertices[3].uv, [0.25, 0.75]);
    assert!(vertices.iter().all(|v| v.normal == Vec3::Z));
}

fn legacy_mixed() -> Asset {
    let asset = load_obj(MIXED).expect("valid independent colored OBJ");
    assert_eq!(asset.meshes.len(), 2);
    let colored = source_primitive(&asset, "Chromatic");
    let plain = source_primitive(&asset, "Plain");
    assert_mixed_geometry(&colored.mesh);
    assert_mixed_colors(colored.colors.as_deref().expect("legacy RGB(A) sidecar"));
    assert_eq!(plain.mesh.triangle_count(), 1);
    assert_eq!(plain.mesh.vertices().len(), 3);
    assert!(plain.colors.is_none());
    assert!(plain.mesh.colors().is_none());
    asset
}

fn glb_json(bytes: &[u8]) -> &str {
    assert_eq!(&bytes[..4], b"glTF");
    assert_eq!(&bytes[16..20], b"JSON");
    let len = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
    std::str::from_utf8(&bytes[20..20 + len]).unwrap()
}

fn controlled_red(explicit_color: bool) -> Imported {
    let mut model = Imported::obj(RED).expect("valid independent red OBJ");
    let node = stage_node(&model, "Red");
    let binding = model.stage.node_bindings(node)[0];
    if explicit_color {
        // Positive reference: explicitly author the same color in the native
        // render mesh, independent of whether the OBJ loader retained it.
        let mut mesh = model
            .stage
            .meshes
            .get(binding.mesh)
            .unwrap()
            .as_ref()
            .clone();
        mesh.set_colors(Some(vec![RED_COLOR; mesh.vertices().len()]))
            .unwrap();
        model.stage.meshes.replace(binding.mesh, mesh).unwrap();
    }
    model
        .stage
        .materials
        .replace(
            binding.material,
            Material {
                base_color: [1.; 4],
                unlit: true,
                ..Default::default()
            },
        )
        .unwrap();
    model.stage.post_process.tone_map = ToneMapMode::Linear;
    model
}

fn picture(stage: &Stage) -> Vec<[u8; 4]> {
    let camera =
        PerspectiveCamera::new(Vec3::Z * 2.5, Vec3::ZERO, Vec3::Y, 0.8, 1., 0.1, 50.).unwrap();
    let frame = stage
        .frame(camera.view_projection_matrix().unwrap(), camera.eye())
        .unwrap();
    assert_eq!(frame.draws.len(), 1, "one actual rendered triangle");
    assert_eq!(frame.draws[0].mesh.triangle_count(), 1);
    let mut image = SoftwareFramebuffer::new(64, 64).unwrap();
    image.render(&frame).unwrap();
    assert!(
        image.depth()[32 * 64 + 32] < 1.,
        "center must cover the triangle"
    );
    image.pixels().to_vec()
}

#[test]
fn r37_obj_color_legacy_sidecar_geometry_and_budgets_are_preserved() {
    assert_eq!(MIXED.len(), 234);
    let _ = legacy_mixed();
    let exact = Limits {
        max_vertices: 8,
        max_indices: 9,
        max_entries: 2,
        max_file_bytes: MIXED.len(),
        ..Limits::default()
    };
    let model = load_obj_with(MIXED, exact, |uri| panic!("no sidecar {uri}")).unwrap();
    assert_mixed_geometry(&source_primitive(&model, "Chromatic").mesh);
    assert_mixed_colors(
        source_primitive(&model, "Chromatic")
            .colors
            .as_deref()
            .unwrap(),
    );
    for (limits, error) in [
        (
            Limits {
                max_vertices: 7,
                ..exact
            },
            AssetError::Limit("vertices"),
        ),
        (
            Limits {
                max_indices: 8,
                ..exact
            },
            AssetError::Limit("triangle indices"),
        ),
        (
            Limits {
                max_entries: 1,
                ..exact
            },
            AssetError::Limit("OBJ batches"),
        ),
        (
            Limits {
                max_file_bytes: MIXED.len() - 1,
                ..exact
            },
            AssetError::Limit("OBJ bytes"),
        ),
    ] {
        assert_eq!(
            load_obj_with(MIXED, limits, |uri| panic!("rejected OBJ resolved {uri}")).unwrap_err(),
            error
        );
    }
}

#[test]
fn r37_obj_color_explicit_native_mesh_renders_and_exports_control() {
    assert_eq!(RED.len(), 87);
    let model = controlled_red(true);
    assert_eq!(
        stage_mesh(&model, "Red").colors(),
        Some(&[RED_COLOR; 3][..])
    );
    let pixels = picture(&model.stage);
    assert_eq!(pixels[32 * 64 + 32], RED_PIXEL);
    let bytes = GlbExport::new(&model.stage).to_bytes().unwrap();
    assert!(glb_json(&bytes).contains(r#""COLOR_0""#));
    let back = load_glb(&bytes).unwrap();
    assert_eq!(
        source_primitive(&back, "Red").mesh.colors(),
        Some(&[RED_COLOR; 3][..])
    );
}

#[test]
fn r37_obj_color_fully_uncolored_absence_survives_import_and_export() {
    assert_eq!(PLAIN.len(), 71);
    let parsed = load_obj(PLAIN).unwrap();
    let primitive = source_primitive(&parsed, "Plain");
    assert!(primitive.colors.is_none());
    assert!(primitive.mesh.colors().is_none());
    let model = Imported::obj(PLAIN).unwrap();
    assert!(stage_mesh(&model, "Plain").colors().is_none());
    let bytes = GlbExport::new(&model.stage).to_bytes().unwrap();
    assert!(!glb_json(&bytes).contains(r#""COLOR_0""#));
    assert!(
        source_primitive(&load_glb(&bytes).unwrap(), "Plain")
            .mesh
            .colors()
            .is_none()
    );
}

#[test]
fn r37_obj_color_mesh_stream_matches_legacy_sidecar_at_seams() {
    let asset = legacy_mixed();
    let colored = source_primitive(&asset, "Chromatic");
    assert_eq!(
        colored.mesh.colors(),
        colored.colors.as_deref(),
        "OBJ batch lost decoded vertex colors from MeshData"
    );
}

#[test]
fn r37_obj_color_facade_stage_preserves_linear_rgba_and_white_fill() {
    let asset = legacy_mixed();
    let expected = source_primitive(&asset, "Chromatic")
        .colors
        .as_deref()
        .unwrap();
    for model in [
        Imported::obj(MIXED).unwrap(),
        Imported::from_asset(&asset).unwrap(),
    ] {
        let colored = stage_mesh(&model, "Chromatic");
        assert_mixed_geometry(colored);
        assert!(stage_mesh(&model, "Plain").colors().is_none());
        assert_eq!(
            colored.colors(),
            Some(expected),
            "OBJ facade stage lost parsed RGB(A) vertex stream"
        );
    }
}

#[test]
fn r37_obj_color_unlit_cpu_frame_matches_explicit_native_reference() {
    let manual = picture(&controlled_red(true).stage);
    assert_eq!(manual[32 * 64 + 32], RED_PIXEL);
    let imported = picture(&controlled_red(false).stage);
    assert_eq!(
        imported[32 * 64 + 32],
        RED_PIXEL,
        "OBJ vertex colors lost at actual CPU center"
    );
    assert_eq!(
        imported, manual,
        "same imported geometry and explicit color reference"
    );
}

#[test]
fn r37_obj_color_glb_roundtrip_preserves_linear_rgba() {
    let asset = legacy_mixed();
    let expected = source_primitive(&asset, "Chromatic")
        .colors
        .as_deref()
        .unwrap();
    let model = Imported::obj(MIXED).expect("colored OBJ import");
    let bytes = GlbExport::new(&model.stage).to_bytes().unwrap();
    assert!(
        glb_json(&bytes).contains(r#""COLOR_0""#),
        "OBJ to GLB lost authored COLOR_0"
    );
    let back = load_glb(&bytes).expect("valid exported GLB");
    let colored = source_primitive(&back, "Chromatic");
    assert_mixed_geometry(&colored.mesh);
    assert_eq!(colored.mesh.colors(), Some(expected));
    assert_eq!(colored.colors.as_deref(), Some(expected));
    assert!(source_primitive(&back, "Plain").mesh.colors().is_none());
    assert!(source_primitive(&back, "Plain").colors.is_none());
}

#[test]
fn r37_obj_color_native_obj_writer_reimport_preserves_render_rgb() {
    let mut mesh = MeshData::plane(1., 1.).unwrap();
    // The existing OBJ writer emits RGB only. Do not invent an alpha
    // export contract for it; GLB RGBA is tested independently.
    let color = [0.2, 0.5, 0.05, 1.];
    mesh.set_colors(Some(vec![color; mesh.vertices().len()]))
        .unwrap();
    let source = tria::geometry::to_obj(&mesh).unwrap();
    let back = load_obj(&source).unwrap();
    let primitive = &back.meshes[0].primitives[0];
    let sidecar = primitive.colors.as_deref().unwrap();
    for got in sidecar {
        for (a, b) in got.iter().zip(color) {
            assert!((a - b).abs() < 1e-5, "legacy OBJ RGB writer control");
        }
    }
    assert_eq!(
        primitive.mesh.colors(),
        Some(sidecar),
        "native OBJ writer reimport lost colors from render mesh"
    );
}

#[test]
fn r37_obj_color_late_first_color_and_next_material_batch_reset() {
    // The first and third corners have no authored color. The following
    // material batch of the same mesh must not inherit a color stream.
    const SOURCE: &str = r#"o MaterialBatches
v -0.5 -0.5 0
v 0.5 -0.5 0 0.5 0.25 1 0.4
v 0 0.5 0
v 2 0 0
v 3 0 0
v 2 1 0
vn 0 0 1
usemtl Painted
f 1//1 2//1 3//1
usemtl Bare
f 4//1 5//1 6//1
"#;
    let asset = load_obj(SOURCE).unwrap();
    assert_eq!(asset.meshes.len(), 1);
    let primitives = &asset.meshes[0].primitives;
    assert_eq!(primitives.len(), 2);
    assert!(primitives.iter().all(|p| p.material.is_some()));
    assert_ne!(primitives[0].material, primitives[1].material);
    assert!(primitives.iter().all(|p| p.mesh.vertices().len() == 3));
    let expected = [[1.; 4], MIXED_COLORS[1], [1.; 4]];
    assert_eq!(primitives[0].colors.as_deref(), Some(&expected[..]));
    assert_eq!(primitives[0].mesh.colors(), Some(&expected[..]));
    assert!(primitives[1].colors.is_none());
    assert!(primitives[1].mesh.colors().is_none());
}

//! Same-object OBJ smoothing is independent of material batching.
//! Self-authored geometry; keep the existing area-weighted same-batch reference.
#![cfg(feature = "assets")]

use tria::{
    assets::{Asset, AssetError, Limits, Mesh, load_glb, load_obj_with},
    export::GlbExport,
    prelude::*,
};

const SPLIT: &str = "mtllib wedge.mtl\no Wedge\nv 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\ns 7\nusemtl A\nf 1 2 3\nusemtl B\nf 2 1 4\n";
const UNSPLIT: &str = "mtllib wedge.mtl\no Wedge\nv 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\ns 7\nusemtl A\nf 1 2 3\nf 2 1 4\n";
const MTL: &[u8] = b"newmtl A\nKd 0.8 0.3 0.2\nnewmtl B\nKd 0.2 0.3 0.8\n";
const A: [f32; 4] = [0.8, 0.3, 0.2, 1.];
const B: [f32; 4] = [0.2, 0.3, 0.8, 1.];
const HARD: [[f32; 3]; 4] = [[0., 0., 1.], [0., 0., 1.], [0., 1., 0.], [0., 1., 0.]];

fn parse(source: &str, limits: Limits) -> (Result<Asset, AssetError>, Vec<String>) {
    let mut resolved = Vec::new();
    let asset = load_obj_with(source, limits, |uri| {
        resolved.push(uri.to_owned());
        (uri == "wedge.mtl").then_some(MTL)
    });
    (asset, resolved)
}

fn parsed(source: &str) -> Asset {
    let (asset, resolved) = parse(source, Limits::default());
    assert_eq!(resolved, ["wedge.mtl"]);
    let asset = asset.expect("self-authored OBJ and literal MTL must load");
    assert!(asset.warnings.is_empty());
    assert_eq!(asset.materials.len(), 2);
    assert_eq!(asset.materials[0].name, "A");
    assert_eq!(asset.materials[1].name, "B");
    assert_eq!(asset.materials[0].base_color, A);
    assert_eq!(asset.materials[1].base_color, B);
    asset
}

fn wedge(asset: &Asset) -> &Mesh {
    let node = asset.nodes.iter().find(|n| n.name == "Wedge").unwrap();
    &asset.meshes[node.mesh.unwrap()]
}

fn assert_face(mesh: &MeshData, positions: [Vec3; 3]) {
    assert_eq!(mesh.triangle_count(), 1);
    assert_eq!(mesh.vertices().len(), 3);
    assert_eq!(mesh.indices(), &[0, 1, 2]);
    for (vertex, position) in mesh.vertices().iter().zip(positions) {
        assert_eq!(vertex.position, position);
    }
}

fn normal_at(mesh: &MeshData, position: Vec3) -> [f32; 3] {
    let mut matches = mesh.vertices().iter().filter(|v| v.position == position);
    let normal = matches.next().unwrap().normal.to_array();
    assert!(
        matches.next().is_none(),
        "one vertex at a position per fixture primitive"
    );
    normal
}

fn close(a: [f32; 3], b: [f32; 3]) -> bool {
    a.into_iter().zip(b).all(|(x, y)| (x - y).abs() < 1e-6)
}

fn reference() -> [[f32; 3]; 4] {
    let asset = parsed(UNSPLIT);
    assert_eq!(asset.meshes.len(), 1);
    let primitives = &wedge(&asset).primitives;
    assert_eq!(primitives.len(), 1);
    assert_eq!(primitives[0].material, Some(0));
    let mesh = &primitives[0].mesh;
    assert_eq!(mesh.triangle_count(), 2);
    assert_eq!(mesh.vertices().len(), 4);
    assert_eq!(mesh.indices(), &[0, 1, 2, 1, 0, 3]);
    let n0 = normal_at(mesh, Vec3::ZERO);
    let n1 = normal_at(mesh, Vec3::X);
    let analytic = [
        0.,
        std::f32::consts::FRAC_1_SQRT_2,
        std::f32::consts::FRAC_1_SQRT_2,
    ];
    assert!(close(n0, analytic) && close(n1, analytic));
    assert_eq!(normal_at(mesh, Vec3::Y), [0., 0., 1.]);
    assert_eq!(normal_at(mesh, Vec3::Z), [0., 1., 0.]);
    [n0, n1, n0, n1]
}

fn pair(asset: &Asset, second_material: usize) -> [&MeshData; 2] {
    assert_eq!(asset.meshes.len(), 1);
    let p = &wedge(asset).primitives;
    assert_eq!(p.len(), 2);
    assert_eq!(p[0].material, Some(0));
    assert_eq!(p[1].material, Some(second_material));
    assert_eq!(asset.materials[0].base_color, A);
    assert_eq!(
        asset.materials[second_material].base_color,
        if second_material == 0 { A } else { B }
    );
    [&p[0].mesh, &p[1].mesh]
}

fn shared(meshes: [&MeshData; 2]) -> [[f32; 3]; 4] {
    assert_face(meshes[0], [Vec3::ZERO, Vec3::X, Vec3::Y]);
    assert_face(meshes[1], [Vec3::X, Vec3::ZERO, Vec3::Z]);
    assert_eq!(normal_at(meshes[0], Vec3::Y), [0., 0., 1.]);
    assert_eq!(normal_at(meshes[1], Vec3::Z), [0., 1., 0.]);
    [
        normal_at(meshes[0], Vec3::ZERO),
        normal_at(meshes[0], Vec3::X),
        normal_at(meshes[1], Vec3::ZERO),
        normal_at(meshes[1], Vec3::X),
    ]
}

fn assert_smooth(meshes: [&MeshData; 2], route: &str) {
    let actual = shared(meshes);
    let reference = reference();
    assert!(
        actual.into_iter().zip(reference).all(|(a, b)| close(a, b)),
        "R39_OBJ_SMOOTHING/{route}: actual={actual:?}; reference={reference:?}"
    );
}

fn stage_pair(model: &Imported) -> [&MeshData; 2] {
    let node = model
        .nodes
        .iter()
        .flatten()
        .copied()
        .find(|id| model.stage.scene.node(*id).unwrap().name() == "Wedge")
        .unwrap();
    let bindings = model.stage.node_bindings(node);
    assert_eq!(bindings.len(), 2);
    let mut a = None;
    let mut b = None;
    for binding in bindings {
        let color = model
            .stage
            .materials
            .get(binding.material)
            .unwrap()
            .base_color;
        let mesh = model.stage.meshes.get(binding.mesh).unwrap().as_ref();
        if color == A {
            assert!(a.replace(mesh).is_none());
        } else if color == B {
            assert!(b.replace(mesh).is_none());
        } else {
            panic!("unexpected stage material {color:?}");
        }
    }
    [a.unwrap(), b.unwrap()]
}

fn export_back(asset: &Asset) -> Asset {
    let model = Imported::from_asset(asset).unwrap();
    let bytes = GlbExport::new(&model.stage).to_bytes().unwrap();
    assert_eq!(&bytes[..4], b"glTF");
    let back = load_glb(&bytes).expect("exported GLB must load");
    // Material names are not a stage authoring guarantee. Match actual
    // base color values and source face order rather than names.
    assert_eq!(wedge(&back).primitives.len(), 2);
    back
}

fn authored_smooth() -> String {
    SPLIT
        .replace(
            "s 7\n",
            "vn 0 0.70710677 0.70710677\nvn 0 0 1\nvn 0 1 0\ns off\n",
        )
        .replace("f 1 2 3\n", "f 1//1 2//1 3//2\n")
        .replace("f 2 1 4\n", "f 2//1 1//1 4//3\n")
}

fn colored_uv() -> String {
    SPLIT
        .replace("v 0 0 0\n", "v 0 0 0 1 0 0\n")
        .replace("v 0 0 1\n", "v 0 0 1 0 1 0\n")
        .replace(
            "s 7\n",
            "vt 0 0\nvt 1 0\nvt 0 1\nvt 0.25 0.25\nvt 0.75 0.25\nvt 1 1\ns 7\n",
        )
        .replace("f 1 2 3\n", "f 1/1 2/2 3/3\n")
        .replace("f 2 1 4\n", "f 2/5 1/4 4/6\n")
}

fn assert_uv_colors(asset: &Asset) {
    let meshes = pair(asset, 1);
    let expected_uv = [
        [[0., 1.], [1., 1.], [0., 0.]],
        [[0.75, 0.75], [0.25, 0.75], [1., 0.]],
    ];
    let expected_color = [
        [[1., 0., 0., 1.], [1.; 4], [1.; 4]],
        [[1.; 4], [1., 0., 0., 1.], [0., 1., 0., 1.]],
    ];
    for (i, mesh) in meshes.into_iter().enumerate() {
        let uv: Vec<_> = mesh.vertices().iter().map(|v| v.uv).collect();
        assert_eq!(uv, expected_uv[i]);
        assert_eq!(mesh.colors(), Some(&expected_color[i][..]));
        assert_eq!(wedge(asset).primitives[i].colors.as_deref(), mesh.colors());
    }
}

#[test]
fn r39_control_obj_same_batch_smoothing_and_material_source() {
    assert_eq!(SPLIT.len(), 95);
    assert_eq!(UNSPLIT.len(), 86);
    assert_eq!(MTL.len(), 48);
    let _ = reference();
    let asset = parsed(SPLIT);
    let meshes = pair(&asset, 1);
    assert_face(meshes[0], [Vec3::ZERO, Vec3::X, Vec3::Y]);
    assert_face(meshes[1], [Vec3::X, Vec3::ZERO, Vec3::Z]);
    assert!(
        wedge(&asset)
            .primitives
            .iter()
            .all(|p| p.colors.is_none() && p.mesh.colors().is_none())
    );
}

#[test]
fn r39_control_obj_off_and_distinct_smoothing_groups_stay_hard() {
    for source in [
        SPLIT.replace("s 7\n", "s off\n"),
        SPLIT.replace("usemtl B\n", "s 8\nusemtl B\n"),
    ] {
        let asset = parsed(&source);
        assert_eq!(shared(pair(&asset, 1)), HARD);
    }
}

#[test]
fn r39_control_obj_authored_normals_and_mesh_boundaries() {
    let authored = SPLIT
        .replace("s 7\n", "vn 1 0 0\ns 7\n")
        .replace("f 1 2 3\n", "f 1//1 2//1 3//1\n")
        .replace("f 2 1 4\n", "f 2//1 1//1 4//1\n");
    let asset = parsed(&authored);
    for mesh in pair(&asset, 1) {
        assert!(mesh.vertices().iter().all(|v| v.normal == Vec3::X));
    }
    for boundary in ["o Other\nusemtl B\n", "g Other\nusemtl B\n"] {
        let source = SPLIT.replace("usemtl B\n", boundary);
        let asset = parsed(&source);
        assert_eq!(asset.meshes.len(), 2);
        assert_eq!(asset.meshes[0].name, "Wedge");
        assert_eq!(asset.meshes[1].name, "Other");
        assert_eq!(asset.meshes[0].primitives.len(), 1);
        assert_eq!(asset.meshes[1].primitives.len(), 1);
        let first = &asset.meshes[0].primitives[0];
        let second = &asset.meshes[1].primitives[0];
        assert_eq!((first.material, second.material), (Some(0), Some(1)));
        assert_eq!(shared([&first.mesh, &second.mesh]), HARD);
    }
}

#[test]
fn r39_control_obj_uv_color_and_exact_budget() {
    let asset = parsed(&colored_uv());
    assert_uv_colors(&asset);
    let exact = Limits {
        max_vertices: 6,
        max_indices: 6,
        max_entries: 4,
        max_file_bytes: SPLIT.len(),
        max_buffer_bytes: MTL.len(),
        ..Limits::default()
    };
    let (asset, calls) = parse(SPLIT, exact);
    assert_eq!(calls, ["wedge.mtl"]);
    let asset = asset.unwrap();
    let meshes = pair(&asset, 1);
    assert_face(meshes[0], [Vec3::ZERO, Vec3::X, Vec3::Y]);
    assert_face(meshes[1], [Vec3::X, Vec3::ZERO, Vec3::Z]);
    for (limits, error, resolved) in [
        (
            Limits {
                max_vertices: 5,
                ..exact
            },
            AssetError::Limit("vertices"),
            true,
        ),
        (
            Limits {
                max_indices: 5,
                ..exact
            },
            AssetError::Limit("triangle indices"),
            true,
        ),
        (
            Limits {
                max_entries: 3,
                ..exact
            },
            AssetError::Limit("OBJ batches"),
            true,
        ),
        (
            Limits {
                max_file_bytes: SPLIT.len() - 1,
                ..exact
            },
            AssetError::Limit("OBJ bytes"),
            false,
        ),
        (
            Limits {
                max_buffer_bytes: MTL.len() - 1,
                ..exact
            },
            AssetError::Limit("material library bytes"),
            true,
        ),
    ] {
        let (out, calls) = parse(SPLIT, limits);
        assert_eq!(out.unwrap_err(), error);
        assert_eq!(calls.len(), if resolved { 1 } else { 0 });
        if resolved {
            assert_eq!(calls, ["wedge.mtl"]);
        }
    }
}

#[test]
fn r39_control_obj_authored_smooth_stage_and_glb_reference() {
    let asset = parsed(&authored_smooth());
    assert_smooth(pair(&asset, 1), "authored-source-control");
    let model = Imported::from_asset(&asset).unwrap();
    assert_smooth(stage_pair(&model), "authored-stage-control");
    let back = export_back(&asset);
    assert_smooth(pair(&back, 1), "authored-glb-control");
}

#[test]
fn r39_desired_obj_smooth_across_material_switch() {
    let asset = parsed(SPLIT);
    assert_smooth(pair(&asset, 1), "material-switch");
}

#[test]
fn r39_desired_obj_smooth_across_repeated_material() {
    let asset = parsed(&SPLIT.replace("usemtl B\n", "usemtl A\n"));
    assert_smooth(pair(&asset, 0), "repeated-material");
}

#[test]
fn r39_desired_obj_smooth_across_uv_color_material_seam() {
    let asset = parsed(&colored_uv());
    assert_uv_colors(&asset);
    assert_smooth(pair(&asset, 1), "uv-color-seam");
}

#[test]
fn r39_desired_obj_smooth_facade_stage() {
    let asset = parsed(SPLIT);
    let model = Imported::from_asset(&asset).unwrap();
    assert_smooth(stage_pair(&model), "facade-stage");
}

#[test]
fn r39_desired_obj_smooth_exported_glb() {
    let asset = parsed(SPLIT);
    let back = export_back(&asset);
    assert_smooth(pair(&back, 1), "export-glb");
}

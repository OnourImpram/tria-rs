//! Native CPU and ordinary GLB interchange for self-authored OBJ polylines.
//! The reference is a direct explicit LineList, not derived by the OBJ loader.
#![cfg(feature = "assets")]

use tria::{assets, export::GlbExport, prelude::*};

const CABLE: &str = "o cable
v -0.875 -0.5 0.25 1 0 0
v -0.625 0.5 0.25
v -0.375 -0.5 0.25 0 1 0
v 0.375 0.5 0.25 0 0 1
v 0.875 -0.5 0.25 1 1 0
vt 0 0.25
vt 0.25 0.75
vt 0.5 0.25
vt 0.75 0.75
vt 1 0.25
usemtl Cable
l 1/1 2/2 3/3
l -2/-2 -1/-1
";
const POS: [[f32; 3]; 5] = [
    [-0.875, -0.5, 0.25],
    [-0.625, 0.5, 0.25],
    [-0.375, -0.5, 0.25],
    [0.375, 0.5, 0.25],
    [0.875, -0.5, 0.25],
];
const UV: [[f32; 2]; 5] = [
    [0., 0.75],
    [0.25, 0.25],
    [0.5, 0.75],
    [0.75, 0.25],
    [1., 0.75],
];
const COLOR: [[f32; 4]; 5] = [
    [1., 0., 0., 1.],
    [1.; 4],
    [0., 1., 0., 1.],
    [0., 0., 1., 1.],
    [1., 1., 0., 1.],
];
const INDEX: [u32; 6] = [0, 1, 1, 2, 3, 4];
const SIZE: [u32; 2] = [97, 73];

fn reference() -> Stage {
    let mut stage = Stage::default();
    let vertices = POS
        .into_iter()
        .zip(UV)
        .map(|(p, uv)| Vertex {
            position: Vec3::new(p[0], p[1], p[2]),
            normal: Vec3::ZERO,
            uv,
        })
        .collect();
    let mut mesh = MeshData::from_lines(vertices, INDEX.to_vec()).unwrap();
    mesh.set_colors(Some(COLOR.to_vec())).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material {
        base_color: [1.; 4],
        metallic: 0.,
        roughness: 1.,
        ..Default::default()
    });
    let node = stage.scene.add_root(Node::new("cable")).unwrap();
    stage.attach(node, mesh, material).unwrap();
    stage
}

fn render(stage: &Stage) -> SoftwareFramebuffer {
    let mut f = stage.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&f, 1).unwrap();
    fb
}

fn coverage(fb: &SoftwareFramebuffer) -> (usize, usize, usize) {
    let mut left = 0;
    let mut right = 0;
    let mut gap = 0;
    for (i, &d) in fb.depth().iter().enumerate() {
        if d < 1. {
            let x = i % SIZE[0] as usize;
            if x < 40 {
                left += 1;
            } else if x >= 57 {
                right += 1;
            } else {
                gap += 1;
            }
        }
    }
    (left, right, gap)
}

fn witness(fb: &SoftwareFramebuffer) {
    let (left, right, gap) = coverage(fb);
    assert!(
        left > 40 && right > 20,
        "independent visible segment coverage: {left}/{right}"
    );
    assert_eq!(
        gap, 0,
        "disconnected line statements must leave the center columns clear"
    );
    // Check independent primary color presence, not just alpha or depth.
    let red = fb
        .pixels()
        .iter()
        .any(|p| p[0] > 180 && p[1] < 90 && p[2] < 90);
    let green = fb
        .pixels()
        .iter()
        .any(|p| p[1] > 180 && p[0] < 90 && p[2] < 90);
    let blue = fb
        .pixels()
        .iter()
        .any(|p| p[2] > 180 && p[0] < 90 && p[1] < 90);
    assert!(red && green && blue, "independent colored-line witness");
}

fn exact(actual: &SoftwareFramebuffer, expected: &SoftwareFramebuffer, label: &str) {
    let color_diff = actual
        .pixels()
        .iter()
        .zip(expected.pixels())
        .filter(|(a, b)| a != b)
        .count();
    let depth_diff = actual
        .depth()
        .iter()
        .zip(expected.depth())
        .filter(|(a, b)| a != b)
        .count();
    println!(
        "R58 OBJ CPU {label} coverage={:?} reference={:?} color_diff={color_diff} depth_diff={depth_diff}",
        coverage(actual),
        coverage(expected)
    );
    witness(expected);
    assert_eq!(
        (color_diff, depth_diff),
        (0, 0),
        "R58 explicit line color/depth must match the independent reference"
    );
    witness(actual);
}

fn attributes(mesh: &MeshData) {
    assert_eq!(mesh.topology(), Topology::LineList);
    assert_eq!(mesh.indices(), INDEX);
    assert_eq!(mesh.colors(), Some(COLOR.as_slice()));
    assert_eq!(mesh.vertices().len(), POS.len());
    for ((v, p), u) in mesh.vertices().iter().zip(POS).zip(UV) {
        assert_eq!(v.position.to_array(), p);
        assert_eq!(v.normal, Vec3::ZERO);
        assert_eq!(v.uv, u);
    }
}

fn roundtrip(stage: &Stage, expected: &SoftwareFramebuffer) {
    let glb = GlbExport::new(stage).to_bytes().unwrap();
    let a = assets::load_glb(&glb).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    attributes(&a.meshes[0].primitives[0].mesh);
    assert_eq!(
        a.meshes[0].primitives[0].colors.as_deref(),
        Some(COLOR.as_slice())
    );
    let back = Imported::glb(&glb).unwrap();
    exact(&render(&back.stage), expected, "ordinary GLB reimport");
    println!(
        "R58 OBJ ordinary GLB bytes={} mode=1 indices=6 colors_uv_exact=true",
        glb.len()
    );
}

#[test]
fn r58_prior_independent_native_lines_render_and_glb_roundtrip() {
    let stage = reference();
    let fb = render(&stage);
    witness(&fb);
    println!("R58 prior CPU direct LineList coverage={:?}", coverage(&fb));
    roundtrip(&stage, &fb);
}

#[test]
fn r58_desired_obj_lines_render_and_export_as_ordinary_glb() {
    let expected_stage = reference();
    let expected = render(&expected_stage);
    witness(&expected);
    println!(
        "R58 desired CPU independent LineList coverage={:?}",
        coverage(&expected)
    );
    let result = Imported::obj(CABLE);
    if let Err(ref e) = result {
        println!("R58 desired CPU OBJ import error={e:?}");
    }
    let imported = result.expect("R58 native OBJ explicit line elements must import");
    let node = imported.nodes[0].unwrap();
    let bindings = imported.stage.node_bindings(node);
    assert_eq!(bindings.len(), 1);
    attributes(imported.stage.meshes.get(bindings[0].mesh).unwrap());
    let actual = render(&imported.stage);
    exact(&actual, &expected, "OBJ source");
    roundtrip(&imported.stage, &expected);
}

//! Native CPU and ordinary GLB interchange for explicit Wavefront points.
//! Independent reference is a direct PointList, not derived from OBJ import.
#![cfg(feature = "assets")]

use tria::{ImportError, assets, export::GlbExport, prelude::*};

const COLOR_OBJ: &str = include_str!("../../tria-assets/fixtures/r61-obj-points/colored.obj");
const POS: [[f32; 3]; 4] = [
    [-0.75, 0.25, 0.25],
    [0.25, 0.25, 0.25],
    [0.75, -0.25, 0.25],
    [-0.25, -0.25, 0.25],
];
const RGBA: [[f32; 4]; 4] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
    [0., 0., 1., 0.5],
    [1.; 4],
];
const INDEX: [u32; 5] = [0, 1, 0, 2, 3];
const SIZE: [u32; 2] = [97, 73];

fn reference() -> Stage {
    let mut stage = Stage::default();
    let vertices = POS
        .iter()
        .map(|p| Vertex {
            position: Vec3::new(p[0], p[1], p[2]),
            normal: Vec3::ZERO,
            uv: [0.; 2],
        })
        .collect();
    let mut mesh = MeshData::from_points(vertices, INDEX.to_vec()).unwrap();
    mesh.set_colors(Some(RGBA.to_vec())).unwrap();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material::default());
    let node = stage.scene.add_root(Node::new("colored markers")).unwrap();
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

fn witness(fb: &SoftwareFramebuffer) -> usize {
    let covered: Vec<_> = fb
        .depth()
        .iter()
        .enumerate()
        .filter(|(_, d)| **d < 1.)
        .map(|(i, _)| i)
        .collect();
    assert_eq!(
        covered.len(),
        4,
        "R61 independent four separated point pixels"
    );
    let mut classes = [0; 4];
    for i in covered {
        assert_eq!(fb.depth()[i], 0.25);
        let [r, g, b, a] = fb.pixels()[i];
        assert_eq!(a, 255, "ordinary opaque point coverage");
        let k = if r > 200 && g < 20 && b < 20 {
            0
        } else if g > 200 && r < 20 && b < 20 {
            1
        } else if b > 200 && r < 20 && g < 20 {
            2
        } else if r > 200 && g > 200 && b > 200 {
            3
        } else {
            panic!("unexpected point pixel {:?}", (r, g, b, a));
        };
        classes[k] += 1;
    }
    assert_eq!(classes, [1, 1, 1, 1]);
    4
}

fn attributes(mesh: &MeshData) {
    assert_eq!(mesh.topology(), Topology::PointList);
    assert_eq!(mesh.indices(), INDEX);
    assert_eq!(mesh.colors(), Some(RGBA.as_slice()));
    assert_eq!(mesh.vertices().len(), POS.len());
    for (v, p) in mesh.vertices().iter().zip(POS) {
        assert_eq!(v.position.to_array(), p);
        assert_eq!(v.normal, Vec3::ZERO);
        assert_eq!(v.uv, [0.; 2]);
    }
}

fn exact(actual: &SoftwareFramebuffer, reference: &SoftwareFramebuffer, label: &str) {
    let coverage = witness(actual);
    assert_eq!(witness(reference), coverage);
    let color_diff = actual
        .pixels()
        .iter()
        .zip(reference.pixels())
        .filter(|(a, b)| a != b)
        .count();
    let depth_diff = actual
        .depth()
        .iter()
        .zip(reference.depth())
        .filter(|(a, b)| a != b)
        .count();
    println!(
        "R61 OBJ CPU {label}: coverage={coverage} color_diff={color_diff} depth_diff={depth_diff}"
    );
    assert_eq!((color_diff, depth_diff), (0, 0));
}

fn roundtrip(stage: &Stage, reference: &SoftwareFramebuffer) {
    let glb = GlbExport::new(stage).to_bytes().unwrap();
    assert_eq!(&glb[..4], b"glTF");
    let json_len = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    assert_eq!(&glb[16..20], b"JSON");
    let json = std::str::from_utf8(&glb[20..20 + json_len]).unwrap();
    // The ordinary writer emits a primitive mode field, then the independent
    // glTF importer must actually reopen this as PointList.
    assert!(json.contains("\"mode\":0"));
    let a = assets::load_glb(&glb).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    attributes(&p.mesh);
    assert_eq!(p.colors.as_deref(), Some(RGBA.as_slice()));
    let back = Imported::glb(&glb).unwrap();
    exact(&render(&back.stage), reference, "ordinary GLB reimport");
    println!(
        "R61 OBJ ordinary GLB bytes={} mode=0 indices=5 RGBA_positions_exact=true",
        glb.len()
    );
}

#[test]
fn r61_prior_native_point_list_cpu_and_ordinary_glb_roundtrip() {
    let stage = reference();
    let fb = render(&stage);
    let coverage = witness(&fb);
    println!("R61 prior CPU independent PointList coverage={coverage} primary_rgb_white=exact");
    roundtrip(&stage, &fb);
}

#[test]
fn r61_desired_obj_points_cpu_and_ordinary_glb_roundtrip() {
    let stage = reference();
    let fb = render(&stage);
    let coverage = witness(&fb);
    println!("R61 desired CPU independent PointList coverage={coverage} primary_rgb_white=exact");
    let result = Imported::obj(COLOR_OBJ);
    match &result {
        Ok(_) => println!("R61 OBJ CPU import: Ok"),
        Err(ImportError::Asset(e)) => println!("R61 OBJ CPU import: Err({e:?})"),
        Err(e) => panic!("unexpected OBJ facade failure: {e:?}"),
    }
    let imported = result.expect("R61 native OBJ explicit points must import");
    let node = imported.nodes[0].unwrap();
    assert_eq!(imported.nodes.len(), 1);
    let bindings = imported.stage.node_bindings(node);
    assert_eq!(bindings.len(), 1);
    attributes(imported.stage.meshes.get(bindings[0].mesh).unwrap());
    exact(&render(&imported.stage), &fb, "OBJ source");
    roundtrip(&imported.stage, &fb);
}

//! Native raw STL colored facets to CPU and ordinary GLB, no Web STL claim.
#![cfg(feature = "assets")]

use tria::{assets, export::GlbExport, geometry::parse_stl, prelude::*};

// Independent exact opaque endpoint-color variant of the R64 four-facet wire.
const OPAQUE: [u8; 284] = [
    0x73, 0x6f, 0x6c, 0x69, 0x64, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x43, 0x4f, 0x4c, 0x4f, 0x52, 0x3d, 0x00, 0xff, 0x00, 0xff,
    0x04, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x80, 0x3f,
    0x00, 0x00, 0x40, 0xbf, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x3f,
    0x00, 0x00, 0x80, 0x3e, 0x1f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x80, 0x3f, 0x00, 0x00, 0x40, 0xbf, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x40, 0xbf, 0x00, 0x00,
    0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x34, 0x92, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x80, 0x3f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e,
    0x00, 0x00, 0x40, 0x3f, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x1f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x80, 0x3f, 0x00, 0x00, 0x40, 0x3f, 0x00, 0x00, 0x00, 0xbf, 0x00, 0x00,
    0x80, 0x3e, 0x00, 0x00, 0x40, 0x3f, 0x00, 0x00, 0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x3f, 0x00, 0x00, 0x80, 0x3e, 0x00, 0x7c,
];

const POS: [[f32; 3]; 6] = [
    [-0.75, -0.5, 0.25],
    [0., -0.5, 0.25],
    [0., 0.5, 0.25],
    [-0.75, 0.5, 0.25],
    [0.75, -0.5, 0.25],
    [0.75, 0.5, 0.25],
];
const PLAIN_SOURCE: [usize; 6] = [0, 1, 2, 3, 4, 5];
const PLAIN_INDEX: [u32; 12] = [0, 1, 2, 0, 2, 3, 1, 4, 2, 4, 5, 2];
const COLOR_SOURCE: [usize; 10] = [0, 1, 2, 0, 2, 3, 4, 4, 5, 2];
const COLOR_INDEX: [u32; 12] = [0, 1, 2, 3, 4, 5, 1, 6, 2, 7, 8, 9];
const RED: [f32; 4] = [1., 0., 0., 1.];
const GREEN: [f32; 4] = [0., 1., 0., 1.];
const BLUE: [f32; 4] = [0., 0., 1., 1.];
const EXPECTED: [[f32; 4]; 10] = [RED, RED, RED, GREEN, GREEN, GREEN, RED, BLUE, BLUE, BLUE];

fn plain_bytes() -> [u8; 284] {
    let mut bytes = OPAQUE;
    bytes[70..80].fill(0);
    bytes
}
fn direct(colored: bool) -> MeshData {
    let (source, indices): (&[usize], &[u32]) = if colored {
        (&COLOR_SOURCE, &COLOR_INDEX)
    } else {
        (&PLAIN_SOURCE, &PLAIN_INDEX)
    };
    let vertices = source
        .iter()
        .map(|&i| Vertex {
            position: Vec3::new(POS[i][0], POS[i][1], POS[i][2]),
            normal: Vec3::Z,
            uv: [0.; 2],
        })
        .collect();
    let mut mesh = MeshData::from_vertices(vertices, indices.to_vec()).unwrap();
    if colored {
        mesh.set_colors(Some(EXPECTED.to_vec())).unwrap();
    }
    mesh
}
fn same_mesh(a: &MeshData, b: &MeshData) {
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.vertices(), b.vertices());
    assert_eq!(a.indices(), b.indices());
    assert_eq!(a.colors(), b.colors());
}
fn stage(mesh: MeshData) -> Stage {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(Material {
        unlit: true,
        ..Material::default()
    });
    let node = stage.scene.add_root(Node::new("shape")).unwrap();
    stage.attach(node, mesh, material).unwrap();
    stage
}
fn render(s: &Stage, workers: usize) -> SoftwareFramebuffer {
    let mut f = s.extract(Mat4::IDENTITY, Vec3::Z * 2., false).unwrap();
    f.clear = [0.; 4];
    f.ambient = [0.; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    let mut fb = SoftwareFramebuffer::new(97, 73).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}
fn coverage(fb: &SoftwareFramebuffer) -> usize {
    let n = fb.depth().iter().filter(|d| **d < 1.).count();
    assert!(n > 100);
    n
}
fn rgb_regions(fb: &SoftwareFramebuffer) -> [usize; 3] {
    let mut counts = [0; 3];
    for (rgba, depth) in fb.pixels().iter().zip(fb.depth()) {
        if *depth < 1. {
            let [r, g, b, a] = *rgba;
            assert_eq!(a, 255);
            let index = if r > 200 && g < 20 && b < 20 {
                0
            } else if g > 200 && r < 20 && b < 20 {
                1
            } else if b > 200 && r < 20 && g < 20 {
                2
            } else {
                panic!("unexpected reference facet RGBA: {rgba:?}")
            };
            counts[index] += 1;
        }
    }
    assert!(counts.iter().all(|&n| n > 100));
    assert_eq!(counts.iter().sum::<usize>(), coverage(fb));
    counts
}
fn diffs(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> usize {
    assert_eq!(a.depth(), b.depth());
    a.pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(p, q)| p != q)
        .count()
}
fn glb_roundtrip(s: &Stage, mesh: &MeshData, fb: &SoftwareFramebuffer) -> usize {
    let bytes = GlbExport::new(s).to_bytes().unwrap();
    assert_eq!(&bytes[..4], b"glTF");
    let asset = assets::load_glb(&bytes).unwrap();
    assert_eq!(asset.meshes.len(), 1);
    assert_eq!(asset.meshes[0].primitives.len(), 1);
    let p = &asset.meshes[0].primitives[0];
    same_mesh(&p.mesh, mesh);
    assert_eq!(p.colors.as_deref(), mesh.colors());
    assert_eq!(asset.nodes.len(), 2);
    assert_eq!(asset.nodes[0].name, "shape");
    assert_eq!(asset.nodes[0].mesh, Some(0));
    assert_eq!(asset.nodes[0].light, None);
    assert_eq!(asset.nodes[1].name, "sun");
    assert_eq!(asset.nodes[1].mesh, None);
    assert_eq!(asset.nodes[1].light, Some(0));
    assert_eq!(asset.lights.len(), 1);
    let reopen = Imported::glb(&bytes).unwrap();
    assert_eq!(reopen.nodes.len(), 2);
    let geometry = reopen.nodes[0].unwrap();
    let sun = reopen.nodes[1].unwrap();
    assert_ne!(geometry, sun);
    let binding = reopen.stage.node_bindings(geometry);
    assert_eq!(binding.len(), 1);
    assert!(reopen.stage.node_bindings(sun).is_empty());
    same_mesh(reopen.stage.meshes.get(binding[0].mesh).unwrap(), mesh);
    assert_eq!(diffs(&render(&reopen.stage, 4), fb), 0);
    bytes.len()
}

#[test]
fn r64_prior_stl_plain_cpu_and_glb() {
    let mesh = parse_stl(&plain_bytes()).unwrap();
    let independent = direct(false);
    same_mesh(&mesh, &independent);
    let s = stage(mesh.clone());
    let fb = render(&stage(independent), 1);
    assert_eq!(diffs(&render(&s, 4), &fb), 0);
    let cov = coverage(&fb);
    let bytes = glb_roundtrip(&s, &mesh, &fb);
    println!(
        "R64 prior STL CPU coverage={cov} GLB bytes={bytes} vertices=6 indices=12 colors=false color_diff=0 depth_diff=0"
    );
}

#[test]
fn r64_desired_stl_rgb_cpu_and_glb() {
    let independent = direct(true);
    let expected = render(&stage(independent.clone()), 1);
    let [r, g, b] = rgb_regions(&expected);
    let ordinary = render(&stage(direct(false)), 4);
    let ordinary_diff = diffs(&ordinary, &expected);
    assert!(ordinary_diff > 100);
    println!("R64 desired baked reference RGB pixels={r}/{g}/{b} prior_plain_diff={ordinary_diff}");
    let mesh = parse_stl(&OPAQUE).unwrap();
    let s = stage(mesh.clone());
    let actual = render(&s, 4);
    let diff = diffs(&actual, &expected);
    println!(
        "R64 STL facade probe: vertices={} indices={} colors={} color_diff={diff}",
        mesh.vertices().len(),
        mesh.indices().len(),
        mesh.colors().is_some()
    );
    assert!(
        mesh.colors().is_some(),
        "R64 opaque STL facet colors must survive native import"
    );
    same_mesh(&mesh, &independent);
    assert_eq!(diff, 0);
    assert_eq!(diffs(&render(&s, 1), &expected), 0);
    assert_eq!(rgb_regions(&actual), [r, g, b]);
    let bytes = glb_roundtrip(&s, &mesh, &expected);
    println!(
        "R64 exact STL CPU RGB pixels={r}/{g}/{b} GLB bytes={bytes} vertices=10 indices=12 color_diff=0 depth_diff=0"
    );
}

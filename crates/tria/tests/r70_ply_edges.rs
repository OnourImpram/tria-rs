//! Independent ordinary native LineList render/GLB reference, not a PLY writer test.
#![cfg(feature = "assets")]
use tria::{assets, export::GlbExport, geometry::parse_ply, prelude::*};

const PLY: &str = "ply\nformat ascii 1.0\nelement vertex 5\nproperty double x\nproperty double y\nproperty double z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty float s\nproperty float t\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nelement edge 4\nproperty int vertex1\nproperty int vertex2\nend_header\n-.875 -.5 .25 0 0 0 0 .75 255 0 0 255\n-.375 .5 .25 0 0 0 .25 .25 255 0 0 255\n.375 -.5 .25 0 0 0 .5 .75 0 255 0 255\n.875 .5 .25 0 0 0 .75 .25 0 255 0 255\n9 9 .25 0 0 0 1 .5 0 0 255 255\n1 0\n0 1\n3 2\n3 2\n";
const POS: [[f32; 3]; 5] = [
    [-0.875, -0.5, 0.25],
    [-0.375, 0.5, 0.25],
    [0.375, -0.5, 0.25],
    [0.875, 0.5, 0.25],
    [9., 9., 0.25],
];
const UV: [[f32; 2]; 5] = [
    [0., 0.25],
    [0.25, 0.75],
    [0.5, 0.25],
    [0.75, 0.75],
    [1., 0.5],
];
const COLOR: [[f32; 4]; 5] = [
    [1., 0., 0., 1.],
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
    [0., 1., 0., 1.],
    [0., 0., 1., 1.],
];
const ORDERED: [u32; 8] = [1, 0, 0, 1, 3, 2, 3, 2];
const SIZE: [u32; 2] = [97, 73];

fn manual(topology: Topology) -> MeshData {
    let vertices = POS
        .into_iter()
        .zip(UV)
        .map(|(p, uv)| Vertex {
            position: Vec3::from_array(p),
            normal: Vec3::ZERO,
            uv,
        })
        .collect();
    let indices = match topology {
        Topology::LineList => ORDERED.to_vec(),
        Topology::PointList => vec![0, 1, 2, 3, 4],
        Topology::TriangleList => unreachable!(),
    };
    MeshData::from_vertices_with_topology(vertices, indices, topology)
        .unwrap()
        .with_colors(COLOR.to_vec())
        .unwrap()
}
fn same(a: &MeshData, b: &MeshData) -> bool {
    a.topology() == b.topology()
        && a.vertices() == b.vertices()
        && a.indices() == b.indices()
        && a.colors() == b.colors()
}
fn stage(mesh: MeshData) -> Stage {
    let mut s = Stage::default();
    let mesh = s.meshes.insert(mesh);
    let material = s.materials.insert(Material::default());
    let n = s.scene.add_root(Node::new("edge connectivity")).unwrap();
    s.attach(n, mesh, material).unwrap();
    s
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
    let mut fb = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    fb.render_with_workers(&f, workers).unwrap();
    fb
}
fn differences(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) -> (usize, usize) {
    (
        a.pixels()
            .iter()
            .zip(b.pixels())
            .filter(|(x, y)| x != y)
            .count(),
        a.depth()
            .iter()
            .zip(b.depth())
            .filter(|(x, y)| x != y)
            .count(),
    )
}
fn witness(f: &SoftwareFramebuffer, topology: Topology) -> [usize; 3] {
    let mut counts = [0; 3];
    for (i, &depth) in f.depth().iter().enumerate() {
        if depth >= 1. {
            continue;
        }
        let x = i % SIZE[0] as usize;
        let [r, g, b, a] = f.pixels()[i];
        assert_eq!(depth, 0.25);
        assert_eq!(a, 255);
        if x < 40 {
            assert!(r > 200 && g < 20 && b < 20);
            counts[0] += 1;
        } else if x >= 57 {
            assert!(g > 200 && r < 20 && b < 20);
            counts[1] += 1;
        } else {
            counts[2] += 1;
        }
    }
    assert_eq!(counts[2], 0, "independent disconnected segment gap");
    match topology {
        Topology::LineList => assert!(counts[0] > 25 && counts[1] > 25),
        Topology::PointList => assert_eq!(counts, [2, 2, 0]),
        Topology::TriangleList => unreachable!(),
    };
    counts
}
fn glb(s: &Stage, expected: &MeshData, reference: &SoftwareFramebuffer) -> usize {
    let bytes = GlbExport::new(s).to_bytes().unwrap();
    assert_eq!(&bytes[..4], b"glTF");
    let json_len = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
    assert_eq!(&bytes[16..20], b"JSON");
    let text = std::str::from_utf8(&bytes[20..20 + json_len]).unwrap();
    let mode = if expected.topology() == Topology::LineList {
        1
    } else {
        0
    };
    assert!(text.contains(&format!("\"mode\":{mode}")));
    let a = assets::load_glb(&bytes).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert!(same(&p.mesh, expected));
    assert_eq!(p.colors.as_deref(), expected.colors());
    assert_eq!(a.nodes.len(), 2);
    assert_eq!(a.nodes[0].name, "edge connectivity");
    assert_eq!(a.nodes[0].mesh, Some(0));
    assert_eq!(a.nodes[1].name, "sun");
    assert_eq!(a.nodes[1].mesh, None);
    assert_eq!(a.nodes[1].light, Some(0));
    let back = Imported::glb(&bytes).unwrap();
    assert_eq!(back.nodes.len(), 2);
    let n = back.nodes[0].unwrap();
    let sun = back.nodes[1].unwrap();
    assert_ne!(n, sun);
    let binds = back.stage.node_bindings(n);
    assert_eq!(binds.len(), 1);
    assert!(back.stage.node_bindings(sun).is_empty());
    assert!(same(
        back.stage.meshes.get(binds[0].mesh).unwrap(),
        expected
    ));
    assert_eq!(differences(&render(&back.stage, 4), reference), (0, 0));
    bytes.len()
}
#[test]
fn r70_prior_manual_line_and_point_cpu_glb() {
    for (label, kind) in [("line", Topology::LineList), ("point", Topology::PointList)] {
        let m = manual(kind);
        let s = stage(m.clone());
        let r = render(&s, 1);
        let [left, right, center] = witness(&r, kind);
        assert_eq!(differences(&r, &render(&s, 4)), (0, 0));
        let bytes = glb(&s, &m, &r);
        println!(
            "R70_PLY_EDGE_CPU_PRIOR case={label} left={left} right={right} center={center} glb_bytes={bytes} workers_exact=true rgba_depth_exact=true"
        );
    }
}
#[test]
fn r70_desired_edge_cpu_and_ordinary_glb_match_manual() {
    let line = manual(Topology::LineList);
    let point = manual(Topology::PointList);
    let independent = render(&stage(line.clone()), 1);
    let legacy = render(&stage(point.clone()), 1);
    let [ll, lr, lc] = witness(&independent, Topology::LineList);
    let [pl, pr, pc] = witness(&legacy, Topology::PointList);
    let (cd, dd) = differences(&legacy, &independent);
    assert!(cd > 50 && dd > 50);
    println!(
        "R70_PLY_EDGE_CPU_BAKED line_left={ll} line_right={lr} line_center={lc} point_left={pl} point_right={pr} point_center={pc} legacy_color_diff={cd} legacy_depth_diff={dd}"
    );
    let actual = parse_ply(PLY.as_bytes()).unwrap();
    let s = stage(actual.clone());
    let image = render(&s, 4);
    let old = same(&actual, &point)
        && differences(&image, &legacy) == (0, 0)
        && differences(&image, &independent) == (cd, dd);
    let selected = same(&actual, &line) && differences(&image, &independent) == (0, 0);
    assert!(old ^ selected, "unexpected ordinary edge geometry/image");
    let bytes = glb(&s, &actual, &image);
    let (color, depth) = differences(&image, &independent);
    println!(
        "R70_PLY_EDGE_CPU_TARGET old={old} selected={selected} baked_color_diff={color} baked_depth_diff={depth} glb_bytes={bytes} exact_reopened=true"
    );
    assert!(
        selected,
        "R70 explicit edge connectivity must match independently baked native LineList"
    );
}

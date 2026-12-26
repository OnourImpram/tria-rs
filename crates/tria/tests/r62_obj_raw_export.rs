//! Native OBJ writer round-trips: authentic CC0 topology and independent CPU controls.
#![cfg(feature = "assets")]

use tria::{
    assets,
    export::GlbExport,
    geometry::{MeshError, to_obj},
    prelude::*,
};

const OFFICIAL: &[u8] =
    include_bytes!("../../tria-assets/fixtures/r61-obj-points/MeshPrimitiveModes.gltf");
const BIN: &[u8] = include_bytes!("../../tria-assets/fixtures/r61-obj-points/buffer.bin");
const HEX: [[f32; 3]; 7] = [
    [0., 0., 0.],
    [0.866, -0.5, 0.],
    [0.866, 0.5, 0.],
    [0., 1., 0.],
    [-0.866, 0.5, 0.],
    [-0.866, -0.5, 0.],
    [0., -1., 0.],
];
const HEX_POINTS: [u32; 7] = [0, 1, 2, 3, 4, 5, 6];
const HEX_LINES: [u32; 12] = [0, 1, 0, 2, 0, 3, 0, 4, 0, 5, 0, 6];
const POINT_POS: [[f32; 3]; 5] = [
    [-0.75, 0.25, 0.25],
    [-0.25, -0.25, 0.25],
    [0.25, 0.25, 0.25],
    [0.75, -0.25, 0.25],
    [9., 9., 0.25],
];
const POINT_INDEX: [u32; 5] = [3, 1, 3, 0, 2];
const POINT_COLOR: [[f32; 4]; 5] = [
    [1., 0., 0., 1.],
    [0., 1., 0., 1.],
    [0., 0., 1., 0.5],
    [1., 1., 1., 0.75],
    [0.2, 0.5, 0.05, 0.25],
];
const LINE_POS: [[f32; 3]; 6] = [
    [-0.875, -0.5, 0.25],
    [-0.625, 0.5, 0.25],
    [-0.375, -0.5, 0.25],
    [0.375, 0.5, 0.25],
    [0.875, -0.5, 0.25],
    [9., 9., 0.25],
];
const LINE_UV: [[f32; 2]; 6] = [
    [0., 0.25],
    [0.25, 0.75],
    [0.5, 0.25],
    [0.75, 0.75],
    [1., 0.25],
    [0.5, 0.5],
];
const LINE_INDEX: [u32; 8] = [1, 0, 0, 2, 4, 3, 4, 3];
const LINE_COLOR: [[f32; 4]; 6] = [
    [1., 0., 0., 1.],
    [1., 1., 1., 0.8],
    [0., 1., 0., 1.],
    [0., 0., 1., 0.5],
    [1., 1., 0., 1.],
    [0.2, 0.5, 0.05, 0.25],
];
const SIZE: [u32; 2] = [97, 73];

fn official() -> assets::Asset {
    let mut calls = Vec::new();
    let a = assets::load_gltf_with(OFFICIAL, assets::Limits::default(), |uri| {
        calls.push(uri.to_owned());
        (uri == "buffer.bin").then_some(BIN)
    })
    .unwrap();
    assert_eq!(calls, ["buffer.bin"]);
    assert!(a.warnings.is_empty());
    assert_eq!(a.meshes.len(), 7);
    assert_eq!(a.nodes.len(), 7);
    assert_eq!(a.instantiate().unwrap().bindings.len(), 7);
    let mut v = 0;
    let mut i = 0;
    let modes = [
        Topology::PointList,
        Topology::LineList,
        Topology::LineList,
        Topology::LineList,
        Topology::TriangleList,
        Topology::TriangleList,
        Topology::TriangleList,
    ];
    for (m, mode) in a.meshes.iter().zip(modes) {
        assert_eq!(m.primitives.len(), 1);
        let mesh = &m.primitives[0].mesh;
        assert_eq!(mesh.topology(), mode);
        v += mesh.vertices().len();
        i += mesh.indices().len();
    }
    assert_eq!((v, i), (76, 93));
    for (p, idx) in [
        (&a.meshes[0].primitives[0], HEX_POINTS.as_slice()),
        (&a.meshes[1].primitives[0], HEX_LINES.as_slice()),
    ] {
        assert_eq!(positions(&p.mesh), HEX);
        assert_eq!(p.mesh.indices(), idx);
        assert!(p.mesh.colors().is_none() && p.colors.is_none());
    }
    a
}

fn positions(mesh: &MeshData) -> Vec<[f32; 3]> {
    mesh.vertices()
        .iter()
        .map(|v| v.position.to_array())
        .collect()
}

fn occurrence_positions(mesh: &MeshData) -> Vec<[f32; 3]> {
    mesh.indices()
        .iter()
        .map(|&i| mesh.vertices()[i as usize].position.to_array())
        .collect()
}

fn make(topology: Topology) -> MeshData {
    type MeshStreams<'a> = (&'a [[f32; 3]], &'a [[f32; 2]], &'a [u32], &'a [[f32; 4]]);
    let (pos, uv, idx, color): MeshStreams<'_> = match topology {
        Topology::PointList => (&POINT_POS, &[[0.; 2]; 5], &POINT_INDEX, &POINT_COLOR),
        Topology::LineList => (&LINE_POS, &LINE_UV, &LINE_INDEX, &LINE_COLOR),
        Topology::TriangleList => unreachable!(),
    };
    let vs = pos
        .iter()
        .zip(uv)
        .map(|(p, &uv)| Vertex {
            position: Vec3::new(p[0], p[1], p[2]),
            normal: Vec3::ZERO,
            uv,
        })
        .collect();
    let mut mesh = MeshData::from_vertices_with_topology(vs, idx.to_vec(), topology).unwrap();
    mesh.set_colors(Some(color.to_vec())).unwrap();
    mesh
}

fn stage(mesh: MeshData) -> Stage {
    let mut a = Stage::default();
    let h = a.meshes.insert(mesh);
    let mat = a.materials.insert(Material::default());
    let n = a.scene.add_root(Node::new("raw")).unwrap();
    a.attach(n, h, mat).unwrap();
    a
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

fn witness(fb: &SoftwareFramebuffer, topology: Topology) -> (usize, usize, usize) {
    let mut regions = (0, 0, 0);
    for (i, &d) in fb.depth().iter().enumerate() {
        if d < 1. {
            let x = i % SIZE[0] as usize;
            if x < 40 {
                regions.0 += 1;
            } else if x >= 57 {
                regions.1 += 1;
            } else {
                regions.2 += 1;
            }
        }
    }
    match topology {
        Topology::PointList => {
            assert_eq!(regions, (2, 2, 0));
            let mut colors = [0; 4];
            for (i, &d) in fb.depth().iter().enumerate() {
                if d < 1. {
                    assert_eq!(d, 0.25);
                    let [r, g, b, a] = fb.pixels()[i];
                    assert_eq!(a, 255);
                    let k = if r > 200 && g < 20 && b < 20 {
                        0
                    } else if g > 200 && r < 20 && b < 20 {
                        1
                    } else if b > 200 && r < 20 && g < 20 {
                        2
                    } else if r > 200 && g > 200 && b > 200 {
                        3
                    } else {
                        panic!("unexpected raw point color {:?}", (r, g, b, a))
                    };
                    colors[k] += 1;
                }
            }
            assert_eq!(colors, [1; 4]);
        }
        Topology::LineList => {
            assert!(
                regions.0 > 30 && regions.1 > 20,
                "independent disconnected segment visibility"
            );
            assert_eq!(regions.2, 0, "independent disconnected segment gap");
            assert!(
                fb.pixels()
                    .iter()
                    .any(|p| p[0] > 180 && p[1] < 90 && p[2] < 90)
            );
            assert!(
                fb.pixels()
                    .iter()
                    .any(|p| p[1] > 180 && p[0] < 90 && p[2] < 90)
            );
            assert!(
                fb.pixels()
                    .iter()
                    .any(|p| p[2] > 180 && p[0] < 90 && p[1] < 90)
            );
        }
        Topology::TriangleList => unreachable!(),
    }
    regions
}

fn exact(
    actual: &SoftwareFramebuffer,
    expected: &SoftwareFramebuffer,
    topology: Topology,
    label: &str,
) {
    let coverage = witness(actual, topology);
    assert_eq!(coverage, witness(expected, topology));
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
        "R62 CPU {label}: coverage={coverage:?} color_diff={color_diff} depth_diff={depth_diff}"
    );
    assert_eq!((color_diff, depth_diff), (0, 0));
}

fn same_geometry(a: &MeshData, b: &MeshData) {
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.indices(), b.indices());
    assert_eq!(a.vertices(), b.vertices());
    assert_eq!(a.colors(), b.colors());
}

fn glb_roundtrip(stage: &Stage, shape: &MeshData, fb: &SoftwareFramebuffer, label: &str) {
    let glb = GlbExport::new(stage).to_bytes().unwrap();
    let a = assets::load_glb(&glb).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    same_geometry(&p.mesh, shape);
    assert_eq!(p.colors.as_deref(), shape.colors());
    let back = Imported::glb(&glb).unwrap();
    exact(
        &render(&back.stage),
        fb,
        shape.topology(),
        &format!("{label} GLB reimport"),
    );
    println!(
        "R62 GLB {label}: bytes={} topology={:?} indices={} supported attributes exact",
        glb.len(),
        shape.topology(),
        shape.indices().len()
    );
}

fn probe(label: &str, result: &Result<String, MeshError>) {
    match result {
        Ok(text) => println!("R62 facade probe {label}: Ok(bytes={})", text.len()),
        Err(e) => println!("R62 facade probe {label}: Err({e:?})"),
    }
}

fn obj_reopen(
    text: &str,
    source: &MeshData,
    first_use: &[usize],
    indices: &[u32],
) -> assets::Asset {
    let a = assets::load_obj(text).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.mesh.topology(), source.topology());
    assert_eq!(p.mesh.indices(), indices);
    assert_eq!(p.mesh.vertices().len(), first_use.len());
    assert_eq!(occurrence_positions(&p.mesh), occurrence_positions(source));
    let src_colors = source.colors().unwrap();
    let got_colors = p.mesh.colors().unwrap();
    assert_eq!(p.colors.as_deref(), Some(got_colors));
    for ((v, got), &src) in p.mesh.vertices().iter().zip(got_colors).zip(first_use) {
        let prior = &source.vertices()[src];
        assert_eq!(v.position, prior.position);
        assert_eq!(v.uv, prior.uv);
        assert_eq!(v.normal, Vec3::ZERO);
        let color = src_colors[src];
        assert!((0..3).all(|k| (got[k] - color[k]).abs() < 1e-6));
        assert_eq!(
            got[3], 1.,
            "legacy RGB-only writer does not preserve source alpha"
        );
    }
    a
}

#[test]
fn r62_prior_official_cc0_topology_and_source_attributes() {
    let a = official();
    // Independent exact source position bytes and ordered glTF point/line streams.
    for (p, bytes) in HEX.iter().zip(BIN[132..].as_chunks::<12>().0) {
        let expected: [u8; 12] = std::array::from_fn(|i| p[i / 4].to_le_bytes()[i % 4]);
        assert_eq!(*bytes, expected);
    }
    assert_eq!(a.meshes[0].primitives[0].mesh.indices(), HEX_POINTS);
    assert_eq!(a.meshes[1].primitives[0].mesh.indices(), HEX_LINES);
    println!("R62 prior CC0 modes=7 vertices=76 indices=93 POINTS=7 LINES=6 exact source bytes");
}

#[test]
fn r62_prior_direct_raw_cpu_and_ordinary_glb_controls() {
    for (topology, name) in [
        (Topology::PointList, "direct points"),
        (Topology::LineList, "direct lines"),
    ] {
        let mesh = make(topology);
        let s = stage(mesh.clone());
        let fb = render(&s);
        let coverage = witness(&fb, topology);
        println!("R62 prior CPU {name}: coverage={coverage:?}");
        glb_roundtrip(&s, &mesh, &fb, name);
    }
}

#[test]
fn r62_desired_official_points_and_lines_obj_roundtrip() {
    let a = official();
    let point = &a.meshes[0].primitives[0].mesh;
    let line = &a.meshes[1].primitives[0].mesh;
    let p = to_obj(point);
    let l = to_obj(line);
    probe("official-points", &p);
    probe("official-lines", &l);
    let p = p.expect("R62 CC0 point primitive OBJ export must succeed");
    let l = l.unwrap();
    assert_eq!(
        p.lines()
            .filter(|s| s.starts_with("p "))
            .collect::<Vec<_>>(),
        ["p 1", "p 2", "p 3", "p 4", "p 5", "p 6", "p 7"]
    );
    assert_eq!(
        l.lines()
            .filter(|s| s.starts_with("l "))
            .collect::<Vec<_>>(),
        [
            "l 1/1 2/2",
            "l 1/1 3/3",
            "l 1/1 4/4",
            "l 1/1 5/5",
            "l 1/1 6/6",
            "l 1/1 7/7"
        ]
    );
    for (text, reference) in [(&p, point), (&l, line)] {
        let raw = assets::load_obj(text).unwrap();
        let m = &raw.meshes[0].primitives[0].mesh;
        assert_eq!(m.topology(), reference.topology());
        assert_eq!(m.indices(), reference.indices());
        assert_eq!(positions(m), HEX);
        assert_eq!(occurrence_positions(m), occurrence_positions(reference));
        assert!(m.colors().is_none());
        assert!(
            m.vertices()
                .iter()
                .all(|v| v.normal == Vec3::ZERO && v.uv == [0.; 2])
        );
    }
    println!(
        "R62 exact CC0 POINTS and LINES exported/reopened with ordered local positions and occurrences"
    );
}

fn desired(topology: Topology, name: &str, first_use: &[usize], indices: &[u32], failure: &str) {
    let mesh = make(topology);
    let s = stage(mesh.clone());
    let fb = render(&s);
    let coverage = witness(&fb, topology);
    println!("R62 desired CPU {name}: prior coverage={coverage:?}");
    let result = to_obj(&mesh);
    probe(name, &result);
    let text = result.expect(failure);
    let a = obj_reopen(&text, &mesh, first_use, indices);
    let expected = &a.meshes[0].primitives[0].mesh;
    let imported = Imported::obj(&text).unwrap();
    let node = imported.nodes[0].unwrap();
    assert_eq!(imported.nodes.len(), 1);
    let entries = imported.stage.node_bindings(node);
    assert_eq!(entries.len(), 1);
    same_geometry(
        imported.stage.meshes.get(entries[0].mesh).unwrap(),
        expected,
    );
    exact(&render(&imported.stage), &fb, topology, name);
    glb_roundtrip(&imported.stage, expected, &fb, name);
    println!(
        "R62 exact {name}: first-use vertices={} ordered indices={} RGB retained alpha omitted",
        first_use.len(),
        indices.len()
    );
}

#[test]
fn r62_desired_indexed_point_obj_cpu_and_glb_roundtrip() {
    desired(
        Topology::PointList,
        "OBJ points",
        &[3, 1, 0, 2],
        &[0, 1, 0, 2, 3],
        "R62 indexed point OBJ CPU export must succeed",
    );
}

#[test]
fn r62_desired_indexed_line_obj_cpu_and_glb_roundtrip() {
    desired(
        Topology::LineList,
        "OBJ lines",
        &[1, 0, 2, 4, 3],
        &[0, 1, 1, 2, 3, 4, 3, 4],
        "R62 indexed line OBJ CPU export must succeed",
    );
}

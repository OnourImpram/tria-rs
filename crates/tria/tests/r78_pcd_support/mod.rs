//! Independent authored ordinary PCD wire and retained native point controls.
use tria::{
    assets,
    export::GlbExport,
    geometry::{parse_ply, parse_stl, to_ply, to_ply_bounded},
    prelude::*,
};

pub const CAP: usize = 8 * 1024 * 1024;
pub const HEADER_CAP: usize = 16 * 1024;
pub const POINT_CAP: usize = 250_000;
const POS: [[f32; 3]; 4] = [
    [-0.75, -0.5, 0.],
    [0.75, -0.5, 0.25],
    [-0.75, -0.5, 0.],
    [0.25, 0.75, -0.125],
];
const NORMAL: [[f32; 3]; 4] = [[0., 0., 1.], [0., 1., 0.], [1., 0., 0.], [0., 0., -1.]];
const RGB: [[u8; 3]; 4] = [[255, 0, 0], [0, 255, 0], [0, 0, 255], [128, 64, 32]];
const LINEAR_RGB: [[f64; 3]; 4] = [
    [1., 0., 0.],
    [0., 1., 0.],
    [0., 0., 1.],
    [
        0.21586050011389926,
        0.05126945837404324,
        0.014443843596092545,
    ],
];
const PLAIN_PLY: &[u8] = b"ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nend_header\n-0.75 -0.5 0\n0.75 -0.5 0.25\n-0.75 -0.5 0\n0.25 0.75 -0.125\n";
const COLOR_PLY: &[u8] = b"ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n-0.75 -0.5 0 0 0 1 255 0 0\n0.75 -0.5 0.25 0 1 0 0 255 0\n-0.75 -0.5 0 1 0 0 0 0 255\n0.25 0.75 -0.125 0 0 -1 128 64 32\n";
const STL: &[u8] = b"solid retained\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\nendloop\nendfacet\nendsolid retained\n";
pub struct Sample {
    pub name: &'static str,
    pub bytes: &'static [u8],
    pub len: usize,
    pub fnv: u64,
    pub colored: bool,
}
pub const SAMPLES: [Sample; 6] = [
    Sample {
        name: "plain-ascii",
        bytes: include_bytes!("../../fixtures/r78-pcd/plain-ascii.pcd"),
        len: 176,
        fnv: 10706334923072540149,
        colored: false,
    },
    Sample {
        name: "plain-binary",
        bytes: include_bytes!("../../fixtures/r78-pcd/plain-binary.pcd"),
        len: 167,
        fnv: 7907082595168768351,
        colored: false,
    },
    Sample {
        name: "rgb-u-ascii",
        bytes: include_bytes!("../../fixtures/r78-pcd/rgb-u-ascii.pcd"),
        len: 325,
        fnv: 9368458025861330814,
        colored: true,
    },
    Sample {
        name: "rgb-u-binary",
        bytes: include_bytes!("../../fixtures/r78-pcd/rgb-u-binary.pcd"),
        len: 328,
        fnv: 10944494759900393810,
        colored: true,
    },
    Sample {
        name: "rgb-f-ascii",
        bytes: include_bytes!("../../fixtures/r78-pcd/rgb-f-ascii.pcd"),
        len: 358,
        fnv: 16059140242247983115,
        colored: true,
    },
    Sample {
        name: "rgb-f-binary",
        bytes: include_bytes!("../../fixtures/r78-pcd/rgb-f-binary.pcd"),
        len: 328,
        fnv: 3065126385154535749,
        colored: true,
    },
];

pub fn fnv(bytes: impl IntoIterator<Item = u8>) -> u64 {
    bytes.into_iter().fold(0xcbf29ce484222325, |hash, b| {
        (hash ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}

fn manual(colored: bool) -> MeshData {
    let vertices = POS
        .into_iter()
        .zip(NORMAL)
        .map(|(p, n)| Vertex {
            position: Vec3::from_array(p),
            normal: if colored {
                Vec3::from_array(n)
            } else {
                Vec3::ZERO
            },
            uv: [0.; 2],
        })
        .collect();
    let mut m = MeshData::from_points(vertices, vec![0, 1, 2, 3]).unwrap();
    if colored {
        let colors = RGB
            .into_iter()
            .map(|[r, g, b]| {
                let c = Color::from_srgb(
                    f32::from(r) / 255.,
                    f32::from(g) / 255.,
                    f32::from(b) / 255.,
                    1.,
                );
                [c.r, c.g, c.b, c.a]
            })
            .collect();
        m.set_colors(Some(colors)).unwrap();
    }
    m
}

pub fn verify_streams(m: &MeshData, colored: bool) {
    assert_eq!(m.topology(), Topology::PointList);
    assert_eq!(m.indices(), [0, 1, 2, 3]);
    assert_eq!(m.vertices().len(), 4);
    assert_eq!(m.vertices()[0].position, m.vertices()[2].position);
    for (i, v) in m.vertices().iter().enumerate() {
        assert_eq!(v.position, Vec3::from_array(POS[i]));
        assert_eq!(
            v.normal,
            if colored {
                Vec3::from_array(NORMAL[i])
            } else {
                Vec3::ZERO
            }
        );
        assert_eq!(v.uv, [0.; 2]);
    }
    if colored {
        let colors = m.colors().unwrap();
        assert_eq!(colors.len(), 4);
        assert_eq!(colors[0], [1., 0., 0., 1.]);
        assert_eq!(colors[1], [0., 1., 0., 1.]);
        assert_eq!(colors[2], [0., 0., 1., 1.]);
        for (c, reference) in colors.iter().zip(LINEAR_RGB) {
            assert_eq!(c[3], 1.);
            for (v, expected) in c[..3].iter().zip(reference) {
                assert!((f64::from(*v) - expected).abs() <= 0.000_001);
            }
        }
    } else {
        assert!(m.colors().is_none());
    }
    assert!(m.tangents().is_none() && m.uv1().is_none() && m.source_uv0().is_none());
    assert!(m.joints().is_none() && m.weights().is_none() && m.morph_targets().is_empty());
}

fn stage(m: MeshData) -> Stage {
    let mut s = Stage::default();
    let mesh = s.meshes.insert(m);
    let mat = s.materials.insert(Material {
        unlit: true,
        ..Material::default()
    });
    let n = s
        .scene
        .add_root(Node::new("original ordered PCD points"))
        .unwrap();
    s.attach(n, mesh, mat).unwrap();
    s
}

fn render(s: &Stage, workers: usize) -> SoftwareFramebuffer {
    let mut f = s
        .extract(
            Mat4::from_translation(Vec3::new(0., 0., 0.5)),
            Vec3::Z * 2.,
            false,
        )
        .unwrap();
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

#[derive(Debug, PartialEq, Eq)]
pub struct Proof {
    pub rgba: u64,
    pub depth: u64,
    pub covered: usize,
    pub glb: u64,
    pub glb_bytes: usize,
    pub ply: u64,
}

pub fn prove(m: &MeshData, colored: bool) -> Proof {
    verify_streams(m, colored);
    let expected = manual(colored);
    assert_eq!(*m, expected);
    let independent = stage(expected.clone());
    let actual = stage(m.clone());
    let reference = render(&independent, 1);
    let one = render(&actual, 1);
    let four = render(&actual, 4);
    assert_eq!(reference.pixels(), one.pixels());
    assert_eq!(reference.depth(), one.depth());
    assert_eq!(one.pixels(), four.pixels());
    assert_eq!(one.depth(), four.depth());
    let occupied = one.depth().iter().filter(|&&v| v < 1.).count();
    assert_eq!(occupied, 3, "four ordered points with one coincident pair");
    assert!(one.pixels().iter().any(|v| v[..3].iter().any(|&c| c > 40)));
    let glb = GlbExport::new(&actual).to_bytes().unwrap();
    assert_eq!(glb, GlbExport::new(&independent).to_bytes().unwrap());
    assert_eq!(&glb[..4], b"glTF");
    let json_len = u32::from_le_bytes(glb[12..16].try_into().unwrap()) as usize;
    assert!(
        std::str::from_utf8(&glb[20..20 + json_len])
            .unwrap()
            .contains("\"mode\":0")
    );
    let a = assets::load_glb(&glb).unwrap();
    assert_eq!(a.meshes.len(), 1);
    assert_eq!(a.meshes[0].primitives.len(), 1);
    let p = &a.meshes[0].primitives[0];
    assert_eq!(p.mesh, *m);
    assert_eq!(p.colors.as_deref(), m.colors());
    let old_ply = to_ply(m).unwrap();
    assert_eq!(to_ply_bounded(m, CAP).unwrap(), old_ply);
    Proof {
        rgba: fnv(one.pixels().iter().flatten().copied()),
        depth: fnv(one.depth().iter().flat_map(|v| v.to_bits().to_le_bytes())),
        covered: occupied,
        glb: fnv(glb.iter().copied()),
        glb_bytes: glb.len(),
        ply: fnv(old_ply),
    }
}

pub fn healthy() -> [Proof; 2] {
    // Exact independent fixture bytes are verified by the old healthy path as well.
    for s in &SAMPLES {
        assert_eq!(s.bytes.len(), s.len);
        assert_eq!(fnv(s.bytes.iter().copied()), s.fnv);
        assert_eq!(s.colored, s.name.starts_with("rgb-"));
        assert!(s.bytes.len() < HEADER_CAP && parse_ply(s.bytes).is_err());
    }
    let m = manual(false);
    assert_eq!(parse_ply(PLAIN_PLY).unwrap(), m);
    let c = manual(true);
    assert_eq!(parse_ply(COLOR_PLY).unwrap(), c);
    let old = parse_stl(STL).unwrap();
    assert_eq!(old.topology(), Topology::TriangleList);
    assert_eq!(old.triangle_count(), 1);
    assert!(old.colors().is_none());
    let proofs = [prove(&m, false), prove(&c, true)];
    assert!(m.vertices().len() < POINT_CAP && c.vertices().len() < POINT_CAP);
    proofs
}

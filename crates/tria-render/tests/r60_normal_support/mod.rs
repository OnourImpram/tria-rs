use std::sync::Arc;
use tria_geometry::{MeshData, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, ShadingModel, SoftwareFramebuffer};
use tria_scene::{Node, NodeId, Scene};

pub fn authored() -> MeshData {
    let p = [
        [-0.5, 0., 0.125],
        [0.5, 0., 0.125],
        [-0.5, 0.125, 0.125],
        [-0.5, -0.125, 0.625],
    ];
    MeshData::from_vertices(
        p.into_iter()
            .enumerate()
            .map(|(i, p)| Vertex {
                position: Vec3::new(p[0], p[1], p[2]),
                normal: Vec3::Y,
                uv: [i as f32 / 8., -0.0],
            })
            .collect(),
        vec![0, 1, 2, 0, 3, 1],
    )
    .unwrap()
    .with_colors(vec![[1., 1., 1., 1.]; 4])
    .unwrap()
}

pub fn manual(src: &MeshData) -> MeshData {
    // Cross sums independently specified from the two authored triangles:
    // shared (0,1/2,1/4), first face (0,0,1/8), second (0,1/2,1/8).
    let shared = Vec3::new(0., (2. / 5_f64.sqrt()) as f32, (1. / 5_f64.sqrt()) as f32);
    let b = Vec3::new(0., (4. / 17_f64.sqrt()) as f32, (1. / 17_f64.sqrt()) as f32);
    let normals = [shared, shared, Vec3::Z, b];
    MeshData::from_vertices(
        src.vertices()
            .iter()
            .zip(normals)
            .map(|(v, normal)| Vertex { normal, ..*v })
            .collect(),
        src.indices().to_vec(),
    )
    .unwrap()
    .with_colors(src.colors().unwrap().to_vec())
    .unwrap()
}

fn frame(mesh: MeshData, node: NodeId) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0., 0., 0., 1.];
    f.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material {
                shading_model: ShadingModel::Normal,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
    f
}

fn image(f: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(129, 97).unwrap();
    out.render_with_workers(f, workers).unwrap();
    out
}

fn fnv(bytes: impl IntoIterator<Item = u8>) -> u64 {
    bytes.into_iter().fold(0xcbf29ce484222325, |h, b| {
        (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}

pub fn assert_render(src: &MeshData, candidate: MeshData) {
    let before = src.clone();
    let reference = manual(src);
    // Independent frame contents represent the same logical node.
    let mut s = Scene::new();
    let node = s.add_root(Node::new("normal rebuild")).unwrap();
    let source_frame = frame(src.clone(), node);
    let reference_frame = frame(reference, node);
    let candidate_frame = frame(candidate, node);
    let source = image(&source_frame, 1);
    let a = image(&candidate_frame, 1);
    let b = image(&reference_frame, 1);
    let c = image(&candidate_frame, 4);
    assert_eq!(a.pixels(), b.pixels());
    assert_eq!(a.depth(), b.depth());
    assert_eq!(a.pixels(), c.pixels());
    assert_eq!(a.depth(), c.depth());
    assert_eq!(a.depth(), source.depth());
    let cover = a.depth().iter().filter(|d| **d < 1.).count();
    let changed = a
        .pixels()
        .iter()
        .zip(source.pixels())
        .filter(|(x, y)| x != y)
        .count();
    assert!(cover > 100 && changed > 100);
    assert_eq!(
        candidate_frame.triangle_world_bounds().unwrap(),
        source_frame.triangle_world_bounds().unwrap()
    );
    for (y, t) in [(0.0625, 0), (-0.0625, 1)] {
        let ray = Ray::new(Vec3::new(-0.25, y, 1.), -Vec3::Z).unwrap();
        let old = source_frame.pick(ray).unwrap();
        let actual = candidate_frame.picker().unwrap().pick(ray).unwrap();
        let expected = reference_frame.pick(ray).unwrap();
        assert_eq!(old.triangle, t);
        assert_eq!(actual, expected);
        assert_eq!(candidate_frame.pick(ray), Some(actual));
        assert_eq!(
            (actual.triangle, actual.distance, actual.position, actual.uv),
            (old.triangle, old.distance, old.position, old.uv)
        );
    }
    assert_eq!(src, &before);
    println!(
        "R60_NORMAL_RENDER covered={cover} changed={changed} rgba_reference_exact=true depth_exact=true worker_exact=true picks_exact=true source_exact=true rgba={:016x} depth={:016x}",
        fnv(a.rgba8().iter().copied()),
        fnv(a.depth().iter().flat_map(|d| d.to_bits().to_le_bytes()))
    );
    if let Some(path) = std::env::var_os("TRIA_R60_NORMAL_DIR") {
        let dir = std::path::PathBuf::from(path);
        std::fs::write(dir.join("r60-smooth-normal.rgba"), a.rgba8()).unwrap();
        std::fs::write(
            dir.join("r60-smooth-normal.depth-f32le"),
            a.depth()
                .iter()
                .flat_map(|d| d.to_bits().to_le_bytes())
                .collect::<Vec<_>>(),
        )
        .unwrap();
    }
}

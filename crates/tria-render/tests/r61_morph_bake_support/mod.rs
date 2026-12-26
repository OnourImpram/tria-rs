//! Independent positive dyadic CPU pose reference; no product calls in this module.
use std::sync::Arc;
use tria_geometry::{Aabb, MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, ShadingModel, SoftwareFramebuffer};
use tria_scene::{Node, NodeId, Scene};

pub const WEIGHTS: [[f32; 3]; 4] = [[0., 0., 0.], [1., 0., 0.], [0.5, -0.5, 0.], [0., 1., 0.]];
pub fn matrix() -> Mat4 {
    Mat4::from_cols([
        0.5, 0., 0., 0., 0.25, 0.5, 0., 0., 0., 0., 0.5, 0., 0.125, -0.125, 0.125, 1.,
    ])
}
fn v([x, y, z]: [f32; 3]) -> Vec3 {
    Vec3::new(x, y, z)
}
fn mesh(base: [[f32; 3]; 3], a: [f32; 3], b: [[f32; 3]; 3]) -> MeshData {
    let mut mesh = MeshData::from_vertices(
        base.into_iter()
            .zip([[0., 0.], [1., 0.], [0., 1.]])
            .map(|(p, uv)| Vertex {
                position: v(p),
                normal: Vec3::Z,
                uv,
            })
            .collect(),
        vec![0, 1, 2],
    )
    .unwrap();
    mesh.set_tangents(Some(vec![[1., 0., 0., 1.]; 3])).unwrap();
    mesh.set_colors(Some(vec![[0.5, 0.25, 0.75, 1.]; 3]))
        .unwrap();
    mesh.set_morph_targets(vec![
        MorphTarget {
            position_deltas: vec![a; 3],
            name: Some("A".into()),
            ..Default::default()
        },
        MorphTarget {
            position_deltas: b.to_vec(),
            name: Some("B".into()),
            ..Default::default()
        },
        MorphTarget {
            name: Some("Empty channel".into()),
            ..Default::default()
        },
    ])
    .unwrap();
    mesh
}
pub fn source() -> MeshData {
    mesh(
        [[-0.5, -0.5, 0.25], [0.5, -0.5, 0.25], [-0.5, 0.5, 0.25]],
        [0.125, 0., 0.125],
        [[0., 0.125, 0.], [0.125, 0., 0.], [0., -0.125, 0.125]],
    )
}
pub fn manual() -> MeshData {
    mesh(
        [
            [-0.25, -0.375, 0.25],
            [0.25, -0.375, 0.25],
            [0., 0.125, 0.25],
        ],
        [0.0625, 0., 0.0625],
        [
            [0.03125, 0.0625, 0.],
            [0.0625, 0., 0.],
            [-0.03125, -0.0625, 0.0625],
        ],
    )
}
fn pose(state: usize) -> [Vec3; 3] {
    [
        [
            [-0.25, -0.375, 0.25],
            [0.25, -0.375, 0.25],
            [0., 0.125, 0.25],
        ],
        [
            [-0.1875, -0.375, 0.3125],
            [0.3125, -0.375, 0.3125],
            [0.0625, 0.125, 0.3125],
        ],
        [
            [-0.234375, -0.40625, 0.28125],
            [0.25, -0.375, 0.28125],
            [0.046875, 0.15625, 0.25],
        ],
        [
            [-0.21875, -0.3125, 0.25],
            [0.3125, -0.375, 0.25],
            [-0.03125, 0.0625, 0.3125],
        ],
    ][state]
        .map(v)
}
fn frame(node: NodeId, mesh: MeshData, transform: Mat4, weights: [f32; 3]) -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0., 0., 0., 1.];
    let mut draw = Draw::new(
        node,
        Arc::new(mesh),
        Arc::new(Material {
            shading_model: ShadingModel::Unlit,
            ..Default::default()
        }),
        transform,
    )
    .unwrap();
    draw.morph_weights = weights.to_vec();
    frame.draws.push(draw);
    frame
}
fn image(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(129, 97).unwrap();
    out.render_with_workers(frame, workers).unwrap();
    out
}
fn fnv(bytes: impl IntoIterator<Item = u8>) -> u64 {
    bytes.into_iter().fold(0xcbf29ce484222325, |h, b| {
        (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}
pub fn assert_render(src: &MeshData, candidate: &MeshData, phase: &str) {
    let before = src.clone();
    let reference = manual();
    let node = Scene::new()
        .add_root(Node::new("same logical morph mesh"))
        .unwrap();
    let mut distinct = std::collections::BTreeSet::new();
    for (state, weights) in WEIGHTS.into_iter().enumerate() {
        let old = frame(node, src.clone(), matrix(), weights);
        let expected = frame(node, reference.clone(), Mat4::IDENTITY, weights);
        let actual = frame(node, candidate.clone(), Mat4::IDENTITY, weights);
        let a = image(&actual, 1);
        let b = image(&expected, 1);
        let c = image(&old, 1);
        let d = image(&actual, 4);
        assert_eq!(a.rgba8(), b.rgba8());
        assert_eq!(a.rgba8(), c.rgba8());
        assert_eq!(a.rgba8(), d.rgba8());
        assert_eq!(a.depth(), b.depth());
        assert_eq!(a.depth(), c.depth());
        assert_eq!(a.depth(), d.depth());
        let covered = a.depth().iter().filter(|&&z| z < 1.).count();
        assert!(covered > 100);
        let p = pose(state);
        let lo = p.into_iter().reduce(Vec3::min).unwrap();
        let hi = p.into_iter().reduce(Vec3::max).unwrap();
        let expected_bounds = Some(Aabb::new(lo, hi).unwrap());
        for f in [&old, &expected, &actual] {
            assert_eq!(f.triangle_world_bounds().unwrap(), expected_bounds);
        }
        let point = p[0] * 0.5 + p[1] * 0.25 + p[2] * 0.25;
        let ray = Ray::new(Vec3::new(point.x, point.y, 1.), -Vec3::Z).unwrap();
        let hit = actual.pick(ray).unwrap();
        assert_eq!(actual.picker().unwrap().pick(ray), Some(hit));
        assert_eq!(expected.pick(ray), Some(hit));
        for found in [hit, old.pick(ray).unwrap()] {
            assert_eq!((found.node, found.draw, found.triangle), (node, 0, 0));
            assert!((found.position - point).length() < 2e-6);
            assert!((found.distance - (1. - point.z)).abs() < 2e-6);
            assert!((found.uv[0] - 0.25).abs() < 2e-6 && (found.uv[1] - 0.25).abs() < 2e-6);
        }
        let rgba = fnv(a.rgba8().iter().copied());
        let depth = fnv(a.depth().iter().flat_map(|z| z.to_bits().to_le_bytes()));
        distinct.insert((rgba, depth));
        println!(
            "R61_AFFINE_RENDER phase={phase} state={state} covered={covered} rgba={rgba:016x} depth={depth:016x} bounds=true pick=true workers=true exact=true"
        );
        if let Some(dir) = std::env::var_os("TRIA_R61_MORPH_BAKE_DIR") {
            let dir = std::path::PathBuf::from(dir);
            std::fs::write(dir.join(format!("{phase}-{state}.rgba")), a.rgba8()).unwrap();
            std::fs::write(
                dir.join(format!("{phase}-{state}.depth-f32le")),
                a.depth()
                    .iter()
                    .flat_map(|z| z.to_bits().to_le_bytes())
                    .collect::<Vec<_>>(),
            )
            .unwrap();
        }
    }
    assert_eq!(distinct.len(), 4);
    assert_eq!(src, &before);
}

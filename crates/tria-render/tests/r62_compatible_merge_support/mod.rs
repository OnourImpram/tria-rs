//! Independent two-draw vs literal index-remapped single-draw pose control.
use std::sync::Arc;
use tria_geometry::{Aabb, MeshData, MorphTarget, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, ShadingModel, SoftwareFramebuffer};
use tria_scene::{Node, NodeId, Scene};
const WEIGHTS: [[f32; 3]; 4] = [[0., 0., 0.], [1., 0., 0.], [0.5, -0.5, 0.], [0., 1., 0.]];
fn v([x, y, z]: [f32; 3]) -> Vec3 {
    Vec3::new(x, y, z)
}
pub fn source(right: bool) -> MeshData {
    let positions: &[[f32; 3]] = if right {
        &[[0.25, -0.25, 0.25], [0.75, -0.25, 0.25], [0.25, 0.25, 0.25]]
    } else {
        &[
            [-0.75, -0.25, 0.25],
            [-0.25, -0.25, 0.25],
            [-0.75, 0.25, 0.25],
            [-0.875, 0.75, 0.5],
        ]
    };
    let n = positions.len();
    let mut m = MeshData::from_vertices(
        positions
            .iter()
            .enumerate()
            .map(|(i, &p)| Vertex {
                position: v(p),
                normal: Vec3::Z,
                uv: [i as f32 / 8., if right { 0.75 } else { 0. }],
            })
            .collect(),
        if right { vec![2, 0, 1] } else { vec![0, 1, 2] },
    )
    .unwrap();
    m.set_colors(Some(
        (0..n)
            .map(|i| [if right { 0.5 } else { 0.25 }, i as f32 / 8., 0.75, 1.])
            .collect(),
    ))
    .unwrap();
    m.set_tangents(Some(vec![[1., 0., 0., if right { -1. } else { 1. }]; n]))
        .unwrap();
    m.set_morph_targets(vec![
        MorphTarget {
            name: Some("Pulse".into()),
            position_deltas: vec![[if right { -0.125 } else { 0.125 }, 0., 0.]; n],
            normal_deltas: vec![
                if right {
                    [0., -0.125, 0.]
                } else {
                    [0.125, 0., 0.]
                };
                n
            ],
            tangent_deltas: vec![[0., if right { -0.125 } else { 0.125 }, 0.]; n],
        },
        MorphTarget {
            name: Some("Lift".into()),
            position_deltas: (0..n)
                .map(|i| {
                    [
                        0.,
                        (i % 2) as f32 * 0.0625,
                        if right { 0.0625 } else { 0.125 },
                    ]
                })
                .collect(),
            ..Default::default()
        },
        MorphTarget {
            name: Some("Named Empty".into()),
            ..Default::default()
        },
    ])
    .unwrap();
    m
}
pub fn manual(a: &MeshData, b: &MeshData) -> MeshData {
    let mut m = MeshData::from_vertices(
        [a.vertices(), b.vertices()].concat(),
        vec![0, 1, 2, 6, 4, 5],
    )
    .unwrap();
    m.set_colors(Some([a.colors().unwrap(), b.colors().unwrap()].concat()))
        .unwrap();
    m.set_tangents(Some(
        [a.tangents().unwrap(), b.tangents().unwrap()].concat(),
    ))
    .unwrap();
    m.set_morph_targets(
        a.morph_targets()
            .iter()
            .zip(b.morph_targets())
            .map(|(l, r)| MorphTarget {
                name: l.name.clone(),
                position_deltas: [l.position_deltas.as_slice(), r.position_deltas.as_slice()]
                    .concat(),
                normal_deltas: [l.normal_deltas.as_slice(), r.normal_deltas.as_slice()].concat(),
                tangent_deltas: [l.tangent_deltas.as_slice(), r.tangent_deltas.as_slice()].concat(),
            })
            .collect(),
    )
    .unwrap();
    m
}
fn frame(node: NodeId, meshes: &[&MeshData], weights: [f32; 3]) -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0., 0., 0., 1.];
    let material = Arc::new(Material {
        shading_model: ShadingModel::Unlit,
        ..Default::default()
    });
    for m in meshes {
        let mut draw = Draw::new(
            node,
            Arc::new((**m).clone()),
            material.clone(),
            Mat4::IDENTITY,
        )
        .unwrap();
        draw.morph_weights = weights.to_vec();
        f.draws.push(draw);
    }
    f
}
fn image(f: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(129, 97).unwrap();
    out.render_with_workers(f, workers).unwrap();
    out
}
fn fnv(b: impl IntoIterator<Item = u8>) -> u64 {
    b.into_iter().fold(0xcbf29ce484222325, |h, x| {
        (h ^ u64::from(x)).wrapping_mul(0x100000001b3)
    })
}
// Independent represented positions for actual referenced triangle, in original index order.
// No dependency on merged arrays or renderer deformation.
fn pose(right: bool, w: [f32; 3]) -> [Vec3; 3] {
    let base = if right {
        [[0.25, -0.25, 0.25], [0.75, -0.25, 0.25], [0.25, 0.25, 0.25]]
    } else {
        [
            [-0.75, -0.25, 0.25],
            [-0.25, -0.25, 0.25],
            [-0.75, 0.25, 0.25],
        ]
    };
    let pulse = if right { -0.125 } else { 0.125 };
    let lift = if right { 0.0625 } else { 0.125 };
    let p = [0, 1, 2]
        .map(|i| v(base[i]) + Vec3::new(pulse * w[0], (i % 2) as f32 * 0.0625 * w[1], lift * w[1]));
    if right { [p[2], p[0], p[1]] } else { p }
}
pub fn assert_render(a: &MeshData, b: &MeshData, joined: &MeshData, phase: &str) {
    let (aa, bb) = (a.clone(), b.clone());
    let manual = manual(a, b);
    let node = Scene::new()
        .add_root(Node::new("one logical mesh"))
        .unwrap();
    let mut distinct = std::collections::BTreeSet::new();
    for (state, w) in WEIGHTS.into_iter().enumerate() {
        let separate = frame(node, &[a, b], w);
        let expected = frame(node, &[&manual], w);
        let actual = frame(node, &[joined], w);
        let current = image(&actual, 1);
        let old = image(&separate, 1);
        let reference = image(&expected, 1);
        let parallel = image(&actual, 4);
        for other in [&old, &reference, &parallel] {
            assert_eq!(current.rgba8(), other.rgba8());
            assert_eq!(current.depth(), other.depth());
        }
        let cover = current.depth().iter().filter(|&&z| z < 1.).count();
        assert!(cover > 200);
        let left = pose(false, w);
        let right = pose(true, w);
        let all = left.into_iter().chain(right);
        let lo = all.clone().reduce(Vec3::min).unwrap();
        let hi = all.reduce(Vec3::max).unwrap();
        let bound = Aabb::new(lo, hi);
        for f in [&separate, &expected, &actual] {
            assert_eq!(f.triangle_world_bounds().unwrap(), bound);
        }
        for (index, p) in [left, right].into_iter().enumerate() {
            let target = p[0] * 0.5 + p[1] * 0.25 + p[2] * 0.25;
            let ray = Ray::new(Vec3::new(target.x, target.y, 1.), -Vec3::Z).unwrap();
            let hit = actual.pick(ray).unwrap();
            let prior = separate.pick(ray).unwrap();
            assert_eq!(actual.picker().unwrap().pick(ray), Some(hit));
            assert_eq!(expected.pick(ray), Some(hit));
            assert_eq!((prior.node, prior.draw, prior.triangle), (node, index, 0));
            assert_eq!((hit.node, hit.draw, hit.triangle), (node, 0, index));
            let u = if index == 0 { 0.09375 } else { 0.15625 };
            for p in [hit, prior] {
                assert!((p.position - target).length() < 2e-6);
                assert!((p.distance - (1. - target.z)).abs() < 2e-6);
                assert!((p.uv[0] - u).abs() < 2e-6);
                assert!((p.uv[1] - if index == 0 { 0. } else { 0.75 }).abs() < 2e-6);
            }
        }
        let rgba = fnv(current.rgba8().iter().copied());
        let depth = fnv(current
            .depth()
            .iter()
            .flat_map(|v| v.to_bits().to_le_bytes()));
        distinct.insert((rgba, depth));
        println!(
            "R62_MERGE_RENDER phase={phase} state={state} covered={cover} rgba={rgba:016x} depth={depth:016x} bounds=true picks=true workers=true exact=true"
        );
        if let Some(dir) = std::env::var_os("TRIA_R62_COMPATIBLE_MERGE_DIR") {
            let dir = std::path::PathBuf::from(dir);
            std::fs::write(dir.join(format!("{phase}-{state}.rgba")), current.rgba8()).unwrap();
            std::fs::write(
                dir.join(format!("{phase}-{state}.depth-f32le")),
                current
                    .depth()
                    .iter()
                    .flat_map(|d| d.to_bits().to_le_bytes())
                    .collect::<Vec<_>>(),
            )
            .unwrap();
        }
    }
    assert_eq!(distinct.len(), 4);
    assert_eq!(a, &aa);
    assert_eq!(b, &bb);
}

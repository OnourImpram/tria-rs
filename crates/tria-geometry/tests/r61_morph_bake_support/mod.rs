//! Independent represented dyadic source and baked fixture.
use tria_geometry::{Aabb, MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};

pub const WEIGHTS: [[f32; 3]; 4] = [[0., 0., 0.], [1., 0., 0.], [0.5, -0.5, 0.], [0., 1., 0.]];
pub fn v([x, y, z]: [f32; 3]) -> Vec3 {
    Vec3::new(x, y, z)
}
pub fn matrix(reflected: bool) -> Mat4 {
    Mat4::from_cols([
        if reflected { -0.5 } else { 0.5 },
        0.,
        0.,
        0.,
        0.25,
        0.5,
        0.,
        0.,
        0.,
        0.,
        0.5,
        0.,
        0.125,
        -0.125,
        0.125,
        1.,
    ])
}
fn rich(base: [[f32; 3]; 3], a: [f32; 3], b: [[f32; 3]; 3], reflected: bool) -> MeshData {
    let mut mesh = MeshData::from_vertices(
        base.into_iter()
            .zip([[-0., 0.], [1., -0.], [0., 1.]])
            .map(|(p, uv)| Vertex {
                position: v(p),
                normal: Vec3::Z,
                uv,
            })
            .collect(),
        if reflected {
            vec![0, 2, 1]
        } else {
            vec![0, 1, 2]
        },
    )
    .unwrap();
    mesh.set_tangents(Some(vec![
        if reflected {
            [-1., 0., 0., -1.]
        } else {
            [1., 0., 0., 1.]
        };
        3
    ]))
    .unwrap();
    mesh.set_uv1(Some(vec![[0., -0.], [0.5, 0.], [0., 0.5]]))
        .unwrap();
    mesh.set_source_uv0(Some(vec![[-0., 0.], [0.25, 0.], [0., 0.25]]))
        .unwrap();
    mesh.set_colors(Some(vec![
        [1., 0., 0., 1.],
        [0., 1., 0., 0.5],
        [0., 0., 1., 1.],
    ]))
    .unwrap();
    mesh.set_morph_targets(vec![
        MorphTarget {
            name: Some("A".into()),
            position_deltas: vec![a; 3],
            ..Default::default()
        },
        MorphTarget {
            name: Some("B".into()),
            position_deltas: b.to_vec(),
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
    rich(
        [[-0.5, -0.5, 0.25], [0.5, -0.5, 0.25], [-0.5, 0.5, 0.25]],
        [0.125, 0., 0.125],
        [[0., 0.125, 0.], [0.125, 0., 0.], [0., -0.125, 0.125]],
        false,
    )
}
// Literal independent dyadic tables, not MeshData or Mat4 transformation.
pub fn manual(reflected: bool) -> MeshData {
    if reflected {
        rich(
            [
                [0.25, -0.375, 0.25],
                [-0.25, -0.375, 0.25],
                [0.5, 0.125, 0.25],
            ],
            [-0.0625, 0., 0.0625],
            [
                [0.03125, 0.0625, 0.],
                [-0.0625, 0., 0.],
                [-0.03125, -0.0625, 0.0625],
            ],
            true,
        )
    } else {
        rich(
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
            false,
        )
    }
}
pub fn plain(mesh: &MeshData) -> MeshData {
    let mut out = mesh.clone();
    out.set_morph_targets(Vec::new()).unwrap();
    out
}
pub fn pose(reflected: bool, state: usize) -> [[f32; 3]; 3] {
    if reflected {
        [
            [
                [0.25, -0.375, 0.25],
                [-0.25, -0.375, 0.25],
                [0.5, 0.125, 0.25],
            ],
            [
                [0.1875, -0.375, 0.3125],
                [-0.3125, -0.375, 0.3125],
                [0.4375, 0.125, 0.3125],
            ],
            [
                [0.203125, -0.40625, 0.28125],
                [-0.25, -0.375, 0.28125],
                [0.484375, 0.15625, 0.25],
            ],
            [
                [0.28125, -0.3125, 0.25],
                [-0.3125, -0.375, 0.25],
                [0.46875, 0.0625, 0.3125],
            ],
        ][state]
    } else {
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
    }
}
pub fn same(a: &MeshData, b: &MeshData) {
    assert_eq!(a, b);
    for (v, w) in a.vertices().iter().zip(b.vertices()) {
        assert_eq!(v.uv.map(f32::to_bits), w.uv.map(f32::to_bits));
    }
    for (a, b) in [(a.uv1(), b.uv1()), (a.source_uv0(), b.source_uv0())] {
        assert_eq!(
            a.map(|s| s.iter().map(|x| x.map(f32::to_bits)).collect::<Vec<_>>()),
            b.map(|s| s.iter().map(|x| x.map(f32::to_bits)).collect::<Vec<_>>())
        );
    }
    assert_eq!(
        a.colors()
            .map(|s| s.iter().map(|x| x.map(f32::to_bits)).collect::<Vec<_>>()),
        b.colors()
            .map(|s| s.iter().map(|x| x.map(f32::to_bits)).collect::<Vec<_>>())
    );
}
pub fn assert_bake(mesh: &MeshData, reflected: bool) {
    mesh.validate().unwrap();
    same(mesh, &manual(reflected));
    assert!(!mesh.has_constant_vertex_alpha());
    assert!(mesh.active_skin_joints().is_empty());
    assert!(!mesh.is_fully_weighted());
    let [a, b, c]: [u32; 3] = mesh.indices().try_into().unwrap();
    let p = [a, b, c].map(|i| mesh.vertices()[i as usize].position);
    assert!((p[1] - p[0]).cross(p[2] - p[0]).dot(Vec3::Z) > 0.);
    for (state, weights) in WEIGHTS.into_iter().enumerate() {
        let expected = pose(reflected, state);
        let actual: [[f32; 3]; 3] = std::array::from_fn(|i| {
            std::array::from_fn(|k| {
                mesh.vertices()[i].position.to_array()[k]
                    + weights[0] * mesh.morph_targets()[0].position_deltas[i][k]
                    + weights[1] * mesh.morph_targets()[1].position_deltas[i][k]
            })
        });
        assert_eq!(actual, expected);
        let mut lo = mesh.bounds().unwrap().min();
        let mut hi = mesh.bounds().unwrap().max();
        for (target, w) in mesh.morph_targets().iter().zip(weights) {
            if target.position_deltas.is_empty() {
                continue;
            }
            let d: Vec<_> = target.position_deltas.iter().map(|&d| v(d) * w).collect();
            lo += d.iter().copied().reduce(Vec3::min).unwrap();
            hi += d.iter().copied().reduce(Vec3::max).unwrap();
        }
        let bound = Aabb::new(lo, hi).unwrap();
        assert_eq!(mesh.morphed_bounds(&weights), Some(bound));
        assert!(expected.into_iter().map(v).all(|p| bound.contains(p)));
        println!(
            "R61_AFFINE_POSE reflected={reflected} state={state} exact=true conservative=true"
        );
    }
}
pub fn print_words(mesh: &MeshData, reflected: bool) {
    let words = |v: Vec<f32>| {
        v.into_iter()
            .map(|f| format!("{:08x}", f.to_bits()))
            .collect::<Vec<_>>()
            .join(",")
    };
    let base = words(
        mesh.vertices()
            .iter()
            .flat_map(|v| v.position.to_array())
            .collect(),
    );
    let deltas = words(
        mesh.morph_targets()
            .iter()
            .flat_map(|m| m.position_deltas.iter().flatten().copied())
            .collect(),
    );
    println!("R61_AFFINE_WORDS reflected={reflected} base={base} deltas={deltas}");
}

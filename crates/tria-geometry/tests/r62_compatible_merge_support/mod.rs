//! Independently authored dyadic compatible merge fixture.
use tria_geometry::{Aabb, MeshData, MorphTarget, Vertex};
use tria_math::Vec3;
pub const WEIGHTS: [[f32; 3]; 4] = [[0., 0., 0.], [1., 0., 0.], [0.5, -0.5, 0.], [0., 1., 0.]];
pub fn v([x, y, z]: [f32; 3]) -> Vec3 {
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
                uv: [i as f32 / 8., if right { 0.75 } else { -0. }],
            })
            .collect(),
        if right { vec![2, 0, 1] } else { vec![0, 1, 2] },
    )
    .unwrap();
    m.set_tangents(Some(vec![[1., -0., 0., if right { -1. } else { 1. }]; n]))
        .unwrap();
    m.set_uv1(Some((0..n).map(|i| [i as f32 / 16., 0.5]).collect()))
        .unwrap();
    m.set_source_uv0(Some((0..n).map(|i| [0.25, i as f32 / 8.]).collect()))
        .unwrap();
    m.set_colors(Some(
        (0..n)
            .map(|i| {
                [
                    if right { 0.5 } else { 0.25 },
                    i as f32 / 8.,
                    0.75,
                    if right { 0.5 } else { 1. },
                ]
            })
            .collect(),
    ))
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
pub fn plain(m: &MeshData) -> MeshData {
    let mut m = m.clone();
    m.set_morph_targets(Vec::new()).unwrap();
    m
}

// Independent literal index remap and explicit concatenation, not either merge API.
pub fn manual(a: &MeshData, b: &MeshData) -> MeshData {
    assert_eq!(a.vertices().len(), 4);
    assert_eq!(b.vertices().len(), 3);
    let mut out = MeshData::from_vertices(
        [a.vertices(), b.vertices()].concat(),
        vec![0, 1, 2, 6, 4, 5],
    )
    .unwrap();
    out.set_tangents(Some(
        [a.tangents().unwrap(), b.tangents().unwrap()].concat(),
    ))
    .unwrap();
    out.set_uv1(Some([a.uv1().unwrap(), b.uv1().unwrap()].concat()))
        .unwrap();
    out.set_source_uv0(Some(
        [a.source_uv0().unwrap(), b.source_uv0().unwrap()].concat(),
    ))
    .unwrap();
    out.set_colors(Some([a.colors().unwrap(), b.colors().unwrap()].concat()))
        .unwrap();
    out.set_morph_targets(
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
    out
}
fn words(data: impl IntoIterator<Item = f32>) -> Vec<u32> {
    data.into_iter().map(f32::to_bits).collect()
}
fn streams(m: &MeshData) -> Vec<(String, Vec<u32>)> {
    let mut rows = vec![
        (
            "position".into(),
            words(m.vertices().iter().flat_map(|x| x.position.to_array())),
        ),
        (
            "normal".into(),
            words(m.vertices().iter().flat_map(|x| x.normal.to_array())),
        ),
        ("uv".into(), words(m.vertices().iter().flat_map(|x| x.uv))),
        ("index".into(), m.indices().to_vec()),
    ];
    if let Some(s) = m.tangents() {
        rows.push(("tangent".into(), words(s.iter().flatten().copied())));
    }
    if let Some(s) = m.uv1() {
        rows.push(("uv1".into(), words(s.iter().flatten().copied())));
    }
    if let Some(s) = m.source_uv0() {
        rows.push(("source_uv0".into(), words(s.iter().flatten().copied())));
    }
    if let Some(s) = m.colors() {
        rows.push(("color".into(), words(s.iter().flatten().copied())));
    }
    if let Some(s) = m.joints() {
        rows.push((
            "joints".into(),
            s.iter().flatten().map(|&x| u32::from(x)).collect(),
        ));
    }
    if let Some(s) = m.weights() {
        rows.push(("weights".into(), words(s.iter().flatten().copied())));
    }
    for (i, t) in m.morph_targets().iter().enumerate() {
        for (name, data) in [
            ("position", &t.position_deltas),
            ("normal", &t.normal_deltas),
            ("tangent", &t.tangent_deltas),
        ] {
            if !data.is_empty() {
                rows.push((
                    format!("morph{i}.{name}"),
                    words(data.iter().flatten().copied()),
                ));
            }
        }
    }
    rows
}
pub fn same(a: &MeshData, b: &MeshData) {
    assert_eq!(a, b);
    assert_eq!(streams(a), streams(b));
}
pub fn print_words(m: &MeshData) {
    for (name, words) in streams(m) {
        let words = words
            .into_iter()
            .map(|x| format!("{x:08x}"))
            .collect::<Vec<_>>()
            .join(",");
        println!("R62_MERGE_STREAM name={name} words={words}");
    }
}
pub fn assert_join(m: &MeshData, a: &MeshData, b: &MeshData) {
    m.validate().unwrap();
    same(m, &manual(a, b));
    assert_eq!(m.vertices().len(), 7);
    assert_eq!(m.indices(), [0, 1, 2, 6, 4, 5]);
    assert_eq!(
        m.bounds(),
        Aabb::new(Vec3::new(-0.875, -0.25, 0.25), Vec3::new(0.75, 0.75, 0.5))
    );
    assert!(!m.has_constant_vertex_alpha() && m.active_skin_joints().is_empty());
    assert_eq!(m.morph_targets()[2].name.as_deref(), Some("Named Empty"));
    for (state, w) in WEIGHTS.into_iter().enumerate() {
        let mut lo = m.bounds().unwrap().min();
        let mut hi = m.bounds().unwrap().max();
        // Independent extrema over every original target delta occurrence.
        for ((l, r), weight) in a.morph_targets().iter().zip(b.morph_targets()).zip(w) {
            let all = l
                .position_deltas
                .iter()
                .chain(&r.position_deltas)
                .map(|&d| v(d) * weight)
                .collect::<Vec<_>>();
            if !all.is_empty() {
                lo += all.iter().copied().reduce(Vec3::min).unwrap();
                hi += all.iter().copied().reduce(Vec3::max).unwrap();
            }
        }
        let bound = Aabb::new(lo, hi).unwrap();
        assert_eq!(m.morphed_bounds(&w), Some(bound));
        for (mesh, offset) in [(a, 0), (b, 4)] {
            for (i, vertex) in mesh.vertices().iter().enumerate() {
                let expected = vertex.position
                    + v(mesh.morph_targets()[0].position_deltas[i]) * w[0]
                    + v(mesh.morph_targets()[1].position_deltas[i]) * w[1];
                let got = m.vertices()[offset + i].position
                    + v(m.morph_targets()[0].position_deltas[offset + i]) * w[0]
                    + v(m.morph_targets()[1].position_deltas[offset + i]) * w[1];
                assert_eq!(got, expected);
                assert!(bound.contains(got));
            }
        }
        println!("R62_MERGE_POSE state={state} conservative=true exact=true");
    }
}

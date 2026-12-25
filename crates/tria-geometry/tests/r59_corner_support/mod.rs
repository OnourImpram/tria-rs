use tria_geometry::{Aabb, MeshData, MorphTarget, Ray, Topology, Vertex};
use tria_math::Vec3;

pub const ORDER: [u32; 6] = [2, 0, 1, 2, 1, 3];

pub fn base_vertices() -> Vec<Vertex> {
    [
        (0., 0., 0.),
        (0.5, 0., 0.),
        (0., 0.5, 0.),
        (0.5, 0.5, 0.),
        (9., -8., 7.),
    ]
    .into_iter()
    .enumerate()
    .map(|(i, (x, y, z))| Vertex {
        position: Vec3::new(x, y, z),
        normal: Vec3::new(-0., 0., 1.),
        uv: [i as f32 * 0.25, if i == 0 { -0. } else { i as f32 * 0.125 }],
    })
    .collect()
}

pub fn rich_source() -> MeshData {
    let n = 5;
    let mut source = MeshData::from_vertices(base_vertices(), ORDER.to_vec()).unwrap();
    source
        .set_tangents(Some(
            (0..n)
                .map(|i| [1., -0., 0., if i % 2 == 0 { 1. } else { -1. }])
                .collect(),
        ))
        .unwrap();
    source
        .set_uv1(Some((0..n).map(|i| [2. + i as f32 / 8., -0.]).collect()))
        .unwrap();
    source
        .set_source_uv0(Some((0..n).map(|i| [-0.5 + i as f32 / 4., 2.]).collect()))
        .unwrap();
    source
        .set_colors(Some(
            (0..n)
                .map(|i| [i as f32 / 4., -0., 0.5, if i == 3 { 0. } else { 1. }])
                .collect(),
        ))
        .unwrap();
    source
        .set_joints(Some(vec![
            [0, 0, 0, 0],
            [1, 2, 0, 0],
            [2, 1, 0, 0],
            [3, 4, 0, 0],
            [99, 0, 0, 0],
        ]))
        .unwrap();
    source
        .set_weights(Some(vec![
            [1., 0., 0., 0.],
            [0.5, 0.5, 0., 0.],
            [0.25, 0.75, 0., 0.],
            [0., 0., 0., 0.],
            [1., 0., 0., 0.],
        ]))
        .unwrap();
    source
        .set_morph_targets(vec![
            MorphTarget {
                name: Some("bend".into()),
                position_deltas: vec![
                    [0., -0., 0.],
                    [0.125, 0., 0.],
                    [0., 0.25, 0.],
                    [-0.125, 0., 0.125],
                    [10., -8., 5.],
                ],
                normal_deltas: (0..n).map(|i| [i as f32 / 16., -0., 0.]).collect(),
                tangent_deltas: (0..n).map(|i| [-0., 0., i as f32 / 32.]).collect(),
            },
            MorphTarget {
                name: Some("normal only".into()),
                normal_deltas: vec![[0., 0.125, -0.]; n],
                ..Default::default()
            },
            MorphTarget {
                name: Some("empty".into()),
                ..Default::default()
            },
        ])
        .unwrap();
    source.validate().unwrap();
    source
}

pub fn simple(topology: Topology, order: &[u32]) -> MeshData {
    let mut s =
        MeshData::from_vertices_with_topology(base_vertices(), order.to_vec(), topology).unwrap();
    s.set_colors(Some(vec![[0.5, -0., 0.25, 1.]; 5])).unwrap();
    s
}

// Test-only manual public recipe. No product helper, and explicit original
// index map is independently checked below.
pub fn manual_expand(source: &MeshData) -> MeshData {
    fn map<T: Copy>(s: &[T], order: &[u32]) -> Vec<T> {
        if s.is_empty() {
            Vec::new()
        } else {
            order.iter().map(|&i| s[i as usize]).collect()
        }
    }
    let order = source.indices();
    let verts = map(source.vertices(), order);
    let mut out = MeshData::from_vertices_with_topology(
        verts,
        (0..order.len() as u32).collect(),
        source.topology(),
    )
    .unwrap();
    out.set_tangents(source.tangents().map(|s| map(s, order)))
        .unwrap();
    out.set_uv1(source.uv1().map(|s| map(s, order))).unwrap();
    out.set_source_uv0(source.source_uv0().map(|s| map(s, order)))
        .unwrap();
    out.set_colors(source.colors().map(|s| map(s, order)))
        .unwrap();
    out.set_joints(source.joints().map(|s| map(s, order)))
        .unwrap();
    out.set_weights(source.weights().map(|s| map(s, order)))
        .unwrap();
    out.set_morph_targets(
        source
            .morph_targets()
            .iter()
            .map(|t| MorphTarget {
                name: t.name.clone(),
                position_deltas: map(&t.position_deltas, order),
                normal_deltas: map(&t.normal_deltas, order),
                tangent_deltas: map(&t.tangent_deltas, order),
            })
            .collect(),
    )
    .unwrap();
    out
}

fn vertex_bits(v: &Vertex) -> [u32; 8] {
    [
        v.position.x,
        v.position.y,
        v.position.z,
        v.normal.x,
        v.normal.y,
        v.normal.z,
        v.uv[0],
        v.uv[1],
    ]
    .map(f32::to_bits)
}
fn floats<const N: usize>(a: Option<&[[f32; N]]>, b: Option<&[[f32; N]]>, order: &[u32]) {
    match (a, b) {
        (None, None) => {}
        (Some(a), Some(b)) => {
            assert_eq!(b.len(), order.len());
            for (&index, actual) in order.iter().zip(b) {
                assert_eq!(
                    actual.map(f32::to_bits),
                    a[index as usize].map(f32::to_bits)
                );
            }
        }
        _ => panic!("attribute presence changed"),
    }
}
fn morph_stream(a: &[[f32; 3]], b: &[[f32; 3]], order: &[u32]) {
    if a.is_empty() {
        assert!(b.is_empty());
    } else {
        floats(Some(a), Some(b), order);
    }
}
pub fn assert_mapping(source: &MeshData, out: &MeshData) {
    let order = source.indices();
    out.validate().unwrap();
    assert_eq!(out.topology(), source.topology());
    assert_eq!(out.primitive_count(), source.primitive_count());
    assert_eq!(out.triangle_count(), source.triangle_count());
    assert_eq!(out.indices(), (0..order.len() as u32).collect::<Vec<_>>());
    assert_eq!(out.vertices().len(), order.len());
    for (&i, v) in order.iter().zip(out.vertices()) {
        assert_eq!(vertex_bits(v), vertex_bits(&source.vertices()[i as usize]));
    }
    floats(source.tangents(), out.tangents(), order);
    floats(source.uv1(), out.uv1(), order);
    floats(source.source_uv0(), out.source_uv0(), order);
    floats(source.colors(), out.colors(), order);
    floats(source.weights(), out.weights(), order);
    match (source.joints(), out.joints()) {
        (None, None) => {}
        (Some(a), Some(b)) => {
            assert_eq!(b.len(), order.len());
            for (&i, v) in order.iter().zip(b) {
                assert_eq!(*v, a[i as usize]);
            }
        }
        _ => panic!("joint presence changed"),
    }
    assert_eq!(source.morph_targets().len(), out.morph_targets().len());
    for (a, b) in source.morph_targets().iter().zip(out.morph_targets()) {
        assert_eq!(a.name, b.name);
        morph_stream(&a.position_deltas, &b.position_deltas, order);
        morph_stream(&a.normal_deltas, &b.normal_deltas, order);
        morph_stream(&a.tangent_deltas, &b.tangent_deltas, order);
    }
}
pub fn assert_rich(source: &MeshData, out: &MeshData) {
    assert_mapping(source, out);
    assert_eq!(source.active_skin_joints(), [0, 1, 2, 99]);
    assert_eq!(out.active_skin_joints(), [0, 1, 2]);
    assert!(!out.is_fully_weighted());
    assert_eq!(source.bounds().unwrap().max(), Vec3::new(9., 0.5, 7.));
    assert_eq!(out.bounds(), Aabb::new(Vec3::ZERO, Vec3::new(0.5, 0.5, 0.)));
    assert_eq!(
        out.morphed_bounds(&[0.5]),
        Aabb::new(Vec3::new(-0.0625, 0., 0.), Vec3::new(0.5625, 0.625, 0.0625))
    );
    for (x, y, triangle) in [(0.125, 0.125, 0), (0.375, 0.375, 1)] {
        let ray = Ray::new(Vec3::new(x, y, 1.), -Vec3::Z).unwrap();
        let old = source.intersect(ray).unwrap();
        let new = out.intersect(ray).unwrap();
        assert_eq!(old.triangle, triangle);
        assert_eq!(old, new);
        assert_eq!(
            tria_geometry::MeshBvh::new(source).intersect(ray),
            tria_geometry::MeshBvh::new(out).intersect(ray)
        );
    }
}

// Exact actual expanded component words for independent pinned Three.js
// comparator. This intentionally reports the first full morph target; the
// native mapping assertions above separately cover named/empty streams.
pub fn print_rich_bits(mesh: &MeshData) {
    fn bits<const N: usize>(stream: &[[f32; N]]) -> Vec<u32> {
        stream.iter().flat_map(|a| a.map(f32::to_bits)).collect()
    }
    let positions = mesh
        .vertices()
        .iter()
        .map(|v| v.position.to_array())
        .collect::<Vec<_>>();
    let normals = mesh
        .vertices()
        .iter()
        .map(|v| v.normal.to_array())
        .collect::<Vec<_>>();
    let uv = mesh.vertices().iter().map(|v| v.uv).collect::<Vec<_>>();
    let morph = &mesh.morph_targets()[0];
    println!(
        "R59_RICH_BITS {{\"position\":{:?},\"normal\":{:?},\"uv\":{:?},\"tangent\":{:?},\"uv1\":{:?},\"sourceUv0\":{:?},\"color\":{:?},\"skinIndex\":{:?},\"skinWeight\":{:?},\"morphPosition\":{:?},\"morphNormal\":{:?},\"morphTangent\":{:?}}}",
        bits(&positions),
        bits(&normals),
        bits(&uv),
        bits(mesh.tangents().unwrap()),
        bits(mesh.uv1().unwrap()),
        bits(mesh.source_uv0().unwrap()),
        bits(mesh.colors().unwrap()),
        mesh.joints()
            .unwrap()
            .iter()
            .flatten()
            .copied()
            .collect::<Vec<u16>>(),
        bits(mesh.weights().unwrap()),
        bits(&morph.position_deltas),
        bits(&morph.normal_deltas),
        bits(&morph.tangent_deltas)
    );
}

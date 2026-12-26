use tria_geometry::{MeshBvh, MeshData, MorphTarget, Ray, Vertex};
use tria_math::Vec3;

pub const ORDER: [u32; 6] = [0, 1, 2, 0, 3, 1];

pub fn source(scale: f32) -> MeshData {
    let p = [
        [-0.5, 0.0, 0.125],
        [0.5, 0.0, 0.125],
        [-0.5, 0.125, 0.125],
        [-0.5, -0.125, 0.625],
        [0.75, 0.75, 0.5], // intentionally unused
    ];
    let verts = p
        .into_iter()
        .enumerate()
        .map(|(i, p)| Vertex {
            position: Vec3::new(p[0], p[1], p[2]) * scale,
            normal: Vec3::new(-0.0, 1.0, 0.0),
            uv: [i as f32 / 8.0, -0.0],
        })
        .collect();
    let mut mesh = MeshData::from_vertices(verts, ORDER.to_vec()).unwrap();
    mesh.set_uv1(Some((0..5).map(|i| [2.0 + i as f32 / 8.0, -0.0]).collect()))
        .unwrap();
    mesh.set_source_uv0(Some(
        (0..5).map(|i| [-0.5 + i as f32 / 8.0, 0.25]).collect(),
    ))
    .unwrap();
    mesh.set_colors(Some(
        (0..5)
            .map(|i| [i as f32 / 8.0, -0.0, 0.5, if i == 3 { 0.5 } else { 1.0 }])
            .collect(),
    ))
    .unwrap();
    mesh.set_joints(Some(vec![
        [0, 1, 2, 3],
        [1, 0, 2, 3],
        [2, 1, 0, 3],
        [3, 2, 1, 0],
        [99, 0, 0, 0],
    ]))
    .unwrap();
    mesh.set_weights(Some(vec![
        [1., 0., 0., 0.],
        [0.5, 0.5, 0., 0.],
        [0.25, 0.75, 0., 0.],
        [0., -0.0, 0., 0.],
        [1., 0., 0., 0.],
    ]))
    .unwrap();
    mesh.set_morph_targets(vec![
        MorphTarget {
            name: Some("rest translation".into()),
            position_deltas: (0..5).map(|i| [i as f32 / 8.0, -0.0, 0.125]).collect(),
            ..Default::default()
        },
        MorphTarget {
            name: Some("empty".into()),
            ..Default::default()
        },
    ])
    .unwrap();
    mesh
}

pub fn expected_used() -> [Vec3; 4] {
    // Independent unnormalized face normals are (0,0,1/8) and
    // (0,1/2,1/8). Sum shared cross products before normalization.
    let smooth = Vec3::new(0., (2.0 / 5_f64.sqrt()) as f32, (1.0 / 5_f64.sqrt()) as f32);
    let second = Vec3::new(
        0.,
        (4.0 / 17_f64.sqrt()) as f32,
        (1.0 / 17_f64.sqrt()) as f32,
    );
    [smooth, smooth, Vec3::Z, second]
}

pub fn expected_base() -> [Vec3; 5] {
    let n = expected_used();
    [n[0], n[1], n[2], n[3], Vec3::new(-0.0, 1.0, 0.0)]
}

pub fn expected_flat() -> [Vec3; 6] {
    let second = expected_used()[3];
    [Vec3::Z, Vec3::Z, Vec3::Z, second, second, second]
}

pub fn normal_words(mesh: &MeshData) -> Vec<[u32; 3]> {
    mesh.vertices()
        .iter()
        .map(|v| v.normal.to_array().map(f32::to_bits))
        .collect()
}

fn words<const N: usize>(stream: Option<&[[f32; N]]>) -> Option<Vec<[u32; N]>> {
    stream.map(|s| s.iter().map(|a| a.map(f32::to_bits)).collect())
}

pub fn assert_non_normal_exact(a: &MeshData, b: &MeshData) {
    assert_eq!(a.topology(), b.topology());
    assert_eq!(a.indices(), b.indices());
    assert_eq!(a.vertices().len(), b.vertices().len());
    for (x, y) in a.vertices().iter().zip(b.vertices()) {
        assert_eq!(
            x.position.to_array().map(f32::to_bits),
            y.position.to_array().map(f32::to_bits)
        );
        assert_eq!(x.uv.map(f32::to_bits), y.uv.map(f32::to_bits));
    }
    assert_eq!(words(a.tangents()), words(b.tangents()));
    assert_eq!(words(a.uv1()), words(b.uv1()));
    assert_eq!(words(a.source_uv0()), words(b.source_uv0()));
    assert_eq!(words(a.colors()), words(b.colors()));
    assert_eq!(a.joints(), b.joints());
    assert_eq!(words(a.weights()), words(b.weights()));
    assert_eq!(a.active_skin_joints(), b.active_skin_joints());
    assert_eq!(a.is_fully_weighted(), b.is_fully_weighted());
    assert_eq!(a.has_constant_vertex_alpha(), b.has_constant_vertex_alpha());
    assert_eq!(a.morph_targets().len(), b.morph_targets().len());
    for (x, y) in a.morph_targets().iter().zip(b.morph_targets()) {
        assert_eq!(x.name, y.name);
        assert_eq!(
            words(Some(x.position_deltas.as_slice())),
            words(Some(y.position_deltas.as_slice()))
        );
        assert_eq!(
            words(Some(x.normal_deltas.as_slice())),
            words(Some(y.normal_deltas.as_slice()))
        );
        assert_eq!(
            words(Some(x.tangent_deltas.as_slice())),
            words(Some(y.tangent_deltas.as_slice()))
        );
    }
    assert_eq!(a.bounds(), b.bounds());
    assert_eq!(
        a.morphed_bounds(&[0.25, -0.5]),
        b.morphed_bounds(&[0.25, -0.5])
    );
    assert_eq!(a.primitive_count(), b.primitive_count());
    assert!(a.validate().is_ok() && b.validate().is_ok());
}

pub fn assert_unchanged(a: &MeshData, b: &MeshData) {
    assert_non_normal_exact(a, b);
    assert_eq!(normal_words(a), normal_words(b));
    assert_eq!(a, b);
}

pub fn manual_rebuild(src: &MeshData, normals: &[Vec3]) -> MeshData {
    assert_eq!(src.vertices().len(), normals.len());
    let verts = src
        .vertices()
        .iter()
        .zip(normals)
        .map(|(v, &normal)| Vertex { normal, ..*v })
        .collect();
    let mut out =
        MeshData::from_vertices_with_topology(verts, src.indices().to_vec(), src.topology())
            .unwrap();
    out.set_tangents(src.tangents().map(<[_]>::to_vec)).unwrap();
    out.set_uv1(src.uv1().map(<[_]>::to_vec)).unwrap();
    out.set_source_uv0(src.source_uv0().map(<[_]>::to_vec))
        .unwrap();
    out.set_colors(src.colors().map(<[_]>::to_vec)).unwrap();
    out.set_joints(src.joints().map(<[_]>::to_vec)).unwrap();
    out.set_weights(src.weights().map(<[_]>::to_vec)).unwrap();
    out.set_morph_targets(src.morph_targets().to_vec()).unwrap();
    out
}

pub fn assert_expected(mesh: &MeshData, expected: &[Vec3]) {
    assert_eq!(
        normal_words(mesh),
        expected
            .iter()
            .map(|v| v.to_array().map(f32::to_bits))
            .collect::<Vec<_>>()
    );
}

pub fn assert_rest_queries(before: &MeshData, after: &MeshData) {
    let q = |mesh: &MeshData, ray| {
        let hit = mesh.intersect(ray).unwrap();
        assert_eq!(MeshBvh::new(mesh).intersect(ray), Some(hit));
        (
            hit.triangle,
            hit.distance.to_bits(),
            hit.position.to_array().map(f32::to_bits),
            hit.barycentric.map(f32::to_bits),
            hit.uv.map(f32::to_bits),
        )
    };
    for (y, t) in [(0.0625, 0), (-0.0625, 1)] {
        let ray = Ray::new(Vec3::new(-0.25, y, 1.), -Vec3::Z).unwrap();
        let a = q(before, ray);
        let b = q(after, ray);
        assert_eq!(a.0, t);
        assert_eq!(a, b);
    }
}

pub fn print_used_words(mesh: &MeshData) {
    println!("R60_NORMAL_WORDS {:?}", &normal_words(mesh)[..4]);
}

pub fn print_flat_words(mesh: &MeshData) {
    println!("R60_NORMAL_FLAT_WORDS {:?}", normal_words(mesh));
}

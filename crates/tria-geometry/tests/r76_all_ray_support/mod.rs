//! Authored static object-space triangle contacts, with no proposed API here.
use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray, Topology, Vertex};
use tria_math::Vec3;

pub struct Case {
    pub name: &'static str,
    pub mesh: MeshData,
    pub ray: Ray,
    pub expected: Vec<MeshHit>,
}

fn ray(origin: Vec3, dir: Vec3) -> Ray {
    Ray::new(origin, dir).unwrap()
}

fn mesh(vertices: Vec<Vertex>, indices: Vec<u32>) -> MeshData {
    MeshData::from_vertices(vertices, indices).unwrap()
}

// The vertex positions are literal represented dyadic geometry. UV values
// distinguish each face and interpolate nontrivially; normals are exact axes.
fn attributes(ordinal: usize) -> (Vec3, [[f32; 2]; 3]) {
    let base = ordinal as f32 / 16.;
    (
        [Vec3::X, Vec3::Y, Vec3::Z][ordinal % 3],
        [[base, 0.], [base + 0.25, 0.], [base, 0.25]],
    )
}

fn face(ordinal: usize, p: [Vec3; 3], reversed: bool) -> [Vertex; 3] {
    let (normal, uv) = attributes(ordinal);
    let mut result = std::array::from_fn(|i| Vertex {
        position: p[i],
        normal,
        uv: uv[i],
    });
    if reversed {
        result.swap(1, 2);
    }
    result
}

fn layer(ordinal: usize, z: f32, x: f32, reversed: bool) -> [Vertex; 3] {
    face(
        ordinal,
        [
            Vec3::new(x - 1., -1., z),
            Vec3::new(x + 1., -1., z),
            Vec3::new(x, 1., z),
        ],
        reversed,
    )
}

fn hit(ordinal: usize, position: Vec3, distance: f32, reversed: bool) -> MeshHit {
    let weights = if reversed {
        [0.25, 0.5, 0.25]
    } else {
        [0.25, 0.25, 0.5]
    };
    // The independent exact weighted UV, using the original authored corner
    // convention, is unchanged by reversing the index order.
    MeshHit {
        triangle: ordinal,
        distance,
        position,
        normal: attributes(ordinal).0,
        barycentric: weights,
        uv: [ordinal as f32 / 16. + 0.0625, 0.125],
    }
}

fn layers(name: &'static str, sign: f32) -> Case {
    let near = 1.0 + 1.0 / 65536.0;
    let mut v = Vec::new();
    for (i, (z, reversed)) in [
        (1., false),
        (near, false),
        (near, true),
        (4., false),
        (2048., false),
        (-2., false),
    ]
    .into_iter()
    .enumerate()
    {
        v.extend(layer(i, sign * z, 0., reversed));
    }
    // Eight misses straddle the critical depth centers, creating a
    // multi-leaf BVH. None can be hit by this axis ray.
    for (i, z) in [-64., -48., -32., -16., 16., 32., 48., 64.]
        .into_iter()
        .enumerate()
    {
        v.extend(layer(i + 6, sign * z, 4., false));
    }
    let n = u32::try_from(v.len()).unwrap();
    Case {
        name,
        mesh: mesh(v, (0..n).collect()),
        ray: ray(Vec3::Z * (1024. * sign), -Vec3::Z * sign),
        // True near parameter is 1023−2^-16. All three near/far public
        // distance words equal 1023; exact order is 1,2,0, not ordinal order.
        expected: vec![
            hit(3, Vec3::Z * (4. * sign), 1020., false),
            hit(1, Vec3::Z * (near * sign), 1023., false),
            hit(2, Vec3::Z * (near * sign), 1023., true),
            hit(0, Vec3::Z * sign, 1023., false),
            hit(5, Vec3::Z * (-2. * sign), 1026., false),
        ],
    }
}

fn square_case(name: &'static str, x: f32, y: f32, expected: Vec<MeshHit>) -> Case {
    let v = [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)]
        .map(|(x, y)| Vertex {
            position: Vec3::new(x, y, 2.),
            normal: Vec3::Z,
            uv: [(x + 1.) * 0.5, (y + 1.) * 0.5],
        })
        .to_vec();
    Case {
        name,
        mesh: mesh(v, vec![0, 1, 2, 0, 2, 3]),
        ray: ray(Vec3::new(x, y, 5.), -Vec3::Z),
        expected,
    }
}

fn square_hit(triangle: usize, x: f32, y: f32, barycentric: [f32; 3]) -> MeshHit {
    MeshHit {
        triangle,
        distance: 3.,
        position: Vec3::new(x, y, 2.),
        normal: Vec3::Z,
        barycentric,
        uv: [(x + 1.) * 0.5, (y + 1.) * 0.5],
    }
}

fn zeros() -> Case {
    // Same slanted face with reverse winding, intersecting the origin.
    // Signed zero follows the admitted represented triangle calculation:
    // numerator cancels to +0, denominators have opposite signs.
    let p = [
        Vec3::new(-1., -1., -1.),
        Vec3::new(1., -1., 1.),
        Vec3::new(0., 1., 0.),
    ];
    let mut v = face(0, p, false).to_vec();
    v.extend(face(1, p, true));
    v.extend(layer(2, 2., 0., false));
    Case {
        name: "origin-tie",
        mesh: mesh(v, (0..9).collect()),
        ray: ray(Vec3::ZERO, Vec3::Z),
        expected: vec![
            hit(0, Vec3::ZERO, 0., false),
            hit(1, Vec3::ZERO, -0., true),
            hit(2, Vec3::Z * 2., 2., false),
        ],
    }
}

fn miss_mesh() -> Case {
    let mut v = layer(0, -1., 0., false).to_vec(); // behind
    v.extend(face(
        1,
        [
            Vec3::new(1., -1., 0.),
            Vec3::new(1., 1., 0.),
            Vec3::new(1., 0., 1.),
        ],
        false,
    )); // parallel
    v.extend(face(2, [Vec3::Z, Vec3::Z, Vec3::Z], false)); // degenerate
    v.extend(layer(3, 2., 4., false)); // spatial miss
    Case {
        name: "miss",
        mesh: mesh(v, (0..12).collect()),
        ray: ray(Vec3::ZERO, Vec3::Z),
        expected: vec![],
    }
}

pub fn cases() -> Vec<Case> {
    let line_vertices = layer(0, 1., 0., false)[..2].to_vec();
    let point_vertices = layer(0, 1., 0., false)[..1].to_vec();
    vec![
        layers("layers-positive", 1.),
        layers("layers-negative", -1.),
        square_case(
            "shared-diagonal",
            0.,
            0.,
            vec![
                square_hit(0, 0., 0., [0.5, 0., 0.5]),
                square_hit(1, 0., 0., [0.5, 0.5, 0.]),
            ],
        ),
        square_case(
            "shared-vertex",
            1.,
            1.,
            vec![
                square_hit(0, 1., 1., [0., 0., 1.]),
                square_hit(1, 1., 1., [0., 1., 0.]),
            ],
        ),
        square_case(
            "outer-edge",
            1.,
            0.,
            vec![square_hit(0, 1., 0., [0., 0.5, 0.5])],
        ),
        square_case(
            "ulp-outside",
            f32::from_bits(1.0_f32.to_bits() + 1),
            0.,
            vec![],
        ),
        zeros(),
        miss_mesh(),
        Case {
            name: "empty",
            mesh: mesh(vec![], vec![]),
            ray: ray(Vec3::ZERO, Vec3::Z),
            expected: vec![],
        },
        Case {
            name: "lines",
            mesh: MeshData::from_vertices_with_topology(
                line_vertices,
                vec![0, 1],
                Topology::LineList,
            )
            .unwrap(),
            ray: ray(Vec3::ZERO, Vec3::Z),
            expected: vec![],
        },
        Case {
            name: "points",
            mesh: MeshData::from_vertices_with_topology(
                point_vertices,
                vec![0],
                Topology::PointList,
            )
            .unwrap(),
            ray: ray(Vec3::ZERO, Vec3::Z),
            expected: vec![],
        },
    ]
}

fn word(v: f32) -> String {
    format!("{:08x}", if v == 0. { 0 } else { v.to_bits() })
}

fn words<const N: usize>(v: [f32; N]) -> String {
    v.map(word).join(",")
}

pub fn check_payload(actual: &MeshHit, expected: &MeshHit) {
    assert_eq!(actual, expected);
    // Signed-zero output of each existing triangle test is retained, while
    // the sort compares its numeric value before ordinal tie-breaking.
    assert_eq!(actual.distance.to_bits(), expected.distance.to_bits());
}

pub fn emit(phase: &str, case: &str, hits: &[MeshHit]) {
    println!("R76_ALL_RAY phase={phase} case={case} count={}", hits.len());
    for (rank, h) in hits.iter().enumerate() {
        println!(
            "R76_ALL_RAY_HIT phase={phase} case={case} rank={rank} triangle={} distance={:08x} position={} bary={} normal={} uv={}",
            h.triangle,
            h.distance.to_bits(),
            words(h.position.to_array()),
            words(h.barycentric),
            words(h.normal.to_array()),
            words(h.uv)
        );
    }
}

// The old actual API computes each individual triangle contact. We map
// those contacts to the explicit analytical ordinal sequence, not a sort
// on rounded f32 distance. This is not an old all-hit API result.
pub fn old_controls(c: &Case) -> Vec<MeshHit> {
    let old = [
        c.mesh.intersect(c.ray),
        MeshBvh::new(&c.mesh).intersect(c.ray),
        MeshBvh::from_owned(c.mesh.clone()).intersect(c.ray),
    ];
    for nearest in old {
        assert_eq!(nearest.as_ref(), c.expected.first());
        if let (Some(a), Some(b)) = (nearest.as_ref(), c.expected.first()) {
            check_payload(a, b);
        }
    }
    let mut contacts = Vec::new();
    for ordinal in 0..c.mesh.triangle_count() {
        let v = std::array::from_fn::<_, 3, _>(|k| {
            c.mesh.vertices()[c.mesh.indices()[3 * ordinal + k] as usize]
        });
        if let Some(raw) = c
            .ray
            .intersect_triangle(v[0].position, v[1].position, v[2].position)
        {
            let [a, b, d] = raw.barycentric;
            let normal = (v[0].normal * a + v[1].normal * b + v[2].normal * d)
                .try_normalize()
                .unwrap();
            contacts.push(MeshHit {
                triangle: ordinal,
                distance: raw.distance,
                position: raw.position,
                barycentric: raw.barycentric,
                normal,
                uv: std::array::from_fn(|i| v[0].uv[i] * a + v[1].uv[i] * b + v[2].uv[i] * d),
            });
        }
    }
    assert_eq!(contacts.len(), c.expected.len());
    let ordered: Vec<_> = c
        .expected
        .iter()
        .map(|e| {
            let h = contacts.iter().find(|h| h.triangle == e.triangle).unwrap();
            check_payload(h, e);
            *h
        })
        .collect();
    // Existing invalid ray input stays rejected; no product query is involved.
    assert!(Ray::new(Vec3::ZERO, Vec3::ZERO).is_none());
    assert!(Ray::new(Vec3::new(f32::INFINITY, 0., 0.), Vec3::Z).is_none());
    assert!(Ray::new(Vec3::ZERO, Vec3::new(0., f32::NAN, 0.)).is_none());
    ordered
}

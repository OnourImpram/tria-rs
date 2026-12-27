//! Exact dyadic distances at the finite f32 rounding boundary. Existing
//! nearest and public slab behavior is deliberately retained.
use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray, Vertex};
use tria_math::Vec3;

const MAX: f32 = f32::MAX;
const SHIFT: f32 = f32::from_bits((127 + 100) << 23); // 2^100
const MID: f32 = f32::from_bits((127 + 103) << 23); // 2^103
const BELOW_MID: f32 = f32::from_bits(MID.to_bits() - 1);

pub struct Case {
    pub label: &'static str,
    pub sign: f32,
    pub mesh: MeshData,
    pub ray: Ray,
    pub deltas: Vec<f32>,
    pub expected_ordinals: Vec<usize>,
    pub nearest_bvh_ordinal: Option<usize>,
    pub public_slab: bool,
}

fn triangle(z: f32, x: f32) -> [Vertex; 3] {
    [
        Vertex {
            position: Vec3::new(x - 1., -1., z),
            normal: Vec3::Z,
            uv: [0., 0.],
        },
        Vertex {
            position: Vec3::new(x + 1., -1., z),
            normal: Vec3::Z,
            uv: [1., 0.],
        },
        Vertex {
            position: Vec3::new(x, 1., z),
            normal: Vec3::Z,
            uv: [0.5, 1.],
        },
    ]
}

fn one(sign: f32, delta: f32, label: &'static str, admitted: bool, public_slab: bool) -> Case {
    let mesh = MeshData::from_vertices(triangle(sign * delta, 0.).to_vec(), vec![0, 1, 2]).unwrap();
    Case {
        label,
        sign,
        mesh,
        ray: Ray::new(Vec3::Z * (-MAX * sign), Vec3::Z * sign).unwrap(),
        deltas: vec![delta],
        expected_ordinals: if admitted { vec![0] } else { vec![] },
        nearest_bvh_ordinal: if public_slab && admitted {
            Some(0)
        } else {
            None
        },
        public_slab,
    }
}

fn split(sign: f32) -> Case {
    // Near and far planes have the same rounded public distance. Four
    // off-ray decoys on each side force the wide Z-median division.
    let mut v = triangle(sign * SHIFT, 0.).to_vec();
    v.extend(triangle(-sign * SHIFT, 0.));
    for d in [-8., -4., -2., -0.5, 0.5, 2., 4., 8.] {
        v.extend(triangle(sign * d * SHIFT, 4.));
    }
    let mesh = MeshData::from_vertices(v, (0..30).collect()).unwrap();
    Case {
        label: "split",
        sign,
        mesh,
        ray: Ray::new(Vec3::Z * (-MAX * sign), Vec3::Z * sign).unwrap(),
        deltas: vec![SHIFT, -SHIFT],
        expected_ordinals: vec![1, 0],
        nearest_bvh_ordinal: Some(1),
        public_slab: true,
    }
}

pub fn cases() -> Vec<Case> {
    let mut all = Vec::new();
    for sign in [1., -1.] {
        all.extend([
            one(sign, 0., "at-max", true, true),
            one(sign, SHIFT, "above-max-finite", true, false),
            one(sign, BELOW_MID, "below-overflow-midpoint", true, false),
            one(sign, MID, "overflow-midpoint", false, false),
            one(sign, MID * 2., "above-overflow-midpoint", false, false),
            split(sign),
        ]);
    }
    all
}

fn expected_hit(c: &Case, ordinal: usize) -> MeshHit {
    // The exact cancellation at t=MAX produces positive zero for both
    // directions; nonzero represented layer coordinates retain their sign.
    let z = if c.deltas[ordinal] == 0. {
        0.
    } else {
        c.sign * c.deltas[ordinal]
    };
    MeshHit {
        triangle: ordinal,
        distance: MAX,
        position: Vec3::Z * z,
        normal: Vec3::Z,
        barycentric: [0.25, 0.25, 0.5],
        uv: [0.5, 0.5],
    }
}

pub fn exact(h: &MeshHit, wanted: &MeshHit) {
    assert_eq!(h, wanted);
    assert_eq!(h.distance.to_bits(), MAX.to_bits());
    assert_eq!(h.position.z.to_bits(), wanted.position.z.to_bits());
}

pub fn expected(c: &Case) -> Vec<MeshHit> {
    c.expected_ordinals
        .iter()
        .map(|&i| expected_hit(c, i))
        .collect()
}

pub fn old_controls(c: &Case) {
    let hits = expected(c);
    let direct = c.mesh.intersect(c.ray);
    assert_eq!(direct.as_ref(), hits.first());
    if let (Some(a), Some(b)) = (direct.as_ref(), hits.first()) {
        exact(a, b);
    }
    let bvh = MeshBvh::new(&c.mesh);
    assert_eq!(
        bvh.intersect(c.ray).map(|h| h.triangle),
        c.nearest_bvh_ordinal
    );
    assert_eq!(
        MeshBvh::from_owned(c.mesh.clone())
            .intersect(c.ray)
            .map(|h| h.triangle),
        c.nearest_bvh_ordinal
    );
    assert_eq!(
        c.ray.intersect_aabb(c.mesh.bounds().unwrap()).is_some(),
        c.public_slab
    );
    let positions = c.mesh.vertices();
    for j in 0..c.mesh.triangle_count() {
        let raw = c.ray.intersect_triangle(
            positions[3 * j].position,
            positions[3 * j + 1].position,
            positions[3 * j + 2].position,
        );
        let wanted = hits.iter().find(|h| h.triangle == j);
        assert_eq!(raw.is_some(), wanted.is_some());
        if let (Some(h), Some(w)) = (raw, wanted) {
            assert_eq!(h.distance.to_bits(), w.distance.to_bits());
            assert_eq!(h.position, w.position);
            assert_eq!(h.position.z.to_bits(), w.position.z.to_bits());
            assert_eq!(h.barycentric, w.barycentric);
        }
    }
}

pub fn emit(phase: &str, c: &Case, hits: &[MeshHit]) {
    let sign = if c.sign > 0. { "positive" } else { "negative" };
    let nearest = c
        .nearest_bvh_ordinal
        .map_or_else(|| "none".to_string(), |o| o.to_string());
    let list = hits
        .iter()
        .map(|h| {
            format!(
                "{}:{:08x}:{:08x}",
                h.triangle,
                h.distance.to_bits(),
                h.position.z.to_bits()
            )
        })
        .collect::<Vec<_>>()
        .join(",");
    let list = if list.is_empty() { "none" } else { &list };
    println!(
        "R76_ALL_RAY_MAX phase={phase} sign={sign} case={} contacts={list} prior_bvh={nearest} prior_slab={}",
        c.label, c.public_slab
    );
}

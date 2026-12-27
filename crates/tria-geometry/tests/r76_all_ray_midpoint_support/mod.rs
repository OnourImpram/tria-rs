//! Finite represented triangle parameter at an exact overflowing slab entry.
//! Two integer-coordinate triangles have different winding and unequal weights.
use tria_geometry::{MeshBvh, MeshData, MeshHit, Ray, Vertex};
use tria_math::Vec3;

const Z: f32 = f32::from_bits(0x7300_0000); // 2^103

pub struct Case {
    pub name: &'static str,
    pub mesh: MeshData,
    pub ray: Ray,
    pub bary_words: [u32; 3],
}

pub fn cases() -> [Case; 2] {
    let make = |name, xy: [[f32; 2]; 3], bary_words| {
        let vertices = xy.map(|[x, y]| Vertex {
            position: Vec3::new(x, y, Z),
            normal: Vec3::Z,
            uv: [0.0; 2],
        });
        Case {
            name,
            mesh: MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2]).unwrap(),
            ray: Ray::new(Vec3::new(0.0, 0.0, -f32::MAX), Vec3::Z).unwrap(),
            bary_words,
        }
    };
    [
        make(
            "negative-winding",
            [
                [-7_139_288.0, -6_425_668.0],
                [7_479_997.0, 7_692_716.0],
                [2_085_094.0, -4_844_148.0],
            ],
            [0x3ef9_df21, 0x3ee5_5aa4, 0x3d83_18ed],
        ),
        make(
            "positive-winding",
            [
                [-10_411_212.0, -11_966_479.0],
                [10_731_421.0, -7_550_526.0],
                [197_023.0, 5_079_569.0],
            ],
            [0x3e36_e150, 0x3e25_02a1, 0x3f29_0704],
        ),
    ]
}

pub fn old_controls(c: &Case) -> MeshHit {
    let v = c.mesh.vertices();
    let direct = c
        .ray
        .intersect_triangle(v[0].position, v[1].position, v[2].position)
        .unwrap();
    assert_eq!(direct.distance.to_bits(), f32::MAX.to_bits());
    assert_eq!(
        direct.position.to_array().map(f32::to_bits),
        [0, 0, Z.to_bits()]
    );
    assert_eq!(direct.barycentric.map(f32::to_bits), c.bary_words);
    let mesh = c.mesh.intersect(c.ray).unwrap();
    assert_eq!(mesh.triangle, 0);
    assert_eq!(mesh.distance.to_bits(), direct.distance.to_bits());
    assert_eq!(
        mesh.position.to_array().map(f32::to_bits),
        direct.position.to_array().map(f32::to_bits)
    );
    assert_eq!(
        mesh.barycentric.map(f32::to_bits),
        direct.barycentric.map(f32::to_bits)
    );
    assert_eq!(mesh.uv, [0.0; 2]);
    assert!(c.ray.intersect_aabb(c.mesh.bounds().unwrap()).is_none());
    assert!(MeshBvh::new(&c.mesh).intersect(c.ray).is_none());
    assert!(
        MeshBvh::from_owned(c.mesh.clone())
            .intersect(c.ray)
            .is_none()
    );
    mesh
}

pub fn emit(phase: &str, c: &Case, h: &MeshHit) {
    let [a, b, d] = h.barycentric.map(f32::to_bits);
    println!(
        "R76_ALL_RAY_MIDPOINT phase={phase} case={} triangle={} distance={:08x} point_z={:08x} bary={a:08x},{b:08x},{d:08x} prior_bvh=none prior_slab=false",
        c.name,
        h.triangle,
        h.distance.to_bits(),
        h.position.z.to_bits(),
    );
}

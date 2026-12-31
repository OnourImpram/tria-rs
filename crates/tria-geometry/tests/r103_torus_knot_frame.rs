//! Frozen torus-knot frame-continuity witness. No product instrumentation.
use core::f32::consts::TAU;
use tria_geometry::{MeshData, MeshError, Topology, Vertex, torus_knot};
use tria_math::Vec3;

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    p: u32,
    q: u32,
    segments: u32,
    radial: u32,
    tube: f32,
}
const CASES: [Case; 5] = [
    Case {
        name: "p1q8",
        p: 1,
        q: 8,
        segments: 512,
        radial: 16,
        tube: 0.02,
    },
    Case {
        name: "p1q12",
        p: 1,
        q: 12,
        segments: 1024,
        radial: 16,
        tube: 0.02,
    },
    Case {
        name: "p1q16",
        p: 1,
        q: 16,
        segments: 2048,
        radial: 16,
        tube: 0.02,
    },
    Case {
        name: "ordinary-p2q3",
        p: 2,
        q: 3,
        segments: 64,
        radial: 8,
        tube: 0.2,
    },
    Case {
        name: "ordinary-p3q2",
        p: 3,
        q: 2,
        segments: 96,
        radial: 12,
        tube: 0.08,
    },
];
fn source_center(u: f32, p: f32, q: f32) -> Vec3 {
    let cu = (p * u).cos();
    let su = (p * u).sin();
    let qu = q * u;
    let cs = qu.cos();
    let r = 1.0 * (2.0 + cs) * 0.5;
    Vec3::new(r * cu, 1.0 * qu.sin() * 0.5, r * su)
}
fn center_tangent(c: Case, i: u32) -> (Vec3, Vec3) {
    let u = (i as f32 / c.segments as f32) * TAU;
    let center = source_center(u, c.p as f32, c.q as f32);
    let ahead = source_center(u + 0.001, c.p as f32, c.q as f32);
    (center, (ahead - center).try_normalize().unwrap_or(Vec3::X))
}
fn legacy_vertex(c: Case, i: u32, j: u32) -> Vertex {
    // Literal old operation order for the no-switch compatibility witness.
    let (center, tangent) = center_tangent(c, i);
    let up = if tangent.y.abs() < 0.99 {
        Vec3::Y
    } else {
        Vec3::Z
    };
    let n = tangent.cross(up).try_normalize().unwrap_or(Vec3::Z);
    let b = n.cross(tangent).try_normalize().unwrap_or(Vec3::Y);
    let v = (j as f32 / c.radial as f32) * TAU;
    let d = n * v.cos() + b * v.sin();
    Vertex {
        position: center + d * c.tube,
        normal: d.try_normalize().unwrap_or(Vec3::Y),
        uv: [
            (i as f32 / c.segments as f32) * 4.0,
            j as f32 / c.radial as f32,
        ],
    }
}
fn words(v: Vertex) -> [u32; 8] {
    let [x, y, z] = v.position.to_array();
    let [nx, ny, nz] = v.normal.to_array();
    [x, y, z, nx, ny, nz, v.uv[0], v.uv[1]].map(f32::to_bits)
}
fn wide(v: Vec3) -> [f64; 3] {
    v.to_array().map(f64::from)
}
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn sub(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    core::array::from_fn(|k| a[k] - b[k])
}
fn len(a: [f64; 3]) -> f64 {
    dot(a, a).sqrt()
}
fn cross(a: [f64; 3], b: [f64; 3]) -> [f64; 3] {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
fn build(c: Case) -> MeshData {
    torus_knot(1.0, c.tube, c.segments, c.radial, c.p, c.q).unwrap()
}
fn capture(c: Case, m: &MeshData, legacy: bool) -> (f64, usize) {
    m.validate().unwrap();
    let stride = (c.radial + 1) as usize;
    assert_eq!(m.topology(), Topology::TriangleList);
    assert_eq!(m.vertices().len(), (c.segments as usize + 1) * stride);
    assert_eq!(m.indices().len(), (c.segments * c.radial * 6) as usize);
    assert!(m.colors().is_none() && m.tangents().is_none() && m.uv1().is_none());
    assert!(m.source_uv0().is_none() && m.joints().is_none() && m.weights().is_none());
    assert!(m.morph_targets().is_empty());
    println!(
        "R103_KNOT_MESH {} {} {} {} {} {:08x}",
        c.name,
        c.p,
        c.q,
        c.segments,
        c.radial,
        c.tube.to_bits()
    );
    let mut min_dot = 1.0_f64;
    let mut negative = 0_usize;
    for i in 0..=c.segments {
        let start = i as usize * stride;
        let row = &m.vertices()[start..start + stride];
        let (center, tangent) = center_tangent(c, i);
        let mut raw = String::new();
        for (j, v) in row.iter().enumerate() {
            let n = wide(v.normal);
            assert!(v.position.is_finite() && v.normal.is_finite());
            assert!((len(n) - 1.0).abs() <= 2.0e-6, "unit {} {i} {j}", c.name);
            // The product's sampled forward tangent is its authored geometry contract.
            assert!(
                dot(n, wide(tangent)).abs() <= 2.0e-5,
                "orthogonal {} {i} {j}",
                c.name
            );
            let delta = sub(wide(v.position), wide(center));
            assert!(
                (len(delta) - f64::from(c.tube)).abs() <= 5.0e-7,
                "tube radius {} {i} {j}",
                c.name
            );
            assert!(
                len(sub(delta, n.map(|x| x * f64::from(c.tube)))) <= 5.0e-7,
                "radial {} {i} {j}",
                c.name
            );
            assert_eq!(
                v.uv.map(f32::to_bits),
                [
                    (i as f32 / c.segments as f32) * 4.0,
                    j as f32 / c.radial as f32
                ]
                .map(f32::to_bits)
            );
            if legacy {
                assert_eq!(
                    words(*v),
                    words(legacy_vertex(c, i, j as u32)),
                    "ordinary literal {} {i} {j}",
                    c.name
                );
            }
            if i > 0 {
                let d = dot(n, wide(m.vertices()[start - stride + j].normal));
                min_dot = min_dot.min(d);
                negative += usize::from(d < 0.0);
            }
            if i == c.segments {
                assert!(
                    len(sub(wide(v.position), wide(m.vertices()[j].position))) < 1.0e-4,
                    "long seam position {} {j}",
                    c.name
                );
                assert!(
                    len(sub(n, wide(m.vertices()[j].normal))) < 0.01,
                    "long seam normal {} {j}",
                    c.name
                );
            }
            for w in words(*v) {
                use core::fmt::Write as _;
                write!(&mut raw, " {w:08x}").unwrap();
            }
        }
        assert!(len(sub(wide(row[0].position), wide(row[stride - 1].position))) < 1.0e-6);
        assert!(len(sub(wide(row[0].normal), wide(row[stride - 1].normal))) < 2.0e-6);
        println!("R103_KNOT_ROW {} {i}{raw}", c.name);
        if i < c.segments {
            let offset = i as usize * c.radial as usize * 6;
            let mut indices = String::new();
            for (j, pair) in m.indices()[offset..offset + c.radial as usize * 6]
                .as_chunks::<6>()
                .0
                .iter()
                .enumerate()
            {
                let a = (i as usize * stride + j) as u32;
                let b = a + stride as u32;
                assert_eq!(pair, &[a, b, a + 1, b, b + 1, a + 1]);
                for tri in pair.as_chunks::<3>().0 {
                    let vs = [
                        m.vertices()[tri[0] as usize],
                        m.vertices()[tri[1] as usize],
                        m.vertices()[tri[2] as usize],
                    ];
                    let face = cross(
                        sub(wide(vs[1].position), wide(vs[0].position)),
                        sub(wide(vs[2].position), wide(vs[0].position)),
                    );
                    let n = wide(vs[0].normal + vs[1].normal + vs[2].normal);
                    assert!(
                        len(face) > 0.0 && dot(face, n) > 0.0,
                        "facing {} {i} {j}",
                        c.name
                    );
                }
                for w in pair {
                    use core::fmt::Write as _;
                    write!(&mut indices, " {w:08x}").unwrap();
                }
            }
            println!("R103_KNOT_INDEX {} {i}{indices}", c.name);
        }
    }
    println!(
        "R103_KNOT_OBS {} min={min_dot:.12} negative={negative} vertices={} indices={} ordinary_literal={legacy}",
        c.name,
        m.vertices().len(),
        m.indices().len()
    );
    (min_dot, negative)
}
fn desired(c: Case) {
    let (min, negative) = capture(c, &build(c), false);
    assert!(
        min > 0.7 && negative == 0,
        "R103_KNOT_FRAME_REQUIRED {}",
        c.name
    );
}
#[test]
fn r103_desired_p1q8() {
    desired(CASES[0]);
}
#[test]
fn r103_desired_p1q12() {
    desired(CASES[1]);
}
#[test]
fn r103_desired_p1q16() {
    desired(CASES[2]);
}
#[test]
fn r103_control_ordinary_p2q3() {
    let (m, n) = capture(CASES[3], &build(CASES[3]), true);
    assert!(m > 0.7 && n == 0);
}
#[test]
fn r103_control_ordinary_p3q2() {
    let (m, n) = capture(CASES[4], &build(CASES[4]), true);
    assert!(m > 0.7 && n == 0);
}
#[test]
fn r103_control_invalid_budget() {
    let cases = [
        (
            "zero-p",
            1.0,
            0.02,
            512,
            16,
            0,
            8,
            MeshError::InvalidPrimitive,
        ),
        (
            "zero-q",
            1.0,
            0.02,
            512,
            16,
            1,
            0,
            MeshError::InvalidPrimitive,
        ),
        (
            "nan-radius",
            f32::NAN,
            0.02,
            512,
            16,
            1,
            8,
            MeshError::InvalidPrimitive,
        ),
        (
            "infinite-tube",
            1.0,
            f32::INFINITY,
            512,
            16,
            1,
            8,
            MeshError::InvalidPrimitive,
        ),
        (
            "short-tubular",
            1.0,
            0.02,
            7,
            16,
            1,
            8,
            MeshError::InvalidPrimitive,
        ),
        (
            "short-radial",
            1.0,
            0.02,
            512,
            2,
            1,
            8,
            MeshError::InvalidPrimitive,
        ),
        (
            "budget",
            1.0,
            0.02,
            u32::MAX,
            16,
            1,
            8,
            MeshError::TooManyVertices,
        ),
    ];
    for (name, r, t, s, d, p, q, e) in cases {
        assert_eq!(torus_knot(r, t, s, d, p, q).unwrap_err(), e);
        println!("R103_KNOT_INVALID {name} {e:?}");
    }
}

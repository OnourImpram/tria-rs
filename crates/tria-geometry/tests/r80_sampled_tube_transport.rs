//! R80 sampled tube frame regression: all raw authored samples and output
//! vertices retained, with independent planar circle and spatial frame checks.
//! Exact antipodal directions constrain compatibility, not a unique rotation axis.
use std::cell::Cell;

use tria_geometry::{MeshError, SampleCurve3, Topology, tube_along_curve};
use tria_math::Vec3;

type Wide = [f64; 3];
const RADIUS: f32 = 0.25;
const RADIAL: u32 = 4;
const TOL: f64 = 4.0e-6;

#[derive(Clone, Copy)]
struct Sample {
    point: Vec3,
    tangent: Vec3,
}

struct Samples {
    rows: Vec<Sample>,
    point_calls: Cell<usize>,
    tangent_calls: Cell<usize>,
}

impl Samples {
    fn new(rows: Vec<Sample>) -> Self {
        Self {
            rows,
            point_calls: Cell::new(0),
            tangent_calls: Cell::new(0),
        }
    }

    fn index(&self, t: f32) -> usize {
        let segments = (self.rows.len() - 1) as f32;
        let index = (t * segments) as usize;
        assert!(index < self.rows.len());
        assert_eq!(t, index as f32 / segments);
        index
    }
}

impl SampleCurve3 for Samples {
    fn sample_point(&self, t: f32) -> Vec3 {
        self.point_calls.set(self.point_calls.get() + 1);
        self.rows[self.index(t)].point
    }

    fn sample_tangent(&self, t: f32) -> Vec3 {
        self.tangent_calls.set(self.tangent_calls.get() + 1);
        self.rows[self.index(t)].tangent
    }
}

fn bits(v: [u32; 3]) -> Vec3 {
    Vec3::from_array(v.map(f32::from_bits))
}

fn sample(point: Vec3, tangent: Vec3) -> Sample {
    Sample { point, tangent }
}

/// Three exactly authored samples of a radius-two circle in XZ. The midpoint
/// tangent has raw (x,0,z); the two centers and endpoint tangent were rounded
/// independently from sin/cos, using 4*x*x/(x*x+z*z) for the final center X
/// (no cancellation near a complete revolution). The mirror reflects the
/// positive quarter-turn samples across X. The starting tangent is +Z.
fn circle(name: &str) -> Samples {
    let (p1, p2, t1, t2) = match name {
        "axis90" => (
            [0x40000000, 0x00000000, 0x40000000],
            [0x40800000, 0x00000000, 0x00000000],
            [0x3f800000, 0x00000000, 0x00000000],
            [0x00000000, 0x00000000, 0xbf800000],
        ),
        "mirror90" => (
            [0xc0000000, 0x00000000, 0x40000000],
            [0xc0800000, 0x00000000, 0x00000000],
            [0xbf800000, 0x00000000, 0x00000000],
            [0x80000000, 0x00000000, 0xbf800000],
        ),
        "near90acute" => (
            [0x3ffff000, 0x00000000, 0x40000000],
            [0x407fffff, 0x00000000, 0x3a7fffff],
            [0x3f800000, 0x00000000, 0x39800000],
            [0x39ffffff, 0x00000000, 0xbf7ffffe],
        ),
        "near90obtuse" => (
            [0x40000800, 0x00000000, 0x40000000],
            [0x407fffff, 0x00000000, 0xba7fffff],
            [0x3f800000, 0x00000000, 0xb9800000],
            [0xb9ffffff, 0x00000000, 0xbf7ffffe],
        ),
        "near180" => (
            [0x40800000, 0x00000000, 0x3a000000],
            [0x347fffff, 0x00000000, 0xba7fffff],
            [0x39800000, 0x00000000, 0xbf800000],
            [0xb9ffffff, 0x00000000, 0x3f7ffffe],
        ),
        "near180_wide_dot_rounds" => (
            [0x40800000, 0x00000000, 0x31000000],
            [0x22800000, 0x00000000, 0xb1800000],
            [0x30800000, 0x00000000, 0xbf800000],
            [0xb1000000, 0x00000000, 0x3f800000],
        ),
        "anti" => (
            [0x40800000, 0x00000000, 0x00000000],
            [0x00000000, 0x00000000, 0x80000000],
            [0x00000000, 0x00000000, 0xbf800000],
            [0x80000000, 0x00000000, 0x3f800000],
        ),
        _ => unreachable!("unknown circle fixture"),
    };
    Samples::new(vec![
        sample(Vec3::ZERO, Vec3::Z),
        sample(bits(p1), bits(t1)),
        sample(bits(p2), bits(t2)),
    ])
}

fn straight() -> Samples {
    Samples::new(vec![
        sample(Vec3::ZERO, Vec3::Z),
        sample(Vec3::Z, Vec3::Z),
        sample(Vec3::Z * 2.0, Vec3::Z),
    ])
}

fn fine_circle() -> Samples {
    let root = 2.0_f64.sqrt();
    Samples::new(vec![
        sample(Vec3::ZERO, Vec3::Z),
        sample(
            Vec3::new((2.0 - root) as f32, 0.0, root as f32),
            Vec3::new(1.0, 0.0, 1.0),
        ),
        sample(Vec3::new(2.0, 0.0, 2.0), Vec3::X),
        sample(
            Vec3::new((2.0 + root) as f32, 0.0, root as f32),
            Vec3::new(1.0, 0.0, -1.0),
        ),
        sample(Vec3::new(4.0, 0.0, 0.0), -Vec3::Z),
    ])
}

fn ordinary_spatial() -> Samples {
    // C(t) = (t², t³, 2t), exact dyadic point and derivative coordinates.
    Samples::new(
        [0.0_f32, 0.25, 0.5, 0.75, 1.0]
            .into_iter()
            .map(|t| {
                sample(
                    Vec3::new(t * t, t * t * t, 2.0 * t),
                    Vec3::new(2.0 * t, 3.0 * t * t, 2.0),
                )
            })
            .collect(),
    )
}

fn wide(v: Vec3) -> Wide {
    v.to_array().map(f64::from)
}

fn dot(a: Wide, b: Wide) -> f64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}

fn cross(a: Wide, b: Wide) -> Wide {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn unit(v: Wide) -> Wide {
    let length = dot(v, v).sqrt();
    assert!(length.is_finite() && length > 0.0);
    v.map(|x| x / length)
}

fn near(a: f64, b: f64) -> bool {
    (a - b).abs() <= TOL
}

fn same(a: Wide, b: Wide) -> bool {
    a.into_iter().zip(b).all(|(x, y)| near(x, y))
}

fn cardinal(n: Wide, b: Wide, j: usize) -> Wide {
    match j {
        0 | 4 => n,
        1 => b,
        2 => n.map(|x| -x),
        3 => b.map(|x| -x),
        _ => unreachable!(),
    }
}

fn words(v: Vec3) -> String {
    format!(
        "{:08x},{:08x},{:08x}",
        v.x.to_bits(),
        v.y.to_bits(),
        v.z.to_bits()
    )
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Phase {
    Planar,
    AntipodalLegacy,
    Spatial,
}

fn check(name: &str, curve: &Samples, phase: Phase) {
    let seg = u32::try_from(curve.rows.len() - 1).unwrap();
    let mesh = tube_along_curve(curve, seg, RADIUS, RADIAL).unwrap();
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.vertices().len(), curve.rows.len() * 5);
    assert_eq!(mesh.indices().len(), seg as usize * 24);
    assert_eq!(mesh.triangle_count(), seg as usize * 8);
    mesh.validate().unwrap();
    assert_eq!(curve.point_calls.get(), curve.rows.len());
    assert_eq!(curve.tangent_calls.get(), curve.rows.len() + 1);
    println!(
        "R80_TUBE_CASE case={name} samples={} vertices={} indices={} point_calls={} tangent_calls={}",
        curve.rows.len(),
        mesh.vertices().len(),
        mesh.indices().len(),
        curve.point_calls.get(),
        curve.tangent_calls.get()
    );

    // Authored index sequence, streams and closed UV seam are independent of
    // the frame algorithm. Record every represented vertex, without a hash
    // hiding the point or normal that caused an intended red.
    let mut indices = Vec::new();
    for i in 0..seg {
        for j in 0..RADIAL {
            let a = i * 5 + j;
            let b = (i + 1) * 5 + j;
            indices.extend_from_slice(&[a, a + 1, b, b, a + 1, b + 1]);
        }
    }
    assert_eq!(mesh.indices(), indices.as_slice());
    println!(
        "R80_TUBE_INDEX case={name} data={}",
        mesh.indices()
            .iter()
            .map(u32::to_string)
            .collect::<Vec<_>>()
            .join(",")
    );

    let mut geometry_ok = true;
    let mut phase_ok = true;
    for (i, (s, ring)) in curve
        .rows
        .iter()
        .zip(mesh.vertices().as_chunks::<5>().0)
        .enumerate()
    {
        let t = unit(wide(s.tangent));
        let c = wide(s.point);
        let n0 = wide(ring[0].normal);
        let b0 = wide(ring[1].normal);
        println!(
            "R80_TUBE_INPUT case={name} ring={i} p={} t={}",
            words(s.point),
            words(s.tangent)
        );
        // Known planar minimum-turn axis comes directly from the represented
        // tangent, not the production projection/transport. Exactly antipodal
        // samples have no unique transported phase; preserve old -X.
        let expected = match phase {
            Phase::Planar => Some(([-t[2], 0.0, t[0]], [0.0, -1.0, 0.0])),
            Phase::AntipodalLegacy => {
                let n = [-1.0, 0.0, 0.0];
                Some((n, cross(t, n)))
            }
            Phase::Spatial if i == 0 => Some(([-1.0, 0.0, 0.0], [0.0, -1.0, 0.0])),
            Phase::Spatial => None,
        };
        // Every frame must have a consistently oriented ring basis, even
        // where its exact spatial phase is outside this narrow correction.
        geometry_ok &= near(dot(n0, b0), 0.0) && same(cross(t, n0), b0);
        for (j, v) in ring.iter().enumerate() {
            assert_eq!(v.uv, [i as f32 / seg as f32, j as f32 / 4.0]);
            let p = wide(v.position);
            let n = wide(v.normal);
            let radial: Wide = std::array::from_fn(|k| (p[k] - c[k]) / f64::from(RADIUS));
            geometry_ok &= near(dot(n, t), 0.0)
                && near(dot(radial, t), 0.0)
                && near(dot(n, n), 1.0)
                && near(dot(radial, radial), 1.0)
                && same(radial, n)
                && same(n, cardinal(n0, b0, j));
            if let Some((n, b)) = expected {
                let d = cardinal(n, b, j);
                phase_ok &= same(wide(v.normal), d) && same(radial, d);
            }
            println!(
                "R80_TUBE_VERTEX case={name} ring={i} j={j} p={} n={} uv={:08x},{:08x}",
                words(v.position),
                words(v.normal),
                v.uv[0].to_bits(),
                v.uv[1].to_bits()
            );
        }
    }

    let bounds = mesh.bounds().unwrap();
    let mut min = Vec3::ONE * f32::INFINITY;
    let mut max = Vec3::ONE * f32::NEG_INFINITY;
    for v in mesh.vertices() {
        min = min.min(v.position);
        max = max.max(v.position);
    }
    assert_eq!(bounds.min(), min);
    assert_eq!(bounds.max(), max);
    println!(
        "R80_TUBE_BOUNDS case={name} min={} max={}",
        words(bounds.min()),
        words(bounds.max())
    );
    println!("R80_TUBE_RESULT case={name} geometry={geometry_ok} phase={phase_ok}");
    assert!(
        geometry_ok && phase_ok,
        "R80 intended sampled tube frame mismatch case={name}"
    );
}

#[test]
fn r80_prior_straight_frame() {
    check("straight", &straight(), Phase::Planar);
}

#[test]
fn r80_prior_fine_circle_frame() {
    check("fine", &fine_circle(), Phase::Planar);
}

#[test]
fn r80_prior_exact_antipodal_sample() {
    check("anti", &circle("anti"), Phase::AntipodalLegacy);
}

#[test]
fn r80_prior_ordinary_spatial_frame() {
    check("spatial", &ordinary_spatial(), Phase::Spatial);
}

#[test]
fn r80_prior_typed_denials() {
    let curve = straight();
    for (name, seg, radius, radial, want) in [
        ("nan", 2, f32::NAN, 4, MeshError::InvalidPrimitive),
        ("inf", 2, f32::INFINITY, 4, MeshError::InvalidPrimitive),
        (
            "negative_inf",
            2,
            f32::NEG_INFINITY,
            4,
            MeshError::InvalidPrimitive,
        ),
        ("zero", 2, 0.0, 4, MeshError::InvalidPrimitive),
        ("negative_zero", 2, -0.0, 4, MeshError::InvalidPrimitive),
        ("negative", 2, -0.25, 4, MeshError::InvalidPrimitive),
        ("short", 1, RADIUS, 4, MeshError::InvalidPrimitive),
        ("radial", 2, RADIUS, 2, MeshError::InvalidPrimitive),
        (
            "tubular_budget",
            u32::MAX,
            RADIUS,
            4,
            MeshError::TooManyVertices,
        ),
        (
            "radial_budget",
            2,
            RADIUS,
            u32::MAX,
            MeshError::TooManyVertices,
        ),
        (
            "product_budget",
            u32::MAX,
            RADIUS,
            u32::MAX,
            MeshError::TooManyVertices,
        ),
    ] {
        let result = tube_along_curve(&curve, seg, radius, radial).unwrap_err();
        println!("R80_TUBE_DENIAL case={name} error={result:?}");
        assert_eq!(result, want);
    }
    assert_eq!(curve.point_calls.get(), 0);
    assert_eq!(curve.tangent_calls.get(), 0);
    let mut curve = straight();
    curve.rows[1].point.x = f32::NAN;
    let result = tube_along_curve(&curve, 2, RADIUS, RADIAL).unwrap_err();
    println!("R80_TUBE_DENIAL case=nonfinite_center error={result:?}");
    assert_eq!(result, MeshError::NonFiniteVertex);
    println!(
        "R80_TUBE_DENIAL_RESULT invalid_preflight_calls=0 center_point_calls={} center_tangent_calls={}",
        curve.point_calls.get(),
        curve.tangent_calls.get()
    );
    assert_eq!(curve.point_calls.get(), 3);
    assert_eq!(curve.tangent_calls.get(), 4);
}

#[test]
fn r80_desired_axis90_frame() {
    check("axis90", &circle("axis90"), Phase::Planar);
}

#[test]
fn r80_desired_mirror90_frame() {
    check("mirror90", &circle("mirror90"), Phase::Planar);
}

#[test]
fn r80_desired_near90_acute_frame() {
    check("near90acute", &circle("near90acute"), Phase::Planar);
}

#[test]
fn r80_desired_near90_obtuse_frame() {
    check("near90obtuse", &circle("near90obtuse"), Phase::Planar);
}

#[test]
fn r80_desired_near180_frame() {
    check("near180", &circle("near180"), Phase::Planar);
}

#[test]
fn r80_desired_near180_wide_dot_rounds() {
    check(
        "near180_wide_dot_rounds",
        &circle("near180_wide_dot_rounds"),
        Phase::Planar,
    );
}

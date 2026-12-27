//! R82 asymmetric path extrusion: exact authored section, complete represented
//! vertices/indices, and independent planar or retained acute frame references.
//! An exact antipode retains its previous phase; it has no unique turn axis.
use std::cell::Cell;

use tria_geometry::{MeshError, SampleCurve3, Topology, extrude_along_curve};
use tria_math::Vec3;

type Wide = [f64; 3];
const RING: [[f32; 2]; 4] = [[-0.25, -0.125], [0.5, -0.125], [0.5, 0.25], [-0.25, 0.25]];
const U: [f32; 5] = [0.0, 0.75, 1.125, 1.875, 2.25];
const EPSILON: f32 = 1.0 / 1_048_576.0;
const TOL: f64 = 5.0e-6;

#[derive(Clone, Copy)]
struct Sample {
    point: Vec3,
    tangent: Vec3,
}

struct Samples {
    rows: [Sample; 3],
    point_calls: Cell<usize>,
    tangent_calls: Cell<usize>,
}

impl Samples {
    fn new(points: [Vec3; 3], tangents: [Vec3; 3]) -> Self {
        Self {
            rows: std::array::from_fn(|i| Sample {
                point: points[i],
                tangent: tangents[i],
            }),
            point_calls: Cell::new(0),
            tangent_calls: Cell::new(0),
        }
    }

    fn index(t: f32) -> usize {
        let i = (t * 2.0) as usize;
        assert!(i < 3);
        assert_eq!(t, i as f32 * 0.5);
        i
    }
}

impl SampleCurve3 for Samples {
    fn sample_point(&self, t: f32) -> Vec3 {
        let i = Self::index(t);
        assert_eq!(i, self.point_calls.get());
        self.point_calls.set(i + 1);
        self.rows[i].point
    }

    fn sample_tangent(&self, t: f32) -> Vec3 {
        let i = Self::index(t);
        assert_eq!(i, self.tangent_calls.get());
        self.tangent_calls.set(i + 1);
        self.rows[i].tangent
    }
}

fn samples(name: &str) -> Samples {
    let (mid, last, tangents) = match name {
        "straight" => (Vec3::Z * 2.0, Vec3::Z * 4.0, [Vec3::Z; 3]),
        "zero_tangent" => (Vec3::Z * 2.0, Vec3::Z * 4.0, [Vec3::Z, Vec3::ZERO, Vec3::Z]),
        "positive_quarter" => (
            Vec3::new(0.0, 2.0, 2.0),
            Vec3::new(0.0, 4.0, 2.0),
            [Vec3::Z, Vec3::Y, Vec3::Y],
        ),
        "negative_quarter" => (
            Vec3::new(0.0, -2.0, 2.0),
            Vec3::new(0.0, -4.0, 2.0),
            [Vec3::Z, -Vec3::Y, -Vec3::Y],
        ),
        "x_quarter" => (
            Vec3::new(2.0, 0.0, 2.0),
            Vec3::new(4.0, 0.0, 2.0),
            [Vec3::Z, Vec3::X, Vec3::X],
        ),
        "antipode" => (
            Vec3::new(0.0, -4.0, 0.0),
            Vec3::new(0.0, -4.0, -2.0),
            [Vec3::Z, -Vec3::Z, -Vec3::Z],
        ),
        "near_antipode" => {
            // A represented radius-two near-half circle followed by a straight
            // sample; the nonzero turn axis survives while the f32 dot is -1.
            let t = Vec3::new(0.0, -EPSILON, -1.0);
            (
                Vec3::new(0.0, -4.0, 2.0 * EPSILON),
                Vec3::new(0.0, -4.0 - 2.0 * EPSILON, -2.0 + 2.0 * EPSILON),
                [Vec3::Z, t, t],
            )
        }
        "vertical_up" => (Vec3::Y * 2.0, Vec3::Y * 4.0, [Vec3::Y; 3]),
        "vertical_down" => (-Vec3::Y * 2.0, -Vec3::Y * 4.0, [-Vec3::Y; 3]),
        "acute_spatial" => {
            // C(t)=(t²,t²,2t) to t=.5, then a straight continuation.
            let t = Vec3::new(1.0, 1.0, 2.0);
            (
                Vec3::new(0.25, 0.25, 1.0),
                Vec3::new(0.75, 0.75, 2.0),
                [Vec3::Z, t, t],
            )
        }
        _ => unreachable!("unexpected R82 sample case"),
    };
    Samples::new([Vec3::ZERO, mid, last], tangents)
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

fn sub(a: Wide, b: Wide) -> Wide {
    std::array::from_fn(|i| a[i] - b[i])
}

fn near(a: f64, b: f64) -> bool {
    (a - b).abs() <= TOL
}

fn same(a: Wide, b: Wide) -> bool {
    a.into_iter().zip(b).all(|(x, y)| near(x, y))
}

fn effective(name: &str, row: Sample) -> Wide {
    if name == "zero_tangent" && row.tangent == Vec3::ZERO {
        [0.0, 0.0, 1.0]
    } else {
        unit(wide(row.tangent))
    }
}

fn phase_axes(name: &str, t: Wide) -> [Wide; 2] {
    let x_axis = [1.0, 0.0, 0.0];
    let up = [0.0, 1.0, 0.0];
    match name {
        // Closed-form planar shortest-turn frame, independent of production
        // fallback/projection, and independent of the circular tube helper.
        "positive_quarter" | "negative_quarter" | "near_antipode" => [x_axis, [0.0, t[2], -t[1]]],
        "vertical_up" | "vertical_down" => [[t[1], 0.0, 0.0], [0.0, 0.0, -1.0]],
        "acute_spatial" => {
            // Retain the documented ordinary healthy projection, not a general
            // exact spatial rotation-minimizing frame for every acute turn.
            let y = unit(std::array::from_fn(|i| up[i] - t[i] * t[1]));
            [cross(y, t), y]
        }
        "straight" | "zero_tangent" | "x_quarter" | "antipode" => [[t[2], 0.0, -t[0]], up],
        _ => unreachable!("unexpected R82 frame case"),
    }
}

fn placed(center: Wide, [x, y]: [Wide; 2], uv: [f32; 2]) -> Wide {
    std::array::from_fn(|i| center[i] + x[i] * f64::from(uv[0]) + y[i] * f64::from(uv[1]))
}

fn side_normal([x, y]: [Wide; 2], edge: usize) -> Wide {
    match edge {
        0 => y.map(|v| -v),
        1 => x,
        2 => y,
        3 => x.map(|v| -v),
        _ => unreachable!(),
    }
}

/// Sweep order is two cap rings (last, first), then each edge's two corner
/// occurrences over all three levels. Cap normals are independent of phase.
fn vertex_role(i: usize) -> (usize, usize, Option<usize>) {
    if i < 4 {
        (2, i, None)
    } else if i < 8 {
        (0, i - 4, None)
    } else {
        let edge = (i - 8) / 6;
        let occurrence = (i - 8) % 6;
        (occurrence / 2, (edge + occurrence % 2) % 4, Some(edge))
    }
}

fn indices() -> Vec<u32> {
    // Convex quad cap diagonal 0–2; below cap has the reversed winding.
    let mut out = vec![0, 1, 2, 2, 3, 0, 4, 6, 5, 6, 4, 7];
    for e in 0..4 {
        for row in 0..2 {
            let a = 8 + 6 * e + 2 * row;
            out.extend([a, a + 1, a + 3, a, a + 3, a + 2]);
        }
    }
    out
}

fn words(v: Vec3) -> String {
    format!(
        "{:08x},{:08x},{:08x}",
        v.x.to_bits(),
        v.y.to_bits(),
        v.z.to_bits()
    )
}

fn check_case(name: &str) {
    let curve = samples(name);
    let contour = RING;
    let before = contour;
    let mesh = extrude_along_curve(&contour, &[], &curve, 2).unwrap();
    assert_eq!(contour, before);
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.vertices().len(), 32);
    assert_eq!(mesh.indices().len(), 60);
    assert_eq!(mesh.triangle_count(), 20);
    mesh.validate().unwrap();
    assert!(mesh.tangents().is_none() && mesh.uv1().is_none() && mesh.colors().is_none());
    assert!(mesh.joints().is_none() && mesh.weights().is_none() && mesh.morph_targets().is_empty());
    assert_eq!(curve.point_calls.get(), 3);
    assert_eq!(curve.tangent_calls.get(), 3);
    println!(
        "R82_SWEEP_CASE case={name} samples=3 vertices=32 indices=60 triangles=20 point_calls=3 tangent_calls=3"
    );
    for (i, row) in curve.rows.iter().enumerate() {
        println!(
            "R82_SWEEP_INPUT case={name} level={i} p={} t={}",
            words(row.point),
            words(row.tangent)
        );
    }
    assert_eq!(mesh.indices(), indices().as_slice());
    println!(
        "R82_SWEEP_INDEX case={name} data={}",
        mesh.indices()
            .iter()
            .map(u32::to_string)
            .collect::<Vec<_>>()
            .join(",")
    );

    let tangents = curve.rows.map(|s| effective(name, s));
    let centers = curve.rows.map(|s| wide(s.point));
    let chord = |i: usize| {
        let d = sub(centers[i], centers[i + 1]);
        dot(d, d).sqrt()
    };
    let v = [chord(0) + chord(1), chord(1), 0.0];
    let actual_axes: [[Wide; 2]; 3] = std::array::from_fn(|i| {
        // Recover actual axes from the three distinct authored corners, not
        // from the expected normal or from the production frame implementation.
        let p0 = wide(mesh.vertices()[8 + 2 * i].position);
        let p1 = wide(mesh.vertices()[9 + 2 * i].position);
        let p3 = wide(mesh.vertices()[26 + 2 * i].position);
        [
            sub(p1, p0).map(|z| z / 0.75),
            sub(p3, p0).map(|z| z / 0.375),
        ]
    });
    let mut geometry_ok = true;
    for (i, [x, y]) in actual_axes.iter().copied().enumerate() {
        geometry_ok &= near(dot(x, x), 1.0) && near(dot(y, y), 1.0) && near(dot(x, y), 0.0);
        geometry_ok &= same(cross(x, y), tangents[i]);
    }
    let mut point_mismatch = 0;
    let mut normal_mismatch = 0;
    for (i, vert) in mesh.vertices().iter().enumerate() {
        let (level, corner, edge) = vertex_role(i);
        let p = RING[corner];
        let t = tangents[level];
        let desired = phase_axes(name, t);
        let cap = t.map(|z| if level == 0 { -z } else { z });
        let want_normal = edge.map_or(cap, |e| side_normal(desired, e));
        let actual_normal = edge.map_or(cap, |e| side_normal(actual_axes[level], e));
        geometry_ok &= same(
            wide(vert.position),
            placed(centers[level], actual_axes[level], p),
        );
        geometry_ok &= same(wide(vert.normal), actual_normal)
            && near(dot(wide(vert.normal), wide(vert.normal)), 1.0);
        if let Some(e) = edge {
            let u = U[e + (i - 8) % 2];
            geometry_ok &= vert.uv[0] == u && near(f64::from(vert.uv[1]), v[level]);
        } else {
            geometry_ok &= vert.uv == p;
        }
        point_mismatch += usize::from(!same(
            wide(vert.position),
            placed(centers[level], desired, p),
        ));
        normal_mismatch += usize::from(!same(wide(vert.normal), want_normal));
        println!(
            "R82_SWEEP_VERTEX case={name} i={i} level={level} corner={corner} p={} n={} uv={:08x},{:08x}",
            words(vert.position),
            words(vert.normal),
            vert.uv[0].to_bits(),
            vert.uv[1].to_bits()
        );
    }
    let lower = mesh
        .vertices()
        .iter()
        .map(|v| v.position)
        .fold(Vec3::ONE * f32::INFINITY, Vec3::min);
    let upper = mesh
        .vertices()
        .iter()
        .map(|v| v.position)
        .fold(Vec3::ONE * f32::NEG_INFINITY, Vec3::max);
    let bounds = mesh.bounds().unwrap();
    assert_eq!(bounds.min(), lower);
    assert_eq!(bounds.max(), upper);
    println!(
        "R82_SWEEP_BOUNDS case={name} min={} max={}",
        words(bounds.min()),
        words(bounds.max())
    );
    println!(
        "R82_SWEEP_RESULT case={name} geometry={geometry_ok} point_mismatch={point_mismatch} normal_mismatch={normal_mismatch}"
    );
    assert!(
        geometry_ok,
        "R82 unrelated geometry or stream defect case={name}"
    );
    assert_eq!(
        (point_mismatch, normal_mismatch),
        (0, 0),
        "R82 intended asymmetric section phase mismatch case={name}"
    );
}

#[test]
fn r82_prior_cardinal_and_antipodal_sections() {
    for name in ["straight", "positive_quarter", "x_quarter", "antipode"] {
        check_case(name);
    }
}

#[test]
fn r82_prior_initial_vertical_and_zero_tangent() {
    for name in ["vertical_up", "vertical_down", "zero_tangent"] {
        check_case(name);
    }
}

#[test]
fn r82_prior_ordinary_acute_spatial_section() {
    check_case("acute_spatial");
}

#[test]
fn r82_prior_typed_denials() {
    let curve = samples("straight");
    for (case, segments, expected) in [
        ("zero_segments", 0, MeshError::InvalidPrimitive),
        ("budget", u32::MAX, MeshError::TooManyVertices),
    ] {
        let result = extrude_along_curve(&RING, &[], &curve, segments).unwrap_err();
        assert_eq!(result, expected);
        println!("R82_SWEEP_DENIAL case={case} error={result:?} point_calls=0 tangent_calls=0");
        assert_eq!(curve.point_calls.get(), 0);
        assert_eq!(curve.tangent_calls.get(), 0);
    }
    for (case, contour) in [
        ("short_contour", &[[0.0, 0.0], [1.0, 0.0]][..]),
        (
            "crossing_contour",
            &[[0.0, 0.0], [1.0, 1.0], [0.0, 1.0], [1.0, 0.0]][..],
        ),
        (
            "nonfinite_contour",
            &[[0.0, 0.0], [1.0, 0.0], [f32::NAN, 1.0]][..],
        ),
    ] {
        let curve = samples("straight");
        let result = extrude_along_curve(contour, &[], &curve, 2).unwrap_err();
        assert_eq!(result, MeshError::InvalidPrimitive);
        assert_eq!(curve.point_calls.get(), 3);
        assert_eq!(curve.tangent_calls.get(), 3);
        println!("R82_SWEEP_DENIAL case={case} error={result:?} point_calls=3 tangent_calls=3");
    }
    let mut curve = samples("straight");
    curve.rows[1].point.x = f32::NAN;
    let result = extrude_along_curve(&RING, &[], &curve, 2).unwrap_err();
    assert_eq!(result, MeshError::NonFiniteVertex);
    assert_eq!(curve.point_calls.get(), 3);
    assert_eq!(curve.tangent_calls.get(), 3);
    println!(
        "R82_SWEEP_DENIAL case=nonfinite_center error={result:?} point_calls=3 tangent_calls=3"
    );
}

#[test]
fn r82_desired_negative_quarter_section_phase() {
    check_case("negative_quarter");
}

#[test]
fn r82_desired_near_antipodal_section_phase() {
    check_case("near_antipode");
}

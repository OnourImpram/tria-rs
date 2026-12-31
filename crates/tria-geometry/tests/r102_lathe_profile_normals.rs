//! R102 frozen runtime witnesses: admitted lathe geometry, scale-stable
//! meridian normals and literal ordinary-path controls. No product hooks.
use std::f32::consts::{PI, TAU};

use tria_geometry::{MeshData, MeshError, Topology, Vertex, capsule, lathe};
use tria_math::Vec3;

const SEGMENTS: u32 = 8;
const STRIDE: usize = 9;
const SMALL: f32 = f32::from_bits(0x3380_0000); // 2^-24
const LIP: f32 = f32::from_bits(0x3480_0000); // 2^-22
const LARGE: f32 = f32::from_bits(0x5f80_0000); // 2^64
const TOL: f64 = 2.0e-6;

type Profile = [(f32, f32)];

fn f32_words<const N: usize>(v: [f32; N]) -> [u32; N] {
    v.map(f32::to_bits)
}

fn vertex_words(v: &Vertex) -> [u32; 8] {
    let [x, y, z] = v.position.to_array();
    let [nx, ny, nz] = v.normal.to_array();
    let [u, t] = v.uv;
    f32_words([x, y, z, nx, ny, nz, u, t])
}

fn position_uv_words(v: &Vertex) -> [u32; 5] {
    let [x, y, z] = v.position.to_array();
    f32_words([x, y, z, v.uv[0], v.uv[1]])
}

// This literal old arithmetic is a compatibility witness. It is not the
// desired normal oracle and cannot admit a failed setup as an expected red.
fn old_meridian(profile: &Profile, j: usize) -> (f32, f32) {
    let (r, y) = profile[j];
    let (dr, dy) = if j == 0 {
        (profile[1].0 - r, profile[1].1 - y)
    } else if j == profile.len() - 1 {
        (r - profile[j - 1].0, y - profile[j - 1].1)
    } else {
        (
            profile[j + 1].0 - profile[j - 1].0,
            profile[j + 1].1 - profile[j - 1].1,
        )
    };
    let n_len = (dy * dy + dr * dr).sqrt();
    if n_len > 1e-6 {
        (dy / n_len, -dr / n_len)
    } else {
        (1.0, 0.0)
    }
}

fn old_vertex(profile: &Profile, j: usize, i: u32) -> Vertex {
    let (r, y) = profile[j];
    let (nr, ny) = old_meridian(profile, j);
    let u = i as f32 / SEGMENTS as f32;
    let theta = u * TAU;
    Vertex {
        position: Vec3::new(r * theta.cos(), y, r * theta.sin()),
        normal: Vec3::new(nr * theta.cos(), ny, nr * theta.sin())
            .try_normalize()
            .unwrap_or(Vec3::Y),
        uv: [u, j as f32 / (profile.len() - 1) as f32],
    }
}

fn exact_indices(rings: usize) -> Vec<u32> {
    let mut indices = Vec::new();
    for j in 0..u32::try_from(rings - 1).unwrap() {
        for i in 0..SEGMENTS {
            let a = j * (SEGMENTS + 1) + i;
            let b = a + SEGMENTS + 1;
            indices.extend([a, b, a + 1, b, b + 1, a + 1]);
        }
    }
    indices
}

fn old_words_match(mesh: &MeshData, profile: &Profile) -> bool {
    mesh.vertices().iter().enumerate().all(|(k, actual)| {
        vertex_words(actual) == vertex_words(&old_vertex(profile, k / STRIDE, (k % STRIDE) as u32))
    })
}

fn capture(case: &str, mesh: &MeshData, profile: &Profile) {
    mesh.validate().unwrap();
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.vertices().len(), profile.len() * STRIDE);
    assert_eq!(mesh.indices(), exact_indices(profile.len()));
    assert_eq!(
        mesh.triangle_count(),
        2 * SEGMENTS as usize * (profile.len() - 1)
    );
    assert!(mesh.tangents().is_none());
    assert!(mesh.uv1().is_none());
    assert!(mesh.source_uv0().is_none());
    assert!(mesh.colors().is_none());
    assert!(mesh.joints().is_none());
    assert!(mesh.weights().is_none());
    assert!(mesh.morph_targets().is_empty());
    let bounds = mesh.bounds().unwrap();
    let mut lo = Vec3::ONE * f32::INFINITY;
    let mut hi = Vec3::ONE * f32::NEG_INFINITY;
    for (k, vertex) in mesh.vertices().iter().enumerate() {
        let expected = old_vertex(profile, k / STRIDE, (k % STRIDE) as u32);
        assert_eq!(position_uv_words(vertex), position_uv_words(&expected));
        assert!(vertex.position.is_finite() && vertex.normal.is_finite());
        assert!(bounds.contains(vertex.position));
        lo = lo.min(vertex.position);
        hi = hi.max(vertex.position);
    }
    assert_eq!(f32_words(bounds.min().to_array()), f32_words(lo.to_array()));
    assert_eq!(f32_words(bounds.max().to_array()), f32_words(hi.to_array()));

    let profile_words: Vec<u32> = profile
        .iter()
        .flat_map(|&(r, y)| f32_words([r, y]))
        .collect();
    println!(
        "R102_LATHE_PROFILE case={case} rings={} radial={SEGMENTS} words={profile_words:?}",
        profile.len()
    );
    for (j, ring) in mesh.vertices().as_chunks::<STRIDE>().0.iter().enumerate() {
        let words: Vec<u32> = ring.iter().flat_map(vertex_words).collect();
        println!("R102_LATHE_RAW case={case} ring={j} words={words:?}");
    }
    println!("R102_LATHE_INDEX case={case} words={:?}", mesh.indices());
}

fn near_normal(v: Vec3, radial: f64, axial: f64, i: u32) -> bool {
    // Analytic meridian direction and independently evaluated azimuth. Do not
    // require identical libm treatment of the full-turn seam.
    let angle = f64::from(i) / f64::from(SEGMENTS) * std::f64::consts::TAU;
    let [x, y, z] = v.to_array().map(f64::from);
    let want = [radial * angle.cos(), axial, radial * angle.sin()];
    [x, y, z]
        .into_iter()
        .zip(want)
        .all(|(actual, expected)| (actual - expected).abs() <= TOL)
        && ((x * x + y * y + z * z).sqrt() - 1.0).abs() <= TOL
}

fn direct_target(case: &str, profile: &Profile, radial: f64, axial: f64) {
    let mesh = lathe(profile, SEGMENTS).unwrap();
    capture(case, &mesh, profile);
    let mut matches = 0;
    for (k, v) in mesh.vertices().iter().enumerate() {
        matches += usize::from(near_normal(v.normal, radial, axial, (k % STRIDE) as u32));
    }
    finish_target(case, &mesh, profile, matches);
}

fn finish_target(case: &str, mesh: &MeshData, profile: &Profile, matches: usize) {
    let vertices = mesh.vertices().len();
    let desired = matches == vertices;
    let legacy = old_words_match(mesh, profile);
    println!(
        "R102_LATHE_RESULT case={case} expected={vertices} matched={matches} desired={desired} legacy={legacy}"
    );
    if !desired {
        // Only the actual unchanged old path with a failed analytic comparison
        // is the expected baseline red. Partial/malformed fixes fail distinctly.
        assert!(legacy, "unexpected nonlegacy mismatch {case}");
        panic!("R102_LATHE_NORMAL_REQUIRED:{case}");
    }
}

fn direct_control(case: &str, profile: &Profile, all_old_bits: bool) -> MeshData {
    let mesh = lathe(profile, SEGMENTS).unwrap();
    capture(case, &mesh, profile);
    if all_old_bits {
        assert!(old_words_match(&mesh, profile), "ordinary words: {case}");
    }
    println!("R102_LATHE_CONTROL case={case} literal_old={all_old_bits}");
    mesh
}

fn chord_direction(profile: &Profile, j: usize) -> (f64, f64) {
    let before = profile[j.saturating_sub(1)];
    let after = profile[(j + 1).min(profile.len() - 1)];
    let dr = f64::from(after.0) - f64::from(before.0);
    let dy = f64::from(after.1) - f64::from(before.1);
    let length = dr.hypot(dy);
    assert!(length > 0.0);
    (dy / length, -dr / length)
}

fn assert_direction(mesh: &MeshData, profile: &Profile) {
    for (j, ring) in mesh.vertices().as_chunks::<STRIDE>().0.iter().enumerate() {
        let (radial, axial) = chord_direction(profile, j);
        for (i, vertex) in ring.iter().enumerate() {
            assert!(near_normal(vertex.normal, radial, axial, i as u32));
        }
    }
}

// Verify front-facing ordinary nondegenerate faces independently of the
// promoted direction oracle. Used only on ordinary positive-scale control.
fn assert_facing(mesh: &MeshData) {
    let wide = |v: Vec3| v.to_array().map(f64::from);
    for tri in mesh.indices().as_chunks::<3>().0 {
        let [a, b, c] = tri.map(|i| mesh.vertices()[i as usize]);
        let [a0, b0, c0] = [a, b, c].map(|v| wide(v.position));
        let ab: [f64; 3] = std::array::from_fn(|i| b0[i] - a0[i]);
        let ac: [f64; 3] = std::array::from_fn(|i| c0[i] - a0[i]);
        let cross = [
            ab[1] * ac[2] - ab[2] * ac[1],
            ab[2] * ac[0] - ab[0] * ac[2],
            ab[0] * ac[1] - ab[1] * ac[0],
        ];
        assert!(cross.iter().any(|&x| x != 0.0));
        for v in [a, b, c] {
            let normal = wide(v.normal);
            assert!(
                cross
                    .into_iter()
                    .zip(normal)
                    .map(|(x, n)| x * n)
                    .sum::<f64>()
                    > 0.0
            );
        }
    }
}

fn capsule_profile(radius: f32, height: f32) -> Vec<(f32, f32)> {
    // Only the existing ring positions/UV order are frozen here. Desired
    // capsule normals are compared with the independent ordinary-scale mesh.
    let half = height * 0.5;
    let mut profile = Vec::new();
    for i in 0..=4 {
        let t = i as f32 / 4.0;
        let phi = -PI * 0.5 + t * (PI * 0.5);
        profile.push((radius * phi.cos().max(0.0), -half + radius * phi.sin()));
    }
    for i in 0..=4 {
        let t = i as f32 / 4.0;
        let phi = t * (PI * 0.5);
        profile.push((radius * phi.cos().max(0.0), half + radius * phi.sin()));
    }
    profile
}

#[test]
fn r102_desired_thin_lip() {
    direct_target("thin-lip", &[(1.0, 0.0), (1.0 + LIP, 0.0)], 0.0, -1.0);
}

#[test]
fn r102_desired_tiny_slope() {
    let d = std::f64::consts::FRAC_1_SQRT_2;
    direct_target("tiny-slope", &[(SMALL, 0.0), (2.0 * SMALL, SMALL)], d, -d);
}

#[test]
fn r102_desired_large_slope() {
    let d = std::f64::consts::FRAC_1_SQRT_2;
    direct_target("large-slope", &[(LARGE, 0.0), (2.0 * LARGE, LARGE)], d, -d);
}

#[test]
fn r102_desired_tiny_chord() {
    let d = std::f64::consts::FRAC_1_SQRT_2;
    direct_target(
        "tiny-chord",
        &[(1.0, 0.0), (1.0 + LIP, LIP), (1.0 + 2.0 * LIP, 2.0 * LIP)],
        d,
        -d,
    );
}

#[test]
fn r102_desired_tiny_capsule() {
    let ordinary = capsule(1.0, 2.0, 4, SEGMENTS).unwrap();
    let base_profile = capsule_profile(1.0, 2.0);
    capture("capsule-ordinary-anchor", &ordinary, &base_profile);
    assert!(old_words_match(&ordinary, &base_profile));
    assert_direction(&ordinary, &base_profile);
    // Distinguish cap orientation from a radial cylinder artifact.
    assert!(ordinary.vertices()[0].normal.y < -0.9);
    assert!(
        ordinary.vertices()[ordinary.vertices().len() - STRIDE]
            .normal
            .y
            > 0.9
    );

    let tiny = capsule(SMALL, 2.0 * SMALL, 4, SEGMENTS).unwrap();
    let tiny_profile = capsule_profile(SMALL, 2.0 * SMALL);
    capture("tiny-capsule", &tiny, &tiny_profile);
    assert_eq!(tiny.indices(), ordinary.indices());
    for (small, base) in tiny.vertices().iter().zip(ordinary.vertices()) {
        assert_eq!(
            f32_words(small.position.to_array()),
            f32_words((base.position * SMALL).to_array())
        );
        assert_eq!(f32_words(small.uv), f32_words(base.uv));
    }
    let matches = tiny
        .vertices()
        .iter()
        .zip(ordinary.vertices())
        .filter(|(small, base)| {
            let small = small.normal.to_array().map(f64::from);
            let base = base.normal.to_array().map(f64::from);
            small
                .into_iter()
                .zip(base)
                .all(|(a, b)| (a - b).abs() <= TOL)
        })
        .count();
    finish_target("tiny-capsule", &tiny, &tiny_profile, matches);
}

#[test]
fn r102_control_ordinary_profiles() {
    for (case, profile) in [
        ("ordinary-cone", [(1.0, -1.0), (0.0, 1.0)]),
        ("ordinary-lip", [(1.0, 0.0), (2.0, 0.0)]),
        ("ordinary-slope", [(1.0, 0.0), (2.0, 1.0)]),
    ] {
        let m = direct_control(case, &profile, true);
        assert_direction(&m, &profile);
    }
}

#[test]
fn r102_control_ordinary_weighting() {
    let profile = [(1.0, 0.0), (2.0, 1.0), (4.0, 2.0), (5.0, 6.0)];
    let mesh = direct_control("ordinary-weighted", &profile, true);
    assert_direction(&mesh, &profile);
    assert_facing(&mesh);
}

#[test]
fn r102_control_ambiguous_chords() {
    let duplicate = [(1.0, -0.0), (1.0, -0.0)];
    let m = direct_control("duplicate-chord", &duplicate, true);
    for (k, v) in m.vertices().iter().enumerate() {
        assert!(near_normal(v.normal, 1.0, 0.0, (k % STRIDE) as u32));
    }
    let cusp = [(1.0, 0.0), (2.0, 1.0), (1.0, 0.0)];
    let m = direct_control("cusp-chord", &cusp, true);
    for (i, v) in m.vertices()[STRIDE..2 * STRIDE].iter().enumerate() {
        assert!(near_normal(v.normal, 1.0, 0.0, i as u32));
    }
}

#[test]
fn r102_control_vertical_cylinders() {
    let ordinary = [(1.0, 0.0), (1.0, 1.0)];
    let tiny = [(SMALL, 0.0), (SMALL, SMALL)];
    for (case, profile, all_old_bits) in [
        ("vertical-ordinary", ordinary, true),
        // Old short radial fallback has the correct direction. Recovery may
        // normalize its axial signed zero differently; do not constrain that
        // bit outside the ordinary healthy f32 branch.
        ("vertical-tiny", tiny, false),
    ] {
        let mesh = direct_control(case, &profile, all_old_bits);
        assert_direction(&mesh, &profile);
    }
}

#[test]
fn r102_control_invalid_inputs() {
    let positive = [(1.0, 0.0), (2.0, 1.0)];
    let negative = [(-1.0, 0.0), (2.0, 1.0)];
    let nan = [(f32::NAN, 0.0), (2.0, 1.0)];
    let infinite_y = [(1.0, f32::INFINITY), (2.0, 1.0)];
    for (case, profile, radial, expected) in [
        ("empty", &[][..], SEGMENTS, MeshError::InvalidPrimitive),
        ("one", &positive[..1], SEGMENTS, MeshError::InvalidPrimitive),
        (
            "negative-radius",
            &negative[..],
            SEGMENTS,
            MeshError::InvalidPrimitive,
        ),
        (
            "nan-radius",
            &nan[..],
            SEGMENTS,
            MeshError::InvalidPrimitive,
        ),
        (
            "infinite-y",
            &infinite_y[..],
            SEGMENTS,
            MeshError::InvalidPrimitive,
        ),
        (
            "too-few-segments",
            &positive[..],
            2,
            MeshError::InvalidPrimitive,
        ),
        (
            "budget",
            &positive[..],
            u32::MAX,
            MeshError::TooManyVertices,
        ),
    ] {
        let error = lathe(profile, radial).unwrap_err();
        assert_eq!(error, expected);
        println!("R102_LATHE_INVALID case={case} error={error:?}");
    }
}

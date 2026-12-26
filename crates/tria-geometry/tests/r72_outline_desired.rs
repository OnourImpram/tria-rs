//! R72 same-source runtime-red/green for valid faces lost before normalization.
mod r72_outline_support;
use r72_outline_support::*;
use tria_math::Vec3;

fn planar(case: &str, points: &[Vec3; 4]) -> bool {
    let source = decorated(points, &QUAD);
    // Existing positions-only constructor already admits both nonzero faces
    // with the analytic +Z normals, even when old edge extraction loses them.
    assert!(source.vertices().iter().all(|v| v.normal == Vec3::Z));
    observe(case, &source, &QUAD_WIRE, &QUAD_BORDER, 0.02)
}

fn folded(case: &str, s: f32) -> bool {
    let source = decorated(&fold(s), &FOLD);
    // The face normals are perpendicular. A fallback that supplies a
    // constant direction instead of the actual area normal loses AB here.
    observe(case, &source, &FOLD_WIRE, &FOLD_WIRE, 0.5)
}

#[test]
fn r72_desired_noncollinear_cancellation_retains_borders() {
    // Exact first determinant is 8192² - 8191*8193 = 1. Both f32
    // products round to 2^26, so the old implementation drops ABC.
    let points = [
        Vec3::ZERO,
        Vec3::new(8192., 8191., 0.),
        Vec3::new(8193., 8192., 0.),
        Vec3::new(1., 1., 0.),
    ];
    assert!(
        planar("sliver", &points),
        "R72_OUTLINE_CONTRACT group=sliver"
    );
}

#[test]
fn r72_desired_tiny_finite_areas_retain_borders_and_crease() {
    // 2^-80 is a finite normal f32 size; its cross area 2^-160 is
    // below the minimum positive f32 subnormal but exact in f64.
    let s = f32::from_bits(47 << 23);
    let borders = planar("tiny_square", &square(s));
    let crease = folded("tiny_fold", s);
    assert!(borders && crease, "R72_OUTLINE_CONTRACT group=tiny");
}

#[test]
fn r72_desired_huge_finite_areas_retain_borders_and_crease() {
    // 2^80 is a finite normal f32 size; its cross area 2^160 is
    // beyond finite f32 but exact in f64. Positions remain finite.
    let s = f32::from_bits(207 << 23);
    let borders = planar("huge_square", &square(s));
    let crease = folded("huge_fold", s);
    assert!(borders && crease, "R72_OUTLINE_CONTRACT group=huge");
}

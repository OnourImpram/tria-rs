//! Public hulls of independently represented, well-conditioned translated
//! cube/tetrahedron charts. The oracle works on small doubled integer local
//! coordinates; it does not use the product's grid/normal/QuickHull helpers.
use std::collections::{BTreeMap, BTreeSet};
use tria_geometry::{MeshData, MeshError, Topology, convex_hull};
use tria_math::Vec3;

type Point = [i64; 3];
const SHIFT: f32 = 8_388_608.0;
const HALF_SHIFT: f32 = 4_194_304.0;
const TINY: f32 = 1.0 / 1_048_576.0;
const HUGE: f32 = 1_099_511_627_776.0;
const HUGE_SHIFT: f32 = 9_223_372_036_854_775_808.0;
const CUBE: [Point; 8] = [
    [0, 0, 0],
    [0, 0, 2],
    [0, 2, 0],
    [0, 2, 2],
    [2, 0, 0],
    [2, 0, 2],
    [2, 2, 0],
    [2, 2, 2],
];
const TETRA: [Point; 4] = [[0, 0, 0], [2, 0, 0], [0, 2, 0], [0, 0, 2]];

fn represented(at: Vec3, side: f32, p: Point) -> Vec3 {
    at + Vec3::from_array(p.map(|x| x as f32 * 0.5)) * side
}

fn corners(at: Vec3, side: f32, shape: &[Point]) -> Vec<Vec3> {
    shape.iter().map(|p| represented(at, side, *p)).collect()
}

fn bits(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}

fn words(values: impl IntoIterator<Item = u32>) -> String {
    values
        .into_iter()
        .map(|n| format!("{n:08x}"))
        .collect::<Vec<_>>()
        .join("/")
}

fn point_words(points: &[Vec3]) -> String {
    if points.is_empty() {
        return "-".to_owned();
    }
    points
        .iter()
        .map(|v| words(bits(*v)))
        .collect::<Vec<_>>()
        .join(",")
}

fn word_positions(mesh: &MeshData) -> String {
    mesh.vertices()
        .iter()
        .map(|v| {
            words(
                bits(v.position)
                    .into_iter()
                    .chain(bits(v.normal))
                    .chain(v.uv.map(f32::to_bits)),
            )
        })
        .collect::<Vec<_>>()
        .join(",")
}

fn local_wide(v: Vec3, origin: Vec3, side: f32) -> [f64; 3] {
    let a = v.to_array().map(f64::from);
    let b = origin.to_array().map(f64::from);
    [0, 1, 2].map(|i| 2.0 * (a[i] - b[i]) / f64::from(side))
}

fn local_corner(v: Vec3, origin: Vec3, side: f32) -> Point {
    local_wide(v, origin, side).map(|x| {
        assert!(x == 0.0 || x == 2.0, "not an authored corner: {x}");
        x as i64
    })
}

fn sub(a: Point, b: Point) -> Point {
    [0, 1, 2].map(|i| a[i] - b[i])
}

fn cross(a: Point, b: Point) -> Point {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn dot(a: Point, b: Point) -> i64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}

fn raw_mesh(mesh: &MeshData) -> String {
    let b = mesh.bounds().unwrap();
    format!(
        "{};{};{};{}",
        words(bits(b.min())),
        words(bits(b.max())),
        words(mesh.indices().iter().copied()),
        word_positions(mesh)
    )
}

fn inspect(
    mesh: &MeshData,
    points: &[Vec3],
    origin: Vec3,
    side: f32,
    shape: &[Point],
) -> (i64, usize) {
    // Cube (8 corners) and tetrahedron (4 corners); no new generated points,
    // flat duplicated triangles, no inferred optional vertex attributes.
    let count = 2 * shape.len() - 4;
    assert_eq!(mesh.validate(), Ok(()));
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert_eq!(mesh.triangle_count(), count);
    assert_eq!(mesh.vertices().len(), count * 3);
    assert_eq!(
        mesh.indices(),
        (0..(count * 3) as u32).collect::<Vec<_>>().as_slice()
    );
    assert!(mesh.tangents().is_none() && mesh.colors().is_none());
    assert!(mesh.uv1().is_none() && mesh.source_uv0().is_none());
    assert!(mesh.joints().is_none() && mesh.weights().is_none());
    assert!(mesh.morph_targets().is_empty() && mesh.active_skin_joints().is_empty());
    assert!(mesh.has_constant_vertex_alpha() && !mesh.is_fully_weighted());

    let bound = mesh.bounds().unwrap();
    assert_eq!(bits(bound.min()), bits(origin));
    assert_eq!(bits(bound.max()), bits(origin + Vec3::splat(side)));
    let mut corner_set = BTreeSet::new();
    let source_bits: BTreeSet<_> = points.iter().map(|v| bits(*v)).collect();
    let mut edge_counts = BTreeMap::<(Point, Point), [u32; 2]>::new();
    let mut volume6 = 0_i64;
    for tri in mesh.indices().as_chunks::<3>().0 {
        let v = tri.map(|i| mesh.vertices()[i as usize]);
        let pos = v.map(|vi| {
            assert!(source_bits.contains(&bits(vi.position)));
            let p = local_corner(vi.position, origin, side);
            corner_set.insert(p);
            assert_eq!(vi.uv.map(f32::to_bits), [0, 0]);
            p
        });
        let [a, b, c] = pos;
        let n = cross(sub(b, a), sub(c, a));
        assert!(dot(n, n) > 0);
        for p in shape {
            // Exact integer outward support for every authored corner.
            assert!(dot(n, sub(*p, a)) <= 0);
        }
        // Included duplicate/interior source points may be off the quarter
        // grid on a healthy ordinary path. These charts' small analytic
        // face equations still give a nonpositive signed support in f64.
        for p in points {
            let q = local_wide(*p, origin, side);
            let support: f64 = n
                .into_iter()
                .enumerate()
                .map(|(i, x)| x as f64 * (q[i] - a[i] as f64))
                .sum();
            assert!(support <= 0.0, "point in front of a face");
        }
        let length = (dot(n, n) as f64).sqrt();
        for vi in v {
            let got = vi.normal.to_array().map(f64::from);
            assert!(got.iter().all(|x| x.is_finite()));
            let len2: f64 = got.iter().map(|x| x * x).sum();
            assert!((len2 - 1.0).abs() <= 2.0e-7);
            for (value, expected) in got.into_iter().zip(n) {
                assert!((value - expected as f64 / length).abs() <= 1.0e-7);
            }
        }
        // Closed oriented coordinate edges and exact volume in doubled
        // local coordinates: eight times the unscaled signed volume*6.
        volume6 += dot(a, cross(b, c));
        for i in 0..3 {
            let (from, to) = (pos[i], pos[(i + 1) % 3]);
            assert_ne!(from, to);
            let orientation = usize::from(from > to);
            edge_counts.entry((from.min(to), from.max(to))).or_default()[orientation] += 1;
        }
    }
    assert_eq!(corner_set, shape.iter().copied().collect());
    assert_eq!(edge_counts.len(), count * 3 / 2);
    assert!(edge_counts.values().all(|c| *c == [1, 1]));
    assert_eq!(volume6, if shape.len() == CUBE.len() { 48 } else { 8 });
    (volume6, edge_counts.len())
}

fn solid(case: &str, origin: Vec3, side: f32, shape: &[Point], points: &[Vec3]) {
    let original = point_words(points);
    match convex_hull(points) {
        Ok(mesh) => {
            let (volume6, edges) = inspect(&mesh, points, origin, side, shape);
            let payload = raw_mesh(&mesh);
            assert_eq!(raw_mesh(&convex_hull(points).unwrap()), payload);
            assert_eq!(point_words(points), original);
            println!(
                "R85_CONVEX_GRID case={case} expect=solid result=Ok input={original} triangles={} edges={edges} volume6x8={volume6} payload={payload} state=true deterministic=true ok=true",
                mesh.triangle_count()
            );
        }
        Err(error) => {
            assert_eq!(point_words(points), original);
            println!(
                "R85_CONVEX_GRID case={case} expect=solid result={error:?} input={original} triangles=0 edges=0 volume6x8=0 payload=- state=true deterministic=false ok=false"
            );
            assert_eq!(error, MeshError::InvalidPrimitive);
            panic!("R85_CONVEX_GRID_EXPECTED_OLD_REJECTION {case}");
        }
    }
}

fn cube(case: &str, at: Vec3, side: f32) {
    solid(case, at, side, &CUBE, &corners(at, side, &CUBE));
}

fn tetra(case: &str, at: Vec3) {
    solid(case, at, 1.0, &TETRA, &corners(at, 1.0, &TETRA));
}

fn deny(case: &str, points: &[Vec3], expected: MeshError) {
    let original = point_words(points);
    let result = convex_hull(points);
    // Report the concrete result before assertions. Old and corrected
    // denials must both be typed, with unchanged input bits.
    let status = match &result {
        Ok(_) => "Ok".to_owned(),
        Err(e) => format!("{e:?}"),
    };
    let state = point_words(points) == original;
    let ok = result.as_ref().err() == Some(&expected) && state;
    println!(
        "R85_CONVEX_DENY case={case} expected={expected:?} result={status} input={original} state={state} ok={ok}"
    );
    assert_eq!(result.err(), Some(expected));
    assert!(state);
}

#[test]
fn r85_desired_cube_shift_x_2p22() {
    cube("cube-shift-x22", Vec3::new(HALF_SHIFT, 0.0, 0.0), 1.0);
}
#[test]
fn r85_desired_cube_shift_x_2p23() {
    cube("cube-shift-x23", Vec3::new(SHIFT, 0.0, 0.0), 1.0);
}
#[test]
fn r85_desired_cube_shift_negative_x_2p23() {
    cube("cube-shift-negative-x23", Vec3::new(-SHIFT, 0.0, 0.0), 1.0);
}
#[test]
fn r85_desired_cube_shift_all_2p22() {
    cube("cube-shift-all22", Vec3::splat(HALF_SHIFT), 1.0);
}
#[test]
fn r85_desired_tiny_cube_shift_exact() {
    cube("tiny-shift", Vec3::new(8.0, 0.0, 0.0), TINY);
}
#[test]
fn r85_desired_huge_cube_shift_exact() {
    cube("huge-shift", Vec3::new(HUGE_SHIFT, 0.0, 0.0), HUGE);
}
#[test]
fn r85_desired_tetra_shift_x_2p23() {
    tetra("tetra-shift-x23", Vec3::new(SHIFT, 0.0, 0.0));
}
#[test]
fn r85_desired_exact_shift_with_duplicates_and_interior() {
    // At 2^22 the represented spacing is 1/2, so the true interior
    // center still exists. Reverse the authored corner order and include
    // duplicated original corners. Do not prescribe a triangulation diagonal.
    let origin = Vec3::new(HALF_SHIFT, 0.0, 0.0);
    let mut points = corners(origin, 1.0, &CUBE);
    points.reverse();
    points.push(represented(origin, 1.0, [1, 1, 1]));
    points.extend([points[0], points[3]]);
    solid("shift-duplicate-interior", origin, 1.0, &CUBE, &points);
}

#[test]
fn r85_prior_ordinary_and_far_admitted_solids() {
    cube("cube-origin", Vec3::ZERO, 1.0);
    tetra("tetra-origin", Vec3::ZERO);
    cube("cube-ordinary-shift", Vec3::new(1024.0, -512.0, 128.0), 1.0);
    cube("tiny-origin", Vec3::ZERO, TINY);
    cube("huge-origin", Vec3::ZERO, HUGE);
    let mut points = corners(Vec3::ZERO, 1.0, &CUBE);
    points.reverse();
    points.push(Vec3::splat(0.5));
    points.extend([points[0], points[3]]);
    solid(
        "ordinary-duplicate-interior",
        Vec3::ZERO,
        1.0,
        &CUBE,
        &points,
    );
}

#[test]
fn r85_prior_nonexact_grid_still_admitted_on_ordinary_path() {
    // This small nonzero detail does not fit the 40-bit grid; it must not
    // globally impose a new rejection on a previously successful path.
    let mut points = corners(Vec3::ZERO, 1.0, &CUBE);
    points.push(Vec3::new(0.5, 2.0_f32.powi(-50), 0.5));
    solid(
        "ordinary-nonexact-interior",
        Vec3::ZERO,
        1.0,
        &CUBE,
        &points,
    );
}

#[test]
fn r85_prior_lossy_grid_and_subtraction_stay_rejected() {
    let origin = Vec3::new(SHIFT, 0.0, 0.0);
    let mut points = corners(origin, 1.0, &CUBE);
    // Relative 2^-50 survives f64 subtraction yet rounds to step 0 at
    // 2^40 scale. All other points form a well-conditioned translated cube.
    points.push(Vec3::new(SHIFT, 2.0_f32.powi(-50), 0.5));
    deny("nonexact-grid-step", &points, MeshError::InvalidPrimitive);
    let at = Vec3::new(SHIFT, -1.0, 0.0);
    let mut points = corners(at, 1.0, &CUBE);
    let y = -2.0_f32.powi(-60);
    // Relative 1-2^-60 is not exact in f64: rounded difference and
    // integer step round-trip alone could falsely certify this point.
    assert_eq!(f64::from(y) - f64::from(at.y), 1.0);
    assert_ne!(y.to_bits(), 0.0_f32.to_bits());
    points.push(Vec3::new(SHIFT, y, 0.5));
    deny(
        "lost-subtraction-low-part",
        &points,
        MeshError::InvalidPrimitive,
    );
}

#[test]
fn r85_prior_relative_degeneracy_and_invalid_geometry() {
    let at = Vec3::new(SHIFT, 0.0, 0.0);
    let thin: Vec<Vec3> = CUBE
        .iter()
        .map(|p| {
            Vec3::new(
                at.x + p[0] as f32 * 0.5,
                p[1] as f32 * 0.5,
                p[2] as f32 * 0.5 * 2.0_f32.powi(-24),
            )
        })
        .collect();
    // Exactly represented in the uniform relative grid, but its actual
    // relative altitude is below the existing tolerance.
    deny(
        "relative-thin-exact-grid",
        &thin,
        MeshError::InvalidPrimitive,
    );
    let flat: Vec<Vec3> = CUBE
        .iter()
        .map(|p| Vec3::new(at.x + p[0] as f32 * 0.5, p[1] as f32 * 0.5, 0.0))
        .collect();
    deny("translated-coplanar", &flat, MeshError::InvalidPrimitive);
    let line = [at, at + Vec3::X, at + Vec3::X * 2.0, at + Vec3::X * 3.0];
    deny("translated-collinear", &line, MeshError::InvalidPrimitive);
    deny("duplicates-only", &[at; 8], MeshError::InvalidPrimitive);
    deny("empty", &[], MeshError::InvalidPrimitive);
    deny(
        "fewer-than-four",
        &[at, at + Vec3::X, at + Vec3::Y],
        MeshError::InvalidPrimitive,
    );
    // Largest and smallest finite stored components cannot fit the same
    // uniform grid as an exact nondegenerate shape.
    let e = f32::MAX;
    let tiny = f32::from_bits(1);
    let hostile = [
        Vec3::ZERO,
        Vec3::new(e, 0.0, 0.0),
        Vec3::new(0.0, tiny, 0.0),
        Vec3::new(0.0, 0.0, tiny),
    ];
    deny(
        "extreme-mixed-grid-degenerate",
        &hostile,
        MeshError::InvalidPrimitive,
    );
    let mut invalid = corners(Vec3::ZERO, 1.0, &CUBE);
    invalid.push(Vec3::new(f32::INFINITY, 0.0, 0.0));
    deny("nonfinite-infinity", &invalid, MeshError::NonFiniteVertex);
    invalid.pop();
    invalid.push(Vec3::new(0.0, f32::from_bits(0x7fc0_0001), 0.0));
    deny("nonfinite-nan", &invalid, MeshError::NonFiniteVertex);
}

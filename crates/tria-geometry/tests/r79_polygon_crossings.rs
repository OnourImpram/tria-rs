//! Public polygon boundary validation; no change to the private PLY cut policy.
//! Every intended denial has an independent strict interior segment crossing.
use std::collections::BTreeMap;
use tria_geometry::{
    MeshData, MeshError, MeshFileError, PlyImportLimits, Topology, extrude_shape, parse_ply,
    parse_ply_with_limits, shape, triangulate,
};
use tria_math::Vec3;

type Point = [f32; 2];
const CROSS: [Point; 6] = [[1., 2.], [4., 1.], [0., 6.], [2., 0.], [5., 4.], [2., 2.]];
const SQUARE: [Point; 4] = [[0., 0.], [6., 0.], [6., 4.], [0., 4.]];
const LARGE_SQUARE: [Point; 4] = [[0., 0.], [8., 0.], [8., 8.], [0., 8.]];
const L: [Point; 6] = [[0., 0.], [4., 0.], [4., 1.], [1., 1.], [1., 3.], [0., 3.]];
const COLLINEAR: [Point; 5] = [[0., 0.], [3., 0.], [6., 0.], [6., 4.], [0., 4.]];
const HOLE: [Point; 4] = [[1., 1.], [1., 2.], [3., 2.], [3., 1.]];
const HOLE_A: [Point; 4] = [[1., 1.], [1., 3.], [3., 3.], [3., 1.]];
const HOLE_B: [Point; 4] = [[5., 5.], [5., 7.], [7., 7.], [7., 5.]];
const OLD_CROSS: [u32; 12] = [5, 0, 1, 3, 4, 5, 5, 1, 2, 2, 3, 5];
const PLY: &[u8] = b"ply\nformat ascii 1.0\nelement vertex 6\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nelement face 1\nproperty list uchar uint vertex_indices\nend_header\n1 2 0 0 0 1\n4 1 0 0 0 1\n0 6 0 0 0 1\n2 0 0 0 0 1\n5 4 0 0 0 1\n2 2 0 0 0 1\n6 0 1 2 3 4 5\n";

fn twice_triangle(a: Point, b: Point, c: Point) -> f64 {
    let [ax, ay] = a.map(f64::from);
    let [bx, by] = b.map(f64::from);
    let [cx, cy] = c.map(f64::from);
    (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
}

fn twice_ring(ring: &[Point]) -> f64 {
    // Independent shoelace formula, not the ear algorithm.
    ring.iter()
        .zip(ring.iter().cycle().skip(1))
        .map(|(a, b)| f64::from(a[0]) * f64::from(b[1]) - f64::from(a[1]) * f64::from(b[0]))
        .sum()
}

fn proper(a: Point, b: Point, c: Point, d: Point) -> bool {
    // All fixture coordinates are exact small integers or dyadics.
    twice_triangle(a, b, c) * twice_triangle(a, b, d) < 0.0
        && twice_triangle(c, d, a) * twice_triangle(c, d, b) < 0.0
}

fn crossings(ring: &[Point]) -> Vec<(usize, usize)> {
    let n = ring.len();
    let mut pairs = Vec::new();
    for i in 0..n {
        for j in i + 1..n {
            if j != i + 1
                && !(i == 0 && j == n - 1)
                && proper(ring[i], ring[(i + 1) % n], ring[j], ring[(j + 1) % n])
            {
                pairs.push((i, j));
            }
        }
    }
    pairs
}

fn words(values: impl IntoIterator<Item = f32>) -> String {
    values
        .into_iter()
        .map(|v| format!("{:08x}", v.to_bits()))
        .collect::<Vec<_>>()
        .join(",")
}
fn indices_text(indices: &[u32]) -> String {
    indices
        .iter()
        .map(u32::to_string)
        .collect::<Vec<_>>()
        .join(",")
}
fn points_text(points: &[Point]) -> String {
    words(points.iter().flatten().copied())
}

fn log_input(case: &str, api: &str, outer: &[Point], holes: &[&[Point]]) {
    let hs = holes
        .iter()
        .map(|h| points_text(h))
        .collect::<Vec<_>>()
        .join(";");
    println!(
        "R79_POLYGON_INPUT case={case} api={api} outer={} holes={}",
        points_text(outer),
        if hs.is_empty() { "-" } else { &hs }
    );
}

fn log_cross(case: &str, ring: &[Point]) {
    let hits = crossings(ring);
    assert_eq!(hits.len(), 5);
    let hits = hits
        .iter()
        .map(|(i, j)| format!("{i}:{j}"))
        .collect::<Vec<_>>()
        .join(",");
    println!(
        "R79_POLYGON_CROSS case={case} pairs={hits} signed_area2_bits={:016x}",
        twice_ring(ring).to_bits()
    );
}

fn area_of_indices(points: &[Point], indices: &[u32]) -> f64 {
    assert_eq!(indices.len() % 3, 0);
    indices
        .as_chunks::<3>()
        .0
        .iter()
        .map(|tri| {
            let [a, b, c] = tri.map(|i| points[i as usize]);
            let area = twice_triangle(a, b, c);
            assert!(area > 0.0);
            area
        })
        .sum()
}

fn log_tri(case: &str, points: &[Point], indices: &[u32]) {
    let area = area_of_indices(points, indices);
    println!(
        "R79_POLYGON_TRI case={case} indices={} area2_bits={:016x}",
        indices_text(indices),
        area.to_bits()
    );
}

fn closed_boundary(points: &[Point], indices: &[u32], outer: &[Point], holes: &[&[Point]]) {
    // A valid triangulation must have each authored boundary edge once in
    // its normalized direction, and each interior edge twice oppositely.
    let mut expected = BTreeMap::new();
    let mut start = 0;
    for (i, ring) in std::iter::once(outer)
        .chain(holes.iter().copied())
        .enumerate()
    {
        let positive = (twice_ring(ring) > 0.) == (i == 0);
        for j in 0..ring.len() {
            let a = (start + j) as u32;
            let b = (start + (j + 1) % ring.len()) as u32;
            let direction = if (a < b) == positive { 1 } else { -1 };
            assert!(expected.insert((a.min(b), a.max(b)), direction).is_none());
        }
        start += ring.len();
    }
    assert_eq!(points.len(), start);
    let mut edges = BTreeMap::<(u32, u32), (u32, i32)>::new();
    for tri in indices.as_chunks::<3>().0 {
        for k in 0..3 {
            let a = tri[k];
            let b = tri[(k + 1) % 3];
            let entry = edges.entry((a.min(b), a.max(b))).or_default();
            entry.0 += 1;
            entry.1 += if a < b { 1 } else { -1 };
        }
    }
    for (edge, (count, direction)) in edges {
        if let Some(want) = expected.remove(&edge) {
            assert_eq!((count, direction), (1, want));
        } else {
            assert_eq!((count, direction), (2, 0));
        }
    }
    assert!(expected.is_empty());
}

fn valid(case: &str, outer: &[Point], holes: &[&[Point]], expected_area2: f64) -> Vec<u32> {
    let points: Vec<_> = std::iter::once(outer)
        .chain(holes.iter().copied())
        .flatten()
        .copied()
        .collect();
    log_input(case, "triangulate", outer, holes);
    let indices = triangulate(outer, holes).unwrap();
    assert_eq!(indices.len() / 3, points.len() + 2 * holes.len() - 2);
    assert_eq!(area_of_indices(&points, &indices), expected_area2);
    closed_boundary(&points, &indices, outer, holes);
    log_tri(case, &points, &indices);
    indices
}

fn log_mesh(case: &str, mesh: &MeshData) {
    mesh.validate().unwrap();
    assert_eq!(mesh.topology(), Topology::TriangleList);
    assert!(
        mesh.tangents().is_none()
            && mesh.uv1().is_none()
            && mesh.source_uv0().is_none()
            && mesh.colors().is_none()
            && mesh.joints().is_none()
            && mesh.weights().is_none()
            && mesh.morph_targets().is_empty()
    );
    let b = mesh.bounds().unwrap();
    println!(
        "R79_POLYGON_MESH case={case} vertices={} positions={} normals={} uv={} indices={} bounds={}",
        mesh.vertices().len(),
        words(mesh.vertices().iter().flat_map(|v| v.position.to_array())),
        words(mesh.vertices().iter().flat_map(|v| v.normal.to_array())),
        words(mesh.vertices().iter().flat_map(|v| v.uv)),
        indices_text(mesh.indices()),
        words(b.min().to_array().into_iter().chain(b.max().to_array()))
    );
}

fn validate_shape(mesh: &MeshData, points: &[Point], indices: &[u32]) {
    assert_eq!(mesh.vertices().len(), points.len());
    assert_eq!(mesh.indices(), indices);
    for (vertex, &p) in mesh.vertices().iter().zip(points) {
        assert_eq!(vertex.position, Vec3::new(p[0], p[1], 0.0));
        assert_eq!(vertex.normal, Vec3::Z);
        assert_eq!(vertex.uv, p);
    }
}

fn volume6_and_closed(mesh: &MeshData) -> f64 {
    let pos = |i: u32| {
        mesh.vertices()[i as usize]
            .position
            .to_array()
            .map(f64::from)
    };
    let key = |i: u32| {
        mesh.vertices()[i as usize]
            .position
            .to_array()
            .map(|x| if x == 0.0 { 0 } else { x.to_bits() })
    };
    let mut edges = BTreeMap::<([u32; 3], [u32; 3]), (u32, i32)>::new();
    let mut volume6 = 0.0;
    for tri in mesh.indices().as_chunks::<3>().0 {
        let [a, b, c] = tri.map(pos);
        let cross = [
            b[1] * c[2] - b[2] * c[1],
            b[2] * c[0] - b[0] * c[2],
            b[0] * c[1] - b[1] * c[0],
        ];
        volume6 += a[0] * cross[0] + a[1] * cross[1] + a[2] * cross[2];
        for k in 0..3 {
            let a = key(tri[k]);
            let b = key(tri[(k + 1) % 3]);
            assert_ne!(a, b);
            let entry = edges.entry((a.min(b), a.max(b))).or_default();
            entry.0 += 1;
            entry.1 += if a < b { 1 } else { -1 };
        }
    }
    assert!(edges.values().all(|&entry| entry == (2, 0)));
    volume6
}

#[test]
fn r79_prior_valid_polygons_and_extrusions() {
    valid("square", &SQUARE, &[], 48.);
    valid("concave-l", &L, &[], 12.);
    valid("collinear-adjacent", &COLLINEAR, &[], 48.);
    let ids = valid("one-hole", &SQUARE, &[&HOLE], 44.);
    valid("two-holes", &LARGE_SQUARE, &[&HOLE_A, &HOLE_B], 112.);
    let mut outer = SQUARE;
    outer.reverse();
    let mut hole = HOLE;
    hole.reverse();
    valid("reverse-one-hole", &outer, &[&hole], 44.);
    let flat = shape(&SQUARE, &[&HOLE]).unwrap();
    validate_shape(&flat, &[SQUARE, HOLE].concat(), &ids);
    log_mesh("valid-shape-hole", &flat);
    let solid = extrude_shape(&SQUARE, &[&HOLE], 2.0).unwrap();
    assert_eq!(solid.vertices().len(), 48);
    assert_eq!(solid.triangle_count(), 32);
    assert_eq!(volume6_and_closed(&solid), 264.0);
    log_mesh("valid-extrude-hole", &solid);
    println!(
        "R79_POLYGON_VOLUME case=valid-extrude-hole volume6_bits={:016x} closed=true",
        264.0_f64.to_bits()
    );
}

#[test]
fn r79_prior_large_valid_and_typed_denials() {
    let points: Vec<_> = (-512_i32..512)
        .map(|x| [x as f32, (x * x) as f32])
        .collect();
    // Independent double-area for the parabola/chord below, using exact
    // integer sum of i*(i-1) over the span of 1023 units.
    let expected = 1023.0 * 1022.0 * 1024.0 / 3.0;
    valid("large-parabola", &points, &[], expected);
    let bow = [[0., 0.], [2., 2.], [2., 0.], [0., 2.]];
    let away = [[9., 9.], [10., 9.], [10., 10.]];
    let boundary_cross = [[5., 1.], [7., 2.], [5., 3.]];
    assert!(proper(
        SQUARE[1],
        SQUARE[2],
        boundary_cross[0],
        boundary_cross[1]
    ));
    let short = [[0., 0.], [1., 0.]];
    let line = [[0., 0.], [1., 0.], [2., 0.]];
    let invalid = [[0., 0.], [1., 0.], [f32::NAN, 1.]];
    for (case, result) in [
        ("bow", triangulate(&bow, &[])),
        ("outside-hole", triangulate(&SQUARE, &[&away])),
        (
            "crossing-boundary-hole",
            triangulate(&SQUARE, &[&boundary_cross]),
        ),
        ("short", triangulate(&short, &[])),
        ("line", triangulate(&line, &[])),
        ("nonfinite", triangulate(&invalid, &[])),
    ] {
        assert_eq!(result, Err(MeshError::InvalidPrimitive));
        println!("R79_POLYGON_DENIAL case={case} error=InvalidPrimitive");
    }
    let oversized = vec![[0., 0.]; 16_385];
    assert_eq!(
        triangulate(&oversized, &[]),
        Err(MeshError::TooManyVertices)
    );
    println!("R79_POLYGON_DENIAL case=vertex-cap error=TooManyVertices");
}

#[test]
fn r79_prior_private_ply_cut_policy() {
    // The historical PLY parser owns a separate forgiving polygon cut and
    // work budget. Public shape rejection must not silently alter that route.
    let legacy = parse_ply(PLY).unwrap();
    let bounded = parse_ply_with_limits(PLY, PlyImportLimits::default()).unwrap();
    assert_eq!(legacy, bounded);
    assert_eq!(legacy.indices(), OLD_CROSS);
    assert_eq!(legacy.vertices().len(), CROSS.len());
    for (v, p) in legacy.vertices().iter().zip(CROSS) {
        assert_eq!(v.position, Vec3::new(p[0], p[1], 0.0));
        assert_eq!(v.normal, Vec3::Z);
        assert_eq!(v.uv, [0.0; 2]);
    }
    log_mesh("private-ply-legacy", &legacy);
    log_mesh("private-ply-bounded", &bounded);
    let error = parse_ply_with_limits(
        PLY,
        PlyImportLimits {
            max_polygon_corners: 5,
            ..PlyImportLimits::default()
        },
    )
    .unwrap_err();
    assert!(
        matches!(&error,MeshFileError::Format(text) if text=="PLY polygon corner limit exceeded")
    );
    println!(
        "R79_POLYGON_DENIAL case=private-ply-corner-cap error=PLY_polygon_corner_limit_exceeded"
    );
}

fn reject(case: &str, points: &[Point]) {
    log_input(case, "triangulate", points, &[]);
    log_cross(case, points);
    let result = triangulate(points, &[]);
    match &result {
        Ok(indices) => log_tri(case, points, indices),
        Err(error) => println!("R79_POLYGON_DENIAL case={case} error={error:?}"),
    }
    assert!(
        matches!(result, Err(MeshError::InvalidPrimitive)),
        "R79 proper boundary crossing must be rejected: {case}"
    );
}
#[test]
fn r79_desired_cross_base() {
    reject("cross-base", &CROSS);
}
#[test]
fn r79_desired_cross_reversed() {
    let mut p = CROSS;
    p.reverse();
    reject("cross-reversed", &p);
}
#[test]
fn r79_desired_cross_mirrored() {
    reject("cross-mirrored", &CROSS.map(|[x, y]| [-x, y]));
}
#[test]
fn r79_desired_cross_scaled() {
    reject(
        "cross-scaled",
        &CROSS.map(|[x, y]| [x * 0.0625, y * 0.0625]),
    );
}
#[test]
fn r79_desired_cross_translated() {
    reject(
        "cross-translated",
        &CROSS.map(|[x, y]| [x + 1_048_576.0, y - 1_048_576.0]),
    );
}
#[test]
fn r79_desired_cross_shape() {
    let case = "cross-shape";
    log_input(case, "shape", &CROSS, &[]);
    log_cross(case, &CROSS);
    let result = shape(&CROSS, &[]);
    match &result {
        Ok(mesh) => log_mesh(case, mesh),
        Err(error) => println!("R79_POLYGON_DENIAL case={case} error={error:?}"),
    }
    assert!(
        matches!(result, Err(MeshError::InvalidPrimitive)),
        "R79 proper boundary crossing must be rejected: {case}"
    );
}
#[test]
fn r79_desired_cross_extrude() {
    let case = "cross-extrude";
    log_input(case, "extrude_shape", &CROSS, &[]);
    log_cross(case, &CROSS);
    let result = extrude_shape(&CROSS, &[], 2.0);
    match &result {
        Ok(mesh) => log_mesh(case, mesh),
        Err(error) => println!("R79_POLYGON_DENIAL case={case} error={error:?}"),
    }
    assert!(
        matches!(result, Err(MeshError::InvalidPrimitive)),
        "R79 proper boundary crossing must be rejected: {case}"
    );
}

//! R86 exact represented zero-distance certificate cases.
//! Genuine points on closed surfaces must not be confused with nearby outside
//! points whose distant origin hides a residual in the widened calculation.
use tria_geometry::{MeshBvh, MeshClosestPoint, MeshData, MeshWorldClosestPoint, Vertex};
use tria_math::{Mat4, Vec3};

const H: f32 = f32::from_bits(0x5b80_0000); // 2^56, exact binary32
const EXTREME_H: f32 = f32::from_bits(0x7180_0000); // 2^100
const SMALL: f32 = f32::from_bits(0x2b80_0000); // 2^-40

type Position = [f32; 3];

fn vertices(positions: &[Position]) -> Vec<Vertex> {
    positions
        .iter()
        .map(|&[x, y, z]| Vertex {
            position: Vec3::new(x, y, z),
            normal: Vec3::Z,
            uv: [0.25, 0.75],
        })
        .collect()
}

fn mesh(positions: &[Position], indices: &[u32]) -> MeshData {
    MeshData::from_vertices(vertices(positions), indices.to_vec()).unwrap()
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Wire {
    triangle: usize,
    position: [u32; 3],
    distance: u32,
    barycentric: [u32; 3],
}

fn wire(triangle: usize, position: Vec3, distance: f32, barycentric: [f32; 3]) -> Wire {
    Wire {
        triangle,
        position: position.to_array().map(f32::to_bits),
        distance: distance.to_bits(),
        barycentric: barycentric.map(f32::to_bits),
    }
}

fn local(hit: MeshClosestPoint) -> Wire {
    wire(hit.triangle, hit.position, hit.distance, hit.barycentric)
}

fn world(hit: MeshWorldClosestPoint) -> Wire {
    wire(hit.triangle, hit.position, hit.distance, hit.barycentric)
}

fn hex3([x, y, z]: [u32; 3]) -> String {
    format!("{x:08x},{y:08x},{z:08x}")
}

#[derive(Debug)]
struct Observation {
    case: &'static str,
    route: &'static str,
    cutoff: u32,
    observed: Option<Wire>,
    expected: Option<Wire>,
}

fn record(
    rows: &mut Vec<Observation>,
    case: &'static str,
    route: &'static str,
    point: Vec3,
    cutoff: f32,
    observed: Option<Wire>,
    expected: Option<Wire>,
) {
    let cutoff = cutoff.to_bits();
    let query = hex3(point.to_array().map(f32::to_bits));
    let payload = observed.map_or_else(
        || "none".to_owned(),
        |hit| {
            format!(
                "tri:{};point:{};distance:{:08x};bary:{}",
                hit.triangle,
                hex3(hit.position),
                hit.distance,
                hex3(hit.barycentric)
            )
        },
    );
    println!(
        "R86_CLOSEST case={case} route={route} query={query} cutoff={cutoff:08x} observed={payload}"
    );
    rows.push(Observation {
        case,
        route,
        cutoff,
        observed,
        expected,
    });
}

fn assert_rows(rows: &[Observation]) {
    assert!(!rows.is_empty());
    // Emit every route first, then fail the desired assertion. The old runtime
    // records remain complete even when the first exact membership is omitted.
    for row in rows {
        assert_eq!(
            row.observed, row.expected,
            "R86_EXACT_MEMBERSHIP case={} route={} cutoff={:08x}",
            row.case, row.route, row.cutoff
        );
    }
}

fn capture(
    rows: &mut Vec<Observation>,
    case: &'static str,
    mesh: &MeshData,
    point: Vec3,
    cutoffs: &[f32],
    expected: Option<Wire>,
    split: bool,
) {
    let before = mesh.clone();
    let borrowed = MeshBvh::new(mesh);
    let owned = MeshBvh::from_owned(mesh.clone());
    assert_eq!(borrowed.node_count(), owned.node_count());
    if split {
        assert!(borrowed.node_count() > 1);
    }
    for &cutoff in cutoffs {
        let hits = [
            (
                "direct",
                mesh.closest_surface_point(point, cutoff).map(local),
            ),
            (
                "borrowed",
                borrowed.closest_surface_point(point, cutoff).map(local),
            ),
            (
                "owned",
                owned.closest_surface_point(point, cutoff).map(local),
            ),
            (
                "world_identity",
                mesh.closest_surface_point_world(point, cutoff, Mat4::IDENTITY)
                    .map(world),
            ),
        ];
        for (route, hit) in hits {
            record(rows, case, route, point, cutoff, hit, expected);
        }
    }
    assert_eq!(mesh, &before, "source mesh changed");
    println!(
        "R86_SOURCE case={case} triangles={} nodes={} source_exact=true",
        mesh.triangle_count(),
        borrowed.node_count()
    );
}

fn capture_world(
    rows: &mut Vec<Observation>,
    case: &'static str,
    mesh: &MeshData,
    point: Vec3,
    model: Mat4,
    cutoffs: &[f32],
    expected: Option<Wire>,
) {
    let before = mesh.clone();
    for &cutoff in cutoffs {
        let hit = mesh
            .closest_surface_point_world(point, cutoff, model)
            .map(world);
        record(rows, case, "world_transform", point, cutoff, hit, expected);
    }
    assert_eq!(mesh, &before, "world query changed source mesh");
    println!("R86_WORLD_SOURCE case={case} source_exact=true");
}

fn positive(
    rows: &mut Vec<Observation>,
    case: &'static str,
    positions: &[Position; 3],
    order: [u32; 3],
    query: Vec3,
    weights: [f32; 3],
) {
    let source = mesh(positions, &order);
    capture(
        rows,
        case,
        &source,
        query,
        &[0.0, -0.0],
        Some(wire(0, query, 0.0, weights)),
        false,
    );
}

#[test]
fn r86_desired_exact_diagonal_face() {
    let mut rows = Vec::new();
    let positions = [[-H, -H, 0.0], [H, H, 0.0], [H, H, 1.0]];
    let query = Vec3::new(1.0, 1.0, 0.25);
    // Exact weights are 1/2-1/(2H), 1/4+1/(2H), 1/4.
    // The payload retains the widened algorithm's rounded f32 weights.
    positive(
        &mut rows,
        "diagonal_face",
        &positions,
        [0, 1, 2],
        query,
        [0.5, 0.25, 0.25],
    );
    positive(
        &mut rows,
        "diagonal_face_reverse",
        &positions,
        [0, 2, 1],
        query,
        [0.5, 0.25, 0.25],
    );

    // Reflect and scale XY, scale Z, then shift Z independently. Every
    // transformed input is exactly represented, including the query.
    let mut model = Mat4::from_scale(Vec3::new(-2.0, 2.0, 4.0));
    model.elements[14] = 8.0;
    let q = Vec3::new(-2.0, 2.0, 9.0);
    let expected = Some(wire(0, q, 0.0, [0.5, 0.25, 0.25]));
    let source = mesh(&positions, &[0, 1, 2]);
    capture_world(
        &mut rows,
        "diagonal_face_world",
        &source,
        q,
        model,
        &[0.0, -0.0],
        expected,
    );
    let baked = [
        [2.0 * H, -2.0 * H, 8.0],
        [-2.0 * H, 2.0 * H, 8.0],
        [-2.0 * H, 2.0 * H, 12.0],
    ];
    positive(
        &mut rows,
        "diagonal_face_baked",
        &baked,
        [0, 1, 2],
        q,
        [0.5, 0.25, 0.25],
    );
    assert_rows(&rows);
}

#[test]
fn r86_desired_exact_diagonal_degenerate_segment() {
    let mut rows = Vec::new();
    // Original AB is the representative first closed segment. Directed BC
    // rounds t to 1 and CA clamps to 0; both select the origin rather than q.
    // Reversing this index order has a genuinely certified old segment hit,
    // retained separately below.
    let positions = [[-H, -H, 0.0], [H, H, 0.0], [0.0, 0.0, 0.0]];
    positive(
        &mut rows,
        "diagonal_segment",
        &positions,
        [0, 1, 2],
        Vec3::new(1.0, 1.0, 0.0),
        [0.5, 0.5, 0.0],
    );
    assert_rows(&rows);
}

#[test]
fn r86_desired_exact_axis_edge() {
    let mut rows = Vec::new();
    let positions = [[-H, 0.0, 0.0], [H, 0.0, 0.0], [0.0, 4.0, 0.0]];
    let point = Vec3::new(1.0, 0.0, 0.0);
    positive(
        &mut rows,
        "axis_edge",
        &positions,
        [0, 1, 2],
        point,
        [0.5, 0.5, 0.0],
    );
    positive(
        &mut rows,
        "axis_edge_reverse",
        &positions,
        [0, 2, 1],
        point,
        [0.5, 0.0, 0.5],
    );
    assert_rows(&rows);
}

#[test]
fn r86_desired_exact_horizontal_face() {
    let mut rows = Vec::new();
    let positions = [[-H, -H, 0.0], [H, -H, 0.0], [0.0, H, 0.0]];
    let point = Vec3::new(1.0, 0.0, 0.0);
    positive(
        &mut rows,
        "horizontal_face",
        &positions,
        [0, 1, 2],
        point,
        [0.25, 0.25, 0.5],
    );
    positive(
        &mut rows,
        "horizontal_face_reverse",
        &positions,
        [0, 2, 1],
        point,
        [0.25, 0.5, 0.25],
    );
    assert_rows(&rows);
}

fn tilted(h: f32) -> [Position; 3] {
    [[-h, -h, -h], [h, -h, h], [0.0, h, 0.0]]
}

#[test]
fn r86_desired_exact_tilted_face_and_bvh_tie() {
    let mut rows = Vec::new();
    let point = Vec3::new(1.0, 0.0, 1.0);
    let positions = tilted(H);
    positive(
        &mut rows,
        "tilted_face",
        &positions,
        [0, 1, 2],
        point,
        [0.25, 0.25, 0.5],
    );
    positive(
        &mut rows,
        "tilted_face_reverse",
        &positions,
        [0, 2, 1],
        point,
        [0.25, 0.5, 0.25],
    );

    // Two coincident eligible faces at original ordinals 1 and 7,
    // surrounded by disjoint decoys, force a real immutable BVH split.
    let mut all = Vec::new();
    let mut indices = Vec::new();
    for i in 0..9 {
        let corners = if i == 1 || i == 7 {
            positions
        } else {
            let x = 8.0 + i as f32;
            let z = 16.0 + i as f32;
            [[x, 0.0, z], [x + 1.0, 0.0, z], [x, 1.0, z]]
        };
        let base = all.len() as u32;
        all.extend(corners);
        indices.extend([base, base + 1, base + 2]);
    }
    let source = mesh(&all, &indices);
    capture(
        &mut rows,
        "tilted_face_split_tie",
        &source,
        point,
        &[0.0, -0.0],
        Some(wire(1, point, 0.0, [0.25, 0.25, 0.5])),
        true,
    );
    assert_rows(&rows);
}

#[test]
fn r86_desired_exact_extreme_tilted_face() {
    let mut rows = Vec::new();
    let point = Vec3::new(SMALL, 0.0, SMALL);
    let positions = tilted(EXTREME_H);
    positive(
        &mut rows,
        "extreme_face",
        &positions,
        [0, 1, 2],
        point,
        [0.25, 0.25, 0.5],
    );
    positive(
        &mut rows,
        "extreme_face_reverse",
        &positions,
        [0, 2, 1],
        point,
        [0.25, 0.5, 0.25],
    );
    assert_rows(&rows);
}

#[test]
fn r86_prior_ambiguous_outside_certificates() {
    let mut rows = Vec::new();
    let cases = [
        (
            "outside_diagonal_face",
            "outside_diagonal_face_reverse",
            [[-H, -H, 0.0], [H, H, 0.0], [H, H, 1.0]],
            Vec3::new(1.0, 0.0, 0.25),
        ),
        (
            "outside_diagonal_segment",
            "outside_diagonal_segment_reverse",
            [[-H, -H, 0.0], [H, H, 0.0], [0.0, 0.0, 0.0]],
            Vec3::new(1.0, 0.0, 0.0),
        ),
        (
            "outside_tilted_plane",
            "outside_tilted_plane_reverse",
            tilted(H),
            Vec3::new(1.0, 0.0, 2.0),
        ),
        (
            "outside_skew_edge",
            "outside_skew_edge_reverse",
            [[-H, -H, 0.0], [H, H, 0.0], [0.0, 0.0, 4.0]],
            Vec3::new(1.0, 2.0, 0.0),
        ),
        (
            // Exactly coplanar and in the triangle AABB, but y < x lies
            // outside the closed positive-winding AB half-plane. Pure
            // coplanarity without edge-side tests would give a false hit.
            "outside_coplanar",
            "outside_coplanar_reverse",
            [[-H, -H, 0.0], [H, H, 0.0], [-H, H, 0.0]],
            Vec3::new(1.0, 0.0, 0.0),
        ),
    ];
    for (forward, reverse, positions, point) in cases {
        for (case, order) in [(forward, [0, 1, 2]), (reverse, [0, 2, 1])] {
            let source = mesh(&positions, &order);
            capture(&mut rows, case, &source, point, &[0.0, -0.0], None, false);
        }
    }
    assert_rows(&rows);
}

#[test]
fn r86_prior_ordinary_zero_and_positive_cutoff() {
    let mut rows = Vec::new();
    let source = mesh(
        &[[0.0, 0.0, 0.0], [4.0, 0.0, 0.0], [0.0, 4.0, 0.0]],
        &[0, 1, 2],
    );
    let q = Vec3::new(1.0, 1.0, 0.0);
    capture(
        &mut rows,
        "ordinary_face",
        &source,
        q,
        &[0.0, -0.0],
        Some(wire(0, q, 0.0, [0.5, 0.25, 0.25])),
        false,
    );
    let edge = Vec3::X;
    capture(
        &mut rows,
        "ordinary_edge",
        &source,
        edge,
        &[0.0, -0.0],
        Some(wire(0, edge, 0.0, [0.75, 0.25, 0.0])),
        false,
    );
    capture(
        &mut rows,
        "ordinary_vertex",
        &source,
        Vec3::ZERO,
        &[0.0, -0.0],
        Some(wire(0, Vec3::ZERO, 0.0, [1.0, 0.0, 0.0])),
        false,
    );
    let above = Vec3::new(1.0, 1.0, 0.25);
    capture(
        &mut rows,
        "ordinary_positive",
        &source,
        above,
        &[0.25],
        Some(wire(0, q, 0.25, [0.5, 0.25, 0.25])),
        false,
    );
    capture(
        &mut rows,
        "ordinary_below",
        &source,
        above,
        &[0.0, f32::from_bits(0.25_f32.to_bits() - 1)],
        None,
        false,
    );

    let degenerate = mesh(
        &[[0.0, 0.0, 0.0], [2.0, 2.0, 0.0], [4.0, 4.0, 0.0]],
        &[0, 1, 2],
    );
    let seg = Vec3::new(1.0, 1.0, 0.0);
    capture(
        &mut rows,
        "ordinary_segment",
        &degenerate,
        seg,
        &[0.0, -0.0],
        Some(wire(0, seg, 0.0, [0.5, 0.5, 0.0])),
        false,
    );
    // Same represented diagonal as the desired degenerate case, but with
    // BC directed from the origin to +H. The old exact certificate already
    // works: retain its first boundary representative, including tiny weight.
    let reversed = mesh(&[[-H, -H, 0.0], [H, H, 0.0], [0.0, 0.0, 0.0]], &[0, 2, 1]);
    let small_weight = f32::from_bits(0x2380_0000); // 2^-56
    capture(
        &mut rows,
        "diagonal_segment_reverse_old_certified",
        &reversed,
        seg,
        &[0.0, -0.0],
        Some(wire(0, seg, 0.0, [0.0, 1.0, small_weight])),
        false,
    );
    assert_rows(&rows);
}

#[test]
fn r86_prior_invalid_query_topology_and_world_preflight() {
    let mut rows = Vec::new();
    let positions = [[0.0, -1.0, -1.0], [0.0, 1.0, -1.0], [0.0, 0.0, 1.0]];
    let source = mesh(&positions, &[0, 1, 2]);
    capture(
        &mut rows,
        "invalid_nan_point",
        &source,
        Vec3::new(f32::NAN, 0.0, 0.0),
        &[0.0],
        None,
        false,
    );
    capture(
        &mut rows,
        "invalid_infinite_point",
        &source,
        Vec3::new(f32::INFINITY, 0.0, 0.0),
        &[0.0],
        None,
        false,
    );
    capture(
        &mut rows,
        "invalid_cutoffs",
        &source,
        Vec3::ZERO,
        &[-1.0, f32::NAN, f32::INFINITY],
        None,
        false,
    );
    let empty = mesh(&[], &[]);
    let lines = MeshData::from_lines(vertices(&positions[..2]), vec![0, 1]).unwrap();
    let points = MeshData::from_points(vertices(&positions[..1]), vec![0]).unwrap();
    for (case, m) in [("empty", empty), ("lines", lines), ("points", points)] {
        capture(&mut rows, case, &m, Vec3::ZERO, &[0.0], None, false);
    }
    let mut projective = Mat4::IDENTITY;
    projective.elements[3] = 1.0;
    let mut nonfinite = Mat4::IDENTITY;
    nonfinite.elements[0] = f32::INFINITY;
    capture_world(
        &mut rows,
        "projective",
        &source,
        Vec3::ZERO,
        projective,
        &[0.0],
        None,
    );
    capture_world(
        &mut rows,
        "nonfinite_model",
        &source,
        Vec3::ZERO,
        nonfinite,
        &[0.0],
        None,
    );

    // An earlier known zero hit may not conceal a later unrepresentable
    // referenced world vertex; unreferenced vertices remain harmless.
    let positions = [
        positions[0],
        positions[1],
        positions[2],
        [2.0, -1.0, -1.0],
        [2.0, 1.0, -1.0],
        [2.0, 0.0, 1.0],
    ];
    let all = mesh(&positions, &[0, 1, 2, 3, 4, 5]);
    let unused = mesh(&positions, &[0, 1, 2]);
    let huge = Mat4::from_scale(Vec3::new(f32::MAX, 1.0, 1.0));
    capture_world(
        &mut rows,
        "referenced_overflow",
        &all,
        Vec3::ZERO,
        huge,
        &[0.0],
        None,
    );
    capture_world(
        &mut rows,
        "unused_overflow",
        &unused,
        Vec3::ZERO,
        huge,
        &[0.0],
        Some(wire(0, Vec3::ZERO, 0.0, [0.25, 0.25, 0.5])),
    );
    assert_rows(&rows);
}

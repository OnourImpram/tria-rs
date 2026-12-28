//! Runtime-red shared indexed area-normal cancellation and exact retained controls.
use tria_geometry::{Aabb, MeshData, MeshError, MorphTarget, Topology, Vertex};
use tria_math::Vec3;

#[derive(Clone, Copy)]
enum Axis {
    Z,
    Y,
    Tilt,
}
use Axis::{Tilt, Y, Z};
type Term = (i32, bool, Axis);

const AUTHORED: Vec3 = Vec3::new(-0., 1., -0.);
const TILT_PLUS: Vec3 = Vec3::new(0., 0.6, 0.8);

fn expected_face(axis: Axis, positive: bool) -> Vec3 {
    match (axis, positive) {
        (Z, true) => Vec3::Z,
        (Z, false) => Vec3::new(0., 0., -1.),
        (Y, true) => Vec3::Y,
        (Y, false) => Vec3::new(0., -1., 0.),
        (Tilt, true) => TILT_PLUS,
        (Tilt, false) => Vec3::new(0., -0.6, -0.8),
    }
}

/// Each triangle owns independent outer corner indices, sharing center 0.
/// The primary +Z case has non-overlapping open fan sectors, including
/// two authored corner indices at the same position (no welding).
fn fan(shift: i32, terms: &[Term]) -> (Vec<Vec3>, Vec<u32>, Vec<Vec3>) {
    let mut positions = vec![Vec3::ZERO];
    let mut indices = Vec::new();
    let mut outer = vec![Vec3::ZERO]; // center filled by the independent case oracle
    for (i, &(power, positive, axis)) in terms.iter().enumerate() {
        let s = 2_f32.powi(shift + power);
        let x = if i == 0 { s } else { -s };
        let t = if positive == (i == 0) { s } else { -s };
        let b = Vec3::new(x, 0., 0.);
        let c = match axis {
            Z => Vec3::new(0., t, 0.),
            Y => Vec3::new(0., 0., -t),
            Tilt => Vec3::new(0., 4. * t, -3. * t),
        };
        let k = positions.len() as u32;
        positions.extend([b, c]);
        indices.extend([0, k, k + 1]);
        outer.extend([expected_face(axis, positive); 2]);
    }
    // One degenerate indexed triangle (repeated corner), plus one unused
    // vertex; coincident positions retain independent authored identities.
    let k = positions.len() as u32;
    positions.extend([Vec3::ZERO; 3]);
    indices.extend([k, k + 1, k + 1]);
    outer.extend([Vec3::ZERO; 3]);
    (positions, indices, outer)
}

fn authored(positions: &[Vec3], indices: &[u32]) -> MeshData {
    let n = positions.len();
    let vertices = positions
        .iter()
        .enumerate()
        .map(|(i, &position)| Vertex {
            position,
            normal: AUTHORED,
            uv: [i as f32 / 32., -0.],
        })
        .collect();
    let mut mesh = MeshData::from_vertices(vertices, indices.to_vec()).unwrap();
    mesh.set_uv1(Some((0..n).map(|i| [2. + i as f32 / 32., -0.]).collect()))
        .unwrap();
    mesh.set_source_uv0(Some(
        (0..n).map(|i| [-0.5 + i as f32 / 32., 0.25]).collect(),
    ))
    .unwrap();
    mesh.set_colors(Some(
        (0..n)
            .map(|i| [i as f32 / 32., -0., 0.5, if i == 0 { 0.5 } else { 1. }])
            .collect(),
    ))
    .unwrap();
    mesh.set_joints(Some((0..n).map(|i| [i as u16, 99, 7, 0]).collect()))
        .unwrap();
    mesh.set_weights(Some(
        (0..n)
            .map(|i| {
                if i == 0 {
                    [0., -0., 0., 0.]
                } else {
                    [0.25, 0.75, 0., -0.]
                }
            })
            .collect(),
    ))
    .unwrap();
    mesh.set_morph_targets(vec![
        MorphTarget {
            name: Some("dyadic".into()),
            position_deltas: (0..n).map(|i| [i as f32 / 32., 0.125, 0.25]).collect(),
            ..Default::default()
        },
        MorphTarget {
            name: Some("empty".into()),
            ..Default::default()
        },
    ])
    .unwrap();
    mesh
}

fn bits(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}

fn optional_words<const N: usize>(out: &mut Vec<u32>, stream: Option<&[[f32; N]]>) {
    if let Some(stream) = stream {
        out.push(stream.len() as u32);
        for row in stream {
            out.extend(row.map(f32::to_bits));
        }
    } else {
        out.push(u32::MAX);
    }
}

fn bound_words(out: &mut Vec<u32>, bound: Option<Aabb>) {
    if let Some(bound) = bound {
        out.push(1);
        out.extend(bits(bound.min()));
        out.extend(bits(bound.max()));
    } else {
        out.push(0);
    }
}

/// Complete public mesh packet, including every vertex and optional stream,
/// index occurrence, effective cache flag, and base/morphed bounds.
fn packet(mesh: &MeshData) -> Vec<u32> {
    let topology = match mesh.topology() {
        Topology::TriangleList => 0,
        Topology::LineList => 1,
        Topology::PointList => 2,
    };
    let mut out = vec![
        topology,
        mesh.vertices().len() as u32,
        mesh.primitive_count() as u32,
        mesh.triangle_count() as u32,
        mesh.indices().len() as u32,
    ];
    out.extend(mesh.indices());
    for v in mesh.vertices() {
        out.extend(bits(v.position));
        out.extend(bits(v.normal));
        out.extend(v.uv.map(f32::to_bits));
    }
    optional_words(&mut out, mesh.tangents());
    optional_words(&mut out, mesh.uv1());
    optional_words(&mut out, mesh.source_uv0());
    optional_words(&mut out, mesh.colors());
    if let Some(joints) = mesh.joints() {
        out.push(joints.len() as u32);
        for row in joints {
            out.extend(row.map(u32::from));
        }
    } else {
        out.push(u32::MAX);
    }
    optional_words(&mut out, mesh.weights());
    out.push(mesh.active_skin_joints().len() as u32);
    out.extend(mesh.active_skin_joints().iter().copied().map(u32::from));
    out.extend([
        u32::from(mesh.has_constant_vertex_alpha()),
        u32::from(mesh.is_fully_weighted()),
        mesh.morph_targets().len() as u32,
    ]);
    for target in mesh.morph_targets() {
        if let Some(name) = &target.name {
            out.push(name.len() as u32);
            out.extend(name.bytes().map(u32::from));
        } else {
            out.push(u32::MAX);
        }
        optional_words(&mut out, Some(&target.position_deltas));
        optional_words(&mut out, Some(&target.normal_deltas));
        optional_words(&mut out, Some(&target.tangent_deltas));
    }
    bound_words(&mut out, mesh.bounds());
    bound_words(&mut out, mesh.morphed_bounds(&[0.25, -0.5]));
    out
}

fn raw(case: &str, mode: &str, words: &[u32]) {
    println!("R87_AREA_NORMAL_RAW case={case} mode={mode} words={words:?}");
}

fn normal_packet(mut words: Vec<u32>, normals: &[Vec3]) -> Vec<u32> {
    let vertex_start = 5 + words[4] as usize;
    assert_eq!(words[1] as usize, normals.len());
    for (i, &normal) in normals.iter().enumerate() {
        let offset = vertex_start + 8 * i + 3;
        words[offset..offset + 3].copy_from_slice(&bits(normal));
    }
    words
}

fn run(case: &str, shift: i32, terms: &[Term], center: Option<Vec3>) {
    let (positions, indices, mut generated_normals) = fan(shift, terms);
    let mesh = authored(&positions, &indices);
    let before = packet(&mesh);
    let snapshot = mesh.clone();
    let generated = MeshData::from_positions(positions.clone(), indices.clone()).unwrap();
    let rebuilt = mesh.recomputed_smooth_normals().unwrap();
    let after = packet(&mesh);
    let generated_words = packet(&generated);
    let rebuilt_words = packet(&rebuilt);
    raw(case, "source", &before);
    raw(case, "constructor", &generated_words);
    raw(case, "recomputed", &rebuilt_words);
    raw(case, "source_after", &after);
    println!(
        "R87_AREA_NORMAL_RESULT case={case} constructor_center={:?} recomputed_center={:?}",
        bits(generated.vertices()[0].normal),
        bits(rebuilt.vertices()[0].normal),
    );

    // Only this independently authored normal list is allowed to differ.
    // All other payload bytes are checked by the complete packets above and
    // independently recomputed by the proof oracle.
    generated_normals[0] = center.unwrap_or(Vec3::ZERO);
    let constructor_expected = MeshData::from_vertices(
        positions
            .into_iter()
            .zip(&generated_normals)
            .map(|(position, &normal)| Vertex {
                position,
                normal,
                uv: [0.; 2],
            })
            .collect(),
        indices,
    )
    .unwrap();
    let mut rebuilt_normals = generated_normals;
    rebuilt_normals[0] = center.unwrap_or(AUTHORED);
    let n = rebuilt_normals.len();
    rebuilt_normals[n - 3..].fill(AUTHORED);
    let expected_rebuilt = normal_packet(before.clone(), &rebuilt_normals);
    assert_eq!(after, before, "{case}: source words changed");
    assert_eq!(mesh, snapshot, "{case}: source changed");
    assert!(generated.validate().is_ok() && rebuilt.validate().is_ok());
    // Both observations are printed before the single desired payload check.
    assert_eq!(
        (generated_words, rebuilt_words),
        (packet(&constructor_expected), expected_rebuilt),
        "{case}: indexed incident residual",
    );
}

#[test]
fn r87_desired_lost_axis_positive() {
    run(
        "lost_axis_plus",
        0,
        &[(30, true, Z), (0, true, Z), (30, false, Z)],
        Some(Vec3::Z),
    );
}

#[test]
fn r87_desired_lost_axis_negative() {
    run(
        "lost_axis_minus",
        0,
        &[(30, false, Z), (0, false, Z), (30, true, Z)],
        Some(Vec3::new(0., 0., -1.)),
    );
}

#[test]
fn r87_desired_lost_tilt() {
    run(
        "lost_tilt",
        0,
        &[(30, true, Tilt), (0, true, Tilt), (30, false, Tilt)],
        Some(TILT_PLUS),
    );
}

#[test]
fn r87_desired_lost_tilt_tiny() {
    run(
        "lost_tilt_small",
        -100,
        &[(30, true, Tilt), (0, true, Tilt), (30, false, Tilt)],
        Some(TILT_PLUS),
    );
}

#[test]
fn r87_desired_lost_tilt_huge() {
    run(
        "lost_tilt_huge",
        60,
        &[(30, true, Tilt), (0, true, Tilt), (30, false, Tilt)],
        Some(TILT_PLUS),
    );
}

#[test]
fn r87_prior_reordered_and_nonzero_retention() {
    run(
        "already_certified_reordered",
        0,
        &[(30, true, Tilt), (30, false, Tilt), (0, true, Tilt)],
        Some(TILT_PLUS),
    );
    // A nonzero old result is deliberately not a new accuracy target.
    // True sum (0,1,1), represented old sum (0,0,1).
    run(
        "nonzero_kept",
        0,
        &[(30, true, Y), (0, true, Y), (30, false, Y), (0, true, Z)],
        Some(Vec3::Z),
    );
    run("ordinary_face", 0, &[(0, true, Tilt)], Some(TILT_PLUS));
}

#[test]
fn r87_prior_true_zero_and_uncertain_secondary_retention() {
    run(
        "true_zero_simple",
        0,
        &[(30, true, Tilt), (30, false, Tilt)],
        None,
    );
    // Exact sum zero. Naive low-word compensation can instead invent -Z.
    run(
        "true_zero_uncertain_low_sum",
        0,
        &[
            (60, true, Z),
            (30, true, Z),
            (0, true, Z),
            (30, false, Z),
            (0, false, Z),
            (60, false, Z),
        ],
        None,
    );
    // Exact nonzero, but the bounded second residual certificate is
    // unresolved. A fail-closed fallback is the intended narrow contract.
    run(
        "unresolved_nonzero",
        0,
        &[
            (60, true, Z),
            (30, true, Z),
            (0, true, Z),
            (30, false, Z),
            (60, false, Z),
        ],
        None,
    );
    run("degenerate_only", 0, &[], None);
}

fn reject(case: &str, mesh: &MeshData, expected: MeshError) {
    let before = packet(mesh);
    let snapshot = mesh.clone();
    let result = mesh.recomputed_smooth_normals();
    let after = packet(mesh);
    raw(case, "denial_source", &before);
    raw(case, "denial_source_after", &after);
    println!(
        "R87_AREA_NORMAL_DENIAL case={case} error={:?}",
        result.as_ref().err()
    );
    assert_eq!(result, Err(expected));
    assert_eq!(after, before);
    assert_eq!(mesh, &snapshot);
}

#[test]
fn r87_prior_dependent_stream_and_nontriangle_denials() {
    let (positions, indices, _) = fan(0, &[(30, true, Z), (0, true, Z), (30, false, Z)]);
    let src = authored(&positions, &indices);
    for (case, topology, indices) in [
        ("lines", Topology::LineList, vec![0, 1]),
        ("points", Topology::PointList, vec![0]),
    ] {
        let mesh =
            MeshData::from_vertices_with_topology(src.vertices().to_vec(), indices, topology)
                .unwrap();
        reject(case, &mesh, MeshError::InvalidIndexCount);
    }
    let mut tangent = src.clone();
    tangent
        .set_tangents(Some(vec![[1., 0., 0., 1.]; positions.len()]))
        .unwrap();
    reject("tangents", &tangent, MeshError::InvalidPrimitive);
    for (case, normal) in [("normal_morph", true), ("tangent_morph", false)] {
        let mut mesh = src.clone();
        let mut targets = mesh.morph_targets().to_vec();
        let deltas = vec![[0.; 3]; positions.len()];
        if normal {
            targets[0].normal_deltas = deltas;
        } else {
            targets[0].tangent_deltas = deltas;
        }
        mesh.set_morph_targets(targets).unwrap();
        reject(case, &mesh, MeshError::InvalidPrimitive);
    }
    let mut empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    empty.set_tangents(Some(Vec::new())).unwrap();
    reject("empty_tangents", &empty, MeshError::InvalidPrimitive);
}

#[test]
fn r87_prior_empty_and_constructor_denials() {
    let mut empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    empty.set_uv1(Some(Vec::new())).unwrap();
    empty.set_colors(Some(Vec::new())).unwrap();
    empty
        .set_morph_targets(vec![MorphTarget {
            name: Some("empty".into()),
            ..Default::default()
        }])
        .unwrap();
    let before = packet(&empty);
    let rebuilt = empty.recomputed_smooth_normals().unwrap();
    raw("empty", "source", &before);
    raw("empty", "recomputed", &packet(&rebuilt));
    raw("empty", "source_after", &packet(&empty));
    assert_eq!(packet(&rebuilt), before);
    assert_eq!(packet(&empty), before);
    let generated = MeshData::from_positions(Vec::new(), Vec::new()).unwrap();
    raw("empty", "constructor", &packet(&generated));
    assert!(generated.vertices().is_empty() && generated.bounds().is_none());
    for (case, vertices, indices, error) in [
        (
            "odd_count",
            vec![Vec3::ZERO],
            vec![0],
            MeshError::NonTriangularIndexCount,
        ),
        (
            "bad_index",
            vec![Vec3::ZERO],
            vec![0, 0, 1],
            MeshError::IndexOutOfBounds,
        ),
        (
            "nonfinite_unused",
            vec![
                Vec3::ZERO,
                Vec3::X,
                Vec3::Y,
                Vec3::new(f32::INFINITY, 0., 0.),
            ],
            vec![0, 1, 2],
            MeshError::NonFiniteVertex,
        ),
    ] {
        let mut input = vec![vertices.len() as u32, indices.len() as u32];
        input.extend(&indices);
        for &vertex in &vertices {
            input.extend(bits(vertex));
        }
        raw(case, "constructor_denial_input", &input);
        let result = MeshData::from_positions(vertices, indices);
        println!(
            "R87_AREA_NORMAL_DENIAL case={case} error={:?}",
            result.as_ref().err()
        );
        assert_eq!(result, Err(error));
    }
}

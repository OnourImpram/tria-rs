//! Frozen R100 exact geometric-frustum selection controls and work budgets.
//! The old proof must preserve every original ID and fail only strict
//! interior work ceilings; all uncertain/boundary controls must remain green.
use super::*;
use std::cell::Cell;
use std::io::Write;

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.0; 2],
    }
}

fn grid_vertices(nx: usize, ny: usize, shift_x: f32, z: f32) -> Vec<Vertex> {
    let mut vertices = Vec::with_capacity((nx + 1) * (ny + 1));
    for y in 0..=ny {
        for x in 0..=nx {
            vertices.push(vertex(Vec3::new(
                shift_x - 0.75 + 1.5 * x as f32 / nx as f32,
                -0.75 + 1.5 * y as f32 / ny as f32,
                z,
            )));
        }
    }
    vertices
}

fn grid_indices(nx: usize, ny: usize) -> Vec<u32> {
    let mut indices = Vec::with_capacity(nx * ny * 6);
    for y in 0..ny {
        for x in 0..nx {
            let a = (y * (nx + 1) + x) as u32;
            let b = a + 1;
            let c = a + (nx + 1) as u32;
            let d = c + 1;
            indices.extend([a, b, c, b, d, c]);
        }
    }
    indices
}

fn grid(nx: usize, ny: usize, shift_x: f32, z: f32) -> MeshData {
    MeshData::from_vertices(
        grid_vertices(nx, ny, shift_x, z),
        grid_indices(nx, ny),
    )
    .unwrap()
}

fn interleaved_clusters() -> MeshData {
    // Two exactly separated x clusters, 16,384 triangles each. Original
    // ordinals alternate inside/outside so tree traversal order is not the
    // API's sorted result. Shared indexed vertices reflect real grid meshes.
    let (nx, ny) = (128, 64);
    let mut vertices = grid_vertices(nx, ny, 0.0, 0.5);
    let offset = vertices.len() as u32;
    vertices.extend(grid_vertices(nx, ny, 3.0, 0.5));
    let one = grid_indices(nx, ny);
    let mut indices = Vec::with_capacity(2 * one.len());
    for t in one.chunks_exact(3) {
        indices.extend_from_slice(t);
        indices.extend(t.iter().map(|i| i + offset));
    }
    MeshData::from_vertices(vertices, indices).unwrap()
}

fn triangles(t: &[[Vec3; 3]]) -> MeshData {
    let vertices: Vec<Vertex> = t.iter().flatten().copied().map(vertex).collect();
    let indices = (0..vertices.len() as u32).collect();
    MeshData::from_vertices(vertices, indices).unwrap()
}

fn direct(tree: &MeshBvh<'_>, f: Frustum) -> Vec<usize> {
    (0..tree.mesh.get().triangle_count())
        .filter(|&id| {
            f.intersects_triangle(tree.mesh.get().triangle(id).map(|v| v.position))
        })
        .collect()
}

// Write the actual complete ordered output (not a predetermined reference
// image or inferred count) only in an explicitly supplied fresh proof
// directory; ordinary package tests remain pure.
fn evidence(case: &str, ids: &[usize], nodes: usize, clips: usize) {
    let raw: Vec<u8> = ids
        .iter()
        .flat_map(|&id| u32::try_from(id).unwrap().to_le_bytes())
        .collect();
    if let Some(folder) = std::env::var_os("TRIA_R100_FRUSTUM_EVIDENCE_DIR") {
        let path = std::path::PathBuf::from(folder).join(format!("{case}.ids"));
        let mut file = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)
            .unwrap();
        file.write_all(&raw).unwrap();
    }
    // Portable FNV for quick log diagnosis only; the external proof checks
    // the full little-endian bytes and their SHA-256, not a hash-only result.
    let hash = raw.iter().fold(0xcbf2_9ce4_8422_2325_u64, |h, &b| {
        (h ^ u64::from(b)).wrapping_mul(0x100_0000_01b3)
    });
    println!(
        "R100_FRUSTUM case={case} ids={} nodes={nodes} clips={clips} bytes={} fnv={hash:016x}",
        ids.len(),
        raw.len()
    );
}

fn observe(
    case: &str,
    tree: &MeshBvh<'_>,
    f: Frustum,
    expected: Vec<usize>,
    expected_nodes: Option<usize>,
    expected_clips: Option<usize>,
) {
    let nodes = Cell::new(0);
    let clips = Cell::new(0);
    let actual = tree.triangles_in_frustum_observed(
        f,
        || nodes.set(nodes.get() + 1),
        || clips.set(clips.get() + 1),
    );
    // Literal independently expected original IDs first, then direct
    // triangle query equivalence. Never hide a correctness failure behind
    // the work budget's intended old-proof red outcome.
    assert_eq!(actual, expected, "{case} independent IDs");
    assert_eq!(actual, direct(tree, f), "{case} existing narrow reference");
    assert_eq!(
        tree.triangles_in_frustum(f),
        actual,
        "{case} ordinary public entry"
    );
    assert!(actual.windows(2).all(|pair| pair[0] < pair[1]));
    evidence(case, &actual, nodes.get(), clips.get());
    if let Some(want) = expected_clips {
        assert_eq!(
            clips.get(),
            want,
            "R100_FRUSTUM_REQUIRED {case} narrow triangle calls"
        );
    }
    if let Some(want) = expected_nodes {
        assert_eq!(
            nodes.get(),
            want,
            "R100_FRUSTUM_REQUIRED {case} hierarchy classifications"
        );
    }
}

fn identity() -> Frustum {
    Frustum::from_view_projection(Mat4::IDENTITY).unwrap()
}

#[test]
fn r100_frustum_interior_borrowed_grid() {
    let mesh = grid(128, 128, 0.0, 0.5);
    assert_eq!(mesh.triangle_count(), 32768);
    let tree = MeshBvh::new(&mesh);
    assert_eq!(tree.node_count(), 16383);
    // Every vertex is dyadic, |x|,|y| <= 3/4, z = 1/2.
    observe(
        "inside_borrowed",
        &tree,
        identity(),
        (0..32768).collect(),
        Some(1),
        Some(0),
    );
}

#[test]
fn r100_frustum_interior_owned_reflected_affine_grid() {
    let tree = MeshBvh::from_owned(grid(128, 128, 0.0, 0.5));
    // Reflected/sheared affine view. |x'| <= 0.6875, |y'| <=
    // 0.6875, z' = 1/2, w' = 1. Exact dyadic bound, no cull policy.
    let matrix = Mat4::from_cols([
        -0.5, 0.0, 0.0, 0.0, 0.25, 0.75, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.125, -0.125,
        0.0, 1.0,
    ]);
    let f = Frustum::from_view_projection(matrix).unwrap();
    observe(
        "inside_owned_reflection",
        &tree,
        f,
        (0..32768).collect(),
        Some(1),
        Some(0),
    );
}

#[test]
fn r100_frustum_mixed_interleaved_clusters() {
    let mesh = interleaved_clusters();
    assert_eq!(mesh.triangle_count(), 32768);
    let tree = MeshBvh::new(&mesh);
    // Left cluster strictly inside; right cluster x >= 2.25, decisively
    // outside. The root's widest center spread is X, so median halves
    // isolate the clusters. No assumption about their leaf ID ordering.
    observe(
        "mixed_interleaved",
        &tree,
        identity(),
        (0..32768).step_by(2).collect(),
        Some(3),
        Some(0),
    );
}

#[test]
fn r100_frustum_interior_perspective_grid() {
    let mesh = grid(32, 32, 0.0, -2.0);
    let matrix = Mat4::perspective_rh_zo(1.0, 1.0, 1.0, 4.0).unwrap();
    let f = Frustum::from_view_projection(matrix).unwrap();
    // |x|,|y| <= 3/4 < 2*tan(1/2), all vertices at view z=-2
    // between the near/far planes. Strict interior of a perspective volume.
    observe(
        "inside_perspective",
        &MeshBvh::new(&mesh),
        f,
        (0..2048).collect(),
        Some(1),
        Some(0),
    );
}

#[test]
fn r100_frustum_interior_and_uncertain_siblings() {
    // A strict left leaf and an uncertain right leaf under one root. The
    // original ordinals alternate. Accepting one child must not bypass the
    // other child's closed triangle tests (including its corner false positive).
    let inside = [
        Vec3::new(-0.875, -0.125, 0.5),
        Vec3::new(-0.625, -0.125, 0.5),
        Vec3::new(-0.75, 0.125, 0.5),
    ];
    let right = [
        [Vec3::new(1.0, 1.0, 0.5); 3],
        [
            Vec3::new(0.75, 2.0, 0.5),
            Vec3::new(2.0, 0.75, 0.5),
            Vec3::new(2.0, 2.0, 0.5),
        ],
        [
            Vec3::new(0.75, 0.0, 0.5),
            Vec3::new(1.5, 0.0, 0.5),
            Vec3::new(1.0, 0.25, 0.5),
        ],
        [Vec3::new(f32::from_bits(1.0_f32.to_bits() + 1), 0.5, 0.5); 3],
    ];
    let mut t = Vec::new();
    for triangle in right {
        t.extend([inside, triangle]);
    }
    let mesh = triangles(&t);
    let tree = MeshBvh::new(&mesh);
    assert_eq!(tree.node_count(), 3);
    observe(
        "interior_uncertain_siblings",
        &tree,
        identity(),
        vec![0, 1, 2, 4, 5, 6],
        Some(3),
        Some(4),
    );
}

#[test]
fn r100_frustum_whole_outside_control() {
    let mesh = grid(128, 128, 3.0, 0.5);
    observe(
        "outside_grid",
        &MeshBvh::new(&mesh),
        identity(),
        vec![],
        Some(1),
        Some(0),
    );
}

#[test]
fn r100_frustum_tangent_and_false_positive_control() {
    let t = [
        [
            Vec3::new(-0.5, -0.5, 0.0),
            Vec3::new(0.5, -0.5, 0.0),
            Vec3::new(0.0, 0.5, 0.0),
        ],
        [
            Vec3::new(-0.5, -0.5, 1.0),
            Vec3::new(0.5, -0.5, 1.0),
            Vec3::new(0.0, 0.5, 1.0),
        ],
        // Bounds overlap, but every point has x+y >= 2.75, outside the
        // identity rectangle's x+y <= 2. No one plane rejects this triangle.
        [
            Vec3::new(0.75, 2.0, 0.5),
            Vec3::new(2.0, 0.75, 0.5),
            Vec3::new(2.0, 2.0, 0.5),
        ],
        [Vec3::new(1.0, 1.0, 0.5); 3],
    ];
    let f = identity();
    let [a, b, c] = t[2];
    assert!(f.intersects_aabb(Aabb::new(a.min(b).min(c), a.max(b).max(c)).unwrap()));
    observe(
        "tangent_and_corner",
        &MeshBvh::new(&triangles(&t)),
        f,
        vec![0, 1, 3],
        Some(1),
        Some(4),
    );
}

#[test]
fn r100_frustum_crossing_segment_duplicate_and_near_outside_control() {
    let just_outside = f32::from_bits(1.0_f32.to_bits() + 1);
    let t = [
        // No contained vertex but a segment crosses the closed volume.
        [
            Vec3::new(-2.0, 0.0, 0.5),
            Vec3::new(2.0, 0.0, 0.5),
            Vec3::new(2.0, 0.0, 0.5),
        ],
        [Vec3::new(just_outside, 0.0, 0.5); 3],
        [
            Vec3::new(-2.0, 0.0, 0.5),
            Vec3::new(2.0, 0.0, 0.5),
            Vec3::new(2.0, 0.0, 0.5),
        ],
        // Distinct original ID with identical positions must survive.
        [Vec3::new(-1.0, 0.0, 0.5); 3],
    ];
    let mesh = triangles(&t);
    assert!(identity().contains(t[1][0])); // Legacy AABB tolerance is wider.
    observe(
        "crossing_duplicates_near",
        &MeshBvh::new(&mesh),
        identity(),
        vec![0, 2, 3],
        Some(1),
        Some(4),
    );
}

#[test]
fn r100_frustum_multi_plane_uncertainty_control() {
    // Exact positives are outside both incident side planes, but existing
    // full-box arithmetic allowance retains them. The near and far
    // decisively separating planes must still reject their neighbors.
    let h = 1.0e15_f32;
    let positive = [
        Vec3::new(1.5, 1.5, 0.5),
        Vec3::new(h, 1.5, 0.5),
        Vec3::new(1.5, h, 0.5),
    ];
    let far = positive.map(|v| Vec3::new(v.x, v.y, 2.0));
    let near = positive.map(|v| Vec3::new(v.x, v.y, -1.0));
    let reflected = positive.map(|v| Vec3::new(-v.x, -v.y, v.z));
    let mesh = triangles(&[positive, far, near, reflected]);
    observe(
        "multi_plane_uncertainty",
        &MeshBvh::new(&mesh),
        identity(),
        vec![0, 3],
        Some(1),
        Some(4),
    );
}

#[test]
fn r100_frustum_large_cancelling_interior_uncertainty_control() {
    // A deliberately well-conditioned translation puts the points inside
    // the exact volume, but min side support ~1 is small relative to the
    // sum of absolute represented terms ~2e15. Strict proof must decline
    // whole-node acceptance rather than changing the old tolerance.
    let h = 1.0e15_f32;
    let t = [
        [Vec3::new(h, 0.0, 0.5); 3],
        [
            Vec3::new(h, -0.25, 0.5),
            Vec3::new(h, 0.25, 0.5),
            Vec3::new(h, 0.25, 0.5),
        ],
    ];
    let matrix = Mat4::from_translation(Vec3::new(-h, 0.0, 0.0));
    let f = Frustum::from_view_projection(matrix).unwrap();
    let mesh = triangles(&t);
    observe(
        "large_translation_uncertain",
        &MeshBvh::new(&mesh),
        f,
        vec![0, 1],
        Some(1),
        Some(2),
    );
}

#[test]
fn r100_frustum_empty_and_other_topology_controls() {
    let v = vec![vertex(Vec3::new(0.0, 0.0, 0.5)), vertex(Vec3::X)];
    let cases = [
        ("empty_mesh", MeshData::from_vertices(vec![], vec![]).unwrap()),
        ("line_mesh", MeshData::from_lines(v.clone(), vec![0, 1]).unwrap()),
        ("point_mesh", MeshData::from_points(v, vec![0]).unwrap()),
    ];
    for (case, mesh) in cases {
        let tree = MeshBvh::from_owned(mesh);
        assert_eq!(tree.node_count(), 0);
        observe(case, &tree, identity(), vec![], Some(0), Some(0));
    }
    assert!(Frustum::from_view_projection(Mat4::from_scale(Vec3::ZERO)).is_none());
    assert!(
        Frustum::from_view_projection(Mat4::from_translation(Vec3::new(
            f32::NAN,
            0.0,
            0.0
        )))
        .is_none()
    );
    assert!(!identity().intersects_triangle([Vec3::new(f32::NAN, 0.0, 0.0); 3]));
}

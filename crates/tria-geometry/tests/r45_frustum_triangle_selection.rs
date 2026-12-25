//! R45: closed triangle/frustum region selection, independent exact oracle.
use tria_geometry::{Aabb, Frustum, MeshBvh, MeshData, Topology, Vertex};
use tria_math::{Mat4, Vec3};

fn triangle_query(frustum: Frustum, triangle: [Vec3; 3]) -> bool {
    frustum.intersects_triangle(triangle)
}

fn indexed_query(tree: &MeshBvh<'_>, frustum: Frustum) -> Vec<usize> {
    tree.triangles_in_frustum(frustum)
}

type GridTriangle = [[i128; 3]; 3];
type GridMatrix = [i128; 16];

fn actual_triangle(triangle: GridTriangle) -> [Vec3; 3] {
    triangle.map(|[x, y, z]| Vec3::new(x as f32 * 0.25, y as f32 * 0.25, z as f32 * 0.25))
}

fn actual_matrix(matrix: GridMatrix) -> Mat4 {
    Mat4::from_cols(matrix.map(|v| v as f32 * 0.25))
}

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.; 2],
    }
}

fn mesh_for(triangles: &[[Vec3; 3]]) -> MeshData {
    let vertices: Vec<_> = triangles.iter().copied().flatten().map(vertex).collect();
    let indices = (0..vertices.len() as u32).collect();
    MeshData::from_vertices(vertices, indices).unwrap()
}

const IDENTITY: GridMatrix = [4, 0, 0, 0, 0, 4, 0, 0, 0, 0, 4, 0, 0, 0, 0, 4];
// Right-handed near=1, far=2, X/Y off-axis terms and unequal focal scales.
const PERSPECTIVE: GridMatrix = [4, 0, 0, 0, 0, 8, 0, 0, 1, -2, -8, -4, 0, 0, -8, 0];
// Signed axis permutation, nonuniform scale, translation; also usable as a
// model-to-clip matrix for an identity world frustum.
const AFFINE: GridMatrix = [0, -2, 0, 0, 2, 0, 0, 0, 0, 0, 1, 0, -1, 2, 2, 4];

// Exact *different* oracle: solve feasibility of nine linear inequalities
// on barycentric coordinates (s,t), p = a + s(b-a) + t(c-a). The simplex is
// closed/bounded, so a nonempty intersection has at least one vertex from a
// pair of boundary lines, even for degenerate triangles. No clipping,
// floating inverse, plane-support test or mesh query is used here.
//
// Matrix & vertices are integer quarters, so clip coordinates are exactly
// integer sixteenths. For robust-negative controls expand only the six clip
// inequalities by 1/1024 of a clip coordinate, in exact rational arithmetic.
fn feasible(matrix: GridMatrix, triangle: GridTriangle, expanded: bool) -> bool {
    let clip = triangle.map(|v| {
        let [x, y, z, w]: [i128; 4] = std::array::from_fn(|i| {
            matrix[i] * v[0] + matrix[4 + i] * v[1] + matrix[8 + i] * v[2] + matrix[12 + i] * 4
        });
        [w + x, w - x, w + y, w - y, z, w - z]
    });
    let mut constraints = [[0_i128; 3]; 9]; // A*s + B*t + C >= 0
    constraints[..3].copy_from_slice(&[[1, 0, 0], [0, 1, 0], [-1, -1, 1]]);
    for (i, row) in constraints[3..].iter_mut().enumerate() {
        let [a, b, c] = clip.map(|v| v[i]);
        *row = if expanded {
            [64 * (b - a), 64 * (c - a), 64 * a + 1]
        } else {
            [b - a, c - a, a]
        };
    }
    for (i, &[a, b, c]) in constraints.iter().enumerate() {
        for &[d, e, f] in &constraints[..i] {
            let det = a * e - d * b;
            if det == 0 {
                continue;
            }
            let sign = if det > 0 { 1 } else { -1 };
            let den = det * sign;
            let s = (b * f - c * e) * sign;
            let t = (c * d - a * f) * sign;
            if constraints
                .iter()
                .all(|&[g, h, k]| g * s + h * t + k * den >= 0)
            {
                return true;
            }
        }
    }
    false
}

#[test]
fn exact_closed_region_rejects_aabb_corner_false_positive_and_keeps_crossings() {
    let frustum = Frustum::from_view_projection(Mat4::IDENTITY).unwrap();
    let cases: [(GridTriangle, bool); 12] = [
        // Every vertex is outside, but the triangle crosses the selection.
        ([[-8, 0, 2], [8, 0, 2], [0, 8, 2]], true),
        // Bounds overlap and no one frustum plane separates all vertices, yet
        // x+y >= 2.75 while the frustum requires x+y <= 2.
        ([[3, 8, 2], [8, 3, 2], [8, 8, 2]], false),
        ([[-2, -2, 2], [2, -2, 2], [0, 2, 2]], true),
        // Only the corner (1,1,.5) touches.
        ([[4, 4, 2], [8, 4, 2], [4, 8, 2]], true),
        ([[-2, -2, 0], [2, -2, 0], [0, 2, 0]], true),
        ([[-2, -2, 4], [2, -2, 4], [0, 2, 4]], true),
        ([[-2, -2, -1], [2, -2, -1], [0, 2, -1]], false),
        ([[-2, -2, 5], [2, -2, 5], [0, 2, 5]], false),
        // Degenerate closed point and segment geometry.
        ([[4, 4, 4]; 3], true),
        ([[5, 4, 4]; 3], false),
        ([[-8, 0, 2], [8, 0, 2], [8, 0, 2]], true),
        ([[3, 8, 2], [8, 3, 2], [3, 8, 2]], false),
    ];
    let mut hits = 0;
    let mut misses = 0;
    for (i, (grid, expected)) in cases.into_iter().enumerate() {
        assert_eq!(feasible(IDENTITY, grid, false), expected);
        if !expected {
            assert!(!feasible(IDENTITY, grid, true));
        }
        let tri = actual_triangle(grid);
        if i == 0 {
            assert!(tri.iter().all(|&p| !frustum.contains(p)));
        }
        if i == 1 {
            let [a, b, c] = tri;
            let bounds = Aabb::new(a.min(b).min(c), a.max(b).max(c)).unwrap();
            assert!(frustum.intersects_aabb(bounds)); // Old conservative API remains deliberately positive.
            assert!(tri.iter().all(|&p| !frustum.contains(p)));
        }
        // Six permutations ensure the overlap test is independent of winding,
        // starting vertex and degenerate duplicate order.
        for order in [
            [0, 1, 2],
            [0, 2, 1],
            [1, 0, 2],
            [1, 2, 0],
            [2, 0, 1],
            [2, 1, 0],
        ] {
            assert_eq!(
                triangle_query(frustum, order.map(|j| tri[j])),
                expected,
                "row {i}, order {order:?}"
            );
            if expected {
                hits += 1;
            } else {
                misses += 1;
            }
        }
    }
    assert_eq!((hits, misses), (42, 30));
    // The legacy broad-phase tolerance is intentionally wider than the
    // triangle region predicate; a just-outside represented point is not a hit.
    let before = Vec3::new(1.0_f32.next_up(), 0., 0.5);
    assert!(frustum.contains(before));
    assert!(!triangle_query(frustum, [before; 3]));
    for bad in [f32::NAN, f32::INFINITY, f32::NEG_INFINITY] {
        assert!(!triangle_query(
            frustum,
            [Vec3::new(bad, 0., 0.5), Vec3::Z * 0.5, Vec3::X]
        ));
    }
    println!(
        "R45_FRUSTUM boundary_permutations=72 hits={hits} misses={misses} legacy_corner_positive=true"
    );
}

#[test]
fn seeded_dyadic_selection_matches_independent_rational_feasibility_and_original_ids() {
    let mut seed = 0x45f00d1_u32;
    let mut coord = || {
        seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        i128::from((seed >> 16) % 33) - 16
    };
    let triangles: Vec<GridTriangle> = (0..512)
        .map(|_| std::array::from_fn(|_| std::array::from_fn(|_| coord())))
        .collect();
    let actual: Vec<_> = triangles.iter().copied().map(actual_triangle).collect();
    let mesh = mesh_for(&actual);
    let borrowed = MeshBvh::new(&mesh);
    let owned = MeshBvh::from_owned(mesh.clone());
    assert!(borrowed.node_count() > 4);
    for (kind, matrix, expected_positive, expected_negative) in [
        ("identity", IDENTITY, 192, 320),
        ("perspective", PERSPECTIVE, 148, 364),
        ("affine", AFFINE, 410, 102),
    ] {
        let frustum = Frustum::from_view_projection(actual_matrix(matrix)).unwrap();
        let mut positive = 0;
        let mut negative = 0;
        let mut near_uncertainty = 0;
        let mut expected_ids = Vec::new();
        for (i, &grid) in triangles.iter().enumerate() {
            let exact = feasible(matrix, grid, false);
            let robust_negative = !feasible(matrix, grid, true);
            let found = triangle_query(frustum, actual[i]);
            if exact {
                assert!(
                    found,
                    "{kind} exact rational positive triangle {i}: {grid:?}"
                );
                expected_ids.push(i);
                positive += 1;
            } else if robust_negative {
                assert!(
                    !found,
                    "{kind} robust rational negative triangle {i}: {grid:?}"
                );
                negative += 1;
            } else {
                near_uncertainty += 1;
            }
        }
        // The independent expanded oracle establishes that none of these
        // deterministic dyadic negatives relies on uncertain boundary rounding.
        assert_eq!(
            (positive, negative, near_uncertainty),
            (expected_positive, expected_negative, 0)
        );
        let a = indexed_query(&borrowed, frustum);
        let b = indexed_query(&owned, frustum);
        assert_eq!(a, expected_ids);
        assert_eq!(b, expected_ids);
        assert!(a.windows(2).all(|p| p[0] < p[1]));
        // Ordinary region queries are independent of previous calls.
        assert_eq!(indexed_query(&borrowed, frustum), a);
        println!(
            "R45_FRUSTUM_ORACLE kind={kind} rows=512 positive={positive} robust_negative={negative} uncertain={near_uncertainty} sorted_ids=exact"
        );
    }
}

#[test]
fn bvh_candidate_margin_must_cover_conservative_narrow_uncertainty() {
    // Exact geometry is outside the identity frustum's right plane, but a
    // huge spanning triangle has a deliberately conservative wide arithmetic
    // margin. The legacy AABB test uses the maximizing corner's magnitude
    // (here only x=1.5), unlike the narrow triangle's full-bound uncertainty.
    // Reusing the old broad predicate blindly would lose a retained hit.
    let f = Frustum::from_view_projection(Mat4::IDENTITY).unwrap();
    let uncertain = [
        Vec3::new(1.5, 0., 0.5),
        Vec3::new(1e15, 0., 0.5),
        Vec3::new(1e15, 1., 0.5),
    ];
    let [a, b, c] = uncertain;
    let bounds = Aabb::new(a.min(b).min(c), a.max(b).max(c)).unwrap();
    assert!(!f.intersects_aabb(bounds));
    assert!(
        triangle_query(f, uncertain),
        "uncertainty must be conservative"
    );
    let single = mesh_for(&[uncertain]);
    assert_eq!(indexed_query(&MeshBvh::new(&single), f), vec![0]);
    let mut triangles = Vec::new();
    for i in 0..24 {
        if i == 12 {
            triangles.push(uncertain);
        } else {
            let x = i as f32 + 4.;
            // Entirely past the far clip plane, in every case.
            triangles.push([
                Vec3::new(x, 0., 2.),
                Vec3::new(x + 1., 0., 2.),
                Vec3::new(x, 1., 2.),
            ]);
        }
    }
    let mesh = mesh_for(&triangles);
    let tree = MeshBvh::new(&mesh);
    let direct: Vec<_> = triangles
        .iter()
        .enumerate()
        .filter_map(|(i, &t)| triangle_query(f, t).then_some(i))
        .collect();
    assert_eq!(direct, vec![12]);
    assert_eq!(indexed_query(&tree, f), direct);
    println!(
        "R45_FRUSTUM_MARGIN exact_outside=true legacy_aabb=false narrow_retains=true single_id=0 nested_leaf_id=12"
    );
}

#[test]
fn empty_and_non_triangle_topology_regions_are_empty() {
    let f = Frustum::from_view_projection(Mat4::IDENTITY).unwrap();
    let empty = MeshData::from_vertices(Vec::new(), Vec::new()).unwrap();
    assert!(indexed_query(&MeshBvh::new(&empty), f).is_empty());
    let v = vec![vertex(Vec3::Z * 0.5), vertex(Vec3::new(0.25, 0.25, 0.5))];
    let points =
        MeshData::from_vertices_with_topology(v.clone(), vec![0, 1], Topology::PointList).unwrap();
    let line = MeshData::from_vertices_with_topology(v, vec![0, 1], Topology::LineList).unwrap();
    for mesh in [&points, &line] {
        assert_eq!(mesh.triangle_count(), 0);
        assert!(indexed_query(&MeshBvh::new(mesh), f).is_empty());
    }
    println!("R45_FRUSTUM_EMPTY empty=1 point=1 line=1 triangle_ids=none");
}

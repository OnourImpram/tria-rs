//! Frozen R99 test-only observations of real closest-triangle projection work.
use super::{Candidate, R99_PROJECTION_COUNT, box_entry, closest_in_positions};
use crate::{Aabb, MeshBvh, MeshClosestPoint, MeshData, MeshWorldClosestPoint, Vertex};
use tria_math::{Mat4, Vec3};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Wire {
    triangle: usize,
    distance: u32,
    position: [u32; 3],
    bary: [u32; 3],
}

fn bits(value: Vec3) -> [u32; 3] {
    value.to_array().map(f32::to_bits)
}

fn hit(triangle: usize, position: Vec3, distance: f32, bary: [f32; 3]) -> Wire {
    Wire {
        triangle,
        distance: distance.to_bits(),
        position: bits(position),
        bary: bary.map(f32::to_bits),
    }
}

fn local_wire(value: MeshClosestPoint) -> Wire {
    hit(
        value.triangle,
        value.position,
        value.distance,
        value.barycentric,
    )
}

fn world_wire(value: MeshWorldClosestPoint) -> Wire {
    hit(
        value.triangle,
        value.position,
        value.distance,
        value.barycentric,
    )
}

fn measure(label: &str, expected: Option<Wire>, query: impl FnOnce() -> Option<Wire>) -> usize {
    R99_PROJECTION_COUNT.with(|count| count.set(0));
    let result = query();
    let count = R99_PROJECTION_COUNT.with(|count| count.get());
    if let Some(value) = result {
        let [x, y, z] = value.position;
        let [a, b, c] = value.bary;
        println!(
            "R99_SURFACE {label} {count} {} {:08x} {x:08x},{y:08x},{z:08x} {a:08x},{b:08x},{c:08x}",
            value.triangle, value.distance
        );
    } else {
        println!("R99_SURFACE {label} {count} none");
    }
    assert_eq!(result, expected, "R99_RESULT_LITERAL {label}");
    count
}

fn unchanged(model: &MeshData, prior: &MeshData) {
    assert_eq!(model, prior, "R99 immutable authored mesh");
    assert_eq!(model.vertices().len(), prior.vertices().len());
    for (after, before) in model.vertices().iter().zip(prior.vertices()) {
        assert_eq!(bits(after.position), bits(before.position));
        assert_eq!(bits(after.normal), bits(before.normal));
        assert_eq!(after.uv.map(f32::to_bits), before.uv.map(f32::to_bits));
    }
}

fn local(label: &str, model: &MeshData, point: Vec3, cutoff: f32, expected: Option<Wire>) -> usize {
    let prior = model.clone();
    let count = measure(label, expected, || {
        model.closest_surface_point(point, cutoff).map(local_wire)
    });
    unchanged(model, &prior);
    count
}

fn world(
    label: &str,
    model: &MeshData,
    point: Vec3,
    cutoff: f32,
    transform: Mat4,
    expected: Option<Wire>,
) -> usize {
    let prior = model.clone();
    let count = measure(label, expected, || {
        model
            .closest_surface_point_world(point, cutoff, transform)
            .map(world_wire)
    });
    unchanged(model, &prior);
    count
}

fn bvh(label: &str, model: &MeshData, point: Vec3, cutoff: f32, expected: Option<Wire>) -> usize {
    let prior = model.clone();
    let tree = MeshBvh::new(model);
    let count = measure(label, expected, || {
        tree.closest_surface_point(point, cutoff).map(local_wire)
    });
    unchanged(model, &prior);
    count
}

fn final_work(actual: &[usize], expected: &[usize]) {
    assert_eq!(actual, expected, "R99_REQUIRED_PROJECTION_COUNTS");
}

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.25, 0.75],
    }
}

fn mesh(positions: &[[f32; 3]], indices: &[u32]) -> MeshData {
    MeshData::from_vertices(
        positions
            .iter()
            .map(|&[x, y, z]| vertex(Vec3::new(x, y, z)))
            .collect(),
        indices.to_vec(),
    )
    .unwrap()
}

const UNIT: [[f32; 3]; 3] = [[0., 0., 0.], [1., 0., 0.], [0., 1., 0.]];
const ORDER: [u32; 3] = [0, 1, 2];

fn point_mesh(z: f32) -> MeshData {
    mesh(&[[0., 0., z]], &[0, 0, 0])
}

fn lattice() -> MeshData {
    let mut vertices = Vec::with_capacity(65_536);
    let mut indices = Vec::with_capacity(98_304);
    for y in 0_u32..128 {
        for x in 0_u32..128 {
            let a = u32::try_from(vertices.len()).unwrap();
            let x = (4 * x) as f32;
            let y = (4 * y) as f32;
            vertices.extend([
                vertex(Vec3::new(x, y, 0.)),
                vertex(Vec3::new(x + 1., y, 0.)),
                vertex(Vec3::new(x, y + 1., 0.)),
                vertex(Vec3::new(x + 1., y + 1., 0.)),
            ]);
            indices.extend([a, a + 1, a + 2, a + 3, a + 2, a + 1]);
        }
    }
    let model = MeshData::from_vertices(vertices, indices).unwrap();
    assert_eq!(model.vertices().len(), 65_536);
    assert_eq!(model.indices().len(), 98_304);
    assert_eq!(model.triangle_count(), 32_768);
    model
}

fn lattice_world() -> Mat4 {
    Mat4::from_cols([
        2., 0., 0., 0., 0., 0.5, 0., 0., 0., 0., -1., 0., 16., -8., 4., 1.,
    ])
}

fn local_lattice_hit() -> Wire {
    hit(0, Vec3::new(0.25, 0.125, 0.), 0.5, [0.625, 0.25, 0.125])
}

fn world_lattice_hit() -> Wire {
    hit(0, Vec3::new(16.5, -7.9375, 4.), 0.5, [0.625, 0.25, 0.125])
}

#[test]
fn r99_lattice_local_finite_radius() {
    let model = lattice();
    let count = local(
        "lattice_local_finite",
        &model,
        Vec3::new(0.25, 0.125, 0.5),
        0.5,
        Some(local_lattice_hit()),
    );
    final_work(&[count], &[2]);
}

#[test]
fn r99_lattice_world_finite_radius() {
    let model = lattice();
    let count = world(
        "lattice_world_finite",
        &model,
        Vec3::new(16.5, -7.9375, 4.5),
        0.5,
        lattice_world(),
        Some(world_lattice_hit()),
    );
    final_work(&[count], &[2]);
}

#[test]
fn r99_lattice_local_and_world_miss() {
    let model = lattice();
    let local_count = local(
        "lattice_local_miss",
        &model,
        Vec3::new(-1., -1., 0.5),
        0.25,
        None,
    );
    let world_count = world(
        "lattice_world_miss",
        &model,
        Vec3::new(14., -8.5, 4.5),
        0.25,
        lattice_world(),
        None,
    );
    final_work(&[local_count, world_count], &[0, 0]);
}

#[test]
fn r99_lattice_local_best_cap() {
    let model = lattice();
    let count = local(
        "lattice_local_wide",
        &model,
        Vec3::new(0.25, 0.125, 0.5),
        1024.,
        Some(local_lattice_hit()),
    );
    final_work(&[count], &[2]);
}

#[test]
fn r99_lattice_world_best_cap() {
    let model = lattice();
    let count = world(
        "lattice_world_wide",
        &model,
        Vec3::new(16.5, -7.9375, 4.5),
        1024.,
        lattice_world(),
        Some(world_lattice_hit()),
    );
    final_work(&[count], &[2]);
}

const DIAGONAL: [[f32; 3]; 6] = [
    [0., 0., 0.],
    [1., 0., 0.],
    [0., 1., 0.],
    [0.625, 0.625, 0.5],
    [0.875, 0.625, 0.5],
    [0.625, 0.875, 0.5],
];

fn diagonal_hit(triangle: usize) -> Wire {
    hit(triangle, Vec3::new(0.25, 0.25, 0.), 0.5, [0.5, 0.25, 0.25])
}

#[test]
fn r99_diagonal_bound_and_bvh_leaf() {
    let model = mesh(&DIAGONAL, &[0, 1, 2, 3, 4, 5]);
    let point = Vec3::new(0.25, 0.25, 0.5);
    let h = Some(diagonal_hit(0));
    assert_eq!(MeshBvh::new(&model).node_count(), 1);
    let counts = [
        local("diagonal_local", &model, point, 0.5, h),
        world("diagonal_world", &model, point, 0.5, Mat4::IDENTITY, h),
        bvh("diagonal_bvh_leaf", &model, point, 0.5, h),
    ];
    final_work(&counts, &[1, 1, 1]);
}

#[test]
fn r99_diagonal_best_and_later_nearer() {
    let model = mesh(&DIAGONAL, &[0, 1, 2, 3, 4, 5]);
    let reversed = mesh(&DIAGONAL, &[3, 4, 5, 0, 1, 2]);
    let point = Vec3::new(0.25, 0.25, 0.5);
    let h = Some(diagonal_hit(0));
    let later = Some(diagonal_hit(1));
    let counts = [
        local("diagonal_local_wide", &model, point, 4., h),
        world("diagonal_world_wide", &model, point, 4., Mat4::IDENTITY, h),
        local("later_nearer_local", &reversed, point, 4., later),
        world(
            "later_nearer_world",
            &reversed,
            point,
            4.,
            Mat4::IDENTITY,
            later,
        ),
    ];
    final_work(&counts, &[1, 1, 2, 2]);
}

#[test]
fn r99_two_ulp_cutoff_proven_miss() {
    let model = point_mesh(f32::from_bits(0x39800000));
    let limit = f32::from_bits(0x397ffffe);
    let point = Vec3::ZERO;
    let counts = [
        local("two_ulp_local", &model, point, limit, None),
        world("two_ulp_world", &model, point, limit, Mat4::IDENTITY, None),
        // Its exact existing root box entry already rejects this prepared query.
        bvh("two_ulp_bvh_existing", &model, point, limit, None),
    ];
    final_work(&counts, &[0, 0, 0]);
}

#[test]
fn r99_extreme_local_and_world_bounds() {
    let h = f32::from_bits(0x7b800000);
    let u = f32::from_bits(0x70000000);
    let near = h + 4. * u;
    let far = h + 8. * u;
    let end = h + 12. * u;
    let explicit = mesh(
        &[
            [h, h, 0.],
            [near, h, 0.],
            [h, near, 0.],
            [far, far, 0.],
            [end, far, 0.],
            [far, end, 0.],
        ],
        &[0, 1, 2, 3, 4, 5],
    );
    let authored = mesh(
        &[
            [0., 0., 0.],
            [4., 0., 0.],
            [0., 4., 0.],
            [8., 8., 0.],
            [12., 8., 0.],
            [8., 12., 0.],
        ],
        &[0, 1, 2, 3, 4, 5],
    );
    let transform = Mat4::from_cols([u, 0., 0., 0., 0., u, 0., 0., 0., 0., u, 0., h, h, 0., 1.]);
    let point = Vec3::new(h + u, h + u, u);
    let result = Some(hit(0, Vec3::new(h + u, h + u, 0.), u, [0.5, 0.25, 0.25]));
    let counts = [
        local("extreme_local", &explicit, point, u, result),
        world("extreme_world", &authored, point, u, transform, result),
    ];
    final_work(&counts, &[1, 1]);
}

fn private_probe(label: &str, positions: [Vec3; 3], limit: f64, expected: Option<Wire>) -> usize {
    measure(label, expected, || {
        closest_in_positions(positions, [0.; 3], limit)
            .and_then(|candidate: Candidate| candidate.finish(0))
            .map(local_wire)
    })
}

#[test]
fn r99_private_strict_padded_boundary() {
    let point = Vec3::new(0., 0., 0.5);
    let positions = [point; 3];
    let lower = box_entry(Aabb::new(point, point).unwrap(), [0.; 3]);
    let exact = lower - 32. * f64::EPSILON;
    let below = f64::from_bits(exact.to_bits() - 1);
    let expand = |limit: f64| limit + 32. * f64::EPSILON * limit.max(1.);
    assert_eq!(lower.to_bits(), expand(exact).to_bits());
    assert!(lower > expand(below));
    println!(
        "R99_BOUND strict_equal {:016x} {:016x}",
        lower.to_bits(),
        expand(exact).to_bits()
    );
    println!(
        "R99_BOUND strict_below {:016x} {:016x}",
        lower.to_bits(),
        expand(below).to_bits()
    );
    let counts = [
        private_probe("private_equal", positions, exact, None),
        private_probe("private_below", positions, below, None),
    ];
    final_work(&counts, &[1, 0]);
}

#[test]
fn r99_padded_allowance_retains_projections() {
    let d = f32::from_bits(0x39800000);
    let model = point_mesh(d);
    let p = Vec3::ZERO;
    let h = Some(hit(0, Vec3::new(0., 0., d), d, [1., 0., 0.]));
    let lower = f32::from_bits(0x397fffff);
    let upper = f32::from_bits(0x39800001);
    let tiny = point_mesh(f32::from_bits(0x32800000));
    let counts = [
        local("one_ulp_lower_local", &model, p, lower, None),
        world(
            "one_ulp_lower_world",
            &model,
            p,
            lower,
            Mat4::IDENTITY,
            None,
        ),
        bvh("one_ulp_lower_bvh", &model, p, lower, None),
        local("cutoff_exact_local", &model, p, d, h),
        world("cutoff_exact_world", &model, p, d, Mat4::IDENTITY, h),
        local("cutoff_upper_local", &model, p, upper, h),
        local("zero_pad_local", &tiny, p, 0., None),
        world("zero_pad_world", &tiny, p, -0., Mat4::IDENTITY, None),
        bvh("zero_pad_bvh", &tiny, p, 0., None),
    ];
    final_work(&counts, &[1; 9]);
}

#[test]
fn r99_private_nonfinite_controls() {
    let point = Vec3::new(0., 0., 0.5);
    let h = Some(hit(0, point, 0.5, [1., 0., 0.]));
    let counts = [
        private_probe("private_infinite", [point; 3], f64::INFINITY, h),
        private_probe("private_nan", [point; 3], f64::NAN, None),
    ];
    final_work(&counts, &[1, 1]);
}

#[test]
fn r99_internal_unrepresentable_nearest_stays_none() {
    let u = f32::from_bits(1);
    let positions = [[0., 0., 0.], [4. * u, u, 0.], [u, u, 0.]];
    let first = mesh(&positions, &[0, 1, 1, 2, 2, 2]);
    let reversed = mesh(&positions, &[2, 2, 2, 0, 1, 1]);
    let p = Vec3::new(u, 0., 0.);
    let counts = [
        local("tiny_first_local", &first, p, u, None),
        world("tiny_first_world", &first, p, u, Mat4::IDENTITY, None),
        bvh("tiny_first_bvh", &first, p, u, None),
        local("tiny_reversed_local", &reversed, p, u, None),
        world("tiny_reversed_world", &reversed, p, u, Mat4::IDENTITY, None),
        bvh("tiny_reversed_bvh", &reversed, p, u, None),
    ];
    final_work(&counts, &[2; 6]);
}

#[test]
fn r99_world_complete_referenced_preflight() {
    let k = f32::from_bits(0x7f000000);
    let model = Mat4::from_cols([
        k, 0., 0., 0., -k, 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
    ]);
    let positions = [[2., 2., 0.], [2., 2., 1.], [3., 3., 0.], [2., 0., 0.]];
    let valid = mesh(&positions[..3], &ORDER);
    let unused = mesh(&positions, &ORDER);
    let invalid = mesh(&positions, &[0, 1, 2, 3, 1, 2]);
    let p = Vec3::new(0., 2.25, 0.25);
    let h = Some(hit(0, p, 0., [0.5, 0.25, 0.25]));
    let counts = [
        world("preflight_wide_valid", &valid, p, 0., model, h),
        world("preflight_wide_unused", &unused, p, 0., model, h),
        world("preflight_wide_invalid_late", &invalid, p, 0., model, None),
    ];
    final_work(&counts, &[1, 1, 0]);
}

#[test]
fn r99_ties_winding_and_aabb_empty_corner() {
    let tied = mesh(&UNIT, &[0, 1, 2, 2, 1, 0]);
    let p = Vec3::new(0.25, 0.125, 0.5);
    let result = Some(local_lattice_hit());
    let mut counts = vec![
        local("tie_local", &tied, p, 0.5, result),
        world("tie_world", &tied, p, 0.5, Mat4::IDENTITY, result),
        bvh("tie_bvh", &tied, p, 0.5, result),
    ];
    for (i, order) in [
        [0_u32, 1, 2],
        [0, 2, 1],
        [1, 0, 2],
        [1, 2, 0],
        [2, 0, 1],
        [2, 1, 0],
    ]
    .into_iter()
    .enumerate()
    {
        let model = mesh(&UNIT, &order);
        let bary = order.map(|j| [0.625, 0.25, 0.125][j as usize]);
        let h = Some(hit(0, Vec3::new(0.25, 0.125, 0.), 0.5, bary));
        counts.push(local(&format!("winding_{i}_local"), &model, p, 0.5, h));
        counts.push(world(
            &format!("winding_{i}_world"),
            &model,
            p,
            0.5,
            Mat4::IDENTITY,
            h,
        ));
    }
    let one = mesh(&UNIT, &ORDER);
    let outside = Vec3::new(0.75, 0.75, 0.);
    assert!(one.bounds().unwrap().contains(outside));
    counts.extend([
        local("empty_aabb_local", &one, outside, 0., None),
        world("empty_aabb_world", &one, outside, 0., Mat4::IDENTITY, None),
        bvh("empty_aabb_bvh", &one, outside, 0., None),
    ]);
    let mut expected = vec![2; 3];
    expected.extend([1; 15]);
    final_work(&counts, &expected);
}

#[test]
fn r99_singular_signed_zero_and_affine_controls() {
    let one = mesh(&UNIT, &ORDER);
    let p = Vec3::new(0., 0.25, -0.);
    let collapse = Mat4::from_scale(Vec3::new(0., 1., 1.));
    let segment = Some(hit(0, p, 0., [0., 0.75, 0.25]));
    let p0 = Vec3::new(-0., 0., -0.);
    let collapsed_point = Some(hit(0, p0, 0., [1., 0., 0.]));
    let shear = Mat4::from_cols([
        1., 0., 0., 0., 2., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
    ]);
    let rotated = Mat4::from_cols([
        0., 4., 0., 0., 1., 0., 0., 0., 0., 0., 2., 0., 8., -3., 1., 1.,
    ]);
    let counts = [
        world("collapsed_segment", &one, p, -0., collapse, segment),
        world(
            "collapsed_point",
            &one,
            p0,
            -0.,
            Mat4::from_scale(Vec3::ZERO),
            collapsed_point,
        ),
        local(
            "on_surface_signed_zero",
            &one,
            Vec3::new(0.25, 0.25, -0.),
            -0.,
            Some(hit(0, Vec3::new(0.25, 0.25, -0.), 0., [0.5, 0.25, 0.25])),
        ),
        world(
            "affine_shear",
            &one,
            Vec3::new(0.75, 0.25, 0.5),
            0.5,
            shear,
            Some(hit(0, Vec3::new(0.75, 0.25, 0.), 0.5, [0.5, 0.25, 0.25])),
        ),
        world(
            "affine_rotation_reflection",
            &one,
            Vec3::new(8.25, -2., 1.5),
            0.5,
            rotated,
            Some(hit(0, Vec3::new(8.25, -2., 1.), 0.5, [0.5, 0.25, 0.25])),
        ),
    ];
    final_work(&counts, &[1; 5]);
}

#[test]
fn r99_invalid_domains_and_topology_no_projection() {
    let one = mesh(&UNIT, &ORDER);
    let mut counts = Vec::new();
    for (i, (point, cutoff)) in [
        (Vec3::new(f32::NAN, 0., 0.), 1.),
        (Vec3::new(f32::INFINITY, 0., 0.), 1.),
        (Vec3::ZERO, -1.),
        (Vec3::ZERO, f32::NAN),
        (Vec3::ZERO, f32::INFINITY),
    ]
    .into_iter()
    .enumerate()
    {
        counts.push(local(
            &format!("invalid_{i}_local"),
            &one,
            point,
            cutoff,
            None,
        ));
        counts.push(world(
            &format!("invalid_{i}_world"),
            &one,
            point,
            cutoff,
            Mat4::IDENTITY,
            None,
        ));
        counts.push(bvh(&format!("invalid_{i}_bvh"), &one, point, cutoff, None));
    }
    let empty = mesh(&[], &[]);
    let lines =
        MeshData::from_lines(vec![vertex(Vec3::ZERO), vertex(Vec3::X)], vec![0, 1]).unwrap();
    let points = MeshData::from_points(vec![vertex(Vec3::ZERO)], vec![0]).unwrap();
    for (i, model) in [&empty, &lines, &points].into_iter().enumerate() {
        counts.push(local(
            &format!("topology_{i}_local"),
            model,
            Vec3::ZERO,
            0.,
            None,
        ));
        counts.push(world(
            &format!("topology_{i}_world"),
            model,
            Vec3::ZERO,
            0.,
            Mat4::IDENTITY,
            None,
        ));
        counts.push(bvh(
            &format!("topology_{i}_bvh"),
            model,
            Vec3::ZERO,
            0.,
            None,
        ));
    }
    let mut projective = Mat4::IDENTITY;
    projective.elements[3] = 1.;
    let mut nonfinite = Mat4::IDENTITY;
    nonfinite.elements[0] = f32::INFINITY;
    counts.extend([
        world("invalid_projective", &one, Vec3::ZERO, 0., projective, None),
        world(
            "invalid_nonfinite_model",
            &one,
            Vec3::ZERO,
            0.,
            nonfinite,
            None,
        ),
    ]);
    final_work(&counts, &[0; 26]);
}

// Both integration-test targets use parts of the same independent geometry fixture.
#![allow(dead_code)]

use tria_camera::{CameraError, CameraRig, PerspectiveCamera};
use tria_geometry::Aabb;
use tria_math::{Mat4, Vec3};

pub type Fitter = fn(&mut CameraRig, Aabb, Vec3, f32) -> Result<(), CameraError>;
const FOV: f32 = core::f32::consts::FRAC_PI_2;

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    center: Vec3,
    half: Vec3,
    direction: Vec3,
    aspect: f32,
    near: f32,
    far: f32,
    padding: f32,
    interval: [f64; 2],
}

const CUBE: Case = Case {
    name: "far-cube",
    center: Vec3::ZERO,
    half: Vec3::ONE,
    direction: Vec3::Z,
    aspect: 1.0,
    near: 1.0,
    far: 4.0,
    padding: 1.25,
    interval: [2.25, 3.0],
};

const ORDINARY: Case = Case {
    name: "ordinary",
    far: 10.0,
    interval: [2.25, 9.0],
    ..CUBE
};

const DEEP: Case = Case {
    name: "elongated-depth",
    half: Vec3::new(0.25, 0.25, 5.0),
    near: 0.5,
    far: 12.0,
    padding: 1.5,
    interval: [5.5, 7.0],
    ..CUBE
};

const NARROW: Case = Case {
    name: "narrow-viewport",
    half: Vec3::new(1.0, 0.125, 0.125),
    aspect: 0.025,
    near: 0.1,
    far: 100.0,
    interval: [50.125, 99.875],
    ..CUBE
};

const TRANSLATED: Case = Case {
    name: "translated-landscape",
    center: Vec3::new(8.0, -4.0, 2.0),
    aspect: 2.0,
    near: 0.5,
    far: 8.0,
    padding: 1.5,
    interval: [2.5, 7.0],
    ..CUBE
};

const OBLIQUE: Case = Case {
    name: "oblique-3-4",
    center: Vec3::new(5.0, 2.0, -4.0),
    half: Vec3::new(2.0, 0.5, 1.0),
    direction: Vec3::new(3.0, 0.0, 4.0),
    near: 0.5,
    far: 10.0,
    // The (2, 0.5, 1) corner has x=1 and z=2 in this view;
    // (2, 0.5, -1) has x=2.2 and z=0.4. The first is limiting.
    interval: [3.25, 8.0],
    ..CUBE
};

const VERTICAL: Case = Case {
    name: "vertical-portrait",
    half: Vec3::new(2.0, 1.0, 0.5),
    direction: Vec3::Y,
    aspect: 0.5,
    far: 8.0,
    padding: 1.0,
    interval: [5.0, 7.0],
    ..CUBE
};

const POINT: Case = Case {
    name: "point",
    center: Vec3::new(-3.0, 2.0, 1.0),
    half: Vec3::ZERO,
    far: 6.0,
    padding: 1.0,
    interval: [1.0, 6.0],
    ..CUBE
};

const PLANE: Case = Case {
    name: "plane",
    half: Vec3::new(2.0, 1.0, 0.0),
    near: 0.25,
    far: 9.0,
    padding: 1.0,
    interval: [2.0, 9.0],
    ..CUBE
};

const IMPOSSIBLE_DEPTH: Case = Case {
    name: "impossible-depth",
    near: 1.0,
    far: 9.0,
    interval: [6.0, 4.0],
    ..DEEP
};

const IMPOSSIBLE_XY: Case = Case {
    name: "impossible-xy",
    half: Vec3::new(2.0, 2.0, 0.125),
    aspect: 0.5,
    near: 0.1,
    far: 2.0,
    interval: [5.125, 1.875],
    ..CUBE
};

const UNREPRESENTABLE: Case = Case {
    name: "unrepresentable-eye",
    center: Vec3::new(0.0, 0.0, 33_554_432.0), // next larger f32 is +4
    half: Vec3::ZERO,
    near: 0.125,
    far: 1.0,
    padding: 1.0,
    interval: [0.125, 1.0],
    ..CUBE
};

fn bounds(case: Case) -> Aabb {
    Aabb::new(case.center - case.half, case.center + case.half).unwrap()
}

fn rig(case: Case) -> CameraRig {
    let camera = PerspectiveCamera::new(
        Vec3::new(3.0, 4.0, 8.0),
        Vec3::ZERO,
        Vec3::Y,
        FOV,
        case.aspect,
        case.near,
        case.far,
    )
    .unwrap();
    let mut rig = CameraRig::new(camera);
    rig.shake.add_trauma(0.5);
    let offset = rig.shake.step(0.125);
    assert!(offset.length() > 0.0);
    rig
}

fn corners(bounds: Aabb) -> [Vec3; 8] {
    let lo = bounds.min();
    let hi = bounds.max();
    [
        Vec3::new(lo.x, lo.y, lo.z),
        Vec3::new(hi.x, lo.y, lo.z),
        Vec3::new(lo.x, hi.y, lo.z),
        Vec3::new(hi.x, hi.y, lo.z),
        Vec3::new(lo.x, lo.y, hi.z),
        Vec3::new(hi.x, lo.y, hi.z),
        Vec3::new(lo.x, hi.y, hi.z),
        Vec3::new(hi.x, hi.y, hi.z),
    ]
}

fn bits(v: Vec3) -> [u32; 3] {
    v.to_array().map(f32::to_bits)
}

fn projection_bits(camera: PerspectiveCamera) -> [u32; 16] {
    camera
        .projection_matrix()
        .unwrap()
        .elements
        .map(f32::to_bits)
}

fn camera_bits(camera: PerspectiveCamera) -> Vec<u32> {
    let mut values = Vec::new();
    values.extend(bits(camera.eye()));
    values.extend(bits(camera.target()));
    values.extend(bits(camera.up()));
    values.push(camera.fov_y().to_bits());
    values.push(camera.aspect().to_bits());
    values.extend(camera.clip_distances().map(f32::to_bits));
    values.extend(projection_bits(camera));
    values
}

fn same_shake(a: CameraRig, b: CameraRig) {
    assert_eq!(a.shake, b.shake);
    assert_eq!(
        [a.shake.trauma, a.shake.decay, a.shake.max_offset].map(f32::to_bits),
        [b.shake.trauma, b.shake.decay, b.shake.max_offset].map(f32::to_bits)
    );
    // Observe the private phase through the same subsequent nonzero update.
    let mut sa = a.shake;
    let mut sb = b.shake;
    assert_eq!(bits(sa.step(0.0625)), bits(sb.step(0.0625)));
}

fn same_projection(a: CameraRig, b: CameraRig) {
    assert_eq!(projection_bits(a.camera), projection_bits(b.camera));
    assert_eq!(a.camera.fov_y().to_bits(), b.camera.fov_y().to_bits());
    assert_eq!(a.camera.aspect().to_bits(), b.camera.aspect().to_bits());
    assert_eq!(
        a.camera.clip_distances().map(f32::to_bits),
        b.camera.clip_distances().map(f32::to_bits)
    );
}

type W = [f64; 3];

fn w(v: Vec3) -> W {
    v.to_array().map(f64::from)
}

fn sub(a: W, b: W) -> W {
    std::array::from_fn(|i| a[i] - b[i])
}

fn dot(a: W, b: W) -> f64 {
    (a[0] * b[0] + a[1] * b[1]) + a[2] * b[2]
}

fn unit(a: W) -> W {
    let length = dot(a, a).sqrt();
    assert!(length.is_finite() && length > 0.0);
    a.map(|v| v / length)
}

fn cross(a: W, b: W) -> W {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn basis(back: W, supplied_up: W) -> (W, W, W) {
    let backward = unit(back);
    let forward = backward.map(|v| -v);
    let right = unit(cross(forward, supplied_up));
    (right, cross(right, forward), backward)
}

fn requested_up(case: Case) -> Vec3 {
    if unit(w(case.direction))[1].abs() > 0.98 {
        Vec3::Z
    } else {
        Vec3::Y
    }
}

// Independent view-space feasibility, no camera or projection implementation
// called. The hand-derived case intervals additionally pin this oracle.
fn oracle_interval(case: Case) -> [f64; 2] {
    let (right, up, backward) = basis(w(case.direction), w(requested_up(case)));
    let fy = 1.0 / (f64::from(FOV) * 0.5).tan();
    let fx = fy / f64::from(case.aspect);
    let mut low = f64::NEG_INFINITY;
    let mut high = f64::INFINITY;
    for corner in corners(bounds(case)) {
        let relative = sub(w(corner), w(case.center));
        let z = dot(relative, backward);
        let x_distance = f64::from(case.padding) * dot(relative, right).abs() * fx;
        let y_distance = f64::from(case.padding) * dot(relative, up).abs() * fy;
        low = low.max(z + f64::from(case.near).max(x_distance).max(y_distance));
        high = high.min(z + f64::from(case.far));
    }
    for (got, want) in [low, high].into_iter().zip(case.interval) {
        // Only the independent analytic reference uses a rounding allowance.
        assert!((got - want).abs() <= 1.0e-6 * want.abs().max(1.0));
    }
    [low, high]
}

fn assert_pose(camera: PerspectiveCamera, case: Case) -> f64 {
    assert_eq!(bits(camera.target()), bits(case.center), "{}", case.name);
    assert_eq!(bits(camera.up()), bits(requested_up(case)), "{}", case.name);
    let relative = sub(w(camera.eye()), w(case.center));
    let actual = unit(relative);
    let wanted = unit(w(case.direction));
    for (got, want) in actual.into_iter().zip(wanted) {
        assert!((got - want).abs() <= 2.0e-6, "{}", case.name);
    }
    dot(relative, wanted)
}

fn widened_clip(matrix: Mat4, p: Vec3) -> [f64; 4] {
    let h = [f64::from(p.x), f64::from(p.y), f64::from(p.z), 1.0];
    std::array::from_fn(|row| {
        (0..4)
            .map(|col| f64::from(matrix.elements[col * 4 + row]) * h[col])
            .sum()
    })
}

fn clip_flags(q: [f64; 4], depth: f64, case: Case) -> (bool, bool) {
    assert!(q.into_iter().all(f64::is_finite) && depth.is_finite());
    assert!(q[3] > 0.0);
    let pad = f64::from(case.padding);
    let xy = q[0].abs() * pad > q[3] || q[1].abs() * pad > q[3];
    let z =
        q[2] < 0.0 || q[2] > q[3] || depth < f64::from(case.near) || depth > f64::from(case.far);
    (xy, z)
}

fn clip_counts(camera: PerspectiveCamera, case: Case) -> (usize, usize) {
    let vp = camera.view_projection_matrix().unwrap();
    let view = camera.view_matrix().unwrap();
    let mut bad_xy = 0;
    let mut bad_z = 0;
    for corner in corners(bounds(case)) {
        let h = [corner.x, corner.y, corner.z, 1.0];
        // Each represented camera matrix is evaluated both by its real
        // f32 path and independently by widening its row coefficients.
        let actual_q = vp.transform_vec4(h).map(f64::from);
        let actual_depth = -f64::from(view.transform_vec4(h)[2]);
        let actual = clip_flags(actual_q, actual_depth, case);
        let wide = clip_flags(
            widened_clip(vp, corner),
            -widened_clip(view, corner)[2],
            case,
        );
        bad_xy += usize::from(actual.0 || wide.0);
        bad_z += usize::from(actual.1 || wide.1);
    }
    (bad_xy, bad_z)
}

fn independent_actual_corners(camera: PerspectiveCamera, case: Case) {
    // Direct geometric ray-basis oracle using the actual eye and target,
    // independent of the view/projection coefficients. This analytic
    // reference allows small f32 representation rounding; clip_counts
    // above separately requires the represented clip thresholds strictly.
    let eye = w(camera.eye());
    let (right, up, backward) = basis(sub(eye, w(camera.target())), w(camera.up()));
    let fy = 1.0 / (f64::from(FOV) * 0.5).tan();
    let fx = fy / f64::from(case.aspect);
    let pad = f64::from(case.padding);
    for corner in corners(bounds(case)) {
        let relative = sub(w(corner), eye);
        let depth = -dot(relative, backward);
        let tolerance = 4.0e-6 * depth.abs().max(1.0);
        assert!(depth >= f64::from(case.near) - tolerance);
        assert!(depth <= f64::from(case.far) + tolerance);
        assert!(pad * dot(relative, right).abs() * fx <= depth + tolerance);
        assert!(pad * dot(relative, up).abs() * fy <= depth + tolerance);
    }
}

pub fn legacy_controls() {
    for (case, expected, old_distance) in [
        (ORDINARY, (0, 0), 3.061_862_23),
        (CUBE, (0, 4), 3.061_862_23),
        (DEEP, (0, 4), 10.633_085_25),
        (NARROW, (8, 0), 25.398_200_99),
    ] {
        let interval = oracle_interval(case);
        assert!(interval[0] < interval[1]);
        let mut rig = rig(case);
        let before = rig;
        rig.frame_aabb(bounds(case), case.direction, case.padding)
            .unwrap();
        let distance = assert_pose(rig.camera, case);
        assert!((distance - old_distance).abs() <= 2.0e-5 * old_distance);
        same_projection(rig, before);
        same_shake(rig, before);
        assert_eq!(clip_counts(rig.camera, case), expected, "{}", case.name);
        // The old call's success is intentionally preserved. Its far/depth
        // and narrow-viewport clipping is measured, not treated as a crash.
        println!(
            "R67_FRAME_LEGACY case={} corners=8 outside_xy={} outside_depth={} target=exact projection=exact shake=exact",
            case.name, expected.0, expected.1
        );
    }
}

fn checked_case(case: Case, fit: Fitter) {
    let interval = oracle_interval(case);
    let mut rig = rig(case);
    let before = rig;
    fit(&mut rig, bounds(case), case.direction, case.padding).unwrap();
    let distance = assert_pose(rig.camera, case);
    same_projection(rig, before);
    same_shake(rig, before);
    assert_eq!(clip_counts(rig.camera, case), (0, 0), "{}", case.name);
    independent_actual_corners(rig.camera, case);
    let tolerance = 4.0e-6 * interval[0].abs().max(1.0);
    assert!(distance >= interval[0] - tolerance);
    assert!(distance <= interval[1] + tolerance);
    // A framing operation should not zoom arbitrarily away just because
    // the far plane is distant. Do not require a single exact f32 distance.
    assert!(distance <= interval[0] + 0.01 * interval[0].max(1.0));
    let snapshot = rig;
    fit(&mut rig, bounds(case), case.direction, case.padding).unwrap();
    assert_eq!(camera_bits(rig.camera), camera_bits(snapshot.camera));
    same_shake(rig, snapshot);
    println!(
        "R67_FRAME_DESIRED case={} corners=8 homogeneous=exact depth=exact analytic_interval=checked near_tight=true target=exact direction=aligned projection=exact shake=exact repeat=exact",
        case.name
    );
}

pub fn checked_ordinary(fit: Fitter) {
    for case in [ORDINARY, CUBE, DEEP, NARROW] {
        checked_case(case, fit);
    }
}

pub fn checked_pose(fit: Fitter) {
    for case in [TRANSLATED, OBLIQUE, VERTICAL, POINT, PLANE] {
        checked_case(case, fit);
    }
}

fn reject(case: Case, direction: Vec3, padding: f32, label: &str, fit: Fitter) {
    let mut rig = rig(case);
    let before = rig;
    assert!(
        fit(&mut rig, bounds(case), direction, padding).is_err(),
        "{label}"
    );
    assert_eq!(rig, before, "{label}");
    assert_eq!(
        camera_bits(rig.camera),
        camera_bits(before.camera),
        "{label}"
    );
    same_shake(rig, before);
    println!("R67_FRAME_REJECT case={label} rejected=true camera=exact shake=exact");
}

pub fn rejected(fit: Fitter) {
    for (label, direction) in [
        ("zero-direction", Vec3::ZERO),
        ("nan-direction", Vec3::new(f32::NAN, 0.0, 1.0)),
        ("positive-inf-direction", Vec3::new(0.0, f32::INFINITY, 1.0)),
        (
            "negative-inf-direction",
            Vec3::new(0.0, 0.0, f32::NEG_INFINITY),
        ),
    ] {
        reject(ORDINARY, direction, ORDINARY.padding, label, fit);
    }
    for (label, padding) in [
        ("negative-padding", -1.0),
        ("negative-zero-padding", -0.0),
        ("zero-padding", 0.0),
        ("small-padding", 0.75),
        ("nan-padding", f32::NAN),
        ("positive-inf-padding", f32::INFINITY),
        ("negative-inf-padding", f32::NEG_INFINITY),
    ] {
        reject(ORDINARY, ORDINARY.direction, padding, label, fit);
    }
    for case in [IMPOSSIBLE_DEPTH, IMPOSSIBLE_XY] {
        let interval = oracle_interval(case);
        assert!(interval[0] > interval[1]);
        reject(case, case.direction, case.padding, case.name, fit);
    }
    let case = UNREPRESENTABLE;
    let interval = oracle_interval(case);
    assert!(interval[0] < interval[1]);
    // Every candidate eye translated along +Z within this feasible depth
    // interval rounds to the original point. The next f32 +4 exceeds far.
    let center = case.center.z;
    assert_eq!((f64::from(center) + interval[1]) as f32, center);
    let next = f32::from_bits(center.to_bits() + 1);
    assert_eq!(next - center, 4.0);
    assert!(next - center > case.far);
    reject(case, case.direction, case.padding, case.name, fit);
}

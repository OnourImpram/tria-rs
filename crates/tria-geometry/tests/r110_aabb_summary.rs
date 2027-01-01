//! R110 represented AABB summary: finite midpoint/half extent and area controls.
use tria_geometry::Aabb;
use tria_math::Vec3;

fn emit(name: &str, values: &[f32]) {
    let words = values
        .iter()
        .map(|v| {
            if v.is_nan() {
                "nan".to_owned()
            } else {
                format!("{:08x}", v.to_bits())
            }
        })
        .collect::<Vec<_>>()
        .join(" ");
    println!("R110_AABB {name} {words}");
}

fn wide_mid(a: f32, b: f32) -> f32 {
    ((f64::from(a) + f64::from(b)) * 0.5) as f32
}

fn wide_half(a: f32, b: f32) -> f32 {
    ((f64::from(b) - f64::from(a)) * 0.5) as f32
}

fn wide_area(a: Vec3, b: Vec3) -> f32 {
    let lo = a.to_array().map(f64::from);
    let hi = b.to_array().map(f64::from);
    let [x, y, z] = std::array::from_fn(|i| hi[i] - lo[i]);
    (2.0 * (x * y + y * z + z * x)) as f32
}

#[test]
fn singleton_subnormal_midpoint_remains_contained() {
    let d = f32::from_bits(1);
    let point = Vec3::new(d, -d, f32::from_bits(3));
    let normal_boundary = Vec3::splat(f32::from_bits(0x0080_0001));
    let a = Aabb::new(point, point).unwrap();
    let b = Aabb::new(normal_boundary, normal_boundary).unwrap();
    let actual = [a.center().to_array(), b.center().to_array()].concat();
    emit("singleton", &actual);
    let expected = [point.to_array(), normal_boundary.to_array()].concat();
    assert_eq!(
        actual.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
        expected.iter().map(|v| v.to_bits()).collect::<Vec<_>>()
    );
    assert!(a.contains(a.center()) && b.contains(b.center()));
    for endpoint in expected {
        assert_eq!(wide_mid(endpoint, endpoint).to_bits(), endpoint.to_bits());
    }
}

#[test]
fn represented_subnormal_half_extents() {
    let d = f32::from_bits(1);
    let three = f32::from_bits(3);
    let two = f32::from_bits(2);
    let lo = Vec3::new(-d, -three, 0.0);
    let hi = Vec3::new(d, three, two);
    let a = Aabb::new(lo, hi).unwrap();
    let b = Aabb::new(Vec3::new(d, -three, -d), Vec3::new(three, -d, three)).unwrap();
    let actual = [a.half_extents().to_array(), b.half_extents().to_array()].concat();
    emit("half", &actual);
    let expected = [1, 3, 1, 1, 1, 2];
    for (i, v) in actual.iter().enumerate() {
        assert_eq!(v.to_bits(), expected[i]);
    }
    for (i, (x, y)) in lo.to_array().into_iter().zip(hi.to_array()).enumerate() {
        assert_eq!(wide_half(x, y).to_bits(), expected[i]);
    }
    for (i, (x, y)) in b
        .min()
        .to_array()
        .into_iter()
        .zip(b.max().to_array())
        .enumerate()
    {
        assert_eq!(wide_half(x, y).to_bits(), expected[i + 3]);
    }
}

#[test]
fn extreme_finite_line_has_zero_surface_area() {
    let lo = Vec3::new(-f32::MAX, 0.0, 0.0);
    let hi = Vec3::new(f32::MAX, 0.0, 0.0);
    let actual = Aabb::new(lo, hi).unwrap().surface_area();
    emit("line", &[actual]);
    assert_eq!(wide_area(lo, hi).to_bits(), 0);
    assert_eq!(actual.to_bits(), 0);
}

#[test]
fn extreme_thin_slab_area_remains_finite() {
    let lo = Vec3::new(-f32::MAX, 0.0, 0.0);
    let hi = Vec3::new(f32::MAX, f32::from_bits(1), 0.0);
    let actual = Aabb::new(lo, hi).unwrap().surface_area();
    emit("slab", &[actual]);
    assert_eq!(wide_area(lo, hi).to_bits(), 0x35ff_ffff);
    assert_eq!(actual.to_bits(), 0x35ff_ffff);
}

#[test]
fn doubled_underflowing_face_area_remains_representable() {
    // Each of the two equal faces is exactly 2^-150; combined area is 2^-149.
    let side = f32::from_bits(0x1a00_0000);
    let lo = Vec3::ZERO;
    let hi = Vec3::new(side, side, 0.0);
    let actual = Aabb::new(lo, hi).unwrap().surface_area();
    emit("underflow_area", &[actual]);
    assert_eq!(wide_area(lo, hi).to_bits(), 1);
    assert_eq!(actual.to_bits(), 1);
}

#[test]
fn healthy_ordinary_and_negative_bounds() {
    let a = Aabb::new(Vec3::new(-2.0, 1.0, -4.0), Vec3::new(4.0, 5.0, 2.0)).unwrap();
    let b = Aabb::new(Vec3::new(-8.0, -6.0, -4.0), Vec3::new(-2.0, -2.0, -2.0)).unwrap();
    let mut words = Vec::new();
    for bounds in [a, b] {
        words.extend(bounds.center().to_array());
        words.extend(bounds.half_extents().to_array());
        words.push(bounds.surface_area());
        assert!(bounds.contains(bounds.center()));
    }
    emit("ordinary", &words);
    let expected: [f32; 14] = [
        1.0, 3.0, -1.0, 3.0, 2.0, 3.0, 168.0, -5.0, -4.0, -3.0, 3.0, 2.0, 1.0, 88.0,
    ];
    assert_eq!(
        words.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
        expected.map(f32::to_bits)
    );
}

#[test]
fn healthy_signed_zero_and_point_bounds() {
    let a = Aabb::new(Vec3::splat(-0.0), Vec3::splat(-0.0)).unwrap();
    let b = Aabb::new(Vec3::ZERO, Vec3::splat(-0.0)).unwrap();
    let c = Aabb::new(Vec3::splat(f32::MAX), Vec3::splat(f32::MAX)).unwrap();
    let mut words = Vec::new();
    for bounds in [a, b, c] {
        words.extend(bounds.center().to_array());
        words.extend(bounds.half_extents().to_array());
        words.push(bounds.surface_area());
        assert!(bounds.contains(bounds.center()));
    }
    emit("signed_zero", &words);
    let expected: [f32; 21] = [
        -0.0,
        -0.0,
        -0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        -0.0,
        -0.0,
        -0.0,
        0.0,
        f32::MAX,
        f32::MAX,
        f32::MAX,
        0.0,
        0.0,
        0.0,
        0.0,
    ];
    assert_eq!(
        words.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
        expected.map(f32::to_bits)
    );
}

#[test]
fn healthy_true_area_overflow_and_invalid_bounds() {
    let a = Aabb::new(Vec3::ZERO, Vec3::splat(f32::MAX)).unwrap();
    let b = Aabb::new(Vec3::splat(-f32::MAX), Vec3::splat(f32::MAX)).unwrap();
    let mut words = Vec::new();
    words.push(a.surface_area());
    words.extend(b.center().to_array());
    words.extend(b.half_extents().to_array());
    emit("range", &words);
    assert_eq!(wide_area(a.min(), a.max()), f32::INFINITY);
    assert_eq!(
        words.iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
        [0x7f80_0000, 0, 0, 0, 0x7f7f_ffff, 0x7f7f_ffff, 0x7f7f_ffff]
    );
    assert!(Aabb::new(Vec3::X, Vec3::ZERO).is_none());
    assert!(Aabb::new(Vec3::ZERO, Vec3::splat(f32::INFINITY)).is_none());
    assert!(Aabb::new(Vec3::splat(f32::NAN), Vec3::ZERO).is_none());
}

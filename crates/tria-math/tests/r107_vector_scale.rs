//! Scale-robust mathematical Vec2/Vec4 length and normalization regression.
use tria_math::{MathError, Vec2, Vec4};

fn pow2(exponent: i32) -> f32 {
    f32::from_bits(u32::try_from(exponent + 127).unwrap() << 23)
}

fn words<const N: usize>(a: [f32; N]) -> [u32; N] {
    a.map(f32::to_bits)
}

fn record<const N: usize>(
    name: &str,
    src: [f32; N],
    squared: f32,
    length: f32,
    checked: Result<[f32; N], MathError>,
    normalized: [f32; N],
    context: &str,
) {
    let (status, direction) = match checked {
        Ok(v) => ("OK", words(v)),
        Err(MathError::DegenerateInput { context: c }) => {
            assert_eq!(c, context);
            ("DEGENERATE", [0; N])
        }
        Err(MathError::NonFiniteInput { context: c }) => {
            assert_eq!(c, context);
            ("NONFINITE", [0; N])
        }
        Err(e) => panic!("unexpected vector error: {e:?}"),
    };
    println!(
        "R107_VECTOR {name} {:?} {} {} {status} {:?} {:?}",
        words(src),
        squared.to_bits(),
        length.to_bits(),
        direction,
        words(normalized)
    );
}

fn oracle<const N: usize>(src: [f32; N]) -> (f32, [f64; N]) {
    // Every finite f32 square, including the smallest subnormal and MAX,
    // is representable in f64. Widen before squaring, never normalize via Tria.
    let wide = src.map(f64::from);
    let len = wide.into_iter().map(|v| v * v).sum::<f64>().sqrt();
    (len as f32, wide.map(|v| v / len))
}

fn valid<const N: usize>(
    src: [f32; N],
    length: f32,
    actual: Result<[f32; N], MathError>,
    normalized: [f32; N],
) {
    let (expected_length, direction) = oracle(src);
    let correct_length = if expected_length.is_infinite() {
        length == f32::INFINITY
    } else {
        length.is_finite()
            && length > 0.0
            && length.to_bits().abs_diff(expected_length.to_bits()) <= 2
    };
    assert!(correct_length, "R107 target Euclidean length");
    let actual = actual.expect("R107 target finite nonzero direction");
    for (a, e) in actual.into_iter().zip(direction) {
        assert!(
            a.is_finite() && (f64::from(a) - e).abs() <= 3e-7,
            "R107 target normalized component"
        );
        if e == 0.0 {
            assert_eq!(a.to_bits(), (e as f32).to_bits());
        }
    }
    assert_eq!(words(actual), words(normalized));
    assert!(
        (actual
            .into_iter()
            .map(|v| f64::from(v).powi(2))
            .sum::<f64>()
            - 1.0)
            .abs()
            <= 6e-7
    );
}

fn target2(name: &str, v: Vec2) {
    let checked = v.try_normalize().map(Vec2::to_array);
    let norm = v.normalize().to_array();
    let length = v.length();
    record(
        name,
        v.to_array(),
        v.length_squared(),
        length,
        checked,
        norm,
        "Vec2::try_normalize",
    );
    assert_eq!(v.distance(Vec2::ZERO).to_bits(), length.to_bits());
    valid(v.to_array(), length, checked, norm);
}

fn target4(name: &str, v: Vec4) {
    let checked = v.try_normalize().map(Vec4::to_array);
    let norm = v.normalize().to_array();
    let length = v.length();
    record(
        name,
        v.to_array(),
        v.length_squared(),
        length,
        checked,
        norm,
        "Vec4::try_normalize",
    );
    valid(v.to_array(), length, checked, norm);
}

fn scaled2(s: f32) -> Vec2 {
    Vec2::new(-3.0 * s, 4.0 * s)
}

fn scaled4(s: f32) -> Vec4 {
    Vec4::new(-s, 2.0 * s, -2.0 * s, 4.0 * s)
}

#[test]
fn vec2_tiny_normal() {
    target2("vec2_tiny_normal", scaled2(pow2(-30)));
}
#[test]
fn vec2_subnormal_square() {
    target2("vec2_subnormal_square", scaled2(pow2(-75)));
}
#[test]
fn vec2_underflow_square() {
    target2("vec2_underflow_square", scaled2(pow2(-90)));
}
#[test]
fn vec2_subnormal_input() {
    target2("vec2_subnormal_input", scaled2(f32::from_bits(1)));
}
#[test]
fn vec2_overflow_square() {
    target2("vec2_overflow_square", scaled2(pow2(100)));
}
#[test]
fn vec2_max_axis() {
    target2("vec2_max_axis", Vec2::new(-f32::MAX, -0.0));
}
#[test]
fn vec2_true_overflow() {
    target2("vec2_true_overflow", Vec2::new(f32::MAX, -f32::MAX));
}

#[test]
fn vec4_tiny_normal() {
    target4("vec4_tiny_normal", scaled4(pow2(-30)));
}
#[test]
fn vec4_subnormal_square() {
    target4("vec4_subnormal_square", scaled4(pow2(-75)));
}
#[test]
fn vec4_underflow_square() {
    target4("vec4_underflow_square", scaled4(pow2(-90)));
}
#[test]
fn vec4_subnormal_input() {
    target4("vec4_subnormal_input", scaled4(f32::from_bits(1)));
}
#[test]
fn vec4_overflow_square() {
    target4("vec4_overflow_square", scaled4(pow2(100)));
}
#[test]
fn vec4_max_axis() {
    target4("vec4_max_axis", Vec4::new(-0.0, 0.0, -f32::MAX, -0.0));
}
#[test]
fn vec4_true_overflow() {
    target4(
        "vec4_true_overflow",
        Vec4::new(f32::MAX, -f32::MAX, f32::MAX, -f32::MAX),
    );
}

#[test]
fn vec2_angle_tiny() {
    angle("vec2_angle_tiny", Vec2::new(pow2(-90), -0.0));
}

#[test]
fn vec2_angle_huge() {
    angle("vec2_angle_huge", Vec2::new(f32::MAX, -0.0));
}

fn angle(name: &str, v: Vec2) {
    let actual = v.angle_between(v);
    let result = match actual {
        Ok(a) => format!("OK {}", a.to_bits()),
        Err(MathError::DegenerateInput { context }) => {
            assert_eq!(context, "Vec2::try_normalize");
            "DEGENERATE 0".to_owned()
        }
        Err(e) => panic!("unexpected angle error: {e:?}"),
    };
    println!("R107_ANGLE {name} {:?} {result}", words(v.to_array()));
    assert_eq!(
        actual.unwrap_or(f32::NAN).to_bits(),
        0.0_f32.to_bits(),
        "R107 target scale-invariant parallel angle"
    );
}

#[test]
fn healthy_vec2() {
    for (i, v) in [
        Vec2::new(3.0, -4.0),
        Vec2::new(-0.0, 1.0),
        Vec2::new(0.3, -0.7),
        scaled2(pow2(-17)),
        scaled2(pow2(60)),
    ]
    .into_iter()
    .enumerate()
    {
        let sq = v.x * v.x + v.y * v.y;
        let inv = 1.0 / sq.sqrt();
        let expected = [v.x * inv, v.y * inv];
        let checked = v.try_normalize().map(Vec2::to_array);
        let norm = v.normalize().to_array();
        record(
            &format!("healthy_vec2_{i}"),
            v.to_array(),
            v.length_squared(),
            v.length(),
            checked,
            norm,
            "Vec2::try_normalize",
        );
        assert_eq!(v.length_squared().to_bits(), sq.to_bits());
        assert_eq!(v.length().to_bits(), sq.sqrt().to_bits());
        assert_eq!(v.distance(Vec2::ZERO).to_bits(), sq.sqrt().to_bits());
        assert_eq!(words(checked.unwrap()), words(expected));
        assert_eq!(words(norm), words(expected));
    }
    assert_eq!(Vec2::X.angle_between(Vec2::X).unwrap().to_bits(), 0);
    assert_eq!(
        Vec2::X.angle_between(Vec2::Y).unwrap().to_bits(),
        core::f32::consts::FRAC_PI_2.to_bits()
    );
}

#[test]
fn healthy_vec4() {
    for (i, v) in [
        Vec4::new(1.0, -2.0, 2.0, -4.0),
        Vec4::new(-0.0, 0.0, -0.0, 1.0),
        Vec4::new(0.3, -0.7, 0.2, -0.1),
        scaled4(pow2(-17)),
        scaled4(pow2(60)),
    ]
    .into_iter()
    .enumerate()
    {
        let sq = v.x * v.x + v.y * v.y + v.z * v.z + v.w * v.w;
        let inv = 1.0 / sq.sqrt();
        let expected = [v.x * inv, v.y * inv, v.z * inv, v.w * inv];
        let checked = v.try_normalize().map(Vec4::to_array);
        let norm = v.normalize().to_array();
        record(
            &format!("healthy_vec4_{i}"),
            v.to_array(),
            v.length_squared(),
            v.length(),
            checked,
            norm,
            "Vec4::try_normalize",
        );
        assert_eq!(v.length_squared().to_bits(), sq.to_bits());
        assert_eq!(v.length().to_bits(), sq.sqrt().to_bits());
        assert_eq!(words(checked.unwrap()), words(expected));
        assert_eq!(words(norm), words(expected));
    }
}

#[test]
fn invalid_vec2() {
    for (i, v) in [
        Vec2::new(-0.0, 0.0),
        Vec2::new(f32::NAN, 1.0),
        Vec2::new(0.0, f32::INFINITY),
        Vec2::new(f32::NEG_INFINITY, 1.0),
    ]
    .into_iter()
    .enumerate()
    {
        let context = "Vec2::try_normalize";
        let expect = if i == 0 {
            MathError::DegenerateInput { context }
        } else {
            MathError::NonFiniteInput { context }
        };
        let checked = v.try_normalize();
        record(
            &format!("invalid_vec2_{i}"),
            v.to_array(),
            v.length_squared(),
            v.length(),
            checked.map(Vec2::to_array),
            v.normalize().to_array(),
            context,
        );
        assert_eq!(checked, Err(expect));
        assert_eq!(words(v.normalize().to_array()), [0; 2]);
        assert_eq!(v.angle_between(Vec2::X), Err(expect));
    }
}

#[test]
fn invalid_vec4() {
    for (i, v) in [
        Vec4::new(-0.0, 0.0, -0.0, 0.0),
        Vec4::new(f32::NAN, 1.0, 0.0, 0.0),
        Vec4::new(0.0, f32::INFINITY, 0.0, 0.0),
        Vec4::new(0.0, 0.0, f32::NEG_INFINITY, 1.0),
        Vec4::new(0.0, 0.0, 1.0, f32::NAN),
    ]
    .into_iter()
    .enumerate()
    {
        let context = "Vec4::try_normalize";
        let expect = if i == 0 {
            MathError::DegenerateInput { context }
        } else {
            MathError::NonFiniteInput { context }
        };
        let checked = v.try_normalize();
        record(
            &format!("invalid_vec4_{i}"),
            v.to_array(),
            v.length_squared(),
            v.length(),
            checked.map(Vec4::to_array),
            v.normalize().to_array(),
            context,
        );
        assert_eq!(checked, Err(expect));
        assert_eq!(words(v.normalize().to_array()), [0; 4]);
    }
}

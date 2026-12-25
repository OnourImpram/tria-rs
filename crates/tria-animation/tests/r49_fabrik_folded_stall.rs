//! Additional FABRIK stagnation case: the first sweep folds the chain.
use tria_animation::solve_fabrik;
use tria_math::Vec3;

fn axis(index: usize, sign: f32) -> Vec3 {
    let mut components = [0.0; 3];
    components[index] = sign;
    Vec3::from_array(components)
}

fn length(a: Vec3, b: Vec3) -> f64 {
    let a = a.to_array().map(f64::from);
    let b = b.to_array().map(f64::from);
    a.into_iter()
        .zip(b)
        .map(|(x, y)| (x - y).powi(2))
        .sum::<f64>()
        .sqrt()
}

#[test]
fn axial_inner_target_recovers_after_folded_stagnation() {
    let mut faults = Vec::new();
    for upper in [1.0_f32, 2.0] {
        for index in 0..3 {
            for sign in [-1.0_f32, 1.0] {
                for root in [Vec3::ZERO, Vec3::new(32.0, -64.0, 8.0)] {
                    let dir = axis(index, sign);
                    let initial = [root, root + dir * upper, root + dir * (upper + 1.0)];
                    let target = root + dir * (upper - 0.5);
                    let folded = [root, initial[1], root + dir * (upper - 1.0)];
                    // With one allowed sweep there has not yet been an exact
                    // stagnant pass. Preserve this legacy iteration budget.
                    let mut one = initial;
                    solve_fabrik(&mut one, target, 1, 1.0e-5);
                    assert_eq!(one, folded);
                    let mut two = initial;
                    solve_fabrik(&mut two, target, 2, 1.0e-5);
                    let mut long = initial;
                    solve_fabrik(&mut long, target, 64, 1.0e-5);
                    let guard = [two, long].into_iter().all(|points| {
                        points.iter().all(|p| p.is_finite())
                            && points[0] == root
                            && (length(points[1], points[0]) - f64::from(upper)).abs() <= 5.0e-5
                            && (length(points[2], points[1]) - 1.0).abs() <= 5.0e-5
                    });
                    let error = length(two[2], target);
                    let long_error = length(long[2], target);
                    let matched = error <= 5.0e-5 && long_error <= 5.0e-5 && two == long;
                    let label = format!(
                        "a={upper}/axis={index}/sign={sign}/offset={}",
                        root != Vec3::ZERO
                    );
                    println!(
                        "R49_FABRIK_FOLDED_ROW {label} guard={guard} one=true match={matched} short={error:.12e} long={long_error:.12e}"
                    );
                    assert!(guard, "R49_FABRIK_FOLDED_GUARD {label}");
                    if !matched {
                        faults.push(label);
                    }
                }
            }
        }
    }
    println!(
        "R49_FABRIK_FOLDED_COMPLETE rows=24 mismatches={}",
        faults.len()
    );
    assert!(faults.is_empty(), "R49_FABRIK_FOLDED_TARGET {faults:?}");
}

//! Regression for straight two-segment FABRIK chains dragged inward.
use tria_animation::{apply_fabrik_to_scene, solve_fabrik};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, Scene};

const TOL: f64 = 5.0e-5;

#[derive(Clone, Copy, Debug)]
enum Mode {
    Direct,
    Independent,
    Hierarchy,
}

#[derive(Clone, Copy, Debug)]
enum Case {
    Inward,
    Already,
    Beyond,
    OffAxis,
    Folded,
    BelowMinimum,
}

fn vec64(v: Vec3) -> [f64; 3] {
    v.to_array().map(f64::from)
}

fn delta(a: Vec3, b: Vec3) -> [f64; 3] {
    let a = vec64(a);
    let b = vec64(b);
    std::array::from_fn(|i| a[i] - b[i])
}

fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}

fn norm(a: [f64; 3]) -> f64 {
    dot(a, a).sqrt()
}

fn distance(a: Vec3, b: Vec3) -> f64 {
    norm(delta(a, b))
}

fn axis(index: usize, sign: f32) -> Vec3 {
    let mut a = [0.0; 3];
    a[index] = sign;
    Vec3::from_array(a)
}

fn solve(
    mode: Mode,
    initial: [Vec3; 3],
    target: Vec3,
    iterations: usize,
) -> ([Vec3; 3], [Vec3; 3]) {
    if matches!(mode, Mode::Direct) {
        let mut result = initial;
        solve_fabrik(&mut result, target, iterations, 1.0e-5);
        return (result, result);
    }

    let mut scene = Scene::new();
    let mut chain = Vec::new();
    let hierarchy = matches!(mode, Mode::Hierarchy);
    for (i, &position) in initial.iter().enumerate() {
        let mut node = Node::new(format!("joint-{i}"));
        let local = if hierarchy && i > 0 {
            position - initial[i - 1]
        } else {
            position
        };
        node.transform_mut().set_translation(local);
        let id = if hierarchy && i > 0 {
            scene.add_child(chain[i - 1], node).unwrap()
        } else {
            scene.add_root(node).unwrap()
        };
        assert_eq!(
            scene
                .world_matrix(id)
                .unwrap()
                .transform_point(Vec3::ZERO)
                .unwrap(),
            position
        );
        chain.push(id);
    }
    let result: [Vec3; 3] = apply_fabrik_to_scene(&mut scene, &chain, target, iterations, 1.0e-5)
        .unwrap()
        .try_into()
        .unwrap();
    let actual = std::array::from_fn(|i| {
        let transform = scene.node(chain[i]).unwrap().transform();
        assert_eq!(transform.scale(), Vec3::ONE);
        if hierarchy && i > 0 {
            assert_eq!(transform.translation(), initial[i] - initial[i - 1]);
        }
        if !hierarchy {
            assert_eq!(transform.rotation(), Quat::IDENTITY);
        }
        scene
            .world_matrix(chain[i])
            .unwrap()
            .transform_point(Vec3::ZERO)
            .unwrap()
    });
    (result, actual)
}

fn exercise(cases: &[Case]) -> Vec<String> {
    let mut failures = Vec::new();
    let mut count = 0;
    for &case in cases {
        for mode in [Mode::Direct, Mode::Independent, Mode::Hierarchy] {
            for upper in [1.0_f32, 2.0] {
                if matches!(case, Case::BelowMinimum) && upper == 1.0 {
                    continue;
                }
                let lower = 1.0_f32;
                for direction in 0..3 {
                    for sign in [-1.0_f32, 1.0] {
                        for offset in [Vec3::ZERO, Vec3::new(32.0, -64.0, 8.0)] {
                            let along = axis(direction, sign);
                            let perpendicular = axis((direction + 1) % 3, 1.0);
                            let initial = [
                                offset,
                                offset + along * upper,
                                offset + along * (upper + lower),
                            ];
                            let target = match case {
                                Case::Inward => offset + along * (upper + lower - 0.5),
                                Case::Already => initial[2],
                                Case::Beyond => offset + along * (upper + lower + 0.5),
                                Case::OffAxis => offset + along * upper + perpendicular * lower,
                                Case::Folded => offset + along * (upper - lower),
                                Case::BelowMinimum => offset + along * (upper - lower - 0.5),
                            };
                            let expected_tip = match case {
                                Case::Beyond | Case::Already => initial[2],
                                Case::BelowMinimum => offset + along * (upper - lower),
                                _ => target,
                            };
                            let (solution, actual) = solve(mode, initial, target, 64);
                            let root_error = distance(actual[0], initial[0]);
                            let length_error = (distance(actual[1], actual[0]) - f64::from(upper))
                                .abs()
                                .max((distance(actual[2], actual[1]) - f64::from(lower)).abs());
                            let solution_error = actual
                                .into_iter()
                                .zip(solution)
                                .map(|(a, b)| distance(a, b))
                                .fold(0.0, f64::max);
                            let end_error = distance(actual[2], expected_tip);
                            let extra_iterations_error = if matches!(case, Case::Inward) {
                                let (_, again) = solve(mode, initial, target, 1200);
                                distance(again[2], target)
                            } else {
                                end_error
                            };
                            let (projection_error, radial_error) = if matches!(case, Case::Inward) {
                                // Independent triangle oracle for the full circle of valid elbows.
                                // No assumption about the arbitrary bend plane or quaternion sign.
                                let a = f64::from(upper);
                                let b = f64::from(lower);
                                let d = distance(target, offset);
                                assert!((a - b).abs() < d && d < a + b);
                                let projection = (a * a + d * d - b * b) / (2.0 * d);
                                let radial = (a * a - projection * projection).sqrt();
                                assert!(radial > 0.5);
                                let elbow = delta(actual[1], offset);
                                let direction = vec64(along);
                                let actual_projection = dot(elbow, direction);
                                let actual_radial = norm(std::array::from_fn(|i| {
                                    elbow[i] - actual_projection * direction[i]
                                }));
                                (
                                    (actual_projection - projection).abs(),
                                    (actual_radial - radial).abs(),
                                )
                            } else {
                                (0.0, 0.0)
                            };
                            let finite = actual.iter().chain(&solution).all(|p| p.is_finite());
                            let valid = finite
                                && root_error <= TOL
                                && length_error <= TOL
                                && solution_error <= TOL;
                            let matched = end_error <= TOL
                                && extra_iterations_error <= TOL
                                && projection_error <= TOL
                                && radial_error <= TOL;
                            let label = format!(
                                "{case:?}/{mode:?}/a={upper}/axis={direction}/sign={sign}/offset={}",
                                offset != Vec3::ZERO
                            );
                            println!(
                                "R49_FABRIK_ROW {label} guard={valid} match={matched} root={root_error:.12e} length={length_error:.12e} applied={solution_error:.12e} end={end_error:.12e} long={extra_iterations_error:.12e} projection={projection_error:.12e} radial={radial_error:.12e}"
                            );
                            assert!(valid, "R49_FABRIK_GUARD_FAILURE {label}");
                            if !matched {
                                failures.push(label);
                            }
                            count += 1;
                        }
                    }
                }
            }
        }
    }
    println!(
        "R49_FABRIK_COMPLETE rows={count} mismatches={}",
        failures.len()
    );
    failures
}

#[test]
fn straight_two_segment_chain_reaches_interior_axial_target() {
    let failures = exercise(&[Case::Inward]);
    assert!(
        failures.is_empty(),
        "R49_FABRIK_STRAIGHT_TARGET {failures:?}"
    );
}

#[test]
fn existing_reached_unreachable_and_off_axis_controls() {
    let failures = exercise(&[
        Case::Already,
        Case::Beyond,
        Case::OffAxis,
        Case::Folded,
        Case::BelowMinimum,
    ]);
    assert!(failures.is_empty(), "R49_FABRIK_CONTROL {failures:?}");
}

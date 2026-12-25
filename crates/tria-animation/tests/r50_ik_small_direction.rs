//! R50: small, nonzero solved bone rotations must reach the authored hierarchy.
use tria_animation::{
    apply_fabrik_to_scene, apply_two_bone_ik_to_scene, solve_fabrik, solve_two_bone_ik,
};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene};

const TOL: f64 = 5.0e-5;

#[derive(Clone, Copy, Debug)]
enum Case {
    Near,
    NearOpposite,
    Aligned,
    Opposite,
    General,
    GeneralOpposite,
}
impl Case {
    fn rotation(self, turn: f64) -> (f64, f64) {
        match self {
            Self::Aligned => (1.0, 0.0),
            Self::Opposite => (-1.0, 0.0),
            Self::Near | Self::NearOpposite | Self::General | Self::GeneralOpposite => {
                let theta = if matches!(self, Self::Near | Self::NearOpposite) {
                    1.0 / 1024.0_f64
                } else {
                    0.125_f64
                };
                let cosine = if matches!(self, Self::NearOpposite | Self::GeneralOpposite) {
                    -theta.cos()
                } else {
                    theta.cos()
                };
                (cosine, turn * theta.sin())
            }
        }
    }
    fn exact(self) -> bool {
        matches!(self, Self::Aligned | Self::Opposite)
    }
}

fn axis(index: usize, sign: f32) -> Vec3 {
    let mut a = [0.0; 3];
    a[index] = sign;
    Vec3::from_array(a)
}
fn distance(a: Vec3, b: Vec3) -> f64 {
    a.to_array()
        .into_iter()
        .zip(b.to_array())
        .map(|(x, y)| (f64::from(x) - f64::from(y)).powi(2))
        .sum::<f64>()
        .sqrt()
}
fn world_position(scene: &Scene, id: NodeId) -> Vec3 {
    scene
        .world_matrix(id)
        .unwrap()
        .transform_point(Vec3::ZERO)
        .unwrap()
}

fn posed_point(root: Vec3, a: Vec3, u: f64, b: Vec3, v: f64) -> Vec3 {
    // Independent widened rotation/scaling of the authored cardinal basis.
    let r = root.to_array().map(f64::from);
    let a = a.to_array().map(f64::from);
    let b = b.to_array().map(f64::from);
    Vec3::from_array(std::array::from_fn(|i| (r[i] + a[i] * u + b[i] * v) as f32))
}

fn make<const N: usize>(initial: [Vec3; N], hierarchy: bool) -> (Scene, Vec<NodeId>, NodeId) {
    let mut scene = Scene::new();
    let unrelated = scene.add_root(Node::new("unrelated")).unwrap();
    let mut chain = Vec::new();
    for (i, &position) in initial.iter().enumerate() {
        let mut node = Node::new(format!("joint{i}"));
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
        assert_eq!(world_position(&scene, id), position);
        chain.push(id);
    }
    (scene, chain, unrelated)
}

fn actual<const N: usize>(
    scene: &Scene,
    chain: &[NodeId],
    initial: [Vec3; N],
    hierarchy: bool,
    unrelated: NodeId,
) -> [Vec3; N] {
    assert_eq!(world_position(scene, unrelated), Vec3::ZERO);
    std::array::from_fn(|i| {
        let tr = scene.node(chain[i]).unwrap().transform();
        assert_eq!(tr.scale(), Vec3::ONE);
        if hierarchy && i > 0 {
            assert_eq!(tr.translation(), initial[i] - initial[i - 1]);
        }
        if !hierarchy {
            assert_eq!(tr.rotation(), Quat::IDENTITY);
        }
        world_position(scene, chain[i])
    })
}

fn max_error<const N: usize>(a: [Vec3; N], b: [Vec3; N]) -> f64 {
    a.into_iter()
        .zip(b)
        .map(|(x, y)| distance(x, y))
        .fold(0.0, f64::max)
}
fn length_error<const N: usize>(a: [Vec3; N], initial: [Vec3; N]) -> f64 {
    (1..N)
        .map(|i| (distance(a[i], a[i - 1]) - distance(initial[i], initial[i - 1])).abs())
        .fold(0.0, f64::max)
}

#[test]
fn scene_fabrik_one_link_retains_small_nonzero_orientation_changes() {
    let mut faults = Vec::new();
    let mut rows = 0;
    for case in [
        Case::Near,
        Case::NearOpposite,
        Case::Aligned,
        Case::Opposite,
        Case::General,
        Case::GeneralOpposite,
    ] {
        for hierarchy in [false, true] {
            for length in [1.0_f32, 4.0] {
                for i in 0..3 {
                    for sign in [-1.0_f32, 1.0] {
                        for turn in [-1.0_f64, 1.0] {
                            if turn < 0.0 && case.exact() {
                                continue;
                            }
                            for root in [Vec3::ZERO, Vec3::new(32.0, -64.0, 8.0)] {
                                let u = axis(i, sign);
                                let v = axis((i + 1) % 3, 1.0);
                                let initial = [root, root + u * length];
                                let (c, s) = case.rotation(turn);
                                let target = posed_point(
                                    root,
                                    u,
                                    c * f64::from(length),
                                    v,
                                    s * f64::from(length),
                                );
                                let expected = [root, target];
                                let mut solved = initial;
                                solve_fabrik(&mut solved, target, 64, 1e-5);
                                let (mut scene, chain, unrelated) = make(initial, hierarchy);
                                let result: [Vec3; 2] =
                                    apply_fabrik_to_scene(&mut scene, &chain, target, 64, 1e-5)
                                        .unwrap()
                                        .try_into()
                                        .unwrap();
                                let applied = actual(&scene, &chain, initial, hierarchy, unrelated);
                                let oracle_error = max_error(solved, expected);
                                let solver_error = max_error(result, solved);
                                let application_error = max_error(applied, result);
                                let target_error = max_error(applied, expected);
                                let links = length_error(applied, initial);
                                let valid = solved
                                    .iter()
                                    .chain(&result)
                                    .chain(&applied)
                                    .all(|v| v.is_finite())
                                    && applied[0] == root
                                    && oracle_error <= TOL
                                    && solver_error == 0.0
                                    && links <= TOL;
                                let matched = application_error <= TOL && target_error <= TOL;
                                let label = format!(
                                    "{case:?}/hier={hierarchy}/length={length}/axis={i}/sign={sign}/turn={turn}/offset={}",
                                    root != Vec3::ZERO
                                );
                                println!(
                                    "R50_IK_ONE_ROW {label} guard={valid} match={matched} oracle={oracle_error:.12e} solver={solver_error:.12e} applied={application_error:.12e} target={target_error:.12e} length_error={links:.12e}"
                                );
                                assert!(valid, "R50_IK_ONE_GUARD {label}");
                                if !matched {
                                    faults.push(label);
                                }
                                rows += 1;
                            }
                        }
                    }
                }
            }
        }
    }
    println!(
        "R50_IK_ONE_COMPLETE rows={rows} mismatches={}",
        faults.len()
    );
    assert!(faults.is_empty(), "R50_IK_ONE_TARGET {faults:?}");
}

#[test]
fn scene_two_bone_analytic_pose_matches_solved_small_nonzero_orientation_changes() {
    let mut faults = Vec::new();
    let mut rows = 0;
    for case in [
        Case::Near,
        Case::NearOpposite,
        Case::Aligned,
        Case::Opposite,
        Case::General,
        Case::GeneralOpposite,
    ] {
        for hierarchy in [false, true] {
            for i in [0, 2] {
                for turn in [-1.0_f64, 1.0] {
                    if turn < 0.0 && case.exact() {
                        continue;
                    }
                    let root = Vec3::new(8.0, -16.0, 4.0);
                    let u = axis(i, 1.0);
                    let v = axis((i + 1) % 3, 1.0);
                    let initial = [root, root + u, root + u + v];
                    let (c, s) = case.rotation(turn);
                    let elbow = posed_point(root, u, c, v, s);
                    let target = posed_point(root, u, c - s, v, s + c);
                    let pole = posed_point(root, u, 2.0 * c, v, 2.0 * s);
                    let expected = [root, elbow, target];
                    let direct = solve_two_bone_ik(root, 1.0, 1.0, target, pole);
                    let solved = [root, direct.mid_pos, direct.end_pos];
                    let (mut scene, chain, unrelated) = make(initial, hierarchy);
                    let result = apply_two_bone_ik_to_scene(
                        &mut scene, chain[0], chain[1], chain[2], target, pole,
                    )
                    .unwrap();
                    let returned = [root, result.mid_pos, result.end_pos];
                    let applied = actual(&scene, &chain, initial, hierarchy, unrelated);
                    let oracle_error = max_error(solved, expected);
                    let solver_error = max_error(returned, solved);
                    let application_error = max_error(applied, returned);
                    let target_error = max_error(applied, expected);
                    let links = length_error(applied, initial);
                    let valid = direct.reached
                        && result.reached
                        && solved
                            .iter()
                            .chain(&returned)
                            .chain(&applied)
                            .all(|p| p.is_finite())
                        && applied[0] == root
                        && oracle_error <= TOL
                        && solver_error == 0.0
                        && links <= TOL;
                    let matched = application_error <= TOL && target_error <= TOL;
                    let label = format!("{case:?}/hier={hierarchy}/axis={i}/turn={turn}");
                    println!(
                        "R50_IK_TWO_ROW {label} guard={valid} match={matched} oracle={oracle_error:.12e} solver={solver_error:.12e} applied={application_error:.12e} target={target_error:.12e} length_error={links:.12e}"
                    );
                    assert!(valid, "R50_IK_TWO_GUARD {label}");
                    if !matched {
                        faults.push(label);
                    }
                    rows += 1;
                }
            }
        }
    }
    println!(
        "R50_IK_TWO_COMPLETE rows={rows} mismatches={}",
        faults.len()
    );
    assert!(faults.is_empty(), "R50_IK_TWO_TARGET {faults:?}");
}

//! Authored signed-scale IK: an independent cardinal rig oracle, not a
//! general nonuniform-parent or sheared-chain solver claim.
use tria_animation::{
    apply_fabrik_to_scene, apply_two_bone_ik_to_scene, solve_fabrik, solve_two_bone_ik,
};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, NodeId, Scene, Transform};

const TOL: f32 = 8e-5;
const PARENT_SIGNS: [Vec3; 6] = [
    Vec3::ONE,
    Vec3::new(-1., 1., 1.),
    Vec3::new(1., -1., 1.),
    Vec3::new(1., 1., -1.),
    Vec3::new(-1., -1., -1.),
    Vec3::new(-1., -1., 1.),
];
const BONE_SCALES: [Vec3; 7] = [
    Vec3::ONE,
    Vec3::new(2., 1., 0.5),
    Vec3::new(-1., 1., 1.),
    Vec3::new(1., -1., 1.),
    Vec3::new(1., 1., -1.),
    Vec3::new(-1., -1., 1.),
    Vec3::new(2., -1., 0.5),
];
fn cardinal_z(v: Vec3, n: usize) -> Vec3 {
    match n % 4 {
        0 => v,
        1 => Vec3::new(-v.y, v.x, v.z),
        2 => Vec3::new(-v.x, -v.y, v.z),
        _ => Vec3::new(v.y, -v.x, v.z),
    }
}
fn rotation_z(n: usize) -> Quat {
    Quat::from_axis_angle(Vec3::Z, n as f32 * std::f32::consts::FRAC_PI_2).unwrap()
}
fn node(name: &str, local: Transform) -> Node {
    let mut n = Node::new(name);
    *n.transform_mut() = local;
    n
}
fn at(scene: &Scene, id: NodeId) -> Vec3 {
    scene
        .world_matrix(id)
        .unwrap()
        .transform_point(Vec3::ZERO)
        .unwrap()
}
fn signed(v: Vec3) -> bool {
    v.x < 0. || v.y < 0. || v.z < 0.
}
fn near(a: Vec3, b: Vec3) -> f32 {
    (a - b).length()
}

#[test]
fn mirrored_one_bone_fabrik_preserves_authored_scale_and_pose() {
    let mut faults = 0;
    for (parent_id, signs) in PARENT_SIGNS.into_iter().enumerate() {
        for (size_id, parent_size) in [1., 2.].into_iter().enumerate() {
            let parent_scale = signs * parent_size;
            for (pturn, translation) in [(0, Vec3::ZERO), (1, Vec3::new(8., -4., 2.))] {
                let bone_t = Vec3::new(0.25, -0.5, 0.75);
                let parent_map = |v: Vec3| cardinal_z(v.component_mul(parent_scale), pturn);
                let root_expected = translation + parent_map(bone_t);
                for (bone_id, scale) in BONE_SCALES.into_iter().enumerate() {
                    for bturn in [0, 1] {
                        for (axis, offset) in [Vec3::X, Vec3::Y].into_iter().enumerate() {
                            for turn in [0, 1] {
                                let mut scene = Scene::new();
                                let pl =
                                    Transform::new(translation, rotation_z(pturn), parent_scale);
                                let p = scene.add_root(node("parent", pl)).unwrap();
                                let bl = Transform::new(bone_t, rotation_z(bturn), scale);
                                let bone = scene.add_child(p, node("bone", bl)).unwrap();
                                let el = Transform::new(offset, Quat::IDENTITY, Vec3::ONE);
                                let end = scene.add_child(bone, node("end", el)).unwrap();
                                let initial = [at(&scene, bone), at(&scene, end)];
                                let scaled = offset.component_mul(scale);
                                let initial_expected =
                                    root_expected + parent_map(cardinal_z(scaled, bturn));
                                let want =
                                    root_expected + parent_map(cardinal_z(scaled, bturn + turn));
                                let length = scaled.length() * parent_size;
                                let key = format!(
                                    "p={parent_id} size={size_id} pr={pturn} b={bone_id} br={bturn} axis={axis} turn={turn}"
                                );
                                assert!(
                                    near(initial[0], root_expected) < TOL
                                        && near(initial[1], initial_expected) < TOL,
                                    "initial oracle {key}"
                                );
                                let mut direct = initial;
                                solve_fabrik(&mut direct, want, 24, 1e-6);
                                assert!(
                                    near(direct[0], root_expected) < TOL
                                        && near(direct[1], want) < TOL
                                        && ((direct[1] - direct[0]).length() - length).abs() < TOL,
                                    "direct geometry {key}: {direct:?}"
                                );
                                let solved =
                                    apply_fabrik_to_scene(&mut scene, &[bone, end], want, 24, 1e-6)
                                        .unwrap();
                                assert_eq!(solved, direct);
                                assert_eq!(*scene.node(p).unwrap().transform(), pl);
                                assert_eq!(*scene.node(end).unwrap().transform(), el);
                                let after = scene.node(bone).unwrap().transform();
                                assert_eq!(after.scale(), scale);
                                assert_eq!(after.translation(), bone_t);
                                assert!(
                                    near(at(&scene, bone), root_expected) < TOL
                                        && ((at(&scene, end) - at(&scene, bone)).length() - length)
                                            .abs()
                                            < TOL,
                                    "root/length {key}"
                                );
                                let world = scene.world_matrix(bone).unwrap();
                                let mut basis_err = 0.0_f32;
                                for v in [Vec3::X, Vec3::Y, Vec3::Z] {
                                    let want_basis = parent_map(cardinal_z(
                                        v.component_mul(scale),
                                        bturn + turn,
                                    ));
                                    basis_err =
                                        basis_err.max(near(world.transform_vector(v), want_basis));
                                }
                                let end_err = near(at(&scene, end), want);
                                let passed = end_err < TOL && basis_err < TOL;
                                if !passed {
                                    assert!(
                                        signed(signs) || signed(scale),
                                        "positive control failed {key}"
                                    );
                                    faults += 1;
                                }
                                println!(
                                    "R53_MIRROR_ONE {key} valid=true passed={passed} end={end_err:.9e} basis={basis_err:.9e}"
                                );
                            }
                        }
                    }
                }
            }
        }
    }
    assert_eq!(
        faults, 0,
        "R53 signed-scale hierarchical FABRIK pose mismatch"
    );
}

#[test]
fn mirrored_two_bone_analytic_ik_reaches_independent_elbow_and_target() {
    let mut faults = 0;
    for (parent_id, signs) in PARENT_SIGNS.into_iter().enumerate() {
        for (size_id, parent_size) in [1., 2.].into_iter().enumerate() {
            for (pturn, translation) in [(0, Vec3::ZERO), (1, Vec3::new(8., -4., 2.))] {
                let parent_scale = signs * parent_size;
                let parent_map = |v: Vec3| cardinal_z(v.component_mul(parent_scale), pturn);
                for (rb, root_scale) in [Vec3::ONE, Vec3::new(1., -1., 1.), Vec3::new(-1., -1., 1.)]
                    .into_iter()
                    .enumerate()
                {
                    for (mb, mid_scale) in
                        [Vec3::ONE, Vec3::new(1., 1., -1.)].into_iter().enumerate()
                    {
                        let mut scene = Scene::new();
                        let pl = Transform::new(translation, rotation_z(pturn), parent_scale);
                        let p = scene.add_root(node("parent", pl)).unwrap();
                        let rl = Transform::new(Vec3::ZERO, Quat::IDENTITY, root_scale);
                        let root = scene.add_child(p, node("root", rl)).unwrap();
                        let ml = Transform::new(Vec3::X, Quat::IDENTITY, mid_scale);
                        let mid = scene.add_child(root, node("mid", ml)).unwrap();
                        let el = Transform::new(Vec3::X, Quat::IDENTITY, Vec3::ONE);
                        let end = scene.add_child(mid, node("end", el)).unwrap();
                        let root_expected = translation;
                        let mid_expected = translation + parent_map(Vec3::Y);
                        let target = translation + parent_map(Vec3::X + Vec3::Y);
                        let pole = translation + parent_map(Vec3::Y * 2.);
                        let key =
                            format!("p={parent_id} size={size_id} pr={pturn} rb={rb} mb={mb}");
                        let [a, b, c] = [at(&scene, root), at(&scene, mid), at(&scene, end)];
                        assert!(
                            near(a, root_expected) < TOL
                                && ((b - a).length() - parent_size).abs() < TOL
                                && ((c - b).length() - parent_size).abs() < TOL,
                            "initial lengths {key}"
                        );
                        let direct =
                            solve_two_bone_ik(a, (b - a).length(), (c - b).length(), target, pole);
                        assert!(
                            direct.reached
                                && near(direct.mid_pos, mid_expected) < TOL
                                && near(direct.end_pos, target) < TOL,
                            "direct analytic {key}: {direct:?}"
                        );
                        let solved =
                            apply_two_bone_ik_to_scene(&mut scene, root, mid, end, target, pole)
                                .unwrap();
                        assert_eq!(solved, direct);
                        assert_eq!(*scene.node(p).unwrap().transform(), pl);
                        assert_eq!(*scene.node(end).unwrap().transform(), el);
                        for (id, old) in [(root, rl), (mid, ml)] {
                            let local = scene.node(id).unwrap().transform();
                            assert_eq!(local.scale(), old.scale());
                            assert_eq!(local.translation(), old.translation());
                        }
                        let [aa, bb, cc] = [at(&scene, root), at(&scene, mid), at(&scene, end)];
                        assert!(
                            near(aa, root_expected) < TOL
                                && ((bb - aa).length() - parent_size).abs() < TOL
                                && ((cc - bb).length() - parent_size).abs() < TOL,
                            "root/length {key}"
                        );
                        let mid_err = near(bb, mid_expected);
                        let end_err = near(cc, target);
                        let passed = mid_err < TOL && end_err < TOL;
                        if !passed {
                            assert!(
                                signed(signs) || signed(root_scale) || signed(mid_scale),
                                "positive control failed {key}"
                            );
                            faults += 1;
                        }
                        println!(
                            "R53_MIRROR_TWO {key} valid=true passed={passed} mid={mid_err:.9e} end={end_err:.9e}"
                        );
                    }
                }
            }
        }
    }
    assert_eq!(
        faults, 0,
        "R53 signed-scale two-bone analytic IK pose mismatch"
    );
}

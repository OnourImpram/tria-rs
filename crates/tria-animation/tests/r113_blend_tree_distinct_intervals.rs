//! R113 finite distinct blend-tree intervals retain authored key and scene-pose semantics.
use tria_animation::{AnimationError, BlendTree1D, Clip, Interpolation, Mixer, Playback, Track};
use tria_math::Vec3;
use tria_scene::{Node, Scene};

fn words(weights: &[(usize, f32)]) -> String {
    weights
        .iter()
        .map(|(i, w)| {
            if w.is_finite() {
                format!("{i}:{:08x}", w.to_bits())
            } else {
                format!("{i}:nonfinite")
            }
        })
        .collect::<Vec<_>>()
        .join(" ")
}

fn pose(tree: &BlendTree1D, parameter: f32) -> Result<f32, AnimationError> {
    let mut scene = Scene::new();
    let id = scene.add_root(Node::new("R113 blend target")).unwrap();
    let clip = |name, x| {
        Clip::new(
            name,
            vec![
                Track::translation(
                    id,
                    vec![0.0],
                    vec![Vec3::new(x, 0.0, 0.0)],
                    Interpolation::Linear,
                )
                .unwrap(),
            ],
        )
        .unwrap()
    };
    let c0 = clip("zero", 0.0);
    let c1 = clip("four", 4.0);
    let c2 = clip("eight", 8.0);
    let mixer = Mixer::new(&scene, &[&c0, &c1, &c2]).unwrap();
    let result = tree.sample_scene(
        &mut scene,
        &mixer,
        &[&c0, &c1, &c2],
        parameter,
        0.0,
        Playback::Once,
    );
    let position = scene.node(id).unwrap().transform().translation();
    assert_eq!((position.y, position.z), (0.0, 0.0));
    if result.is_err() {
        assert_eq!(position.x, 0.0, "failed blend is atomic");
    }
    result.map(|()| position.x)
}

fn pose_word(result: Result<f32, AnimationError>) -> String {
    match result {
        Ok(x) => format!("{:08x}", x.to_bits()),
        Err(e) => format!("{e:?}"),
    }
}

#[test]
fn close_distinct_interval_and_authored_key() {
    let key = f32::from_bits(0x3480_0000); // 2^-22
    let tree = BlendTree1D::new(vec![(1.0, 2), (key, 1), (0.0, 0)]);
    let mut correct = true;
    for (label, parameter, expected, expected_pose) in [
        ("mid", key * 0.5, [(0, 0.5), (1, 0.5)], 2.0),
        ("key", key, [(0, 0.0), (1, 1.0)], 4.0),
    ] {
        let weights = tree.evaluate(parameter);
        let actual_pose = pose(&tree, parameter);
        println!(
            "R113_BLEND narrow {label} {} pose={}",
            words(&weights),
            pose_word(actual_pose)
        );
        correct &= weights == expected && actual_pose == Ok(expected_pose);
    }
    // Right neighbor already belongs to the second interval; it must not
    // jump from a wrong value at the exact internal authored threshold.
    let after = f32::from_bits(key.to_bits() + 1);
    let weights = tree.evaluate(after);
    assert_eq!(weights[0].0, 1);
    assert_eq!(weights[1].0, 2);
    assert_eq!(pose(&tree, after), Ok(4.0));
    println!(
        "R113_BLEND narrow after pose={}",
        pose_word(pose(&tree, after))
    );
    assert!(correct, "R113_BLEND_DISTINCT_NARROW_REQUIRED");
}

#[test]
fn wide_finite_interval_does_not_erase_or_reject_weights() {
    let limit = f32::MAX;
    let tree = BlendTree1D::new(vec![(-limit, 0), (limit, 1)]);
    let mut correct = true;
    for (label, parameter, expected, expected_pose) in [
        ("quarter", -limit * 0.5, [(0, 0.75), (1, 0.25)], 1.0),
        ("mid", 0.0, [(0, 0.5), (1, 0.5)], 2.0),
        ("threequarter", limit * 0.5, [(0, 0.25), (1, 0.75)], 3.0),
    ] {
        let weights = tree.evaluate(parameter);
        let actual_pose = pose(&tree, parameter);
        println!(
            "R113_BLEND wide {label} {} pose={}",
            words(&weights),
            pose_word(actual_pose)
        );
        correct &= weights == expected && actual_pose == Ok(expected_pose);
    }
    assert!(correct, "R113_BLEND_DISTINCT_WIDE_REQUIRED");
}

#[test]
fn ordinary_sorted_endpoints_and_clip_pose_control() {
    let tree = BlendTree1D::new(vec![(6.0, 2), (2.0, 1), (0.0, 0)]);
    for (parameter, expected, x) in [
        (1.0, [(0, 0.5), (1, 0.5)], 2.0),
        (2.0, [(0, 0.0), (1, 1.0)], 4.0),
        (3.0, [(1, 0.75), (2, 0.25)], 5.0),
    ] {
        assert_eq!(tree.evaluate(parameter), expected);
        assert_eq!(pose(&tree, parameter), Ok(x));
    }
    assert_eq!(tree.evaluate(-1.0), vec![(0, 1.0)]);
    assert_eq!(tree.evaluate(0.0), vec![(0, 1.0)]);
    assert_eq!(tree.evaluate(6.0), vec![(2, 1.0)]);
    assert_eq!(tree.evaluate(7.0), vec![(2, 1.0)]);
    assert_eq!(pose(&tree, -1.0), Ok(0.0));
    assert_eq!(pose(&tree, 7.0), Ok(8.0));
    println!("R113_BLEND ordinary OK 3 pairs 4 holds 5 poses");
}

#[test]
fn duplicate_single_empty_and_invalid_clip_control() {
    let tree = BlendTree1D::new(vec![(0.0, 0), (1.0, 1), (1.0, 2), (2.0, 0)]);
    assert_eq!(tree.evaluate(1.0), vec![(0, 0.0), (1, 1.0)]);
    assert_eq!(tree.evaluate(1.5), vec![(2, 0.5), (0, 0.5)]);
    assert_eq!(pose(&tree, 1.0), Ok(4.0));
    assert_eq!(
        BlendTree1D::new(vec![(0.0, 1)]).evaluate(4.0),
        vec![(1, 1.0)]
    );
    assert!(BlendTree1D::new(vec![]).evaluate(0.0).is_empty());
    assert_eq!(
        pose(&BlendTree1D::new(vec![(1.0, 3)]), 0.0),
        Err(AnimationError::InvalidWeight)
    );
    println!("R113_BLEND controls OK duplicate single empty invalid-clip");
}

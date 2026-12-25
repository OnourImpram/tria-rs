//! R56 legacy witness: individual operations are correctly transactional, not the caller's loop.
mod r56_support;
use r56_support::{local_bits, near_matrix, shear, shear_dot, snapshot};
use tria_scene::SceneError;

#[test]
fn legacy_sequential_reparent_reports_shear_after_first_move() {
    for reverse in [false, true] {
        let mut f = shear();
        let independent = shear_dot(&f.scene, f.bad);
        let before = snapshot(&f.scene);
        let revision = f.scene.revision();
        let good_world = f.scene.world_matrix(f.good).unwrap();
        let child_world = f.scene.world_matrix(f.good_child).unwrap();
        let bad_world = f.scene.world_matrix(f.bad).unwrap();
        let bad_child_world = f.scene.world_matrix(f.bad_child).unwrap();
        let bad_local = local_bits(f.scene.node(f.bad).unwrap().transform());
        let order = if reverse {
            [f.bad, f.good]
        } else {
            [f.good, f.bad]
        };
        let outcome = order
            .into_iter()
            .try_for_each(|id| f.scene.reparent_preserving_world(id, Some(f.parent)));
        assert_eq!(outcome, Err(SceneError::InvalidTransform));
        assert_eq!(f.scene.node(f.bad).unwrap().parent(), None);
        assert_eq!(f.scene.node(f.bad_child).unwrap().parent(), Some(f.bad));
        assert_eq!(
            local_bits(f.scene.node(f.bad).unwrap().transform()),
            bad_local
        );
        assert_eq!(f.scene.world_matrix(f.bad).unwrap(), bad_world);
        assert_eq!(f.scene.world_matrix(f.bad_child).unwrap(), bad_child_world);
        near_matrix(f.scene.world_matrix(f.good).unwrap(), good_world);
        near_matrix(f.scene.world_matrix(f.good_child).unwrap(), child_world);
        if reverse {
            assert_eq!(snapshot(&f.scene), before);
            assert_eq!(f.scene.revision(), revision);
            assert_eq!(f.scene.node(f.parent).unwrap().children(), &[f.existing]);
        } else {
            assert_ne!(snapshot(&f.scene), before);
            assert_ne!(f.scene.revision(), revision);
            assert_eq!(f.scene.node(f.good).unwrap().parent(), Some(f.parent));
            assert_eq!(
                f.scene.node(f.parent).unwrap().children(),
                &[f.existing, f.good]
            );
        }
        println!(
            "R56_LEGACY reverse={reverse} normalized_shear={independent:.6} error=InvalidTransform partial={}",
            !reverse
        );
    }
}

#[test]
fn legacy_single_finite_reconstruction_precision_limits_are_observable() {
    use r56_support::precision_case;
    for child_amplification in [false, true] {
        let mut f = precision_case(child_amplification);
        let old = f.scene.world_matrix(f.selected).unwrap();
        let first = f.scene.world_matrix(f.first).unwrap();
        let child = f.descendant.map(|id| f.scene.world_matrix(id).unwrap());
        f.scene
            .reparent_preserving_world(f.selected, Some(f.destination))
            .unwrap();
        let new = f.scene.world_matrix(f.selected).unwrap();
        assert_eq!(f.scene.world_matrix(f.first).unwrap(), first);
        if let Some(id) = f.descendant {
            let old_child = child.unwrap();
            let new_child = f.scene.world_matrix(id).unwrap();
            near_matrix(old, new);
            let delta = old
                .elements
                .into_iter()
                .zip(new.elements)
                .map(|(a, b)| (a - b).abs())
                .fold(0.0, f32::max);
            assert!(delta > 0. && delta < 2e-5);
            assert_eq!(old_child.elements[12], 0.);
            assert_eq!(new_child.elements[12], -0.0625);
            println!(
                "R56_LEGACY_PRECISION kind=descendant old_x=0 new_x=-0.0625 finite=true root_within_tolerance=true"
            );
        } else {
            assert_eq!(old.elements[12], 1.);
            assert_eq!(new.elements[12], 0.);
            println!("R56_LEGACY_PRECISION kind=root old_x=1 new_x=0 finite=true");
        }
        assert_eq!(
            f.scene.node(f.selected).unwrap().parent(),
            Some(f.destination)
        );
    }
}

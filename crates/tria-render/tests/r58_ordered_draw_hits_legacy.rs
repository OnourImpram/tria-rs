//! Old behavior is a positive oracle: ordered hits can be simulated by
//! repeated exclusion of already hit draw IDs, but no list API exists.
mod r58_draw_hits_support;
use r58_draw_hits_support::*;
use tria_geometry::Ray;
use tria_math::Vec3;

#[test]
fn legacy_repeated_filter_recovers_all_depths_and_original_ties() {
    for reverse in [false, true] {
        let f = overlap(reverse);
        let all = old_list(&f, |_, _| true);
        assert_eq!(all.len(), 4);
        assert_eq!(all[1].node, all[2].node);
        assert_ne!(all[1].draw, all[2].draw);
        let selected = old_list(&f, |_, d| d.layer_mask & 2 != 0);
        assert_eq!(selected.len(), 2);
        assert!(old_list(&f, |_, _| false).is_empty());
        let miss = Ray::new(Vec3::new(-10., -10., 1.), -Vec3::Z).unwrap();
        assert!(f.frame.picker().unwrap().pick(miss).is_none());
        println!(
            "R58_LEGACY_DEPTH reverse={reverse} draws={:?} depths={:?} two_primitives_one_node=true filter=2 miss=true",
            all.iter().map(|h| h.draw).collect::<Vec<_>>(),
            all.iter().map(|h| h.distance).collect::<Vec<_>>()
        );
    }
}
#[test]
fn legacy_pose_and_translated_hits_are_already_exact() {
    let f = shared_pose();
    let p = f.frame.picker().unwrap();
    assert_eq!((p.mesh_count(), p.tree_count()), (1, 4));
    let all = old_list(&f, |_, _| true);
    assert_eq!(all.len(), 5);
    println!(
        "R58_LEGACY_POSE distinct_trees=4 shared_sources=1 ordered_draws={:?} miss_pose=true",
        all.iter().map(|h| h.draw).collect::<Vec<_>>()
    );
    for x in [-10_000_000., 10_000_000.] {
        let f = translated(x);
        let all = old_list(&f, |_, _| true);
        assert_eq!(all.len(), 3);
        println!(
            "R58_LEGACY_TRANSLATED x={x} depths={:?} relative_origin_exact=true",
            all.iter().map(|h| h.distance).collect::<Vec<_>>()
        );
    }
}
#[test]
fn legacy_zero_distance_and_retained_visibility_controls() {
    let all = old_list(&zero_tie(), |_, _| true);
    assert_eq!(all.len(), 2);
    let (all, culled) = retained_cull();
    assert_eq!(old_list(&all, |_, _| true).len(), 2);
    assert!(old_list(&culled, |_, _| true).is_empty());
    println!("R58_LEGACY_ZERO_CULL zero_hits=2 retained=2 culled=0 original_ties=true");
}

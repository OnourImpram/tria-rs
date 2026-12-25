//! R58 list query: one nearest geometric triangle per retained accepted draw.
mod r58_draw_hits_support;
use r58_draw_hits_support::*;
use tria_geometry::Ray;
use tria_math::Vec3;

#[test]
fn depth_list_retains_draw_identity_ties_and_original_geometric_filter() {
    for reverse in [false, true] {
        let f = overlap(reverse);
        let picker = f.frame.picker().unwrap();
        let before = f.frame.draws.iter().map(|d| d.node).collect::<Vec<_>>();
        let all = picker.pick_draw_hits(f.ray);
        assert_eq!(all, old_list(&f, |_, _| true));
        assert_eq!(all, f.expected);
        assert_eq!(all.first().copied(), picker.pick(f.ray));
        assert_eq!(all[1].node, all[2].node);
        assert_ne!(all[1].draw, all[2].draw);
        let tie = picker.pick_draw_hits_filtered(f.ray, |_, d| d.layer_mask & 2 != 0);
        assert_eq!(tie, old_list(&f, |_, d| d.layer_mask & 2 != 0));
        assert_eq!(tie.len(), 2);
        let no_front =
            picker.pick_draw_hits_filtered(f.ray, |i, d| i != all[0].draw && d.layer_mask & 1 == 0);
        assert_eq!(no_front, all[1..]);
        assert_eq!(
            no_front.first().copied(),
            picker.pick_filtered(f.ray, |i, d| i != all[0].draw && d.layer_mask & 1 == 0)
        );
        assert!(
            picker
                .pick_draw_hits_filtered(f.ray, |_, _| false)
                .is_empty()
        );
        let miss = Ray::new(Vec3::new(-10., -10., 1.), -Vec3::Z).unwrap();
        assert!(picker.pick_draw_hits(miss).is_empty());
        assert_eq!(picker.pick_draw_hits(f.ray), all);
        assert_eq!(
            f.frame.draws.iter().map(|d| d.node).collect::<Vec<_>>(),
            before
        );
        println!(
            "R58_DEPTH reverse={reverse} draws={:?} distances={:?} source_ids=true per_draw_not_node=true alpha_independent=true layer_filter=2 behind_nontriangle_miss=true",
            all.iter().map(|h| h.draw).collect::<Vec<_>>(),
            all.iter().map(|h| h.distance).collect::<Vec<_>>()
        );
    }
}
#[test]
fn shared_current_pose_lists_remain_independent_under_repeated_filters() {
    let f = shared_pose();
    let picker = f.frame.picker().unwrap();
    let before = (picker.mesh_count(), picker.tree_count());
    assert_eq!(before, (1, 4));
    let all = picker.pick_draw_hits(f.ray);
    assert_eq!(all, f.expected);
    assert_eq!(all, old_list(&f, |_, _| true));
    let select = |i: usize, _: &tria_render::Draw| i == 3 || i == 4 || i == 5;
    assert_eq!(
        picker.pick_draw_hits_filtered(f.ray, select),
        old_list(&f, select)
    );
    assert_eq!(picker.pick_draw_hits_filtered(f.ray, select).len(), 2);
    assert_eq!(picker.pick_draw_hits(f.ray), all);
    assert_eq!(before, (picker.mesh_count(), picker.tree_count()));
    println!(
        "R58_POSE draws={:?} pose_trees=4 shared_meshes=1 morph_skin_original_uv=true far_miss=true repeated_filters_exact=true",
        all.iter().map(|h| h.draw).collect::<Vec<_>>()
    );
}
#[test]
fn translated_nonuniform_draws_retain_relative_origin_and_precise_existing_hits() {
    for x in [-10_000_000., 10_000_000.] {
        let f = translated(x);
        let p = f.frame.picker().unwrap();
        let all = p.pick_draw_hits(f.ray);
        assert_eq!(all, f.expected);
        assert_eq!(all, old_list(&f, |_, _| true));
        assert_eq!(all.first().copied(), p.pick(f.ray));
        assert_eq!(p.pick_draw_hits_filtered(f.ray, |i, _| i != 1), all[1..]);
        println!(
            "R58_TRANSLATED x={x} draws={:?} depths={:?} original_uv_position_exact=true",
            all.iter().map(|h| h.draw).collect::<Vec<_>>(),
            all.iter().map(|h| h.distance).collect::<Vec<_>>()
        );
    }
}
#[test]
fn numeric_zero_ties_and_empty_culled_frame_are_stable() {
    let f = zero_tie();
    let p = f.frame.picker().unwrap();
    let all = p.pick_draw_hits(f.ray);
    assert_eq!(all, f.expected);
    assert_eq!(all, old_list(&f, |_, _| true));
    assert_eq!(all.first().copied(), p.pick(f.ray));
    assert_eq!(all.len(), 2);
    let (retained, culled) = retained_cull();
    let p = retained.frame.picker().unwrap();
    assert_eq!(
        p.pick_draw_hits(retained.ray),
        old_list(&retained, |_, _| true)
    );
    assert_eq!(p.pick_draw_hits(retained.ray).len(), 2);
    let p = culled.frame.picker().unwrap();
    assert!(p.pick_draw_hits(culled.ray).is_empty());
    assert!(
        p.pick_draw_hits_filtered(culled.ray, |_, _| true)
            .is_empty()
    );
    println!(
        "R58_ZERO_CULL zero_hits=2 original_index_tie=true retained=2 omitted=0 empty_list=true"
    );
}

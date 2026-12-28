//! Genuine ordinary scalar-coat charts and independent scalar-material controls.
mod r84_clearcoat_map_support;
use r84_clearcoat_map_support as s;
use s::Case;
use tria_render::FrameError;

#[test]
fn r84_legacy_clearcoat_scalar_and_baked_controls() {
    for worker in [1, 4] {
        for case in s::CASES {
            let chart = s::chart(case);
            assert_eq!(chart.sources[0].rgba().len(), 16);
            assert_eq!(chart.sources[1].rgba().len(), 16);
            assert!(chart.requests.iter().all(|r| {
                r.index < chart.frame.draws.len()
                    && r.amount.iter().chain(r.roughness.iter()).all(|map| {
                        assert!(map.transform.rotation.is_finite());
                        assert!(
                            !map.complementary
                                || chart.frame.draws[r.index]
                                    .mesh
                                    .secondary_sampling_uv()
                                    .is_some()
                        );
                        map.source < chart.sources.len()
                    })
            }));
            let old = s::ordinary(&chart.frame, worker);
            s::check(&old, case, false);
            s::exact(&old, &s::ordinary(&chart.frame, 1));
            if case == Case::Both {
                assert_eq!(chart.requests[0].index, 1);
                assert_eq!(
                    chart
                        .frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(old.pixels()[20 * 64 + 20], [56, 56, 56, 255]);
            }
            let label = format!("legacy-{}", s::name(case));
            s::record(&label, worker, &old);
            println!("R84_COAT_LEGACY case={label} workers={worker} attachments=exact");
            if s::has_baked_reference(case) {
                let wanted = s::ordinary(&s::baked_reference(case), worker);
                s::check(&wanted, case, true);
                s::exact_depth(&old, &wanted);
                if s::unchanged_case(case) {
                    s::exact(&old, &wanted);
                } else {
                    assert_ne!(old.pixels(), wanted.pixels(), "{}", s::name(case));
                }
                let label = format!("legacy-baked-{}", s::name(case));
                s::record(&label, worker, &wanted);
                println!("R84_COAT_LEGACY case={label} workers={worker} attachments=exact");
            }
        }
        let mut bad = s::chart(Case::Both).frame;
        bad.eye.x = f32::NAN;
        let mut target = s::sentinel();
        assert_eq!(
            target.render_with_workers(&bad, worker).unwrap_err(),
            FrameError::InvalidCamera
        );
        s::unchanged(&target);
        s::record("legacy-invalid-camera", worker, &target);
        println!("R84_COAT_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact");
    }
    println!("R84_COAT_LEGACY_TERMINAL cases=25 baked=23 images=98 raw_buffers=196");
}

//! Actual healthy diagnostics and independent baked normals; no proposed API imported.
mod r82_object_normal_support;
use r82_object_normal_support as s;
use s::Case;
use tria_render::FrameError;

#[test]
fn r82_legacy_object_normal_authoring_and_ordinary_controls() {
    for worker in [1, 4] {
        for case in s::CASES {
            let chart = s::chart(case);
            assert_eq!(chart.source.rgba().len(), 16);
            assert_eq!(chart.requests.is_empty(), case == Case::PriorTangent);
            let old = s::ordinary(&chart.frame, worker);
            s::check(&old, case, false);
            s::exact(&old, &s::ordinary(&chart.frame, 1));
            if case == Case::Identity {
                assert_eq!(chart.requests[0].index, 1);
                assert_eq!(
                    chart
                        .frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
            }
            if case == Case::PairReversed {
                assert_eq!(
                    chart.requests.iter().map(|r| r.index).collect::<Vec<_>>(),
                    [2, 1]
                );
            }
            let label = format!("legacy-{}", s::name(case));
            s::record(&label, worker, &old);
            println!("R82_OBJECT_LEGACY case={label} workers={worker} attachments=exact");
            if s::has_baked_reference(case) {
                let reference = s::ordinary(&s::baked_reference(case), worker);
                s::check(&reference, case, true);
                let label = format!("legacy-baked-{}", s::name(case));
                s::record(&label, worker, &reference);
                println!("R82_OBJECT_LEGACY case={label} workers={worker} attachments=exact");
            }
        }
        let mut bad = s::chart(Case::Identity).frame;
        bad.eye.x = f32::NAN;
        let mut target = s::sentinel();
        assert_eq!(
            target.render_with_workers(&bad, worker).unwrap_err(),
            FrameError::InvalidCamera
        );
        s::unchanged(&target);
        s::record("legacy-invalid-camera", worker, &target);
        println!("R82_OBJECT_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact");
    }
    println!("R82_OBJECT_LEGACY_TERMINAL cases=24 baked=19 images=88 raw_buffers=176");
}

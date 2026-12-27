//! Actual legacy lighting/normal diagnostic and independent baked controls.
mod r79_bump_map_support;
use r79_bump_map_support as s;
use s::Case;
use tria_render::FrameError;

#[test]
fn r79_legacy_ordinary_surface_and_baked_normals() {
    for worker in [1, 4] {
        for case in s::CASES {
            let chart = s::chart(case);
            assert_eq!(chart.source.rgba().len(), 32 * 32 * 4);
            assert_eq!(chart.requests.is_empty(), case == Case::PriorNormal);
            let fb = s::ordinary(&chart.frame, worker);
            s::check(&fb, case, false);
            if case == Case::XClamp {
                assert_eq!(chart.requests[0].index, 1);
                assert_eq!(
                    chart
                        .frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.25))
                );
                s::exact(&fb, &s::ordinary(&chart.frame, 1));
            }
            if case == Case::PairReversed {
                assert_eq!(
                    chart.requests.iter().map(|r| r.index).collect::<Vec<_>>(),
                    [2, 1]
                );
            }
            let name = format!("legacy-{}", s::name(case));
            s::record(&name, worker, &fb);
            println!("R79_BUMP_LEGACY case={name} workers={worker} attachments=exact");
        }
        for case in [Case::LitZ, Case::LitX] {
            let reference = s::ordinary(&s::baked_reference(case), worker);
            s::check(&reference, case, true);
            let name = format!("legacy-baked-{}", s::name(case));
            s::record(&name, worker, &reference);
            println!("R79_BUMP_LEGACY case={name} workers={worker} attachments=exact");
        }
        let mut bad = s::chart(Case::XClamp).frame;
        bad.eye.x = f32::NAN;
        let mut target = s::sentinel();
        assert_eq!(
            target.render_with_workers(&bad, worker).unwrap_err(),
            FrameError::InvalidCamera
        );
        s::unchanged(&target);
        s::record("legacy-invalid-camera", worker, &target);
        println!("R79_BUMP_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact");
        println!("R79_BUMP_LEGACY_DENIAL workers={worker} typed=InvalidCamera atomic=exact");
    }
    println!("R79_BUMP_LEGACY_TERMINAL images=52 raw_buffers=104");
}

//! Old actual ordinary Toon and independent baked unlit references.
mod r83_toon_gradient_support;
use r83_toon_gradient_support as s;
use s::Case;
use tria_render::FrameError;

#[test]
fn r83_legacy_toon_gradient_authoring_and_ordinary_controls() {
    for worker in [1, 4] {
        for case in s::CASES {
            let chart = s::chart(case);
            assert_eq!(chart.sources[0].height(), 1);
            assert_eq!(
                chart.sources[0].uses_secondary_uv(),
                case == Case::SourceView
            );
            assert!(
                chart
                    .requests
                    .iter()
                    .all(|&(d, t)| d < chart.frame.draws.len() && t < chart.sources.len())
            );
            let old = s::ordinary(&chart.frame, worker);
            let wanted = s::ordinary(&s::baked_reference(case), worker);
            s::check(&old, case, false);
            s::check(&wanted, case, true);
            s::exact_depth(&old, &wanted);
            s::exact(&old, &s::ordinary(&chart.frame, 1));
            if matches!(case, Case::Hidden | Case::NoLights) {
                s::exact(&old, &wanted);
            } else {
                assert_ne!(old.pixels(), wanted.pixels(), "{}", s::name(case));
            }
            if case == Case::Ramp {
                assert_eq!(chart.sources[0].rgba()[0], 32);
                assert_eq!(
                    chart
                        .frame
                        .pick_pixel([8, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(old.pixels()[20 * 64 + 8], [0, 0, 0, 255]);
                assert_eq!(wanted.pixels()[20 * 64 + 8], [99, 71, 50, 255]);
            }
            if case == Case::Reversed {
                assert_eq!(chart.requests, [(4, 1), (3, 0), (2, 1), (1, 0)]);
            }
            for (kind, target) in [("legacy", &old), ("legacy-baked", &wanted)] {
                let label = format!("{kind}-{}", s::name(case));
                s::record(&label, worker, target);
                println!("R83_TOON_LEGACY case={label} workers={worker} attachments=exact");
            }
        }
        let mut bad = s::chart(Case::Ramp).frame;
        bad.eye.x = f32::NAN;
        let mut target = s::sentinel();
        assert_eq!(
            target.render_with_workers(&bad, worker).unwrap_err(),
            FrameError::InvalidCamera
        );
        s::unchanged(&target);
        s::record("legacy-invalid-camera", worker, &target);
        println!("R83_TOON_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact");
    }
    println!("R83_TOON_LEGACY_TERMINAL cases=25 baked=25 images=102 raw_buffers=204");
}

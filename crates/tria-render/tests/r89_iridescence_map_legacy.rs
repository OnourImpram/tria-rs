//! Genuine old scalar iridescence and independently authored baked-material controls.
mod r89_iridescence_map_support;
use r89_iridescence_map_support as s;
use s::Case;
use tria_render::{FrameError, Texture};

#[test]
fn r89_legacy_iridescence_scalar_and_baked_controls() {
    for (w, h, len) in [(0, 1, 0), (1, 0, 0), (2, 2, 15), (2, 2, 17)] {
        assert_eq!(
            Texture::new(w, h, vec![0; len]).unwrap_err(),
            FrameError::InvalidTexture
        );
    }
    let c = s::chart(Case::RetainedComplement);
    let mut mesh = (*c.frame.draws[1].mesh).clone();
    let prior = mesh.source_uv0().unwrap().to_vec();
    assert!(mesh.set_source_uv0(Some(vec![[0.; 2]; 3])).is_err());
    assert!(mesh.set_source_uv0(Some(vec![[0., f32::NAN]; 4])).is_err());
    assert_eq!(mesh.source_uv0(), Some(prior.as_slice()));
    for worker in [1, 4] {
        for case in s::CASES {
            let chart = s::chart(case);
            assert!(
                chart
                    .sources
                    .iter()
                    .all(|t| t.rgba().len() == 4 * (t.width() * t.height()) as usize)
            );
            assert!(chart.requests.iter().all(|r| {
                assert!(r.range[0] <= r.range[1]);
                r.index < chart.frame.draws.len()
                    && r.intensity.iter().chain(r.thickness.iter()).all(|m| {
                        assert!(m.transform.rotation.is_finite());
                        assert!(
                            !m.complementary
                                || chart.frame.draws[r.index]
                                    .mesh
                                    .secondary_sampling_uv()
                                    .is_some()
                        );
                        m.source < chart.sources.len()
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
                        .pick_pixel([12, 24], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(old.pixels()[24 * 64 + 12], [45, 113, 90, 255]);
            }
            if case == Case::NegativeZeroThickness {
                assert_eq!(old.pixels()[24 * 64 + 12], [120, 120, 120, 255]);
            }
            let label = format!("legacy-{}", s::name(case));
            s::record(&label, worker, &old);
            println!("R89_IRIDESCENCE_LEGACY case={label} workers={worker} attachments=exact");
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
                println!("R89_IRIDESCENCE_LEGACY case={label} workers={worker} attachments=exact");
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
        println!(
            "R89_IRIDESCENCE_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact"
        );
    }
    println!(
        "R89_IRIDESCENCE_LEGACY_TERMINAL cases=35 baked=33 images=138 raw_buffers=276 constructors=4 uv=2"
    );
}

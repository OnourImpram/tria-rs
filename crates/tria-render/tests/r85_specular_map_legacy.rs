//! Genuine ordinary scalar-specular charts and independent scalar-material controls.
mod r85_specular_map_support;
use r85_specular_map_support as s;
use s::Case;
use tria_render::{CompressedFormat, CompressedMip, FrameError, Texture};

#[test]
fn r85_legacy_specular_scalar_and_baked_controls() {
    // Malformed public inputs are denied before they could be bound as textures.
    for (w, h, len) in [
        (0, 1, 0),
        (1, 0, 0),
        (2, 2, 15),
        (2, 2, 17),
        (u32::MAX, u32::MAX, 0),
        (64 * 1024 * 1024 + 1, 1, 0),
    ] {
        assert_eq!(
            Texture::new(w, h, vec![0; len]).unwrap_err(),
            FrameError::InvalidTexture
        );
    }
    let block = |width, height, len| CompressedMip {
        width,
        height,
        data: vec![0; len],
    };
    for (w, h, mips) in [
        (4, 4, vec![block(4, 4, 15)]),
        (3, 4, vec![block(3, 4, 16)]),
        (4, 4, vec![block(4, 4, 16), block(1, 2, 16)]),
        (4, 4, Vec::new()),
    ] {
        assert_eq!(
            Texture::from_compressed(w, h, CompressedFormat::Bc7RgbaUnorm, mips).unwrap_err(),
            FrameError::InvalidTexture
        );
    }
    let c = s::chart(Case::RetainedComplement);
    let mut mesh = (*c.frame.draws[1].mesh).clone();
    let uv1 = mesh.uv1().unwrap().to_vec();
    let retained = mesh.source_uv0().unwrap().to_vec();
    assert!(mesh.set_uv1(Some(vec![[0., 0.]; 3])).is_err());
    assert!(mesh.set_uv1(Some(vec![[f32::NAN, 0.]; 4])).is_err());
    assert!(mesh.set_source_uv0(Some(vec![[0., 0.]; 3])).is_err());
    assert!(mesh.set_source_uv0(Some(vec![[0., f32::NAN]; 4])).is_err());
    assert_eq!(mesh.uv1(), Some(uv1.as_slice()));
    assert_eq!(mesh.source_uv0(), Some(retained.as_slice()));
    let neg = s::chart(Case::NegativeTiny);
    let tiny = -1. / 1073741824.;
    assert_eq!(neg.sources[0].sample([tiny, 0.25])[3], 1.);
    assert_eq!(neg.sources[0].sample([-0., 0.25])[3], 64. / 255.);
    assert_eq!(
        neg.sources[1].sample([tiny, 0.25]),
        neg.sources[1].sample([0., 0.25])
    );
    for worker in [1, 4] {
        for case in s::CASES {
            let chart = s::chart(case);
            assert_eq!(chart.sources[0].rgba().len(), 24);
            assert_eq!(chart.sources[1].rgba().len(), 24);
            assert!(chart.requests.iter().all(|r| {
                r.index < chart.frame.draws.len()
                    && r.intensity.iter().chain(r.color.iter()).all(|map| {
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
                        .pick_pixel([12, 24], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(old.pixels()[24 * 64 + 12], [80, 56, 39, 255]);
            }
            let label = format!("legacy-{}", s::name(case));
            s::record(&label, worker, &old);
            println!("R85_SPECULAR_LEGACY case={label} workers={worker} attachments=exact");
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
                println!("R85_SPECULAR_LEGACY case={label} workers={worker} attachments=exact");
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
            "R85_SPECULAR_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact"
        );
    }
    println!(
        "R85_SPECULAR_LEGACY_TERMINAL cases=32 baked=30 images=126 raw_buffers=252 constructors=10 uv=4 sampler=3"
    );
}

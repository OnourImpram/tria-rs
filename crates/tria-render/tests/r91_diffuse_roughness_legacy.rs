//! Genuine old Physical diffuse behavior and independent authored full-color references.
mod r91_diffuse_roughness_support;
use r91_diffuse_roughness_support as s;
use s::Case;
use tria_render::{FrameError, Texture};

#[test]
fn r91_legacy_diffuse_and_independent_baked_controls() {
    for (w, h, n) in [(0, 1, 0), (1, 0, 0), (2, 2, 15), (2, 2, 17)] {
        assert_eq!(
            Texture::new(w, h, vec![0; n]).unwrap_err(),
            FrameError::InvalidTexture
        );
    }
    let c = s::chart(Case::RetainedComplement);
    let mut mesh = (*c.frame.draws[1].mesh).clone();
    let before = mesh.source_uv0().unwrap().to_vec();
    assert!(mesh.set_source_uv0(Some(vec![[0.; 2]; 3])).is_err());
    assert!(mesh.set_source_uv0(Some(vec![[0., f32::NAN]; 4])).is_err());
    assert_eq!(mesh.source_uv0(), Some(before.as_slice()));
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            assert_eq!(
                c.source.rgba().len(),
                4 * (c.source.width() * c.source.height()) as usize
            );
            assert!(c.requests.iter().all(|r| {
                (0.0..=1.0).contains(&r.roughness)
                    && r.index < c.frame.draws.len()
                    && r.map.is_none_or(|m| {
                        m.transform.rotation.is_finite()
                            && (!m.complementary
                                || c.frame.draws[r.index]
                                    .mesh
                                    .secondary_sampling_uv()
                                    .is_some())
                    })
            }));
            let old = s::ordinary(&c.frame, w);
            s::check(&old, case, false);
            s::exact(&old, &s::ordinary(&c.frame, 1));
            if case == Case::Chart {
                assert_eq!(c.requests[0].index, 1);
                assert_eq!(
                    c.frame
                        .pick_pixel([12, 24], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(old.pixels()[24 * 64 + 12], [177, 128, 92, 255]);
            }
            let label = format!("legacy-{}", s::name(case));
            s::record(&label, w, &old);
            println!("R91_DIFFUSE_ROUGHNESS_LEGACY case={label} workers={w} attachments=exact");
            if s::has_baked(case) {
                let baked = s::ordinary(&s::baked(case), w);
                s::check(&baked, case, true);
                s::exact_depth(&old, &baked);
                assert_eq!(old.pixels() == baked.pixels(), s::unchanged_case(case));
                let label = format!("legacy-baked-{}", s::name(case));
                s::record(&label, w, &baked);
                println!("R91_DIFFUSE_ROUGHNESS_LEGACY case={label} workers={w} attachments=exact");
            }
        }
        let standard = s::ordinary(&s::standard_zero(), w);
        s::check(&standard, Case::ScalarZero, true);
        s::record("legacy-standard-lambert", w, &standard);
        println!(
            "R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-standard-lambert workers={w} attachments=exact"
        );
        let ibl = s::ordinary(&s::ibl_frame(), w);
        s::exact(&ibl, &s::ordinary(&s::ibl_frame(), 1));
        assert_ne!(
            ibl.pixels(),
            s::ordinary(&s::chart(Case::Chart).frame, w).pixels()
        );
        s::record("legacy-ordinary-ibl", w, &ibl);
        println!(
            "R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-ordinary-ibl workers={w} attachments=exact"
        );
        let mut bad = s::chart(Case::Chart).frame;
        bad.eye.x = f32::NAN;
        let mut t = s::sentinel();
        assert_eq!(
            t.render_with_workers(&bad, w).unwrap_err(),
            FrameError::InvalidCamera
        );
        s::unchanged(&t);
        s::record("legacy-invalid-camera", w, &t);
        println!(
            "R91_DIFFUSE_ROUGHNESS_LEGACY case=legacy-invalid-camera workers={w} attachments=exact"
        );
    }
    println!(
        "R91_DIFFUSE_ROUGHNESS_LEGACY_TERMINAL cases=36 baked=34 changed=31 neutral=5 controls=3 constructors=4 uv=2 raw_buffers=292"
    );
}

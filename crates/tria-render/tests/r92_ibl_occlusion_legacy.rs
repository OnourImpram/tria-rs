//! Genuine old scalar IBL AO and independent authored baked references.
mod r92_ibl_occlusion_support;
use r92_ibl_occlusion_support as s;
use tria_render::{FrameError, Texture};

#[test]
fn r92_legacy_scalar_ibl_occlusion_and_baked_controls() {
    for (w, h, n) in [(0, 1, 0), (1, 0, 0), (2, 2, 15), (2, 2, 17)] {
        assert_eq!(
            Texture::new(w, h, vec![0; n]).unwrap_err(),
            FrameError::InvalidTexture
        );
    }
    let c = s::chart("retained-complement");
    let mut mesh = (*c.frame.draws[1].mesh).clone();
    let before = mesh.source_uv0().unwrap().to_vec();
    assert!(mesh.set_source_uv0(Some(vec![[0.; 2]; 3])).is_err());
    assert_eq!(mesh.source_uv0(), Some(before.as_slice()));
    for w in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            assert!(c.ordinals.iter().all(|&i| i < c.frame.draws.len()));
            let old = s::ordinary(&c.frame, w);
            s::check(&old, case, false);
            s::exact(&old, &s::ordinary(&c.frame, 1));
            if case == "diffuse-quarter" {
                assert_eq!(old.pixels()[24 * 64 + 12], [98, 53, 14, 255]);
            }
            if case == "spec-grazing-smooth" {
                assert_eq!(old.pixels()[24 * 64 + 12], [99, 99, 90, 255]);
            }
            let n = format!("legacy-{case}");
            s::record(&n, w, &old);
            println!("R92_IBL_OCCLUSION_LEGACY case={n} workers={w} attachments=exact");
            if !s::perspective(case) {
                let baked = s::ordinary(&s::baked(case), w);
                s::check(&baked, case, true);
                s::exact_depth(&old, &baked);
                assert_eq!(old.pixels() != baked.pixels(), s::changed(case));
                let n = format!("legacy-baked-{case}");
                s::record(&n, w, &baked);
                println!("R92_IBL_OCCLUSION_LEGACY case={n} workers={w} attachments=exact");
            }
            if let Some(frame) = s::physical_baked(case) {
                let baked = s::ordinary(&frame, w);
                s::check(&baked, case, true);
                s::exact_depth(&old, &baked);
                assert_ne!(old.pixels(), baked.pixels());
                let n = format!("legacy-physical-baked-{case}");
                s::record(&n, w, &baked);
                println!("R92_IBL_OCCLUSION_LEGACY case={n} workers={w} attachments=exact");
            }
        }
        let no = s::ordinary(&s::no_ibl(), w);
        s::exact(&no, &s::ordinary(&s::no_ibl(), 1));
        s::record("legacy-no-ibl", w, &no);
        println!("R92_IBL_OCCLUSION_LEGACY case=legacy-no-ibl workers={w} attachments=exact");
        let mut bad = s::chart("diffuse-chart").frame;
        bad.eye.x = f32::NAN;
        let mut t = s::sentinel();
        assert_eq!(
            t.render_with_workers(&bad, w).unwrap_err(),
            FrameError::InvalidCamera
        );
        s::unchanged(&t);
        s::record("legacy-invalid-camera", w, &t);
        println!(
            "R92_IBL_OCCLUSION_LEGACY case=legacy-invalid-camera workers={w} attachments=exact"
        );
    }
    println!(
        "R92_IBL_OCCLUSION_LEGACY_TERMINAL cases=34 baked=32 physical_baked=2 changed=24 neutral=10 controls=2 raw_buffers=280"
    );
}

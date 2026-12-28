//! Ordinary scalar clearcoat controls and genuinely baked independent coat-only normals.
mod r88_clearcoat_normal_support;
use r88_clearcoat_normal_support as s;
use s::Case;
use tria_render::{FrameError, Texture};

#[test]
fn r88_legacy_clearcoat_scalar_and_baked_controls() {
    for (w, h, len) in [(0, 1, 0), (1, 0, 0), (2, 2, 15), (2, 2, 17)] {
        assert_eq!(
            Texture::new(w, h, vec![0; len]).unwrap_err(),
            FrameError::InvalidTexture
        );
    }
    let c = s::chart(Case::RetainedComplement);
    let mut mesh = (*c.frame.draws[1].mesh).clone();
    let prior = mesh.source_uv0().unwrap().to_vec();
    let tangents = mesh.tangents().unwrap().to_vec();
    assert!(mesh.set_source_uv0(Some(vec![[0.; 2]; 3])).is_err());
    assert!(mesh.set_source_uv0(Some(vec![[0., f32::NAN]; 4])).is_err());
    assert!(mesh.set_tangents(Some(vec![[1., 0., 0., 1.]; 3])).is_err());
    assert!(
        mesh.set_tangents(Some(vec![[f32::INFINITY, 0., 0., 1.]; 4]))
            .is_err()
    );
    assert_eq!(mesh.source_uv0(), Some(prior.as_slice()));
    assert_eq!(mesh.tangents(), Some(tangents.as_slice()));
    for worker in [1, 4] {
        for case in s::CASES {
            let c = s::chart(case);
            assert_eq!(
                c.source.rgba().len(),
                4 * (c.source.width() * c.source.height()) as usize
            );
            assert!(c.requests.iter().all(|r| {
                r.index < c.frame.draws.len()
                    && r.transform.rotation.is_finite()
                    && r.scale.iter().all(|v| v.is_finite())
                    && c.frame.draws[r.index].mesh.tangents().is_some()
                    && (!r.complementary
                        || c.frame.draws[r.index]
                            .mesh
                            .secondary_sampling_uv()
                            .is_some())
            }));
            let old = s::ordinary(&c.frame, worker);
            s::check(&old, case, false);
            s::exact(&old, &s::ordinary(&c.frame, 1));
            let spot = old.pixels()[24 * 64 + 12];
            match case {
                Case::Pattern => {
                    assert_eq!(spot, [18, 18, 18, 255]);
                    assert_eq!(
                        c.frame
                            .pick_pixel([12, 24], s::SIZE)
                            .unwrap()
                            .map(|h| (h.draw, h.depth)),
                        Some((1, 0.5))
                    );
                }
                Case::Horizon => assert_eq!(spot, [0, 0, 0, 255]),
                Case::BasePositive => assert_eq!(spot, [108, 79, 58, 255]),
                Case::DualX => assert_eq!(spot, [146, 125, 112, 255]),
                Case::DualY => assert_eq!(spot, [2, 1, 1, 255]),
                _ => {}
            }
            let label = format!("legacy-{}", s::name(case));
            s::record(&label, worker, &old);
            println!("R88_COAT_NORMAL_LEGACY case={label} workers={worker} attachments=exact");
            if s::has_baked_reference(case) {
                let baked = s::ordinary(&s::baked_reference(case), worker);
                s::check(&baked, case, true);
                s::exact_depth(&old, &baked);
                if s::unchanged_case(case) {
                    s::exact(&old, &baked);
                } else {
                    assert_ne!(old.pixels(), baked.pixels(), "{}", s::name(case));
                }
                if case == Case::Horizon {
                    assert_eq!(baked.pixels()[24 * 64 + 12], [97, 97, 97, 255]);
                    assert_eq!(baked.pixels()[24 * 64 + 20], [0, 0, 0, 255]);
                }
                let label = format!("legacy-baked-{}", s::name(case));
                s::record(&label, worker, &baked);
                println!("R88_COAT_NORMAL_LEGACY case={label} workers={worker} attachments=exact");
            }
        }
        let mut bad = s::chart(Case::Pattern).frame;
        bad.eye.x = f32::NAN;
        let mut t = s::sentinel();
        assert_eq!(
            t.render_with_workers(&bad, worker).unwrap_err(),
            FrameError::InvalidCamera
        );
        s::unchanged(&t);
        s::record("legacy-invalid-camera", worker, &t);
        println!(
            "R88_COAT_NORMAL_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact"
        );
    }
    println!(
        "R88_COAT_NORMAL_LEGACY_TERMINAL cases=30 baked=22 images=106 raw_buffers=212 constructors=4 uv=2 tangent=2"
    );
}

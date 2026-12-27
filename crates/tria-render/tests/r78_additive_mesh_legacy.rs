//! Real old ordinary source-over RGB, alpha, depth and order; no new API referenced.
mod r78_additive_mesh_support;
use r78_additive_mesh_support as s;
use s::Case;
use tria_render::FrameError;

#[test]
fn r78_legacy_ordinary_mesh_blending() {
    for worker in [1, 4] {
        for case in s::CASES {
            let (frame, bound) = s::chart(case);
            let target = s::ordinary(&frame, worker);
            s::check(&target, case, false);
            if case == Case::Single {
                assert_eq!(bound, [2]);
                assert_eq!(
                    frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((2, 0.25))
                );
                s::exact(&target, &s::ordinary(&frame, 1));
            }
            if case == Case::RequestReverse {
                assert_eq!(bound, [3, 2]);
            }
            if case == Case::Hidden {
                assert_eq!(bound, [0]);
            }
            if case == Case::Budget {
                assert_eq!(bound.len(), 256);
            }
            let name = format!("legacy-{}", s::name(case));
            s::record(&name, worker, &target);
            println!("R78_ADDITIVE_MESH_LEGACY case={name} workers={worker} attachments=exact");
        }
        let (mut bad, _) = s::chart(Case::Single);
        bad.eye.x = f32::NAN;
        let mut target = s::sentinel();
        assert_eq!(
            target.render_with_workers(&bad, worker).unwrap_err(),
            FrameError::InvalidCamera
        );
        s::unchanged(&target);
        s::record("legacy-invalid-camera", worker, &target);
        println!(
            "R78_ADDITIVE_MESH_LEGACY case=legacy-invalid-camera workers={worker} attachments=exact"
        );
        println!(
            "R78_ADDITIVE_MESH_LEGACY_DENIAL workers={worker} typed=InvalidCamera atomic=exact"
        );
    }
    println!("R78_ADDITIVE_MESH_LEGACY_TERMINAL images=44 raw_buffers=88");
}

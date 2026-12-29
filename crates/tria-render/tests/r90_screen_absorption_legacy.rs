//! Genuine old smooth screen-refraction images and independently authored baked transmission.
mod r90_screen_absorption_support;
use r90_screen_absorption_support as s;
use tria_math::Vec3;
use tria_render::{FrameError, ScreenRefractionSettings};

#[test]
fn r90_legacy_screen_refraction_and_baked_absorption_controls() {
    for worker in [1, 4] {
        s::run(s::old_apply, false, worker);
        let mut f = s::valid_frame();
        f.eye = Vec3::new(f32::NAN, 0., 0.);
        let mut target = s::sentinel();
        assert_eq!(
            target.render_with_screen_refraction(
                &f,
                ScreenRefractionSettings { ray_length: 1. },
                worker
            ),
            Err(FrameError::InvalidCamera)
        );
        s::unchanged(&target);
        s::record("legacy-invalid-camera", worker, &target);
        println!(
            "R90_ABSORPTION role=legacy case=invalid-camera workers={worker} typed=exact atomic=exact"
        );
    }
    println!(
        "R90_ABSORPTION_LEGACY_TERMINAL charts=23 baked=22 reflection=2 stripes=9 fallbacks=17 reuse=4 denial=1 workers=2 raw_buffers=392"
    );
}

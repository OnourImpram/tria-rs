//! Actual old controls use only ordinary current CPU rendering and the
//! existing explicit panorama profile. The requested yaw API is not used.
mod r81_environment_yaw_support;
use r81_environment_yaw_support as s;
use s::Angle as A;

#[test]
fn r81_legacy_independent_environment_authoring_controls() {
    let light = s::lighting_map();
    let revision = s::source_revision(&light);
    for worker in [1, 4] {
        let base = s::diffuse_frame(&light, A::Zero);
        let ordinary = s::legacy_render(&base, None, 0., worker);
        for case in s::CHARTS {
            let frame = s::diffuse_frame(&light, case.lighting.unwrap_or(A::Zero));
            let before = s::picks(&frame);
            let map = case.background.map(s::background);
            let target = s::legacy_render(&frame, map.as_ref(), 0.5, worker);
            s::check_chart(&target, case);
            assert_eq!(s::picks(&frame), before);
            assert_eq!(
                s::source_revision(&frame.environment.as_ref().unwrap().map),
                revision
            );
            if case.background.is_none() && case.lighting.unwrap_or(A::Zero).radians() == 0. {
                s::exact(&target, &ordinary);
            }
            s::record("legacy", case.name, worker, &target);
        }
        for (name, angle) in s::MIRRORS {
            let frame = s::mirror_frame(&light, angle);
            let before = s::picks(&frame);
            let target = s::legacy_render(&frame, None, 0., worker);
            s::check_mirror(&target, angle);
            assert_eq!(s::picks(&frame), before);
            assert_eq!(
                s::source_revision(&frame.environment.as_ref().unwrap().map),
                revision
            );
            s::record("legacy", name, worker, &target);
        }
        for (name, angle, off_axis, intensity) in s::SKIES {
            let frame = s::sky_frame(off_axis);
            let map = s::background(angle);
            let target = s::legacy_render(&frame, Some(&map), intensity, worker);
            s::check_sky(&target, angle, off_axis, intensity);
            s::record("legacy", name, worker, &target);
        }
        s::exact(&ordinary, &s::legacy_render(&base, None, 0., worker));
    }
    println!("R81_ENV_YAW_LEGACY_TERMINAL charts=21 mirrors=5 skies=3 workers=2 images=58 raw=116");
}

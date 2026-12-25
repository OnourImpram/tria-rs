//! A texel normal offset must not move a fully occluded receiver into a false
//! lit result by continuing to project it through the old cube face.
#[path = "support/r28_point_shadow_seam.rs"]
mod seam;

use tria_math::Vec3;
use tria_render::{LightShadowView, SoftwareFramebuffer};

#[test]
fn tilted_receivers_cross_the_point_shadow_overscan_after_normal_bias() {
    for (index, case) in seam::CASES[..2].iter().copied().enumerate() {
        let frame = seam::frame(case, true, true);
        let views = frame.lights.shadow_views(seam::RESOLUTION);
        assert_eq!(views.len(), 6);
        // The old -Y face is valid at the original center. The actual normal
        // offset and overscan are taken from the same light's real views.
        let p = Vec3::new(case.x, 0., 0.);
        let delta = seam::LIGHT - p;
        let dist = delta.length();
        let l = delta.try_normalize().unwrap();
        let nl = case.normal.dot(l).clamp(0., 1.);
        assert!(nl > 0.1);
        let view = &views[3];
        assert!(
            views
                .iter()
                .all(|v| v.texel == view.texel && v.bias == view.bias)
        );
        let q = p + case.normal * (3. * view.texel * dist * (1. - nl * nl).sqrt()) + l * view.bias;
        let inside = |v: &LightShadowView, p: Vec3| {
            let [x, y, z, w] = v.view_projection.transform_vec4([p.x, p.y, p.z, 1.]);
            w > 0. && x.abs() <= w && y.abs() <= w && (0.0..=w).contains(&z)
        };
        assert!(inside(view, p), "original -Y face covers receiver");
        assert!(
            !inside(view, q),
            "biased receiver crosses even the overscan"
        );
        assert!(
            inside(&views[index], q),
            "actual +/-X face covers biased receiver"
        );
        // The shadow segment through y=2 lies strictly inside the opaque box.
        let t = 2. / (4. - q.y);
        let intersection = seam::LIGHT.lerp(q, t);
        assert!((intersection.x - case.x.signum() * 2.).abs() < 0.75);
        assert!(intersection.z.abs() < 0.75);
    }
}

#[test]
fn point_shadow_seam_and_ordinary_controls_match_a_fully_occluded_receiver() {
    let mut failures = Vec::new();
    for case in seam::CASES {
        let read = |blocked, shadow| {
            let frame = seam::frame(case, blocked, shadow);
            let mut image = SoftwareFramebuffer::new(seam::SIZE, seam::SIZE).unwrap();
            image.render_with_workers(&frame, 1).unwrap();
            let index = (seam::SIZE * (seam::SIZE / 2) + seam::SIZE / 2) as usize;
            image.pixels()[index]
        };
        seam::check_pixels(
            case,
            read(false, true),
            read(true, false),
            read(true, true),
            &mut failures,
        );
    }
    assert!(
        failures.is_empty(),
        "Point-shadow controls failed: {failures:?}"
    );
}

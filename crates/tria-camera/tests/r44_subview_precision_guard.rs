//! R44 supplemental precision guard: finite f32 coefficients must still map
//! the represented camera's exact old tile edges to its new local edges.
use tria_camera::{CameraError, OrthographicCamera};
use tria_math::Vec3;

#[test]
fn finite_orthographic_coefficient_rounding_must_not_collapse_tile_mapping() {
    // These authored bounds have exact f32 projection coefficients. Cropping
    // to the leftmost 1/16 of the image scales the diagonal by 16 and adds
    // 15 to the intercept. The true odd intercept is no longer representable,
    // even though every input, output coefficient and inverse is finite.
    for (left, right, sign) in [(1_000_000., 1_000_001., 1.), (1_000_001., 1_000_000., -1.)] {
        let camera =
            OrthographicCamera::new(Vec3::ZERO, -Vec3::Z, Vec3::Y, left, right, -1., 1., 1., 16.)
                .unwrap();
        let base = camera.snapshot().unwrap();
        let p = base.projection_matrix();
        assert_eq!(p.elements[0], 2. * sign);
        assert_eq!(p.elements[12], -2_000_001. * sign);
        let old_left = Vec3::new(left, 0., -1.);
        let old_mid = Vec3::new((left + right) * 0.5, 0., -1.);
        assert_eq!(p.transform_point(old_left).unwrap().x, -1.);
        assert_eq!(p.transform_point(old_mid).unwrap().x, 0.);
        // Independent scalar arithmetic for the naive narrowed crop, not an
        // invocation of the production cropping helper.
        let ideal_intercept = f64::from(p.elements[12]) * 16. + 15.;
        let rounded = ideal_intercept as f32;
        assert_eq!((f64::from(rounded) - ideal_intercept).abs(), 1.);
        let naive_left = f64::from(p.elements[0]) * 16. * f64::from(left) + f64::from(rounded);
        assert_eq!(naive_left, 0.);
        assert_eq!(naive_left - (-1.), 1.);
        assert_eq!(
            base.sub_view([16, 64], [0, 0], [1, 64]),
            Err(CameraError::InvalidProjection),
        );
        // The old full view and a larger left-half crop of the very same
        // authored projection remain legal. Preserve negative diagonal sign.
        let original = base.sub_view([16, 64], [0, 0], [16, 64]).unwrap();
        assert_eq!(original, base);
        let half = base.sub_view([16, 64], [0, 0], [8, 64]).unwrap();
        let hp = half.projection_matrix();
        assert_eq!(hp.elements[0], 4. * sign);
        assert_eq!(hp.transform_point(old_left).unwrap().x, -1.);
        assert_eq!(hp.transform_point(old_mid).unwrap().x, 1.);
        assert_eq!(half.eye(), base.eye());
        assert_eq!(half.view_matrix(), base.view_matrix());
        println!(
            "R44_SUBVIEW_PRECISION sign={sign} rounded_error=1 naive_left=0 rejected=InvalidProjection half_edges=-1,1"
        );
    }
}

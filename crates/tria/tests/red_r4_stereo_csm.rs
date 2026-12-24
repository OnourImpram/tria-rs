//! Public camera and directional shadow cascade integration regressions.
#![cfg(feature = "shadows")]
use tria_camera::{PerspectiveCamera, StereoCamera};
use tria_math::Vec3;
use tria_shadows::{CsmConfig, compute_cascades_for_camera};

#[test]
fn stereo_eye_shadow_cascades_enclose_the_visible_eye_frustum() {
    let center = PerspectiveCamera::new(Vec3::ZERO, -Vec3::Z, Vec3::Y, 1., 2., 0.1, 20.).unwrap();
    let cfg = CsmConfig {
        max_distance: 20.,
        ..Default::default()
    };
    for convergence in [None, Some(0.16), Some(4.0)] {
        let stereo = StereoCamera::new(center, 0.064, convergence).unwrap();
        for eye in stereo.views() {
            let casc = compute_cascades_for_camera(
                eye.view_matrix(),
                eye.projection_matrix(),
                Vec3::Y,
                cfg,
            );
            for (i, c) in casc.iter().enumerate() {
                for (x, y) in [
                    (-0.99, 0.),
                    (0.99, 0.),
                    (-0.99, -0.99),
                    (0.99, -0.99),
                    (-0.99, 0.99),
                    (0.99, 0.99),
                ] {
                    let r = eye.ray_from_ndc(x, y).unwrap();
                    let z = -0.995 * c.split_far;
                    let world = r.at((z - r.origin().z) / r.direction().z);
                    let actual = eye.view_projection_matrix().transform_point(world).unwrap();
                    assert!(
                        (actual.x - x).abs() < 1e-5
                            && (actual.y - y).abs() < 1e-5
                            && (0.0..1.).contains(&actual.z)
                    );
                    let light = c.light_view_proj.transform_point(world).unwrap();
                    assert!(
                        light.x.abs() <= 1. && light.y.abs() <= 1. && (0.0..=1.).contains(&light.z),
                        "projection {:?} convergence {convergence:?} eye {:?} cascade {i} z {z} camera NDC {actual:?}, light NDC {light:?}",
                        eye.projection_matrix().elements[8],
                        eye.eye()
                    );
                }
            }
        }
    }
}

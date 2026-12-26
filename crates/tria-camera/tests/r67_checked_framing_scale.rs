//! R67 follow-up: near-minimum framing remains relative at small world scales.
use tria_camera::{CameraRig, PerspectiveCamera};
use tria_geometry::Aabb;
use tria_math::{Mat4, Vec3};

fn wide_row(matrix: Mat4, corner: [f32; 4], row: usize) -> f64 {
    corner
        .into_iter()
        .enumerate()
        .map(|(col, value)| f64::from(matrix.elements[col * 4 + row]) * f64::from(value))
        .sum()
}

#[test]
fn r67_checked_framing_relative_margin_at_small_scales() {
    for (name, half, near, far) in [
        ("micro", 1.0e-8_f32, 1.0e-9_f32, 1.0_f32),
        ("dyadic", 1.0 / 1_048_576.0, 1.0 / 8_388_608.0, 1.0),
        ("milliscale", 1.0e-3, 1.0e-4, 1.0),
        ("ordinary", 1.0, 0.125, 10.0),
    ] {
        let camera = PerspectiveCamera::new(
            Vec3::new(0.0, 0.0, 2.0),
            Vec3::ZERO,
            Vec3::Y,
            core::f32::consts::FRAC_PI_2,
            1.0,
            near,
            far,
        )
        .unwrap();
        let bounds = Aabb::new(Vec3::ONE * -half, Vec3::ONE * half).unwrap();
        let mut rig = CameraRig::new(camera);
        rig.shake.add_trauma(0.5);
        rig.shake.step(0.125);
        let original = rig;
        rig.frame_aabb_checked(bounds, Vec3::Z, 1.0).unwrap();
        assert_eq!(rig.camera.target(), Vec3::ZERO);
        assert_eq!(rig.camera.up(), Vec3::Y);
        let eye = rig.camera.eye();
        assert_eq!([eye.x, eye.y].map(f32::to_bits), [0; 2]);
        // At a square 90-degree view, the front corners of this centered
        // cube bound the eye distance by d >= 2*half. The near plane is
        // smaller than half, and the far plane has ample room. Require a
        // scale-relative near fit, not an absolute world-unit allowance.
        let minimum = 2.0 * f64::from(half);
        let distance = f64::from(eye.z);
        assert!(distance >= minimum * (1.0 - 1.0e-6), "{name}");
        assert!(distance <= minimum * (1.0 + 2.0e-5), "{name}");
        assert_eq!(
            rig.camera
                .projection_matrix()
                .unwrap()
                .elements
                .map(f32::to_bits),
            original
                .camera
                .projection_matrix()
                .unwrap()
                .elements
                .map(f32::to_bits),
        );
        assert_eq!(rig.shake, original.shake);
        let vp = rig.camera.view_projection_matrix().unwrap();
        let view = rig.camera.view_matrix().unwrap();
        let mut max_ndc = 0.0_f64;
        for x in [-half, half] {
            for y in [-half, half] {
                for z in [-half, half] {
                    let h = [x, y, z, 1.0];
                    let actual = vp.transform_vec4(h).map(f64::from);
                    let wide: [f64; 4] = std::array::from_fn(|row| wide_row(vp, h, row));
                    let actual_depth = -f64::from(view.transform_vec4(h)[2]);
                    let wide_depth = -wide_row(view, h, 2);
                    for (clip, depth) in [(actual, actual_depth), (wide, wide_depth)] {
                        let [cx, cy, cz, w] = clip;
                        assert!(clip.into_iter().all(f64::is_finite));
                        assert!(w > 0.0 && cx.abs() <= w && cy.abs() <= w, "{name}");
                        assert!((0.0..=w).contains(&cz), "{name}");
                        assert!(
                            (f64::from(near)..=f64::from(far)).contains(&depth),
                            "{name}"
                        );
                        max_ndc = max_ndc.max(cx.abs().max(cy.abs()) / w);
                    }
                }
            }
        }
        // This is not merely an encloses-everything result: the object
        // occupies virtually the whole allowed viewport at every scale.
        assert!((0.9999..=1.0).contains(&max_ndc), "{name}");
        let snapshot = rig;
        rig.frame_aabb_checked(bounds, Vec3::Z, 1.0).unwrap();
        assert_eq!(rig, snapshot);
        println!(
            "R67_FRAME_SCALE case={name} corners=8 relative_fit=true homogeneous=exact depth=exact projection=exact shake=exact repeat=exact"
        );
    }
}

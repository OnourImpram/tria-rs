//! Exact relative scalar zero, but a tiny represented first axis component
//! must not be mistaken for zero when choosing the canonical half-turn arc.

use tria_animation::{Clip, Interpolation, Layer, Mixer, Playback, Property, Sample, Track};
use tria_math::{Quat, Vec3};
use tria_scene::{Node, Scene};

#[test]
fn exact_half_turn_retains_sign_of_first_nonzero_relative_axis() {
    let mut mismatches = Vec::new();
    for tiny in [0.0_f32, 2.0_f32.powi(-30)] {
        for antipode in [1.0_f32, -1.0] {
            let mut scene = Scene::new();
            let mut node = Node::new("axis tie");
            node.transform_mut()
                .set_rotation(Quat::new(tiny, -1., 0., 1.));
            let id = scene.add_root(node).unwrap();
            let clip = |name, q| {
                Clip::new(
                    name,
                    vec![Track::rotation(id, vec![0.], vec![q], Interpolation::Step).unwrap()],
                )
                .unwrap()
            };
            let base = clip("identity", Quat::IDENTITY);
            let addon = clip(
                "half turn",
                Quat::new(antipode, antipode * tiny, -antipode, 0.),
            );
            let mixer = Mixer::new(&scene, &[&base, &addon]).unwrap();
            let Some(Sample::Rotation(r)) = mixer.rest_pose().get(id, Property::Rotation) else {
                panic!("missing reference rotation");
            };
            let Some(Sample::Rotation(s)) = addon
                .sample(0., Playback::Once)
                .unwrap()
                .get(id, Property::Rotation)
            else {
                panic!("missing sampled rotation");
            };
            assert_eq!(r.x, -r.z);
            assert_eq!(s.w, -s.y);
            assert_eq!(r.y, 0.);
            assert_eq!(s.z, 0.);
            let [rw, rx, rz, sw, sx, sy] = [r.w, r.x, r.z, s.w, s.x, s.y].map(f64::from);
            // Scalar is exactly zero: only two opposite products.
            assert_eq!(rw * sw, -rx * sx);
            // Relative X's large products cancel exactly. Its represented
            // tiny scalar residual determines whether the axis starts at X
            // or (for the exact-zero control) at the negative Z component.
            let small = rw * sx;
            assert_eq!(-rx * sw, -rz * sy);
            assert_eq!(small == 0., tiny == 0.);
            assert_eq!((small - rx * sw) + rz * sy, 0.);
            let relative_y = rw * sy - rz * sx;
            let relative_z = -rz * sw - rx * sy;
            assert_eq!(relative_y == 0., tiny == 0.);
            assert!(relative_z * f64::from(antipode) < -0.9);
            if tiny != 0. {
                assert!(small * f64::from(antipode) > 0.);
                assert!(relative_y * f64::from(antipode) < 0.);
            }
            let layer = |clip, weight| Layer {
                clip,
                time: 0.,
                playback: Playback::Once,
                weight,
            };
            let pose = mixer
                .sample_with_additive(&[layer(&base, 1.)], &[layer(&addon, 0.5)])
                .unwrap();
            let Some(Sample::Rotation(q)) = pose.get(id, Property::Rotation) else {
                panic!("missing overlay")
            };
            let actual = q.rotate_vec3(Vec3::X).unwrap();
            // Exact zero picks positive Z. Nonzero X picks the represented
            // axis near negative Z for both stored quaternion signs.
            let expected = if tiny == 0. { Vec3::Y } else { -Vec3::Y };
            let agrees = (actual - expected).length() < 2.0e-5;
            println!(
                "R46_REDTEAM_AXIS tiny={tiny:e} antipode={antipode} residual={small:e} scalar=0 naive_x=0 expected_y={} actual_y={} agrees={agrees}",
                expected.y, actual.y
            );
            if !agrees {
                mismatches.push((tiny, antipode, expected, actual));
            }
        }
    }
    assert!(
        mismatches.is_empty(),
        "represented first-axis half-turn mismatch: {mismatches:?}"
    );
}

use super::*;
use crate::{CpuEnvironmentYaw, CpuEnvironmentYawError, Frame, SoftwareFramebuffer};

fn record(position: [f32; 3], scale: [f32; 3], rotation: [f32; 4], color: [f32; 4]) -> SplatRecord {
    SplatRecord {
        position,
        opacity: color[3],
        scale_or_conic: scale,
        radius_px: 0.0,
        rotation,
        color,
    }
}

/// Splats all over a box, without a random number crate.
fn scattered(count: usize) -> Vec<SplatRecord> {
    let mut state = 7_u32;
    let mut next = || {
        state = state.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (state >> 8) as f32 / (1 << 24) as f32
    };
    let mut around = |size: f32| (next() - 0.5) * size;
    (0..count)
        .map(|_| {
            let position = [around(4.0), around(3.0), around(4.0)];
            let scale = [0.02 + around(0.03), 0.05 + around(0.09), 0.1 + around(0.19)];
            let rotation = [around(2.0), around(2.0), around(2.0), around(2.0)];
            let color = [around(1.0) + 0.5, around(1.0) + 0.5, around(1.0) + 0.5];
            record(
                position,
                scale,
                rotation,
                [color[0], color[1], color[2], 0.5 + around(0.9)],
            )
        })
        .collect()
}

fn camera(eye: Vec3) -> Mat4 {
    let projection = Mat4::perspective_rh_zo(0.9, 1.5, 0.1, 50.0).unwrap();
    projection.mul_mat4(Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap())
}

#[test]
fn halves_round_to_the_nearest_and_never_leave_the_range() {
    for h in (0..=0x7bff_u16).step_by(7).chain([0x7bff]) {
        for h in [h, h | 0x8000] {
            assert_eq!(f32_to_half(half_to_f32(h)), h);
        }
    }
    for v in [
        1e-5_f32, 3.7e-5, 0.000_61, 0.1, 0.499, 1.0, 1.000_4, 77.3, 65_504.0,
    ] {
        let back = half_to_f32(f32_to_half(v));
        assert!(
            (back - v).abs() <= (v * 0.000_49).max(3.0e-8),
            "{v} came back as {back}"
        );
    }
    assert_eq!(half_to_f32(f32_to_half(1e9)), 65_504.0);
    assert_eq!(half_to_f32(f32_to_half(-1e9)), -65_504.0);
}

#[test]
fn a_packed_splat_keeps_its_shape_and_place() {
    for s in scattered(500) {
        let splat = unpack_splat(&pack_splat(&s));
        assert_eq!(splat.position, s.position);
        let length = s.rotation.iter().map(|v| v * v).sum::<f32>().sqrt();
        let [x, y, z, w] = s.rotation.map(|v| v / length);
        let m = Mat4::from_quat(tria_math::Quat::new(w, x, y, z)).unwrap();
        for (axis, unit) in splat.axes.into_iter().zip([Vec3::X, Vec3::Y, Vec3::Z]) {
            assert!((axis - m.transform_vector(unit)).length() < 3e-4);
        }
        for (a, b) in splat.scale.into_iter().zip(s.scale_or_conic) {
            assert!((a - b.max(1e-5)).abs() < b.abs() * 1e-3 + 1e-7);
        }
        for (a, b) in splat.color.into_iter().chain([splat.opacity]).zip(s.color) {
            assert!((a - b).abs() < 6e-4);
        }
    }
}

#[test]
fn unusable_splats_are_left_out_with_their_coefficients() {
    let good = record(
        [1.0, 0.0, 0.0],
        [0.1; 3],
        [0.0, 0.0, 0.0, 1.0],
        [1.0, 0.5, 0.25, 0.75],
    );
    let far = SplatRecord {
        position: [f32::NAN; 3],
        ..good
    };
    let faint = SplatRecord {
        opacity: 0.001,
        ..good
    };
    let sh = |v: f32| [[v, 2.0 * v, 3.0 * v]; 15];
    let records = [far, good, faint];
    for degree in 1..=3 {
        let all = [sh(9.0), sh(0.125), sh(7.0)];
        let packed = PackedSplats::pack(records, Some(&all), degree).unwrap();
        assert_eq!((packed.len(), packed.degree()), (1, degree));
        assert_eq!(packed.harmonics().len(), harmonic_texels(degree));
        for k in 0..usize::from(degree) * (usize::from(degree) + 2) {
            assert_eq!(packed.coefficient(0, k), [0.125, 0.25, 0.375]);
        }
        assert!(PackedSplats::pack(records, Some(&all[..2]), degree).is_err());
        assert!(PackedSplats::pack([good], Some(&all), degree).is_err());
    }
    assert_eq!(PackedSplats::pack(records, None, 3).unwrap().degree(), 0);
    assert!(PackedSplats::pack([far], None, 0).unwrap().is_empty());
}

#[test]
fn the_projection_agrees_with_points_moved_by_hand() {
    // The columns of the covariance root are small steps in space. Where they land in the picture
    // gives the covariance without any derivative.
    let model = Mat4::from_translation(Vec3::new(0.2, -0.1, 0.3))
        .mul_mat4(Mat4::from_scale(Vec3::new(1.5, 0.7, 1.1)));
    let splats = PackedSplats::pack(
        scattered(200).into_iter().map(|s| SplatRecord {
            scale_or_conic: s.scale_or_conic.map(|v| v * 0.02),
            ..s
        }),
        None,
        0,
    )
    .unwrap();
    let cloud = SplatCloudBatch {
        splats,
        model,
        srgb: false,
    };
    let eye = Vec3::new(3.0, 2.0, 6.0);
    let look = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let flat = Mat4::orthographic_rh_zo(-3.0, 3.5, -2.5, 2.0, 0.1, 50.0).unwrap();
    for (vp, flat) in [(camera(eye), false), (flat.mul_mat4(look), true)] {
        let (w, h) = (900.0, 600.0);
        let drawn = cloud.project(vp, eye, [w, h]);
        assert!(drawn.len() > 150);
        assert!(drawn.is_sorted_by(|a, b| a.sort_depth >= b.sort_depth));
        let view = cloud.view(vp, eye).unwrap();
        assert_eq!(view.camera[3], if flat { 0.0 } else { 1.0 });
        let pixel = |p: Vec3| {
            let ndc = vp.mul_mat4(model).transform_point(p).unwrap();
            [ndc.x * 0.5 * w, ndc.y * 0.5 * h, ndc.z]
        };
        let mut checked = 0;
        for words in cloud.splats.words().iter() {
            let s = unpack_splat(words);
            let p = Vec3::from_array(s.position);
            let c = pixel(p);
            let same = |d: &&CloudSplat2D| {
                (d.ndc[0] * 0.5 * w - c[0]).abs() < 1e-2 && (d.ndc[2] - c[2]).abs() < 1e-5
            };
            let Some(d) = drawn.iter().find(same) else {
                continue;
            };
            let (mut xx, mut xy, mut yy) = (0.3, 0.0, 0.3);
            for (axis, scale) in s.axes.into_iter().zip(s.scale) {
                let (a, b) = (pixel(p + axis * scale), pixel(p - axis * scale));
                let (u, v) = ((a[0] - b[0]) * 0.5, (a[1] - b[1]) * 0.5);
                (xx, xy, yy) = (xx + u * u, xy + u * v, yy + v * v);
            }
            let det = xx * yy - xy * xy;
            for (a, b) in d.conic.into_iter().zip([yy / det, -xy / det, xx / det]) {
                assert!(
                    (a - b).abs() < 0.01 * (xx + yy) / det,
                    "{:?} {xx} {xy} {yy}",
                    d.conic
                );
            }
            checked += 1;
        }
        assert!(checked > 150);
    }
}

#[test]
fn color_follows_the_view_in_the_space_of_the_cloud() {
    // One coefficient of degree 1 that grows along x, seen by a cloud turned by 90 degrees.
    let s = record(
        [0.0; 3],
        [0.1; 3],
        [0.0, 0.0, 0.0, 1.0],
        [0.5, 0.5, 0.5, 1.0],
    );
    let mut sh = [[0.0; 3]; 15];
    sh[2] = [-1.0, 0.0, 0.0];
    let splats = PackedSplats::pack([s], Some(&[sh]), 1).unwrap();
    let quarter = std::f32::consts::FRAC_1_SQRT_2;
    let turned = Mat4::from_quat(tria_math::Quat::new(quarter, 0.0, quarter, 0.0)).unwrap();
    let red = |model: Mat4, eye: Vec3| {
        let cloud = SplatCloudBatch {
            splats: splats.clone(),
            model,
            srgb: false,
        };
        cloud.project(camera(eye), eye, [300.0, 200.0])[0].rgba[0]
    };
    let (ahead, behind) = (Vec3::new(-4.0, 0.0, 0.0), Vec3::new(4.0, 0.0, 0.0));
    assert!((red(Mat4::IDENTITY, ahead) - 0.988_602_5).abs() < 1e-3);
    assert!((red(Mat4::IDENTITY, behind) - 0.011_397_5).abs() < 1e-3);
    // Turned about Y the axis x of the cloud points along -z.
    assert!((red(turned, Vec3::new(0.0, 0.0, 4.0)) - 0.988_602_5).abs() < 1e-3);
}

#[test]
fn a_cloud_is_drawn_and_hides_behind_things_by_the_cpu_renderer() {
    let s = record(
        [0.0; 3],
        [0.4; 3],
        [0.0, 0.0, 0.0, 1.0],
        [1.0, 0.2, 0.1, 1.0],
    );
    let splats = PackedSplats::pack([s], None, 0).unwrap();
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let shade = |clouds: Vec<SplatCloudBatch>| {
        let mut frame = Frame::new(camera(eye), eye);
        frame.splat_clouds = clouds;
        let mut target = SoftwareFramebuffer::new(60, 40).unwrap();
        target.render(&frame).unwrap();
        target.pixels()[20 * 60 + 30]
    };
    let cloud = SplatCloudBatch {
        splats,
        ..Default::default()
    };
    let (empty, linear) = (shade(vec![]), shade(vec![cloud.clone()]));
    assert!(linear[0] > empty[0] + 100 && linear[0] > linear[1] && linear[1] > linear[2]);
    // The same numbers read as sRGB are darker where they are small.
    let photo = shade(vec![SplatCloudBatch {
        srgb: true,
        ..cloud.clone()
    }]);
    assert!(photo[1] < linear[1] && photo[0].abs_diff(linear[0]) < 3);
    let mut frame = Frame::new(camera(eye), eye);
    let broken = Mat4::from_scale(Vec3::new(1.0, 0.0, 1.0));
    frame.splat_clouds = vec![SplatCloudBatch {
        model: broken,
        ..cloud
    }];
    assert!(
        SoftwareFramebuffer::new(8, 8)
            .unwrap()
            .render(&frame)
            .is_err()
    );
}

fn depths(splats: &PackedSplats, order: &[u32], axis: Vec3) -> Vec<f32> {
    let depth = |i: &u32| Vec3::from_array(unpack_splat(&splats.words()[*i as usize]).position);
    order.iter().map(|i| depth(i).dot(axis)).collect()
}

fn assert_sorted(splats: &PackedSplats, order: &[u32], axis: Vec3) {
    let mut seen = order.to_vec();
    seen.sort_unstable();
    assert!(seen.iter().copied().eq(0..splats.len() as u32));
    let d = depths(splats, order, axis);
    assert!(d.windows(2).all(|p| p[0] >= p[1] - 1e-5));
}

#[test]
fn the_sorter_orders_from_back_to_front_and_only_when_the_direction_changes() {
    let splats = PackedSplats::pack(scattered(5000), None, 0).unwrap();
    let mut sorter = SplatSorter::default();
    for axis in [
        Vec3::X,
        -Vec3::X,
        Vec3::new(0.6, 0.0, 0.8),
        Vec3::new(0.61, 0.0, 0.792_401_4),
    ] {
        assert!(sorter.update(&splats, axis));
        assert_sorted(&splats, sorter.order(), axis);
        assert!(!sorter.update(&splats, axis));
    }
    // Another cloud of the same size is another cloud.
    let other = PackedSplats::pack(scattered(5001).into_iter().skip(1), None, 0).unwrap();
    let axis = Vec3::new(0.61, 0.0, 0.792_401_4);
    assert!(sorter.update(&other, axis));
    assert_sorted(&other, sorter.order(), axis);
    // Everything in one place, and nothing at all.
    let same = PackedSplats::pack(scattered(1).into_iter().cycle().take(9), None, 0).unwrap();
    assert!(sorter.update(&same, axis));
    assert_eq!(sorter.order(), [0, 1, 2, 3, 4, 5, 6, 7, 8]);
    assert!(sorter.update(&PackedSplats::default(), axis));
    assert!(sorter.order().is_empty());
}

#[test]
fn a_large_cloud_is_sorted_over_frames_while_turning_and_at_once_at_rest() {
    let splats = PackedSplats::pack(scattered(600_000), None, 0).unwrap();
    let mut sorter = SplatSorter::default();
    let turn =
        |degrees: f32| Vec3::new(degrees.to_radians().cos(), 0.0, degrees.to_radians().sin());
    assert!(
        sorter.update(&splats, turn(0.0)),
        "the first picture has a finished order"
    );
    assert!(
        !sorter.update(&splats, turn(0.3)),
        "a third of a degree can wait"
    );
    assert!(
        sorter.update(&splats, turn(0.3)),
        "but not once the camera rests"
    );
    assert_sorted(&splats, sorter.order(), turn(0.3));
    // Three passes over 600,000 splats take two steps.
    assert!(!sorter.update(&splats, turn(2.0)));
    assert_sorted(&splats, sorter.order(), turn(0.3));
    assert!(sorter.update(&splats, turn(3.0)));
    assert_sorted(&splats, sorter.order(), turn(2.0));
    assert!(
        sorter.update(&splats, turn(90.0)),
        "a cut is sorted to the end"
    );
    assert_sorted(&splats, sorter.order(), turn(90.0));
}

#[test]
fn cameras_that_take_turns_each_get_a_finished_order() {
    let splats = PackedSplats::pack(scattered(600_000), None, 0).unwrap();
    let turn =
        |degrees: f32| Vec3::new(degrees.to_radians().cos(), 0.0, degrees.to_radians().sin());
    for apart in [2.0, 8.0] {
        let mut sorter = SplatSorter::default();
        let [a, b] = [turn(0.0), turn(apart)];
        for _ in 0..2 {
            sorter.update(&splats, a);
            sorter.update(&splats, b);
        }
        for axis in [a, b, a, b] {
            assert!(sorter.update(&splats, axis));
            assert_sorted(&splats, sorter.order(), axis);
        }
        // Both move, and neither ever rests.
        for step in 1..5 {
            for (start, i) in [(0.0, 0), (apart, 1)] {
                let axis = turn(start + step as f32 * 0.7 + i as f32 * 0.01);
                assert!(sorter.update(&splats, axis));
                assert_sorted(&splats, sorter.order(), axis);
            }
        }
    }
}

#[test]
fn one_picture_is_sorted_to_the_end() {
    let splats = PackedSplats::pack(scattered(600_000), None, 0).unwrap();
    let mut sorter = SplatSorter::default();
    sorter.update(&splats, Vec3::X);
    let axis = Vec3::new(0.998, 0.0, 0.063_214).try_normalize().unwrap();
    assert!(sorter.sort_now(&splats, axis));
    assert_sorted(&splats, sorter.order(), axis);
    assert!(!sorter.sort_now(&splats, axis));
}

#[test]
fn depth_offsets_reject_clouds_and_copies_like_every_other_overlay() {
    use crate::{CpuDepthOffsetError, CpuDrawDepthOffset, InstanceBatch, InstanceSet};
    let eye = Vec3::new(0.0, 0.0, 4.0);
    let mut stage = crate::Stage::default();
    let mesh = (stage.meshes).insert(tria_geometry::MeshData::cuboid(1.0, 1.0, 1.0).unwrap());
    let material = stage.materials.insert(crate::Material {
        unlit: true,
        ..Default::default()
    });
    let node = stage.scene.add_root(tria_scene::Node::new("box")).unwrap();
    stage.attach(node, mesh, material).unwrap();
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(0.8, 1.5, 0.1, 100.0).unwrap();
    let mut frame = stage
        .extract_with_camera(view, projection, eye, false)
        .unwrap();
    frame.post_process.tone_map = crate::ToneMapMode::Linear;
    frame.draws[0].shadows.cast = false;
    let map = crate::EnvironmentMap::EquirectangularHdr {
        width: 8,
        height: 4,
        data: vec![0.5; 8 * 4 * 3].into(),
    };
    frame.environment = Some(crate::IblData {
        map,
        ..crate::IblData::procedural_studio(1.0)
    });
    let draw = |frame: &Frame| {
        let offset = CpuDrawDepthOffset {
            draw_index: 0,
            offset: 0.01,
        };
        let mut target = SoftwareFramebuffer::new(30, 20).unwrap();
        target.render_with_depth_offsets(frame, &[offset], 1)
    };
    assert_eq!(draw(&frame), Ok(()));
    let mut clouds = frame.clone();
    clouds.splat_clouds = vec![SplatCloudBatch {
        splats: PackedSplats::pack(scattered(3), None, 0).unwrap(),
        ..Default::default()
    }];
    let set = InstanceSet::from_transforms(&[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0]);
    let mut copies = frame.clone();
    copies.instance_batches = vec![InstanceBatch::new(
        frame.draws[0].clone(),
        std::sync::Arc::new(set.unwrap()),
    )];
    let yawed = |frame: &Frame| {
        let options = CpuEnvironmentYaw {
            lighting_yaw: Some(0.0),
            ..Default::default()
        };
        let mut target = SoftwareFramebuffer::new(30, 20).unwrap();
        target.render_with_environment_yaw(frame, options, 1)
    };
    assert!(yawed(&frame).is_ok(), "{:?}", yawed(&frame).err());
    for frame in [clouds, copies] {
        assert_eq!(draw(&frame), Err(CpuDepthOffsetError::UnsupportedFrame));
        assert!(matches!(
            yawed(&frame),
            Err(CpuEnvironmentYawError::UnsupportedFrame)
        ));
    }
}

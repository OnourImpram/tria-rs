//! R8 independent temporal jitter and unjittered CPU/pixel-query regression.
use std::sync::Arc;
use tria_camera::PerspectiveCamera;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    CsmSettings, Draw, Frame, FrameError, Material, PointLight, SoftwareFramebuffer,
};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [64, 48];

fn fixture(eye: Vec3, projection: Mat4, separate: bool) -> Frame {
    let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
    let mut f = if separate {
        Frame::new_with_camera(view, projection, eye)
    } else {
        Frame::new(projection.mul_mat4(view), eye)
    };
    f.clear = [0., 0., 0., 1.];
    let node = Scene::new().add_root(Node::new("plane")).unwrap();
    let material = Material {
        unlit: true,
        base_color: [1., 0., 0., 1.],
        ..Default::default()
    };
    f.draws.push(
        Draw::new(
            node,
            Arc::new(MeshData::plane(0.84, 0.7).unwrap()),
            Arc::new(material),
            Mat4::from_translation(eye - Vec3::Z * 2.),
        )
        .unwrap(),
    );
    f
}
fn same_bits(a: Mat4, b: Mat4) -> bool {
    a.elements.map(f32::to_bits) == b.elements.map(f32::to_bits)
}
fn image(f: &Frame) -> (Vec<u8>, Vec<u32>) {
    let mut raster = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    raster.render_with_workers(f, 1).unwrap();
    (
        raster.rgba8().to_vec(),
        raster.depth().iter().map(|d| d.to_bits()).collect(),
    )
}

#[test]
fn absolute_jitter_and_unjittered_reference_are_independent_of_identity_sentinels() {
    let proj = PerspectiveCamera::new(Vec3::ZERO, -Vec3::Z, Vec3::Y, 0.9, 64. / 48., 0.1, 30.)
        .unwrap()
        .projection_matrix()
        .unwrap();
    let ortho = Mat4::orthographic_rh_zo(-2., 2., -1.5, 1.5, 0.1, 30.).unwrap();
    let offset = [0.025, -0.035];
    let shift = Mat4::from_translation(Vec3::new(offset[0], offset[1], 0.));
    let mut failures = Vec::new();
    for (name, eye, p, separate) in [
        ("translated perspective control", Vec3::Z * 5., proj, true),
        ("origin perspective", Vec3::ZERO, proj, true),
        ("origin orthographic", Vec3::ZERO, ortho, true),
        ("combined perspective", Vec3::ZERO, proj, false),
    ] {
        let mut f = fixture(eye, p, separate);
        let base = f.view_projection;
        let base_projection = f.projection;
        let history = Mat4::from_translation(Vec3::new(0.1, 0.2, 0.3)).mul_mat4(base);
        f.prev_view_projection = history;
        let before = image(&f);
        let selected = f.pick_pixel([32, 24], SIZE).unwrap().expect("center plane");
        f.apply_subpixel_jitter(offset).unwrap();
        let first = f.view_projection;
        let after = image(&f);
        let (before_pixels, before_remainder) = before.0.as_chunks::<4>();
        let (after_pixels, after_remainder) = after.0.as_chunks::<4>();
        assert!(before_remainder.is_empty() && after_remainder.is_empty());
        let dif = before_pixels
            .iter()
            .zip(after_pixels)
            .filter(|(a, b)| a != b)
            .count();
        assert_eq!(before.1, after.1, "depth bits {name}");
        assert!(same_bits(f.prev_view_projection, history));
        let picked = f
            .pick_pixel([32, 24], SIZE)
            .unwrap()
            .expect("jittered center");
        let prepared = f.pixel_picker(SIZE).unwrap().pick_pixel([32, 24]).unwrap();
        let unchanged_projection = same_bits(f.unjittered_projection_matrix(), base_projection);
        let unchanged_vp = same_bits(f.unjittered_view_projection(), base);
        let separate_projection_ok = if separate {
            same_bits(f.projection, shift.mul_mat4(base_projection))
        } else {
            same_bits(f.projection, Mat4::IDENTITY) && same_bits(f.view, Mat4::IDENTITY)
        };
        f.apply_subpixel_jitter(offset).unwrap();
        let absolute = same_bits(f.view_projection, first);
        // Different offsets also replace the previous offset; zero clears it.
        let other = [-0.0125, 0.01875];
        f.apply_subpixel_jitter(other).unwrap();
        let changed_expected = Mat4::from_translation(Vec3::new(other[0], other[1], 0.));
        let desired = if separate {
            changed_expected.mul_mat4(base_projection).mul_mat4(f.view)
        } else {
            changed_expected.mul_mat4(base)
        };
        assert!(same_bits(f.view_projection, desired), "{name} replacement");
        assert!(same_bits(f.unjittered_view_projection(), base));
        f.apply_subpixel_jitter([0., 0.]).unwrap();
        let reset = same_bits(f.view_projection, base)
            && same_bits(f.projection, base_projection)
            && same_bits(f.prev_view_projection, history);
        assert!(same_bits(f.unjittered_view_projection(), base));
        assert_eq!(f.jitter_offset, [0., 0.]);
        if !separate {
            assert_eq!(f.unjittered_projection, Mat4::IDENTITY);
        }
        eprintln!(
            "{name}: view_identity={} unjittered_proj={unchanged_projection} unjittered_vp={unchanged_vp} separate_proj={separate_projection_ok} CPU changed pixels={dif}; initial pick {:?}, jitter pick {:?}, prepared={prepared:?}, replace={absolute} reset={reset}",
            f.view == Mat4::IDENTITY,
            selected.position,
            picked.position
        );
        if !unchanged_projection
            || !unchanged_vp
            || !separate_projection_ok
            || dif != 0
            || picked != selected
            || prepared != Some(selected)
            || !absolute
            || !reset
        {
            failures.push(name);
        }
    }
    assert!(
        failures.is_empty(),
        "documented unjittered/absolute-offset behavior failed: {failures:?}"
    );
}

#[test]
fn combined_only_keeps_unknown_camera_projection_for_csm_and_lighting() {
    let p = Mat4::perspective_rh_zo(1.0, 64. / 48., 0.1, 30.).unwrap();
    let mut f = fixture(Vec3::new(0., 0., 5.), p, false);
    f.csm = Some(CsmSettings {
        resolution: 64,
        ..Default::default()
    });
    f.lights.points.push(PointLight {
        position: Vec3::new(0.2, 0.2, 4.5),
        color: [0.3, 0.5, 1.0],
        intensity: 2.0,
        range: 8.0,
    });
    let mut m = (*f.draws[0].material).clone();
    m.unlit = false;
    f.draws[0].material = Arc::new(m);
    let base = f.view_projection;
    let original = image(&f);
    f.apply_subpixel_jitter([0.0234, -0.0345]).unwrap();
    // The combined VP contains a translated view, so treating it as the
    // camera projection would give both the CPU and GPU incorrect near/far
    // extraction and falsely enable perspective CSM/cluster behavior.
    assert_eq!(f.unjittered_projection_matrix(), Mat4::IDENTITY);
    assert_eq!(f.view, Mat4::IDENTITY);
    assert_eq!(f.projection, Mat4::IDENTITY);
    assert!(same_bits(f.unjittered_view_projection(), base));
    assert_eq!(image(&f), original);
    f.apply_subpixel_jitter([0., 0.]).unwrap();
    assert_eq!(f.unjittered_projection, Mat4::IDENTITY);
    assert!(same_bits(f.view_projection, base));
}

#[test]
fn combined_identity_and_separate_identity_projection_restore_exactly() {
    let mut combined = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
    let mut separate = Frame::new_with_camera(
        Mat4::from_translation(Vec3::new(0.5, -0.2, 0.3)),
        Mat4::IDENTITY,
        Vec3::ZERO,
    );
    for f in [&mut combined, &mut separate] {
        let vp = f.view_projection;
        let p = f.projection;
        let history = f.prev_view_projection;
        let offset = [0.03, -0.04];
        f.apply_subpixel_jitter(offset).unwrap();
        let jittered = f.view_projection;
        assert!(same_bits(f.unjittered_view_projection(), vp));
        assert!(same_bits(f.unjittered_projection_matrix(), p));
        f.apply_subpixel_jitter(offset).unwrap();
        assert!(same_bits(f.view_projection, jittered));
        f.apply_subpixel_jitter([0., 0.]).unwrap();
        assert!(same_bits(f.view_projection, vp));
        assert!(same_bits(f.projection, p));
        assert!(same_bits(f.prev_view_projection, history));
    }
}

#[test]
fn jitter_invalid_update_is_atomic_even_after_a_previous_valid_offset() {
    // Scaling the homogeneous projection by two preserves its camera but
    // a finite f32::MAX jitter now makes the multiplication overflow.
    let p = Mat4::perspective_rh_zo(1.0, 1., 0.1, 30.).unwrap();
    let p = Mat4::from_cols(p.elements.map(|v| v * 2.));
    for separate in [false, true] {
        let mut f = fixture(Vec3::ZERO, p, separate);
        f.apply_subpixel_jitter([0.02, -0.03]).unwrap();
        let old = f.clone();
        for invalid in [[f32::NAN, 0.], [0., f32::INFINITY], [f32::MAX, 0.]] {
            assert_eq!(
                f.apply_subpixel_jitter(invalid),
                Err(FrameError::InvalidCamera)
            );
            assert!(same_bits(f.view_projection, old.view_projection));
            assert!(same_bits(f.projection, old.projection));
            assert!(same_bits(
                f.unjittered_projection,
                old.unjittered_projection
            ));
            assert!(same_bits(f.prev_view_projection, old.prev_view_projection));
            assert_eq!(
                f.jitter_offset.map(f32::to_bits),
                old.jitter_offset.map(f32::to_bits)
            );
        }
    }
}

#[test]
fn direct_camera_fields_are_supported_and_ambiguous_transition_is_atomic() {
    let p = Mat4::perspective_rh_zo(1.0, 1., 0.1, 30.).unwrap();
    let mut legacy = Frame::new(p, Vec3::ZERO);
    // Existing callers can populate public camera fields without invoking
    // new_with_camera. Identity view is legitimate in this case too.
    legacy.projection = p;
    legacy.apply_subpixel_jitter([0.02, -0.03]).unwrap();
    assert!(same_bits(legacy.unjittered_projection_matrix(), p));
    assert!(same_bits(legacy.unjittered_view_projection(), p));
    legacy.apply_subpixel_jitter([0., 0.]).unwrap();
    assert!(same_bits(legacy.view_projection, p));
    assert!(same_bits(legacy.projection, p));

    // A non-camera synthetic projection can cancel itself exactly. Refuse
    // that transition instead of confusing an active separate camera with
    // a combined-only frame, while retaining the original state.
    let synthetic = Mat4::from_translation(Vec3::new(-0.125, 0., 0.));
    let mut camera = Frame::new_with_camera(Mat4::IDENTITY, synthetic, Vec3::ZERO);
    let saved = camera.clone();
    assert_eq!(
        camera.apply_subpixel_jitter([0.125, 0.]),
        Err(FrameError::InvalidCamera)
    );
    assert!(same_bits(camera.projection, saved.projection));
    assert!(same_bits(camera.view_projection, saved.view_projection));
    assert!(same_bits(
        camera.unjittered_projection,
        saved.unjittered_projection
    ));
    assert_eq!(camera.jitter_offset, saved.jitter_offset);
}

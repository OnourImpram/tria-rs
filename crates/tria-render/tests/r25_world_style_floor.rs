//! A world-sized billboard or line has a one-pixel raster floor. Stage
//! extraction must not remove its geometry because only the physical
//! world-size is smaller than the distance beyond the camera edge.
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Frame, LineStyle, Material, PointStyle, SizeUnit, SoftwareFramebuffer, Stage};
use tria_scene::Node;

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::ZERO,
        uv: [0.; 2],
    }
}
fn point_stage(position: Vec3, style: PointStyle) -> Stage {
    let mut stage = Stage::default();
    let mesh = stage
        .meshes
        .insert(MeshData::from_points(vec![vertex(Vec3::ZERO)], vec![0]).unwrap());
    let material = stage.materials.insert(Material {
        base_color: [1., 0., 0., 1.],
        point: Some(style),
        ..Default::default()
    });
    let mut node = Node::new("world style");
    node.transform_mut().set_translation(position);
    let id = stage.scene.add_root(node).unwrap();
    stage.attach(id, mesh, material).unwrap();
    stage
}
fn picture(frame: &Frame, size: [u32; 2]) -> SoftwareFramebuffer {
    let mut frame = frame.clone();
    frame.clear = [0., 0., 0., 1.];
    let mut image = SoftwareFramebuffer::new(size[0], size[1]).unwrap();
    image.render_with_workers(&frame, 1).unwrap();
    image
}
fn red_pixels(im: &SoftwareFramebuffer) -> usize {
    im.pixels()
        .iter()
        .filter(|p| p[0] > 200 && p[1] == 0 && p[2] == 0)
        .count()
}
fn cameras() -> [(&'static str, Mat4, f32, f32); 2] {
    [
        ("identity", Mat4::IDENTITY, 0.5, 1.),
        (
            "perspective",
            Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 1., 20.).unwrap(),
            -8.,
            8.,
        ),
    ]
}
fn frame(stage: &Stage, projection: Mat4, cull: bool) -> Frame {
    stage
        .extract_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO, cull)
        .unwrap()
}
fn compare(
    stage: &Stage,
    projection: Mat4,
    size: [u32; 2],
    pixel: [u32; 2],
    label: &str,
    expected_red: Option<usize>,
    expect_culled: bool,
) {
    compare_frames(
        |cull| frame(stage, projection, cull),
        size,
        pixel,
        label,
        expected_red,
        expect_culled,
    );
}

fn compare_frames(
    extract: impl Fn(bool) -> Frame,
    size: [u32; 2],
    pixel: [u32; 2],
    label: &str,
    expected_red: Option<usize>,
    expect_culled: bool,
) {
    let full = extract(false);
    let culled = extract(true);
    let a = picture(&full, size);
    let b = picture(&culled, size);
    let one_off_a = full.pick_pixel(pixel, size).unwrap();
    let one_off_b = culled.pick_pixel(pixel, size).unwrap();
    let prepared_a = full.pixel_picker(size).unwrap().pick_pixel(pixel).unwrap();
    let prepared_b = culled
        .pixel_picker(size)
        .unwrap()
        .pick_pixel(pixel)
        .unwrap();
    let count = red_pixels(&a);
    println!(
        "{label}: draws full/culled={}/{} red full/culled={count}/{} color_exact={} depth_exact={} pick={}/{}",
        full.draws.len(),
        culled.draws.len(),
        red_pixels(&b),
        a.pixels() == b.pixels(),
        a.depth() == b.depth(),
        one_off_a.is_some(),
        one_off_b.is_some()
    );
    if let Some(expected) = expected_red {
        assert_eq!(count, expected, "{label}: meaningful analytic coverage");
    } else {
        assert!(count > 0, "{label}: meaningful large control");
    }
    if count > 0 {
        assert!(
            one_off_a.is_some(),
            "{label}: sample on actual raster geometry"
        );
    }
    assert_eq!(a.pixels(), b.pixels(), "{label}: culling changed color");
    assert_eq!(a.depth(), b.depth(), "{label}: culling changed depth");
    assert_eq!(one_off_a, one_off_b, "{label}: one-off pick");
    assert_eq!(prepared_a, prepared_b, "{label}: prepared pick");
    assert_eq!(one_off_a, prepared_a, "{label}: prepared oracle");
    assert_eq!(picture(&extract(true), size), b, "{label}: warm extraction");
    if expect_culled {
        assert!(culled.draws.is_empty(), "{label}: far object still culled");
    }
}

#[test]
fn smallest_world_sprite_reaches_view_from_just_outside_camera() {
    let n = 128;
    let edge = 1. + 0.25 * 2. / n as f32;
    for (name, projection, z, scale) in cameras() {
        for (label, x, side, units, anchor, count, far) in [
            (
                "edge tiny world",
                edge,
                0.001,
                SizeUnit::World,
                [1., 0.5],
                Some(1),
                false,
            ),
            (
                "inside tiny world",
                0.,
                0.001,
                SizeUnit::World,
                [1., 0.5],
                Some(1),
                false,
            ),
            (
                "edge tiny pixel",
                edge,
                0.001,
                SizeUnit::Pixels,
                [1., 0.5],
                Some(1),
                false,
            ),
            (
                "far tiny world",
                5.,
                0.001,
                SizeUnit::World,
                [1., 0.5],
                Some(0),
                true,
            ),
            (
                "edge large world",
                edge,
                0.4,
                SizeUnit::World,
                [1., 0.5],
                None,
                false,
            ),
            (
                "edge tiny centered",
                edge,
                0.001,
                SizeUnit::World,
                [0.5, 0.5],
                Some(0),
                false,
            ),
        ] {
            let style = PointStyle {
                size: [side; 2],
                units,
                anchor,
                ..Default::default()
            };
            let stage = point_stage(Vec3::new(x * scale, -scale / n as f32, z), style);
            // The public physical spread (used by inspection) is not
            // enlarged by this viewport-independent Stage-only remedy.
            let physical = frame(&stage, projection, false).draws[0].spread().unwrap();
            assert_eq!(physical.1, units);
            if units == SizeUnit::World {
                assert!(physical.0 < side * 2.);
            }
            let p = [if x == 0. { n / 2 - 1 } else { n - 1 }, n / 2];
            compare(
                &stage,
                projection,
                [n, n],
                p,
                &format!("{name} {label}"),
                count,
                far,
            );
        }
    }
}

#[test]
fn one_row_and_rotated_sprite_controls_use_same_snapshot_semantics() {
    for (name, projection, z, scale) in cameras() {
        let style = PointStyle {
            size: [0.001; 2],
            anchor: [1., 0.5],
            ..Default::default()
        };
        let stage = point_stage(Vec3::new(1.5 * scale, 0., z), style);
        compare(
            &stage,
            projection,
            [1, 1],
            [0, 0],
            &format!("{name} one row"),
            Some(1),
            false,
        );

        // A rotated centered 1px square reaches sqrt(2)/2 pixels while
        // the ordinary centered, unrotated control above reaches only .5.
        let style = PointStyle {
            anchor: [0.5; 2],
            rotation: std::f32::consts::FRAC_PI_4,
            ..style
        };
        let n = 128;
        let x = 1. + 0.1 * 2. / n as f32;
        let stage = point_stage(Vec3::new(x * scale, -scale / n as f32, z), style);
        compare(
            &stage,
            projection,
            [n, n],
            [n - 1, n / 2],
            &format!("{name} rotated corner"),
            Some(1),
            false,
        );
    }
}

#[test]
fn nonstandard_projection_retains_unknown_world_style_footprint() {
    let mut skew = Mat4::IDENTITY;
    skew.elements[4] = 0.25;
    let style = PointStyle {
        size: [0.001; 2],
        anchor: [1., 0.5],
        ..Default::default()
    };
    let stage = point_stage(Vec3::new(5., 0., 0.5), style);
    // Nonstandard camera has no matching-viewport footprint proof.
    assert_eq!(frame(&stage, skew, true).draws.len(), 1);
    compare(
        &stage,
        skew,
        [32, 32],
        [31, 16],
        "skew unknown",
        Some(0),
        false,
    );
}

#[test]
fn minimum_width_line_miter_can_reach_edge() {
    let n = 128;
    for (name, projection, z, scale) in cameras() {
        // A right-angle polyline whose closest point is above the view.
        // It forms a 1px miter that reaches .707 pixels from the apex.
        let at = |x: f32, y: f32| {
            Vec3::new(
                (2.0 * x / n as f32 - 1.0) * scale,
                (1.0 - 2.0 * y / n as f32) * scale,
                z,
            )
        };
        let mut stage = Stage::default();
        let mesh = stage.meshes.insert(
            MeshData::from_lines(
                [at(53.5, -10.05), at(63.5, -0.05), at(73.5, -10.05)]
                    .map(vertex)
                    .to_vec(),
                vec![0, 1, 1, 2],
            )
            .unwrap(),
        );
        let mat = stage.materials.insert(Material {
            base_color: [1., 0., 0., 1.],
            line: Some(LineStyle {
                width: 0.0001,
                units: SizeUnit::World,
                ..Default::default()
            }),
            ..Default::default()
        });
        let node = stage.scene.add_root(Node::new("world line")).unwrap();
        stage.attach(node, mesh, mat).unwrap();
        compare(
            &stage,
            projection,
            [n, n],
            [63, 0],
            &format!("{name} tiny miter"),
            Some(1),
            false,
        );
    }
}

#[test]
fn translated_and_zoomed_camera_cancellation_keeps_existing_visible_draws() {
    // In the actual f32 clip transform, x cancels to exactly zero.
    // A f64 dot using represented f32 plane coefficients instead would
    // put the point outside the camera by more than a pixel-floor margin.
    for (x, half) in [(1e9_f32, 10.0_f32 / 3.0), (1e6, 10.0 / 999.0)] {
        let eye = Vec3::new(x, 0., 0.);
        let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
        let projection = Mat4::orthographic_rh_zo(-half, half, -half, half, 0., 10.).unwrap();
        let vp = projection.mul_mat4(view);
        let at = Vec3::new(x, 0., -5.);
        let clip = vp.transform_vec4([at.x, at.y, at.z, 1.]);
        assert_eq!(clip, [0., 0., 0.5, 1.]);
        // Show this isn't just the origin camera: the exact represented
        // f64 row terms do not cancel, because the renderer rounds in f32.
        let unclipped_x = f64::from(vp.elements[0]) * f64::from(x) + f64::from(vp.elements[12]);
        assert!(unclipped_x > 1.5);
        let stage = point_stage(
            at,
            PointStyle {
                size: [0.001; 2],
                ..Default::default()
            },
        );
        let extract = |cull| {
            stage
                .extract_with_camera(view, projection, eye, cull)
                .unwrap()
        };
        assert_eq!(extract(true).draws.len(), 1);
        compare_frames(
            extract,
            [127, 127],
            [63, 63],
            &format!("translated camera x={x} half={half}"),
            Some(if x == 1e9 { 1 } else { 49 }),
            false,
        );
    }
}

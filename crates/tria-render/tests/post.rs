//! Outlines and lens effects of whole frames on the CPU renderer.
use tria_camera::PerspectiveCamera;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    Frame, FrameError, Material, PostProcessConfig, SoftwareFramebuffer, Stage, ToneMapMode,
};
use tria_scene::{Node, NodeId};

const SIZE: usize = 100;

fn quad(stage: &mut Stage, parent: Option<NodeId>, half: f32, at: Vec3, red: f32) -> NodeId {
    let mesh = stage
        .meshes
        .insert(MeshData::plane(2.0 * half, 2.0 * half).unwrap());
    let material = stage.materials.insert(Material {
        base_color: [red, 0.2, 0.1, 1.0],
        unlit: true,
        ..Default::default()
    });
    let mut node = Node::new("");
    node.transform_mut().set_translation(at);
    let id = match parent {
        Some(parent) => stage.scene.add_child(parent, node).unwrap(),
        None => stage.scene.add_root(node).unwrap(),
    };
    stage.attach(id, mesh, material).unwrap();
    id
}

/// One pixel is 0.1 units wide. The eye is at z = 10.
fn camera() -> (Mat4, Vec3) {
    let eye = Vec3::Z * 10.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-5.0, 5.0, -5.0, 5.0, 0.1, 50.0).unwrap();
    (projection.mul_mat4(view), eye)
}

fn frame(stage: &Stage) -> Frame {
    let (clip, eye) = camera();
    stage.frame(clip, eye).unwrap()
}

fn render(frame: &Frame) -> SoftwareFramebuffer {
    let mut image = SoftwareFramebuffer::new(SIZE as u32, SIZE as u32).unwrap();
    image.render(frame).unwrap();
    image
}

/// Red for a visible outline, blue for a hidden one.
fn outlined(stage: &mut Stage, width: f32) {
    stage.post_process.outline_width = width;
    stage.post_process.outline_color = [1.0, 0.0, 0.0, 1.0];
    stage.post_process.outline_hidden_color = [0.0, 0.0, 1.0, 1.0];
}

#[test]
fn an_outline_has_its_width_and_changes_nothing_else() {
    let mut stage = Stage::default();
    let node = quad(&mut stage, None, 2.0, Vec3::ZERO, 0.6);
    let plain = render(&frame(&stage));
    for width in [1, 3, 8] {
        outlined(&mut stage, width as f32);
        assert_eq!(render(&frame(&stage)), plain, "nothing is selected");
        stage.set_node_selected(node, true).unwrap();
        let image = render(&frame(&stage));
        let red = |x: usize, y: usize| image.pixels()[y * SIZE + x] == [255, 0, 0, 255];
        // The quad covers pixels 30 to 69.
        let row = (0..SIZE).filter(|&x| red(x, 50)).collect::<Vec<_>>();
        let expected = (30 - width..30).chain(70..70 + width).collect::<Vec<_>>();
        assert_eq!(row, expected);
        let column = (0..SIZE).filter(|&y| red(50, y)).collect::<Vec<_>>();
        assert_eq!(column, expected);
        for (i, (a, b)) in image.pixels().iter().zip(plain.pixels()).enumerate() {
            let near = |v: usize| (29 - width..71 + width).contains(&v);
            let inside = |v: usize| (30..70).contains(&v);
            let (x, y) = (i % SIZE, i / SIZE);
            if (inside(x) && inside(y)) || !near(x) || !near(y) {
                assert_eq!(a, b, "pixel {x}, {y}");
            }
        }
        stage.clear_selection();
    }
}

#[test]
fn hidden_parts_get_their_own_outline_color() {
    let mut stage = Stage::default();
    let node = quad(&mut stage, None, 2.0, Vec3::ZERO, 0.6);
    // Covers the right half, from the middle to pixel 89.
    quad(&mut stage, None, 2.0, Vec3::new(2.0, 0.0, 1.0), 0.1);
    outlined(&mut stage, 2.0);
    stage.set_node_selected(node, true).unwrap();
    let image = render(&frame(&stage));
    let at = |x: usize, y: usize| image.pixels()[y * SIZE + x];
    assert_eq!([at(28, 50), at(29, 50)], [[255, 0, 0, 255]; 2]);
    assert_eq!([at(70, 50), at(71, 50)], [[0, 0, 255, 255]; 2]);
    assert_eq!([at(40, 28), at(40, 71)], [[255, 0, 0, 255]; 2]);
    assert_eq!([at(60, 28), at(60, 71)], [[0, 0, 255, 255]; 2]);

    // Without a color for hidden parts only the visible side keeps its line.
    stage.post_process.outline_hidden_color[3] = 0.0;
    let image = render(&frame(&stage));
    let blue = |p: &&[u8; 4]| p[2] > 200;
    assert_eq!(image.pixels().iter().filter(blue).count(), 0);
}

#[test]
fn a_selected_group_outlines_everything_below_it() {
    let mut stage = Stage::default();
    let group = stage.scene.add_root(Node::new("group")).unwrap();
    let inner = stage.scene.add_child(group, Node::new("inner")).unwrap();
    quad(&mut stage, Some(inner), 1.0, Vec3::new(-2.0, 0.0, 0.0), 0.6);
    quad(&mut stage, None, 1.0, Vec3::new(2.0, 0.0, 0.0), 0.6);
    assert!(!frame(&stage).has_outline());
    stage.set_node_selected(group, true).unwrap();
    assert!(stage.is_node_selected(group) && !stage.is_node_selected(inner));
    assert_eq!(stage.selected_nodes().collect::<Vec<_>>(), [group]);
    let selected = |stage: &Stage| {
        let frame = frame(stage);
        frame.draws.iter().filter(|d| frame.outlines(d)).count()
    };
    assert_eq!(selected(&stage), 1);
    stage.set_node_selected(group, false).unwrap();
    assert_eq!(selected(&stage), 0);

    stage.set_node_selected(group, true).unwrap();
    stage.scene.remove_subtree(group).unwrap();
    stage.prune();
    assert_eq!(stage.selected_nodes().count(), 0);
    assert_eq!(
        stage.set_node_selected(group, true),
        Err(FrameError::StaleResource(group))
    );
}

#[test]
fn every_worker_count_writes_the_same_image() {
    let mut stage = Stage::default();
    let node = quad(&mut stage, None, 1.0, Vec3::new(-1.0, 0.5, 4.0), 0.9);
    quad(&mut stage, None, 6.0, Vec3::new(0.0, 0.0, -20.0), 0.3);
    stage.set_node_selected(node, true).unwrap();
    stage.post_process = PostProcessConfig {
        dof_enabled: true,
        dof_focus_distance: 12.0,
        dof_aperture: 0.05,
        motion_blur_enabled: true,
        film_grain: 0.5,
        ..PostProcessConfig::cinematic()
    };
    let eye = Vec3::new(0.0, 0.0, 10.0);
    let camera = |x: f32| {
        PerspectiveCamera::new(eye, Vec3::X * x, Vec3::Y, 0.8, 1.0, 0.1, 100.0)
            .and_then(|c| c.view_projection_matrix())
            .unwrap()
    };
    stage.record_temporal_history(camera(0.5)).unwrap();
    let frame = stage.frame(camera(0.0), eye).unwrap();
    let mut images = [1, 3, 8].map(|workers| {
        let mut image = SoftwareFramebuffer::new(160, 160).unwrap();
        image.render_with_workers(&frame, workers).unwrap();
        image
    });
    assert_eq!(images[0], images[1]);
    assert_eq!(images[0], images[2]);
    let [first, ..] = &mut images;
    let once = first.clone();
    first.render(&frame).unwrap();
    assert_eq!(*first, once, "equal frames give equal images");
}

#[test]
fn tiny_and_odd_images_render() {
    let mut stage = Stage::default();
    let node = quad(&mut stage, None, 2.0, Vec3::ZERO, 0.6);
    stage.set_node_selected(node, true).unwrap();
    stage.post_process = PostProcessConfig {
        dof_enabled: true,
        dof_focus_distance: 2.0,
        dof_aperture: 1.0,
        dof_max_blur: 0.1,
        motion_blur_enabled: true,
        outline_width: 16.0,
        ..PostProcessConfig::cinematic()
    };
    stage
        .record_temporal_history(Mat4::from_translation(Vec3::X * 0.1).mul_mat4(camera().0))
        .unwrap();
    for (width, height) in [(1, 1), (1, 9), (2, 3), (7, 1), (131, 65)] {
        let mut image = SoftwareFramebuffer::new(width, height).unwrap();
        image.render(&frame(&stage)).unwrap();
    }
}

#[test]
fn values_out_of_range_name_their_field() {
    type Change = fn(&mut PostProcessConfig);
    let cases: [(&str, Change); 9] = [
        ("dof_focus_distance", |p| p.dof_focus_distance = 0.0),
        ("dof_aperture", |p| p.dof_aperture = -0.1),
        ("dof_max_blur", |p| p.dof_max_blur = 0.11),
        ("motion_blur_shutter", |p| p.motion_blur_shutter = 1.5),
        ("film_grain", |p| p.film_grain = f32::NAN),
        ("outline_width", |p| p.outline_width = 16.5),
        ("outline_width", |p| p.outline_width = -1.0),
        ("outline_color", |p| p.outline_color[2] = 1.5),
        ("outline_hidden_color", |p| p.outline_hidden_color[3] = -0.5),
    ];
    for (field, change) in cases {
        let mut config = PostProcessConfig::default();
        config.validate().unwrap();
        change(&mut config);
        let error = config.validate().unwrap_err();
        assert_eq!(error.code(), "invalid_effect");
        assert!(error.to_string().contains(&format!("`{field}`")), "{error}");
    }
}

/// This is a display-encoded reference; a missing or doubled sRGB transfer is visible here.
#[test]
fn agx_hdr_patch_reaches_the_reference_display_color() {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::ZERO);
    frame.clear = [1.0, 0.125, 0.0025, 1.0];
    frame.post_process.tone_map = ToneMapMode::AgX;
    frame.post_process.exposure = 4.0;
    let image = render(&frame);
    // Reference (4, 0.5, 0.01) is (0.990849, 0.522830, 0.313858) in linear sRGB.
    assert!(image.pixels().iter().all(|p| *p == [254, 191, 152, 255]));
}

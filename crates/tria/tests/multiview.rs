//! A multi-view rig renders through the unchanged camera-aware Stage API.
use tria::prelude::*;

fn attach(stage: &mut Stage, mesh: MeshData, at: Vec3, color: [f32; 4]) {
    let mesh = stage.meshes.insert(mesh);
    let mat = stage.materials.insert(Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    });
    let mut node = Node::new("");
    node.transform_mut().set_translation(at);
    let id = stage.scene.add_root(node).unwrap();
    stage.attach(id, mesh, mat).unwrap();
}

fn render(stage: &Stage, view: CameraView, width: u32, height: u32) -> SoftwareFramebuffer {
    let frame = stage
        .extract_with_camera(
            view.view_matrix(),
            view.projection_matrix(),
            view.eye(),
            true,
        )
        .unwrap();
    let mut buffer = SoftwareFramebuffer::new(width, height).unwrap();
    buffer.render(&frame).unwrap();
    buffer
}

#[test]
fn cube_faces_render_distinct_world_axes_and_depth() {
    let eye = Vec3::new(4.0, 3.0, 2.0);
    let cube = CubeCamera::new(eye, 0.1, 10.0).unwrap();
    let colors = [
        [1.0, 0.0, 0.0, 1.0],
        [0.0, 1.0, 0.0, 1.0],
        [0.0, 0.0, 1.0, 1.0],
        [1.0, 1.0, 0.0, 1.0],
        [0.0, 1.0, 1.0, 1.0],
        [1.0, 0.0, 1.0, 1.0],
    ];
    let mut stage = Stage::default();
    for (face, color) in CubeFace::ALL.into_iter().zip(colors) {
        attach(
            &mut stage,
            MeshData::cuboid(1.0, 1.0, 1.0).unwrap(),
            eye + face.forward() * 3.0,
            color,
        );
    }
    for (view, color) in cube.faces().into_iter().zip(colors) {
        let framebuffer = render(&stage, view, 65, 65);
        let center = 32 * 65 + 32;
        assert_eq!(
            framebuffer.pixels()[center],
            color.map(|x| (x * 255.0) as u8)
        );
        assert!(framebuffer.depth()[center] > 0.0 && framebuffer.depth()[center] < 1.0);
    }
}

fn marker_center(buffer: &SoftwareFramebuffer, color: [u8; 4]) -> (f32, f32) {
    let (mut n, mut sx, mut sy) = (0, 0, 0);
    for (index, pixel) in buffer.pixels().iter().enumerate() {
        if *pixel == color {
            n += 1;
            sx += index % 200;
            sy += index / 200;
        }
    }
    assert!(n > 0, "the marker must render");
    (sx as f32 / n as f32, sy as f32 / n as f32)
}

#[test]
fn stereo_render_disparities_agree_with_frustum_math() {
    let center = PerspectiveCamera::new(
        Vec3::ZERO,
        -Vec3::Z,
        Vec3::Y,
        std::f32::consts::FRAC_PI_2,
        200.0 / 120.0,
        0.1,
        20.0,
    )
    .unwrap();
    let rig = StereoCamera::new(center, 0.8, Some(4.0)).unwrap();
    let colors = [
        [1.0, 0.0, 0.0, 1.0],
        [0.0, 1.0, 0.0, 1.0],
        [0.0, 0.0, 1.0, 1.0],
    ];
    let mut stage = Stage::default();
    for ((depth, y), color) in [(2.0, 0.9), (4.0, 0.0), (8.0, -2.5)]
        .into_iter()
        .zip(colors)
    {
        attach(
            &mut stage,
            MeshData::plane(0.8, 0.8).unwrap(),
            Vec3::new(0.0, y, -depth),
            color,
        );
    }
    let left = render(&stage, rig.eye(StereoEye::Left), 200, 120);
    let right = render(&stage, rig.eye(StereoEye::Right), 200, 120);
    for (color, disparity) in colors.into_iter().zip([12.0, 0.0, -6.0]) {
        let color = color.map(|x| (x * 255.0) as u8);
        let (lx, ly) = marker_center(&left, color);
        let (rx, ry) = marker_center(&right, color);
        assert!(
            (lx - rx - disparity).abs() <= 1.0,
            "expected {disparity} px, got {}",
            lx - rx
        );
        assert!((ly - ry).abs() <= 1.0, "vertical disparity on {color:?}");
    }
}

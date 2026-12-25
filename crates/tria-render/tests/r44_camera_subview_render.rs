//! R44: bounded unlit tile rendering, scene culling and exact selection.
use tria_camera::{CameraView, OrthographicCamera, PerspectiveCamera};
use tria_geometry::MeshData;
use tria_math::Vec3;
use tria_render::{Frame, Material, SoftwareFramebuffer, Stage};
use tria_scene::{Node, NodeId};

fn extract(stage: &Stage, view: CameraView) -> Frame {
    stage
        .extract_with_camera(
            view.view_matrix(),
            view.projection_matrix(),
            view.eye(),
            true,
        )
        .unwrap()
}

#[test]
fn tiled_unlit_scene_preserves_quadrant_culling_pixel_centers_and_exact_stitch() {
    let mut stage = Stage::default();
    let mesh = stage.meshes.insert(MeshData::plane(0.75, 0.75).unwrap());
    let mut ids: Vec<NodeId> = Vec::new();
    for (pos, color) in [
        (Vec3::new(-2., 2., -4.), [1., 0., 0., 1.]),
        (Vec3::new(2., 2., -4.), [0., 1., 0., 1.]),
        (Vec3::new(-2., -2., -4.), [0., 0., 1., 1.]),
        (Vec3::new(2., -2., -4.), [1., 1., 0., 1.]),
    ] {
        let mut node = Node::new("quadrant");
        node.transform_mut().set_translation(pos);
        let id = stage.scene.add_root(node).unwrap();
        let material = stage.materials.insert(Material {
            base_color: color,
            unlit: true,
            ..Default::default()
        });
        stage.attach(id, mesh, material).unwrap();
        ids.push(id);
    }
    let perspective = PerspectiveCamera::new(
        Vec3::ZERO,
        -Vec3::Z,
        Vec3::Y,
        core::f32::consts::FRAC_PI_2,
        1.,
        1.,
        16.,
    )
    .unwrap()
    .snapshot()
    .unwrap();
    let ortho = OrthographicCamera::new(Vec3::ZERO, -Vec3::Z, Vec3::Y, -4., 4., -4., 4., 1., 16.)
        .unwrap()
        .snapshot()
        .unwrap();
    for (label, base) in [("perspective", perspective), ("orthographic", ortho)] {
        let f = extract(&stage, base);
        assert_eq!(f.draws.len(), 4);
        let mut full = SoftwareFramebuffer::new(64, 64).unwrap();
        full.render_with_workers(&f, 1).unwrap();
        let mut covered = 0;
        let mut pixels = 0;
        for (i, (offset, ndc)) in [
            ([0_u32, 0], [-0.5, 0.5]),
            ([32, 0], [0.5, 0.5]),
            ([0, 32], [-0.5, -0.5]),
            ([32, 32], [0.5, -0.5]),
        ]
        .into_iter()
        .enumerate()
        {
            let tile = base.sub_view([64, 64], offset, [32, 32]).unwrap();
            let tf = extract(&stage, tile);
            assert_eq!(tf.draws.len(), 1, "{label} tile {i}");
            assert_eq!(tf.draws[0].node, ids[i]);
            let a = tf.pick(tile.ray_from_ndc(0., 0.).unwrap()).unwrap();
            let b = f.pick(base.ray_from_ndc(ndc[0], ndc[1]).unwrap()).unwrap();
            assert_eq!(a.node, ids[i]);
            assert_eq!(a.node, b.node);
            assert!((a.position - b.position).length() < 2e-5);
            let pair = [
                tf.pick_pixel([16, 16], [32, 32]).unwrap().unwrap(),
                f.pick_pixel([offset[0] + 16, offset[1] + 16], [64, 64])
                    .unwrap()
                    .unwrap(),
            ];
            assert_eq!(pair[0].node, ids[i]);
            assert_eq!(pair[0].node, pair[1].node);
            let mut fb = SoftwareFramebuffer::new(32, 32).unwrap();
            fb.render_with_workers(&tf, 4).unwrap();
            for y in 0..32 {
                for x in 0..32 {
                    let small = y * 32 + x;
                    let big = (offset[1] as usize + y) * 64 + offset[0] as usize + x;
                    assert_eq!(
                        fb.pixels()[small],
                        full.pixels()[big],
                        "{label} tile {i}, ({x},{y})"
                    );
                    assert_eq!(
                        fb.depth()[small].to_bits(),
                        full.depth()[big].to_bits(),
                        "{label} tile {i}, ({x},{y})"
                    );
                    covered += usize::from(fb.depth()[small] < 1.);
                    pixels += 1;
                }
            }
        }
        assert_eq!(pixels, 4096);
        assert!(covered > 64);
        assert_eq!(covered, full.depth().iter().filter(|&&d| d < 1.).count());
        println!(
            "R44_SUBVIEW_STITCH camera={label} pixels={pixels} covered={covered} cull=4 pick=4 rgba_depth=exact"
        );
    }
}

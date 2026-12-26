//! R60 prospective native world-radius picking baseline. This is an additive
//! capability gap, not a regression: R59 deliberately excludes raw LineList
//! and PointList from the triangle ray pickers. No future API is used here.
use std::sync::Arc;

use tria_geometry::{MeshData, Ray, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [64, 64];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];

fn v(p: [f32; 3], uv: [f32; 2]) -> Vertex {
    Vertex {
        position: Vec3::new(p[0], p[1], p[2]),
        normal: Vec3::Z,
        uv,
    }
}

fn material(color: [f32; 4]) -> Material {
    Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    }
}

fn append(
    frame: &mut Frame,
    scene: &mut Scene,
    mesh: MeshData,
    mat: Material,
    model: Mat4,
) {
    let node = scene.add_root(Node::new("raw radius witness")).unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(mat), model).unwrap());
}

fn empty_frame() -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0., 0., 0., 1.];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.layer_mask = 1;
    frame
}

fn line_mesh() -> MeshData {
    // First pair is a true zero-length source segment, but beyond the far
    // clip and proposed ordinary picking interval. The visible second pair
    // is source segment ordinal 1 with endpoint indices [2, 0], not [0, 1].
    MeshData::from_lines(
        vec![
            v([0.5, 0.125, 0.375], [1., 0.75]),
            v([0., 0., 2.], [0.75, 0.25]),
            v([-0.5, 0.125, 0.375], [0., 0.25]),
            v([0., -0.75, 0.25], [0.5, 0.5]), // unindexed
        ],
        vec![1, 1, 2, 0],
    )
    .unwrap()
}

fn point_mesh() -> MeshData {
    // First occurrence is outside the viewport and far from the world ray.
    // The visible second and third occurrences repeat index 1.
    MeshData::from_points(
        vec![
            v([-2., 0., 0.25], [0., 0.]),
            v([0.125, 0., 0.25], [0.375, 0.625]),
            v([0.0, -0.5, 0.125], [0.5, 0.]), // unindexed
        ],
        vec![0, 1, 1],
    )
    .unwrap()
}

fn fixture() -> (Frame, Scene) {
    let mut frame = empty_frame();
    let mut scene = Scene::new();
    append(
        &mut frame,
        &mut scene,
        line_mesh(),
        material([1., 0., 0., 1.]),
        Mat4::IDENTITY,
    );
    append(
        &mut frame,
        &mut scene,
        point_mesh(),
        material([0., 1., 0., 1.]),
        Mat4::IDENTITY,
    );
    (frame, scene)
}

fn forward(x: f32, y: f32) -> Ray {
    Ray::new(Vec3::new(x, y, 0.), Vec3::Z).unwrap()
}

fn fnv(bytes: impl IntoIterator<Item = u8>) -> u64 {
    bytes.into_iter().fold(0xcbf29ce484222325u64, |h, b| {
        (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}

#[test]
fn rendered_raw_line_and_point_are_absent_from_legacy_world_triangle_pickers() {
    let (frame, _) = fixture();
    let mut one = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    let mut four = one.clone();
    one.render_with_workers(&frame, 1).unwrap();
    four.render_with_workers(&frame, 4).unwrap();
    assert_eq!(one, four);

    // Independent dyadic identity projection, 64×64 viewport:
    // segment endpoints x=16,48; y=28, z=0.375, 32 equal DDA intervals.
    // Point x=36,y=32,z=.25. Nothing else is indexed and inside clip.
    let mut line_pixels = 0;
    let mut point_pixels = 0;
    for y in 0..SIZE[1] {
        for x in 0..SIZE[0] {
            let off = (y * SIZE[0] + x) as usize;
            let (color, depth) = if y == 28 && (16..=48).contains(&x) {
                line_pixels += 1;
                (RED, 0.375f32)
            } else if [x, y] == [36, 32] {
                point_pixels += 1;
                (GREEN, 0.25f32)
            } else {
                (BLACK, 1.0f32)
            };
            assert_eq!(one.pixels()[off], color, "{x},{y}");
            assert_eq!(one.depth()[off].to_bits(), depth.to_bits(), "{x},{y}");
        }
    }
    assert_eq!((line_pixels, point_pixels), (33, 1));

    let prepared = frame.picker().unwrap();
    // First ray crosses the actual rendered line exactly; second crosses
    // the actual rendered point exactly. Third passes 1/8 world unit from
    // both raw primitives. All deliberately omit raw topology today.
    for ray in [forward(0., 0.125), forward(0.125, 0.), forward(0., 0.)] {
        assert_eq!(frame.pick(ray), None);
        assert_eq!(prepared.pick(ray), None);
    }

    // R59 introduced the point-only pixel query; its existing behavior
    // must remain unchanged by any separate world-radius query.
    let point = frame.pick_raw_point_pixel([36, 32], SIZE).unwrap().unwrap();
    assert_eq!((point.draw, point.occurrence, point.vertex), (1, 1, 1));
    assert_eq!(point.position, Vec3::new(0.125, 0., 0.25));
    assert_eq!(point.depth, 0.25);
    assert_eq!(point.uv, [0.375, 0.625]);
    assert_eq!(frame.pick_raw_point_pixel([32, 28], SIZE).unwrap(), None);
    let pixel_prepared = frame.pixel_picker(SIZE).unwrap();
    for pixel in [[32, 28], [36, 32]] {
        assert_eq!(frame.pick_pixel(pixel, SIZE).unwrap(), None);
        assert_eq!(pixel_prepared.pick_pixel(pixel).unwrap(), None);
    }

    let depth = one.depth().iter().flat_map(|d| d.to_bits().to_le_bytes());
    println!(
        "R60_RAW_RAY_LEGACY line_pixels={line_pixels} point_pixels={point_pixels} direct_none=3 prepared_none=3 old_pixel_none=4 raw_point_pixel_hit=1 raw_point_pixel_line_none=1 workers_equal=true rgba={:016x} depth={:016x}",
        fnv(one.rgba8().iter().copied()),
        fnv(depth.clone()),
    );
    if let Some(dir) = std::env::var_os("TRIA_R60_RAW_RAY_EVIDENCE") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::write(dir.join("raw-radius-gap.rgba"), one.rgba8()).unwrap();
        std::fs::write(
            dir.join("raw-radius-gap.depth-f32le"),
            depth.collect::<Vec<_>>(),
        )
        .unwrap();
    }
}

#[test]
fn legacy_world_triangle_queries_keep_nearest_triangle_amid_raw_draws() {
    let (mut frame, mut scene) = fixture();
    append(
        &mut frame,
        &mut scene,
        MeshData::plane(0.5, 0.5).unwrap(),
        material([1.; 4]),
        Mat4::from_translation(Vec3::Z * 0.625),
    );
    let ray = forward(0., 0.125);
    let hit = frame.pick(ray).unwrap();
    assert_eq!(hit.draw, 2);
    assert_eq!(hit.node, frame.draws[2].node);
    assert_eq!(hit.position, Vec3::new(0., 0.125, 0.625));
    assert_eq!(hit.distance, 0.625);
    assert_eq!(frame.picker().unwrap().pick(ray), Some(hit));
    println!("R60_RAW_RAY_TRIANGLE draw=2 distance=0.625 old_direct=1 old_prepared=1");
}

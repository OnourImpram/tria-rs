//! Test-first capability witness: raw native points really cover the declared
//! pixel, while the existing triangle/styled-primitive pickers intentionally
//! omit them. This is the old documented contract, not a pre-existing bug.
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, FrameError, Material, PickPrimitive, PointStyle, SizeUnit, SkinPalette,
    SoftwareFramebuffer, ToneMapMode,
};
use tria_scene::{Node, Scene};

const SIZE: [u32; 2] = [65, 49];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const CYAN: [u8; 4] = [0, 255, 255, 255];
const MAGENTA: [u8; 4] = [255, 0, 255, 255];
const YELLOW: [u8; 4] = [255, 255, 0, 255];
const WHITE: [u8; 4] = [255; 4];

#[derive(Clone, Copy, Debug)]
struct Expected {
    pixel: [u32; 2],
    draw: usize,
    occurrence: usize,
    vertex: u32,
    position: Vec3,
    uv: [f32; 2],
    // Independently derived from the represented identity coordinates or
    // the analytic perspective formula; no use of renderer projection.
    depth: f32,
    rgba: [u8; 4],
}

fn vertex(p: [f32; 3], uv: [f32; 2]) -> Vertex {
    Vertex {
        position: Vec3::new(p[0], p[1], p[2]),
        normal: Vec3::Z,
        uv,
    }
}

type AuthoredPoint = ([f32; 3], [f32; 2], [u8; 4]);
fn point_mesh(points: &[AuthoredPoint], indices: &[u32]) -> MeshData {
    MeshData::from_points(
        points.iter().map(|&(p, uv, _)| vertex(p, uv)).collect(),
        indices.to_vec(),
    )
    .unwrap()
    .with_colors(
        points
            .iter()
            .map(|&(_, _, rgba)| rgba.map(|x| f32::from(x) / 255.0))
            .collect(),
    )
    .unwrap()
}

fn raw_frame() -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z);
    frame.clear = [0., 0., 0., 1.];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.layer_mask = 1;
    frame
}

fn solid() -> Material {
    Material {
        base_color: [1.; 4],
        unlit: true,
        ..Default::default()
    }
}

fn append(frame: &mut Frame, scene: &mut Scene, mesh: MeshData, material: Material, model: Mat4) {
    let node = scene.add_root(Node::new("point witness")).unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), model).unwrap());
}

fn expected(
    pixel: [u32; 2],
    (draw, occurrence, vertex): (usize, usize, u32),
    p: [f32; 3],
    uv: [f32; 2],
    depth: f32,
    rgba: [u8; 4],
) -> Expected {
    Expected {
        pixel,
        draw,
        occurrence,
        vertex,
        position: Vec3::new(p[0], p[1], p[2]),
        uv,
        depth,
        rgba,
    }
}

fn indexed(reverse: bool) -> (Frame, Vec<Expected>) {
    let mut frame = raw_frame();
    let mut scene = Scene::new();
    let a = [-0.25, 0.25, 0.375];
    let a_uv = [0.125, 0.625];
    let tie_uv = [0.75, 0.125];
    let b = [0.25, -0.25, 0.5];
    let b_near = [0.25, -0.25, 0.25];
    let b_uv = [0.625, 0.25];
    let left_top = [-1., 1., 0.25];
    let near = [0., 0., 0.];
    let first = point_mesh(
        &[
            (a, a_uv, RED),         // index 0: occurrence 1
            (a, [0.5, 0.5], GREEN), // index 1: tied but later
            ([-0.25, 0.25, 0.75], [0., 0.], BLUE),
            (b, [0., 0.], CYAN),
            (left_top, [0., 1.], WHITE),
            ([1., 0.75, 0.25], [0., 0.], WHITE), // right edge outside
            ([-0.75, -1., 0.25], [0., 0.], WHITE), // bottom edge outside
            (near, [0.5, 0.5], YELLOW),
            ([0.5, 0.5, 1.], [0., 0.], WHITE), // strict far depth
            ([0.5, 0., -0.25], [0., 0.], WHITE),
            ([0.5, -0.5, 1.25], [0., 0.], WHITE),
            ([-0.5, 0., 0.25], [0., 0.], WHITE), // unindexed
            ([-1.25, 0., 0.25], [0., 0.], WHITE),
            ([0., 1.25, 0.25], [0., 0.], WHITE),
        ],
        &[2, 0, 1, 0, 3, 4, 5, 6, 7, 8, 9, 10, 12, 13],
    );
    let second = point_mesh(&[(a, tie_uv, MAGENTA), (b_near, b_uv, GREEN)], &[1, 0]);
    for mesh in if reverse {
        [second, first]
    } else {
        [first, second]
    } {
        append(&mut frame, &mut scene, mesh, solid(), Mat4::IDENTITY);
    }
    // A closer indexed point must not participate on an excluded layer.
    append(
        &mut frame,
        &mut scene,
        point_mesh(&[([-0.25, 0.25, 0.125], [0., 0.], WHITE)], &[0]),
        solid(),
        Mat4::IDENTITY,
    );
    frame.draws[2].layer_mask = 2;
    let a_hit = if reverse {
        expected([24, 18], (0, 1, 0), a, tie_uv, a[2], MAGENTA)
    } else {
        expected([24, 18], (0, 1, 0), a, a_uv, a[2], RED)
    };
    (
        frame,
        vec![
            a_hit,
            expected(
                [40, 30],
                (usize::from(!reverse), 0, 1),
                b_near,
                b_uv,
                b_near[2],
                GREEN,
            ),
            expected(
                [0, 0],
                (usize::from(reverse), 5, 4),
                left_top,
                [0., 1.],
                0.25,
                WHITE,
            ),
            expected(
                [32, 24],
                (usize::from(reverse), 8, 7),
                near,
                [0.5, 0.5],
                0.,
                YELLOW,
            ),
        ],
    )
}

fn transformed() -> (Frame, Vec<Expected>) {
    let mut frame = raw_frame();
    let mut scene = Scene::new();
    let uv = [0.25, 0.75];
    let model = Mat4::from_translation(Vec3::new(-0.5, 0.375, 0.25))
        .mul_mat4(Mat4::from_scale(Vec3::new(2., 0.5, 1.)));
    append(
        &mut frame,
        &mut scene,
        point_mesh(&[([0.125, -0.25, 0.125], uv, BLUE)], &[0]),
        solid(),
        model,
    );
    (
        frame,
        vec![expected(
            [24, 18],
            (0, 0, 0),
            [-0.25, 0.25, 0.375],
            uv,
            0.375,
            BLUE,
        )],
    )
}

fn posed(morph: bool, skin: bool) -> (Frame, Vec<Expected>) {
    let mut frame = raw_frame();
    let mut scene = Scene::new();
    let uv = [0.375, 0.625];
    let mesh = point_mesh(&[([0., 0., 0.25], uv, CYAN)], &[0])
        .with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.25, 0., 0.]],
            ..Default::default()
        }])
        .unwrap()
        .with_skinning(vec![[0; 4]], vec![[1., 0., 0., 0.]])
        .unwrap();
    frame
        .skin_palettes
        .push(SkinPalette::new(vec![Mat4::from_translation(
            Vec3::Y * 0.25,
        )]));
    append(
        &mut frame,
        &mut scene,
        mesh,
        solid(),
        Mat4::from_translation(-Vec3::X * 0.5),
    );
    frame.draws[0].morph_weights = vec![if morph { 1. } else { 0. }];
    frame.draws[0].skin_index = skin.then_some(0);
    let x = if morph { -0.25 } else { -0.5 };
    let y = if skin { 0.25 } else { 0. };
    let pixel = [if morph { 24 } else { 16 }, if skin { 18 } else { 24 }];
    (
        frame,
        vec![expected(pixel, (0, 0, 0), [x, y, 0.25], uv, 0.25, CYAN)],
    )
}

fn perspective(jitter: bool) -> (Frame, Vec<Expected>) {
    let mut frame = raw_frame();
    frame.view_projection =
        Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 0.25, 8.).unwrap();
    frame.prev_view_projection = frame.view_projection;
    if jitter {
        frame.apply_subpixel_jitter([0.17, -0.13]).unwrap();
    }
    let mut scene = Scene::new();
    let center = [0., 0., -2.];
    let side = [1., 1., -4.];
    let uv = [0.25, 0.625];
    append(
        &mut frame,
        &mut scene,
        point_mesh(
            &[
                ([0., 0., -4.], [0., 0.], BLUE),
                (center, uv, RED),
                (side, uv, GREEN),
                ([0., 0., 1.], [0., 0.], WHITE),     // negative W
                ([0., 0., -0.125], [0., 0.], WHITE), // before near
                ([-2., 0., -16.], [0., 0.], WHITE),  // beyond far
                ([-5., 0., -2.], [0., 0.], WHITE),   // outside X
            ],
            &[0, 1, 2, 3, 4, 5, 6],
        ),
        solid(),
        Mat4::IDENTITY,
    );
    let depth = |d: f64| ((8. - 2. / d) / 7.75) as f32;
    (
        frame,
        vec![
            expected([32, 24], (0, 1, 1), center, uv, depth(2.), RED),
            expected([40, 18], (0, 2, 2), side, uv, depth(4.), GREEN),
        ],
    )
}

fn fnv(bytes: impl IntoIterator<Item = u8>) -> u64 {
    bytes.into_iter().fold(0xcbf29ce484222325u64, |h, b| {
        (h ^ u64::from(b)).wrapping_mul(0x100000001b3)
    })
}

fn prove_old_contract(name: &str, frame: &Frame, oracle: &[Expected]) {
    let mut single = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    let mut multi = single.clone();
    single.render_with_workers(frame, 1).unwrap();
    multi.render_with_workers(frame, 4).unwrap();
    assert_eq!(single, multi, "{name}: worker parity");
    let prepared = frame.pixel_picker(SIZE).unwrap();
    let mut covered = 0;
    for y in 0..SIZE[1] {
        for x in 0..SIZE[0] {
            let pixel = [x, y];
            let i = (y * SIZE[0] + x) as usize;
            let e = oracle.iter().find(|e| e.pixel == pixel);
            let actual_depth = single.depth()[i];
            assert_eq!(
                single.pixels()[i],
                e.map_or(BLACK, |e| e.rgba),
                "{name} {pixel:?}"
            );
            if let Some(e) = e {
                covered += 1;
                assert!((actual_depth - e.depth).abs() <= 2.0e-7, "{name} {pixel:?}");
                if e.position.z >= 0.0 {
                    assert_eq!(
                        actual_depth.to_bits(),
                        e.depth.to_bits(),
                        "{name} {pixel:?}"
                    );
                }
                println!(
                    "R59_POINT_TARGET {name} {x} {y} expected_draw={} expected_occurrence={} expected_vertex={} expected_world={:?} expected_uv={:?} actual_depth={:08x} actual_rgba={:?}",
                    e.draw,
                    e.occurrence,
                    e.vertex,
                    e.position,
                    e.uv,
                    actual_depth.to_bits(),
                    single.pixels()[i]
                );
            } else {
                assert_eq!(actual_depth.to_bits(), 1.0f32.to_bits(), "{name} {pixel:?}");
            }
            assert_eq!(
                frame.pick_pixel(pixel, SIZE).unwrap(),
                None,
                "{name} direct {pixel:?}"
            );
            assert_eq!(
                prepared.pick_pixel(pixel).unwrap(),
                None,
                "{name} prepared {pixel:?}"
            );
        }
    }
    assert_eq!(covered, oracle.len());
    let depth_bytes = single
        .depth()
        .iter()
        .flat_map(|d| d.to_bits().to_le_bytes());
    println!(
        "R59_POINT_BASELINE {name} covered={covered} direct_none=3185 prepared_none=3185 workers_equal=true rgba={:016x} depth={:016x}",
        fnv(single.rgba8().iter().copied()),
        fnv(depth_bytes.clone())
    );
    if let Some(dir) = std::env::var_os("TRIA_R59_RAW_DIR") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::write(dir.join(format!("{name}.rgba")), single.rgba8()).unwrap();
        std::fs::write(
            dir.join(format!("{name}.depth-f32le")),
            depth_bytes.collect::<Vec<_>>(),
        )
        .unwrap();
    }
}

#[test]
fn indexed_raw_points_render_exact_pixels_but_legacy_geometric_pickers_omit_them() {
    for (name, (frame, oracle)) in [
        ("indexed", indexed(false)),
        ("indexed-reversed", indexed(true)),
        ("transformed", transformed()),
        ("rest", posed(false, false)),
        ("morphed", posed(true, false)),
        ("skinned", posed(false, true)),
        ("posed", posed(true, true)),
        ("perspective", perspective(false)),
        ("perspective-jitter", perspective(true)),
    ] {
        prove_old_contract(name, &frame, &oracle);
    }
}

#[test]
fn legacy_styled_pixel_and_triangle_queries_stay_supported() {
    let mut frame = raw_frame();
    let mut scene = Scene::new();
    append(
        &mut frame,
        &mut scene,
        point_mesh(&[([0., 0., 0.25], [0., 0.], WHITE)], &[0]),
        Material {
            point: Some(PointStyle {
                size: [6., 6.],
                units: SizeUnit::Pixels,
                ..Default::default()
            }),
            ..solid()
        },
        Mat4::IDENTITY,
    );
    append(
        &mut frame,
        &mut scene,
        MeshData::plane(0.5, 0.5).unwrap(),
        solid(),
        Mat4::from_translation(Vec3::new(-0.5, 0.0, 0.5)),
    );
    // Raw point-only behavior is an additive API, not a change to these hits.
    let prepared = frame.pixel_picker(SIZE).unwrap();
    for (pixel, draw, depth) in [([32, 24], 0, 0.25f32), ([16, 24], 1, 0.5)] {
        let hit = frame.pick_pixel(pixel, SIZE).unwrap().unwrap();
        assert_eq!(hit.draw, draw);
        assert_eq!(hit.depth.to_bits(), depth.to_bits());
        assert_eq!(prepared.pick_pixel(pixel).unwrap(), Some(hit));
        match hit.primitive {
            PickPrimitive::FlatTriangle(_) => assert_eq!(draw, 0),
            PickPrimitive::Triangle(_) => assert_eq!(draw, 1),
        }
    }
    assert_eq!(prepared.pick_pixel([65, 24]).unwrap(), None);
    assert_eq!(frame.pick_pixel([65, 24], SIZE).unwrap(), None);
    for invalid in [[0, 49], [65, 0], [4097, 4096]] {
        assert!(matches!(
            frame.pick_pixel([0, 0], invalid),
            Err(FrameError::Size)
        ));
        assert!(matches!(frame.pixel_picker(invalid), Err(FrameError::Size)));
    }
    println!("R59_POINT_LEGACY styled=1 triangle=1 outside=2 invalid_size=6");
}

// Additive API contract. The separate legacy tests above remain unchanged.
// These calls were compiled against R58 first and rejected as missing APIs; the
// old renderer's actual visible-point baseline is not a defect-red test.
#[test]
fn raw_point_pixel_query_reports_original_index_and_world_hit() {
    for (name, (frame, oracle)) in [
        ("indexed", indexed(false)),
        ("indexed-reversed", indexed(true)),
        ("transformed", transformed()),
        ("rest", posed(false, false)),
        ("morphed", posed(true, false)),
        ("skinned", posed(false, true)),
        ("posed", posed(true, true)),
        ("perspective", perspective(false)),
        ("perspective-jitter", perspective(true)),
    ] {
        let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
        image.render(&frame).unwrap();
        for y in 0..SIZE[1] {
            for x in 0..SIZE[0] {
                let pixel = [x, y];
                let e = oracle.iter().find(|e| e.pixel == pixel);
                let hit = frame.pick_raw_point_pixel(pixel, SIZE).unwrap();
                match (e, hit) {
                    (Some(e), Some(hit)) => {
                        assert_eq!(hit.node, frame.draws[e.draw].node, "{name} {pixel:?}");
                        assert_eq!(hit.draw, e.draw, "{name} {pixel:?}");
                        assert_eq!(hit.occurrence, e.occurrence, "{name} {pixel:?}");
                        assert_eq!(hit.vertex, e.vertex, "{name} {pixel:?}");
                        assert_eq!(hit.position, e.position, "{name} {pixel:?}");
                        assert_eq!(hit.uv, e.uv, "{name} {pixel:?}");
                        assert!((hit.depth - e.depth).abs() <= 2.0e-7, "{name} {pixel:?}");
                        assert_eq!(
                            hit.depth.to_bits(),
                            image.depth()[(y * SIZE[0] + x) as usize].to_bits(),
                            "{name} {pixel:?}"
                        );
                        println!(
                            "R59_POINT_QUERY {name} {x} {y} draw={} occurrence={} vertex={} world={:?} uv={:?} depth={:08x}",
                            hit.draw,
                            hit.occurrence,
                            hit.vertex,
                            hit.position,
                            hit.uv,
                            hit.depth.to_bits()
                        );
                    }
                    (None, None) => (),
                    (_, _) => panic!("{name} {pixel:?}: incorrect point hit coverage"),
                }
            }
        }
        assert_eq!(
            frame.pick_raw_point_pixel([SIZE[0], 0], SIZE).unwrap(),
            None
        );
        assert_eq!(
            frame.pick_raw_point_pixel([0, SIZE[1]], SIZE).unwrap(),
            None
        );
        for size in [[0, 49], [65, 0], [4097, 4096]] {
            assert!(matches!(
                frame.pick_raw_point_pixel([0, 0], size),
                Err(FrameError::Size)
            ));
        }
        println!(
            "R59_POINT_ADDITIVE {name} exact_hits={} exact_misses={} outside=2 invalid_size=3",
            oracle.len(),
            3185 - oracle.len()
        );
    }
}

#[test]
fn raw_point_queries_are_geometric_not_composited_visibility() {
    let mut frame = raw_frame();
    let mut scene = Scene::new();
    let center = [32, 24];
    // A real opaque triangle covers the raw point behind it. It is still a
    // geometric point hit, not the final visible owner of the rendered pixel.
    append(
        &mut frame,
        &mut scene,
        MeshData::plane(0.5, 0.5).unwrap(),
        solid(),
        Mat4::from_translation(Vec3::Z * 0.125),
    );
    append(
        &mut frame,
        &mut scene,
        point_mesh(&[([0., 0., 0.5], [0.25, 0.75], RED)], &[0]),
        solid(),
        Mat4::IDENTITY,
    );
    // Styled points and unstyled lines are outside this new point-only API.
    append(
        &mut frame,
        &mut scene,
        point_mesh(&[([0., 0., 0.25], [0., 0.], GREEN)], &[0]),
        Material {
            point: Some(PointStyle {
                size: [6., 6.],
                units: SizeUnit::Pixels,
                ..Default::default()
            }),
            ..solid()
        },
        Mat4::IDENTITY,
    );
    append(
        &mut frame,
        &mut scene,
        MeshData::from_lines(
            vec![
                vertex([-0.25, 0., 0.375], [0., 0.]),
                vertex([0.25, 0., 0.375], [1., 0.]),
            ],
            vec![0, 1],
        )
        .unwrap(),
        solid(),
        Mat4::IDENTITY,
    );
    let mut image = SoftwareFramebuffer::new(SIZE[0], SIZE[1]).unwrap();
    image.render(&frame).unwrap();
    assert_eq!(image.depth()[(24 * SIZE[0] + 32) as usize], 0.125);
    assert_eq!(frame.pick_pixel(center, SIZE).unwrap().unwrap().draw, 0);
    let hit = frame.pick_raw_point_pixel(center, SIZE).unwrap().unwrap();
    assert_eq!((hit.draw, hit.occurrence, hit.vertex), (1, 0, 0));
    assert_eq!(hit.position, Vec3::Z * 0.5);
    assert_eq!(hit.depth, 0.5);
    assert_eq!(hit.uv, [0.25, 0.75]);
    frame.draws.remove(1);
    assert_eq!(frame.pick_raw_point_pixel(center, SIZE).unwrap(), None);
    // A fully transparent raw point is still a geometric hit. The API does not
    // make alpha-test or blend/depth-buffer claims.
    append(
        &mut frame,
        &mut scene,
        point_mesh(&[([0., 0., 0.375], [0.25, 0.75], WHITE)], &[0]),
        Material {
            base_color: [1., 1., 1., 0.],
            blend: true,
            base_color_uv: tria_render::TextureTransform {
                offset: [0.125, 0.25],
                scale: [2., 0.5],
                rotation: 0.,
            },
            ..solid()
        },
        Mat4::IDENTITY,
    );
    let blended = frame.pick_raw_point_pixel(center, SIZE).unwrap().unwrap();
    assert_eq!(blended.draw, 3);
    assert_eq!(blended.depth, 0.375);
    assert_eq!(blended.uv, [0.25, 0.75]);
    let mut invalid = frame.clone();
    invalid.eye.x = f32::NAN;
    assert!(matches!(
        invalid.pick_raw_point_pixel(center, SIZE),
        Err(FrameError::InvalidCamera)
    ));
    println!(
        "R59_POINT_SCOPE occluded_geometry=1 styled_excluded=1 line_excluded=1 transparent_geometry=1 original_uv=1 invalid_camera=1"
    );
}

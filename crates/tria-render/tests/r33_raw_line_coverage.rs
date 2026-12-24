//! Test-only R33 CPU DDA coverage witness. A non-depth-writing source
//! segment must composite at most once at each covered pixel. Two authored
//! segments still composite twice. This is not a GPU coverage-parity test.
use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{DebugLineBatch, Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];

#[derive(Clone, Copy, Debug)]
enum Policy {
    RawBlend,
    DebugScene,
    DebugOverlay,
    Opaque,
    Mask,
}

const NON_WRITING: [Policy; 3] = [Policy::RawBlend, Policy::DebugScene, Policy::DebugOverlay];

struct Case {
    name: &'static str,
    a: [f32; 2],
    b: [f32; 2],
    pixels: &'static [(u32, u32)],
    probe: (u32, u32),
    duplicate: bool,
}

const CASES: [Case; 3] = [
    Case {
        name: "subpixel",
        a: [32.25, 32.25],
        b: [32.75, 32.75],
        pixels: &[(32, 32)],
        probe: (32, 32),
        duplicate: true,
    },
    Case {
        name: "fractional_diagonal",
        a: [32.25, 30.25],
        b: [36.5, 34.5],
        pixels: &[(32, 30), (33, 31), (34, 32), (35, 33), (36, 34)],
        probe: (33, 31),
        duplicate: true,
    },
    Case {
        name: "integer_horizontal",
        a: [8.5, 32.5],
        b: [12.5, 32.5],
        pixels: &[(8, 32), (9, 32), (10, 32), (11, 32), (12, 32)],
        probe: (8, 32),
        duplicate: false,
    },
];

fn position(pixel: [f32; 2], depth: f32) -> Vec3 {
    let [x, y] = pixel;
    Vec3::new(
        x * (2.0 / SIZE as f32) - 1.0,
        1.0 - y * (2.0 / SIZE as f32),
        depth,
    )
}

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.0; 2],
    }
}

fn material(policy: Policy, alpha: f32) -> Material {
    let material = Material {
        unlit: true,
        base_color: [1.0, 0.0, 0.0, alpha],
        blend: matches!(
            policy,
            Policy::RawBlend | Policy::DebugScene | Policy::DebugOverlay
        ),
        alpha_cutoff: matches!(policy, Policy::Mask).then_some(0.5),
        double_sided: true,
        ..Default::default()
    };
    if matches!(policy, Policy::Opaque | Policy::Mask) {
        assert!(!material.alpha_blended(), "writing control material");
    }
    material
}

fn add(frame: &mut Frame, scene: &mut Scene, mesh: MeshData, material: Material) {
    let node = scene.add_root(Node::new("DDA probe")).unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
}

fn base_frame(blocker: bool) -> (Frame, Scene) {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    let mut scene = Scene::new();
    if blocker {
        let mesh = MeshData::plane(1.8, 1.8).unwrap();
        // Use a transform to place the ordinary opaque plane at depth .5,
        // rather than changing the geometry or the viewport.
        let node = scene.add_root(Node::new("opaque depth control")).unwrap();
        frame.draws.push(
            Draw::new(
                node,
                Arc::new(mesh),
                Arc::new(Material {
                    unlit: true,
                    base_color: [0.0, 0.0, 1.0, 1.0],
                    double_sided: true,
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::Z * 0.5),
            )
            .unwrap(),
        );
    }
    (frame, scene)
}

fn line_frame(
    case: &Case,
    policy: Policy,
    reverse: bool,
    copies: u32,
    alpha: f32,
    depths: [f32; 2],
    blocker: bool,
) -> Frame {
    let (mut frame, mut scene) = base_frame(blocker);
    let mut endpoints = [position(case.a, depths[0]), position(case.b, depths[1])];
    if reverse {
        endpoints.swap(0, 1);
    }
    let [a, b] = endpoints;
    match policy {
        Policy::DebugScene | Policy::DebugOverlay => {
            let mut batch = DebugLineBatch {
                depth_test: matches!(policy, Policy::DebugScene),
                ..Default::default()
            };
            for _ in 0..copies {
                batch.push_line(a, b, [1.0, 0.0, 0.0, alpha]);
            }
            frame.debug_lines.push(batch);
        }
        _ => {
            let indices = (0..copies).flat_map(|_| [0, 1]).collect();
            let mesh = MeshData::from_lines(vec![vertex(a), vertex(b)], indices).unwrap();
            add(&mut frame, &mut scene, mesh, material(policy, alpha));
        }
    }
    frame.sort();
    frame
}

fn point_frame(
    case: &Case,
    policy: Policy,
    copies: u32,
    alpha: f32,
    depth: f32,
    blocker: bool,
) -> Frame {
    let (mut frame, mut scene) = base_frame(blocker);
    // Explicit, hand-enumerated pixel centers, not another line/DDA
    // implementation. Each point is exactly one same-backend contribution.
    let vertices = case
        .pixels
        .iter()
        .map(|&(x, y)| vertex(position([x as f32 + 0.5, y as f32 + 0.5], depth)))
        .collect();
    let count = case.pixels.len() as u32;
    let indices = (0..copies).flat_map(|_| 0..count).collect();
    let mesh = MeshData::from_points(vertices, indices).unwrap();
    add(&mut frame, &mut scene, mesh, material(policy, alpha));
    frame.sort();
    frame
}

fn image(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut out = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    out.render_with_workers(frame, workers).unwrap();
    out
}

fn index((x, y): (u32, u32)) -> usize {
    (y * SIZE + x) as usize
}

fn reference_red(policy: Policy, alpha: f32, copies: u32) -> u8 {
    if matches!(policy, Policy::Opaque | Policy::Mask) {
        return 255;
    }
    match (alpha, copies) {
        (0.0, _) => 0,
        (0.5, 1) => 188, // linear .5, encoded to sRGB
        (0.5, 2) => 225, // two authored .5 contributions: linear .75
        (1.0, _) => 255,
        _ => unreachable!(),
    }
}

fn check_clear_case(
    case: &Case,
    policy: Policy,
    reverse: bool,
    copies: u32,
    alpha: f32,
    witness: bool,
) -> usize {
    let expected = image(&point_frame(case, policy, copies, alpha, 0.25, false), 1);
    let frame = line_frame(case, policy, reverse, copies, alpha, [0.25; 2], false);
    let actual = image(&frame, 1);
    let worker_control = image(&frame, 4);
    assert_eq!(worker_control.pixels(), actual.pixels(), "worker color");
    assert_eq!(worker_control.depth(), actual.depth(), "worker depth");
    let red = reference_red(policy, alpha, copies);
    let intended: Vec<_> = case.pixels.iter().copied().map(index).collect();
    for (i, pixel) in expected.pixels().iter().enumerate() {
        let reference = if intended.contains(&i) {
            [red, 0, 0, 255]
        } else {
            BLACK
        };
        assert_eq!(*pixel, reference, "independent point coverage or color");
        assert_eq!(
            actual.pixels()[i] != BLACK,
            reference != BLACK,
            "unchanged covered pixel set"
        );
    }
    assert_eq!(actual.depth(), expected.depth(), "exact depth policy");
    if matches!(policy, Policy::Opaque | Policy::Mask) {
        for (i, &d) in expected.depth().iter().enumerate() {
            assert_eq!(d, if intended.contains(&i) { 0.25 } else { 1.0 });
        }
    } else {
        assert!(actual.depth().iter().all(|&d| d == 1.0));
    }
    let diff = actual
        .pixels()
        .iter()
        .zip(expected.pixels())
        .filter(|(a, b)| a != b)
        .count();
    let prefix = if witness {
        "R33_DDA_WITNESS"
    } else {
        "R33_DDA_CONTROL"
    };
    println!(
        "{prefix} case={} policy={policy:?} reverse={reverse} copies={copies} alpha_bits={:08x} coverage={} pixel_diff={diff} depth_diff=0 worker_exact=true actual={:?} reference={:?}",
        case.name,
        alpha.to_bits(),
        if red == 0 { 0 } else { case.pixels.len() },
        actual.pixels()[index(case.probe)],
        expected.pixels()[index(case.probe)]
    );
    diff
}

#[test]
fn cpu_nonwriting_line_composites_once_per_source_segment_pixel() {
    // The integer-length control has one DDA visit per pixel. The two
    // fractional geometries intentionally encounter one pixel twice.
    // Two *authored* segments must still accumulate two contributions.
    let mut failures = 0;
    let mut witnesses = 0;
    for case in &CASES {
        for policy in NON_WRITING {
            for reverse in [false, true] {
                for copies in [1, 2] {
                    let diff = check_clear_case(case, policy, reverse, copies, 0.5, case.duplicate);
                    if case.duplicate {
                        witnesses += 1;
                        if diff != 0 {
                            failures += 1;
                        }
                    } else {
                        assert_eq!(diff, 0, "integer-length positive control");
                    }
                }
            }
        }
    }

    // Zero/full alpha and depth-writing OPAQUE/MASK cannot gain or lose
    // pixels, depth, or color due to a non-writing blend correction.
    for policy in NON_WRITING {
        for reverse in [false, true] {
            for alpha in [0.0, 1.0] {
                assert_eq!(
                    check_clear_case(&CASES[0], policy, reverse, 1, alpha, false),
                    0
                );
            }
        }
    }
    for case in &CASES[..2] {
        for policy in [Policy::Opaque, Policy::Mask] {
            let alpha = if matches!(policy, Policy::Opaque) {
                1.0 // Non-masked tint alpha < 1 implicitly blends.
            } else {
                0.5 // Explicit equal-cutoff MASK remains depth-writing.
            };
            for reverse in [false, true] {
                assert_eq!(check_clear_case(case, policy, reverse, 1, alpha, false), 0);
            }
        }
    }

    // One subpixel segment has two samples at the same pixel, but the far
    // one fails the ordinary scene depth test. Reversing the segment makes
    // the failing sample first. Do not mark the pixel as drawn before a
    // candidate passes depth (or discard the passing later contribution).
    let case = &CASES[0];
    let expected = image(&point_frame(case, Policy::RawBlend, 1, 0.5, 0.4, true), 1);
    assert_eq!(expected.pixels()[index(case.probe)], [188, 0, 188, 255]);
    assert_eq!(expected.depth()[index(case.probe)], 0.5);
    for policy in [Policy::RawBlend, Policy::DebugScene] {
        for reverse in [false, true] {
            let actual = image(
                &line_frame(case, policy, reverse, 1, 0.5, [0.4, 0.6], true),
                1,
            );
            let color = actual
                .pixels()
                .iter()
                .zip(expected.pixels())
                .filter(|(a, b)| a != b)
                .count();
            let depth = actual
                .depth()
                .iter()
                .zip(expected.depth())
                .filter(|(a, b)| a != b)
                .count();
            println!(
                "R33_DDA_DEPTH_CONTROL policy={policy:?} reverse={reverse} pixel_diff={color} depth_diff={depth} actual={:?} reference={:?}",
                actual.pixels()[index(case.probe)],
                expected.pixels()[index(case.probe)]
            );
            assert_eq!((color, depth), (0, 0), "rejected-first depth control");
        }
    }

    println!("R33_DDA_SUMMARY witnesses={witnesses} differing={failures} controls=36");
    assert_eq!(witnesses, 24);
    assert_eq!(
        failures, 0,
        "raw non-writing DDA must composite each source segment at most once per covered pixel"
    );
}

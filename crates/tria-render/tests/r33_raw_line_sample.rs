//! Exact same-backend reference for R33's deterministic representative
//! among repeated, depth-accepted CPU DDA line samples.
use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{DebugLineBatch, Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

const SIZE: u32 = 64;
const A: [f32; 4] = [1.0, 0.0, 0.0, 0.25];
const B: [f32; 4] = [0.0, 1.0, 0.0, 0.75];
const ZERO: [f32; 4] = [0.0, 1.0, 0.0, 0.0];

#[derive(Clone, Copy, Debug)]
enum Policy {
    RawBlend,
    DebugScene,
    DebugOverlay,
}

type Point = ((u32, u32), [f32; 4]);

struct Case {
    name: &'static str,
    frame: Frame,
    vertices: [Vec3; 2],
    colors: [[f32; 4]; 2],
    reference: Vec<Point>,
    probe: (u32, u32),
    expected_probe: [u8; 4],
}

fn neutral(mut frame: Frame) -> Frame {
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn identity_frame() -> Frame {
    neutral(Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0))
}

fn perspective_frame(near: f32, far: f32) -> Frame {
    let mut projection =
        Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, near, far).unwrap();
    projection.elements[0] = 1.0;
    projection.elements[5] = 1.0;
    neutral(Frame::new_with_camera(
        Mat4::IDENTITY,
        projection,
        Vec3::ZERO,
    ))
}

fn ndc([x, y]: [f32; 2]) -> [f32; 2] {
    [x * (2.0 / SIZE as f32) - 1.0, 1.0 - y * (2.0 / SIZE as f32)]
}

fn ortho(pixel: [f32; 2], z: f32) -> Vec3 {
    let [x, y] = ndc(pixel);
    Vec3::new(x, y, z)
}

fn perspective(pixel: [f32; 2], w: f32) -> Vec3 {
    let [x, y] = ndc(pixel);
    Vec3::new(x * w, y * w, -w)
}

fn simple(
    name: &'static str,
    vertices: [Vec3; 2],
    colors: [[f32; 4]; 2],
    chosen: [f32; 4],
    expected_probe: [u8; 4],
) -> Case {
    Case {
        name,
        frame: identity_frame(),
        vertices,
        colors,
        reference: vec![((32, 32), chosen)],
        probe: (32, 32),
        expected_probe,
    }
}

fn cases() -> [Case; 7] {
    let center = [32.5, 32.5];
    [
        // Both visits cover (32,32); B is closer to its center.
        simple(
            "nearest",
            [ortho([32.125, 32.5], 0.25), ortho([32.75, 32.5], 0.25)],
            [A, B],
            B,
            [0, 225, 0, 255],
        ),
        // Exact distance tie, then lower screen x.
        simple(
            "spatial_tie",
            [ortho([32.25, 32.5], 0.25), ortho([32.75, 32.5], 0.25)],
            [A, B],
            A,
            [137, 0, 0, 255],
        ),
        // Both visits project to the same exact center; choose nearer z.
        simple(
            "depth_tie",
            [ortho(center, 0.25), ortho(center, 0.75)],
            [A, B],
            A,
            [137, 0, 0, 255],
        ),
        // At coincident screen and depth, the deterministic RGBA tie picks
        // B (lower red component), not whichever vertex arrived last.
        simple(
            "rgba_tie",
            [ortho(center, 0.25); 2],
            [A, B],
            B,
            [0, 225, 0, 255],
        ),
        // Zero alpha is a valid sample at the closer position, not a
        // discarded candidate that should yield to a farther red sample.
        simple(
            "zero_alpha",
            [ortho([32.125, 32.5], 0.25), ortho(center, 0.25)],
            [A, ZERO],
            ZERO,
            [0, 0, 0, 255],
        ),
        Case {
            name: "perspective",
            frame: perspective_frame(0.5, 8.0),
            vertices: [
                perspective([32.25, 30.25], 2.0),
                perspective([35.5, 33.5], 4.0),
            ],
            colors: [A, B],
            // Four intervals, t=0, .25, .5, .75, 1.  Pixel (33,31)
            // has two visits at .25/.5; .5 is closest to center.
            // Analytic perspective weights at .5 are 2/3,1/3
            // and at .75 are 2/5,3/5, independent of the line path.
            reference: vec![
                ((32, 30), A),
                ((33, 31), [2.0 / 3.0, 1.0 / 3.0, 0.0, 5.0 / 12.0]),
                ((34, 32), [0.4, 0.6, 0.0, 0.55]),
                ((35, 33), B),
            ],
            probe: (33, 31),
            expected_probe: [144, 104, 0, 255],
        },
        Case {
            name: "near_clipped",
            frame: perspective_frame(0.5, 1.0),
            // W=.25/.75, clip Z=2W−1, so near clip t=.5 exactly.
            // A' projects to (32.5,32.5), B to (32.75,32.5).
            // A' is the nearest represented pixel-center sample.
            vertices: [
                Vec3::new(-1.0 / 512.0, -1.0 / 256.0, -0.25),
                perspective([32.75, 32.5], 0.75),
            ],
            colors: [A, B],
            reference: vec![((32, 32), [0.5, 0.5, 0.0, 0.5])],
            probe: (32, 32),
            expected_probe: [137, 137, 0, 255],
        },
    ]
}

fn vertex(position: Vec3) -> Vertex {
    Vertex {
        position,
        normal: Vec3::Z,
        uv: [0.0; 2],
    }
}

fn add(frame: &mut Frame, mesh: MeshData) {
    let node = Scene::new().add_root(Node::new("varying DDA")).unwrap();
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(Material {
                base_color: [1.0; 4],
                unlit: true,
                blend: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
        )
        .unwrap(),
    );
}

fn line_frame(case: &Case, policy: Policy, reverse: bool) -> Frame {
    let mut frame = case.frame.clone();
    let mut vertices = case.vertices;
    let mut colors = case.colors;
    if reverse {
        vertices.swap(0, 1);
        colors.swap(0, 1);
    }
    let [a, b] = vertices;
    match policy {
        Policy::RawBlend => {
            let mesh = MeshData::from_lines(vec![vertex(a), vertex(b)], vec![0, 1])
                .unwrap()
                .with_colors(colors.to_vec())
                .unwrap();
            add(&mut frame, mesh);
        }
        Policy::DebugScene | Policy::DebugOverlay => {
            let mut batch = DebugLineBatch {
                depth_test: matches!(policy, Policy::DebugScene),
                ..Default::default()
            };
            batch.push_line(a, b, colors[0]);
            batch.vertices[1].color = colors[1];
            frame.debug_lines.push(batch);
        }
    }
    frame.sort();
    frame
}

fn reference_frame(case: &Case) -> Frame {
    let mut frame = identity_frame();
    let vertices = case
        .reference
        .iter()
        .map(|&((x, y), _)| vertex(ortho([x as f32 + 0.5, y as f32 + 0.5], 0.25)))
        .collect();
    let colors = case.reference.iter().map(|&(_, rgba)| rgba).collect();
    let indices = (0..case.reference.len() as u32).collect();
    let mesh = MeshData::from_points(vertices, indices)
        .unwrap()
        .with_colors(colors)
        .unwrap();
    add(&mut frame, mesh);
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

#[test]
fn cpu_nonwriting_line_uses_one_deterministic_accepted_sample() {
    for case in cases() {
        let expected = image(&reference_frame(&case), 1);
        assert_eq!(
            expected.pixels()[index(case.probe)],
            case.expected_probe,
            "independent analytic probe {}",
            case.name
        );
        assert_eq!(
            expected
                .pixels()
                .iter()
                .filter(|&&rgba| rgba != [0, 0, 0, 255])
                .count(),
            case.reference
                .iter()
                .filter(|(_, rgba)| rgba[3] > 0.0)
                .count(),
            "independent analytic coverage {}",
            case.name
        );
        for policy in [Policy::RawBlend, Policy::DebugScene, Policy::DebugOverlay] {
            for reverse in [false, true] {
                let frame = line_frame(&case, policy, reverse);
                let actual = image(&frame, 1);
                let workers = image(&frame, 4);
                let color_diff = actual
                    .pixels()
                    .iter()
                    .zip(expected.pixels())
                    .filter(|(a, b)| a != b)
                    .count();
                let depth_diff = actual
                    .depth()
                    .iter()
                    .zip(expected.depth())
                    .filter(|(a, b)| a != b)
                    .count();
                let worker_exact =
                    workers.pixels() == actual.pixels() && workers.depth() == actual.depth();
                assert!(expected.depth().iter().all(|&z| z == 1.0));
                println!(
                    "R33_DDA_SAMPLE case={} policy={policy:?} reverse={reverse} color_diff={color_diff} depth_diff={depth_diff} worker_exact={worker_exact} actual={:?} reference={:?}",
                    case.name,
                    actual.pixels()[index(case.probe)],
                    expected.pixels()[index(case.probe)]
                );
                assert_eq!(
                    (color_diff, depth_diff, worker_exact),
                    (0, 0, true),
                    "{} {policy:?} {reverse}",
                    case.name
                );
            }
        }
    }
}

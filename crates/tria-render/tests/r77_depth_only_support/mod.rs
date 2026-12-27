//! Independent ordinal/order charts for the old positive and new depth-only API.
use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

pub const SIZE: [u32; 2] = [64, 64];
const CLEAR: [u8; 4] = [0, 0, 0, 0];
const COLORED_CLEAR: [u8; 4] = [137, 0, 99, 128];
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const MAGENTA: [u8; 4] = [255, 0, 255, 255];
const SENTINEL: ([u8; 4], u32) = ([11, 29, 47, 83], 0x7fc0_1234);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Case {
    Early,
    Late,
    NearFirst,
    Only,
    Coplanar,
    Front,
    Back,
    DoubleBack,
    Hidden,
    Multi,
    MultiReverse,
    Disjoint,
    ColoredClear,
    Neutral,
    Clipped,
    Perspective,
    Budget,
}

pub const CASES: [Case; 17] = [
    Case::Early,
    Case::Late,
    Case::NearFirst,
    Case::Only,
    Case::Coplanar,
    Case::Front,
    Case::Back,
    Case::DoubleBack,
    Case::Hidden,
    Case::Multi,
    Case::MultiReverse,
    Case::Disjoint,
    Case::ColoredClear,
    Case::Neutral,
    Case::Clipped,
    Case::Perspective,
    Case::Budget,
];

pub fn name(case: Case) -> &'static str {
    match case {
        Case::Early => "early",
        Case::Late => "late",
        Case::NearFirst => "near-first",
        Case::Only => "only",
        Case::Coplanar => "coplanar",
        Case::Front => "front",
        Case::Back => "back",
        Case::DoubleBack => "double-back",
        Case::Hidden => "hidden",
        Case::Multi => "multi",
        Case::MultiReverse => "multi-reverse",
        Case::Disjoint => "disjoint",
        Case::ColoredClear => "colored-clear",
        Case::Neutral => "neutral",
        Case::Clipped => "clipped",
        Case::Perspective => "perspective",
        Case::Budget => "budget-256",
    }
}

fn mesh(rect: [i32; 4], z: f32, reverse: bool) -> MeshData {
    let [l, t, r, b] = rect;
    let x = |p: i32| p as f32 / 32. - 1.;
    let y = |p: i32| 1. - p as f32 / 32.;
    let vertices = [(l, b), (r, b), (r, t), (l, t)]
        .map(|(px, py)| Vertex {
            position: Vec3::new(x(px), y(py), z),
            normal: Vec3::Z,
            uv: [0., 0.],
        })
        .to_vec();
    let indices = if reverse {
        vec![0, 2, 1, 0, 3, 2]
    } else {
        vec![0, 1, 2, 0, 2, 3]
    };
    MeshData::from_vertices(vertices, indices).unwrap()
}

fn perspective_mesh() -> MeshData {
    let vertices = [
        (-0.5, -0.5, 1.5),
        (0.5, -0.5, 2.5),
        (0.5, 0.5, 2.5),
        (-0.5, 0.5, 1.5),
    ]
    .map(|(x, y, w)| Vertex {
        position: Vec3::new(x * w, y * w, -w),
        normal: Vec3::Z,
        uv: [0., 0.],
    })
    .to_vec();
    MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap()
}

fn push(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: MeshData,
    rgb: [f32; 3],
    layer: u32,
    double_sided: bool,
) -> usize {
    let material = Material {
        unlit: true,
        double_sided,
        base_color: [rgb[0], rgb[1], rgb[2], 1.],
        ..Default::default()
    };
    let node = scene
        .add_root(Node::new("R77 authored occlusion chart"))
        .unwrap();
    let mut draw = Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        });
    draw.layer_mask = layer;
    let index = frame.draws.len();
    frame.draws.push(draw);
    index
}

pub fn chart(case: Case) -> (Frame, Vec<usize>) {
    let mut projection = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 5.).unwrap();
    if case == Case::Perspective {
        projection = Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1., 1., 3.).unwrap();
        projection.elements[0] = 1.;
        projection.elements[5] = 1.;
    }
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.layer_mask = 1;
    frame.clear = if case == Case::ColoredClear {
        [0.25, 0., 0.125, 0.5]
    } else {
        [0.; 4]
    };
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    if case != Case::Neutral {
        frame.post_process.tone_map = ToneMapMode::Linear;
    }
    frame.post_process.outline_width = 0.;
    if case != Case::Perspective {
        for (z, wanted) in [(-1.5, 0.125), (-2., 0.25), (-4., 0.75)] {
            assert_eq!(
                frame.view_projection.transform_vec4([0., 0., z, 1.]),
                [0., 0., wanted, 1.]
            );
        }
    }
    let mut scene = Scene::new();
    let hidden = push(
        &mut scene,
        &mut frame,
        mesh([0, 0, 64, 64], -1.5, false),
        [1., 1., 0.],
        2,
        true,
    );
    assert_eq!(hidden, 0);
    let red = |s: &mut Scene, f: &mut Frame| {
        push(
            s,
            f,
            mesh([16, 16, 48, 48], -2., false),
            [1., 0., 0.],
            1,
            true,
        )
    };
    let blue = |s: &mut Scene, f: &mut Frame, z| {
        push(s, f, mesh([0, 0, 64, 64], z, false), [0., 0., 1.], 1, true)
    };
    let green = |s: &mut Scene, f: &mut Frame| {
        push(
            s,
            f,
            mesh([28, 28, 36, 36], -1.5, false),
            [0., 1., 0.],
            1,
            true,
        )
    };
    let bounds = match case {
        Case::Early | Case::Hidden | Case::Neutral => {
            let blocker = red(&mut scene, &mut frame);
            blue(&mut scene, &mut frame, -4.);
            green(&mut scene, &mut frame);
            vec![if case == Case::Hidden {
                hidden
            } else {
                blocker
            }]
        }
        Case::Late => {
            blue(&mut scene, &mut frame, -4.);
            let blocker = red(&mut scene, &mut frame);
            green(&mut scene, &mut frame);
            vec![blocker]
        }
        Case::NearFirst => {
            green(&mut scene, &mut frame);
            let blocker = red(&mut scene, &mut frame);
            blue(&mut scene, &mut frame, -4.);
            vec![blocker]
        }
        Case::Only | Case::ColoredClear => vec![red(&mut scene, &mut frame)],
        Case::Coplanar => {
            let blocker = red(&mut scene, &mut frame);
            blue(&mut scene, &mut frame, -2.);
            vec![blocker]
        }
        Case::Front | Case::Back | Case::DoubleBack => {
            let blocker = push(
                &mut scene,
                &mut frame,
                mesh([16, 16, 48, 48], -2., case != Case::Front),
                [1., 0., 0.],
                1,
                case == Case::DoubleBack,
            );
            blue(&mut scene, &mut frame, -4.);
            vec![blocker]
        }
        Case::Multi | Case::MultiReverse | Case::Disjoint => {
            let (a, b) = if case == Case::Disjoint {
                ([8, 16, 24, 40], [40, 24, 56, 48])
            } else {
                ([8, 16, 36, 40], [28, 24, 56, 48])
            };
            let a = push(
                &mut scene,
                &mut frame,
                mesh(a, -2., false),
                [1., 0., 0.],
                1,
                true,
            );
            let b = push(
                &mut scene,
                &mut frame,
                mesh(b, -1.5, false),
                [1., 0., 1.],
                1,
                true,
            );
            blue(&mut scene, &mut frame, -4.);
            if case == Case::MultiReverse {
                vec![b, a]
            } else {
                vec![a, b]
            }
        }
        Case::Clipped => {
            let blocker = push(
                &mut scene,
                &mut frame,
                mesh([-8, 20, 24, 44], -2., false),
                [1., 0., 0.],
                1,
                true,
            );
            blue(&mut scene, &mut frame, -4.);
            vec![blocker]
        }
        Case::Perspective => vec![push(
            &mut scene,
            &mut frame,
            perspective_mesh(),
            [1., 0., 0.],
            1,
            true,
        )],
        Case::Budget => {
            red(&mut scene, &mut frame);
            let extra_hidden = frame.draws[hidden].clone();
            frame.draws.resize(256, extra_hidden);
            (0..256).collect()
        }
    };
    assert!(
        !bounds.is_empty() && bounds.len() <= 256 && bounds.iter().all(|&i| i < frame.draws.len())
    );
    frame.validate().unwrap();
    (frame, bounds)
}

// Independent literal pixel-grid expectations, not the authored mesh builder,
// rasterizer, draw request list or triangle arithmetic. Coverage edges are
// between pixel centers. Depth at constant homogeneous z is bit-exact.
fn expected(case: Case, bound: bool, x: u32, y: u32) -> ([u8; 4], f32) {
    let center = (16..48).contains(&x) && (16..48).contains(&y);
    let close = (28..36).contains(&x) && (28..36).contains(&y);
    let clear = if case == Case::ColoredClear {
        COLORED_CLEAR
    } else {
        CLEAR
    };
    let blocker = if bound && case != Case::Hidden {
        clear
    } else {
        RED
    };
    match case {
        Case::Early | Case::NearFirst | Case::Hidden | Case::Neutral => {
            if close {
                (GREEN, 0.125)
            } else if center {
                (blocker, 0.25)
            } else {
                (BLUE, 0.75)
            }
        }
        Case::Late => {
            if close {
                (GREEN, 0.125)
            } else if center {
                (if bound { BLUE } else { RED }, 0.25)
            } else {
                (BLUE, 0.75)
            }
        }
        Case::Only | Case::ColoredClear | Case::Budget => {
            if center {
                (blocker, 0.25)
            } else {
                (clear, 1.)
            }
        }
        Case::Coplanar => {
            if center {
                (blocker, 0.25)
            } else {
                (BLUE, 0.25)
            }
        }
        Case::Front | Case::DoubleBack => {
            if center {
                (blocker, 0.25)
            } else {
                (BLUE, 0.75)
            }
        }
        Case::Back => (BLUE, 0.75),
        Case::Multi | Case::MultiReverse | Case::Disjoint => {
            let left = (if case == Case::Disjoint {
                (8..24).contains(&x)
            } else {
                (8..36).contains(&x)
            }) && (16..40).contains(&y);
            let right = (if case == Case::Disjoint {
                (40..56).contains(&x)
            } else {
                (28..56).contains(&x)
            }) && (24..48).contains(&y);
            if right {
                (if bound { clear } else { MAGENTA }, 0.125)
            } else if left {
                (blocker, 0.25)
            } else {
                (BLUE, 0.75)
            }
        }
        Case::Clipped => {
            if x < 24 && (20..44).contains(&y) {
                (blocker, 0.25)
            } else {
                (BLUE, 0.75)
            }
        }
        Case::Perspective => {
            if center {
                let s = f64::from(2 * x + 1 - 32) / 64.;
                let z = (0.5 + (f64::from(0.9_f32) - 0.5) * s) as f32;
                (blocker, z)
            } else {
                (clear, 1.)
            }
        }
    }
}

// Actual whole-frame counts in palette order [clear, red, blue, green, magenta].
fn counts(case: Case, bound: bool) -> [usize; 5] {
    match (case, bound) {
        (Case::Early | Case::NearFirst | Case::Neutral, true) => [960, 0, 3072, 64, 0],
        (Case::Late, true) => [0, 0, 4032, 64, 0],
        (Case::Early | Case::Late | Case::NearFirst | Case::Hidden | Case::Neutral, _) => {
            [0, 960, 3072, 64, 0]
        }
        (Case::Only | Case::ColoredClear | Case::Perspective | Case::Budget, false) => {
            [3072, 1024, 0, 0, 0]
        }
        (Case::Only | Case::ColoredClear | Case::Perspective | Case::Budget, true) => {
            [4096, 0, 0, 0, 0]
        }
        (Case::Coplanar | Case::Front | Case::DoubleBack, false) => [0, 1024, 3072, 0, 0],
        (Case::Coplanar | Case::Front | Case::DoubleBack, true) => [1024, 0, 3072, 0, 0],
        (Case::Back, _) => [0, 0, 4096, 0, 0],
        (Case::Multi | Case::MultiReverse, false) => [0, 544, 2880, 0, 672],
        (Case::Multi | Case::MultiReverse, true) => [1216, 0, 2880, 0, 0],
        (Case::Disjoint, false) => [0, 384, 3328, 0, 384],
        (Case::Disjoint, true) => [768, 0, 3328, 0, 0],
        (Case::Clipped, false) => [0, 576, 3520, 0, 0],
        (Case::Clipped, true) => [576, 0, 3520, 0, 0],
    }
}

pub fn check(fb: &SoftwareFramebuffer, case: Case, bound: bool) {
    let palette = [
        if case == Case::ColoredClear {
            COLORED_CLEAR
        } else {
            CLEAR
        },
        RED,
        BLUE,
        GREEN,
        MAGENTA,
    ];
    let mut actual_counts = [0usize; 5];
    for y in 0..64 {
        for x in 0..64 {
            let i = (64 * y + x) as usize;
            let (rgba, depth) = expected(case, bound, x, y);
            assert_eq!(fb.pixels()[i], rgba, "{} color ({x},{y})", name(case));
            let d = fb.depth()[i];
            if case == Case::Perspective && (16..48).contains(&x) && (16..48).contains(&y) {
                assert!(
                    (d - depth).abs() <= 2e-7,
                    "perspective depth ({x},{y}) {d} vs {depth}"
                );
            } else {
                assert_eq!(
                    d.to_bits(),
                    depth.to_bits(),
                    "{} depth ({x},{y})",
                    name(case)
                );
            }
            actual_counts[palette.iter().position(|p| *p == fb.pixels()[i]).unwrap()] += 1;
        }
    }
    assert_eq!(
        actual_counts,
        counts(case, bound),
        "{} complete palette",
        name(case)
    );
}

pub fn ordinary(frame: &Frame, workers: usize) -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
    fb.render_with_workers(frame, workers).unwrap();
    fb
}

pub fn exact(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer) {
    assert_eq!(a.pixels(), b.pixels());
    assert!(
        a.depth()
            .iter()
            .zip(b.depth())
            .all(|(x, y)| x.to_bits() == y.to_bits())
    );
}

pub fn sentinel() -> SoftwareFramebuffer {
    let mut fb = SoftwareFramebuffer::new(64, 64).unwrap();
    fb.clear(SENTINEL.0, f32::from_bits(SENTINEL.1));
    fb
}

pub fn unchanged(fb: &SoftwareFramebuffer) {
    assert!(fb.pixels().iter().all(|c| *c == SENTINEL.0));
    assert!(fb.depth().iter().all(|d| d.to_bits() == SENTINEL.1));
}

pub fn record(name: &str, worker: usize, fb: &SoftwareFramebuffer) {
    if let Some(dir) = std::env::var_os("TRIA_R77_DEPTH_ONLY_RAW") {
        let dir = std::path::PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let depth: Vec<u8> = fb
            .depth()
            .iter()
            .flat_map(|d| d.to_bits().to_le_bytes())
            .collect();
        std::fs::write(dir.join(format!("{name}-w{worker}.rgba")), fb.rgba8()).unwrap();
        std::fs::write(dir.join(format!("{name}-w{worker}.depth")), depth).unwrap();
    }
}

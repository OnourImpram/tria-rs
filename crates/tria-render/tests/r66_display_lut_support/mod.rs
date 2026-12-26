//! Independent CPU display LUT chart and analytic oracle, shared by both phases.
use std::{path::PathBuf, sync::Arc};

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Effect, EffectChain, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};

const SIDE: u32 = 64;
const PALETTE: [[u8; 3]; 14] = [
    [0, 0, 0],
    [255, 255, 255],
    [255, 0, 0],
    [0, 255, 0],
    [0, 0, 255],
    [255, 128, 64],
    [128, 64, 192],
    [32, 137, 225],
    [225, 188, 137],
    [188, 225, 32],
    [137, 32, 188],
    [96, 160, 224],
    [224, 96, 160],
    [160, 224, 96],
];

#[derive(Clone, Copy, Debug)]
pub enum Mode {
    Identity,
    Permutation,
    Products,
    Curves,
}

#[derive(Clone, Copy)]
pub struct Case {
    pub name: &'static str,
    pub mode: Mode,
    pub size: usize,
    pub intensity: f32,
    pub exposure: bool,
    pub changed: usize,
}

const fn case(name: &'static str, mode: Mode, size: usize, intensity: f32, changed: usize) -> Case {
    Case {
        name,
        mode,
        size,
        intensity,
        exposure: false,
        changed,
    }
}

pub const CASES: [Case; 9] = [
    case("identity", Mode::Identity, 2, 1., 0),
    case("permutation", Mode::Permutation, 2, 1., 768),
    case("products-full", Mode::Products, 2, 1., 768),
    case("products-half", Mode::Products, 2, 0.5, 768),
    case("curves-full", Mode::Curves, 3, 1., 4096),
    case("curves-half", Mode::Curves, 3, 0.5, 4096),
    case("zero", Mode::Products, 2, 0., 0),
    Case {
        exposure: true,
        ..case("after-exposure-permutation", Mode::Permutation, 2, 1., 768)
    },
    case("identity-max-size", Mode::Identity, 65, 1., 0),
];

// IEC 61966-2-1 equations in f64, deliberately independent of renderer
// encode/decode and all future LUT lookup/index/interpolation code.
fn decode(byte: u8) -> f64 {
    let s = f64::from(byte) / 255.;
    if s <= 0.04045 {
        s / 12.92
    } else {
        ((s + 0.055) / 1.055).powf(2.4)
    }
}
fn encode(linear: f64) -> u8 {
    let s = if linear <= 0.003_130_8 {
        12.92 * linear
    } else {
        1.055 * linear.powf(1. / 2.4) - 0.055
    };
    (s.clamp(0., 1.) * 255.).round() as u8
}

pub fn render_chart(workers: usize, exposure: bool) -> SoftwareFramebuffer {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.clear = [0., 0., 0., 0.375];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    let mut scene = Scene::new();
    for (i, rgb) in PALETTE.into_iter().enumerate() {
        // 8x8 panels within 16x16 cells. All viewport edges and both
        // distinct represented depths are dyadic, not derived from renderer output.
        let left = -1. + (16 * (i % 4) + 4) as f32 / 32.;
        let top = 1. - (16 * (i / 4) + 4) as f32 / 32.;
        let z = if i % 2 == 0 { 0.25 } else { 0.5 };
        let vertices = [
            [left, top - 0.25],
            [left + 0.25, top - 0.25],
            [left + 0.25, top],
            [left, top],
        ]
        .map(|[x, y]| Vertex {
            position: Vec3::new(x, y, z),
            normal: Vec3::Z,
            uv: [0.; 2],
        });
        let mesh = MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
        let material = Material {
            base_color: [
                decode(rgb[0]) as f32,
                decode(rgb[1]) as f32,
                decode(rgb[2]) as f32,
                1.,
            ],
            unlit: true,
            double_sided: true,
            ..Default::default()
        };
        let node = scene.add_root(Node::new("R66 authored swatch")).unwrap();
        frame
            .draws
            .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
    }
    let mut fb = SoftwareFramebuffer::new(SIDE, SIDE).unwrap();
    fb.render_with_workers(&frame, workers).unwrap();
    if exposure {
        EffectChain::new(vec![Effect::Exposure(-1.)])
            .unwrap()
            .apply(&mut fb)
            .unwrap();
    }
    fb
}

pub fn reference_chart(exposure: bool) -> (Vec<[u8; 4]>, Vec<u32>) {
    let mut color = Vec::new();
    let mut depth = Vec::new();
    for y in 0..SIDE as usize {
        for x in 0..SIDE as usize {
            let i = (y / 16) * 4 + x / 16;
            let covered =
                i < PALETTE.len() && (4..12).contains(&(x % 16)) && (4..12).contains(&(y % 16));
            if covered {
                let mut rgb = PALETTE[i];
                if exposure {
                    rgb = rgb.map(|byte| encode(decode(byte) * 0.5));
                }
                color.push([rgb[0], rgb[1], rgb[2], 255]);
                depth.push(if i % 2 == 0 {
                    0.25_f32.to_bits()
                } else {
                    0.5_f32.to_bits()
                });
            } else {
                color.push([0, 0, 0, 96]);
                depth.push(1_f32.to_bits());
            }
        }
    }
    (color, depth)
}

pub fn assert_attachments(fb: &SoftwareFramebuffer, rgba: &[[u8; 4]], depth: &[u32]) {
    assert_eq!(fb.pixels(), rgba);
    assert_eq!(
        fb.depth().iter().map(|v| v.to_bits()).collect::<Vec<_>>(),
        depth
    );
}

fn analytic(case: Case, rgba: [u8; 4]) -> [u8; 4] {
    let [r, g, b] = [rgba[0], rgba[1], rgba[2]].map(decode);
    // Direct analytic functions, not sampling/sharing the authored LUT knots.
    let mapped = match case.mode {
        Mode::Identity => [r, g, b],
        Mode::Permutation => [b, r, g],
        Mode::Products => [r * g, g * b, r * g * b],
        Mode::Curves => [
            if r <= 0.5 { 1.5 * r } else { 0.5 * r + 0.5 },
            if g <= 0.5 {
                1. - 1.5 * g
            } else {
                0.5 * (1. - g)
            },
            if b <= 0.5 { 0.5 * b } else { 1.5 * b - 0.5 },
        ],
    };
    let t = f64::from(case.intensity);
    let rgb = std::array::from_fn::<_, 3, _>(|k| encode([r, g, b][k] * (1. - t) + mapped[k] * t));
    [rgb[0], rgb[1], rgb[2], rgba[3]]
}

fn changes(a: &[[u8; 4]], b: &[[u8; 4]]) -> usize {
    assert_eq!(a.len(), b.len());
    a.iter().zip(b).filter(|(x, y)| x != y).count()
}

pub fn record_raw(name: &str, rgba: &[[u8; 4]], depth: &[u32]) {
    if let Some(dir) = std::env::var_os("TRIA_R66_LUT_EVIDENCE") {
        let dir = PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let color: Vec<u8> = rgba.iter().flatten().copied().collect();
        let depth: Vec<u8> = depth.iter().flat_map(|bits| bits.to_le_bytes()).collect();
        std::fs::write(dir.join(format!("{name}.rgba")), color).unwrap();
        std::fs::write(dir.join(format!("{name}.depth-f32le")), depth).unwrap();
    }
}

pub fn record(name: &str, fb: &SoftwareFramebuffer) {
    let depth: Vec<u32> = fb.depth().iter().map(|v| v.to_bits()).collect();
    record_raw(name, fb.pixels(), &depth);
}

pub fn exercise(phase: &str, apply: impl Fn(&mut SoftwareFramebuffer, Case, usize), desired: bool) {
    let mut target_rows = 0;
    let mut controls = 0;
    for workers in [1, 4] {
        for exposure in [false, true] {
            let name = if exposure { "exposure" } else { "chart" };
            let source = render_chart(workers, exposure);
            let (rgba, depth) = reference_chart(exposure);
            assert_attachments(&source, &rgba, &depth);
            assert_eq!(source.depth().iter().filter(|&&d| d < 1.).count(), 896);
            record(&format!("source-{name}-w{workers}"), &source);
            println!(
                "R66_LUT_SOURCE phase={phase} case={name} worker={workers} covered=896 clear=3200 rgba=exact depth=exact"
            );
        }
        for case in CASES {
            assert!(matches!(case.size, 2 | 3 | 65));
            let mut result = render_chart(workers, case.exposure);
            let (source, depth) = reference_chart(case.exposure);
            let reference: Vec<_> = source.iter().map(|&p| analytic(case, p)).collect();
            let gap = changes(&source, &reference);
            assert_eq!(gap, case.changed);
            if gap == 0 {
                controls += 1;
            } else {
                target_rows += 1;
            }
            apply(&mut result, case, workers);
            assert_attachments(&result, if desired { &reference } else { &source }, &depth);
            let actual = changes(&source, result.pixels());
            record(&format!("case-{}-w{workers}", case.name), &result);
            println!(
                "R66_LUT_ROW phase={phase} case={} worker={workers} actual_diff={actual} desired_diff={gap} depth=exact alpha=exact",
                case.name
            );
        }
    }
    assert_eq!((target_rows, controls), (12, 6));
    println!("R66_LUT_TERMINAL phase={phase} rows=18 target_rows=12 control_rows=6 exact=true");
}

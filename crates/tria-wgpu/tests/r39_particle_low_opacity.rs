//! R39 test-only particle opacity floor. Independent same-backend brighter-alpha
//! references preserve the exact premultiplied contribution of valid fades.
//! Procedural comparisons intentionally use an interior center only: the
//! high-alpha reference has a different floor over the radial skirt.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, Material, ParticleBatch, ParticleInstance, SoftwareFramebuffer,
    Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const CENTER: (u32, u32) = (32, 32);
const RADIAL: (u32, u32) = (36, 32);
const BLACK: [u8; 4] = [0, 0, 0, 255];
const LOW: f32 = 1.0 / 512.0;
const ABOVE: f32 = 1.0 / 256.0;
const BELOW: f32 = 1.0 / 32768.0;
const FLOOR: f32 = 1e-4;
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Sprite {
    Textured,
    Procedural,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Blend {
    Alpha,
    Additive,
}

#[derive(Clone, Copy, Debug)]
enum Blocker {
    None,
    Front,
    Behind,
}

impl Blocker {
    fn depth(self) -> f32 {
        match self {
            Self::None => 1.0,
            Self::Front => 0.25,
            Self::Behind => 0.75,
        }
    }
}

struct Textures {
    white: Arc<Texture>,
    low: Arc<Texture>,
    zero: Arc<Texture>,
}

fn texture(alpha: u8) -> Arc<Texture> {
    Arc::new(
        Texture::new(1, 1, vec![255, 255, 255, alpha])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}

impl Textures {
    fn new() -> Self {
        Self {
            white: texture(255),
            low: texture(1),
            zero: texture(0),
        }
    }
}

#[derive(Clone, Copy)]
struct Sample {
    sprite: Sprite,
    blend: Blend,
    red: f32,
    alpha: f32,
    copies: usize,
    texture_alpha: u8,
    blocker: Blocker,
}

impl Sample {
    fn new(sprite: Sprite, blend: Blend, alpha: f32, copies: usize) -> Self {
        Self {
            sprite,
            blend,
            red: 1.0,
            alpha,
            copies,
            texture_alpha: 255,
            blocker: Blocker::None,
        }
    }
}

fn frame(sample: Sample, textures: &Textures, node: NodeId) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    if !matches!(sample.blocker, Blocker::None) {
        frame.draws.push(
            Draw::new(
                node,
                Arc::new(MeshData::plane(2.0, 2.0).unwrap()),
                Arc::new(Material {
                    unlit: true,
                    base_color: [0.0, 0.0, 0.0, 1.0],
                    double_sided: true,
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::new(0.0, 0.0, -4.0 * sample.blocker.depth())),
            )
            .unwrap(),
        );
    }
    // Textured half-open integer edges [24,40) in each axis, no coverage
    // ambiguity even at 4x MSAA. Procedural center sits at pixel (32,32)'s
    // exact center (32.5,32.5) so its peak falloff is independently one.
    let (x, y) = if sample.sprite == Sprite::Textured {
        (0.0, 0.0)
    } else {
        (1.0 / 64.0, -1.0 / 64.0)
    };
    let texture = if sample.sprite == Sprite::Textured {
        Some(
            match sample.texture_alpha {
                255 => &textures.white,
                1 => &textures.low,
                0 => &textures.zero,
                _ => unreachable!(),
            }
            .clone(),
        )
    } else {
        None
    };
    frame.particle_batches.push(ParticleBatch {
        instances: vec![
            ParticleInstance {
                position_size: [x, y, -2.0, 0.25],
                color: [sample.red, 0.0, 0.0, sample.alpha],
            };
            sample.copies
        ]
        .into(),
        additive: sample.blend == Blend::Additive,
        texture,
    });
    frame.sort();
    frame
}

struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<f32>>,
}

impl Capture {
    fn pixel(&self, (x, y): (u32, u32)) -> [u8; 4] {
        let offset = ((y * SIZE + x) * 4) as usize;
        self.rgba[offset..offset + 4].try_into().unwrap()
    }

    fn color_diff(&self, other: &Self) -> usize {
        assert_eq!(self.rgba.len(), other.rgba.len());
        self.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .zip(other.rgba.as_chunks::<4>().0)
            .filter(|(a, b)| a != b)
            .count()
    }

    fn coverage(&self) -> usize {
        self.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| **p != BLACK)
            .count()
    }

    fn geometry_guard(&self, sample: Sample) {
        assert_eq!(self.rgba.len(), (SIZE * SIZE * 4) as usize);
        let support_end = if sample.sprite == Sprite::Textured {
            40
        } else {
            41
        };
        for y in 0..SIZE {
            for x in 0..SIZE {
                let p = self.pixel((x, y));
                assert_eq!(&p[1..], &[0, 0, 255], "red-only opaque background");
                if !(24..support_end).contains(&x) || !(24..support_end).contains(&y) {
                    assert_eq!(p, BLACK, "particle exterior support");
                }
            }
        }
        if let Some(depth) = &self.depth {
            assert_eq!(depth.len(), (SIZE * SIZE) as usize);
            assert!(
                depth.iter().all(|&z| z == sample.blocker.depth()),
                "particle must not write depth: expected {}",
                sample.blocker.depth()
            );
        }
    }

    fn depth_worker(&self) -> &'static str {
        if self.depth.is_some() {
            "exact"
        } else {
            "na"
        }
    }
}

fn capture_cpu(frame: &Frame) -> Capture {
    let mut one = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    one.render_with_workers(frame, 1).unwrap();
    let mut many = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    many.render_with_workers(frame, 4).unwrap();
    assert_eq!(one.pixels(), many.pixels(), "particle worker-budget color");
    assert_eq!(one.depth(), many.depth(), "particle worker-budget depth");
    Capture {
        rgba: one.pixels().as_flattened().to_vec(),
        depth: Some(one.depth().to_vec()),
    }
}

fn render_sample(
    sample: Sample,
    textures: &Textures,
    node: NodeId,
    render: &mut impl FnMut(&Frame) -> Capture,
) -> Capture {
    let result = render(&frame(sample, textures, node));
    result.geometry_guard(sample);
    result
}

fn analytic_code(p: [u8; 4], red: u8) {
    assert_eq!(&p[1..], &[0, 0, 255]);
    // At most one display-code rounding unit for the independent analytic
    // check. No tolerance for the same-backend witness comparison.
    assert!(p[0].abs_diff(red) <= 1, "analytic red {red}, actual {p:?}");
}

fn positive_guard(capture: &Capture, sprite: Sprite, code: u8) {
    let center = capture.pixel(CENTER);
    analytic_code(center, code);
    assert!(center[0] > 0, "nonblank positive reference");
    if sprite == Sprite::Textured {
        assert_eq!(capture.coverage(), 256, "integer 16x16 textured support");
        for y in 24..40 {
            for x in 24..40 {
                assert_eq!(capture.pixel((x, y)), center, "uniform textured color");
            }
        }
    } else {
        assert!(capture.coverage() > 1, "nonblank procedural support");
    }
}

fn witness(
    mode: &str,
    case: &str,
    sample: Sample,
    reference: Sample,
    code: u8,
    render: &mut impl FnMut(Sample) -> Capture,
    failures: &mut Vec<String>,
) {
    let reference_image = render(reference);
    positive_guard(&reference_image, reference.sprite, code);
    let actual = render(sample);
    let actual_center = actual.pixel(CENTER);
    let reference_center = reference_image.pixel(CENTER);
    let (comparison, diff) = if sample.sprite == Sprite::Textured {
        ("image", actual.color_diff(&reference_image))
    } else {
        ("center", usize::from(actual_center != reference_center))
    };
    println!(
        "R39_PARTICLE_ALPHA_WITNESS {mode} sprite={:?} blend={:?} case={case} compare={comparison} diff={diff} actual_coverage={} reference_coverage={} actual={actual_center:?} reference={reference_center:?} depth={} worker={}",
        sample.sprite,
        sample.blend,
        actual.coverage(),
        reference_image.coverage(),
        actual.depth_worker(),
        actual.depth_worker(),
    );
    if diff != 0 {
        failures.push(format!(
            "{mode} {:?} {:?} {case}: {diff}",
            sample.sprite, sample.blend
        ));
    }
}

fn control(
    mode: &str,
    case: &str,
    sample: Sample,
    actual: &Capture,
    comparison: &str,
    diff: Option<usize>,
) {
    if let Some(diff) = diff {
        assert_eq!(diff, 0, "control image {case}");
    }
    let diff = diff.map_or_else(|| "na".to_owned(), |n| n.to_string());
    println!(
        "R39_PARTICLE_ALPHA_CONTROL {mode} sprite={:?} blend={:?} case={case} compare={comparison} diff={diff} coverage={} center={:?} radial={:?} depth={} worker={}",
        sample.sprite,
        sample.blend,
        actual.coverage(),
        actual.pixel(CENTER),
        actual.pixel(RADIAL),
        actual.depth_worker(),
        actual.depth_worker(),
    );
}

fn run_cases(mode: &str, capture: &mut impl FnMut(&Frame) -> Capture, failures: &mut Vec<String>) {
    let textures = Textures::new();
    let node = Scene::new()
        .add_root(Node::new("opaque particle blocker"))
        .unwrap();
    let mut render = |sample| render_sample(sample, &textures, node, capture);
    for sprite in [Sprite::Textured, Sprite::Procedural] {
        for blend in [Blend::Alpha, Blend::Additive] {
            let copies = if blend == Blend::Additive { 256 } else { 1 };
            let low = Sample::new(sprite, blend, LOW, copies);
            // Over opaque black, RGB * alpha equals 2^-9 for one alpha
            // particle; 256 identical additive 2^-9 contributions equal
            // 1/2, exactly representable in the HDR half-float accumulator.
            let mut reference = Sample::new(sprite, blend, 0.5, 1);
            let code = if blend == Blend::Alpha {
                reference.red = 1.0 / 256.0;
                6
            } else {
                188
            };
            witness(mode, "fade", low, reference, code, &mut render, failures);

            // 256 copies amplify accidental below-floor acceptance to a
            // visible color even when a single contribution rounds to zero.
            for (case, alpha) in [("zero", 0.0), ("below", BELOW), ("floor", FLOOR)] {
                let sample = Sample::new(sprite, blend, alpha, 256);
                let actual = render(sample);
                control(
                    mode,
                    case,
                    sample,
                    &actual,
                    "black",
                    Some(actual.coverage()),
                );
            }

            let above = Sample::new(sprite, blend, ABOVE, 1);
            let above_image = render(above);
            positive_guard(&above_image, sprite, 13);
            let above_radial = if sprite == Sprite::Textured { 13 } else { 7 };
            analytic_code(above_image.pixel(RADIAL), above_radial);
            control(mode, "above", above, &above_image, "analytic", None);

            let ordinary = Sample::new(sprite, blend, 0.5, 1);
            let ordinary_image = render(ordinary);
            positive_guard(&ordinary_image, sprite, 188);
            // At radius 4/8, procedural falloff squared is (3/4)^2 and
            // linear contribution is 9/32 -> sRGB display code 145.
            let radial = if sprite == Sprite::Textured { 188 } else { 145 };
            analytic_code(ordinary_image.pixel(RADIAL), radial);
            control(
                mode,
                "ordinary",
                ordinary,
                &ordinary_image,
                "analytic",
                None,
            );

            for (case, sample) in [
                (
                    "front_low",
                    Sample {
                        blocker: Blocker::Front,
                        ..low
                    },
                ),
                (
                    "front_high",
                    Sample {
                        blocker: Blocker::Front,
                        ..ordinary
                    },
                ),
            ] {
                let actual = render(sample);
                control(
                    mode,
                    case,
                    sample,
                    &actual,
                    "black",
                    Some(actual.coverage()),
                );
            }
            let behind = Sample {
                blocker: Blocker::Behind,
                ..ordinary
            };
            let behind_image = render(behind);
            control(
                mode,
                "behind_high",
                behind,
                &behind_image,
                "ordinary",
                Some(behind_image.color_diff(&ordinary_image)),
            );
        }
    }

    // The same composed-alpha loss via sprite alpha rather than a small
    // instance alpha. White texture alpha=1/255, instance alpha=1/2.
    // The independent opaque-texture reference supplies red=1/255 instead.
    let factor = Sample {
        texture_alpha: 1,
        ..Sample::new(Sprite::Textured, Blend::Alpha, 0.5, 1)
    };
    let reference = Sample {
        red: 1.0 / 255.0,
        ..Sample::new(Sprite::Textured, Blend::Alpha, 0.5, 1)
    };
    witness(
        mode,
        "sprite_factor",
        factor,
        reference,
        6,
        &mut render,
        failures,
    );
    for blend in [Blend::Alpha, Blend::Additive] {
        let sample = Sample {
            texture_alpha: 0,
            ..Sample::new(Sprite::Textured, blend, 0.5, 256)
        };
        let actual = render(sample);
        control(
            mode,
            "zero_sprite",
            sample,
            &actual,
            "black",
            Some(actual.coverage()),
        );
    }
}

#[test]
fn cpu_billboard_particle_low_opacity_respects_shared_floor() {
    let mut failures = Vec::new();
    run_cases("CPU", &mut capture_cpu, &mut failures);
    println!(
        "R39_PARTICLE_ALPHA_SUMMARY CPU witnesses=5 controls=34 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R39 low-opacity billboard particle loss {failures:#?}"
    );
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_billboard_particle_low_opacity_respects_shared_floor() {
    let mut failures = Vec::new();
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if std::env::var_os("TRIA_R39_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R39_PARTICLE_ALPHA_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        let mut render = |frame: &Frame| Capture {
            rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
            depth: None,
        };
        run_cases(&mode, &mut render, &mut failures);
        gpu.check_errors().unwrap();
    }
    println!(
        "R39_PARTICLE_ALPHA_SUMMARY GPU witnesses=15 controls=102 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R39 low-opacity billboard particle loss {failures:#?}"
    );
}

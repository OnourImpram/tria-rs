//! R63 actual test-first witness: previous-camera homogeneous depth exclusion
//! for static geometry in TAA. Fixed view/FOV/XY; only previous clip range
//! changes. No claim of moving-object velocity or general disocclusion.
#![cfg(not(target_arch = "wasm32"))]

use std::{collections::BTreeMap, path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, PostProcessConfig, ToneMapMode};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: usize = 128;
const DISTANCE: f32 = 4.0;
const BLEND: f32 = 0.85;
const CURRENT: (f32, f32) = (0.1, 10.0);
const FAR_CLIPPED: (f32, f32) = (0.1, 2.0);
const NEAR_CLIPPED: (f32, f32) = (5.0, 10.0);
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

fn projection((near, far): (f32, f32)) -> Mat4 {
    Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, near, far).unwrap()
}

fn depth_oracle(near: f64, far: f64) -> f64 {
    let d = f64::from(DISTANCE);
    far / (far - near) - far * near / ((far - near) * d)
}

fn world_x(pixel_coordinate: f32) -> f32 {
    DISTANCE * (2.0 * pixel_coordinate / SIZE as f32 - 1.0)
}

fn expected_gray(x: usize, width: usize) -> u8 {
    if (x / width).is_multiple_of(2) {
        0
    } else {
        255
    }
}

#[test]
fn taa_previous_clip_depth_and_projected_stripe_oracle() {
    let current = projection(CURRENT);
    let far = projection(FAR_CLIPPED);
    let near = projection(NEAR_CLIPPED);
    let ds = [
        depth_oracle(0.1, 10.0),
        depth_oracle(0.1, 2.0),
        depth_oracle(5.0, 10.0),
    ];
    assert!((0.0..=1.0).contains(&ds[0]) && ds[1] > 1.0 && ds[2] < 0.0);
    for x in 0..SIZE {
        let point = [world_x(x as f32 + 0.5), 0.0, -DISTANCE, 1.0];
        let c = current.transform_vec4(point);
        let f = far.transform_vec4(point);
        let n = near.transform_vec4(point);
        for (p, depth) in [c, f, n].into_iter().zip(ds) {
            assert_eq!(p[3], DISTANCE);
            assert!((f64::from(p[2] / p[3]) - depth).abs() < 1e-6);
            assert!((p[0] / p[3] - (2.0 * (x as f32 + 0.5) / SIZE as f32 - 1.0)).abs() < 1e-6);
        }
        assert_eq!(c[0], f[0]);
        assert_eq!(c[0], n[0]);
        assert_eq!(c[1], f[1]);
        assert_eq!(c[1], n[1]);
        assert!(c[2] >= 0.0 && c[2] <= c[3] && f[2] > f[3] && n[2] < 0.0);
    }
    for width in [1, 2] {
        assert_eq!(
            (0..SIZE).filter(|&x| expected_gray(x, width) == 0).count(),
            SIZE / 2
        );
        assert_eq!(
            (0..SIZE)
                .filter(|&x| expected_gray(x, width) == 255)
                .count(),
            SIZE / 2
        );
    }
    println!(
        "R63_TAA_GEOMETRY widths=1,2 pixels={} current={:.8} far={:.8} near={:.8} same_xy=true",
        2 * SIZE * SIZE,
        ds[0],
        ds[1],
        ds[2]
    );
}

fn strip_mesh(width: usize, gray: bool) -> Arc<MeshData> {
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    let mut colors = Vec::new();
    for x in (0..SIZE).step_by(width) {
        // Extend only the exterior edges beyond screen coverage. Every
        // internal boundary projects to an integer physical pixel corner.
        let left = if x == 0 { -1.0 } else { x as f32 };
        let right = if x + width == SIZE {
            SIZE as f32 + 1.0
        } else {
            (x + width) as f32
        };
        let lo = world_x(left);
        let hi = world_x(right);
        let ymin = -DISTANCE * 1.1;
        let ymax = DISTANCE * 1.1;
        let i = vertices.len() as u32;
        for (px, py) in [(lo, ymin), (hi, ymin), (hi, ymax), (lo, ymax)] {
            vertices.push(Vertex {
                position: Vec3::new(px, py, -DISTANCE),
                normal: Vec3::Z,
                uv: [0.0; 2],
            });
        }
        indices.extend([i, i + 1, i + 2, i, i + 2, i + 3]);
        let level = if gray {
            0.5
        } else {
            f32::from(expected_gray(x, width)) / 255.0
        };
        colors.extend([[level, level, level, 1.0]; 4]);
    }
    Arc::new(
        MeshData::from_vertices(vertices, indices)
            .unwrap()
            .with_colors(colors)
            .unwrap(),
    )
}

struct Plate {
    node: NodeId,
    stripes: Arc<MeshData>,
    gray: Arc<MeshData>,
    material: Arc<Material>,
}
impl Plate {
    fn new(width: usize) -> Self {
        let node = Scene::new()
            .add_root(Node::new("TAA static stripe witness"))
            .unwrap();
        Self {
            node,
            stripes: strip_mesh(width, false),
            gray: strip_mesh(width, true),
            material: Arc::new(Material {
                base_color: [1.0; 4],
                unlit: true,
                double_sided: true,
                ..Default::default()
            }),
        }
    }
    fn frame(
        &self,
        clip: (f32, f32),
        gray: bool,
        enabled: bool,
        blend: f32,
        previous: Option<Mat4>,
    ) -> Frame {
        let proj = projection(clip);
        let mut frame = Frame::new_with_camera(Mat4::IDENTITY, proj, Vec3::ZERO);
        frame.prev_view_projection = previous.unwrap_or(proj);
        // The valid prior gray panel must cover a contrasting red clear.
        // The intentionally clipped prior panels retain a gray clear.
        frame.clear = if gray && clip == CURRENT {
            [1.0, 0.0, 0.0, 1.0]
        } else {
            [0.5, 0.5, 0.5, 1.0]
        };
        frame.ambient = [0.0; 3];
        frame.lights.sun = None;
        frame.lights.hemisphere = None;
        frame.lights.environment = None;
        frame.environment = None;
        frame.post_process = PostProcessConfig {
            tone_map: ToneMapMode::Linear,
            taa_enabled: enabled,
            taa_blend: blend,
            ..Default::default()
        };
        let mut draw = Draw::new(
            self.node,
            if gray {
                self.gray.clone()
            } else {
                self.stripes.clone()
            },
            self.material.clone(),
            Mat4::IDENTITY,
        )
        .unwrap();
        draw.shadows = NodeShadows {
            cast: false,
            receive: false,
        };
        frame.draws.push(draw);
        frame.validate().unwrap();
        frame
    }
}

fn put_raw(mode: usize, width: usize, row: &str, data: &[u8]) {
    if let Some(folder) = std::env::var_os("TRIA_R63_TAA_RAW") {
        let path = PathBuf::from(folder).join(format!("mode{mode}-width{width}-{row}.rgba"));
        assert!(!path.exists(), "raw capture path must be fresh");
        std::fs::write(path, data).unwrap();
    }
}

fn record(
    gpu: &mut Renderer,
    images: &mut BTreeMap<String, Vec<u8>>,
    mode: usize,
    width: usize,
    row: &str,
    frame: &Frame,
) {
    let actual = gpu.render_to_rgba(frame, SIZE as u32, SIZE as u32).unwrap();
    assert_eq!((actual.width, actual.height), (SIZE as u32, SIZE as u32));
    assert_eq!(
        (
            actual.stats.instances,
            actual.stats.triangles,
            actual.stats.color_draws,
            actual.stats.shadow_draws
        ),
        (1, (2 * SIZE / width) as u64, 1, 0)
    );
    assert_eq!(actual.rgba.len(), SIZE * SIZE * 4);
    assert!(actual.rgba.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
    gpu.check_errors().unwrap();
    let names: Vec<_> = gpu.plan().ordered_names().collect();
    let active = mode < 2 && frame.post_process.taa_enabled;
    let vel = names.iter().position(|n| *n == "velocity");
    let taa = names.iter().position(|n| *n == "taa_resolve");
    assert_eq!(vel.is_some(), active);
    assert_eq!(taa.is_some(), active);
    if active {
        assert!(vel.unwrap() < taa.unwrap());
        assert_eq!(names.iter().filter(|n| **n == "velocity").count(), 1);
        assert_eq!(names.iter().filter(|n| **n == "taa_resolve").count(), 1);
    }
    let prev = frame
        .prev_view_projection
        .transform_vec4([0.0, 0.0, -DISTANCE, 1.0]);
    let now = frame
        .view_projection
        .transform_vec4([0.0, 0.0, -DISTANCE, 1.0]);
    let clear = if frame.clear == [1.0, 0.0, 0.0, 1.0] {
        "red"
    } else {
        assert_eq!(frame.clear, [0.5, 0.5, 0.5, 1.0]);
        "gray"
    };
    put_raw(mode, width, row, &actual.rgba);
    println!(
        "R63_TAA_ROW mode={mode} width={width} case={row} enabled={} blend={} graph={active} clear={clear} prev_depth={:.8} now_depth={:.8} w={:.1} bytes={} instances=1 triangles={} draws=1 shadows=0 fence=true",
        frame.post_process.taa_enabled,
        frame.post_process.taa_blend,
        prev[2] / prev[3],
        now[2] / now[3],
        prev[3],
        actual.rgba.len(),
        actual.stats.triangles
    );
    assert!(images.insert(row.to_owned(), actual.rgba).is_none());
}
fn complete_stripes(image: &[u8], width: usize) -> bool {
    image.as_chunks::<4>().0.iter().enumerate().all(|(i, p)| {
        let e = expected_gray(i % SIZE, width);
        *p == [e, e, e, 255]
    })
}
fn all_gray(image: &[u8]) -> bool {
    let p = image.as_chunks::<4>().0[0];
    p[0] == p[1]
        && p[1] == p[2]
        && (186..=189).contains(&p[0])
        && p[3] == 255
        && image.as_chunks::<4>().0.iter().all(|x| *x == p)
}
fn differing(a: &[u8], b: &[u8]) -> usize {
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(p, q)| p != q)
        .count()
}
fn positive_valid(image: &[u8], width: usize) -> bool {
    // Local black/white neighborhoods admit the previously rendered neutral
    // gray in variance clipping. The valid history must visibly attenuate
    // both black and white, on every independently projected interior pixel.
    (4..SIZE - 4).all(|y| {
        (4..SIZE - 4).all(|x| {
            let i = (y * SIZE + x) * 4;
            let p = &image[i..i + 4];
            p[0] == p[1]
                && p[1] == p[2]
                && p[3] == 255
                && if expected_gray(x, width) == 0 {
                    p[0] >= 16
                } else {
                    p[0] <= 239
                }
        })
    })
}

// An unchanged high-frequency stripe history is *not* necessarily equal to
// its cold input. Existing TAA clips even valid history against neighborhood
// moments. The width-one case has two opposite neighbors, so its history is
// attenuated on all interior columns. Width-two has at most one opposite
// neighbor, and the original value remains inside the variance box. For
// 1-pixel Full mode derive the ideal display-code brackets analytically;
// actual uniform grayscale classes must occupy exactly one adjacent
// quantized code each, and repeat byte-exactly. No target tolerance.
fn static_stripe_classes(image: &[u8], cold: &[u8], mode: usize, width: usize) -> (u8, u8) {
    if mode == 2 || width == 2 {
        assert!(image == cold, "exact no-clipping static stripe control");
        return (0, 255);
    }
    let black = image[(2 * 4)..(2 * 4 + 4)][0];
    let white = image[4];
    // Independent f64 calculation of gamma1.25 variance box, blend0.85,
    // and sRGB transfer. The native 16-bit HDR/display quantization may
    // select either bounding integer; the complete observed class must
    // remain exactly uniform and the repeat has to match every byte.
    let code = |current: f64, mean: f64| {
        let sigma = (mean - mean * mean).sqrt();
        let hist = current.clamp(mean - 1.25 * sigma, mean + 1.25 * sigma);
        let linear = (1.0 - 0.85) * current + 0.85 * hist;
        let value = if linear <= 0.003_130_8 {
            12.92 * linear
        } else {
            1.055 * linear.powf(1.0 / 2.4) - 0.055
        };
        255.0 * value
    };
    let b = code(0.0, 2.0 / 3.0);
    let w = code(1.0, 1.0 / 3.0);
    assert!(black == b.floor() as u8 || black == b.ceil() as u8);
    assert!(white == w.floor() as u8 || white == w.ceil() as u8);
    for (i, p) in image.as_chunks::<4>().0.iter().enumerate() {
        let x = i % SIZE;
        let c = if x == 0 || x == SIZE - 1 {
            expected_gray(x, width)
        } else if expected_gray(x, width) == 0 {
            black
        } else {
            white
        };
        assert_eq!(
            *p,
            [c, c, c, 255],
            "exact static clipped interior classes and border endpoints"
        );
    }
    (black, white)
}

fn scenario(gpu: &mut Renderer, mode: usize, width: usize) -> (usize, usize) {
    let plate = Plate::new(width);
    let mut images = BTreeMap::new();
    gpu.invalidate_temporal_history();
    record(
        gpu,
        &mut images,
        mode,
        width,
        "cold",
        &plate.frame(CURRENT, false, true, BLEND, None),
    );
    gpu.invalidate_temporal_history();
    record(
        gpu,
        &mut images,
        mode,
        width,
        "disabled",
        &plate.frame(CURRENT, false, false, BLEND, None),
    );
    for (kind, clip) in [
        ("far", FAR_CLIPPED),
        ("near", NEAR_CLIPPED),
        ("valid", CURRENT),
    ] {
        for suffix in ["", "-repeat"] {
            gpu.invalidate_temporal_history();
            let prior = plate.frame(clip, true, true, BLEND, None);
            record(
                gpu,
                &mut images,
                mode,
                width,
                &format!("{kind}-prior{suffix}"),
                &prior,
            );
            let present = plate.frame(
                CURRENT,
                false,
                true,
                BLEND,
                Some(prior.unjittered_view_projection()),
            );
            record(
                gpu,
                &mut images,
                mode,
                width,
                &format!("{kind}-warm{suffix}"),
                &present,
            );
        }
    }
    for kind in ["zero", "reset"] {
        gpu.invalidate_temporal_history();
        let prior = plate.frame(FAR_CLIPPED, true, true, BLEND, None);
        record(
            gpu,
            &mut images,
            mode,
            width,
            &format!("{kind}-prior"),
            &prior,
        );
        if kind == "reset" {
            gpu.invalidate_temporal_history();
        }
        let present = plate.frame(
            CURRENT,
            false,
            true,
            if kind == "zero" { 0.0 } else { BLEND },
            Some(prior.unjittered_view_projection()),
        );
        record(
            gpu,
            &mut images,
            mode,
            width,
            &format!("{kind}-warm"),
            &present,
        );
    }
    for suffix in ["", "-repeat"] {
        gpu.invalidate_temporal_history();
        let prior = plate.frame(CURRENT, false, true, BLEND, None);
        record(
            gpu,
            &mut images,
            mode,
            width,
            &format!("static-prior{suffix}"),
            &prior,
        );
        let present = plate.frame(
            CURRENT,
            false,
            true,
            BLEND,
            Some(prior.unjittered_view_projection()),
        );
        record(
            gpu,
            &mut images,
            mode,
            width,
            &format!("static-warm{suffix}"),
            &present,
        );
    }
    // A truly uniform visible static frame does not clip its valid history.
    // Red clear makes the geometry coverage nonvacuous.
    gpu.invalidate_temporal_history();
    let prior = plate.frame(CURRENT, true, true, BLEND, None);
    record(gpu, &mut images, mode, width, "constant-prior", &prior);
    let present = plate.frame(
        CURRENT,
        true,
        true,
        BLEND,
        Some(prior.unjittered_view_projection()),
    );
    record(gpu, &mut images, mode, width, "constant-warm", &present);
    assert_eq!(images.len(), 24);
    let b = |n: &str| images.get(n).unwrap().as_slice();
    let cold = b("cold");
    assert!(
        complete_stripes(cold, width),
        "complete actual independently projected black/white mask"
    );
    for n in [
        "disabled",
        "zero-warm",
        "reset-warm",
        "static-prior",
        "static-prior-repeat",
    ] {
        assert_eq!(
            b(n),
            cold,
            "complete exact no/zero/reset/static history control {n}"
        );
    }
    let gray = b("valid-prior");
    assert!(
        all_gray(gray),
        "actual valid previous gray panel fully covers its contrasting red clear"
    );
    for n in [
        "far-prior",
        "far-prior-repeat",
        "near-prior",
        "near-prior-repeat",
        "valid-prior-repeat",
        "zero-prior",
        "reset-prior",
        "constant-prior",
        "constant-warm",
    ] {
        assert_eq!(b(n), gray, "complete actual same previous swatch {n}");
    }
    for n in ["far", "near", "valid"] {
        assert_eq!(
            b(&format!("{n}-warm")),
            b(&format!("{n}-warm-repeat")),
            "complete repeat {n}"
        );
    }
    let static_warm = b("static-warm");
    assert!(
        static_warm == b("static-warm-repeat"),
        "complete reseeded valid static stripe warm repeat"
    );
    let (black, white) = static_stripe_classes(static_warm, cold, mode, width);
    println!(
        "R63_TAA_STATIC mode={mode} width={width} black={black} white={white} differing_cold={} repeat_exact=true constant_exact=true",
        differing(static_warm, cold)
    );
    let valid = b("valid-warm");
    if mode == 2 {
        for n in ["far-warm", "near-warm", "valid-warm"] {
            assert_eq!(b(n), cold, "actual forced-tier1 TAA bypass");
        }
        println!(
            "R63_TAA_CONTROL mode={mode} width={width} rows=24 mask=true repeats=true gray=true valid_positive=false downlevel=true"
        );
        return (24, 0);
    }
    assert!(
        positive_valid(valid, width) && differing(valid, cold) > 0,
        "genuine valid previous history retained; cannot simply bypass TAA"
    );
    let mut red = 0;
    for kind in ["far", "near"] {
        let warm = b(&format!("{kind}-warm"));
        let old = warm == valid && warm != cold;
        let corrected = warm == cold;
        assert_ne!(
            old, corrected,
            "inconclusive previous depth clip outcome {kind}"
        );
        red += usize::from(old);
        println!(
            "R63_TAA_TARGET mode={mode} width={width} kind={kind} old={old} exact_cold={corrected} exact_valid={} differing_cold={} differing_valid={} valid_differing_cold={}",
            warm == valid,
            differing(warm, cold),
            differing(warm, valid),
            differing(valid, cold)
        );
    }
    println!(
        "R63_TAA_CONTROL mode={mode} width={width} rows=24 mask=true repeats=true gray=true valid_positive=true downlevel=false"
    );
    (24, red)
}

#[test]
#[ignore = "requires actual native software Vulkan adapters"]
fn actual_taa_rejects_static_points_outside_previous_depth_clip() {
    taa_previous_clip_depth_and_projected_stripe_oracle();
    let mut rows = 0;
    let mut red = 0;
    for (mode, (force_tier1, samples, tier)) in MODES.into_iter().enumerate() {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let adapter = gpu.adapter_info();
        assert_eq!(adapter.backend, wgpu::Backend::Vulkan);
        assert_eq!(adapter.device_type, wgpu::DeviceType::Cpu);
        assert!(adapter.name.contains("llvmpipe"));
        println!(
            "R63_TAA_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {adapter:?}",
            gpu.hdr_format()
        );
        for width in [1, 2] {
            let (n, k) = scenario(&mut gpu, mode, width);
            rows += n;
            red += k;
        }
    }
    assert_eq!(rows, 144);
    println!("R63_TAA_DONE rows={rows} red={red} full_actual=true");
    assert_eq!(red, 0, "R63 TAA previous homogeneous depth clip gap");
}

//! Finite linear RGB/intensity factorization is not a scalar-intensity cutoff.
//! Ordinary positive distance/range, no shadow, no temporal jitter, same VP.
//! A genuine old red is the exact factored-light dark image while the
//! independent equivalent ordinary reference is visibly lit.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ClusterGrid, Draw, Frame, Material, NodeShadows, PointLight, SoftwareFramebuffer, SpotLight,
    ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_shadows::extract_perspective_params;
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: usize = 129;
const WIDTH: f64 = SIZE as f64;
const DEPTH: f32 = 2.0;
const DIST: f32 = 0.5;
const NEAR: f32 = 0.1;
const FAR: f32 = 20.0;
const INNER: f32 = 0.4;
const OUTER: f32 = 0.75;
const HIGH_GREEN: f32 = 33_554_432.0; // 2^25
const LOW_I: f32 = 1.0 / 1_048_576.0; // 2^-20, below the old GPU scalar cutoff
const ROLES: [&str; 9] = [
    "dark",
    "reference-all",
    "reference-all-repeat",
    "reference-clustered",
    "reference-clustered-repeat",
    "factored-all",
    "factored-all-repeat",
    "factored-clustered",
    "factored-clustered-repeat",
];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    range: f32,
    reference: [f32; 2], // green, intensity; positive dyadic factors
    factored: [f32; 2],
    hot: bool,
    target: bool,
}
const CASES: [Case; 7] = [
    Case {
        name: "active",
        range: 1.0,
        reference: [1.0, 32.0],
        factored: [HIGH_GREEN, LOW_I],
        hot: true,
        target: true,
    },
    Case {
        name: "ordinary",
        range: 1.0,
        reference: [1.0, 32.0],
        factored: [4.0, 8.0],
        hot: true,
        target: false,
    },
    Case {
        name: "zero_intensity",
        range: 1.0,
        reference: [1.0, 0.0],
        factored: [HIGH_GREEN, 0.0],
        hot: false,
        target: false,
    },
    Case {
        name: "zero_range",
        range: 0.0,
        reference: [1.0, 32.0],
        factored: [HIGH_GREEN, LOW_I],
        hot: false,
        target: false,
    },
    Case {
        name: "outside_range",
        range: 0.25,
        reference: [1.0, 32.0],
        factored: [HIGH_GREEN, LOW_I],
        hot: false,
        target: false,
    },
    Case {
        name: "low_radiance",
        range: 1.0,
        reference: [1.0, LOW_I],
        factored: [0.25, LOW_I * 4.0],
        hot: false,
        target: false,
    },
    Case {
        name: "zero_color",
        range: 1.0,
        reference: [0.0, 32.0],
        factored: [0.0, LOW_I],
        hot: false,
        target: false,
    },
];

#[derive(Clone, Copy)]
enum Kind {
    Point,
    Spot,
}
impl Kind {
    fn name(self) -> &'static str {
        match self {
            Self::Point => "point",
            Self::Spot => "spot",
        }
    }
    fn bound(self) -> f64 {
        match self {
            Self::Point => (1.0_f64 - f64::from(DIST).powi(2)).sqrt(),
            Self::Spot => f64::from(DIST) * f64::from(OUTER).tan(),
        }
    }
}

fn projection() -> Mat4 {
    Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, NEAR, FAR).unwrap()
}
fn point(c: Case, factors: [f32; 2]) -> PointLight {
    PointLight {
        position: Vec3::new(0.0, 0.0, -DEPTH + DIST),
        color: [0.0, factors[0], 0.0],
        intensity: factors[1],
        range: c.range,
    }
}
fn spot(c: Case, factors: [f32; 2]) -> SpotLight {
    let p = point(c, factors);
    SpotLight {
        position: p.position,
        direction: -Vec3::Z,
        color: p.color,
        intensity: p.intensity,
        range: p.range,
        inner_angle: INNER,
        outer_angle: OUTER,
    }
}
fn lights(c: Case, k: Kind, factors: [f32; 2]) -> (Vec<PointLight>, Vec<SpotLight>) {
    match k {
        Kind::Point => (vec![point(c, factors)], Vec::new()),
        Kind::Spot => (Vec::new(), vec![spot(c, factors)]),
    }
}

fn analytic(c: Case, k: Kind) {
    let p = Vec3::new(0.0, 0.0, -DEPTH);
    let l = point(c, c.reference);
    assert_eq!((l.position - p).length(), DIST);
    const { assert!(DIST > 1e-5) };
    assert!(
        c.reference
            .iter()
            .chain(&c.factored)
            .all(|x| x.is_finite() && *x >= 0.0)
    );
    let product = c.reference[0] * c.reference[1];
    assert_eq!(product.to_bits(), (c.factored[0] * c.factored[1]).to_bits());
    let a = match k {
        Kind::Point => l.attenuation(DIST),
        Kind::Spot => spot(c, c.reference).attenuation_at(p),
    };
    // Independent dyadic center: distance .5, range 1 -> (1 - .5^4)^2 / 1.25 = .703125.
    let expected = if c.range == 1.0 { 0.703125 } else { 0.0 };
    assert_eq!(a, expected);
    let aa = (a * c.reference[1]) * c.reference[0];
    let bb = (a * c.factored[1]) * c.factored[0];
    assert_eq!(aa.to_bits(), bb.to_bits());
    assert!(aa.is_finite());
    if c.hot {
        assert_eq!(aa, 22.5);
    } else {
        assert!(aa <= 1e-6);
    }
    if c.target {
        assert!(c.factored[1] < 1e-6);
        assert!(c.reference[1] > 1e-6);
        // The radial/cone factors cannot exceed one, independent of sample location.
        assert_eq!(product.to_bits(), 32.0_f32.to_bits());
    }
    let proj = projection();
    let n = proj.transform_point(p).unwrap();
    assert_eq!((n.x, n.y), (0.0, 0.0));
    assert!((0.0..1.0).contains(&n.z));
    let (_, _, near, far) = extract_perspective_params(proj).unwrap();
    let mut grid = ClusterGrid::new(16, 9, 16, near, far);
    let (points, spots) = lights(c, k, c.factored);
    grid.assign_lights(Mat4::IDENTITY, proj, &points, &spots);
    let slice = grid.depth_slice(DEPTH);
    assert_eq!(slice, 9);
    let member = grid.lights_in_cluster(8, 4, slice).contains(&0);
    if c.hot {
        assert!(member);
    }
    if c.range == 0.0 {
        assert!(!member);
    }
    println!(
        "R67_RADIANCE_GEOMETRY kind={} case={} range={:08x} reference_green={:08x} reference_i={:08x} factored_green={:08x} factored_i={:08x} product={:08x} radial={:08x} center={:08x} x=64 y=64 tx=8 ty=4 tz=9 member={} target={} hot={}",
        k.name(),
        c.name,
        c.range.to_bits(),
        c.reference[0].to_bits(),
        c.reference[1].to_bits(),
        c.factored[0].to_bits(),
        c.factored[1].to_bits(),
        product.to_bits(),
        a.to_bits(),
        aa.to_bits(),
        u8::from(member),
        u8::from(c.target),
        u8::from(c.hot)
    );
}

#[test]
fn r67_punctual_radiance_analytic() {
    for k in [Kind::Point, Kind::Spot] {
        for c in CASES {
            analytic(c, k);
        }
    }
    println!("R67_RADIANCE_ANALYTIC_DONE rows=14 targets=2 controls=12");
}

fn draw() -> Draw {
    let positions = [[-2.2, -2.2], [2.2, -2.2], [2.2, 2.2], [-2.2, 2.2]];
    let mesh = MeshData::from_vertices(
        positions
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, -DEPTH),
                normal: Vec3::Z,
                uv: [0.0; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    let mat = Material {
        base_color: [1.0; 4],
        roughness: 0.75,
        metallic: 0.0,
        specular: 0.0,
        emissive: [0.035, 0.0, 0.0],
        ..Default::default()
    };
    let node = Scene::new()
        .add_root(Node::new("R67 radiance receiver panel"))
        .unwrap();
    Draw::new(node, Arc::new(mesh), Arc::new(mat), Mat4::IDENTITY)
        .unwrap()
        .with_shadows(NodeShadows {
            cast: false,
            receive: false,
        })
}

fn fill(f: &mut Frame, d: &Draw, c: Case, k: Kind, factors: Option<[f32; 2]>) {
    f.clear = [0.0, 0.0, 1.0, 1.0];
    f.ambient = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    if let Some(factors) = factors {
        (f.lights.points, f.lights.spots) = lights(c, k, factors);
    }
    f.draws.push(d.clone());
    f.validate().unwrap();
}

fn frames(c: Case, k: Kind, d: &Draw) -> [Frame; 5] {
    let projection = projection();
    let all = || Frame::new(projection, Vec3::ZERO);
    let clustered = || Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    let mut f = [all(), all(), clustered(), all(), clustered()];
    for (frame, factors) in f.iter_mut().zip([
        None,
        Some(c.reference),
        Some(c.reference),
        Some(c.factored),
        Some(c.factored),
    ]) {
        fill(frame, d, c, k, factors);
        frame.prev_view_projection = projection;
        assert_eq!(frame.view_projection, projection);
        assert_eq!(frame.unjittered_view_projection(), projection);
        assert_eq!(frame.view, Mat4::IDENTITY);
        assert_eq!(frame.jitter_offset, [0.0; 2]);
        assert!(frame.lights.point_shadows.is_empty() && frame.lights.spot_shadows.is_empty());
    }
    assert!(
        f.iter()
            .all(|frame| frame.prev_view_projection == f[0].prev_view_projection)
    );
    assert!(extract_perspective_params(f[1].unjittered_projection_matrix()).is_none());
    assert!(extract_perspective_params(f[3].unjittered_projection_matrix()).is_none());
    assert!(extract_perspective_params(f[2].unjittered_projection_matrix()).is_some());
    assert!(extract_perspective_params(f[4].unjittered_projection_matrix()).is_some());
    f
}

fn corresponding(f: &[Frame; 5]) -> [&Frame; 9] {
    [
        &f[0], &f[1], &f[1], &f[2], &f[2], &f[3], &f[3], &f[4], &f[4],
    ]
}

fn capture(mode: &str, k: Kind, c: Case, role: &str, rgba: &[u8]) {
    if let Some(folder) = std::env::var_os("TRIA_R67_RADIANCE_RAW") {
        let p = PathBuf::from(folder).join(format!("{mode}-{}-{}-{role}.rgba", k.name(), c.name));
        assert!(!p.exists());
        std::fs::write(p, rgba).unwrap();
    }
}
fn pixels(rgba: &[u8]) -> &[[u8; 4]] {
    assert_eq!(rgba.len(), SIZE * SIZE * 4);
    rgba.as_chunks::<4>().0
}

// All-light and clustered reference equality, full repeats and exact pixel
// classification are required before an individual factorization red counts.
fn classify(mode: &str, k: Kind, c: Case, images: &[Vec<u8>], gpu: bool) -> bool {
    assert_eq!(images.len(), ROLES.len());
    let dark = pixels(&images[0]);
    let ordinary = pixels(&images[1]);
    let base = dark[SIZE * SIZE / 2];
    assert!(base[0] > 0 && base[1..] == [0, 0, 255]);
    assert!(dark.iter().all(|p| *p == base));
    for index in [2, 3, 4] {
        assert_eq!(images[index], images[1]);
    }
    for index in [6, 7, 8] {
        assert_eq!(images[index], images[5]);
    }
    let mut positive = 0;
    let mut unsaturated = 0;
    let mut outer = 0;
    for (i, &p) in ordinary.iter().enumerate() {
        assert_eq!([p[0], p[2], p[3]], [base[0], 0, 255]);
        let x = i % SIZE;
        let y = i / SIZE;
        // Independent conservative sample-center planar radius; 0.05 exceeds
        // all half-pixel MSAA displacements and projection rounding here.
        let wx = 4.0 * (x as f64 + 0.5) / WIDTH - 2.0;
        let wy = 4.0 * (y as f64 + 0.5) / WIDTH - 2.0;
        if wx.hypot(wy) > k.bound() + 0.05 {
            assert_eq!(p, base, "outside ordinary support");
            outer += 1;
        }
        if c.hot && x.abs_diff(SIZE / 2) <= 3 && y.abs_diff(SIZE / 2) <= 3 {
            assert!(p[1] >= 16, "nonvacuous central lit ROI");
        }
        if p[1] > 0 {
            positive += 1;
        }
        if p[1] > 0 && p[1] < 255 {
            unsaturated += 1;
        }
    }
    assert!(outer > SIZE * SIZE / 2);
    if c.hot {
        assert!(positive > 100 && unsaturated > 10);
    } else {
        assert_eq!(images[1], images[0]);
    }
    let old = images[5] != images[1];
    if old {
        assert!(gpu && c.target && c.hot);
        assert_eq!(
            images[5], images[0],
            "old factorization must be complete exact dark"
        );
    }
    println!(
        "R67_RADIANCE_ROW mode={mode} kind={} case={} target={} hot={} bytes={} dark_g=0 reference_center_g={} factored_center_g={} positive={} unsaturated={} outside={} old={} all_clustered_exact=true repeats_exact=true",
        k.name(),
        c.name,
        u8::from(c.target),
        u8::from(c.hot),
        images[0].len(),
        ordinary[SIZE * SIZE / 2][1],
        pixels(&images[5])[SIZE * SIZE / 2][1],
        positive,
        unsaturated,
        outer,
        u8::from(old)
    );
    old
}

fn vp_marker(mode: &str, k: Kind, c: Case, f: &[Frame; 5]) {
    let bits = |frame: &Frame| {
        frame
            .unjittered_view_projection()
            .elements
            .map(f32::to_bits)
    };
    let v = bits(&f[0]);
    assert!(f.iter().all(|frame| bits(frame) == v));
    let encode = |frame: &Frame| bits(frame).map(|word| format!("{word:08x}")).join(",");
    println!(
        "R67_RADIANCE_VP mode={mode} kind={} case={} dark={} reference_all={} reference_clustered={} factored_all={} factored_clustered={}",
        k.name(),
        c.name,
        encode(&f[0]),
        encode(&f[1]),
        encode(&f[2]),
        encode(&f[3]),
        encode(&f[4])
    );
}

#[test]
fn r67_cpu_punctual_radiance_factorization() {
    let d = draw();
    let mut n = 0;
    for k in [Kind::Point, Kind::Spot] {
        for c in CASES {
            let f = frames(c, k, &d);
            vp_marker("cpu", k, c, &f);
            let mut image = SoftwareFramebuffer::new(SIZE as u32, SIZE as u32).unwrap();
            let mut images = Vec::new();
            for (role, frame) in ROLES.into_iter().zip(corresponding(&f)) {
                image.render(frame).unwrap();
                let rgba = image.pixels().as_flattened().to_vec();
                capture("cpu", k, c, role, &rgba);
                images.push(rgba);
            }
            assert!(!classify("cpu", k, c, &images, false));
            n += 1;
        }
    }
    assert_eq!(n, 14);
    println!("R67_RADIANCE_DONE scope=cpu rows=14 targets=2 controls=12 red=0");
}

#[test]
#[ignore = "requires genuine native Vulkan Full1 Full4 forced Tier1"]
fn r67_gpu_punctual_radiance_factorization() {
    let mut rows = 0;
    let mut red = 0;
    for (mode, forced, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut renderer = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: forced,
            sample_count: samples,
            ..Options::default()
        }))
        .unwrap();
        assert_eq!(renderer.tier(), tier);
        assert_eq!(renderer.sample_count(), samples);
        assert_eq!(renderer.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let a = renderer.adapter_info();
        assert_eq!(a.backend, wgpu::Backend::Vulkan);
        assert_eq!(a.device_type, wgpu::DeviceType::Cpu);
        assert!(a.name.to_lowercase().contains("llvmpipe"));
        println!(
            "R67_RADIANCE_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {a:?}",
            renderer.hdr_format()
        );
        let d = draw();
        for k in [Kind::Point, Kind::Spot] {
            for c in CASES {
                let f = frames(c, k, &d);
                vp_marker(mode, k, c, &f);
                let mut images = Vec::new();
                let mut graph = None;
                let mut stats = None;
                for (role, frame) in ROLES.into_iter().zip(corresponding(&f)) {
                    let r = renderer
                        .render_to_rgba(frame, SIZE as u32, SIZE as u32)
                        .unwrap();
                    renderer.check_errors().unwrap();
                    assert_eq!((r.width, r.height), (SIZE as u32, SIZE as u32));
                    assert_eq!(
                        (
                            r.stats.instances,
                            r.stats.triangles,
                            r.stats.color_draws,
                            r.stats.shadow_draws
                        ),
                        (1, 2, 1, 0)
                    );
                    let names: Vec<String> =
                        renderer.plan().ordered_names().map(str::to_owned).collect();
                    assert!(!names.iter().any(|n| {
                        ["ssao", "taa", "ssr", "froxel", "bloom"]
                            .iter()
                            .any(|&x| n.contains(x))
                    }));
                    if let Some(ref expected) = graph {
                        assert_eq!(&names, expected);
                    } else {
                        graph = Some(names);
                    }
                    if role != "dark" {
                        assert_eq!(r.stats.mesh_uploads + r.stats.texture_uploads, 0);
                        if let Some(ref expected) = stats {
                            assert_eq!(&r.stats, expected);
                        } else {
                            stats = Some(r.stats);
                        }
                    }
                    capture(mode, k, c, role, &r.rgba);
                    images.push(r.rgba);
                }
                red += usize::from(classify(mode, k, c, &images, true));
                println!(
                    "R67_RADIANCE_CONTROL mode={mode} kind={} case={} stats_exact=true graph_exact=true shadow_draws=0 native_readback=true",
                    k.name(),
                    c.name
                );
                rows += 1;
            }
        }
    }
    assert_eq!(rows, 42);
    println!("R67_RADIANCE_DONE scope=gpu rows={rows} targets=6 controls=36 red={red}");
    assert_eq!(
        red, 0,
        "R67 GPU drops finite equivalent HDR punctual radiance"
    );
}

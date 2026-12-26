//! R75 test-only actual native LUT pipeline constructor reuse and independent bytes.
use super::{FORMAT, GpuDisplayColorLutError};
use crate::{Options, RenderTier, Renderer};
use std::{cell::Cell, path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{DisplayColorLut, Draw, Frame, Material, ToneMapMode};
use tria_scene::{Node, Scene};

std::thread_local! {
    static CREATED: Cell<u32> = const { Cell::new(0) };
}

/// Observes an actual returned create_compute_pipeline API call, not driver
/// compilation, elapsed time, GPU residency, or an inferred cache count.
pub(super) fn record_creation() {
    CREATED.with(|n| n.set(n.get().checked_add(1).unwrap()));
}
fn created() -> u32 {
    CREATED.with(Cell::get)
}

const COPY: wgpu::TextureUsages =
    wgpu::TextureUsages::COPY_SRC.union(wgpu::TextureUsages::COPY_DST);
const PALETTE: [[u8; 3]; 10] = [
    [0, 255, 0],
    [255, 0, 0],
    [0, 0, 255],
    [255, 255, 0],
    [0, 255, 255],
    [255, 0, 255],
    [128, 64, 192],
    [32, 137, 225],
    [17, 21, 23],
    [96, 160, 224],
];

#[derive(Clone, Copy)]
enum Mode {
    Permute,
    ConstantRed,
    Identity,
}
impl Mode {
    fn rgb(self, [r, g, b]: [f64; 3]) -> [f64; 3] {
        match self {
            Self::Permute => [b, r, g],
            Self::ConstantRed => [1., 0., 0.],
            Self::Identity => [r, g, b],
        }
    }
}
#[derive(Clone, Copy)]
struct Shape {
    width: u32,
    height: u32,
    edge: usize,
    mode: Mode,
}
const PERM2: Shape = Shape {
    width: 17,
    height: 16,
    edge: 2,
    mode: Mode::Permute,
};
const RED3: Shape = Shape {
    width: 9,
    height: 13,
    edge: 3,
    mode: Mode::ConstantRed,
};
const PERM5: Shape = Shape {
    width: 13,
    height: 11,
    edge: 5,
    mode: Mode::Permute,
};
const ID65: Shape = Shape {
    width: 7,
    height: 7,
    edge: 65,
    mode: Mode::Identity,
};

#[derive(Clone, Copy)]
enum Action {
    Apply,
    InvalidIntensity,
    Alias,
    UnsupportedTier,
}
impl Action {
    fn label(self) -> &'static str {
        match self {
            Self::Apply => "ok",
            Self::InvalidIntensity => "InvalidIntensity",
            Self::Alias => "Aliased",
            Self::UnsupportedTier => "UnsupportedTier",
        }
    }
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    shape: Shape,
    action: Action,
    intensity: f32,
    expected_creations: u32,
}
fn case(
    name: &'static str,
    shape: Shape,
    action: Action,
    intensity: f32,
    expected_creations: u32,
) -> Case {
    Case {
        name,
        shape,
        action,
        intensity,
        expected_creations,
    }
}

fn literal_source(shape: Shape) -> Vec<u8> {
    let n = (shape.width * shape.height) as usize;
    (0..n)
        .flat_map(|i| {
            let [r, g, b] = PALETTE[i % PALETTE.len()];
            [r, g, b, (i % 256) as u8]
        })
        .collect()
}
fn table(shape: Shape) -> Vec<[f32; 3]> {
    let mut nodes = Vec::with_capacity(shape.edge.pow(3));
    let den = (shape.edge - 1) as f64;
    for b in 0..shape.edge {
        for g in 0..shape.edge {
            for r in 0..shape.edge {
                nodes.push(
                    shape
                        .mode
                        .rgb([r as f64 / den, g as f64 / den, b as f64 / den])
                        .map(|v| v as f32),
                );
            }
        }
    }
    nodes
}
fn decode(x: u8) -> f64 {
    let v = f64::from(x) / 255.;
    if v <= 0.04045 {
        v / 12.92
    } else {
        ((v + 0.055) / 1.055).powf(2.4)
    }
}
fn encode(x: f64) -> u8 {
    let x = x.clamp(0., 1.);
    let c = 255.
        * if x <= 0.0031308 {
            12.92 * x
        } else {
            1.055 * x.powf(1. / 2.4) - 0.055
        };
    assert!((c.fract() - 0.5).abs() > 0.01);
    c.round() as u8
}
fn reference(source: &[u8], shape: Shape, intensity: f32) -> Vec<u8> {
    let t = f64::from(intensity);
    source
        .as_chunks::<4>()
        .0
        .iter()
        .flat_map(|&[r, g, b, a]| {
            let linear = [decode(r), decode(g), decode(b)];
            let mapped = shape.mode.rgb(linear);
            [
                encode(linear[0] * (1. - t) + mapped[0] * t),
                encode(linear[1] * (1. - t) + mapped[1] * t),
                encode(linear[2] * (1. - t) + mapped[2] * t),
                a,
            ]
        })
        .collect()
}
fn extent(width: u32, height: u32) -> wgpu::Extent3d {
    wgpu::Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    }
}
fn texture(renderer: &Renderer, shape: Shape) -> wgpu::Texture {
    renderer.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R75 independent LUT fixture texture"),
        size: extent(shape.width, shape.height),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format: FORMAT,
        usage: COPY,
        view_formats: &[],
    })
}
fn upload(renderer: &Renderer, texture: &wgpu::Texture, raw: &[u8]) {
    let (w, h) = (texture.width(), texture.height());
    assert_eq!(raw.len(), (w * h * 4) as usize);
    renderer.queue().write_texture(
        texture.as_image_copy(),
        raw,
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(w * 4),
            rows_per_image: Some(h),
        },
        extent(w, h),
    );
}
fn read(renderer: &Renderer, texture: &wgpu::Texture) -> Vec<u8> {
    let (w, h) = (texture.width(), texture.height());
    let row = w * 4;
    let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
    let buffer = renderer.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R75 independent fixture readback only"),
        size: u64::from(stride) * u64::from(h),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut encoder = renderer
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R75 independent fixture readback"),
        });
    encoder.copy_texture_to_buffer(
        texture.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &buffer,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(stride),
                rows_per_image: Some(h),
            },
        },
        extent(w, h),
    );
    renderer.queue().submit([encoder.finish()]);
    let slice = buffer.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    slice.map_async(wgpu::MapMode::Read, move |r| tx.send(r).unwrap());
    let _ = renderer.device().poll(wgpu::Maintain::Wait);
    rx.recv().unwrap().unwrap();
    renderer.check_errors().unwrap();
    let mut out = Vec::with_capacity((row * h) as usize);
    {
        let mapped = slice.get_mapped_range();
        for y in 0..h as usize {
            let i = y * stride as usize;
            out.extend_from_slice(&mapped[i..i + row as usize]);
        }
    }
    buffer.unmap();
    out
}
fn save(name: &str, raw: &[u8]) {
    if let Some(root) = std::env::var_os("TRIA_R75_LUT_PIPELINE_EVIDENCE") {
        let root = PathBuf::from(root);
        std::fs::create_dir_all(&root).unwrap();
        let path = root.join(format!("{name}.rgba"));
        assert!(!path.exists());
        std::fs::write(path, raw).unwrap();
    }
}

fn actual_renderer(mode: &str, forced: bool, samples: u32) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: forced,
        sample_count: samples,
        shadow_size: 0,
    }))
    .unwrap();
    let tier = if forced {
        RenderTier::WebGl2Downlevel
    } else {
        RenderTier::WebGpuFull
    };
    assert_eq!(r.tier(), tier);
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.format(), FORMAT);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    let a = r.adapter_info();
    assert_eq!(
        (a.backend, a.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(a.name.to_lowercase().contains("llvmpipe"));
    println!("R75_LUT_PIPELINE_ADAPTER mode={mode} tier={tier:?} samples={samples} {a:?}");
    r
}

fn ordinary(renderer: &mut Renderer, mode: &str, stage: &str) {
    let before = created();
    let eye = Vec3::Z * 2.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 3.).unwrap();
    let mut frame = Frame::new_with_camera(view, projection, eye);
    frame.clear = [0., 1., 0., 1.];
    frame.ambient = [0.; 3];
    frame.sun.color = [0.; 3];
    frame.csm = None;
    frame.environment = None;
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.post_process.outline_width = 0.;
    frame.post_process.exposure = 1.;
    frame.post_process.fxaa_enabled = false;
    frame.post_process.bloom_enabled = false;
    frame.post_process.ssao_enabled = false;
    frame.post_process.taa_enabled = false;
    frame.post_process.ssr_enabled = false;
    frame.post_process.volumetric_fog_enabled = false;
    frame.post_process.vignette = 0.;
    frame.post_process.chromatic_aberration = 0.;
    let vertices = [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]].map(|[x, y]| Vertex {
        position: Vec3::new(x, y, 0.),
        normal: Vec3::Z,
        uv: [0.; 2],
    });
    let mesh = MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
    let material = Material {
        base_color: [1., 0., 0., 1.],
        unlit: true,
        double_sided: true,
        ..Default::default()
    };
    let mut scene = Scene::new();
    let node = scene
        .add_root(Node::new("R75 ordinary unlit sentinel"))
        .unwrap();
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), Arc::new(material), Mat4::IDENTITY).unwrap());
    let image = renderer.render_to_rgba(&frame, 16, 16).unwrap();
    assert_eq!(
        (
            image.stats.instances,
            image.stats.triangles,
            image.stats.color_draws,
            image.stats.shadow_draws
        ),
        (1, 2, 1, 0)
    );
    let expected: Vec<u8> = (0..16)
        .flat_map(|y| {
            (0..16).flat_map(move |x| {
                if (4..12).contains(&x) && (4..12).contains(&y) {
                    [255, 0, 0, 255]
                } else {
                    [0, 255, 0, 255]
                }
            })
        })
        .collect();
    assert_eq!(image.rgba, expected);
    renderer.check_errors().unwrap();
    assert_eq!(created(), before);
    save(&format!("{mode}-ordinary-{stage}"), &image.rgba);
    println!(
        "R75_LUT_PIPELINE_ORDINARY mode={mode} stage={stage} actual=0 rgba_exact=true red=64 green=192"
    );
}

fn observe(renderer: &mut Renderer, mode: &str, c: Case) -> u32 {
    let shape = c.shape;
    let source = texture(renderer, shape);
    let destination = texture(renderer, shape);
    let raw = literal_source(shape);
    let prefill = [17, 19, 23, 37].repeat((shape.width * shape.height) as usize);
    upload(renderer, &source, &raw);
    upload(renderer, &destination, &prefill);
    let source_before = read(renderer, &source);
    let before = read(renderer, &destination);
    assert_eq!(source_before, raw);
    assert_eq!(before, prefill);

    let nodes = table(shape);
    let lut = DisplayColorLut::new(shape.edge, &nodes).unwrap();
    let before_count = created();
    let actual = renderer.apply_display_color_lut(
        &source,
        if matches!(c.action, Action::Alias) {
            &source
        } else {
            &destination
        },
        &lut,
        c.intensity,
    );
    match c.action {
        Action::Apply => actual.unwrap(),
        Action::InvalidIntensity => assert!(matches!(
            actual,
            Err(GpuDisplayColorLutError::InvalidIntensity)
        )),
        Action::Alias => assert!(matches!(actual, Err(GpuDisplayColorLutError::Aliased))),
        Action::UnsupportedTier => assert!(matches!(
            actual,
            Err(GpuDisplayColorLutError::UnsupportedTier)
        )),
    }
    let result = read(renderer, &destination);
    let source_after = read(renderer, &source);
    let expected = if matches!(c.action, Action::Apply) {
        reference(&raw, shape, c.intensity)
    } else {
        prefill.clone()
    };
    assert_eq!(result, expected);
    assert_eq!(source_after, raw);
    renderer.check_errors().unwrap();
    let delta = created().checked_sub(before_count).unwrap();
    assert!(delta <= 1);
    if !matches!(c.action, Action::Apply) || c.intensity == 0. {
        assert_eq!(delta, 0);
    }
    if matches!(c.action, Action::Apply) {
        assert!(
            result
                .as_chunks::<4>()
                .0
                .iter()
                .zip(raw.as_chunks::<4>().0)
                .all(|(a, b)| a[3] == b[3])
        );
    }
    for (role, bytes) in [
        ("source", &source_before),
        ("prefill", &before),
        ("reference", &expected),
        ("output", &result),
        ("source-after", &source_after),
    ] {
        save(&format!("{mode}-{}-{role}", c.name), bytes);
    }
    let unresolved = u32::from(delta != c.expected_creations);
    println!(
        "R75_LUT_PIPELINE_ROW mode={mode} case={} width={} height={} edge={} intensity={} result={} expected={} actual={} unresolved={} rgba_exact=true source_exact=true",
        c.name,
        shape.width,
        shape.height,
        shape.edge,
        c.intensity,
        c.action.label(),
        c.expected_creations,
        delta,
        unresolved
    );
    unresolved
}

#[test]
#[ignore = "requires actual native software Vulkan Full1/Full4/Tier1"]
fn r75_gpu_display_lut_pipeline_reuse() {
    CREATED.with(|n| n.set(0));
    let mut a = actual_renderer("full1", false, 1);
    let mut b = actual_renderer("full4", false, 4);
    // Two independent headless requests each create a distinct wgpu device.
    // Interleave calls; sharing a device-bound pipeline across them cannot
    // satisfy both API creation counts and actual GPU validation.
    ordinary(&mut a, "full1", "before");
    ordinary(&mut b, "full4", "before");
    let mut unresolved = 0;
    let mut rows = 0;
    macro_rules! run {
        ($r:expr, $mode:expr, $case:expr) => {{
            unresolved += observe($r, $mode, $case);
            rows += 1;
        }};
    }
    run!(
        &mut a,
        "full1",
        case("cold-zero", PERM2, Action::Apply, 0., 0)
    );
    run!(
        &mut a,
        "full1",
        case("cold-nan", PERM2, Action::InvalidIntensity, f32::NAN, 0)
    );
    run!(
        &mut a,
        "full1",
        case("cold-alias", PERM2, Action::Alias, 1., 0)
    );
    run!(
        &mut b,
        "full4",
        case("cold-zero", PERM2, Action::Apply, 0., 0)
    );
    run!(
        &mut b,
        "full4",
        case("cold-nan", RED3, Action::InvalidIntensity, f32::NAN, 0)
    );
    run!(
        &mut a,
        "full1",
        case("first-perm", PERM2, Action::Apply, 1., 1)
    );
    run!(
        &mut a,
        "full1",
        case("warm-red", RED3, Action::Apply, 0.5, 0)
    );
    run!(
        &mut b,
        "full4",
        case("first-perm", PERM5, Action::Apply, 0.5, 1)
    );
    run!(
        &mut a,
        "full1",
        case("warm-id65", ID65, Action::Apply, 0.5, 0)
    );
    run!(
        &mut b,
        "full4",
        case("warm-red", RED3, Action::Apply, 0.5, 0)
    );
    run!(
        &mut a,
        "full1",
        case("warm-perm", PERM5, Action::Apply, 0.5, 0)
    );
    run!(
        &mut b,
        "full4",
        case("warm-zero", PERM2, Action::Apply, 0., 0)
    );
    run!(
        &mut b,
        "full4",
        case("warm-alias", PERM2, Action::Alias, 1., 0)
    );
    let before = created();
    a.clear_cache();
    assert_eq!(created(), before);
    println!("R75_LUT_PIPELINE_CLEAR mode=full1 actual=0");
    run!(
        &mut a,
        "full1",
        case("clear-zero", PERM2, Action::Apply, 0., 0)
    );
    run!(
        &mut a,
        "full1",
        case("clear-perm", PERM2, Action::Apply, 1., 1)
    );
    run!(
        &mut a,
        "full1",
        case("clear-warm-red", RED3, Action::Apply, 0.5, 0)
    );
    run!(
        &mut b,
        "full4",
        case("other-clear-warm-perm", PERM2, Action::Apply, 1., 0)
    );
    ordinary(&mut a, "full1", "after");
    ordinary(&mut b, "full4", "after");
    drop(a);
    drop(b);
    let mut d = actual_renderer("tier1", true, 1);
    run!(
        &mut d,
        "tier1",
        case("reject-full", PERM2, Action::UnsupportedTier, 1., 0)
    );
    run!(
        &mut d,
        "tier1",
        case("reject-zero", PERM2, Action::UnsupportedTier, 0., 0)
    );
    assert_eq!(rows, 19);
    println!(
        "R75_LUT_PIPELINE_DONE rows={rows} expected=3 actual={} unresolved={unresolved} raw=99",
        created()
    );
    assert_eq!(unresolved, 0, "R75 repeated native LUT pipeline creation");
    assert_eq!(created(), 3);
}

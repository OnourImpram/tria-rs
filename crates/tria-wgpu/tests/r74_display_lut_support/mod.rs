//! Common literal source, independent analytic oracle and genuine GPU evidence.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{DisplayColorLut, Draw, Frame, Material, ToneMapMode};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const COPY: wgpu::TextureUsages =
    wgpu::TextureUsages::COPY_SRC.union(wgpu::TextureUsages::COPY_DST);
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
const ROLES: usize = 6;
const REJECT_ROLES: usize = 2;

#[derive(Clone, Copy)]
enum Mode {
    Identity,
    Permutation,
    Products,
    Curves,
}
#[derive(Clone, Copy)]
enum Source {
    Chart,
    ChartExposure,
    Codes,
    Render,
    RenderExposureFxaa,
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    source: Source,
    mode: Mode,
    size: usize,
    intensity: f32,
    gap: Option<usize>,
}
const fn case(
    name: &'static str,
    source: Source,
    mode: Mode,
    size: usize,
    intensity: f32,
    gap: Option<usize>,
) -> Case {
    Case {
        name,
        source,
        mode,
        size,
        intensity,
        gap,
    }
}
const CASES: [Case; 14] = [
    case("identity", Source::Chart, Mode::Identity, 2, 1., Some(0)),
    case(
        "permutation",
        Source::Chart,
        Mode::Permutation,
        2,
        1.,
        Some(768),
    ),
    case(
        "products-full",
        Source::Chart,
        Mode::Products,
        2,
        1.,
        Some(768),
    ),
    case(
        "products-half",
        Source::Chart,
        Mode::Products,
        2,
        0.5,
        Some(768),
    ),
    case(
        "curves-full",
        Source::Chart,
        Mode::Curves,
        3,
        1.,
        Some(4096),
    ),
    case(
        "curves-half",
        Source::Chart,
        Mode::Curves,
        3,
        0.5,
        Some(4096),
    ),
    case("zero", Source::Chart, Mode::Products, 2, 0., Some(0)),
    case(
        "after-exposure-permutation",
        Source::ChartExposure,
        Mode::Permutation,
        2,
        1.,
        Some(768),
    ),
    case(
        "identity-max65",
        Source::Chart,
        Mode::Identity,
        65,
        1.,
        Some(0),
    ),
    case(
        "codes-identity",
        Source::Codes,
        Mode::Identity,
        2,
        1.,
        Some(0),
    ),
    case(
        "codes-permutation",
        Source::Codes,
        Mode::Permutation,
        2,
        1.,
        Some(272),
    ),
    case("codes-zero", Source::Codes, Mode::Curves, 3, 0., Some(0)),
    case(
        "render-permutation",
        Source::Render,
        Mode::Permutation,
        2,
        1.,
        None,
    ),
    case(
        "render-exposure-fxaa-permutation",
        Source::RenderExposureFxaa,
        Mode::Permutation,
        2,
        1.,
        None,
    ),
];

fn decode(code: u8) -> f64 {
    let x = f64::from(code) / 255.;
    if x <= 0.04045 {
        x / 12.92
    } else {
        ((x + 0.055) / 1.055).powf(2.4)
    }
}
fn display_code(linear: f64) -> f64 {
    let x = linear.clamp(0., 1.);
    255. * if x <= 0.003_130_8 {
        x * 12.92
    } else {
        1.055 * x.powf(1. / 2.4) - 0.055
    }
}
fn encode(linear: f64) -> u8 {
    display_code(linear).round() as u8
}
fn oracle(case: Case, p: [u8; 4]) -> [u8; 4] {
    let [r, g, b] = [p[0], p[1], p[2]].map(decode);
    let m = match case.mode {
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
    let a = f64::from(case.intensity);
    let rgb: [u8; 3] = std::array::from_fn(|i| {
        let code = display_code([r, g, b][i] * (1. - a) + m[i] * a);
        // No near-half-code ambiguity is admitted by the frozen fixture.
        assert!((code.fract() - 0.5).abs() > 0.01);
        code.round() as u8
    });
    [rgb[0], rgb[1], rgb[2], p[3]]
}
fn table(case: Case) -> Vec<[f32; 3]> {
    let mut lut = Vec::with_capacity(case.size.pow(3));
    for b in 0..case.size {
        for g in 0..case.size {
            for r in 0..case.size {
                let [r, g, b] = [r, g, b].map(|v| v as f32 / (case.size - 1) as f32);
                // Independently authored knot table (R fastest), not sampled
                // by the oracle's closed-form equations above.
                lut.push(match case.mode {
                    Mode::Identity => [r, g, b],
                    Mode::Permutation => [b, r, g],
                    Mode::Products => [r * g, g * b, r * g * b],
                    Mode::Curves => {
                        let red = [0., 0.75, 1.];
                        let green = [1., 0.25, 0.];
                        let blue = [0., 0.25, 1.];
                        [
                            red[(r * 2.) as usize],
                            green[(g * 2.) as usize],
                            blue[(b * 2.) as usize],
                        ]
                    }
                });
            }
        }
    }
    lut
}
fn chart(exposure: bool) -> Vec<u8> {
    let mut out = Vec::with_capacity(64 * 64 * 4);
    for y in 0..64 {
        for x in 0..64 {
            let i = y / 16 * 4 + x / 16;
            if i < PALETTE.len() && (4..12).contains(&(x % 16)) && (4..12).contains(&(y % 16)) {
                let mut rgb = PALETTE[i];
                if exposure {
                    rgb = rgb.map(|v| encode(decode(v) * 0.5));
                }
                out.extend_from_slice(&[rgb[0], rgb[1], rgb[2], 255]);
            } else {
                out.extend_from_slice(&[0, 0, 0, 96]);
            }
        }
    }
    out
}
fn codes() -> Vec<u8> {
    (0..272_u32)
        .flat_map(|i| {
            let c = i as u8;
            [c, 255 - c, c ^ 0xa5, c]
        })
        .collect()
}
fn dimensions(s: Source) -> (u32, u32) {
    match s {
        Source::Codes => (17, 16),
        Source::Render | Source::RenderExposureFxaa => (65, 63),
        _ => (64, 64),
    }
}
fn sentinel(w: u32, h: u32) -> Vec<u8> {
    [17, 19, 23, 37].repeat((w * h) as usize)
}
fn gap(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}
fn record(name: &str, bytes: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_R74_GPU_DISPLAY_LUT_EVIDENCE") {
        let dir = PathBuf::from(dir);
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join(format!("{name}.rgba"));
        assert!(!path.exists());
        std::fs::write(path, bytes).unwrap();
    }
}
fn rgba_extent(w: u32, h: u32) -> wgpu::Extent3d {
    wgpu::Extent3d {
        width: w,
        height: h,
        depth_or_array_layers: 1,
    }
}
#[derive(Clone, Copy)]
struct Spec {
    w: u32,
    h: u32,
    format: wgpu::TextureFormat,
    mips: u32,
    samples: u32,
    layers: u32,
    usage: wgpu::TextureUsages,
}
fn spec(w: u32, h: u32, usage: wgpu::TextureUsages) -> Spec {
    Spec {
        w,
        h,
        format: FORMAT,
        mips: 1,
        samples: 1,
        layers: 1,
        usage,
    }
}
fn texture(renderer: &Renderer, s: Spec) -> wgpu::Texture {
    renderer.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R74 evidence texture"),
        size: wgpu::Extent3d {
            width: s.w,
            height: s.h,
            depth_or_array_layers: s.layers,
        },
        mip_level_count: s.mips,
        sample_count: s.samples,
        dimension: wgpu::TextureDimension::D2,
        format: s.format,
        usage: s.usage,
        view_formats: &[],
    })
}
fn upload(renderer: &Renderer, t: &wgpu::Texture, bytes: &[u8]) {
    let (w, h) = (t.width(), t.height());
    assert_eq!(bytes.len(), (w * h * 4) as usize);
    renderer.queue().write_texture(
        t.as_image_copy(),
        bytes,
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(w * 4),
            rows_per_image: Some(h),
        },
        rgba_extent(w, h),
    );
}
fn copy(renderer: &Renderer, source: &wgpu::Texture, destination: &wgpu::Texture) {
    let mut encoder = renderer
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R74 ordinary copy"),
        });
    encoder.copy_texture_to_texture(
        source.as_image_copy(),
        destination.as_image_copy(),
        rgba_extent(source.width(), source.height()),
    );
    renderer.queue().submit([encoder.finish()]);
}
fn read(renderer: &Renderer, t: &wgpu::Texture) -> Vec<u8> {
    let (w, h) = (t.width(), t.height());
    let row = w * 4;
    let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
    let buffer = renderer.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R74 evidence readback only"),
        size: u64::from(stride) * u64::from(h),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut encoder = renderer
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R74 evidence readback"),
        });
    encoder.copy_texture_to_buffer(
        t.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &buffer,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(stride),
                rows_per_image: Some(h),
            },
        },
        rgba_extent(w, h),
    );
    renderer.queue().submit([encoder.finish()]);
    let slice = buffer.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    slice.map_async(wgpu::MapMode::Read, move |r| {
        tx.send(r).unwrap();
    });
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
fn clear_black(renderer: &Renderer, t: &wgpu::Texture) {
    let view = t.create_view(&wgpu::TextureViewDescriptor::default());
    let mut e = renderer
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R74 no-copy destination prefill"),
        });
    {
        let _pass = e.begin_render_pass(&wgpu::RenderPassDescriptor {
            label: None,
            color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                view: &view,
                resolve_target: None,
                ops: wgpu::Operations {
                    load: wgpu::LoadOp::Clear(wgpu::Color::BLACK),
                    store: wgpu::StoreOp::Store,
                },
            })],
            depth_stencil_attachment: None,
            timestamp_writes: None,
            occlusion_query_set: None,
        });
    }
    renderer.queue().submit([e.finish()]);
}
fn render_source(renderer: &mut Renderer, t: &wgpu::Texture, exposure_fxaa: bool) {
    let eye = Vec3::Z * 2.;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 3.).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0.015625, 0.0625, 0.25, 1.];
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.csm = None;
    f.environment = None;
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.;
    f.post_process.exposure = if exposure_fxaa { 0.5 } else { 1. };
    f.post_process.fxaa_enabled = exposure_fxaa;
    f.post_process.bloom_enabled = false;
    f.post_process.ssao_enabled = false;
    f.post_process.taa_enabled = false;
    f.post_process.ssr_enabled = false;
    f.post_process.volumetric_fog_enabled = false;
    f.post_process.vignette = 0.;
    f.post_process.chromatic_aberration = 0.;
    let mut scene = Scene::new();
    for (i, rgb) in [
        [0.75, 0.125, 0.25],
        [0.125, 0.75, 0.25],
        [0.125, 0.25, 0.75],
    ]
    .into_iter()
    .enumerate()
    {
        let x = -0.75 + i as f32 * 0.5;
        let y0 = -0.5;
        let y1 = 0.5;
        let x1 = x + 0.375;
        let vertices = [[x, y0], [x1, y0], [x1, y1], [x, y1]].map(|[x, y]| Vertex {
            position: Vec3::new(x, y, 0.),
            normal: Vec3::Z,
            uv: [0.; 2],
        });
        let m = MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
        let material = Material {
            base_color: [rgb[0], rgb[1], rgb[2], 1.],
            unlit: true,
            double_sided: true,
            ..Default::default()
        };
        let node = scene
            .add_root(Node::new("R74 genuine completed swatch"))
            .unwrap();
        f.draws
            .push(Draw::new(node, Arc::new(m), Arc::new(material), Mat4::IDENTITY).unwrap());
    }
    f.validate().unwrap();
    let s = renderer.render(&f, t).unwrap();
    assert_eq!(
        (s.instances, s.triangles, s.color_draws, s.shadow_draws),
        (3, 6, 3, 0)
    );
}
fn make_source(renderer: &mut Renderer, source: Source) -> (wgpu::Texture, Vec<u8>) {
    let (w, h) = dimensions(source);
    let t = texture(
        renderer,
        spec(w, h, COPY | wgpu::TextureUsages::RENDER_ATTACHMENT),
    );
    let literal = match source {
        Source::Chart => Some(chart(false)),
        Source::ChartExposure => Some(chart(true)),
        Source::Codes => Some(codes()),
        Source::Render => {
            render_source(renderer, &t, false);
            None
        }
        Source::RenderExposureFxaa => {
            render_source(renderer, &t, true);
            None
        }
    };
    if let Some(literal) = &literal {
        upload(renderer, &t, literal);
    }
    let actual = read(renderer, &t);
    if let Some(literal) = literal {
        assert_eq!(actual, literal);
    } else {
        let p = |x: usize, y: usize| -> [u8; 4] {
            let i = (y * w as usize + x) * 4;
            actual[i..i + 4].try_into().unwrap()
        };
        let colors = [p(14, 31), p(30, 31), p(46, 31)];
        for (i, c) in colors.into_iter().enumerate() {
            assert!(c[i] > c[(i + 1) % 3] && c[i] > c[(i + 2) % 3]);
        }
        assert!(colors.windows(2).all(|x| x[0] != x[1]));
        assert!(actual.as_chunks::<4>().0.iter().all(|p| p[3] == 255));
    }
    (t, actual)
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Rejection {
    UnsupportedTier,
    InvalidIntensity,
    InvalidSource,
    InvalidDestination,
    ExtentMismatch,
    Aliased,
    LimitExceeded,
    Backend,
}
pub type Apply = fn(
    &mut Renderer,
    &wgpu::Texture,
    &wgpu::Texture,
    &DisplayColorLut<'_>,
    f32,
) -> Result<(), Rejection>;
const REJECTS: [(&str, Rejection); 15] = [
    ("negative", Rejection::InvalidIntensity),
    ("nan", Rejection::InvalidIntensity),
    ("above-one", Rejection::InvalidIntensity),
    ("infinity", Rejection::InvalidIntensity),
    ("alias", Rejection::Aliased),
    ("source-usage", Rejection::InvalidSource),
    ("destination-usage", Rejection::InvalidDestination),
    ("source-format", Rejection::InvalidSource),
    ("destination-format", Rejection::InvalidDestination),
    ("source-mips", Rejection::InvalidSource),
    ("destination-array", Rejection::InvalidDestination),
    ("extent", Rejection::ExtentMismatch),
    ("source-msaa", Rejection::InvalidSource),
    ("source-array", Rejection::InvalidSource),
    ("destination-mips", Rejection::InvalidDestination),
];
fn rejection(
    renderer: &mut Renderer,
    scope: &str,
    apply: Option<Apply>,
    name: &str,
    expected: Rejection,
    lut: &DisplayColorLut<'_>,
) {
    let mut src_spec = spec(17, 16, COPY);
    let mut dst_spec = src_spec;
    let mut intensity = 1.;
    match name {
        "negative" => intensity = -0.5,
        "nan" => intensity = f32::NAN,
        "above-one" => intensity = 1.5,
        "infinity" => intensity = f32::INFINITY,
        "source-usage" => src_spec.usage = wgpu::TextureUsages::COPY_DST,
        "destination-usage" => {
            dst_spec.usage = wgpu::TextureUsages::COPY_SRC | wgpu::TextureUsages::RENDER_ATTACHMENT
        }
        "source-format" => src_spec.format = wgpu::TextureFormat::Rgba8Unorm,
        "destination-format" => dst_spec.format = wgpu::TextureFormat::Rgba8Unorm,
        "source-mips" => src_spec.mips = 2,
        "destination-array" => dst_spec.layers = 2,
        "extent" => dst_spec.w = 16,
        "source-msaa" => {
            src_spec.samples = 4;
            src_spec.usage = wgpu::TextureUsages::RENDER_ATTACHMENT;
        }
        "source-array" => src_spec.layers = 2,
        "destination-mips" => dst_spec.mips = 2,
        "tier-zero" => intensity = 0.,
        "tier-full" | "alias" => {}
        _ => panic!("unknown rejection {name}"),
    }
    let source = texture(renderer, src_spec);
    if source.usage().contains(wgpu::TextureUsages::COPY_DST) {
        upload(renderer, &source, &codes());
    }
    let dest = if name == "alias" {
        source.clone()
    } else {
        texture(renderer, dst_spec)
    };
    let expected_before = if name == "alias" {
        codes()
    } else if dest.usage().contains(wgpu::TextureUsages::COPY_DST) {
        let b = sentinel(dest.width(), dest.height());
        upload(renderer, &dest, &b);
        b
    } else {
        clear_black(renderer, &dest);
        [0, 0, 0, 255].repeat((dest.width() * dest.height()) as usize)
    };
    let before = read(renderer, &dest);
    assert_eq!(before, expected_before);
    if let Some(apply) = apply {
        assert_eq!(
            apply(renderer, &source, &dest, lut, intensity),
            Err(expected)
        );
    }
    let after = read(renderer, &dest);
    assert_eq!(before, after);
    record(&format!("{scope}-reject-{name}-before"), &before);
    record(&format!("{scope}-reject-{name}-after"), &after);
    println!(
        "R74_LUT_REJECT scope={scope} case={name} expected={expected:?} observed={} width={} height={} untouched=true",
        if apply.is_some() {
            "typed"
        } else {
            "not-called"
        },
        dest.width(),
        dest.height()
    );
}
pub fn exercise(phase: &str, apply: Option<Apply>) {
    // These variants are part of the desired typed contract; no excessive real
    // allocation or backend failure is manufactured in the positive fixture.
    let _unexercised = [Rejection::LimitExceeded, Rejection::Backend];
    let mut total = 0;
    let mut unresolved = 0;
    let mut total_reject = 0;
    for (scope, forced, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut renderer = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: forced,
            sample_count: samples,
            shadow_size: 0,
        }))
        .unwrap();
        assert_eq!(renderer.tier(), tier);
        assert_eq!(renderer.sample_count(), samples);
        assert_eq!(renderer.format(), FORMAT);
        assert_eq!(renderer.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let adapter = renderer.adapter_info();
        assert_eq!(
            (adapter.backend, adapter.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(adapter.name.to_lowercase().contains("llvmpipe"));
        println!("R74_LUT_ADAPTER scope={scope} tier={tier:?} samples={samples} {adapter:?}");
        let mut red = 0;
        let mut targets = 0;
        let mut rendered_plain = None;
        for c in CASES {
            let (w, h) = dimensions(c.source);
            let (source, raw) = make_source(&mut renderer, c.source);
            let reference: Vec<u8> = raw
                .as_chunks::<4>()
                .0
                .iter()
                .flat_map(|&p| oracle(c, p))
                .collect();
            let delta = gap(&raw, &reference);
            if let Some(expected) = c.gap {
                assert_eq!(delta, expected);
            } else {
                assert!(delta > 1000);
            }
            if matches!(c.source, Source::Render) {
                rendered_plain = Some(raw.clone());
            } else if matches!(c.source, Source::RenderExposureFxaa) {
                assert_ne!(rendered_plain.as_ref().unwrap(), &raw);
            }
            let lut_table = table(c);
            let lut = DisplayColorLut::new(c.size, &lut_table).unwrap();
            let destination = texture(&renderer, spec(w, h, COPY));
            let repeat = texture(&renderer, spec(w, h, COPY));
            let prefill = sentinel(w, h);
            upload(&renderer, &destination, &prefill);
            upload(
                &renderer,
                &repeat,
                &[53, 61, 71, 83].repeat((w * h) as usize),
            );
            let before = read(&renderer, &destination);
            assert_eq!(before, prefill);
            let supported = !forced;
            let actual_apply = apply.filter(|_| supported);
            if let Some(f) = actual_apply {
                f(&mut renderer, &source, &destination, &lut, c.intensity).unwrap();
                f(&mut renderer, &source, &repeat, &lut, c.intensity).unwrap();
            } else {
                copy(&renderer, &source, &destination);
                copy(&renderer, &source, &repeat);
            }
            let output = read(&renderer, &destination);
            let warmed = read(&renderer, &repeat);
            let after = read(&renderer, &source);
            assert_eq!(output, warmed);
            assert_eq!(after, raw);
            assert_eq!(
                &output,
                if actual_apply.is_some() {
                    &reference
                } else {
                    &raw
                }
            );
            assert!(
                output
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .zip(raw.as_chunks::<4>().0)
                    .all(|(a, b)| a[3] == b[3])
            );
            let target = supported && delta > 0;
            let missing = target && output != reference;
            targets += usize::from(target);
            red += usize::from(missing);
            total += 1;
            for (role, bytes) in [
                ("source", &raw),
                ("reference", &reference),
                ("output", &output),
                ("repeat", &warmed),
                ("source-after", &after),
                ("prefill", &before),
            ] {
                record(&format!("{scope}-{}-{role}", c.name), bytes);
            }
            println!(
                "R74_LUT_ROW scope={scope} case={} width={w} height={h} size={} intensity={} target={target} supported={supported} desired_diff={delta} actual_diff={} unresolved={missing} source_exact=true repeat_exact=true alpha_exact=true",
                c.name,
                c.size,
                c.intensity,
                gap(&output, &raw)
            );
        }
        let t = table(CASES[1]);
        let lut = DisplayColorLut::new(2, &t).unwrap();
        let rejects = if forced {
            for (name, expect) in [
                ("tier-full", Rejection::UnsupportedTier),
                ("tier-zero", Rejection::UnsupportedTier),
            ] {
                rejection(&mut renderer, scope, apply, name, expect, &lut);
            }
            2
        } else {
            for (name, expect) in REJECTS {
                rejection(&mut renderer, scope, apply, name, expect, &lut);
            }
            REJECTS.len()
        };
        total_reject += rejects;
        unresolved += red;
        assert_eq!(targets, if forced { 0 } else { 9 });
        println!(
            "R74_LUT_MODE scope={scope} rows={} targets={targets} unresolved={red} rejects={rejects} raw={}",
            CASES.len(),
            CASES.len() * ROLES + rejects * REJECT_ROLES
        );
    }
    assert_eq!((total, total_reject), (42, 32));
    println!(
        "R74_LUT_DONE phase={phase} profiles=3 rows={total} targets=18 controls=24 unresolved={unresolved} rejects={total_reject} raw={}",
        total * ROLES + total_reject * REJECT_ROLES
    );
    // The ordinary native copy remains a healthy compatibility path.
    // Only the explicit historical old-red probe expects it to apply a LUT.
    let expected_unresolved =
        if apply.is_none() && std::env::var_os("TRIA_R74_EXPECT_OLD_RED").is_none() {
            18
        } else {
            0
        };
    assert_eq!(
        unresolved, expected_unresolved,
        "R74 GPU display color LUT intended missing capability"
    );
}

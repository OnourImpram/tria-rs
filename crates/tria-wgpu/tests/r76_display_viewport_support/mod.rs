//! R76 native GPU viewport fixture: authored geometry and independent literal atlas.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, Material, NodeShadows, ToneMapMode};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, Stats, wgpu};

const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const COPY: wgpu::TextureUsages =
    wgpu::TextureUsages::COPY_SRC.union(wgpu::TextureUsages::COPY_DST);
const ATLAS: [u32; 2] = [36, 24];
const SMALL: [u32; 2] = [8, 8];
const ATTACHMENT: wgpu::TextureUsages = wgpu::TextureUsages::RENDER_ATTACHMENT;

#[derive(Clone, Copy)]
enum Chart {
    A,
    B,
    C,
    Clear,
}
#[derive(Clone, Copy)]
struct Panel {
    name: &'static str,
    origin: [u32; 2],
    size: [u32; 2],
    chart: Chart,
}
const PANELS: [Panel; 7] = [
    Panel {
        name: "left",
        origin: [2, 2],
        size: [12, 8],
        chart: Chart::A,
    },
    Panel {
        name: "right",
        origin: [22, 1],
        size: [12, 12],
        chart: Chart::B,
    },
    Panel {
        name: "overlap",
        origin: [7, 5],
        size: [12, 8],
        chart: Chart::C,
    },
    Panel {
        name: "edge",
        origin: [28, 16],
        size: [8, 8],
        chart: Chart::B,
    },
    Panel {
        name: "odd-clear",
        origin: [18, 20],
        size: [3, 1],
        chart: Chart::Clear,
    },
    Panel {
        name: "one-pixel",
        origin: [0, 0],
        size: [1, 1],
        chart: Chart::Clear,
    },
    Panel {
        name: "full",
        origin: [0, 0],
        size: ATLAS,
        chart: Chart::A,
    },
];
const COPY_PANEL: Panel = Panel {
    name: "copy-only",
    origin: [5, 3],
    size: [12, 8],
    chart: Chart::C,
};

fn add_quad(
    scene: &mut Scene,
    f: &mut Frame,
    eye: Vec3,
    [l, b, r, t]: [f32; 4],
    z: f32,
    color: [f32; 4],
) {
    let vertices = [[l, b], [r, b], [r, t], [l, t]].map(|[x, y]| Vertex {
        position: eye + Vec3::new(x, y, z),
        normal: Vec3::Z,
        uv: [0.; 2],
    });
    let mesh =
        Arc::new(MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap());
    let mat = Arc::new(Material {
        base_color: color,
        unlit: true,
        double_sided: true,
        ..Default::default()
    });
    let id = scene
        .add_root(Node::new("R76 independently authored panel"))
        .unwrap();
    f.draws.push(
        Draw::new(id, mesh, mat, Mat4::IDENTITY)
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}
fn frame(chart: Chart) -> Frame {
    let eye = match chart {
        Chart::A | Chart::Clear => Vec3::ZERO,
        Chart::B => Vec3::new(4., 2., 0.),
        Chart::C => Vec3::new(-2., 4., 0.),
    };
    let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1., 1., -1., 1., 1., 5.).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.post_process.tone_map = ToneMapMode::Linear;
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    f.csm = None;
    f.environment = None;
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.clear = match chart {
        Chart::A => [0., 0., 1., 1.],
        Chart::B => [1., 0., 1., 1.],
        Chart::C => [0., 1., 0., 1.],
        Chart::Clear => [0., 0., 0., 0.375],
    };
    for (z, depth) in [(-2., 0.25), (-4., 0.75)] {
        assert_eq!(
            f.view_projection.transform_vec4([eye.x, eye.y, z, 1.]),
            [0., 0., depth, 1.]
        );
    }
    let mut scene = Scene::new();
    let mut quad = |r, z, c| add_quad(&mut scene, &mut f, eye, r, z, c);
    match chart {
        Chart::A => {
            quad([-2., -2., 0., 2.], -4., [1., 0., 0., 1.]);
            quad([-0.5, 0., 0.5, 2.], -2., [0., 1., 0., 1.]);
        }
        Chart::B => {
            quad([-2., -2., 2., 0.], -4., [1., 1., 0., 1.]);
            quad([0., -2., 2., 0.5], -2., [0., 1., 1., 1.]);
        }
        Chart::C => {
            quad([-2., 0., 2., 2.], -4., [1., 1., 1., 1.]);
            quad([0., -2., 2., 0.], -2., [1., 0., 0., 1.]);
        }
        Chart::Clear => {}
    }
    f.validate().unwrap();
    f
}
// Every visible geometry edge lies on a pixel boundary for the nonclear panel
// sizes. The closed-form oracle is separate from geometry and GPU rendering.
fn literal(chart: Chart, [w, h]: [u32; 2]) -> Vec<u8> {
    let mut b = Vec::with_capacity((w * h * 4) as usize);
    for y in 0..h {
        for x in 0..w {
            let color = match chart {
                Chart::A => {
                    if (w / 4..3 * w / 4).contains(&x) && y < h / 2 {
                        [0, 255, 0, 255]
                    } else if x < w / 2 {
                        [255, 0, 0, 255]
                    } else {
                        [0, 0, 255, 255]
                    }
                }
                Chart::B => {
                    if x >= w / 2 && y >= h / 4 {
                        [0, 255, 255, 255]
                    } else if y >= h / 2 {
                        [255, 255, 0, 255]
                    } else {
                        [255, 0, 255, 255]
                    }
                }
                Chart::C => {
                    if y < h / 2 {
                        [255, 255, 255, 255]
                    } else if x >= w / 2 {
                        [255, 0, 0, 255]
                    } else {
                        [0, 255, 0, 255]
                    }
                }
                Chart::Clear => [0, 0, 0, 96],
            };
            b.extend(color);
        }
    }
    b
}
fn pattern([w, h]: [u32; 2], salt: u32) -> Vec<u8> {
    let mut b = Vec::with_capacity((w * h * 4) as usize);
    for y in 0..h {
        for x in 0..w {
            b.extend(
                [
                    (x * 5 + y * 3 + salt) % 251,
                    (x * 7 + y * 11 + salt + 1) % 251,
                    (x + y * 13 + salt + 2) % 251,
                    (x * 17 + y * 7 + salt + 3) % 251,
                ]
                .map(|v| v as u8),
            );
        }
    }
    b
}
fn compose(prior: &[u8], p: Panel, local: &[u8]) -> Vec<u8> {
    assert_eq!(prior.len(), (ATLAS[0] * ATLAS[1] * 4) as usize);
    let [l, t] = p.origin;
    let [w, h] = p.size;
    let mut b = prior.to_vec();
    for y in 0..h {
        for x in 0..w {
            let src = ((y * w + x) * 4) as usize;
            let dst = (((t + y) * ATLAS[0] + l + x) * 4) as usize;
            b[dst..dst + 4].copy_from_slice(&local[src..src + 4]);
        }
    }
    b
}
fn changes(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(x, y)| x != y)
        .count()
}
fn outside(prior: &[u8], after: &[u8], p: Panel) -> usize {
    let [l, t] = p.origin;
    let [w, h] = p.size;
    prior
        .as_chunks::<4>()
        .0
        .iter()
        .zip(after.as_chunks::<4>().0)
        .enumerate()
        .filter(|(i, (a, b))| {
            let i = *i as u32;
            let x = i % ATLAS[0];
            let y = i / ATLAS[0];
            (!(l..l + w).contains(&x) || !(t..t + h).contains(&y)) && a != b
        })
        .count()
}
fn extent([width, height]: [u32; 2]) -> wgpu::Extent3d {
    wgpu::Extent3d {
        width,
        height,
        depth_or_array_layers: 1,
    }
}
#[derive(Clone, Copy)]
enum Kind {
    Good,
    WrongFormat,
    NoCopyDst,
    Mips,
    Layers,
    Multisample,
    Volume,
}
fn texture(r: &Renderer, size: [u32; 2], kind: Kind, attachment: bool) -> wgpu::Texture {
    let mut e = extent(size);
    let mut format = FORMAT;
    let mut dimension = wgpu::TextureDimension::D2;
    let mut usage = COPY;
    let mut samples = 1;
    let mut mips = 1;
    if attachment {
        usage |= ATTACHMENT;
    }
    match kind {
        Kind::Good => {}
        Kind::WrongFormat => format = wgpu::TextureFormat::Rgba8Unorm,
        Kind::NoCopyDst => usage = wgpu::TextureUsages::COPY_SRC | ATTACHMENT,
        Kind::Mips => mips = 2,
        Kind::Layers => e.depth_or_array_layers = 2,
        Kind::Multisample => {
            samples = 4;
            usage = ATTACHMENT;
        }
        Kind::Volume => {
            dimension = wgpu::TextureDimension::D3;
            e.depth_or_array_layers = 2;
            usage = COPY;
        }
    }
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R76 explicit display target"),
        size: e,
        mip_level_count: mips,
        sample_count: samples,
        dimension,
        format,
        usage,
        view_formats: &[],
    })
}
fn sub_extent(t: &wgpu::Texture, mip: u32) -> [u32; 2] {
    [(t.width() >> mip).max(1), (t.height() >> mip).max(1)]
}
fn sub_copy(t: &wgpu::Texture, mip: u32, layer: u32) -> wgpu::TexelCopyTextureInfo<'_> {
    let mut cp = t.as_image_copy();
    cp.mip_level = mip;
    cp.origin.z = layer;
    cp
}
fn upload(r: &Renderer, t: &wgpu::Texture, mip: u32, layer: u32, raw: &[u8]) {
    let [w, h] = sub_extent(t, mip);
    assert_eq!(raw.len(), (w * h * 4) as usize);
    r.queue().write_texture(
        sub_copy(t, mip, layer),
        raw,
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(w * 4),
            rows_per_image: Some(h),
        },
        extent([w, h]),
    );
}
fn read_sub(r: &Renderer, t: &wgpu::Texture, mip: u32, layer: u32) -> Vec<u8> {
    let [w, h] = sub_extent(t, mip);
    let row = w * 4;
    let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
    let buffer = r.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R76 evidence readback only"),
        size: u64::from(stride) * u64::from(h),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut e = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R76 evidence readback"),
        });
    e.copy_texture_to_buffer(
        sub_copy(t, mip, layer),
        wgpu::TexelCopyBufferInfo {
            buffer: &buffer,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(stride),
                rows_per_image: Some(h),
            },
        },
        extent([w, h]),
    );
    r.queue().submit([e.finish()]);
    let slice = buffer.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    slice.map_async(wgpu::MapMode::Read, move |v| tx.send(v).unwrap());
    let _ = r.device().poll(wgpu::Maintain::Wait);
    rx.recv().unwrap().unwrap();
    r.check_errors().unwrap();
    let mut b = Vec::with_capacity((row * h) as usize);
    {
        let m = slice.get_mapped_range();
        for y in 0..h as usize {
            let i = y * stride as usize;
            b.extend_from_slice(&m[i..i + row as usize]);
        }
    }
    buffer.unmap();
    b
}
fn clear_black(r: &Renderer, t: &wgpu::Texture) {
    let v = t.create_view(&wgpu::TextureViewDescriptor::default());
    let mut e = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R76 sentinel initialize"),
        });
    {
        let _pass = e.begin_render_pass(&wgpu::RenderPassDescriptor {
            label: None,
            color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                view: &v,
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
    r.queue().submit([e.finish()]);
}
fn read_all(r: &Renderer, t: &wgpu::Texture) -> Vec<u8> {
    if t.sample_count() > 1 {
        let resolved = texture(r, [t.width(), t.height()], Kind::Good, true);
        let src = t.create_view(&wgpu::TextureViewDescriptor::default());
        let dst = resolved.create_view(&wgpu::TextureViewDescriptor::default());
        let mut e = r
            .device()
            .create_command_encoder(&wgpu::CommandEncoderDescriptor {
                label: Some("R76 multisample sentinel resolve"),
            });
        {
            let _pass = e.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: None,
                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                    view: &src,
                    resolve_target: Some(&dst),
                    ops: wgpu::Operations {
                        load: wgpu::LoadOp::Load,
                        store: wgpu::StoreOp::Store,
                    },
                })],
                depth_stencil_attachment: None,
                timestamp_writes: None,
                occlusion_query_set: None,
            });
        }
        r.queue().submit([e.finish()]);
        return read_sub(r, &resolved, 0, 0);
    }
    let mut b = Vec::new();
    for mip in 0..t.mip_level_count() {
        for layer in 0..t.depth_or_array_layers() {
            b.extend(read_sub(r, t, mip, layer));
        }
    }
    b
}
fn initialize(r: &Renderer, target: &wgpu::Texture) -> Vec<u8> {
    if !target.usage().contains(wgpu::TextureUsages::COPY_DST) {
        clear_black(r, target);
        return [0, 0, 0, 255].repeat((target.width() * target.height()) as usize);
    }
    let mut b = Vec::new();
    for mip in 0..target.mip_level_count() {
        for layer in 0..target.depth_or_array_layers() {
            let raw = pattern(sub_extent(target, mip), 11 + 31 * mip + 67 * layer);
            upload(r, target, mip, layer, &raw);
            b.extend(raw);
        }
    }
    b
}
fn write_raw(mode: &str, case: &str, role: &str, raw: &[u8]) {
    if let Some(root) = std::env::var_os("TRIA_R76_GPU_VIEWPORT_EVIDENCE") {
        let root = PathBuf::from(root);
        std::fs::create_dir_all(&root).unwrap();
        let p = root.join(format!("{mode}-{case}-{role}.rgba"));
        assert!(!p.exists());
        std::fs::write(p, raw).unwrap();
    }
}
fn renderer(mode: &str, samples: u32, forced: bool, role: &str) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        sample_count: samples,
        shadow_size: 0,
        force_tier1: forced,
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
    println!(
        "R76_GPU_VIEWPORT_ADAPTER mode={mode} role={role} tier={tier:?} samples={samples} {a:?}"
    );
    r
}
fn stats(s: Stats, chart: Chart) {
    let draws: u32 = if matches!(chart, Chart::Clear) { 0 } else { 2 };
    assert_eq!(
        (s.instances, s.triangles, s.shadow_draws),
        (draws, u64::from(draws) * 2, 0)
    );
}
fn ordinary(r: &mut Renderer, mode: &str, stage: &str) -> Vec<u8> {
    let f = frame(Chart::A);
    let image = r.render_to_rgba(&f, ATLAS[0], ATLAS[1]).unwrap();
    stats(image.stats, Chart::A);
    assert_eq!(image.rgba, literal(Chart::A, ATLAS));
    write_raw(mode, "ordinary", stage, &image.rgba);
    println!("R76_GPU_VIEWPORT_ORDINARY mode={mode} stage={stage} rgba_exact=true");
    image.rgba
}
#[derive(Clone, Copy)]
enum FrameKind {
    Good,
    Taa,
    Froxel,
    Ssr,
    Motion,
    Jitter,
    Invalid,
}
fn changed_frame(kind: FrameKind) -> Frame {
    let mut f = frame(Chart::A);
    match kind {
        FrameKind::Good => {}
        FrameKind::Taa => f.post_process.taa_enabled = true,
        FrameKind::Froxel => f.post_process.volumetric_fog_enabled = true,
        FrameKind::Ssr => f.post_process.ssr_enabled = true,
        FrameKind::Motion => f.post_process.motion_blur_enabled = true,
        FrameKind::Jitter => f.apply_subpixel_jitter([0.0625, 0.]).unwrap(),
        FrameKind::Invalid => f.clear[0] = f32::NAN,
    };
    assert_eq!(f.validate().is_err(), matches!(kind, FrameKind::Invalid));
    f
}
#[derive(Clone, Copy)]
struct Reject {
    case: &'static str,
    kind: Kind,
    frame: FrameKind,
    origin: [u32; 2],
    size: [u32; 2],
    error: &'static str,
}
const fn reject(
    case: &'static str,
    kind: Kind,
    frame: FrameKind,
    origin: [u32; 2],
    size: [u32; 2],
    error: &'static str,
) -> Reject {
    Reject {
        case,
        kind,
        frame,
        origin,
        size,
        error,
    }
}
const REJECTS: [Reject; 18] = [
    reject(
        "zero-width",
        Kind::Good,
        FrameKind::Good,
        [1, 1],
        [0, 4],
        "InvalidRectangle",
    ),
    reject(
        "zero-height",
        Kind::Good,
        FrameKind::Good,
        [1, 1],
        [4, 0],
        "InvalidRectangle",
    ),
    reject(
        "overflow-x",
        Kind::Good,
        FrameKind::Good,
        [u32::MAX, 0],
        [4, 4],
        "InvalidRectangle",
    ),
    reject(
        "overflow-y",
        Kind::Good,
        FrameKind::Good,
        [0, u32::MAX],
        [4, 4],
        "InvalidRectangle",
    ),
    reject(
        "right-oob",
        Kind::Good,
        FrameKind::Good,
        [6, 0],
        [4, 4],
        "InvalidRectangle",
    ),
    reject(
        "bottom-oob",
        Kind::Good,
        FrameKind::Good,
        [0, 6],
        [4, 4],
        "InvalidRectangle",
    ),
    reject(
        "wrong-format",
        Kind::WrongFormat,
        FrameKind::Good,
        [1, 1],
        [4, 4],
        "InvalidTarget",
    ),
    reject(
        "no-copy-dst",
        Kind::NoCopyDst,
        FrameKind::Good,
        [1, 1],
        [4, 4],
        "InvalidTarget",
    ),
    reject(
        "mips",
        Kind::Mips,
        FrameKind::Good,
        [1, 1],
        [4, 4],
        "InvalidTarget",
    ),
    reject(
        "layers",
        Kind::Layers,
        FrameKind::Good,
        [1, 1],
        [4, 4],
        "InvalidTarget",
    ),
    reject(
        "msaa",
        Kind::Multisample,
        FrameKind::Good,
        [1, 1],
        [4, 4],
        "InvalidTarget",
    ),
    reject(
        "volume",
        Kind::Volume,
        FrameKind::Good,
        [1, 1],
        [4, 4],
        "InvalidTarget",
    ),
    reject(
        "taa",
        Kind::Good,
        FrameKind::Taa,
        [1, 1],
        [4, 4],
        "UnsupportedFrame",
    ),
    reject(
        "froxel",
        Kind::Good,
        FrameKind::Froxel,
        [1, 1],
        [4, 4],
        "UnsupportedFrame",
    ),
    reject(
        "ssr",
        Kind::Good,
        FrameKind::Ssr,
        [1, 1],
        [4, 4],
        "UnsupportedFrame",
    ),
    reject(
        "motion",
        Kind::Good,
        FrameKind::Motion,
        [1, 1],
        [4, 4],
        "UnsupportedFrame",
    ),
    reject(
        "jitter",
        Kind::Good,
        FrameKind::Jitter,
        [1, 1],
        [4, 4],
        "UnsupportedFrame",
    ),
    reject(
        "invalid-frame",
        Kind::Good,
        FrameKind::Invalid,
        [1, 1],
        [4, 4],
        "Frame",
    ),
];

/// Exercise the same frozen fixture through the ordinary or desired renderer entry.
pub fn run(
    legacy: bool,
    mut route: impl FnMut(
        &mut Renderer,
        &Frame,
        &wgpu::Texture,
        [u32; 2],
        [u32; 2],
    ) -> Result<Stats, &'static str>,
) {
    let phase = if legacy { "legacy" } else { "desired" };
    let mut unresolved = 0;
    let mut targets = 0;
    for (mode, samples, forced) in [("full1", 1, false), ("full4", 4, false), ("tier1", 1, true)] {
        let mut r = renderer(mode, samples, forced, "actual");
        let mut reference = renderer(mode, samples, forced, "reference");
        let prior_ordinary = ordinary(&mut r, mode, "before");
        let atlas = texture(&r, ATLAS, Kind::Good, true);
        let mut wanted = pattern(ATLAS, 0);
        upload(&r, &atlas, 0, 0, &wanted);
        let initial = read_all(&r, &atlas);
        assert_eq!(initial, wanted);
        write_raw(mode, "atlas", "initial", &initial);
        let mut red = 0;
        let mut target_rows = 0;
        for p in PANELS {
            let f = frame(p.chart);
            let local = reference.render_to_rgba(&f, p.size[0], p.size[1]).unwrap();
            let full = reference.render_to_rgba(&f, ATLAS[0], ATLAS[1]).unwrap();
            stats(local.stats, p.chart);
            stats(full.stats, p.chart);
            let local_literal = literal(p.chart, p.size);
            assert_eq!(local.rgba, local_literal);
            assert_eq!(full.rgba, literal(p.chart, ATLAS));
            // Legacy resets each prior atlas to the independent predecessor,
            // then actually calls today's whole-target render. Desired must
            // compose sequentially without a test-side upload between panes.
            if legacy {
                upload(&r, &atlas, 0, 0, &wanted);
            }
            let before = read_all(&r, &atlas);
            assert_eq!(before, wanted);
            let expect = compose(&wanted, p, &local_literal);
            let got = route(&mut r, &f, &atlas, p.origin, p.size).unwrap();
            stats(got, p.chart);
            let after = read_all(&r, &atlas);
            let gap = changes(&after, &expect);
            let out = outside(&before, &after, p);
            if legacy {
                assert_eq!(after, full.rgba);
                assert_eq!(gap, changes(&full.rgba, &expect));
                assert_eq!(gap > 0, p.name != "full");
                assert_eq!(out > 0, p.name != "full");
            } else {
                assert_eq!(after, expect);
                assert_eq!(out, 0);
            }
            if p.name != "full" {
                target_rows += 1;
            }
            red += u32::from(gap > 0);
            for (role, b) in [
                ("before", &before),
                ("local-reference", &local.rgba),
                ("full-reference", &full.rgba),
                ("expected", &expect),
                ("output", &after),
            ] {
                write_raw(mode, p.name, role, b);
            }
            println!(
                "R76_GPU_VIEWPORT_ROW mode={mode} case={} left={} top={} width={} height={} target={} unresolved={} gap={} outside={} local_exact=true full_reference_exact=true",
                p.name,
                p.origin[0],
                p.origin[1],
                p.size[0],
                p.size[1],
                p.name != "full",
                gap > 0,
                gap,
                out
            );
            wanted = expect;
        }
        // COPY_DST-only atlas is a positive new route, not an attachment.
        let copy = texture(&r, ATLAS, Kind::Good, false);
        let prior = pattern(ATLAS, 59);
        upload(&r, &copy, 0, 0, &prior);
        let before = read_all(&r, &copy);
        assert_eq!(before, prior);
        let p = COPY_PANEL;
        let f = frame(p.chart);
        let local = reference.render_to_rgba(&f, p.size[0], p.size[1]).unwrap();
        assert_eq!(local.rgba, literal(p.chart, p.size));
        stats(local.stats, p.chart);
        let expected = compose(&prior, p, &local.rgba);
        let result = route(&mut r, &f, &copy, p.origin, p.size);
        let observed = if legacy {
            assert_eq!(result.unwrap_err(), "InvalidTarget");
            "InvalidTarget"
        } else {
            stats(result.unwrap(), p.chart);
            "ok"
        };
        let output = read_all(&r, &copy);
        let gap = changes(&output, &expected);
        let out = outside(&before, &output, p);
        assert_eq!(
            output,
            if legacy {
                before.clone()
            } else {
                expected.clone()
            }
        );
        assert_eq!(gap > 0, legacy);
        assert_eq!(out, 0);
        target_rows += 1;
        red += u32::from(gap > 0);
        for (role, b) in [
            ("before", &before),
            ("local-reference", &local.rgba),
            ("expected", &expected),
            ("output", &output),
        ] {
            write_raw(mode, p.name, role, b);
        }
        println!(
            "R76_GPU_VIEWPORT_COPY_ONLY mode={mode} observed={observed} unresolved={} gap={gap} outside=0",
            gap > 0
        );
        for case in REJECTS {
            let t = texture(&r, SMALL, case.kind, true);
            let sentinel = initialize(&r, &t);
            let before = read_all(&r, &t);
            assert_eq!(before, sentinel);
            let f = changed_frame(case.frame);
            let observed = if legacy {
                "not-called"
            } else {
                let e = route(&mut r, &f, &t, case.origin, case.size).unwrap_err();
                assert_eq!(e, case.error);
                e
            };
            let after = read_all(&r, &t);
            assert_eq!(after, before);
            r.check_errors().unwrap();
            write_raw(mode, case.case, "before", &before);
            write_raw(mode, case.case, "after", &after);
            println!(
                "R76_GPU_VIEWPORT_REJECT mode={mode} case={} expected={} observed={observed} bytes={} untouched=true",
                case.case,
                case.error,
                before.len()
            );
        }
        assert_eq!(ordinary(&mut r, mode, "after"), prior_ordinary);
        assert_eq!(target_rows, 7);
        assert_eq!(red, if legacy { 7 } else { 0 });
        println!(
            "R76_GPU_VIEWPORT_MODE mode={mode} targets={target_rows} unresolved={red} rejects=18 raw=78"
        );
        unresolved += red;
        targets += target_rows;
    }
    assert_eq!(targets, 21);
    println!(
        "R76_GPU_VIEWPORT_DONE phase={phase} targets={targets} controls=9 unresolved={unresolved} rejects=54 raw=234"
    );
    let expected = if legacy && std::env::var_os("TRIA_R76_EXPECT_OLD_RED").is_none() {
        21
    } else {
        0
    };
    assert_eq!(
        unresolved, expected,
        "R76 explicit native GPU viewport capability"
    );
}

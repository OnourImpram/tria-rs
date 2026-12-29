//! R91 native explicit Full1 screen-transmitted RGB absorption test-first chart.
//! Old actual calls only existing screen refraction or ordinary rendering.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, IblData, Material, NodeShadows, PostProcessConfig, ScreenRefractionFallback,
    ScreenRefractionSettings, ShadingModel, Sun, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{
    GpuError, GpuScreenRefractionFallback, GpuScreenRefractionStatus, Options, RenderTier,
    Renderer, Stats, wgpu,
};

type Rgb = [f32; 3];
type Pixel = [u8; 4];
type Size = [u32; 2];
type Status = GpuScreenRefractionStatus;
type Fallback = GpuScreenRefractionFallback;
const DIM: Size = [64, 64];
const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const SENTINEL: Pixel = [17, 83, 149, 211];
const WHITE: Rgb = [1.0; 3];
const BLACK: Rgb = [0.0; 3];
const RED: Rgb = [1.0, 0.0, 0.0];
const BLUE: Rgb = [0.0, 0.0, 1.0];
const GREEN: Rgb = [0.0, 1.0, 0.0];
const NO_SHADOWS: NodeShadows = NodeShadows {
    cast: false,
    receive: false,
};

/// Adapter for the proposed native explicit API, present only in desired test.
pub type Route = fn(
    &mut Renderer,
    &Frame,
    &wgpu::Texture,
    ScreenRefractionSettings,
    Rgb,
    f32,
) -> Result<(Stats, Status), &'static str>;

#[derive(Clone, Copy)]
struct Panel {
    name: &'static str,
    medium: Rgb,
    length: f32,
    distance: f32,
    source: Rgb,
    old: Rgb,
    baked: Rgb,
    perspective: bool,
    partial: bool,
    gap: bool,
}
const UNIT: Panel = Panel {
    name: "unit",
    medium: [0.25, 0.5, 1.0],
    length: 1.0,
    distance: 1.0,
    source: WHITE,
    old: WHITE,
    baked: [0.25, 0.5, 1.0],
    perspective: false,
    partial: false,
    gap: true,
};
const HALF: Panel = Panel {
    name: "half",
    medium: [0.25, 1.0, 0.25],
    length: 0.5,
    baked: [0.5, 1.0, 0.5],
    ..UNIT
};
const TINTED: Panel = Panel {
    name: "tinted-source",
    medium: [0.5, 0.25, 1.0],
    source: [0.0, 1.0, 1.0],
    old: [0.0, 1.0, 1.0],
    baked: [0.0, 0.25, 1.0],
    ..UNIT
};
// Analytic literal independent baked materials; never evaluate product pow,
// source shader or CPU attenuation helper to construct these references.
const PANELS: [Panel; 15] = [
    UNIT,
    HALF,
    Panel {
        name: "double",
        medium: [0.5, 1.0, 0.5],
        length: 2.0,
        baked: [0.25, 1.0, 0.25],
        ..UNIT
    },
    Panel {
        name: "scaled-half",
        length: 2.0,
        distance: 4.0,
        ..HALF
    },
    Panel {
        name: "black-positive",
        medium: BLACK,
        baked: BLACK,
        ..UNIT
    },
    Panel {
        name: "zero-channel",
        medium: [0.0, 1.0, 0.5],
        baked: [0.0, 1.0, 0.5],
        ..UNIT
    },
    Panel {
        name: "zero-path",
        medium: BLACK,
        length: 0.0,
        baked: WHITE,
        gap: false,
        ..UNIT
    },
    Panel {
        name: "negative-zero",
        medium: BLACK,
        length: -0.0,
        baked: WHITE,
        gap: false,
        ..UNIT
    },
    Panel {
        name: "infinite-distance",
        medium: BLACK,
        distance: f32::INFINITY,
        baked: WHITE,
        gap: false,
        ..UNIT
    },
    Panel {
        name: "white",
        medium: WHITE,
        length: 3.0,
        baked: WHITE,
        gap: false,
        ..UNIT
    },
    Panel {
        name: "max-over-min",
        medium: [0.5, 1.0, 0.25],
        length: f32::MAX,
        distance: f32::from_bits(1),
        baked: GREEN,
        ..UNIT
    },
    Panel {
        name: "min-over-max",
        length: f32::from_bits(1),
        distance: f32::MAX,
        baked: WHITE,
        gap: false,
        ..UNIT
    },
    // Ambient 0.5 * (1-transmission 0.5) = 0.25 per channel.
    // Captured white * transmission 0.5 * factors [.5,0,1] adds [.25,0,.5].
    Panel {
        name: "partial-energy",
        medium: [0.5, 0.0, 1.0],
        old: [0.75; 3],
        baked: [0.5, 0.25, 0.75],
        partial: true,
        ..UNIT
    },
    Panel {
        name: "perspective-half",
        perspective: true,
        ..HALF
    },
    TINTED,
];

fn rgba(c: Rgb) -> [f32; 4] {
    [c[0], c[1], c[2], 1.0]
}
fn color(c: Rgb) -> Material {
    Material {
        base_color: rgba(c),
        unlit: true,
        ..Default::default()
    }
}
fn glass(ior: f32) -> Material {
    Material {
        base_color: [1.0; 4],
        metallic: 0.0,
        roughness: 0.045,
        ior,
        transmission: 1.0,
        specular: 0.0,
        shading_model: ShadingModel::Standard,
        ..Default::default()
    }
}
fn camera(perspective: bool) -> Frame {
    let eye = Vec3::Z * 4.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = if perspective {
        Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, 0.1, 20.0).unwrap()
    } else {
        Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.1, 20.0).unwrap()
    };
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}
fn sheet(x: [f32; 2], y: [f32; 2], z: f32, tilt: f32, m: Material) -> Draw {
    let normal = Vec3::new(tilt, 0.0, 1.0).try_normalize().unwrap();
    let mesh = MeshData::from_vertices(
        [[x[0], y[0]], [x[1], y[0]], [x[1], y[1]], [x[0], y[1]]]
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, z - tilt * x),
                normal,
                uv: [0.0; 2],
            })
            .to_vec(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    let n = Scene::new()
        .add_root(Node::new("R91 independent optical sheet"))
        .unwrap();
    Draw::new(n, Arc::new(mesh), Arc::new(m), Mat4::IDENTITY)
        .unwrap()
        .with_shadows(NO_SHADOWS)
}
fn panel(c: Panel, baked: bool) -> Frame {
    let mut f = camera(c.perspective);
    // Full opaque scene, not clear-only color. Exact authored center rectangle.
    f.draws.push(sheet(
        [-10.0, 10.0],
        [-10.0, 10.0],
        -2.0,
        0.0,
        color(c.source),
    ));
    let extent = if c.perspective { 2.0 } else { 0.5 };
    let mut m = glass(1.0);
    if c.partial {
        f.ambient = [0.5; 3];
        m.transmission = 0.5;
    }
    if baked {
        // Independent visible unlit patch at the optical surface, no optical data.
        m = color(c.baked);
        f.ambient = [0.0; 3];
    }
    f.draws
        .push(sheet([-extent, extent], [-extent, extent], 0.0, 0.0, m));
    f.validate().unwrap();
    f
}
fn renderer(mode: &str, samples: u32, tier1: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        sample_count: samples,
        shadow_size: 0,
        force_tier1: tier1,
    }))
    .unwrap();
    assert_eq!(
        r.tier(),
        if tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    assert_eq!(r.format(), FORMAT);
    let a = r.adapter_info();
    if std::env::var_os("TRIA_R91_SCREEN_ABSORPTION_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R91_ADAPTER mode={mode} samples={samples} info={a:?}");
    r
}

fn target(
    r: &Renderer,
    size: Size,
    format: wgpu::TextureFormat,
    renderable: bool,
    layers: u32,
    mips: u32,
) -> wgpu::Texture {
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R91 caller color target"),
        size: wgpu::Extent3d {
            width: size[0],
            height: size[1],
            depth_or_array_layers: layers,
        },
        mip_level_count: mips,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::COPY_SRC
            | wgpu::TextureUsages::COPY_DST
            | if renderable {
                wgpu::TextureUsages::RENDER_ATTACHMENT
            } else {
                wgpu::TextureUsages::empty()
            },
        view_formats: &[],
    })
}
fn color_target(r: &Renderer, size: Size) -> wgpu::Texture {
    target(r, size, FORMAT, true, 1, 1)
}
fn subextent(t: &wgpu::Texture, mip: u32) -> wgpu::Extent3d {
    wgpu::Extent3d {
        width: (t.width() >> mip).max(1),
        height: (t.height() >> mip).max(1),
        depth_or_array_layers: 1,
    }
}
fn subcopy(t: &wgpu::Texture, mip: u32, layer: u32) -> wgpu::TexelCopyTextureInfo<'_> {
    wgpu::TexelCopyTextureInfo {
        texture: t,
        mip_level: mip,
        origin: wgpu::Origin3d {
            x: 0,
            y: 0,
            z: layer,
        },
        aspect: wgpu::TextureAspect::All,
    }
}
fn seed(r: &Renderer, t: &wgpu::Texture) -> Vec<u8> {
    let mut expected = Vec::new();
    for mip in 0..t.mip_level_count() {
        let e = subextent(t, mip);
        for layer in 0..t.depth_or_array_layers() {
            let bytes = SENTINEL.repeat((e.width * e.height) as usize);
            r.queue().write_texture(
                subcopy(t, mip, layer),
                &bytes,
                wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(e.width * 4),
                    rows_per_image: Some(e.height),
                },
                e,
            );
            expected.extend(bytes);
        }
    }
    expected
}
// Native whole texture evidence, unpad every copied color row. Denial
// array/mip controls include every represented subresource, not only mip0.
fn read(r: &Renderer, t: &wgpu::Texture) -> Vec<u8> {
    let mut out = Vec::new();
    for mip in 0..t.mip_level_count() {
        let e = subextent(t, mip);
        let row = e.width * 4;
        let stride = row.next_multiple_of(wgpu::COPY_BYTES_PER_ROW_ALIGNMENT);
        for layer in 0..t.depth_or_array_layers() {
            let b = r.device().create_buffer(&wgpu::BufferDescriptor {
                label: Some("R91 complete color readback"),
                size: u64::from(stride) * u64::from(e.height),
                usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
                mapped_at_creation: false,
            });
            let mut enc = r
                .device()
                .create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
            enc.copy_texture_to_buffer(
                subcopy(t, mip, layer),
                wgpu::TexelCopyBufferInfo {
                    buffer: &b,
                    layout: wgpu::TexelCopyBufferLayout {
                        offset: 0,
                        bytes_per_row: Some(stride),
                        rows_per_image: Some(e.height),
                    },
                },
                e,
            );
            r.queue().submit([enc.finish()]);
            let slice = b.slice(..);
            let (tx, rx) = std::sync::mpsc::sync_channel(1);
            slice.map_async(wgpu::MapMode::Read, move |v| tx.send(v).unwrap());
            let _ = r.device().poll(wgpu::Maintain::Wait);
            rx.try_recv().unwrap().unwrap();
            r.check_errors().unwrap();
            {
                let mapped = slice.get_mapped_range();
                for padded in mapped.chunks_exact(stride as usize) {
                    out.extend_from_slice(&padded[..row as usize]);
                }
            }
            b.unmap();
        }
    }
    out
}
fn raw(mode: &str, name: &str, role: &str, bytes: &[u8]) {
    if let Some(root) = std::env::var_os("TRIA_R91_SCREEN_ABSORPTION_EVIDENCE") {
        let dir = PathBuf::from(root).join(mode);
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join(format!("{name}-{role}.rgba"));
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}
fn ordinary(r: &mut Renderer, f: &Frame, t: &wgpu::Texture) -> (Vec<u8>, Stats) {
    let s = r.render(f, t).unwrap();
    (read(r, t), s)
}
fn applied(size: Size) -> Status {
    Status::Applied {
        snapshot_bytes: size[0] as usize * size[1] as usize * 12,
    }
}
fn old(
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    length: f32,
    want: Status,
) -> (Vec<u8>, Stats) {
    let (stats, actual) = r
        .render_with_screen_refraction(f, t, ScreenRefractionSettings { ray_length: length })
        .unwrap();
    assert_eq!(actual, want);
    (read(r, t), stats)
}
fn new(
    call: Route,
    r: &mut Renderer,
    f: &Frame,
    t: &wgpu::Texture,
    c: Panel,
    want: Status,
) -> (Vec<u8>, Stats) {
    let (stats, status) = call(
        r,
        f,
        t,
        ScreenRefractionSettings {
            ray_length: c.length,
        },
        c.medium,
        c.distance,
    )
    .unwrap();
    assert_eq!(status, want);
    (read(r, t), stats)
}
fn work(s: Stats) -> (u32, u32, u64, u32) {
    (s.color_draws, s.instances, s.triangles, s.shadow_draws)
}
fn changes(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    let (a, ar) = a.as_chunks::<4>();
    let (b, br) = b.as_chunks::<4>();
    assert!(ar.is_empty() && br.is_empty());
    a.iter().zip(b).filter(|(a, b)| a != b).count()
}
fn pixel(data: &[u8], size: Size, x: u32, y: u32) -> Pixel {
    let i = ((y * size[0] + x) * 4) as usize;
    data[i..i + 4].try_into().unwrap()
}
fn encoded(c: Rgb) -> Pixel {
    // Exact pinned llvmpipe transfer calibration: identified independently
    // from uniform authored swatches in R88. Reassert in this same run.
    // Ideal rounded sRGB for 0.5 is 188; this actual native route measured 187.
    let v = c.map(|x| {
        if x == 0.0 {
            0
        } else if x == 0.25 {
            137
        } else if x == 0.5 {
            187
        } else if x == 0.75 {
            225
        } else if x == 1.0 {
            255
        } else {
            panic!("not an independently selected dyadic calibration value")
        }
    });
    [v[0], v[1], v[2], 255]
}
fn in_center(size: Size, x: u32, y: u32) -> bool {
    let [w, h] = size;
    let (q, p) = (2 * (2 * x + 1), 2 * (2 * y + 1));
    w <= q && q < 3 * w && h <= p && p < 3 * h
}
fn panel_exact(data: &[u8], size: Size, outside: Rgb, inside: Rgb) {
    assert_eq!(data.len(), (size[0] * size[1] * 4) as usize);
    for y in 0..size[1] {
        for x in 0..size[0] {
            let want = if in_center(size, x, y) {
                inside
            } else {
                outside
            };
            assert_eq!(pixel(data, size, x, y), encoded(want));
        }
    }
}
fn calibration(r: &mut Renderer, t: &wgpu::Texture) {
    let mut f = camera(false);
    let bounds = [0, 12, 24, 36, 48, 64];
    let colors = [0.0, 0.25, 0.5, 0.75, 1.0];
    for (i, value) in colors.into_iter().enumerate() {
        let lo = bounds[i] as f32 / 32.0 - 1.0;
        let hi = bounds[i + 1] as f32 / 32.0 - 1.0;
        f.draws
            .push(sheet([lo, hi], [-1.0, 1.0], -2.0, 0.0, color([value; 3])));
    }
    let (a, _) = ordinary(r, &f, t);
    let (b, _) = ordinary(r, &f, t);
    raw("full1", "calibration", "flat", &a);
    raw("full1", "calibration", "repeat", &b);
    assert_eq!(a, b);
    for y in 0..64 {
        for x in 0..64 {
            let i = [12, 24, 36, 48].iter().filter(|&&b| x >= b).count();
            assert_eq!(pixel(&a, DIM, x, y), encoded([colors[i]; 3]));
        }
    }
    println!("R91_CALIBRATION codes=0,137,187,225,255 ideal_mid=188 whole_exact=true");
}
fn observe_panel(r: &mut Renderer, t: &wgpu::Texture, c: Panel, route: Option<Route>) {
    let f = panel(c, false);
    let reference = panel(c, true);
    let (ordinary_image, os) = ordinary(r, &f, t);
    let (a, s) = old(r, &f, t, c.length, applied(DIM));
    let (again, repeat) = old(r, &f, t, c.length, applied(DIM));
    let (b, _) = ordinary(r, &reference, t);
    raw("full1", c.name, "ordinary", &ordinary_image);
    raw("full1", c.name, "old-optical", &a);
    raw("full1", c.name, "old-repeat", &again);
    raw("full1", c.name, "baked", &b);
    panel_exact(&a, DIM, c.source, c.old);
    panel_exact(&b, DIM, c.source, c.baked);
    assert_eq!(a, again);
    assert_eq!(work(os), work(s));
    assert_eq!(work(repeat), work(s));
    let gap = if c.gap { 1024 } else { 0 };
    assert_eq!(changes(&a, &b), gap);
    if let Some(call) = route {
        let (actual, sa) = new(call, r, &f, t, c, applied(DIM));
        let (repeated, sr) = new(call, r, &f, t, c, applied(DIM));
        raw("full1", c.name, "absorbed", &actual);
        raw("full1", c.name, "absorbed-repeat", &repeated);
        assert_eq!(actual, b);
        assert_eq!(repeated, b);
        assert_eq!(work(sa), work(s));
        assert_eq!(work(sr), work(s));
    }
    println!(
        "R91_PANEL name={} gap={gap} actual_absorption={} work_exact=true",
        c.name,
        route.is_some()
    );
}

#[derive(Clone, Copy)]
struct Bent {
    name: &'static str,
    tilt: f32,
    swap: bool,
    blocker: u8, // 0 none, 1 exit, 2 center
    length: f32,
    source_x: u32,
    old_center: Rgb,
    visible: usize,
}
const BEND: Bent = Bent {
    name: "bend-left",
    tilt: 0.75,
    swap: false,
    blocker: 0,
    length: 1.0,
    source_x: 25,
    old_center: RED,
    visible: 1024,
};
const BENDS: [Bent; 6] = [
    BEND,
    Bent {
        name: "bend-right",
        tilt: -0.75,
        source_x: 39,
        old_center: BLUE,
        ..BEND
    },
    Bent {
        name: "bend-swap",
        swap: true,
        old_center: BLUE,
        ..BEND
    },
    Bent {
        name: "exit-blocked",
        blocker: 1,
        old_center: BLUE,
        visible: 992,
        ..BEND
    },
    Bent {
        name: "center-blocked",
        blocker: 2,
        old_center: GREEN,
        visible: 1008,
        ..BEND
    },
    Bent {
        name: "offscreen-exit",
        length: 64.0,
        old_center: BLUE,
        ..BEND
    },
];
fn blocker_rect(c: Bent) -> Option<[u32; 4]> {
    match c.blocker {
        1 => Some([22, 28, 26, 36]),
        2 => Some([30, 30, 34, 34]),
        _ => None,
    }
}
fn inside([l, t, r, b]: [u32; 4], x: u32, y: u32) -> bool {
    l <= x && x < r && t <= y && y < b
}
fn bent_source(c: Bent, attenuated: bool) -> Frame {
    let mut f = camera(false);
    // Stripe and foreground blocker bounds are exact integer pixel edges.
    let boundary = if c.tilt > 0.0 { -0.125 } else { 0.125 };
    let (left, right) = if c.swap { (BLUE, RED) } else { (RED, BLUE) };
    let tint = |rgb: Rgb| {
        if attenuated {
            [rgb[0] * 0.5, rgb[1], rgb[2] * 0.25]
        } else {
            rgb
        }
    };
    f.draws.push(sheet(
        [-10.0, boundary],
        [-10.0, 10.0],
        -2.0,
        0.0,
        color(tint(left)),
    ));
    f.draws.push(sheet(
        [boundary, 10.0],
        [-10.0, 10.0],
        -2.0,
        0.0,
        color(tint(right)),
    ));
    if let Some([l, t, r, b]) = blocker_rect(c) {
        let x = [l as f32 / 32.0 - 1.0, r as f32 / 32.0 - 1.0];
        let y = [1.0 - b as f32 / 32.0, 1.0 - t as f32 / 32.0];
        f.draws.push(sheet(x, y, 1.0, 0.0, color(GREEN)));
    }
    f
}
fn with_glass(mut f: Frame, c: Bent) -> Frame {
    f.draws
        .push(sheet([-0.5, 0.5], [-0.5, 0.5], 0.0, c.tilt, glass(1.5)));
    f.validate().unwrap();
    f
}
fn bent_expected(a: &[u8], b: &[u8], source: &[u8], baked_source: &[u8], c: Bent) -> Vec<u8> {
    let mut wanted = Vec::with_capacity(a.len());
    let boundary = if c.tilt > 0.0 { 28 } else { 36 };
    let (left, right) = if c.swap { (BLUE, RED) } else { (RED, BLUE) };
    let attenuate = |p: Pixel| match p {
        [255, 0, 0, 255] => encoded([0.5, 0.0, 0.0]),
        [0, 0, 255, 255] => encoded([0.0, 0.0, 0.25]),
        [0, 255, 0, 255] => encoded(GREEN),
        _ => panic!("unexpected pure scene/source pixel {p:?}"),
    };
    for y in 0..64 {
        for x in 0..64 {
            let front = blocker_rect(c).is_some_and(|q| inside(q, x, y));
            let src = if front {
                GREEN
            } else if x < boundary {
                left
            } else {
                right
            };
            assert_eq!(pixel(source, DIM, x, y), encoded(src));
            assert_eq!(pixel(baked_source, DIM, x, y), attenuate(encoded(src)));
            let previous = pixel(a, DIM, x, y);
            let visible = in_center(DIM, x, y) && !front;
            let expected = if visible {
                let mapped = attenuate(previous);
                // Actual independently source-baked existing optical route.
                assert_eq!(pixel(b, DIM, x, y), mapped);
                mapped
            } else {
                assert_eq!(previous, encoded(src));
                assert_eq!(pixel(b, DIM, x, y), attenuate(encoded(src)));
                previous
            };
            wanted.extend(expected);
        }
    }
    wanted
}
fn observe_bent(r: &mut Renderer, t: &wgpu::Texture, c: Bent, route: Option<Route>) {
    // Independent Snell center derivation; actual guarded source may choose
    // straight for an exit blocker/offscreen or skip a front-occluded pixel.
    let eta = 2.0_f64 / 3.0;
    let ray = 0.6 * (eta * 0.8 - (1.0 - eta * eta * (1.0 - 0.8_f64.powi(2))).sqrt());
    let center = 1.0 / 64.0;
    let sign = if c.tilt > 0.0 { 1.0 } else { -1.0 };
    let x = ((1.0 + center + sign * ray) * 32.0).floor() as u32;
    assert_eq!(x, c.source_x);
    let source = bent_source(c, false);
    let tinted = bent_source(c, true);
    let f = with_glass(source.clone(), c);
    let baked_f = with_glass(tinted.clone(), c);
    let (source_image, _) = ordinary(r, &source, t);
    let (tinted_image, _) = ordinary(r, &tinted, t);
    let (ordinary_image, os) = ordinary(r, &f, t);
    let (a, stats) = old(r, &f, t, c.length, applied(DIM));
    let (again, sr) = old(r, &f, t, c.length, applied(DIM));
    let (baked, _) = old(r, &baked_f, t, c.length, applied(DIM));
    for (role, data) in [
        ("source", &source_image),
        ("baked-source", &tinted_image),
        ("ordinary", &ordinary_image),
        ("old-optical", &a),
        ("old-repeat", &again),
        ("baked-optical", &baked),
    ] {
        raw("full1", c.name, role, data);
    }
    let wanted = bent_expected(&a, &baked, &source_image, &tinted_image, c);
    assert_eq!(a, again);
    assert_eq!(work(stats), work(os));
    assert_eq!(work(stats), work(sr));
    assert_eq!(pixel(&a, DIM, 32, 32), encoded(c.old_center));
    assert_eq!(changes(&a, &wanted), c.visible);
    if c.blocker == 1 {
        assert_eq!(pixel(&source_image, DIM, x, 32), encoded(GREEN));
    }
    if let Some(call) = route {
        let medium = Panel {
            medium: [0.5, 1.0, 0.25],
            length: c.length,
            distance: c.length,
            ..UNIT
        };
        for role in ["absorbed", "absorbed-repeat"] {
            let (got, s) = new(call, r, &f, t, medium, applied(DIM));
            raw("full1", c.name, role, &got);
            assert_eq!(got, wanted);
            assert_eq!(work(s), work(stats));
        }
    }
    println!(
        "R91_BENT name={} unit_snell_x={} observed_center={:?} gap={} actual_absorption={} work_exact=true",
        c.name,
        c.source_x,
        pixel(&a, DIM, 32, 32),
        c.visible,
        route.is_some()
    );
}

fn reflection(r: &mut Renderer, t: &wgpu::Texture, environment: bool, route: Option<Route>) {
    let name = if environment {
        "reflection-ibl"
    } else {
        "reflection-direct"
    };
    let mut reference = camera(false);
    reference
        .draws
        .push(sheet([-10.0, 10.0], [-10.0, 10.0], -2.0, 0.0, color(BLACK)));
    let mut m = glass(1.5);
    m.base_color = [0.0, 0.0, 0.0, 1.0];
    m.specular = 1.0;
    m.transmission = 0.0;
    if environment {
        reference.environment = Some(IblData::procedural_studio(1.0));
    } else {
        reference.sun = Sun {
            direction: Vec3::new(0.03, 0.0, 1.0),
            color: WHITE,
        };
        reference.lights.sun = Some(reference.sun);
    }
    reference
        .draws
        .push(sheet([-0.5, 0.5], [-0.5, 0.5], 0.0, 0.0, m));
    let mut f = reference.clone();
    Arc::make_mut(&mut f.draws.last_mut().unwrap().material).transmission = 1.0;
    let (b, _) = ordinary(r, &reference, t);
    let (ordinary_image, os) = ordinary(r, &f, t);
    let (a, s) = old(r, &f, t, 1.0, applied(DIM));
    let (again, sr) = old(r, &f, t, 1.0, applied(DIM));
    for (role, data) in [
        ("opaque-reference", &b),
        ("ordinary", &ordinary_image),
        ("old-optical", &a),
        ("old-repeat", &again),
    ] {
        raw("full1", name, role, data);
    }
    assert_eq!(a, b);
    assert_eq!(a, again);
    assert_ne!(pixel(&a, DIM, 32, 32), encoded(BLACK));
    assert_ne!(pixel(&ordinary_image, DIM, 32, 32), pixel(&a, DIM, 32, 32));
    assert_eq!(work(os), work(s));
    assert_eq!(work(sr), work(s));
    if let Some(call) = route {
        let c = Panel {
            medium: BLACK,
            ..UNIT
        };
        for role in ["absorbed", "absorbed-repeat"] {
            let (got, stats) = new(call, r, &f, t, c, applied(DIM));
            raw("full1", name, role, &got);
            assert_eq!(got, b);
            assert_eq!(work(stats), work(s));
        }
    }
    println!(
        "R91_REFLECTION name={name} positive=true actual_absorption={} exact=true",
        route.is_some()
    );
}

fn fallback_frame(name: &str) -> (Frame, Status, &'static str) {
    use ScreenRefractionFallback as P;
    let mut f = panel(UNIT, false);
    let (want, label) = match name {
        "no-optical" => {
            f.draws.pop().unwrap();
            (Status::NoOpticalDraw, "NoOpticalDraw")
        }
        "hidden" => {
            f.draws.last_mut().unwrap().layer_mask = 0;
            (Status::NoOpticalDraw, "NoOpticalDraw")
        }
        "rough" => {
            Arc::make_mut(&mut f.draws.last_mut().unwrap().material).roughness = 0.5;
            (
                Status::LegacyFallback(Fallback::Profile(P::UnsupportedMaterial)),
                "UnsupportedMaterial",
            )
        }
        "metal" => {
            Arc::make_mut(&mut f.draws.last_mut().unwrap().material).metallic = 1.0;
            (
                Status::LegacyFallback(Fallback::Profile(P::UnsupportedMaterial)),
                "UnsupportedMaterial",
            )
        }
        "two-glass" => {
            f.draws.push(f.draws.last().unwrap().clone());
            (
                Status::LegacyFallback(Fallback::Profile(P::UnsupportedScene)),
                "UnsupportedScene",
            )
        }
        "mixed-blend" => {
            f.draws.push(sheet(
                [-0.25, 0.25],
                [-0.25, 0.25],
                1.0,
                0.0,
                Material {
                    base_color: [0.0, 1.0, 0.0, 0.5],
                    unlit: true,
                    blend: true,
                    ..Default::default()
                },
            ));
            (
                Status::LegacyFallback(Fallback::Profile(P::UnsupportedScene)),
                "UnsupportedScene",
            )
        }
        "jitter" => {
            f.apply_subpixel_jitter([0.01, 0.0]).unwrap();
            (
                Status::LegacyFallback(Fallback::Profile(P::UnsupportedCamera)),
                "UnsupportedCamera",
            )
        }
        "post" => {
            f.post_process = PostProcessConfig::default();
            (
                Status::LegacyFallback(Fallback::Profile(P::UnsupportedPost)),
                "UnsupportedPost",
            )
        }
        "full4" => (
            Status::LegacyFallback(Fallback::UnsupportedSamples),
            "UnsupportedSamples",
        ),
        "tier1" => (
            Status::LegacyFallback(Fallback::UnsupportedTier),
            "UnsupportedTier",
        ),
        _ => unreachable!(),
    };
    f.validate().unwrap();
    (f, want, label)
}
fn observe_fallback(
    r: &mut Renderer,
    t: &wgpu::Texture,
    mode: &str,
    name: &str,
    route: Option<Route>,
) {
    let (f, want, label) = fallback_frame(name);
    let (ordinary_image, os) = ordinary(r, &f, t);
    let (a, s) = old(r, &f, t, UNIT.length, want);
    let (again, sr) = old(r, &f, t, UNIT.length, want);
    for (role, data) in [
        ("ordinary", &ordinary_image),
        ("old-fallback", &a),
        ("old-repeat", &again),
    ] {
        raw(mode, name, role, data);
    }
    assert_eq!(a, ordinary_image);
    assert_eq!(again, ordinary_image);
    assert_eq!(work(os), work(s));
    assert_eq!(work(sr), work(s));
    if let Some(call) = route {
        for role in ["absorbed-fallback", "absorbed-repeat"] {
            let (got, stats) = new(call, r, &f, t, UNIT, want);
            raw(mode, name, role, &got);
            assert_eq!(got, ordinary_image);
            assert_eq!(work(stats), work(s));
        }
    }
    println!(
        "R91_FALLBACK mode={mode} name={name} status={label} actual_absorption={} ordinary_exact=true",
        route.is_some()
    );
}

const DENIALS: [&str; 23] = [
    "color-nan-r",
    "color-inf-g",
    "color-neg-inf-b",
    "color-negative",
    "color-above-one",
    "color-zero-path",
    "color-hidden",
    "color-no-optical",
    "distance-nan",
    "distance-zero",
    "distance-negative-zero",
    "distance-negative",
    "distance-neg-inf",
    "ray-negative",
    "ray-nan",
    "ray-inf",
    "ray-neg-inf",
    "ray-white",
    "invalid-frame",
    "wrong-format",
    "missing-render-usage",
    "array-target",
    "mip-target",
];
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R91 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
fn denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    let mut f = panel(UNIT, false);
    let mut c = UNIT;
    let mut format = FORMAT;
    let mut renderable = true;
    let mut layers = 1;
    let mut mips = 1;
    let expected = match name {
        "color-nan-r" => {
            c.medium[0] = f32::NAN;
            "InvalidAttenuationColor"
        }
        "color-inf-g" => {
            c.medium[1] = f32::INFINITY;
            "InvalidAttenuationColor"
        }
        "color-neg-inf-b" => {
            c.medium[2] = f32::NEG_INFINITY;
            "InvalidAttenuationColor"
        }
        "color-negative" => {
            c.medium[0] = -0.25;
            "InvalidAttenuationColor"
        }
        "color-above-one" => {
            c.medium[1] = 1.25;
            "InvalidAttenuationColor"
        }
        "color-zero-path" => {
            c.medium[2] = f32::NAN;
            c.length = 0.0;
            "InvalidAttenuationColor"
        }
        "color-hidden" => {
            c.medium[0] = f32::NAN;
            f.draws.last_mut().unwrap().layer_mask = 0;
            "InvalidAttenuationColor"
        }
        "color-no-optical" => {
            c.medium[0] = f32::NAN;
            f.draws.pop().unwrap();
            "InvalidAttenuationColor"
        }
        "distance-nan" => {
            c.distance = f32::NAN;
            "InvalidAttenuationDistance"
        }
        "distance-zero" => {
            c.distance = 0.0;
            "InvalidAttenuationDistance"
        }
        "distance-negative-zero" => {
            c.distance = -0.0;
            "InvalidAttenuationDistance"
        }
        "distance-negative" => {
            c.distance = -1.0;
            "InvalidAttenuationDistance"
        }
        "distance-neg-inf" => {
            c.distance = f32::NEG_INFINITY;
            "InvalidAttenuationDistance"
        }
        "ray-negative" => {
            c.length = -1.0;
            "InvalidRayLength"
        }
        "ray-nan" => {
            c.length = f32::NAN;
            "InvalidRayLength"
        }
        "ray-inf" => {
            c.length = f32::INFINITY;
            c.distance = f32::INFINITY;
            "InvalidRayLength"
        }
        "ray-neg-inf" => {
            c.length = f32::NEG_INFINITY;
            "InvalidRayLength"
        }
        "ray-white" => {
            c.length = -1.0;
            c.medium = WHITE;
            "InvalidRayLength"
        }
        "invalid-frame" => {
            f.clear[0] = f32::NAN;
            "Frame"
        }
        "wrong-format" => {
            format = wgpu::TextureFormat::Rgba8Unorm;
            "InvalidTarget"
        }
        "missing-render-usage" => {
            renderable = false;
            "InvalidTarget"
        }
        "array-target" => {
            layers = 2;
            "InvalidTarget"
        }
        "mip-target" => {
            mips = 2;
            "InvalidTarget"
        }
        "consumed-backend" => "Backend",
        _ => unreachable!(),
    };
    assert_eq!(f.validate().is_err(), name == "invalid-frame");
    let t = target(r, DIM, format, renderable, layers, mips);
    let sentinel = seed(r, &t);
    let before = read(r, &t);
    raw(mode, name, "deny-before", &before);
    assert_eq!(before, sentinel);
    if name == "consumed-backend" {
        real_fault(r);
        println!("R91_BACKEND mode={mode} real_callback=true consumed_once=true");
    }
    // Old no-call is not an observed old typed rejection.
    let observed = route.map(|call| {
        call(
            r,
            &f,
            &t,
            ScreenRefractionSettings {
                ray_length: c.length,
            },
            c.medium,
            c.distance,
        )
        .unwrap_err()
    });
    let after = read(r, &t);
    raw(mode, name, "deny-after", &after);
    assert_eq!(after, before);
    if let Some(value) = observed {
        assert_eq!(value, expected);
    }
    println!(
        "R91_DENIAL mode={mode} name={name} expected={expected} observed={} bytes={} unchanged=true",
        observed.unwrap_or("not-called"),
        before.len()
    );
}
fn recovery_after_fault(r: &mut Renderer, t: &wgpu::Texture, route: Option<Route>) {
    let f = panel(UNIT, false);
    // No unrelated rendering or cache reset occurs between the real consumed
    // backend denial and this actual admitted retry.
    if let Some(call) = route {
        let (got, _) = new(call, r, &f, t, UNIT, applied(DIM));
        raw("full1", "post-fault", "absorbed", &got);
        panel_exact(&got, DIM, UNIT.source, UNIT.baked);
    }
    let (a, _) = old(r, &f, t, UNIT.length, applied(DIM));
    raw("full1", "post-fault", "old-optical", &a);
    panel_exact(&a, DIM, UNIT.source, UNIT.old);
    println!(
        "R91_RECOVERY actual_absorption={} exact=true",
        route.is_some()
    );
}
fn lifecycle(r: &mut Renderer, route: Option<Route>) {
    // Same caller target and same actual renderer, no ordinary renders between
    // desired A→B→A. Raw old references are independent ordinary authored swatches.
    let size = [65, 33];
    let t = color_target(r, size);
    let a = panel(UNIT, false);
    let b = panel(TINTED, false);
    let (ra, _) = ordinary(r, &panel(UNIT, true), &t);
    let (rb, _) = ordinary(r, &panel(TINTED, true), &t);
    let (oa, sa) = old(r, &a, &t, UNIT.length, applied(size));
    let (ob, sb) = old(r, &b, &t, TINTED.length, applied(size));
    let (oa2, sa2) = old(r, &a, &t, UNIT.length, applied(size));
    for (role, data) in [
        ("a-baked", &ra),
        ("b-baked", &rb),
        ("a-old", &oa),
        ("b-old", &ob),
        ("a-old-repeat", &oa2),
    ] {
        raw("full1", "lifecycle", role, data);
    }
    panel_exact(&ra, size, UNIT.source, UNIT.baked);
    panel_exact(&rb, size, TINTED.source, TINTED.baked);
    panel_exact(&oa, size, UNIT.source, UNIT.old);
    panel_exact(&ob, size, TINTED.source, TINTED.old);
    assert_eq!(oa, oa2);
    assert_eq!(work(sa), work(sa2));
    if let Some(call) = route {
        for (role, f, c, expected, stats) in [
            ("a-absorbed", &a, UNIT, &ra, sa),
            ("b-absorbed", &b, TINTED, &rb, sb),
            ("a-absorbed-repeat", &a, UNIT, &ra, sa),
        ] {
            let (got, sg) = new(call, r, f, &t, c, applied(size));
            raw("full1", "lifecycle", role, &got);
            assert_eq!(&got, expected);
            assert_eq!(work(sg), work(stats));
        }
        // A true consumed backend marker was handled above; clear/recreate
        // and ordinary/old return must not reuse stale factors.
        r.clear_cache();
        let (got, sg) = new(call, r, &a, &t, UNIT, applied(size));
        raw("full1", "lifecycle", "after-clear-absorbed", &got);
        assert_eq!(got, ra);
        assert_eq!(work(sg), work(sa));
    }
    let (returned, so) = old(r, &a, &t, UNIT.length, applied(size));
    raw("full1", "lifecycle", "old-return", &returned);
    assert_eq!(returned, oa);
    assert_eq!(work(so), work(sa));
    let (plain, _) = ordinary(r, &a, &t);
    raw("full1", "lifecycle", "ordinary-return", &plain);
    // Compare a fresh independent ordinary render, not a previous new result.
    let (repeat, _) = ordinary(r, &a, &t);
    raw("full1", "lifecycle", "ordinary-repeat", &repeat);
    assert_eq!(plain, repeat);
    println!(
        "R91_LIFECYCLE size=65x33 actual_absorption={} aba_exact=true old_return_exact=true ordinary_exact=true",
        route.is_some()
    );
}

/// Execute frozen genuine old and desired actual optical evidence and controls.
pub fn run(route: Option<Route>) {
    let mut r = renderer("full1", 1, false);
    let t = color_target(&r, DIM);
    calibration(&mut r, &t);
    for c in PANELS {
        observe_panel(&mut r, &t, c, route);
    }
    for c in BENDS {
        observe_bent(&mut r, &t, c, route);
    }
    reflection(&mut r, &t, false, route);
    reflection(&mut r, &t, true, route);
    for name in [
        "no-optical",
        "hidden",
        "rough",
        "metal",
        "two-glass",
        "mixed-blend",
        "jitter",
        "post",
    ] {
        observe_fallback(&mut r, &t, "full1", name, route);
    }
    for name in DENIALS {
        denial(&mut r, "full1", name, route);
    }
    denial(&mut r, "full1", "consumed-backend", route);
    recovery_after_fault(&mut r, &t, route);
    lifecycle(&mut r, route);
    for (mode, samples, tier) in [("full4", 4, false), ("tier1", 1, true)] {
        let mut r = renderer(mode, samples, tier);
        let t = color_target(&r, DIM);
        observe_fallback(&mut r, &t, mode, mode, route);
        denial(&mut r, mode, "color-nan-r", route);
        denial(&mut r, mode, "ray-inf", route);
    }
    println!(
        "R91_TERMINAL desired={} panels=15 bent=6 reflection=2 fallback=10 denials=28",
        route.is_some()
    );
}

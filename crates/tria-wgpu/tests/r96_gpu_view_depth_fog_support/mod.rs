//! Frozen R96 positive view-depth fog tests. Ordinary legacy and independently
//! authored baked references are real existing render calls, never the proposed API.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Draw, Fog, Frame, IblData, Material, NodeShadows, PointLight, ShadingModel,
    Texture, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{GpuError, Options, RenderTier, Renderer, Stats, wgpu};

type Size = [u32; 2];
type Rect = [u32; 4];
type Pixel = [u8; 4];
const SIZE: u32 = 64;
const DIM: Size = [SIZE, SIZE];
const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const SENTINEL: Pixel = [17, 83, 149, 211];
const BLACK: Pixel = [0, 0, 0, 255];
const MAGENTA: Pixel = [255, 0, 255, 255];
const NO_SHADOWS: NodeShadows = NodeShadows {
    cast: false,
    receive: false,
};
const CELLS: [Rect; 4] = [
    [16, 16, 32, 32],
    [32, 16, 48, 32],
    [16, 32, 32, 48],
    [32, 32, 48, 48],
];
const OFFSET: [Rect; 4] = [
    [0, 16, 16, 32],
    [24, 16, 40, 32],
    [0, 32, 16, 48],
    [24, 32, 40, 48],
];
const A: [f32; 3] = [0.25, 0.5, 0.75];
const WHITE: [f32; 3] = [1.0; 3];
const ZERO: [f32; 3] = [0.0; 3];

/// Independent test request formula, mapped to the new native API only by the desired call.
#[derive(Clone, Copy, Debug)]
pub enum Profile {
    /// Smoothstep in positive view-space depth.
    Smoothstep {
        /// Linear fog color.
        color: [f32; 3],
        /// Lower endpoint.
        near: f32,
        /// Upper endpoint.
        far: f32,
    },
    /// Exponential-squared positive view-space depth.
    Exp2 {
        /// Linear fog color.
        color: [f32; 3],
        /// Density.
        density: f32,
    },
}

/// Original draw ordinal before ordinary visible/opaque grouping.
#[derive(Clone, Copy, Debug)]
pub struct Request {
    /// Original draw index.
    pub draw_index: usize,
    /// Independent supplied fog profile.
    pub profile: Profile,
}

/// Stable typed error projection, not a stringification or old no-call result.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Denial {
    /// Exact error variant.
    pub kind: &'static str,
    /// Original draw ordinal when present.
    pub ordinal: Option<usize>,
    /// First invalid original vertex when present.
    pub vertex: Option<usize>,
}
type Route = fn(&mut Renderer, &Frame, &wgpu::Texture, &[Request]) -> Result<Stats, Denial>;
fn err(kind: &'static str, ordinal: Option<usize>) -> Denial {
    Denial {
        kind,
        ordinal,
        vertex: None,
    }
}
fn depth_error(vertex: usize) -> Denial {
    Denial {
        kind: "InvalidDepth",
        ordinal: Some(0),
        vertex: Some(vertex),
    }
}
fn smooth(color: [f32; 3], near: f32, far: f32) -> Profile {
    Profile::Smoothstep { color, near, far }
}
fn exp2(color: [f32; 3], density: f32) -> Profile {
    Profile::Exp2 { color, density }
}
fn default_profile() -> Profile {
    smooth(WHITE, 1.0, 3.0)
}
fn req(i: usize, profile: Profile) -> Request {
    Request {
        draw_index: i,
        profile,
    }
}

#[derive(Clone, Copy)]
enum Camera {
    Ortho,
    Perspective,
    Rotated,
}
fn camera(c: Camera) -> (Mat4, Mat4, Vec3) {
    let world = match c {
        Camera::Rotated => Mat4::from_cols([
            0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 2.0, 1.0, 3.0, 1.0,
        ]),
        _ => Mat4::IDENTITY,
    };
    let projection = match c {
        Camera::Perspective => {
            let mut p =
                Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, 0.5, 8.0).unwrap();
            // Exact perspective XY, independently known ray coordinate.
            p.elements[0] = 1.0;
            p.elements[5] = 1.0;
            p
        }
        _ => Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.5, 8.0).unwrap(),
    };
    let eye = world.transform_point(Vec3::ZERO).unwrap();
    (world, projection, eye)
}
fn neutral(c: Camera, lit: bool, fog: Fog) -> Frame {
    let (w, p, eye) = camera(c);
    let mut f = Frame::new_with_camera(w.inverse().unwrap(), p, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.0; 3];
    f.sun.color = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.0;
    f.lights.directionals.clear();
    f.lights.fog = fog;
    f.layer_mask = 1;
    if lit {
        f.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [1.0; 3],
            intensity: std::f32::consts::PI,
        });
    }
    f
}
fn mesh(c: Camera, rect: Rect, depths: [f32; 2]) -> Arc<MeshData> {
    let (w, _, _) = camera(c);
    let [l, t, r, b] = rect;
    let [dl, dr] = depths;
    let vertices = [(l, b, dl), (r, b, dr), (r, t, dr), (l, t, dl)].map(|(x, y, d)| {
        let span = if matches!(c, Camera::Perspective) {
            d
        } else {
            1.0
        };
        Vertex {
            position: w
                .transform_point(Vec3::new(
                    (x as f32 / 32.0 - 1.0) * span,
                    (1.0 - y as f32 / 32.0) * span,
                    -d,
                ))
                .unwrap(),
            normal: w.transform_vector(Vec3::Z),
            uv: [0.5; 2],
        }
    });
    Arc::new(MeshData::from_vertices(vertices.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap())
}
fn push(
    s: &mut Scene,
    f: &mut Frame,
    m: Arc<MeshData>,
    mat: Arc<Material>,
    model: Mat4,
    layer: u32,
) {
    let n = s
        .add_root(Node::new("R96 explicit depth fog panel"))
        .unwrap();
    f.draws.push(
        Draw::new(n, m, mat, model)
            .unwrap()
            .with_shadows(NO_SHADOWS)
            .with_layer_mask(layer),
    );
}
fn unlit(c: [f32; 3]) -> Arc<Material> {
    Arc::new(Material {
        base_color: [c[0], c[1], c[2], 1.0],
        unlit: true,
        ..Default::default()
    })
}
fn emissive(c: [f32; 3]) -> Arc<Material> {
    Arc::new(Material {
        base_color: [0.0, 0.0, 0.0, 1.0],
        emissive: c,
        roughness: 1.0,
        specular: 0.0,
        ..Default::default()
    })
}
fn lit_material() -> Arc<Material> {
    Arc::new(Material {
        base_color: [0.25, 0.5, 0.75, 1.0],
        roughness: 1.0,
        metallic: 0.0,
        ior: 1.5,
        specular: 1.0,
        ..Default::default()
    })
}
// Independent forward/inverse continuous sRGB around the HDR-linear bake, f64
// oracle from the authored scalar, not any new product function or decoded byte.
fn encode(v: f64) -> f64 {
    if v <= 0.0031308 {
        12.92 * v
    } else {
        1.055 * v.powf(1.0 / 2.4) - 0.055
    }
}
fn decode(v: f64) -> f64 {
    if v <= 0.04045 {
        v / 12.92
    } else {
        ((v + 0.055) / 1.055).powf(2.4)
    }
}
fn bake(source: [f32; 3], profile: Profile, depth: f64) -> [f32; 3] {
    let (color, f) = match profile {
        Profile::Smoothstep { color, near, far } => {
            let q =
                ((depth - f64::from(near)) / (f64::from(far) - f64::from(near))).clamp(0.0, 1.0);
            (color, q * q * (3.0 - 2.0 * q))
        }
        Profile::Exp2 { color, density } => {
            let q = f64::from(density) * depth;
            (color, 1.0 - (-q * q).exp())
        }
    };
    if f == 0.0 {
        return source;
    }
    if f == 1.0 {
        return color;
    }
    std::array::from_fn(|i| {
        decode((1.0 - f) * encode(f64::from(source[i])) + f * encode(f64::from(color[i]))) as f32
    })
}
fn baked_material(c: [f32; 3]) -> Arc<Material> {
    if c.iter().any(|v| *v > 1.0) {
        emissive(c)
    } else {
        unlit(c)
    }
}
fn radial() -> Fog {
    Fog::Linear {
        color: ZERO,
        near: 0.0,
        far: 4.0,
    }
}
const CHARTS: [(&str, usize); 16] = [
    ("smooth-quarter", 1024),
    ("smooth-five-eighths", 1024),
    ("smooth-endpoints", 512),
    ("exp2-depths", 1024),
    ("zero-density", 0),
    ("negative-zero-density", 0),
    ("legacy-unlit", 1024),
    ("radial-replaced", 1024),
    ("zero-replace", 1024),
    ("perspective-depths", 1024),
    ("rotated-camera", 1024),
    ("perspective-slope", 512),
    ("lit-standard", 1024),
    ("lit-neutral", 0),
    ("hdr-mid", 1024),
    ("occluder", 512),
];
fn slope_depth(x: f64) -> f64 {
    2.0 / (1.0 - 1.25 * x)
}
fn chart(name: &str, baked: bool) -> (Frame, Vec<Request>) {
    let c = match name {
        "perspective-depths" | "perspective-slope" => Camera::Perspective,
        "rotated-camera" => Camera::Rotated,
        _ => Camera::Ortho,
    };
    let lit = matches!(name, "lit-standard" | "lit-neutral");
    let fog = if matches!(name, "legacy-unlit" | "radial-replaced" | "zero-replace") {
        radial()
    } else {
        Fog::None
    };
    let mut f = neutral(c, lit, fog);
    let mut s = Scene::new();
    let mut requests = Vec::new();
    if name == "perspective-slope" {
        let profile = smooth(WHITE, 0.1875, 3.9375);
        if baked {
            for x in 24..40 {
                let d = slope_depth(2.0 * (f64::from(x) + 0.5) / 64.0 - 1.0);
                push(
                    &mut s,
                    &mut f,
                    mesh(c, [x, 16, x + 1, 48], [d as f32; 2]),
                    baked_material(bake(ZERO, profile, d)),
                    Mat4::IDENTITY,
                    1,
                );
            }
        } else {
            push(
                &mut s,
                &mut f,
                mesh(
                    c,
                    [24, 16, 40, 48],
                    [slope_depth(-0.25) as f32, slope_depth(0.25) as f32],
                ),
                unlit(ZERO),
                Mat4::IDENTITY,
                1,
            );
            requests.push(req(0, profile));
        }
        f.validate().unwrap();
        return (f, requests);
    }
    let depths = match name {
        "smooth-quarter" => [1.5; 4],
        "smooth-endpoints" => [0.75, 1.0, 3.0, 3.5],
        "exp2-depths" => [1.375, 2.0, 3.0, 2.0],
        "perspective-depths" => [1.5, 2.25, 1.5, 2.25],
        "rotated-camera" => [2.25; 4],
        "lit-standard" | "lit-neutral" => [2.0625; 4],
        "hdr-mid" => [2.0; 4],
        _ => [2.25; 4],
    };
    let rects = if matches!(name, "radial-replaced" | "zero-replace") {
        OFFSET
    } else {
        CELLS
    };
    for (i, (&r, &d)) in rects.iter().zip(&depths).enumerate() {
        let profile = match name {
            "zero-density" | "lit-neutral" => exp2(WHITE, 0.0),
            "negative-zero-density" => exp2(WHITE, -0.0),
            "zero-replace" => exp2(ZERO, 0.0),
            "exp2-depths" => exp2(WHITE, 0.5),
            "radial-replaced" => smooth(ZERO, 1.0, 3.0),
            "lit-standard" => smooth([0.0, 0.5, 1.0], 1.0, 3.0),
            "hdr-mid" => smooth([0.75, 0.25, 0.5], 1.0, 3.0),
            _ => default_profile(),
        };
        let color = match name {
            "zero-density" | "negative-zero-density" | "legacy-unlit" => A,
            "radial-replaced" | "zero-replace" => WHITE,
            // At n=l=v, roughness1, IOR1.5, radiance pi: ordinary
            // Lambert+normalized GGX is .96*RGB+.01.
            "lit-standard" | "lit-neutral" => [0.25, 0.49, 0.73],
            "hdr-mid" => [2.0, 0.5, 0.25],
            _ => ZERO,
        };
        let mat = if baked {
            baked_material(bake(color, profile, f64::from(d)))
        } else if lit {
            lit_material()
        } else if matches!(name, "radial-replaced" | "zero-replace" | "hdr-mid") {
            emissive(color)
        } else {
            unlit(color)
        };
        push(&mut s, &mut f, mesh(c, r, [d; 2]), mat, Mat4::IDENTITY, 1);
        if !baked {
            requests.push(req(i, profile));
        }
    }
    if name == "occluder" {
        push(
            &mut s,
            &mut f,
            mesh(c, [16, 16, 48, 32], [1.0; 2]),
            unlit([1.0, 0.0, 1.0]),
            Mat4::IDENTITY,
            1,
        );
    }
    f.validate().unwrap();
    (f, requests)
}
fn renderer(mode: &str, samples: u32, tier1: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        force_tier1: tier1,
        sample_count: samples,
        shadow_size: 0,
    }))
    .unwrap();
    assert_eq!(r.sample_count(), samples);
    assert_eq!(
        r.tier(),
        if tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        }
    );
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    assert_eq!(r.format(), FORMAT);
    let a = r.adapter_info();
    if std::env::var_os("TRIA_R96_VIEW_DEPTH_FOG_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R96_ADAPTER mode={mode} samples={samples} info={a:?}");
    let l = r.device().limits();
    if !tier1 {
        assert!(
            l.max_bind_groups >= 4
                && l.max_bindings_per_bind_group >= 11
                && l.max_sampled_textures_per_shader_stage >= 8
                && l.max_samplers_per_shader_stage >= 7
                && l.max_uniform_buffers_per_shader_stage >= 4
                && l.max_storage_buffers_per_shader_stage >= 4
                && l.max_uniform_buffer_binding_size >= 32
                && l.max_buffer_size >= 32
        );
    }
    println!(
        "R96_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={} max_dimension={}",
        l.max_bind_groups,
        l.max_bindings_per_bind_group,
        l.max_sampled_textures_per_shader_stage,
        l.max_samplers_per_shader_stage,
        l.max_uniform_buffers_per_shader_stage,
        l.max_storage_buffers_per_shader_stage,
        l.max_uniform_buffer_binding_size,
        l.max_buffer_size,
        l.max_texture_dimension_2d
    );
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
        label: Some("R96 caller color target"),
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
                label: Some("R96 complete color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R96_VIEW_DEPTH_FOG_EVIDENCE") {
        let dir = PathBuf::from(root).join(mode);
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join(format!("{name}-{role}.rgba"));
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}
fn changes(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    let (a, ar) = a.as_chunks::<4>();
    let (b, br) = b.as_chunks::<4>();
    assert!(ar.is_empty() && br.is_empty());
    a.iter().zip(b).filter(|(a, b)| a != b).count()
}

fn ordinary(r: &mut Renderer, f: &Frame, t: &wgpu::Texture) -> (Vec<u8>, Stats) {
    let s = r.render(f, t).unwrap();
    (read(r, t), s)
}
fn read_after_ordinary(r: &mut Renderer, f: &Frame, t: &wgpu::Texture) -> Vec<u8> {
    ordinary(r, f, t).0
}
fn work(s: Stats) -> (u32, u32, u64, u32) {
    (s.instances, s.color_draws, s.triangles, s.shadow_draws)
}
fn pixel(data: &[u8], size: Size, x: u32, y: u32) -> [u8; 4] {
    let i = ((y * size[0] + x) * 4) as usize;
    data[i..i + 4].try_into().unwrap()
}
fn calibration(r: &mut Renderer, mode: &str) {
    let mut f = neutral(Camera::Ortho, false, Fog::None);
    let mut s = Scene::new();
    let t = color_target(r, DIM);
    let bounds = [0, 12, 24, 36, 48, 64];
    let values = [0.0, 0.25, 0.5, 0.75, 1.0];
    let rects: Vec<_> = (0..5).map(|i| [bounds[i], 0, bounds[i + 1], 64]).collect();
    for (i, &rect) in rects.iter().enumerate() {
        push(
            &mut s,
            &mut f,
            mesh(Camera::Ortho, rect, [2.0; 2]),
            unlit([values[i]; 3]),
            Mat4::IDENTITY,
            1,
        );
    }
    let a = read_after_ordinary(r, &f, &t);
    raw(mode, "calibration", "flat", &a);
    let b = read_after_ordinary(r, &f, &t);
    raw(mode, "calibration", "repeat", &b);
    assert_eq!(a, b);
    let codes = [0, 137, 187, 225, 255];
    for y in 0..64 {
        for x in 0..64 {
            let i = [12, 24, 36, 48].into_iter().filter(|&v| x >= v).count();
            assert_eq!(pixel(&a, DIM, x, y), [codes[i], codes[i], codes[i], 255]);
        }
    }
    println!("R96_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true");
}

fn center(data: &[u8], r: Rect) -> Pixel {
    pixel(data, DIM, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2)
}
fn whole(data: &[u8], rects: &[Rect]) -> Vec<Pixel> {
    assert_eq!(data.len(), (SIZE * SIZE * 4) as usize);
    let colors: Vec<_> = rects.iter().map(|&r| center(data, r)).collect();
    for y in 0..SIZE {
        for x in 0..SIZE {
            let p = rects
                .iter()
                .position(|r| r[0] <= x && x < r[2] && r[1] <= y && y < r[3])
                .map_or(BLACK, |i| colors[i]);
            assert_eq!(pixel(data, DIM, x, y), p);
        }
    }
    colors
}
fn unchanged_outside(a: &[u8], b: &[u8], rects: &[Rect]) {
    assert_eq!(a.len(), b.len());
    for y in 0..64 {
        for x in 0..64 {
            if !rects
                .iter()
                .any(|r| r[0] <= x && x < r[2] && r[1] <= y && y < r[3])
            {
                assert_eq!(pixel(a, DIM, x, y), pixel(b, DIM, x, y));
            }
        }
    }
}
// Defer only deterministic reference-code comparisons: no renderer operation,
// geometry assertion, repeat/mapped equality, work or typed/atomic check is caught.
// Any mismatch is fatal at the final aggregate; meanwhile other independent
// panels/modes can leave complete diagnostic raw instead of the first prefix.
fn reference_eq<T: PartialEq + std::fmt::Debug>(
    failures: &mut Vec<String>,
    mode: &str,
    name: &str,
    field: &str,
    actual: T,
    expected: T,
) -> bool {
    if actual == expected {
        return true;
    }
    let diagnostic = format!(
        "R96_REFERENCE_MISMATCH mode={mode} name={name} field={field} actual={actual:?} expected={expected:?}"
    );
    println!("{diagnostic}");
    failures.push(diagnostic);
    false
}
fn observe_chart(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    gap: usize,
    route: Option<Route>,
    failures: &mut Vec<String>,
) {
    let (f, qs) = chart(name, false);
    let t = color_target(r, DIM);
    let (a, st) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let a2 = read_after_ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &a2);
    assert_eq!(a, a2);
    let b = read_after_ordinary(r, &chart(name, true).0, &t);
    raw(mode, name, "baked", &b);
    assert_eq!(changes(&a, &b), gap, "{mode} {name} old independent gap");
    if name == "perspective-slope" {
        let rects: Vec<_> = (24..40).map(|x| [x, 16, x + 1, 48]).collect();
        assert_eq!(a, BLACK.repeat(4096));
        reference_eq(
            failures,
            mode,
            name,
            "baked-red",
            whole(&b, &rects).iter().map(|p| p[0]).collect::<Vec<_>>(),
            vec![
                76, 81, 86, 91, 97, 103, 110, 117, 125, 134, 143, 153, 164, 176, 188, 201,
            ],
        );
    } else if matches!(name, "radial-replaced" | "zero-replace") {
        unchanged_outside(&a, &b, &OFFSET);
        let old_left = center(&a, OFFSET[0]);
        let old_right = center(&a, OFFSET[1]);
        assert!(old_left[0] < old_right[0] && old_left[0] > 81 && old_right[0] < 255);
        reference_eq(
            failures,
            mode,
            name,
            "baked-cells",
            whole(&b, &OFFSET),
            vec![
                if name == "zero-replace" {
                    [255; 4]
                } else {
                    [81, 81, 81, 255]
                };
                4
            ],
        );
    } else {
        let ba = whole(&b, &CELLS);
        let oa = whole(&a, &CELLS);
        if name == "smooth-quarter" {
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                &ba,
                &vec![[40, 40, 40, 255]; 4],
            );
        }
        if matches!(name, "smooth-five-eighths" | "rotated-camera") {
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                &ba,
                &vec![[174, 174, 174, 255]; 4],
            );
        }
        if name == "smooth-endpoints" {
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                &ba,
                &vec![BLACK, BLACK, [255; 4], [255; 4]],
            );
        }
        if name == "exp2-depths" {
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                &ba,
                &vec![
                    [96, 96, 96, 255],
                    [161, 161, 161, 255],
                    [228, 228, 228, 255],
                    [161, 161, 161, 255],
                ],
            );
        }
        if name == "perspective-depths" {
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                &ba,
                &vec![
                    [40, 40, 40, 255],
                    [174, 174, 174, 255],
                    [40, 40, 40, 255],
                    [174, 174, 174, 255],
                ],
            );
        }
        if name == "lit-standard" {
            reference_eq(
                failures,
                mode,
                name,
                "ordinary-cells",
                &oa,
                &vec![[137, 186, 222, 255]; 4],
            );
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                &ba,
                &vec![[62, 187, 240, 255]; 4],
            );
        }
        if name == "lit-neutral" {
            reference_eq(
                failures,
                mode,
                name,
                "ordinary-cells",
                &oa,
                &vec![[137, 186, 222, 255]; 4],
            );
            assert_eq!(oa, ba);
        }
        if name == "hdr-mid" {
            reference_eq(
                failures,
                mode,
                name,
                "ordinary-cells",
                &oa,
                &vec![[255, 187, 137, 255]; 4],
            );
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                &ba,
                &vec![[255, 162, 162, 255]; 4],
            );
        }
        if name == "legacy-unlit" {
            reference_eq(
                failures,
                mode,
                name,
                "ordinary-cells",
                &oa,
                &vec![[137, 187, 225, 255]; 4],
            );
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                &ba,
                &vec![[218, 234, 245, 255]; 4],
            );
        }
        if matches!(name, "zero-density" | "negative-zero-density") {
            reference_eq(
                failures,
                mode,
                name,
                "ordinary-cells",
                &oa,
                &vec![[137, 187, 225, 255]; 4],
            );
            assert_eq!(oa, ba);
        }
        if name == "occluder" {
            assert_eq!(oa[..2], [MAGENTA; 2]);
            assert_eq!(ba[..2], [MAGENTA; 2]);
            reference_eq(
                failures,
                mode,
                name,
                "baked-visible-cells",
                &ba[2..],
                &[[174, 174, 174, 255]; 2][..],
            );
        }
    }
    if let Some(call) = route {
        let st1 = call(r, &f, &t, &qs).unwrap();
        let x = read(r, &t);
        raw(mode, name, "mapped", &x);
        let st2 = call(r, &f, &t, &qs).unwrap();
        let y = read(r, &t);
        raw(mode, name, "mapped-repeat", &y);
        assert_eq!(x, b, "{mode} {name} whole mapped vs independent baked");
        assert_eq!(y, b);
        assert_eq!(
            (st.instances, st.triangles, st.shadow_draws),
            (st1.instances, st1.triangles, st1.shadow_draws)
        );
        assert_eq!(work(st1), work(st2));
        assert_eq!(st2.texture_uploads, 0);
    }
    println!(
        "R96_CHART mode={mode} name={name} gap={gap} actual_mapped={}",
        route.is_some()
    );
}
const GROUP: Rect = [8, 16, 20, 48];
fn group_profiles() -> [Option<Profile>; 4] {
    [
        Some(smooth(WHITE, 1.5, 3.5)),
        None,
        Some(exp2(ZERO, 0.375)),
        Some(exp2([1.0, 0.0, 0.0], 0.25)),
    ]
}
fn group_frame(baked: bool) -> (Frame, Vec<Request>) {
    let mut f = neutral(Camera::Ortho, false, Fog::None);
    let mut s = Scene::new();
    let mesh = mesh(Camera::Ortho, GROUP, [2.0; 2]);
    let mat = unlit(A);
    let mut qs = Vec::new();
    if !baked {
        push(&mut s, &mut f, mesh.clone(), mat.clone(), Mat4::IDENTITY, 0);
    }
    for (i, p) in group_profiles().into_iter().enumerate() {
        let model = Mat4::from_translation(Vec3::new(i as f32 * 14.0 / 32.0, 0.0, 0.0));
        let m = if baked {
            p.map_or_else(|| mat.clone(), |p| baked_material(bake(A, p, 2.0)))
        } else {
            mat.clone()
        };
        push(&mut s, &mut f, mesh.clone(), m, model, 1);
        if !baked && let Some(p) = p {
            qs.push(req(i + 1, p));
        }
    }
    f.validate().unwrap();
    (f, qs)
}
fn mixed_frame(baked: bool) -> (Frame, Vec<Request>) {
    let mut f = neutral(Camera::Ortho, false, radial());
    let mut s = Scene::new();
    let mut qs = Vec::new();
    let profile = smooth(ZERO, 1.0, 3.0);
    for (i, r) in OFFSET.into_iter().enumerate() {
        let mat = if baked && i < 2 {
            baked_material(bake(WHITE, profile, 2.25))
        } else {
            emissive(WHITE)
        };
        push(
            &mut s,
            &mut f,
            mesh(Camera::Ortho, r, [2.25; 2]),
            mat,
            Mat4::IDENTITY,
            1,
        );
        if !baked && i < 2 {
            qs.push(req(i, profile));
        }
    }
    f.validate().unwrap();
    (f, qs)
}
fn cap_frame(count: usize, mesh_override: Option<Arc<MeshData>>) -> (Frame, Vec<Request>) {
    let mut f = neutral(Camera::Ortho, false, Fog::None);
    let mut s = Scene::new();
    let m = mesh_override.unwrap_or_else(|| mesh(Camera::Ortho, CELLS[0], [1.5; 2]));
    let mat = unlit(ZERO);
    for _ in 0..count {
        push(&mut s, &mut f, m.clone(), mat.clone(), Mat4::IDENTITY, 1);
    }
    f.validate().unwrap();
    (f, (0..count).map(|i| req(i, default_profile())).collect())
}
fn cap_baked() -> Frame {
    let mut f = neutral(Camera::Ortho, false, Fog::None);
    let mut s = Scene::new();
    push(
        &mut s,
        &mut f,
        mesh(Camera::Ortho, CELLS[0], [1.5; 2]),
        baked_material(bake(ZERO, default_profile(), 1.5)),
        Mat4::IDENTITY,
        1,
    );
    f
}
fn observe_group(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    route: Option<Route>,
    failures: &mut Vec<String>,
) {
    let (f, mut qs, bf, gap) = match name {
        "original-ordinals" => {
            let (f, q) = group_frame(false);
            (f, q, group_frame(true).0, 1152)
        }
        "unbound-radial" => {
            let (f, q) = mixed_frame(false);
            (f, q, mixed_frame(true).0, 512)
        }
        "request-cap" => {
            let (f, q) = cap_frame(256, None);
            (f, q, cap_baked(), 256)
        }
        _ => unreachable!(),
    };
    let t = color_target(r, DIM);
    let (a, s) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let a2 = read_after_ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &a2);
    assert_eq!(a, a2);
    let b = read_after_ordinary(r, &bf, &t);
    raw(mode, name, "baked", &b);
    assert_eq!(changes(&a, &b), gap);
    match name {
        "original-ordinals" => {
            let rects: [Rect; 4] =
                std::array::from_fn(|i| [8 + 14 * i as u32, 16, 20 + 14 * i as u32, 48]);
            assert_eq!(whole(&a, &rects), vec![[137, 187, 225, 255]; 4]);
            reference_eq(
                failures,
                mode,
                name,
                "baked-cells",
                whole(&b, &rects),
                vec![
                    [155, 198, 229, 255],
                    [137, 187, 225, 255],
                    [78, 107, 128, 255],
                    [163, 146, 175, 255],
                ],
            );
            assert_eq!(work(s), (4, 1, 8, 0));
        }
        "unbound-radial" => {
            unchanged_outside(&a, &b, &OFFSET[..2]);
            reference_eq(
                failures,
                mode,
                name,
                "baked-left",
                center(&b, OFFSET[0]),
                [81, 81, 81, 255],
            );
            reference_eq(
                failures,
                mode,
                name,
                "baked-right",
                center(&b, OFFSET[1]),
                [81, 81, 81, 255],
            );
            assert!(center(&a, OFFSET[0])[0] < center(&a, OFFSET[1])[0]);
        }
        "request-cap" => {
            assert_eq!(whole(&a, &[CELLS[0]]), vec![BLACK]);
            reference_eq(
                failures,
                mode,
                name,
                "baked-cell",
                whole(&b, &[CELLS[0]]),
                vec![[40, 40, 40, 255]],
            );
            assert_eq!((s.instances, s.triangles), (256, 512));
        }
        _ => unreachable!(),
    }
    if let Some(call) = route {
        let st = call(r, &f, &t, &qs).unwrap();
        let x = read(r, &t);
        raw(mode, name, "mapped", &x);
        let st2 = call(r, &f, &t, &qs).unwrap();
        let y = read(r, &t);
        raw(mode, name, "mapped-repeat", &y);
        qs.reverse();
        let st3 = call(r, &f, &t, &qs).unwrap();
        let z = read(r, &t);
        raw(mode, name, "mapped-reversed", &z);
        assert_eq!(x, b);
        assert_eq!(y, b);
        assert_eq!(z, b);
        assert_eq!(
            (st.instances, st.triangles, st.shadow_draws),
            (s.instances, s.triangles, s.shadow_draws)
        );
        assert_eq!(work(st), work(st2));
        assert_eq!(work(st), work(st3));
        assert_eq!(st2.texture_uploads, 0);
        if name == "original-ordinals" {
            assert_eq!(st.color_draws, 4);
        }
    }
    println!(
        "R96_GROUP mode={mode} name={name} gap={gap} requests={} actual_mapped={} reversed_exact={}",
        qs.len(),
        route.is_some(),
        route.is_some()
    );
}
fn life(r: &mut Renderer, mode: &str, route: Option<Route>, failures: &mut Vec<String>) {
    let (f, qs) = chart("smooth-five-eighths", false);
    let t = color_target(r, DIM);
    let a = read_after_ordinary(r, &f, &t);
    raw(mode, "life", "ordinary", &a);
    let aa = read_after_ordinary(r, &chart("smooth-five-eighths", true).0, &t);
    raw(mode, "life", "a-baked", &aa);
    let mut bqs = qs.clone();
    for q in &mut bqs {
        q.profile = smooth([1.0, 0.0, 0.0], 1.0, 3.0);
    }
    let mut bf = chart("smooth-five-eighths", true).0;
    for d in &mut bf.draws {
        d.material = baked_material(bake(ZERO, bqs[0].profile, 2.25));
    }
    let bb = read_after_ordinary(r, &bf, &t);
    raw(mode, "life", "b-baked", &bb);
    assert_eq!(changes(&a, &aa), 1024);
    assert_eq!(changes(&aa, &bb), 1024);
    if let Some(call) = route {
        for (name, q, b) in [
            ("a-mapped", qs.as_slice(), &aa),
            ("b-mapped", bqs.as_slice(), &bb),
            ("a-returned", qs.as_slice(), &aa),
        ] {
            call(r, &f, &t, q).unwrap();
            let x = read(r, &t);
            raw(mode, "life", name, &x);
            assert_eq!(&x, b);
        }
    }
    let i = read_after_ordinary(r, &f, &t);
    raw(mode, "life", "ordinary-interlude", &i);
    assert_eq!(a, i);
    r.clear_cache();
    let i = read_after_ordinary(r, &f, &t);
    raw(mode, "life", "ordinary-after-clear", &i);
    assert_eq!(a, i);
    if let Some(call) = route {
        call(r, &f, &t, &qs).unwrap();
        let x = read(r, &t);
        raw(mode, "life", "a-after-clear", &x);
        assert_eq!(x, aa);
    }
    let odd = color_target(r, [65, 33]);
    let o = read_after_ordinary(r, &f, &odd);
    raw(mode, "life", "resize-ordinary", &o);
    let b = read_after_ordinary(r, &chart("smooth-five-eighths", true).0, &odd);
    raw(mode, "life", "resize-baked", &b);
    assert_ne!(o, b);
    assert_eq!(pixel(&o, [65, 33], 24, 12), BLACK);
    let resize_reference = reference_eq(
        failures,
        mode,
        "life",
        "resize-center",
        pixel(&b, [65, 33], 24, 12),
        [174, 174, 174, 255],
    );
    if let Some(call) = route {
        call(r, &f, &odd, &qs).unwrap();
        let x = read(r, &odd);
        raw(mode, "life", "resize-mapped", &x);
        assert_eq!(x, b);
    }
    let x = read_after_ordinary(r, &f, &t);
    raw(mode, "life", "resize-return", &x);
    assert_eq!(a, x);
    println!(
        "R96_LIFECYCLE mode={mode} actual_mapped={} aba=true clear=true resize=65x33 exact={resize_reference}",
        route.is_some()
    );
}
fn empty_control(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let f = chart("zero-density", false).0;
    let t = color_target(r, DIM);
    let (a, s) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary", &a);
    let b = read_after_ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary-repeat", &b);
    assert_eq!(a, b);
    assert_ne!(center(&a, CELLS[0]), BLACK);
    if let Some(call) = route {
        let st = call(r, &f, &t, &[]).unwrap();
        let x = read(r, &t);
        raw(mode, "empty", "delegated", &x);
        assert_eq!(x, a);
        assert_eq!(work(st), work(s));
    }
    println!(
        "R96_EMPTY mode={mode} actual_empty={} ordinary_exact=true",
        route.is_some()
    );
}
const DENIALS: [&str; 49] = [
    "ordinal",
    "duplicate",
    "hidden",
    "empty-draw",
    "color-nan",
    "color-high",
    "color-negative",
    "range-negative",
    "range-equal",
    "range-inverted",
    "range-narrow",
    "range-inf",
    "density-negative",
    "density-inf",
    "behind",
    "near-cross",
    "far-cross",
    "unreferenced-depth",
    "negative-model",
    "uncertain-model",
    "world-domain",
    "primary-domain",
    "ordinary-dummy-transform",
    "normal-zero",
    "roughness-low",
    "blend",
    "mask",
    "double-sided",
    "selected",
    "caster",
    "posed",
    "competing-lobe",
    "normal-map",
    "vertex-alpha",
    "view-mode",
    "legacy-ior",
    "ambient",
    "ibl",
    "local-light",
    "radiance-budget",
    "legacy-fog-bound",
    "bloom",
    "jitter",
    "camera-incoherent",
    "request-budget",
    "vertex-budget",
    "index-budget",
    "late-invalid-draw",
    "consumed-backend",
];
const TARGET_DENIALS: [&str; 5] = [
    "target-budget",
    "wrong-format",
    "missing-render-usage",
    "array-target",
    "mip-target",
];
fn edit_vertices(f: &mut Frame, edit: impl FnOnce(&mut Vec<Vertex>)) {
    let m = &f.draws[0].mesh;
    let mut v = m.vertices().to_vec();
    let i = m.indices().to_vec();
    edit(&mut v);
    f.draws[0].mesh = Arc::new(MeshData::from_vertices(v, i).unwrap());
}
fn budget_mesh(vertices: bool) -> Arc<MeshData> {
    let m = mesh(Camera::Ortho, CELLS[0], [1.5; 2]);
    let mut v = m.vertices().to_vec();
    let i = if vertices {
        let first = v[0];
        v.resize(4097, first);
        m.indices().to_vec()
    } else {
        [0, 1, 2].repeat(4097)
    };
    let m = Arc::new(MeshData::from_vertices(v, i).unwrap());
    assert_eq!(
        if vertices {
            m.vertices().len() * 256
        } else {
            m.indices().len() * 256
        },
        if vertices { 1_048_832 } else { 3_146_496 }
    );
    m
}
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R96 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
fn observe_denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    let mut f = chart("smooth-quarter", false).0;
    let mut q = req(0, default_profile());
    let mut size = DIM;
    let mut format = FORMAT;
    let mut renderable = true;
    let mut layers = 1;
    let mut mips = 1;
    let expected = match name {
        "ordinal" => {
            q.draw_index = usize::MAX;
            err("InvalidDraw", Some(usize::MAX))
        }
        "duplicate" => err("DuplicateDraw", Some(0)),
        "hidden" => {
            f.draws[0].layer_mask = 0;
            err("InvalidDraw", Some(0))
        }
        "empty-draw" => {
            let v = f.draws[0].mesh.vertices().to_vec();
            f.draws[0].mesh = Arc::new(MeshData::from_vertices(v, Vec::new()).unwrap());
            err("InvalidDraw", Some(0))
        }
        "color-nan" => {
            q.profile = smooth([f32::NAN, 0.0, 0.0], 1.0, 3.0);
            err("InvalidColor", Some(0))
        }
        "color-high" => {
            q.profile = exp2([1.01, 0.0, 0.0], 0.0);
            err("InvalidColor", Some(0))
        }
        "color-negative" => {
            q.profile = smooth([-0.01, 0.0, 0.0], 1.0, 3.0);
            err("InvalidColor", Some(0))
        }
        "range-negative" => {
            q.profile = smooth(WHITE, -0.25, 3.0);
            err("InvalidRange", Some(0))
        }
        "range-equal" => {
            q.profile = smooth(WHITE, 1.0, 1.0);
            err("InvalidRange", Some(0))
        }
        "range-inverted" => {
            q.profile = smooth(WHITE, 3.0, 1.0);
            err("InvalidRange", Some(0))
        }
        "range-narrow" => {
            q.profile = smooth(WHITE, 1.0, f32::from_bits(1.0_f32.to_bits() + 1));
            err("InvalidRange", Some(0))
        }
        "range-inf" => {
            q.profile = smooth(WHITE, 1.0, f32::INFINITY);
            err("InvalidRange", Some(0))
        }
        "density-negative" => {
            q.profile = exp2(WHITE, -0.25);
            err("InvalidDensity", Some(0))
        }
        "density-inf" => {
            q.profile = exp2(WHITE, f32::INFINITY);
            err("InvalidDensity", Some(0))
        }
        "behind" => {
            edit_vertices(&mut f, |v| v[0].position.z = 1.0);
            depth_error(0)
        }
        "near-cross" => {
            edit_vertices(&mut f, |v| v[0].position.z = -0.25);
            depth_error(0)
        }
        "far-cross" => {
            edit_vertices(&mut f, |v| v[0].position.z = -9.0);
            depth_error(0)
        }
        "unreferenced-depth" => {
            edit_vertices(&mut f, |v| {
                let mut a = v[0];
                a.position.z = 0.0;
                v.push(a);
            });
            depth_error(4)
        }
        "negative-model" => {
            f.draws[0]
                .set_model(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0)))
                .unwrap();
            err("UnsupportedSurface", Some(0))
        }
        "uncertain-model" => {
            let m = Mat4::from_cols([
                1.0,
                1.0,
                0.0,
                0.0,
                1.0,
                1.0 + 1.0 / 1_048_576.0,
                0.0,
                0.0,
                0.0,
                0.0,
                1.0,
                0.0,
                0.0,
                0.0,
                0.0,
                1.0,
            ]);
            f.draws[0].set_model(m).unwrap();
            err("UnsupportedSurface", Some(0))
        }
        "world-domain" => {
            f.draws[0]
                .set_model(Mat4::from_translation(Vec3::new(131072.0, 0.0, 0.0)))
                .unwrap();
            err("UnsupportedSurface", Some(0))
        }
        "primary-domain" => {
            edit_vertices(&mut f, |v| v[0].uv[0] = 131072.0);
            err("UnsupportedSurface", Some(0))
        }
        "ordinary-dummy-transform" => {
            Arc::make_mut(&mut f.draws[0].material).base_color_uv = TextureTransform {
                scale: [f32::MAX, 1.0],
                ..Default::default()
            };
            err("UnsupportedSurface", Some(0))
        }
        "normal-zero" => {
            f.draws[0].material = emissive(A);
            edit_vertices(&mut f, |v| v[0].normal = Vec3::ZERO);
            err("UnsupportedSurface", Some(0))
        }
        "roughness-low" => {
            f.draws[0].material = emissive(A);
            Arc::make_mut(&mut f.draws[0].material).roughness = 0.125;
            err("UnsupportedSurface", Some(0))
        }
        "blend" => {
            Arc::make_mut(&mut f.draws[0].material).blend = true;
            err("UnsupportedSurface", Some(0))
        }
        "mask" => {
            Arc::make_mut(&mut f.draws[0].material).alpha_cutoff = Some(0.5);
            err("UnsupportedSurface", Some(0))
        }
        "double-sided" => {
            Arc::make_mut(&mut f.draws[0].material).double_sided = true;
            err("UnsupportedSurface", Some(0))
        }
        "selected" => {
            f.draws[0].selected = true;
            err("UnsupportedSurface", Some(0))
        }
        "caster" => {
            f.draws[0].shadows.cast = true;
            err("UnsupportedSurface", Some(0))
        }
        "posed" => {
            let n = f.draws[0].mesh.vertices().len();
            f.draws[0].mesh = Arc::new(
                (*f.draws[0].mesh)
                    .clone()
                    .with_morph_targets(vec![MorphTarget {
                        position_deltas: vec![[0.0; 3]; n],
                        ..Default::default()
                    }])
                    .unwrap(),
            );
            f.draws[0].morph_weights = vec![1.0];
            err("UnsupportedSurface", Some(0))
        }
        "competing-lobe" => {
            Arc::make_mut(&mut f.draws[0].material).clearcoat = 0.25;
            err("UnsupportedSurface", Some(0))
        }
        "normal-map" => {
            Arc::make_mut(&mut f.draws[0].material).normal_texture = Some(Arc::new(
                Texture::new(1, 1, vec![128, 128, 255, 255])
                    .unwrap()
                    .with_color_space(tria_render::ColorSpace::Linear),
            ));
            err("UnsupportedSurface", Some(0))
        }
        "vertex-alpha" => {
            let n = f.draws[0].mesh.vertices().len();
            Arc::make_mut(&mut f.draws[0].mesh)
                .set_colors(Some(vec![[1.0, 1.0, 1.0, 0.5]; n]))
                .unwrap();
            err("UnsupportedSurface", Some(0))
        }
        "view-mode" => {
            let m = Arc::make_mut(&mut f.draws[0].material);
            m.unlit = false;
            m.shading_model = ShadingModel::Normal;
            err("UnsupportedSurface", Some(0))
        }
        "legacy-ior" => {
            f.draws[0].material = emissive(A);
            Arc::make_mut(&mut f.draws[0].material).ior = 0.0;
            err("UnsupportedSurface", Some(0))
        }
        "ambient" => {
            f.ambient = [0.25; 3];
            err("UnsupportedProfile", None)
        }
        "ibl" => {
            f.environment = Some(IblData::procedural_studio(1.0));
            err("UnsupportedProfile", None)
        }
        "local-light" => {
            f.lights.points.push(PointLight {
                position: Vec3::ZERO,
                color: WHITE,
                intensity: 1.0,
                range: 8.0,
            });
            err("UnsupportedProfile", None)
        }
        "radiance-budget" => {
            f.lights.directionals.push(DirectionalLight {
                direction: Vec3::Z,
                color: WHITE,
                intensity: 65.0,
            });
            err("UnsupportedProfile", None)
        }
        "legacy-fog-bound" => {
            f.lights.fog = Fog::Exp2 {
                color: WHITE,
                density: 17.0,
            };
            err("UnsupportedProfile", None)
        }
        "bloom" => {
            f.post_process.bloom_enabled = true;
            err("UnsupportedProfile", None)
        }
        "jitter" => {
            f.apply_subpixel_jitter([0.125, 0.0]).unwrap();
            err("UnsupportedProfile", None)
        }
        "camera-incoherent" => {
            f.eye = Vec3::new(1.0, 0.0, 0.0);
            err("UnsupportedProfile", None)
        }
        "request-budget" | "vertex-budget" | "index-budget" => err("ResourceBudget", None),
        "late-invalid-draw" => err("InvalidDraw", Some(usize::MAX)),
        "consumed-backend" => err("Backend", None),
        "target-budget" => {
            size = [2049, 2048];
            err("ResourceBudget", None)
        }
        "wrong-format" => {
            format = wgpu::TextureFormat::Rgba8Unorm;
            err("InvalidTarget", None)
        }
        "missing-render-usage" => {
            renderable = false;
            err("InvalidTarget", None)
        }
        "array-target" => {
            layers = 2;
            err("InvalidTarget", None)
        }
        "mip-target" => {
            mips = 2;
            err("InvalidTarget", None)
        }
        "invalid-frame" => {
            f.clear[0] = f32::NAN;
            err("Frame", None)
        }
        "tier1" => err("UnsupportedTier", None),
        _ => unreachable!(),
    };
    let qs = match name {
        "duplicate" => vec![q, q],
        "request-budget" => vec![q; 257],
        "vertex-budget" | "index-budget" => {
            let (frame, reqs) = cap_frame(256, Some(budget_mesh(name == "vertex-budget")));
            f = frame;
            reqs
        }
        "late-invalid-draw" => vec![q, req(usize::MAX, default_profile())],
        _ => vec![q],
    };
    assert_eq!(
        f.validate().is_err(),
        name == "invalid-frame",
        "{name} portable frame"
    );
    let t = target(r, size, format, renderable, layers, mips);
    let expected_bytes = seed(r, &t);
    let before = read(r, &t);
    raw(mode, name, "deny-before", &before);
    assert_eq!(before, expected_bytes);
    if name == "consumed-backend" {
        real_fault(r);
        println!("R96_BACKEND mode={mode} real_callback=true consumed_once=true");
    }
    let observed = route.map(|call| call(r, &f, &t, &qs).unwrap_err());
    let after = read(r, &t);
    raw(mode, name, "deny-after", &after);
    assert_eq!(after, before);
    if let Some(e) = observed {
        assert_eq!(e, expected, "{mode} {name}");
    }
    let fmt = |v: Option<usize>| v.map_or_else(|| "none".to_string(), |i| i.to_string());
    println!(
        "R96_DENIAL mode={mode} name={name} expected={} ordinal={} vertex={} observed={} bytes={} unchanged=true",
        expected.kind,
        fmt(expected.ordinal),
        fmt(expected.vertex),
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}
fn msaa_denial(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R96 actual MSAA color rejection"),
        size: wgpu::Extent3d {
            width: SIZE,
            height: SIZE,
            depth_or_array_layers: 1,
        },
        mip_level_count: 1,
        sample_count: 4,
        dimension: wgpu::TextureDimension::D2,
        format: FORMAT,
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT,
        view_formats: &[],
    });
    let resolved = color_target(r, DIM);
    let tv = t.create_view(&wgpu::TextureViewDescriptor::default());
    let rv = resolved.create_view(&wgpu::TextureViewDescriptor::default());
    let resolve = |r: &Renderer, load: wgpu::LoadOp<wgpu::Color>| {
        let mut e = r
            .device()
            .create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
        {
            let _pass = e.begin_render_pass(&wgpu::RenderPassDescriptor {
                label: None,
                color_attachments: &[Some(wgpu::RenderPassColorAttachment {
                    view: &tv,
                    resolve_target: Some(&rv),
                    ops: wgpu::Operations {
                        load,
                        store: wgpu::StoreOp::Store,
                    },
                })],
                depth_stencil_attachment: None,
                occlusion_query_set: None,
                timestamp_writes: None,
            });
        }
        r.queue().submit([e.finish()]);
    };
    resolve(
        r,
        wgpu::LoadOp::Clear(wgpu::Color {
            r: 1.0,
            g: 0.0,
            b: 1.0,
            a: 1.0,
        }),
    );
    let before = read(r, &resolved);
    raw(mode, "msaa-target", "deny-before", &before);
    assert_eq!(before, [255, 0, 255, 255].repeat((SIZE * SIZE) as usize));
    let f = chart("smooth-quarter", false).0;
    let q = [req(0, default_profile())];
    let observed = route.map(|call| call(r, &f, &t, &q).unwrap_err());
    resolve(r, wgpu::LoadOp::Load);
    let after = read(r, &resolved);
    raw(mode, "msaa-target", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = observed {
        assert_eq!(e, err("InvalidTarget", None));
    }
    println!(
        "R96_DENIAL mode={mode} name=msaa-target expected=InvalidTarget ordinal=none vertex=none observed={} bytes={} unchanged=true",
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}

fn recovery(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let (f, qs) = chart("smooth-quarter", false);
    let t = color_target(r, DIM);
    // First explicit call after the consumed real diagnostic; no old draw or clear.
    if let Some(call) = route {
        call(r, &f, &t, &qs).unwrap();
        let x = read(r, &t);
        raw(mode, "recovery", "mapped", &x);
        let b = read_after_ordinary(r, &chart("smooth-quarter", true).0, &t);
        raw(mode, "recovery", "baked", &b);
        assert_eq!(x, b);
    } else {
        let b = read_after_ordinary(r, &chart("smooth-quarter", true).0, &t);
        raw(mode, "recovery", "baked", &b);
    }
    let a = read_after_ordinary(r, &f, &t);
    raw(mode, "recovery", "ordinary", &a);
    println!(
        "R96_RECOVERY mode={mode} actual_mapped={} no_clear=true",
        route.is_some()
    );
}
/// Exact one old or desired native route on the same selected software adapter.
pub fn run(route: Option<Route>) {
    let mut reference_failures = Vec::new();
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, samples, false);
        calibration(&mut r, mode);
        for (name, gap) in CHARTS {
            observe_chart(&mut r, mode, name, gap, route, &mut reference_failures);
        }
        for name in ["original-ordinals", "unbound-radial", "request-cap"] {
            observe_group(&mut r, mode, name, route, &mut reference_failures);
        }
        life(&mut r, mode, route, &mut reference_failures);
        empty_control(&mut r, mode, route);
        msaa_denial(&mut r, mode, route);
        // Keep consumed backend last, to prove the immediately following valid call.
        for name in DENIALS.into_iter().filter(|n| *n != "consumed-backend") {
            observe_denial(&mut r, mode, name, route);
        }
        for name in TARGET_DENIALS
            .into_iter()
            .chain(["invalid-frame", "consumed-backend"])
        {
            observe_denial(&mut r, mode, name, route);
        }
        recovery(&mut r, mode, route);
        println!(
            "R96_PROFILE mode={mode} actual_mapped={} charts=16 intended=13 healthy=3 groups=3 denials=56",
            route.is_some()
        );
    }
    let mut r = renderer("tier1", 1, true);
    empty_control(&mut r, "tier1", route);
    observe_denial(&mut r, "tier1", "tier1", route);
    assert!(
        reference_failures.is_empty(),
        "R96 independent reference mismatches:\n{}",
        reference_failures.join("\n")
    );
    println!(
        "R96_TERMINAL actual_mapped={} charts=32 intended=26 healthy=6 groups=6 denials=113",
        route.is_some()
    );
}

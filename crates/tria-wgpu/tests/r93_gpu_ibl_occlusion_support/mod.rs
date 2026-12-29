//! R93 test-first native indirect IBL occlusion. Existing renderer supplies
//! all ordinary captures and independently authored baked controls.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, DirectionalLight, Draw,
    EnvironmentMap, Frame, IblData, Material, NodeShadows, ShadingModel, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{GpuError, Options, RenderTier, Renderer, Stats, wgpu};

type Size = [u32; 2];
type Rect = [u32; 4];
type Rgb = [f32; 3];
type Pixel = [u8; 4];
const DIM: Size = [64, 64];
const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const SENTINEL: Pixel = [17, 83, 149, 211];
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
const RED: [u8; 4] = [0, 64, 128, 255];
const BLACK: Pixel = [0, 0, 0, 255];
const MAGENTA: Pixel = [255, 0, 255, 255];

/// Stable typed denial and affected original ordinal, if any.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Denial {
    /// Stable reason label.
    pub kind: &'static str,
    /// Original authored draw ordinal, never a prepared batch index.
    pub ordinal: Option<usize>,
}
type Route = fn(&mut Renderer, &Frame, &wgpu::Texture, &[usize]) -> Result<Stats, Denial>;
fn err(kind: &'static str, ordinal: Option<usize>) -> Denial {
    Denial { kind, ordinal }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Chart {
    Primary,
    Complement,
    Retained,
    Repeat,
    Mirror,
    Quarter,
    Decoy,
    Solid,
}
#[derive(Clone, Copy, PartialEq, Eq)]
enum Env {
    Diffuse,
    SpecA,
    SpecB,
    Mixed,
    Black,
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    chart: Chart,
    red: [u8; 4],
    strength: f32,
    rho: Rgb,
    normal: [f32; 3],
    roughness: f32,
    metal: f32,
    specular: f32,
    physical: bool,
    env: Env,
    direct: bool,
    emission: Rgb,
    gap: usize,
}
const BASE: Case = Case {
    name: "diffuse-primary",
    chart: Chart::Primary,
    red: RED,
    strength: 1.0,
    rho: [0.5; 3],
    normal: [0.0, 0.0, 1.0],
    roughness: 0.0625,
    metal: 0.0,
    specular: 0.0,
    physical: false,
    env: Env::Diffuse,
    direct: false,
    emission: [0.0; 3],
    gap: 512,
};
const SPEC: Case = Case {
    name: "specular-normal",
    metal: 1.0,
    specular: 1.0,
    env: Env::SpecA,
    physical: true,
    ..BASE
};
const GRAZE: [f32; 3] = [0.99215674, 0.0, 0.125];
const CASES: [Case; 21] = [
    BASE,
    Case {
        name: "diffuse-physical",
        physical: true,
        ..BASE
    },
    Case {
        name: "fractional-strength",
        strength: 0.5,
        gap: 768,
        ..BASE
    },
    Case {
        name: "complement",
        chart: Chart::Complement,
        red: [64, 0, 255, 128],
        ..BASE
    },
    Case {
        name: "retained-source-uv0",
        chart: Chart::Retained,
        red: [128, 255, 0, 64],
        ..BASE
    },
    Case {
        name: "repeat",
        chart: Chart::Repeat,
        red: [64, 0, 255, 128],
        ..BASE
    },
    Case {
        name: "mirror",
        chart: Chart::Mirror,
        red: [64, 0, 255, 128],
        ..BASE
    },
    Case {
        name: "quarter",
        chart: Chart::Quarter,
        red: [64, 255, 0, 128],
        ..BASE
    },
    Case {
        name: "decoy-rgba",
        chart: Chart::Decoy,
        ..BASE
    },
    SPEC,
    Case {
        name: "specular-grazing",
        normal: GRAZE,
        ..SPEC
    },
    Case {
        name: "specular-grazing-rough",
        normal: GRAZE,
        roughness: 0.75,
        ..SPEC
    },
    Case {
        name: "diffuse-colored",
        chart: Chart::Solid,
        red: [64; 4],
        rho: [0.75, 0.5, 0.25],
        gap: 1024,
        ..BASE
    },
    Case {
        name: "mixed-lobes",
        chart: Chart::Solid,
        red: [64; 4],
        metal: 0.5,
        specular: 1.0,
        physical: true,
        env: Env::Mixed,
        gap: 1024,
        ..BASE
    },
    Case {
        name: "low-diffuse-no-bounce",
        rho: [0.0625; 3],
        gap: 0,
        ..BASE
    },
    Case {
        name: "strength-zero",
        strength: 0.0,
        gap: 0,
        ..BASE
    },
    Case {
        name: "white-visibility",
        chart: Chart::Solid,
        red: [255; 4],
        gap: 0,
        ..SPEC
    },
    Case {
        name: "black-visibility",
        chart: Chart::Solid,
        red: [0; 4],
        gap: 0,
        ..SPEC
    },
    Case {
        name: "direct-only",
        direct: true,
        env: Env::Black,
        gap: 0,
        ..BASE
    },
    Case {
        name: "emissive-only",
        emission: [0.25, 0.125, 0.0625],
        env: Env::Black,
        gap: 0,
        ..BASE
    },
    Case {
        name: "diffuse-direct-emission",
        direct: true,
        emission: [0.03125, 0.0625, 0.125],
        ..BASE
    },
];

fn tex(w: u32, h: u32, bytes: Vec<u8>) -> Texture {
    Texture::new(w, h, bytes)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest)
        .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
}
fn solid(red: u8) -> Arc<Texture> {
    Arc::new(tex(1, 1, vec![red, 13, 241, 37]))
}
fn source(c: Case) -> Arc<Texture> {
    if c.chart == Chart::Solid {
        return solid(c.red[0]);
    }
    let rgba = RED
        .into_iter()
        .enumerate()
        .flat_map(|(i, r)| {
            let vals = [[17, 211, 0], [127, 3, 31], [0, 255, 199], [211, 31, 255]][i];
            let [g, b, a] = if c.chart == Chart::Decoy {
                vals.map(|x| 255 - x)
            } else {
                vals
            };
            [r, g, b, a]
        })
        .collect();
    Arc::new(
        tex(2, 2, rgba)
            .with_address_modes(
                if c.chart == Chart::Repeat {
                    AddressMode::Repeat
                } else if c.chart == Chart::Mirror {
                    AddressMode::MirrorRepeat
                } else {
                    AddressMode::ClampToEdge
                },
                AddressMode::ClampToEdge,
            )
            .with_secondary_uv(matches!(c.chart, Chart::Complement | Chart::Retained)),
    )
}
fn transform(c: Case) -> TextureTransform {
    match c.chart {
        Chart::Repeat => TextureTransform {
            offset: [0.5, 0.0],
            ..Default::default()
        },
        Chart::Mirror => TextureTransform {
            offset: [1.0, 0.0],
            ..Default::default()
        },
        Chart::Quarter => TextureTransform {
            rotation: std::f32::consts::FRAC_PI_2,
            offset: [1.0, 0.0],
            ..Default::default()
        },
        _ => TextureTransform::default(),
    }
}
// Exact authored uniform radiance and independently authored SH; no product
// IBL evaluator or scalar from a real output is used as the desired oracle.
fn hdr(rgb: Rgb, sh: Rgb) -> IblData {
    let mut e = IblData::from_equirectangular_hdr(16, 8, rgb.repeat(128), 1.0).unwrap();
    e.sh9.sh_coefficients = [[0.0; 3]; 9];
    e.sh9.sh_coefficients[0] = sh;
    e.sh9.intensity = 0.5;
    e
}
struct Sources {
    diffuse: IblData,
    spec_a: IblData,
    spec_b: IblData,
}
impl Sources {
    fn new() -> Self {
        Self {
            diffuse: hdr([0.0; 3], [2.0; 3]),
            spec_a: hdr([0.625; 3], [0.0; 3]),
            spec_b: hdr([0.875; 3], [0.0; 3]),
        }
    }
    fn get(&self, e: Env) -> IblData {
        let mut src = match e {
            Env::Diffuse | Env::Black => self.diffuse.clone(),
            Env::SpecA | Env::Mixed => self.spec_a.clone(),
            Env::SpecB => self.spec_b.clone(),
        };
        if e == Env::Black {
            src.sh9.sh_coefficients = [[0.0; 3]; 9];
        }
        if e == Env::Mixed {
            src.sh9.sh_coefficients[0] = [2.0; 3];
        }
        src
    }
}
fn neutral(c: Case, sources: &Sources) -> Frame {
    let mut f = Frame::new_with_camera(
        Mat4::IDENTITY,
        Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap(),
        Vec3::ZERO,
    );
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.0; 3];
    f.sun.color = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.environment = Some(sources.get(c.env));
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.0;
    f.lights.directionals.clear();
    if c.direct {
        f.lights.directionals.push(DirectionalLight {
            direction: Vec3::Z,
            color: [0.375; 3],
            intensity: 1.0,
        });
    }
    f
}
fn mesh(c: Case, rects: &[Rect], z: f32) -> Arc<MeshData> {
    let mut all = Vec::new();
    let mut indices = Vec::new();
    for &[l, t, r, b] in rects {
        let i = u32::try_from(all.len()).unwrap();
        all.extend([[l, b], [r, b], [r, t], [l, t]].map(|[x, y]| Vertex {
            position: Vec3::new(x as f32 / 32.0 - 1.0, 1.0 - y as f32 / 32.0, z),
            normal: Vec3::new(c.normal[0], c.normal[1], c.normal[2]),
            uv: [(x as f32 - 16.0) / 32.0, (y as f32 - 16.0) / 32.0],
        }));
        indices.extend([0, 1, 2, 0, 2, 3].map(|v| v + i));
    }
    let primary: Vec<_> = all.iter().map(|v| v.uv).collect();
    let mut m = MeshData::from_vertices(all, indices).unwrap();
    if c.chart == Chart::Complement {
        m.set_uv1(Some(primary.iter().map(|&[u, v]| [1.0 - u, v]).collect()))
            .unwrap();
    } else if c.chart == Chart::Retained {
        m.set_uv1(Some(primary.clone())).unwrap();
        m.set_source_uv0(Some(primary.iter().map(|&[u, v]| [u, 1.0 - v]).collect()))
            .unwrap();
    }
    Arc::new(m)
}
fn push(
    scene: &mut Scene,
    f: &mut Frame,
    m: Arc<MeshData>,
    mat: Arc<Material>,
    model: Mat4,
    layer: u32,
) {
    let n = scene
        .add_root(Node::new("R93 authored IBL occlusion chart"))
        .unwrap();
    f.draws.push(
        Draw::new(n, m, mat, model)
            .unwrap()
            .with_shadows(NO_SHADOWS)
            .with_layer_mask(layer),
    );
}

fn mat(c: Case, texture: Arc<Texture>) -> Material {
    Material {
        base_color: [c.rho[0], c.rho[1], c.rho[2], 1.0],
        shading_model: if c.physical {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        metallic: c.metal,
        roughness: c.roughness,
        specular: c.specular,
        ior: 1.5,
        emissive: c.emission,
        occlusion_texture: Some(texture),
        occlusion_strength: c.strength,
        occlusion_uv: transform(c),
        ..Default::default()
    }
}
fn unlit(rgb: Rgb) -> Arc<Material> {
    Arc::new(Material {
        base_color: [rgb[0], rgb[1], rgb[2], 1.0],
        unlit: true,
        ..Default::default()
    })
}
fn frame(c: Case, sources: &Sources, texture: Arc<Texture>) -> Frame {
    let mut f = neutral(c, sources);
    let mut scene = Scene::new();
    push(
        &mut scene,
        &mut f,
        mesh(c, &CELLS, -2.0),
        Arc::new(mat(c, texture)),
        Mat4::IDENTITY,
        u32::MAX,
    );
    f.validate().unwrap();
    f
}
// Independent published multi-bounce polynomial and r188 angular spec visibility.
// f64 arithmetic, explicit endpoints, rounded only when authoring material/HDR reference.
fn multi(a: f64, c: f64) -> f64 {
    if a == 0.0 || a == 1.0 {
        return a;
    }
    let p = 2.0404 * c - 0.3324;
    let q = 0.6417 - 4.7951 * c;
    let r = 2.7552 * c + 0.6903;
    (((a * p + q) * a + r) * a).clamp(a, 1.0)
}
fn spec_visibility(nv: f64, a: f64, roughness: f64) -> f64 {
    if a == 0.0 || a == 1.0 {
        return a;
    }
    ((nv + a).powf((-16.0 * roughness - 1.0).exp2()) - 1.0 + a).clamp(0.0, 1.0)
}
fn factors(c: Case, red: u8) -> ([f64; 3], [f64; 3]) {
    let a = 1.0 - f64::from(c.strength) * (1.0 - f64::from(red) / 255.0);
    let v = c.normal.map(f64::from);
    let nv = (v[2] / v.into_iter().map(|x| x * x).sum::<f64>().sqrt()).clamp(0.0, 1.0);
    let m = f64::from(c.metal);
    let s = spec_visibility(nv, a, f64::from(c.roughness));
    let d = c.rho.map(|rho| multi(a, f64::from(rho) * (1.0 - m)));
    let s = c.rho.map(|rho| {
        multi(
            s,
            0.04 * f64::from(c.specular) * (1.0 - m) + f64::from(rho) * m,
        )
    });
    (d, s)
}
fn multiplier(c: Case, red: u8) -> f64 {
    let (d, s) = factors(c, red);
    if matches!(c.env, Env::SpecA | Env::SpecB) {
        s[0]
    } else {
        d[0]
    }
}
fn baked_material(c: Case, red: u8, desired: bool) -> Material {
    let mut m = mat(c, solid(if desired { 0 } else { red }));
    m.occlusion_uv = TextureTransform::default();
    if desired {
        m.occlusion_strength = (1.0 - multiplier(c, red)) as f32;
    }
    m
}
fn baked(c: Case, sources: &Sources, desired: bool) -> Frame {
    let mut f = neutral(c, sources);
    let mut scene = Scene::new();
    // Colored diffuse and mixed-lobe charts use constant visibility. Preweight
    // independent SH and cube radiance, then use literal ordinary unoccluded
    // sampling. This tests different diffuse/spec multipliers in the same pixel.
    let split = desired && matches!(c.name, "diffuse-colored" | "mixed-lobes");
    if split {
        let (d, s) = factors(c, c.red[0]);
        if c.env == Env::Mixed {
            f.environment = Some(hdr(
                s.map(|v| (0.625 * v) as f32),
                d.map(|v| (2.0 * v) as f32),
            ));
        } else {
            f.environment.as_mut().unwrap().sh9.sh_coefficients[0] = d.map(|v| (2.0 * v) as f32);
        }
    }
    for (i, &rect) in CELLS.iter().enumerate() {
        let mut m = if split {
            mat(c, solid(255))
        } else {
            baked_material(c, c.red[i], desired)
        };
        m.occlusion_uv = TextureTransform::default();
        push(
            &mut scene,
            &mut f,
            mesh(c, &[rect], -2.0),
            Arc::new(m),
            Mat4::IDENTITY,
            u32::MAX,
        );
    }
    f.validate().unwrap();
    f
}
fn wrong_common(c: Case, sources: &Sources, factor: f64) -> Frame {
    let mut f = frame(c, sources, solid(0));
    Arc::make_mut(&mut f.draws[0].material).occlusion_strength = (1.0 - factor) as f32;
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
    if std::env::var_os("TRIA_R93_IBL_OCCLUSION_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R93_ADAPTER mode={mode} samples={samples} info={a:?}");
    let l = r.device().limits();
    if !tier1 {
        assert!(
            l.max_bind_groups >= 4
                && l.max_bindings_per_bind_group >= 10
                && l.max_sampled_textures_per_shader_stage >= 8
                && l.max_samplers_per_shader_stage >= 7
                && l.max_uniform_buffers_per_shader_stage >= 3
                && l.max_storage_buffers_per_shader_stage >= 4
                && l.max_uniform_buffer_binding_size >= 32
                && l.max_buffer_size >= 32
        );
    }
    println!(
        "R93_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={}",
        l.max_bind_groups,
        l.max_bindings_per_bind_group,
        l.max_sampled_textures_per_shader_stage,
        l.max_samplers_per_shader_stage,
        l.max_uniform_buffers_per_shader_stage,
        l.max_storage_buffers_per_shader_stage,
        l.max_uniform_buffer_binding_size,
        l.max_buffer_size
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
        label: Some("R93 caller color target"),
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
                label: Some("R93 complete color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R93_IBL_OCCLUSION_EVIDENCE") {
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
fn work(s: Stats) -> (u32, u32, u64, u32) {
    (s.instances, s.color_draws, s.triangles, s.shadow_draws)
}
fn pixel(data: &[u8], size: Size, x: u32, y: u32) -> Pixel {
    let i = ((y * size[0] + x) * 4) as usize;
    data[i..i + 4].try_into().unwrap()
}
fn changes(a: &[u8], b: &[u8]) -> usize {
    let (x, xr) = a.as_chunks::<4>();
    let (y, yr) = b.as_chunks::<4>();
    assert!(xr.is_empty() && yr.is_empty() && x.len() == y.len());
    x.iter().zip(y).filter(|(a, b)| a != b).count()
}
fn uniform_mask(a: &[u8], rects: &[Rect]) {
    assert_eq!(a.len(), (DIM[0] * DIM[1] * 4) as usize);
    let expected: Vec<_> = rects
        .iter()
        .map(|r| pixel(a, DIM, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2))
        .collect();
    for y in 0..64 {
        for x in 0..64 {
            let color = rects
                .iter()
                .position(|r| r[0] <= x && x < r[2] && r[1] <= y && y < r[3])
                .map_or([0, 0, 0, 255], |i| expected[i]);
            assert_eq!(pixel(a, DIM, x, y), color);
        }
    }
}

fn calibration(r: &mut Renderer, mode: &str, sources: &Sources) {
    let mut f = neutral(BASE, sources);
    let mut s = Scene::new();
    let t = color_target(r, DIM);
    let bounds = [0, 12, 24, 36, 48, 64];
    let values = [0.0, 0.25, 0.5, 0.75, 1.0];
    let rects: Vec<_> = (0..5).map(|i| [bounds[i], 0, bounds[i + 1], 64]).collect();
    for (i, &rect) in rects.iter().enumerate() {
        push(
            &mut s,
            &mut f,
            mesh(BASE, &[rect], -2.0),
            unlit([values[i]; 3]),
            Mat4::IDENTITY,
            u32::MAX,
        );
    }
    let (a, _) = ordinary(r, &f, &t);
    raw(mode, "calibration", "flat", &a);
    let (b, _) = ordinary(r, &f, &t);
    raw(mode, "calibration", "repeat", &b);
    assert_eq!(a, b);
    let codes = [0, 137, 187, 225, 255];
    for y in 0..64 {
        for x in 0..64 {
            let i = [12, 24, 36, 48].into_iter().filter(|&v| x >= v).count();
            assert_eq!(pixel(&a, DIM, x, y), [codes[i], codes[i], codes[i], 255]);
        }
    }
    println!("R93_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true");
}

fn observe_chart(r: &mut Renderer, mode: &str, c: Case, sources: &Sources, route: Option<Route>) {
    let f = frame(c, sources, source(c));
    let t = color_target(r, DIM);
    let (a, stats) = ordinary(r, &f, &t);
    raw(mode, c.name, "ordinary", &a);
    let (ar, st) = ordinary(r, &f, &t);
    raw(mode, c.name, "ordinary-repeat", &ar);
    let (ob, _) = ordinary(r, &baked(c, sources, false), &t);
    raw(mode, c.name, "legacy-baked", &ob);
    let (b, _) = ordinary(r, &baked(c, sources, true), &t);
    raw(mode, c.name, "desired-baked", &b);
    assert_eq!(a, ar);
    assert_eq!(a, ob, "{} exact old authored reference", c.name);
    assert_eq!(work(stats), (1, 1, 8, 0));
    assert_eq!(work(stats), work(st));
    uniform_mask(&a, &CELLS);
    uniform_mask(&b, &CELLS);
    assert_eq!(
        changes(&a, &b),
        c.gap,
        "{} genuine old indirect gap",
        c.name
    );
    if c.name == "mixed-lobes" {
        let (diff, spec) = factors(c, c.red[0]);
        for (role, k) in [
            ("wrong-common-diffuse", diff[0]),
            ("wrong-common-specular", spec[0]),
        ] {
            let (wrong, _) = ordinary(r, &wrong_common(c, sources, k), &t);
            raw(mode, c.name, role, &wrong);
            assert_eq!(changes(&wrong, &b), 1024);
        }
    }
    if c.name == "specular-normal"
        || c.name == "specular-grazing"
        || c.name == "specular-grazing-rough"
    {
        assert_ne!(pixel(&a, DIM, 40, 40), BLACK);
    }
    if c.name == "direct-only" || c.name == "emissive-only" {
        assert_ne!(pixel(&a, DIM, 24, 24), BLACK);
    }
    if let Some(call) = route {
        let sg = call(r, &f, &t, &[0]).unwrap();
        let got = read(r, &t);
        raw(mode, c.name, "mapped", &got);
        let sr = call(r, &f, &t, &[0]).unwrap();
        let repeat = read(r, &t);
        raw(mode, c.name, "mapped-repeat", &repeat);
        assert_eq!(got, b, "{} independent desired", c.name);
        assert_eq!(repeat, b);
        assert_eq!(work(sg), work(stats));
        assert_eq!(work(sr), work(stats));
        assert_eq!(sr.texture_uploads, 0);
    }
    println!(
        "R93_CHART mode={mode} name={} gap={} desired={} red={:?} exact=true",
        c.name,
        c.gap,
        route.is_some(),
        c.red
    );
}
const GROUP_RECT: Rect = [8, 16, 20, 48];
const OCCLUDER: Rect = [10, 24, 18, 40];
fn group_frame(c: Case, sources: &Sources, src: &Arc<Texture>, desired: bool) -> Frame {
    let mut f = neutral(c, sources);
    let mut scene = Scene::new();
    let m = mesh(c, &[GROUP_RECT], -2.0);
    let ma = Arc::new(mat(c, src.clone()));
    push(&mut scene, &mut f, m.clone(), ma.clone(), Mat4::IDENTITY, 0);
    for i in 0..4 {
        let model = Mat4::from_translation(Vec3::new(i as f32 * 14.0 / 32.0, 0.0, 0.0));
        let mat = if desired && matches!(i, 0 | 2) {
            Arc::new(baked_material(c, 64, true))
        } else {
            ma.clone()
        };
        push(&mut scene, &mut f, m.clone(), mat, model, u32::MAX);
    }
    push(
        &mut scene,
        &mut f,
        mesh(c, &[OCCLUDER], -1.5),
        unlit([1.0, 0.0, 1.0]),
        Mat4::IDENTITY,
        u32::MAX,
    );
    f.validate().unwrap();
    f
}
fn group_mask(a: &[u8], b: &[u8]) {
    for y in 0..64 {
        for x in 0..64 {
            let occ = (10..18).contains(&x) && (24..40).contains(&y);
            let group =
                (16..48).contains(&y) && (0..4).any(|i| (8 + 14 * i..20 + 14 * i).contains(&x));
            let selected =
                (16..48).contains(&y) && ((8..20).contains(&x) || (36..48).contains(&x)) && !occ;
            let p = pixel(a, DIM, x, y);
            let q = pixel(b, DIM, x, y);
            assert_eq!(p != q, selected);
            if occ {
                assert_eq!(p, MAGENTA);
                assert_eq!(q, MAGENTA);
            } else if !group {
                assert_eq!(p, BLACK);
                assert_eq!(q, BLACK);
            }
        }
    }
}
fn observe_group(r: &mut Renderer, mode: &str, sources: &Sources, cap: bool, route: Option<Route>) {
    let c = Case {
        chart: Chart::Solid,
        red: [64; 4],
        ..BASE
    };
    let src = if cap {
        Arc::new(tex(2048, 2048, [64, 13, 241, 37].repeat(2048 * 2048)))
    } else {
        solid(64)
    };
    let name = if cap { "shared-cap" } else { "group" };
    let f = group_frame(c, sources, &src, false);
    let t = color_target(r, DIM);
    let (a, st) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let (ar, _) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &ar);
    let (b, _) = ordinary(r, &group_frame(c, sources, &src, true), &t);
    raw(mode, name, "desired-baked", &b);
    assert_eq!(a, ar);
    assert_eq!(changes(&a, &b), 640);
    group_mask(&a, &b);
    assert_eq!((st.instances, st.triangles, st.shadow_draws), (5, 10, 0));
    if let Some(call) = route {
        let g = call(r, &f, &t, &[3, 1]).unwrap();
        let got = read(r, &t);
        raw(mode, name, "mapped", &got);
        let q = call(r, &f, &t, &[1, 3]).unwrap();
        let repeat = read(r, &t);
        raw(mode, name, "mapped-repeat", &repeat);
        assert_eq!(got, b);
        assert_eq!(repeat, b);
        assert_eq!((g.instances, g.triangles, g.shadow_draws), (5, 10, 0));
        assert_eq!((q.instances, q.triangles, q.shadow_draws), (5, 10, 0));
        assert_eq!(q.texture_uploads, 0);
    }
    println!(
        "R93_GROUP mode={mode} name={name} desired={} selected=1,3 gap=640 logical_unique={} exact=true",
        route.is_some(),
        if cap { 16 * 1024 * 1024 } else { 4 }
    );
}
fn lifecycle(r: &mut Renderer, mode: &str, sources: &Sources, route: Option<Route>) {
    let c = Case {
        chart: Chart::Solid,
        red: [64; 4],
        ..SPEC
    };
    let cb = Case {
        env: Env::SpecB,
        ..c
    };
    let src = solid(64);
    let a = frame(c, sources, src.clone());
    let b = frame(cb, sources, src);
    let t = color_target(r, DIM);
    let (old_a, _) = ordinary(r, &a, &t);
    raw(mode, "life", "a-ordinary", &old_a);
    let (new_a, _) = ordinary(r, &baked(c, sources, true), &t);
    raw(mode, "life", "a-baked", &new_a);
    let (old_b, _) = ordinary(r, &b, &t);
    raw(mode, "life", "b-ordinary", &old_b);
    let (new_b, _) = ordinary(r, &baked(cb, sources, true), &t);
    raw(mode, "life", "b-baked", &new_b);
    assert_ne!(old_a, old_b);
    assert_ne!(new_a, new_b);
    assert_eq!(changes(&old_a, &new_a), 1024);
    assert_eq!(changes(&old_b, &new_b), 1024);
    let (back, _) = ordinary(r, &a, &t);
    raw(mode, "life", "a-restored-ordinary", &back);
    assert_eq!(back, old_a);
    if let Some(call) = route {
        for (nm, f, expect) in [
            ("a-mapped", &a, &new_a),
            ("b-mapped", &b, &new_b),
            ("a-returned", &a, &new_a),
        ] {
            call(r, f, &t, &[0]).unwrap();
            let got = read(r, &t);
            raw(mode, "life", nm, &got);
            assert_eq!(&got, expect);
        }
        // Ordinary different-source interlude must not poison strict source trust.
        let (ordinary_b, _) = ordinary(r, &b, &t);
        raw(mode, "life", "b-interlude", &ordinary_b);
        assert_eq!(ordinary_b, old_b);
        call(r, &a, &t, &[0]).unwrap();
        let got = read(r, &t);
        raw(mode, "life", "a-after-interlude", &got);
        assert_eq!(got, new_a);
    }
    r.clear_cache();
    let (clear, _) = ordinary(r, &a, &t);
    raw(mode, "life", "a-after-clear-ordinary", &clear);
    assert_eq!(clear, old_a);
    if let Some(call) = route {
        call(r, &a, &t, &[0]).unwrap();
        let got = read(r, &t);
        raw(mode, "life", "a-after-clear-mapped", &got);
        assert_eq!(got, new_a);
    }
    let rt = color_target(r, [65, 33]);
    let (ro, _) = ordinary(r, &a, &rt);
    raw(mode, "life", "resize-ordinary", &ro);
    let (rb, _) = ordinary(r, &baked(c, sources, true), &rt);
    raw(mode, "life", "resize-baked", &rb);
    assert_ne!(ro, rb);
    if let Some(call) = route {
        call(r, &a, &rt, &[0]).unwrap();
        let got = read(r, &rt);
        raw(mode, "life", "resize-mapped", &got);
        assert_eq!(got, rb);
    }
    println!(
        "R93_LIFECYCLE mode={mode} desired={} sources=aba clear=true resize=65x33 exact=true",
        route.is_some()
    );
}

fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R93 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}

const DENIALS: [&str; 33] = [
    "no-map",
    "source-srgb",
    "source-linear",
    "source-mips",
    "source-compressed",
    "zero-invalid-source",
    "missing-complement",
    "invalid-transform",
    "transform-bound",
    "primary-domain",
    "dummy-transform-bound",
    "hidden",
    "ordinal",
    "duplicate",
    "request-budget",
    "unique-budget",
    "unlit",
    "other-lobe",
    "hidden-unsupported",
    "ambient",
    "jitter",
    "perspective",
    "missing-hdr",
    "procedural-hdr",
    "hdr-intensity",
    "hdr-budget",
    "wrong-format",
    "missing-render-usage",
    "array-target",
    "mip-target",
    "target-budget",
    "invalid-frame",
    "consumed-backend",
];
fn denial(r: &mut Renderer, mode: &str, name: &str, sources: &Sources, route: Option<Route>) {
    let good = source(BASE);
    let mut f = frame(BASE, sources, good.clone());
    let mut size = DIM;
    let mut format = FORMAT;
    let mut renderable = true;
    let mut layers = 1;
    let mut mips = 1;
    let expected = match name {
        "no-map" => {
            Arc::make_mut(&mut f.draws[0].material).occlusion_texture = None;
            err("UnsupportedSource", Some(0))
        }
        "source-srgb" => {
            Arc::make_mut(&mut f.draws[0].material).occlusion_texture =
                Some(Arc::new((*good).clone().with_color_space(ColorSpace::Srgb)));
            err("UnsupportedSource", Some(0))
        }
        "zero-invalid-source" => {
            let m = Arc::make_mut(&mut f.draws[0].material);
            m.occlusion_strength = 0.0;
            m.occlusion_texture =
                Some(Arc::new((*good).clone().with_color_space(ColorSpace::Srgb)));
            err("UnsupportedSource", Some(0))
        }
        "source-linear" => {
            Arc::make_mut(&mut f.draws[0].material).occlusion_texture =
                Some(Arc::new((*good).clone().with_filter(TextureFilter::Linear)));
            err("UnsupportedSource", Some(0))
        }
        "source-mips" => {
            Arc::make_mut(&mut f.draws[0].material).occlusion_texture =
                Some(Arc::new((*good).clone().with_mipmaps()));
            err("UnsupportedSource", Some(0))
        }
        "source-compressed" => {
            let t = Texture::from_compressed(
                4,
                4,
                CompressedFormat::Bc7RgbaUnorm,
                vec![CompressedMip {
                    width: 4,
                    height: 4,
                    data: vec![0; 16],
                }],
            )
            .unwrap()
            .with_filter(TextureFilter::Nearest);
            Arc::make_mut(&mut f.draws[0].material).occlusion_texture = Some(Arc::new(t));
            err("UnsupportedSource", Some(0))
        }
        // The portable frame already forbids absent complementary UVs/nonfinite transform.
        "missing-complement" => {
            Arc::make_mut(&mut f.draws[0].material).occlusion_texture =
                Some(Arc::new((*good).clone().with_secondary_uv(true)));
            err("Frame", None)
        }
        "invalid-transform" => {
            Arc::make_mut(&mut f.draws[0].material)
                .occlusion_uv
                .rotation = f32::NAN;
            err("Frame", None)
        }
        "transform-bound" => {
            Arc::make_mut(&mut f.draws[0].material).occlusion_uv.scale[0] = f32::MAX;
            err("InvalidTransform", Some(0))
        }
        "primary-domain" => {
            let m = &f.draws[0].mesh;
            let mut v = m.vertices().to_vec();
            for x in &mut v {
                x.uv = [f32::MAX, 0.25];
            }
            f.draws[0].mesh = Arc::new(MeshData::from_vertices(v, m.indices().to_vec()).unwrap());
            err("InvalidTransform", Some(0))
        }
        "dummy-transform-bound" => {
            Arc::make_mut(&mut f.draws[0].material).base_color_uv.scale[0] = f32::MAX;
            err("InvalidTransform", Some(0))
        }
        "hidden" => {
            f.draws[0].layer_mask = 0;
            err("InvalidDraw", Some(0))
        }
        "ordinal" => err("InvalidDraw", Some(usize::MAX)),
        "duplicate" => err("DuplicateDraw", Some(0)),
        "request-budget" | "unique-budget" => err("ResourceBudget", None),
        "unlit" => {
            Arc::make_mut(&mut f.draws[0].material).unlit = true;
            err("UnsupportedSurface", Some(0))
        }
        "other-lobe" => {
            Arc::make_mut(&mut f.draws[0].material).clearcoat = 0.25;
            err("UnsupportedSurface", Some(0))
        }
        "hidden-unsupported" => {
            let mut d = f.draws[0].clone();
            d.layer_mask = 0;
            Arc::make_mut(&mut d.material).clearcoat = 0.25;
            f.draws.push(d);
            err("UnsupportedSurface", Some(1))
        }
        "ambient" => {
            f.ambient = [0.25; 3];
            err("UnsupportedProfile", None)
        }
        "jitter" => {
            f.apply_subpixel_jitter([0.125, 0.0]).unwrap();
            err("UnsupportedProfile", None)
        }
        "perspective" => {
            let p = Mat4::perspective_rh_zo(1.0, 1.0, 1.0, 5.0).unwrap();
            f.projection = p;
            f.unjittered_projection = p;
            f.view_projection = p;
            f.prev_view_projection = p;
            err("UnsupportedProfile", None)
        }
        "missing-hdr" => {
            f.environment = None;
            err("InvalidSource", None)
        }
        "procedural-hdr" => {
            f.environment = Some(IblData::procedural_studio(1.0));
            err("InvalidSource", None)
        }
        "hdr-intensity" => {
            f.environment.as_mut().unwrap().intensity = 5.0;
            err("SourceRange", None)
        }
        "hdr-budget" => {
            f.environment.as_mut().unwrap().map = EnvironmentMap::EquirectangularHdr {
                width: 1025,
                height: 1024,
                data: vec![0.0; 1025 * 1024 * 3].into(),
            };
            err("SourceRange", None)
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
        "target-budget" => {
            size = [2049, 2048];
            err("ResourceBudget", None)
        }
        "invalid-frame" => {
            f.clear[0] = f32::NAN;
            err("Frame", None)
        }
        "consumed-backend" => err("Backend", None),
        _ => unreachable!(),
    };
    let requests = match name {
        "ordinal" => vec![usize::MAX],
        "duplicate" => vec![0, 0],
        "request-budget" => vec![0; 257],
        "unique-budget" => {
            let mut d = f.draws[0].clone();
            Arc::make_mut(&mut f.draws[0].material).occlusion_texture = Some(Arc::new(tex(
                2048,
                2048,
                [64, 13, 241, 37].repeat(2048 * 2048),
            )));
            Arc::make_mut(&mut d.material).occlusion_texture = Some(solid(64));
            f.draws.push(d);
            vec![0, 1]
        }
        _ => vec![0],
    };
    // Portable validation itself remains independent and genuine.
    assert_eq!(
        f.validate().is_err(),
        matches!(
            name,
            "missing-complement" | "invalid-transform" | "invalid-frame"
        )
    );
    let t = target(r, size, format, renderable, layers, mips);
    let sentinel = seed(r, &t);
    let before = read(r, &t);
    raw(mode, name, "deny-before", &before);
    assert_eq!(before, sentinel);
    if name == "consumed-backend" {
        real_fault(r);
        println!("R93_BACKEND mode={mode} real_callback=true consumed_once=true");
    }
    let observed = route.map(|call| call(r, &f, &t, &requests).unwrap_err());
    let after = read(r, &t);
    raw(mode, name, "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = observed {
        assert_eq!(e, expected);
    }
    println!(
        "R93_DENIAL mode={mode} name={name} kind={} ordinal={:?} actual={} bytes={} unchanged=true",
        expected.kind,
        expected.ordinal,
        observed.is_some(),
        before.len()
    );
    if name == "consumed-backend" {
        let c = Case {
            chart: Chart::Solid,
            red: [64; 4],
            ..SPEC
        };
        let t = color_target(r, DIM);
        let f = frame(c, sources, source(c));
        if let Some(call) = route {
            call(r, &f, &t, &[0]).unwrap();
            let got = read(r, &t);
            raw(mode, "recovery", "mapped", &got);
            let (b, _) = ordinary(r, &baked(c, sources, true), &t);
            raw(mode, "recovery", "baked", &b);
            assert_eq!(got, b);
        }
        let (a, _) = ordinary(r, &f, &t);
        raw(mode, "recovery", "ordinary", &a);
        let (b, _) = ordinary(r, &baked(c, sources, false), &t);
        raw(mode, "recovery", "legacy-baked", &b);
        assert_eq!(a, b);
    }
}
fn empty_full(r: &mut Renderer, mode: &str, sources: &Sources, route: Option<Route>) {
    let c = Case {
        direct: true,
        emission: [0.25, 0.125, 0.0625],
        ..BASE
    };
    let mut f = frame(c, sources, source(c));
    f.environment = None;
    let t = color_target(r, DIM);
    let (a, s) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary", &a);
    let (b, _) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary-repeat", &b);
    assert_eq!(a, b);
    assert_ne!(pixel(&a, DIM, 24, 24), BLACK);
    if let Some(call) = route {
        let g = call(r, &f, &t, &[]).unwrap();
        let got = read(r, &t);
        raw(mode, "empty", "delegated", &got);
        assert_eq!(got, a);
        assert_eq!(work(g), work(s));
    }
    println!(
        "R93_EMPTY mode={mode} desired={} absent_ibl_exact=true",
        route.is_some()
    );
}
fn tier_control(sources: &Sources, route: Option<Route>) {
    let mut r = renderer("tier1", 1, true);
    let c = Case {
        direct: true,
        emission: [0.25, 0.125, 0.0625],
        env: Env::Black,
        ..BASE
    };
    let f = frame(c, sources, source(c));
    let t = color_target(&r, DIM);
    let (a, stats) = ordinary(&mut r, &f, &t);
    raw("tier1", "empty", "ordinary", &a);
    let (again, _) = ordinary(&mut r, &f, &t);
    raw("tier1", "empty", "ordinary-repeat", &again);
    assert_eq!(a, again);
    assert_ne!(pixel(&a, DIM, 24, 24), BLACK);
    if let Some(call) = route {
        let q = call(&mut r, &f, &t, &[]).unwrap();
        let got = read(&r, &t);
        raw("tier1", "empty", "delegated", &got);
        assert_eq!(got, a);
        assert_eq!(work(q), work(stats));
    }
    let before = seed(&r, &t);
    let a = read(&r, &t);
    raw("tier1", "nonempty", "deny-before", &a);
    assert_eq!(a, before);
    let got = route.map(|call| call(&mut r, &f, &t, &[0]).unwrap_err());
    let after = read(&r, &t);
    raw("tier1", "nonempty", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = got {
        assert_eq!(e, err("UnsupportedTier", None));
    }
    println!(
        "R93_TIER1 desired={} empty_exact=true nonempty_unchanged=true",
        route.is_some()
    );
}
/// Old actual and desired actual use this same frozen complete arrangement.
pub fn run(route: Option<Route>) {
    let sources = Sources::new();
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, samples, false);
        calibration(&mut r, mode, &sources);
        for c in CASES {
            observe_chart(&mut r, mode, c, &sources, route);
        }
        observe_group(&mut r, mode, &sources, false, route);
        observe_group(&mut r, mode, &sources, true, route);
        lifecycle(&mut r, mode, &sources, route);
        empty_full(&mut r, mode, &sources, route);
        for name in DENIALS {
            denial(&mut r, mode, name, &sources, route);
        }
        println!(
            "R93_PROFILE mode={mode} desired={} charts=21 changed=15 neutral=6 groups=2 denials=33",
            route.is_some()
        );
    }
    tier_control(&sources, route);
    println!(
        "R93_TERMINAL desired={} full_profiles=2 chart_cases=42 grouped=4 typed_or_nocall=67",
        route.is_some()
    );
}

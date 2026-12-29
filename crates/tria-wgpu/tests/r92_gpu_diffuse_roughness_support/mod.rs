//! R92 native independent diffuse roughness, test-first whole-image oracle.
//! Old tests execute real ordinary lighting and independent authored references only.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuDiffuseRoughnessMapUv,
    DirectionalLight, Draw, Frame, Material, NodeShadows, ShadingModel, Texture, TextureFilter,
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
// Dyadic authored values chosen before actual for conservative sRGB bin margins.
const RHO: Rgb = [515.0 / 1024.0, 239.0 / 1024.0, 70.0 / 1024.0];

/// One borrowed optional source; the old test does not call the proposed API.
#[derive(Clone, Copy)]
pub struct Map<'a> {
    /// Exact immutable source Arc.
    pub source: &'a Arc<Texture>,
    /// Independently selected original mesh chart.
    pub uv: CpuDiffuseRoughnessMapUv,
    /// Independent post-interpolation transform.
    pub transform: TextureTransform,
}
/// Standalone diffuse roughness for an original visible draw ordinal.
#[derive(Clone, Copy)]
pub struct Request<'a> {
    /// Original authored draw ordinal.
    pub draw_index: usize,
    /// Independent represented scalar.
    pub roughness: f32,
    /// Optional linear red multiplier.
    pub map: Option<Map<'a>>,
}
/// Expected stable typed denial and affected original ordinal, if any.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Denial {
    /// Stable reason label.
    pub kind: &'static str,
    /// Original ordinal, not prepared batch index.
    pub ordinal: Option<usize>,
}
type Route =
    for<'a> fn(&mut Renderer, &Frame, &wgpu::Texture, &[Request<'a>]) -> Result<Stats, Denial>;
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
    None,
}

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    chart: Chart,
    scalar: f32,
    baked_red: [u8; 4],
    rho: Rgb,
    normal: [f32; 3],
    light: [f32; 3],
    strength: f32,
    metallic: f32,
    lit: bool,
    healthy: bool,
}
const BASE: Case = Case {
    name: "primary",
    chart: Chart::Primary,
    scalar: 1.0,
    baked_red: RED,
    rho: RHO,
    normal: [0.0, 0.0, 1.0],
    light: [0.6, 0.0, 0.8],
    strength: 0.0,
    metallic: 0.0,
    lit: true,
    healthy: false,
};
const CASES: [Case; 18] = [
    BASE,
    Case {
        name: "fractional",
        scalar: 0.5,
        ..BASE
    },
    Case {
        name: "complement",
        chart: Chart::Complement,
        baked_red: [64, 0, 255, 128],
        ..BASE
    },
    Case {
        name: "retained-source-uv0",
        chart: Chart::Retained,
        baked_red: [128, 255, 0, 64],
        ..BASE
    },
    Case {
        name: "repeat",
        chart: Chart::Repeat,
        baked_red: [64, 0, 255, 128],
        ..BASE
    },
    Case {
        name: "mirror",
        chart: Chart::Mirror,
        baked_red: [64, 0, 255, 128],
        ..BASE
    },
    Case {
        name: "quarter",
        chart: Chart::Quarter,
        baked_red: [64, 255, 0, 128],
        ..BASE
    },
    Case {
        name: "decoy",
        chart: Chart::Decoy,
        ..BASE
    },
    Case {
        name: "scalar-zero",
        chart: Chart::None,
        scalar: 0.0,
        baked_red: [255; 4],
        ..BASE
    },
    Case {
        name: "scalar-negative-zero",
        chart: Chart::None,
        scalar: -0.0,
        baked_red: [255; 4],
        ..BASE
    },
    Case {
        name: "scalar-tiny",
        chart: Chart::None,
        scalar: f32::from_bits(1),
        baked_red: [255; 4],
        ..BASE
    },
    Case {
        name: "scalar-above-epsilon",
        chart: Chart::None,
        scalar: 2.0e-7,
        baked_red: [255; 4],
        ..BASE
    },
    Case {
        name: "positive-s",
        rho: [525.0 / 1024.0, 258.0 / 1024.0, 151.0 / 1024.0],
        normal: [0.8, 0.0, 0.6],
        ..BASE
    },
    Case {
        name: "negative-s",
        rho: [463.0 / 1024.0, 297.0 / 1024.0, 41.0 / 1024.0],
        normal: [0.6, 0.0, 0.8],
        light: [0.8, 0.0, 0.6],
        ..BASE
    },
    Case {
        name: "mixed-spec",
        rho: [484.0 / 1024.0, 305.0 / 1024.0, 112.0 / 1024.0],
        strength: 0.5,
        ..BASE
    },
    Case {
        name: "spec-only",
        rho: [0.0; 3],
        strength: 1.0,
        healthy: true,
        ..BASE
    },
    Case {
        name: "full-metal",
        rho: [507.0 / 1024.0, 262.0 / 1024.0, 61.0 / 1024.0],
        metallic: 1.0,
        healthy: true,
        ..BASE
    },
    Case {
        name: "no-light",
        lit: false,
        healthy: true,
        ..BASE
    },
];
fn make_source(chart: Chart) -> Arc<Texture> {
    let decoy = chart == Chart::Decoy;
    let rgba = RED
        .into_iter()
        .enumerate()
        .flat_map(|(i, r)| {
            let v = [[17, 211, 0], [127, 3, 31], [0, 255, 199], [211, 31, 255]][i];
            let [g, b, a] = if decoy { v.map(|x| 255 - x) } else { v };
            [r, g, b, a]
        })
        .collect();
    Arc::new(
        Texture::new(2, 2, rgba)
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(
                if chart == Chart::Repeat {
                    AddressMode::Repeat
                } else if chart == Chart::Mirror {
                    AddressMode::MirrorRepeat
                } else {
                    AddressMode::ClampToEdge
                },
                AddressMode::ClampToEdge,
            )
            .with_secondary_uv(decoy),
    )
}
fn request(c: Case, source: &Arc<Texture>, draw_index: usize) -> Request<'_> {
    let transform = match c.chart {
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
    };
    Request {
        draw_index,
        roughness: c.scalar,
        map: (c.chart != Chart::None).then_some(Map {
            source,
            transform,
            uv: if matches!(c.chart, Chart::Complement | Chart::Retained) {
                CpuDiffuseRoughnessMapUv::Complementary
            } else {
                CpuDiffuseRoughnessMapUv::Primary
            },
        }),
    }
}
fn neutral(c: Case) -> Frame {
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
    f.environment = None;
    f.csm = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.0;
    f.lights.directionals.clear();
    if c.lit {
        f.lights.directionals.push(DirectionalLight {
            direction: Vec3::new(c.light[0], c.light[1], c.light[2]),
            color: [1.0; 3],
            intensity: std::f32::consts::PI,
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
        .add_root(Node::new("R92 authored diffuse chart"))
        .unwrap();
    f.draws.push(
        Draw::new(n, m, mat, model)
            .unwrap()
            .with_shadows(NO_SHADOWS)
            .with_layer_mask(layer),
    );
}
fn mat(c: Case, physical: bool, roughness: f32) -> Arc<Material> {
    Arc::new(Material {
        base_color: [c.rho[0], c.rho[1], c.rho[2], 1.0],
        shading_model: if physical {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        specular: c.strength,
        specular_color: [1.0; 3],
        metallic: c.metallic,
        ior: 1.5,
        roughness,
        ..Default::default()
    })
}
fn unlit(c: Rgb) -> Arc<Material> {
    assert!(c.into_iter().all(|x| (0.0..=1.0).contains(&x)));
    Arc::new(Material {
        base_color: [c[0], c[1], c[2], 1.0],
        unlit: true,
        ..Default::default()
    })
}
fn frame(c: Case, physical: bool, roughness: f32) -> Frame {
    let mut f = neutral(c);
    let mut s = Scene::new();
    push(
        &mut s,
        &mut f,
        mesh(c, &CELLS, -2.0),
        mat(c, physical, roughness),
        Mat4::IDENTITY,
        u32::MAX,
    );
    f.validate().unwrap();
    f
}
// Independent f64 equations: no calls to engine BRDF, sampler or map code.
// Legacy approximate EON retained for old literal reference; official new
// directional/average compensation and existing GGX/Fresnel direct share.
fn dot(a: [f64; 3], b: [f64; 3]) -> f64 {
    a.into_iter().zip(b).map(|(x, y)| x * y).sum()
}
fn unit(a: [f64; 3]) -> [f64; 3] {
    let l = dot(a, a).sqrt();
    a.map(|x| x / l)
}
fn analytic(c: Case, diffuse: Option<f64>, ggx: f32) -> Rgb {
    use std::f64::consts::PI;
    if !c.lit {
        return [0.0; 3];
    }
    let n = unit(c.normal.map(f64::from));
    let l = unit(c.light.map(f64::from));
    let v = [0.0, 0.0, 1.0];
    let h = unit(std::array::from_fn(|i| l[i] + v[i]));
    let nl = dot(n, l).clamp(0.0, 1.0);
    let nv = dot(n, v).clamp(0.0, 1.0);
    let lv = dot(l, v);
    let nh = dot(n, h).clamp(0.0, 1.0);
    let vh = dot(v, h).clamp(0.0, 1.0);
    let r = f64::from(ggx);
    let a2 = r.powi(4);
    let k = (r + 1.0).powi(2) / 8.0;
    let d = a2 / (PI * (nh * nh * (a2 - 1.0) + 1.0).powi(2)).max(1e-6);
    let g = |x: f64| x / (x * (1.0 - k) + k).max(1e-5);
    let spec = d * g(nl) * g(nv.max(1e-4)) / (4.0 * nl * nv.max(1e-4)).max(1e-4);
    let metallic = f64::from(c.metallic);
    let strength = f64::from(c.strength);
    let fresnel = |rho: f64| {
        let f0 = 0.04 * strength * (1.0 - metallic) + rho * metallic;
        let f90 = 1.0 - (1.0 - metallic) * (1.0 - strength);
        f0 + (f90 - f0) * (1.0 - vh).powi(5)
    };
    let light = f64::from(std::f32::consts::PI) * nl;
    c.rho.map(|rho| {
        let rho = f64::from(rho);
        let fr = fresnel(rho);
        let diff = if let Some(rd) = diffuse {
            let brdf = if rd <= 1e-7 {
                rho / PI
            } else {
                let s = lv - nl * nv;
                let q = if s > 0.0 { s / nl.max(nv).max(1e-7) } else { s };
                let a = 1.0 / (1.0 + (0.5 - 2.0 / (3.0 * PI)) * rd);
                let dir = |mu: f64| {
                    let x = 1.0 - mu;
                    a * (1.0
                        + rd * x
                            * (0.0571085289
                                + x * (0.491881867 + x * (-0.332181442 + x * 0.0714429953))))
                };
                let avg = a * (1.0 + (2.0 / 3.0 - 28.0 / (15.0 * PI)) * rd);
                let multi = rho * rho * avg / (1.0 - rho * (1.0 - avg)).max(1e-7)
                    * (1.0 - dir(nv)).max(1e-7)
                    * (1.0 - dir(nl)).max(1e-7)
                    / (1.0 - avg).max(1e-7)
                    / PI;
                rho * a * (1.0 + rd * q) / PI + multi
            };
            brdf * (1.0 - metallic) * (1.0 - fr)
        } else {
            let nvo = nv.max(1e-4);
            let s = lv - nl * nvo;
            let q = if s > 0.0 {
                s / nl.max(nvo).max(1e-4)
            } else {
                s
            };
            let a = 1.0 / (1.0 + 0.287793 * r);
            rho * (a * (1.0 + r * q) + rho * (1.0 - a) * 0.35) / PI * (1.0 - metallic)
        };
        ((diff + spec * fr) * light) as f32
    })
}
fn baked(c: Case, desired: bool) -> Frame {
    let mut f = neutral(c);
    let mut s = Scene::new();
    for (i, &rect) in CELLS.iter().enumerate() {
        let rd = c.scalar * (f32::from(c.baked_red[i]) / 255.0);
        let rgb = analytic(c, desired.then_some(f64::from(rd)), 0.5);
        push(
            &mut s,
            &mut f,
            mesh(c, &[rect], -2.0),
            unlit(rgb),
            Mat4::IDENTITY,
            u32::MAX,
        );
    }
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
    if std::env::var_os("TRIA_R92_DIFFUSE_ROUGHNESS_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R92_ADAPTER mode={mode} samples={samples} info={a:?}");
    let l = r.device().limits();
    if !tier1 {
        assert!(
            l.max_bind_groups >= 4
                && l.max_bindings_per_bind_group >= 13
                && l.max_sampled_textures_per_shader_stage >= 9
                && l.max_samplers_per_shader_stage >= 8
                && l.max_uniform_buffers_per_shader_stage >= 4
                && l.max_storage_buffers_per_shader_stage >= 4
                && l.max_uniform_buffer_binding_size >= 32
                && l.max_buffer_size >= 32
        );
    }
    println!(
        "R92_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={}",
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
        label: Some("R92 caller color target"),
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
                label: Some("R92 complete color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R92_DIFFUSE_ROUGHNESS_EVIDENCE") {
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
fn calibration(r: &mut Renderer, mode: &str) {
    let mut f = neutral(BASE);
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
    println!("R92_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true");
}
fn observe_chart(r: &mut Renderer, mode: &str, c: Case, route: Option<Route>) {
    let f = frame(c, true, 0.5);
    let t = color_target(r, DIM);
    let source = make_source(c.chart);
    let q = request(c, &source, 0);
    let (a, s) = ordinary(r, &f, &t);
    raw(mode, c.name, "ordinary", &a);
    let (ar, sr) = ordinary(r, &f, &t);
    raw(mode, c.name, "ordinary-repeat", &ar);
    // Capture every old raw before checking the oracle. Both analytic references
    // are authored ordinary unlit independent cell geometry and RGB, not future API.
    let (ob, _) = ordinary(r, &baked(c, false), &t);
    raw(mode, c.name, "legacy-baked", &ob);
    let (b, _) = ordinary(r, &baked(c, true), &t);
    raw(mode, c.name, "desired-baked", &b);
    assert_eq!(a, ar);
    assert_eq!(work(s), work(sr));
    assert_eq!(work(s), (1, 1, 8, 0));
    assert_eq!(a, ob, "{} exact old analytic reference", c.name);
    uniform_mask(&a, &CELLS);
    uniform_mask(&b, &CELLS);
    let gap = changes(&a, &b);
    assert_eq!(
        gap,
        if c.healthy { 0 } else { 1024 },
        "{} nonvacuous old diffuse gap",
        c.name
    );
    if c.name == "primary" {
        let centers = CELLS.map(|r| pixel(&b, DIM, (r[0] + r[2]) / 2, (r[1] + r[3]) / 2));
        for (i, a) in centers.iter().enumerate() {
            for b in &centers[i + 1..] {
                assert_ne!(a, b);
            }
        }
    }
    if matches!(
        c.name,
        "scalar-zero" | "scalar-negative-zero" | "scalar-tiny"
    ) {
        let (std, _) = ordinary(r, &frame(c, false, 0.5), &t);
        raw(mode, c.name, "standard-lambert", &std);
        assert_eq!(std, b);
    }
    if c.name == "spec-only" {
        let (narrow, _) = ordinary(r, &frame(c, true, 0.1875), &t);
        raw(mode, c.name, "ordinary-narrow-ggx", &narrow);
        assert_ne!(pixel(&a, DIM, 24, 24), [0, 0, 0, 255]);
        assert_eq!(changes(&a, &narrow), 1024);
    }
    if let Some(call) = route {
        let sg = call(r, &f, &t, &[q]).unwrap();
        let got = read(r, &t);
        raw(mode, c.name, "mapped", &got);
        let sr = call(r, &f, &t, &[q]).unwrap();
        let repeat = read(r, &t);
        raw(mode, c.name, "mapped-repeat", &repeat);
        assert_eq!(got, b);
        assert_eq!(repeat, b);
        assert_eq!(work(sg), work(s));
        assert_eq!(work(sr), work(s));
        assert_eq!(sr.texture_uploads, 0);
    }
    let centers = CELLS.map(|rr| pixel(&b, DIM, (rr[0] + rr[2]) / 2, (rr[1] + rr[3]) / 2));
    println!(
        "R92_CHART mode={mode} name={} gap={gap} desired={} centers={centers:?} scalar_bits={:08x} red={:?} exact=true",
        c.name,
        route.is_some(),
        c.scalar.to_bits(),
        c.baked_red
    );
}
const GROUP_RECT: Rect = [8, 16, 20, 48];
fn group_frame(c: Case, baked_new: Option<bool>, cap: bool) -> Frame {
    let mut f = neutral(c);
    let mut scene = Scene::new();
    let m = mesh(c, &[GROUP_RECT], -2.0);
    let mat0 = mat(c, true, 0.5);
    if baked_new.is_none() {
        push(
            &mut scene,
            &mut f,
            m.clone(),
            mat0.clone(),
            Mat4::IDENTITY,
            0,
        );
    }
    for i in 0..4 {
        let model = Mat4::from_translation(Vec3::new(i as f32 * 14.0 / 32.0, 0.0, 0.0));
        if let Some(new) = baked_new {
            let rd = if new {
                if cap {
                    match i {
                        0 => Some(0.25),
                        1 => Some(0.75),
                        _ => None,
                    }
                } else {
                    match i {
                        0 => Some(0.0),
                        2 => Some(f64::from(128.0_f32 / 255.0)),
                        3 => Some(1.0),
                        _ => None,
                    }
                }
            } else {
                None
            };
            push(
                &mut scene,
                &mut f,
                mesh(c, &[GROUP_RECT], -2.0),
                unlit(analytic(c, rd, 0.5)),
                model,
                u32::MAX,
            );
        } else {
            push(&mut scene, &mut f, m.clone(), mat0.clone(), model, u32::MAX);
        }
    }
    f.validate().unwrap();
    f
}
fn observe_group(r: &mut Renderer, mode: &str, cap: bool, route: Option<Route>) {
    let name = if cap { "shared-source-cap" } else { "group" };
    let f = group_frame(BASE, None, cap);
    let t = color_target(r, DIM);
    let source = if cap {
        Arc::new(
            Texture::new(2048, 2048, vec![255; 16 * 1024 * 1024])
                .unwrap()
                .with_filter(TextureFilter::Nearest)
                .with_color_space(ColorSpace::Linear),
        )
    } else {
        make_source(Chart::Primary)
    };
    let q = |i, scalar, xy| Request {
        draw_index: i,
        roughness: scalar,
        map: Some(Map {
            source: &source,
            uv: CpuDiffuseRoughnessMapUv::Primary,
            transform: TextureTransform {
                scale: [0.0; 2],
                offset: xy,
                rotation: 0.0,
            },
        }),
    };
    let requests = if cap {
        vec![q(2, 0.75, [0.75, 0.75]), q(1, 0.25, [0.25, 0.25])]
    } else {
        vec![
            q(4, 1.0, [0.75, 0.75]),
            q(1, 1.0, [0.25, 0.25]),
            q(3, 1.0, [0.25, 0.75]),
        ]
    };
    assert!(
        requests
            .iter()
            .all(|q| Arc::ptr_eq(q.map.unwrap().source, &source))
    );
    if cap {
        assert_eq!(source.rgba().len(), 16 * 1024 * 1024);
    }
    let (a, s) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let (ar, _) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &ar);
    let (o, _) = ordinary(r, &group_frame(BASE, Some(false), cap), &t);
    raw(mode, name, "legacy-baked", &o);
    let (b, _) = ordinary(r, &group_frame(BASE, Some(true), cap), &t);
    raw(mode, name, "desired-baked", &b);
    assert_eq!(a, ar);
    assert_eq!(a, o);
    assert_eq!(work(s), (4, 1, 8, 0));
    let rects: [Rect; 4] = std::array::from_fn(|i| [8 + 14 * i as u32, 16, 20 + 14 * i as u32, 48]);
    uniform_mask(&a, &rects);
    uniform_mask(&b, &rects);
    let gap = changes(&a, &b);
    assert_eq!(gap, if cap { 768 } else { 1152 });
    let mut mapped_draws = None;
    let mut uploads = None;
    if let Some(call) = route {
        let s = call(r, &f, &t, &requests).unwrap();
        let g = read(r, &t);
        raw(mode, name, "mapped", &g);
        let sr = call(r, &f, &t, &requests).unwrap();
        let gr = read(r, &t);
        raw(mode, name, "mapped-repeat", &gr);
        assert_eq!(g, b);
        assert_eq!(gr, b);
        assert_eq!(work(s), (4, if cap { 3 } else { 4 }, 8, 0));
        assert_eq!(work(sr), work(s));
        assert_eq!(s.texture_uploads, 1);
        assert_eq!(sr.texture_uploads, 0);
        mapped_draws = Some(s.color_draws);
        uploads = Some([s.texture_uploads, sr.texture_uploads]);
    }
    println!(
        "R92_GROUP mode={mode} name={name} gap={gap} desired={} ordinary_draws={} mapped_draws={mapped_draws:?} uploads={uploads:?} shared_arc=true exact=true",
        route.is_some(),
        s.color_draws
    );
}
fn doubled_image(raw: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(128 * 128 * 4);
    for y in 0..128 {
        for x in 0..128 {
            out.extend(pixel(raw, DIM, x / 2, y / 2));
        }
    }
    out
}
fn lifecycle(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let source = make_source(Chart::Primary);
    let a = Case {
        name: "life-a",
        chart: Chart::None,
        scalar: 0.0,
        baked_red: [255; 4],
        ..BASE
    };
    let b = Case {
        name: "life-b",
        chart: Chart::None,
        scalar: 1.0,
        baked_red: [255; 4],
        ..BASE
    };
    let f = frame(BASE, true, 0.5);
    let t = color_target(r, DIM);
    let (old, _) = ordinary(r, &f, &t);
    raw(mode, "lifecycle", "ordinary", &old);
    let (aa, _) = ordinary(r, &baked(a, true), &t);
    raw(mode, "lifecycle", "a-baked", &aa);
    let (bb, _) = ordinary(r, &baked(b, true), &t);
    raw(mode, "lifecycle", "b-baked", &bb);
    assert_ne!(aa, bb);
    if let Some(call) = route {
        for (role, c, expect) in [("a", a, &aa), ("b", b, &bb), ("a-repeat", a, &aa)] {
            call(r, &f, &t, &[request(c, &source, 0)]).unwrap();
            let raw0 = read(r, &t);
            raw(mode, "lifecycle", role, &raw0);
            assert_eq!(&raw0, expect);
        }
    }
    r.clear_cache();
    let (old2, _) = ordinary(r, &f, &t);
    raw(mode, "lifecycle", "ordinary-after-clear", &old2);
    assert_eq!(old, old2);
    if let Some(call) = route {
        call(r, &f, &t, &[request(a, &source, 0)]).unwrap();
        let raw0 = read(r, &t);
        raw(mode, "lifecycle", "after-clear", &raw0);
        assert_eq!(raw0, aa);
    }
    let (ret, _) = ordinary(r, &f, &t);
    raw(mode, "lifecycle", "ordinary-return", &ret);
    assert_eq!(ret, old);
    if let Some(call) = route {
        call(r, &f, &t, &[]).unwrap();
        let got = read(r, &t);
        raw(mode, "lifecycle", "empty-delegated", &got);
        assert_eq!(got, old);
    }
    let resized = color_target(r, [128, 128]);
    let (ro, _) = ordinary(r, &f, &resized);
    raw(mode, "lifecycle", "resize-ordinary", &ro);
    assert_eq!(ro, doubled_image(&old));
    let (rb, _) = ordinary(r, &baked(a, true), &resized);
    raw(mode, "lifecycle", "resize-baked", &rb);
    assert_eq!(rb, doubled_image(&aa));
    if let Some(call) = route {
        call(r, &f, &resized, &[request(a, &source, 0)]).unwrap();
        let got = read(r, &resized);
        raw(mode, "lifecycle", "resize-mapped", &got);
        assert_eq!(got, rb);
    }
    let (ret, _) = ordinary(r, &f, &t);
    raw(mode, "lifecycle", "resize-return", &ret);
    assert_eq!(ret, old);
    println!(
        "R92_LIFECYCLE mode={mode} desired={} aba_clear_resize_exact=true",
        route.is_some()
    );
}
const DENIALS: [&str; 29] = [
    "scalar-negative",
    "scalar-nan",
    "scalar-inf",
    "scalar-above-one",
    "source-srgb",
    "source-filtered",
    "source-mips",
    "source-compressed",
    "zero-invalid-source",
    "missing-chart",
    "transform-nan",
    "transform-bound",
    "primary-domain",
    "hidden",
    "ordinal",
    "duplicate",
    "request-budget",
    "unique-budget",
    "standard",
    "selected",
    "ambient",
    "jitter",
    "wrong-format",
    "missing-render-usage",
    "array-target",
    "mip-target",
    "invalid-frame",
    "other-lobe",
    "consumed-backend",
];
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R92 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
fn denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    let good = make_source(Chart::Primary);
    let srgb = Arc::new((*good).clone().with_color_space(ColorSpace::Srgb));
    let filtered = Arc::new((*good).clone().with_filter(TextureFilter::Linear));
    let mips = Arc::new((*good).clone().with_mipmaps());
    let compressed = Arc::new(
        Texture::from_compressed(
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
        .with_filter(TextureFilter::Nearest),
    );
    let large = (name == "unique-budget").then(|| {
        Arc::new(
            Texture::new(2048, 2048, vec![255; 16 * 1024 * 1024])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        )
    });
    let tiny = Arc::new(
        Texture::new(1, 1, vec![255; 4])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    );
    let mut f = frame(BASE, true, 0.5);
    let mut q = request(BASE, &good, 0);
    let mut format = FORMAT;
    let mut renderable = true;
    let mut layers = 1;
    let mut mips_t = 1;
    let expected = match name {
        "scalar-negative" => {
            q.roughness = -0.125;
            err("InvalidRoughness", Some(0))
        }
        "scalar-nan" => {
            q.roughness = f32::NAN;
            err("InvalidRoughness", Some(0))
        }
        "scalar-inf" => {
            q.roughness = f32::INFINITY;
            err("InvalidRoughness", Some(0))
        }
        "scalar-above-one" => {
            q.roughness = 1.125;
            err("InvalidRoughness", Some(0))
        }
        "source-srgb" => {
            q.map.as_mut().unwrap().source = &srgb;
            err("UnsupportedSource", Some(0))
        }
        "source-filtered" => {
            q.map.as_mut().unwrap().source = &filtered;
            err("UnsupportedSource", Some(0))
        }
        "source-mips" => {
            q.map.as_mut().unwrap().source = &mips;
            err("UnsupportedSource", Some(0))
        }
        "source-compressed" => {
            q.map.as_mut().unwrap().source = &compressed;
            err("UnsupportedSource", Some(0))
        }
        "zero-invalid-source" => {
            q.roughness = 0.0;
            q.map.as_mut().unwrap().source = &srgb;
            err("UnsupportedSource", Some(0))
        }
        "missing-chart" => {
            q.map.as_mut().unwrap().uv = CpuDiffuseRoughnessMapUv::Complementary;
            err("MissingSecondaryUv", Some(0))
        }
        "transform-nan" => {
            q.map.as_mut().unwrap().transform.rotation = f32::NAN;
            err("InvalidTransform", Some(0))
        }
        "transform-bound" => {
            q.map.as_mut().unwrap().transform.scale[0] = f32::MAX;
            err("InvalidTransform", Some(0))
        }
        "primary-domain" => {
            let mesh = &f.draws[0].mesh;
            let mut v = mesh.vertices().to_vec();
            for x in &mut v {
                x.uv = [f32::MAX, 0.25];
            }
            f.draws[0].mesh =
                Arc::new(MeshData::from_vertices(v, mesh.indices().to_vec()).unwrap());
            err("UnsupportedSurface", Some(0))
        }
        "hidden" => {
            f.draws[0].layer_mask = 0;
            err("InvalidDraw", Some(0))
        }
        "ordinal" => {
            q.draw_index = usize::MAX;
            err("InvalidDraw", Some(usize::MAX))
        }
        "duplicate" => err("DuplicateDraw", Some(0)),
        "request-budget" | "unique-budget" => err("ResourceBudget", None),
        "standard" => {
            Arc::make_mut(&mut f.draws[0].material).shading_model = ShadingModel::Standard;
            err("UnsupportedSurface", Some(0))
        }
        "selected" => {
            f.draws[0].selected = true;
            err("UnsupportedSurface", Some(0))
        }
        "ambient" => {
            f.ambient = [0.25; 3];
            err("UnsupportedProfile", None)
        }
        "jitter" => {
            f.apply_subpixel_jitter([0.125, 0.0]).unwrap();
            err("UnsupportedProfile", None)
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
            mips_t = 2;
            err("InvalidTarget", None)
        }
        "invalid-frame" => {
            f.clear[0] = f32::NAN;
            err("Frame", None)
        }
        "other-lobe" => {
            Arc::make_mut(&mut f.draws[0].material).clearcoat = 0.25;
            err("UnsupportedSurface", Some(0))
        }
        "consumed-backend" => err("Backend", None),
        _ => unreachable!(),
    };
    let requests = match name {
        "duplicate" => vec![q, q],
        "request-budget" => vec![q; 257],
        "unique-budget" => {
            f.draws.push(f.draws[0].clone());
            q.map.as_mut().unwrap().source = large.as_ref().unwrap();
            let mut q2 = q;
            q2.draw_index = 1;
            q2.map.as_mut().unwrap().source = &tiny;
            vec![q, q2]
        }
        _ => vec![q],
    };
    assert_eq!(f.validate().is_err(), name == "invalid-frame");
    let t = target(r, DIM, format, renderable, layers, mips_t);
    let sentinel = seed(r, &t);
    let before = read(r, &t);
    raw(mode, name, "deny-before", &before);
    assert_eq!(before, sentinel);
    if name == "consumed-backend" {
        real_fault(r);
        println!("R92_BACKEND mode={mode} real_callback=true consumed_once=true");
    }
    let observed = route.map(|call| call(r, &f, &t, &requests).unwrap_err());
    let after = read(r, &t);
    raw(mode, name, "deny-after", &after);
    assert_eq!(after, before);
    if let Some(v) = observed {
        assert_eq!(v, expected);
    }
    println!(
        "R92_DENIAL mode={mode} name={name} kind={} ordinal={:?} actual={} bytes={} unchanged=true",
        expected.kind,
        expected.ordinal,
        observed.is_some(),
        before.len()
    );
    if name == "consumed-backend" {
        let f = frame(BASE, true, 0.5);
        let t = color_target(r, DIM);
        if let Some(call) = route {
            call(r, &f, &t, &[request(BASE, &good, 0)]).unwrap();
            let got = read(r, &t);
            raw(mode, "recovery", "mapped", &got);
            let (b, _) = ordinary(r, &baked(BASE, true), &t);
            raw(mode, "recovery", "baked", &b);
            assert_eq!(got, b);
        }
        let (o, _) = ordinary(r, &f, &t);
        raw(mode, "recovery", "ordinary", &o);
        let (o2, _) = ordinary(r, &baked(BASE, false), &t);
        raw(mode, "recovery", "legacy-baked", &o2);
        assert_eq!(o, o2);
    }
}
fn tier_control(route: Option<Route>) {
    let mut r = renderer("tier1", 1, true);
    let f = frame(BASE, true, 0.5);
    let t = color_target(&r, DIM);
    let source = make_source(Chart::Primary);
    let (a, s) = ordinary(&mut r, &f, &t);
    raw("tier1", "empty", "ordinary", &a);
    let (ar, _) = ordinary(&mut r, &f, &t);
    raw("tier1", "empty", "ordinary-repeat", &ar);
    assert_eq!(a, ar);
    if let Some(call) = route {
        let sg = call(&mut r, &f, &t, &[]).unwrap();
        let got = read(&r, &t);
        raw("tier1", "empty", "delegated", &got);
        assert_eq!(got, a);
        assert_eq!(work(sg), work(s));
    }
    let before = seed(&r, &t);
    let a = read(&r, &t);
    raw("tier1", "nonempty", "deny-before", &a);
    assert_eq!(a, before);
    let observed =
        route.map(|call| call(&mut r, &f, &t, &[request(BASE, &source, 0)]).unwrap_err());
    let after = read(&r, &t);
    raw("tier1", "nonempty", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(v) = observed {
        assert_eq!(v, err("UnsupportedTier", None));
    }
    println!(
        "R92_TIER1 desired={} empty_exact=true nonempty_unchanged=true",
        route.is_some()
    );
}
/// Old actual and desired actual use this exact frozen arrangement.
pub fn run(route: Option<Route>) {
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, samples, false);
        calibration(&mut r, mode);
        for c in CASES {
            observe_chart(&mut r, mode, c, route);
        }
        observe_group(&mut r, mode, false, route);
        observe_group(&mut r, mode, true, route);
        lifecycle(&mut r, mode, route);
        for name in DENIALS {
            denial(&mut r, mode, name, route);
        }
        println!(
            "R92_PROFILE mode={mode} desired={} charts=18 changed=15 neutral=3 groups=2 denials=29",
            route.is_some()
        );
    }
    tier_control(route);
    println!(
        "R92_TERMINAL desired={} full_profiles=2 chart_cases=36 grouped=4 typed_or_nocall=59",
        route.is_some()
    );
}

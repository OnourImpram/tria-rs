//! R95 test-first directional brushed highlights: existing authored scalar
//! references and whole caller-owned color images, never a replacement renderer.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuAnisotropyMapUv, DirectionalLight,
    Draw, Frame, IblData, Material, NodeShadows, ShadingModel, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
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
// Four distinct RG/B chart cells make every chart transformation observable.
const DIRECTIONS: [Pixel; 4] = [
    [255, 255, 255, 0],
    [255, 0, 255, 64],
    [128, 128, 128, 128],
    [127, 128, 128, 255],
];
// Equal B isolates direction normalization across far and central byte pairs.
const LATTICE: [Pixel; 4] = [
    [255, 255, 255, 0],
    [255, 0, 255, 64],
    [128, 128, 255, 128],
    [127, 128, 255, 255],
];
const OPPOSITE_AXIS: [Pixel; 4] = [
    [0, 0, 255, 0],
    [0, 255, 255, 64],
    [127, 127, 255, 128],
    [128, 127, 255, 255],
];
const BLUE: [Pixel; 4] = [
    [255, 255, 0, 231],
    [128, 128, 64, 7],
    [255, 255, 128, 131],
    [128, 128, 255, 0],
];
const ZERO_BLUE: [Pixel; 4] = [
    [255, 255, 0, 0],
    [255, 0, 0, 64],
    [128, 128, 0, 128],
    [127, 128, 0, 255],
];
// Frozen independent ideal transfer margin search; no native tolerance.
// Metallic 1 isolates the existing anisotropic direct GGX lobe.
const RHO: [f32; 3] = [601.0 / 1024.0, 397.0 / 1024.0, 230.0 / 1024.0];
const PI4: f32 = std::f32::consts::FRAC_PI_4;
const POSITIVE_MODEL: Mat4 = Mat4::from_cols([
    0.0, 2.0, 0.0, 0.0, -0.5, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
]);

/// One borrowed immutable source and selected chart on an original draw ordinal.
#[derive(Clone, Copy)]
pub struct Request<'a> {
    /// Original authored draw ordinal.
    pub draw_index: usize,
    /// Exact source Arc (linear nearest RGBA8).
    pub source: &'a Arc<Texture>,
    /// Explicit chart; not source view metadata.
    pub uv: CpuAnisotropyMapUv,
    /// Independent post-interpolation transform.
    pub transform: TextureTransform,
}
/// Stable typed expected rejection, including original draw ordinal if applicable.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Denial {
    /// Stable reason.
    pub kind: &'static str,
    /// Original affected draw ordinal.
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
}
#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    chart: Chart,
    texels: [Pixel; 4],
    baked_order: [usize; 4],
    strength: f32,
    rotation: f32,
    hand: f32,
    alternate_hand: bool,
    vary_basis: bool,
    tangent: [f32; 3],
    model: Mat4,
    physical: bool,
    lit: bool,
    occluder: bool,
    gap: usize,
}
const BASE: Case = Case {
    name: "primary",
    chart: Chart::Primary,
    texels: DIRECTIONS,
    baked_order: [0, 1, 2, 3],
    strength: 0.75,
    rotation: 0.0,
    hand: 1.0,
    alternate_hand: false,
    vary_basis: false,
    tangent: [1.0, 0.0, 0.0],
    model: Mat4::IDENTITY,
    physical: true,
    lit: true,
    occluder: false,
    gap: 1024,
};
const CASES: [Case; 22] = [
    BASE,
    Case {
        name: "unit-lattice",
        texels: LATTICE,
        ..BASE
    },
    Case {
        name: "opposite-axis",
        texels: OPPOSITE_AXIS,
        ..BASE
    },
    Case {
        name: "alpha-decoy-view",
        chart: Chart::Decoy,
        ..BASE
    },
    Case {
        name: "complement",
        chart: Chart::Complement,
        baked_order: [1, 0, 3, 2],
        ..BASE
    },
    Case {
        name: "retained-source-uv0",
        chart: Chart::Retained,
        baked_order: [2, 3, 0, 1],
        ..BASE
    },
    Case {
        name: "repeat",
        chart: Chart::Repeat,
        baked_order: [1, 0, 3, 2],
        ..BASE
    },
    Case {
        name: "mirror",
        chart: Chart::Mirror,
        baked_order: [1, 0, 3, 2],
        ..BASE
    },
    Case {
        name: "quarter",
        chart: Chart::Quarter,
        baked_order: [1, 3, 0, 2],
        ..BASE
    },
    Case {
        name: "negative-hand",
        hand: -1.0,
        ..BASE
    },
    Case {
        name: "independent-triangle-hand",
        alternate_hand: true,
        ..BASE
    },
    Case {
        name: "bounded-vary-basis",
        vary_basis: true,
        ..BASE
    },
    Case {
        name: "authored-turn",
        rotation: PI4,
        ..BASE
    },
    Case {
        name: "tangent-y",
        tangent: [0.0, 1.0, 0.0],
        ..BASE
    },
    Case {
        name: "positive-model",
        model: POSITIVE_MODEL,
        ..BASE
    },
    Case {
        name: "standard",
        physical: false,
        ..BASE
    },
    Case {
        name: "blue-strength",
        texels: BLUE,
        rotation: PI4,
        ..BASE
    },
    Case {
        name: "blue-zero",
        texels: ZERO_BLUE,
        rotation: PI4,
        ..BASE
    },
    Case {
        name: "zero-authored",
        strength: 0.0,
        gap: 0,
        ..BASE
    },
    Case {
        name: "negative-zero-authored",
        strength: -0.0,
        gap: 0,
        ..BASE
    },
    Case {
        name: "no-light",
        lit: false,
        gap: 0,
        ..BASE
    },
    Case {
        name: "occluder",
        occluder: true,
        gap: 512,
        ..BASE
    },
];
fn make_source(c: Case) -> Arc<Texture> {
    let mut bytes = c.texels;
    if c.chart == Chart::Decoy {
        for p in &mut bytes {
            p[3] = 255 - p[3];
        }
    }
    Arc::new(
        Texture::new(2, 2, bytes.into_iter().flatten().collect())
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(
                match c.chart {
                    Chart::Repeat => AddressMode::Repeat,
                    Chart::Mirror => AddressMode::MirrorRepeat,
                    _ => AddressMode::ClampToEdge,
                },
                AddressMode::ClampToEdge,
            )
            .with_secondary_uv(c.chart == Chart::Decoy),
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
        source,
        transform,
        uv: if matches!(c.chart, Chart::Complement | Chart::Retained) {
            CpuAnisotropyMapUv::Complementary
        } else {
            CpuAnisotropyMapUv::Primary
        },
    }
}
fn neutral(perspective: bool, lit: bool) -> Frame {
    let mut f = Frame::new_with_camera(
        Mat4::IDENTITY,
        if perspective {
            Mat4::perspective_rh_zo(1.0, 1.0, 1.0, 5.0).unwrap()
        } else {
            Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap()
        },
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
    if lit {
        f.lights.directionals.push(DirectionalLight {
            direction: Vec3::new(0.48, 0.36, 0.8),
            color: [1.0; 3],
            intensity: 1.5,
        });
    }
    f
}
fn mesh(c: Case, rects: &[Rect], z: f32) -> Arc<MeshData> {
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    let mut tangents = Vec::new();
    let inv = c.model.inverse().unwrap();
    for &[l, t, r, b] in rects {
        let i = u32::try_from(vertices.len()).unwrap();
        vertices.extend([[l, b], [r, b], [r, t], [l, t]].map(|[x, y]| {
            Vertex {
                position: inv
                    .transform_point(Vec3::new(x as f32 / 32.0 - 1.0, 1.0 - y as f32 / 32.0, z))
                    .unwrap(),
                normal: Vec3::new(0.0, 0.0, 1.0),
                uv: [(x as f32 - 16.0) / 32.0, (y as f32 - 16.0) / 32.0],
            }
        }));
        indices.extend([0, 1, 2, 0, 2, 3].map(|v| v + i));
        let [tx, ty, tz] = c.tangent;
        let hand = if c.alternate_hand && t >= 32 {
            -c.hand
        } else {
            c.hand
        };
        if c.vary_basis {
            for (j, factor) in [1.0, 1.25, 1.5, 1.25].into_iter().enumerate() {
                vertices[i as usize + j].normal = Vec3::new(0.0, 0.0, [1.0, 2.0, 1.25, 1.5][j]);
                tangents.push([tx * factor, ty * factor, tz * factor, hand]);
            }
        } else {
            tangents.extend([[tx, ty, tz, hand]; 4]);
        }
    }
    let primary: Vec<_> = vertices.iter().map(|v| v.uv).collect();
    let mut m = MeshData::from_vertices(vertices, indices)
        .unwrap()
        .with_tangents(tangents)
        .unwrap();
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
        .add_root(Node::new("R95 authored tangent chart"))
        .unwrap();
    f.draws.push(
        Draw::new(n, m, mat, model)
            .unwrap()
            .with_shadows(NO_SHADOWS)
            .with_layer_mask(layer),
    );
}
// Compute independently from literal RG8 lattice and original authored
// rotation, using no proposed API, map sampler or CPU anisotropy implementation.
// Existing scalar material/ordinary renderer is the actual reference.
fn baked_parameters(c: Case, texel: Pixel) -> (f32, f32) {
    let [r, g, b, _] = texel;
    let strength = (f64::from(c.strength) * f64::from(b) / 255.0) as f32;
    let x = 2.0 * f64::from(r) - 255.0;
    let y = 2.0 * f64::from(g) - 255.0;
    (strength, (f64::from(c.rotation) + y.atan2(x)) as f32)
}
fn material(c: Case, mapped: Option<Pixel>) -> Arc<Material> {
    let (strength, rotation) = mapped.map_or((c.strength, c.rotation), |t| baked_parameters(c, t));
    Arc::new(Material {
        base_color: [RHO[0], RHO[1], RHO[2], 1.0],
        metallic: 1.0,
        roughness: 0.4,
        anisotropy: strength,
        anisotropy_rotation: rotation,
        shading_model: if c.physical {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    })
}
fn unlit(c: [f32; 3]) -> Arc<Material> {
    Arc::new(Material {
        base_color: [c[0], c[1], c[2], 1.0],
        unlit: true,
        ..Default::default()
    })
}
fn frame(c: Case, baked: bool) -> Frame {
    let mut f = neutral(false, c.lit);
    let mut s = Scene::new();
    if baked {
        for (i, &rect) in CELLS.iter().enumerate() {
            push(
                &mut s,
                &mut f,
                mesh(c, &[rect], -2.0),
                material(c, Some(c.texels[c.baked_order[i]])),
                c.model,
                u32::MAX,
            );
        }
    } else {
        push(
            &mut s,
            &mut f,
            mesh(c, &CELLS, -2.0),
            material(c, None),
            c.model,
            u32::MAX,
        );
    }
    if c.occluder {
        push(
            &mut s,
            &mut f,
            mesh(BASE, &[[16, 16, 48, 32]], -1.5),
            unlit([1.0, 0.0, 1.0]),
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
    if std::env::var_os("TRIA_R95_ANISOTROPY_MAPS_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R95_ADAPTER mode={mode} samples={samples} info={a:?}");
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
        "R95_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={} max_dimension={}",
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
        label: Some("R95 caller color target"),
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
                label: Some("R95 complete color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R95_ANISOTROPY_MAPS_EVIDENCE") {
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
    let mut f = neutral(false, false);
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
    println!("R95_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true");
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
fn observe_chart(r: &mut Renderer, mode: &str, c: Case, route: Option<Route>) {
    let f = frame(c, false);
    let t = color_target(r, DIM);
    let src = make_source(c);
    let q = request(c, &src, 0);
    let (o, s) = ordinary(r, &f, &t);
    raw(mode, c.name, "ordinary", &o);
    let (o2, s2) = ordinary(r, &f, &t);
    raw(mode, c.name, "ordinary-repeat", &o2);
    let (b, _) = ordinary(r, &frame(c, true), &t);
    raw(mode, c.name, "baked", &b);
    assert_eq!(o, o2);
    assert_eq!(work(s), work(s2));
    assert_eq!(
        work(s),
        if c.occluder {
            (2, 2, 10, 0)
        } else {
            (1, 1, 8, 0)
        }
    );
    let a0 = whole(&o, &CELLS);
    let b0 = whole(&b, &CELLS);
    assert_eq!(changes(&o, &b), c.gap, "{}", c.name);
    if c.occluder {
        assert_eq!(&a0[..2], &[MAGENTA; 2]);
        assert_eq!(&b0[..2], &[MAGENTA; 2]);
    }
    if c.name == "primary" {
        for (i, a) in b0.iter().enumerate() {
            for v in &b0[i + 1..] {
                assert_ne!(a, v);
            }
        }
        assert!(b0[0][0] > b0[2][0] && b0[2][0] > b0[3][0] && b0[3][0] > b0[1][0]);
    }
    if matches!(c.name, "unit-lattice" | "opposite-axis") {
        assert_eq!(b0[0], b0[2]);
        assert_eq!(b0[1], b0[3]);
        assert!(b0[0][0] > b0[1][0] + 80 && b0[0][1] > b0[1][1] + 65 && b0[0][2] > b0[1][2] + 45);
    }
    if !c.lit {
        assert_eq!(b0, vec![BLACK; 4]);
    } else if !c.occluder {
        assert!(
            b0.iter()
                .all(|v| v[0] > v[1] && v[1] > v[2] && v[2] > 0 && v[3] == 255)
        );
    }
    if let Some(call) = route {
        let st = call(r, &f, &t, &[q]).unwrap();
        let got = read(r, &t);
        raw(mode, c.name, "mapped", &got);
        let st2 = call(r, &f, &t, &[q]).unwrap();
        let again = read(r, &t);
        raw(mode, c.name, "mapped-repeat", &again);
        assert_eq!(got, b, "{} mapped exact scalar-baked", c.name);
        assert_eq!(again, b);
        assert_eq!(work(st), work(s));
        assert_eq!(work(st2), work(s));
        assert_eq!(st2.texture_uploads, 0);
    }
    println!(
        "R95_CHART mode={mode} name={} gap={} actual_mapped={}",
        c.name,
        c.gap,
        route.is_some()
    );
}
const GROUP: Rect = [8, 16, 20, 48];
fn group_frame(baked: bool, cap: bool) -> Frame {
    let mut f = neutral(false, true);
    let mut s = Scene::new();
    let m = mesh(BASE, &[GROUP], -2.0);
    let mat = material(BASE, None);
    if !baked {
        push(&mut s, &mut f, m.clone(), mat.clone(), Mat4::IDENTITY, 0);
    }
    for i in 0..4 {
        let model = Mat4::from_translation(Vec3::new(i as f32 * 14.0 / 32.0, 0.0, 0.0));
        let p = if cap {
            match i {
                0 | 1 => Some(DIRECTIONS[0]),
                _ => None,
            }
        } else {
            match i {
                0 => Some(DIRECTIONS[0]),
                2 => Some(DIRECTIONS[1]),
                3 => Some(DIRECTIONS[3]),
                _ => None,
            }
        };
        let chosen = if baked {
            material(
                Case {
                    physical: i != 2,
                    ..BASE
                },
                p,
            )
        } else if i == 2 {
            material(
                Case {
                    physical: false,
                    ..BASE
                },
                None,
            )
        } else {
            mat.clone()
        };
        push(&mut s, &mut f, m.clone(), chosen, model, u32::MAX);
    }
    f.validate().unwrap();
    f
}
fn observe_group(r: &mut Renderer, mode: &str, cap: bool, route: Option<Route>) {
    let name = if cap {
        "shared-source-cap"
    } else {
        "group-original-ordinals"
    };
    let f = group_frame(false, cap);
    let t = color_target(r, DIM);
    let src = if cap {
        Arc::new(
            Texture::new(2048, 2048, vec![255; 16 * 1024 * 1024])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        )
    } else {
        make_source(BASE)
    };
    let q = |i, xy| Request {
        draw_index: i,
        source: &src,
        uv: CpuAnisotropyMapUv::Primary,
        transform: TextureTransform {
            scale: [0.0; 2],
            offset: xy,
            rotation: 0.0,
        },
    };
    let qs = if cap {
        vec![q(2, [0.75, 0.75]), q(1, [0.25, 0.25])]
    } else {
        vec![q(4, [0.75, 0.75]), q(1, [0.25, 0.25]), q(3, [0.75, 0.25])]
    };
    assert!(qs.iter().all(|q| Arc::ptr_eq(q.source, &src)));
    if cap {
        assert_eq!(src.rgba().len(), 16 * 1024 * 1024);
    }
    let (a, s) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let (ar, _) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &ar);
    assert_eq!(a, ar);
    let b = read_after_ordinary(r, &group_frame(true, cap), &t);
    raw(mode, name, "baked", &b);
    let rects: [Rect; 4] = std::array::from_fn(|i| [8 + 14 * i as u32, 16, 20 + 14 * i as u32, 48]);
    whole(&a, &rects);
    whole(&b, &rects);
    assert_eq!(work(s), (4, 1, 8, 0));
    assert_eq!(changes(&a, &b), if cap { 768 } else { 1152 });
    if let Some(call) = route {
        let first = call(r, &f, &t, &qs).unwrap();
        let got = read(r, &t);
        raw(mode, name, "mapped", &got);
        let repeat = call(r, &f, &t, &qs).unwrap();
        let got2 = read(r, &t);
        raw(mode, name, "mapped-repeat", &got2);
        let mut rev = qs.clone();
        rev.reverse();
        let reversed = call(r, &f, &t, &rev).unwrap();
        let got3 = read(r, &t);
        raw(mode, name, "mapped-reversed", &got3);
        assert_eq!(got, b);
        assert_eq!(got2, b);
        assert_eq!(got3, b);
        assert_eq!(work(first), (4, if cap { 3 } else { 4 }, 8, 0));
        assert_eq!(work(first), work(repeat));
        assert_eq!(work(first), work(reversed));
        assert_eq!(
            (
                first.texture_uploads,
                repeat.texture_uploads,
                reversed.texture_uploads
            ),
            (1, 0, 0)
        );
    }
    println!(
        "R95_GROUP mode={mode} name={name} gap={} actual_mapped={} same_arc=true logical_bytes={} uploads={}",
        if cap { 768 } else { 1152 },
        route.is_some(),
        src.rgba().len(),
        if route.is_some() {
            "1,0,0"
        } else {
            "not-called"
        }
    );
}
fn constant(texel: Pixel) -> Case {
    Case {
        texels: [texel; 4],
        ..BASE
    }
}
fn lifecycle(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let a = constant(DIRECTIONS[0]);
    let b = constant(DIRECTIONS[1]);
    let sa = make_source(a);
    let sb = make_source(b);
    let f = frame(BASE, false);
    let t = color_target(r, DIM);
    let old = read_after_ordinary(r, &f, &t);
    raw(mode, "life", "ordinary", &old);
    let aa = read_after_ordinary(r, &frame(a, true), &t);
    raw(mode, "life", "a-baked", &aa);
    let bb = read_after_ordinary(r, &frame(b, true), &t);
    raw(mode, "life", "b-baked", &bb);
    assert_eq!(changes(&old, &aa), 1024);
    assert_eq!(changes(&old, &bb), 1024);
    assert_eq!(changes(&aa, &bb), 1024);
    if let Some(call) = route {
        for (role, src, expect) in [
            ("a-mapped", &sa, &aa),
            ("b-mapped", &sb, &bb),
            ("a-returned", &sa, &aa),
        ] {
            call(r, &f, &t, &[request(BASE, src, 0)]).unwrap();
            let got = read(r, &t);
            raw(mode, "life", role, &got);
            assert_eq!(&got, expect);
        }
    }
    let interlude = read_after_ordinary(r, &f, &t);
    raw(mode, "life", "ordinary-interlude", &interlude);
    assert_eq!(interlude, old);
    r.clear_cache();
    let clear = read_after_ordinary(r, &f, &t);
    raw(mode, "life", "ordinary-after-clear", &clear);
    assert_eq!(clear, old);
    if let Some(call) = route {
        call(r, &f, &t, &[request(BASE, &sa, 0)]).unwrap();
        let got = read(r, &t);
        raw(mode, "life", "a-after-clear", &got);
        assert_eq!(got, aa);
    }
    let resized = color_target(r, [65, 33]);
    let ro = read_after_ordinary(r, &f, &resized);
    raw(mode, "life", "resize-ordinary", &ro);
    let rb = read_after_ordinary(r, &frame(a, true), &resized);
    raw(mode, "life", "resize-baked", &rb);
    assert_ne!(ro, rb);
    assert_eq!(pixel(&ro, [65, 33], 24, 12), pixel(&old, DIM, 24, 24));
    assert_eq!(pixel(&rb, [65, 33], 24, 12), pixel(&aa, DIM, 24, 24));
    assert_eq!(pixel(&ro, [65, 33], 0, 0), BLACK);
    assert_eq!(pixel(&rb, [65, 33], 64, 32), BLACK);
    if let Some(call) = route {
        call(r, &f, &resized, &[request(BASE, &sa, 0)]).unwrap();
        let got = read(r, &resized);
        raw(mode, "life", "resize-mapped", &got);
        assert_eq!(got, rb);
    }
    let ret = read_after_ordinary(r, &f, &t);
    raw(mode, "life", "resize-return", &ret);
    assert_eq!(ret, old);
    println!(
        "R95_LIFECYCLE mode={mode} actual_mapped={} aba=true clear=true resize=65x33 exact=true",
        route.is_some()
    );
}
fn empty_control(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let c = Case {
        strength: 0.0,
        ..BASE
    };
    let mut f = frame(c, false);
    if mode == "tier1" {
        Arc::make_mut(&mut f.draws[0].material).unlit = true;
    }
    let t = color_target(r, DIM);
    let (a, s) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary", &a);
    let (b, _) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary-repeat", &b);
    assert_eq!(a, b);
    assert_ne!(center(&a, CELLS[0]), BLACK);
    if let Some(call) = route {
        let st = call(r, &f, &t, &[]).unwrap();
        let got = read(r, &t);
        raw(mode, "empty", "delegated", &got);
        assert_eq!(got, a);
        assert_eq!(work(s), work(st));
    }
    println!(
        "R95_EMPTY mode={mode} actual_empty={} ordinary_exact=true",
        route.is_some()
    );
}
const DENIALS: [&str; 56] = [
    "ordinal",
    "duplicate",
    "hidden",
    "empty-draw",
    "source-srgb",
    "source-filter",
    "source-stored-mips",
    "source-cpu-mips",
    "source-compressed",
    "source-size",
    "zero-invalid-source",
    "missing-chart",
    "transform-nan",
    "transform-bound",
    "ordinary-dummy-transform",
    "primary-domain",
    "basis-missing",
    "zero-tangent",
    "zero-hand",
    "nonunit-hand",
    "mixed-hand",
    "parallel-tangent",
    "cancel-tangent",
    "cancel-normal",
    "tiny-normal",
    "tiny-world-tangent",
    "zero-strength-invalid-basis",
    "negative-model",
    "near-cancel-model",
    "rotation-bound",
    "blend",
    "mask",
    "selected",
    "unlit-selected",
    "caster",
    "posed",
    "competing-lobe",
    "normal-map",
    "legacy-ior",
    "ambient",
    "ibl",
    "bloom",
    "jitter",
    "perspective-camera",
    "request-budget",
    "unique-budget",
    "target-budget",
    "wrong-format",
    "missing-render-usage",
    "array-target",
    "mip-target",
    "invalid-frame",
    "hidden-unbound-selected",
    "late-invalid-source",
    "late-invalid-draw",
    "consumed-backend",
];

fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R95 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
fn edit_basis(f: &mut Frame, mode: &str) {
    let m = &f.draws[0].mesh;
    let mut vertices = m.vertices().to_vec();
    let mut tangents = m.tangents().unwrap().to_vec();
    match mode {
        "zero-tangent" => tangents[0] = [0.0, 0.0, 0.0, 1.0],
        "zero-hand" => tangents[0][3] = 0.0,
        "nonunit-hand" => tangents[0][3] = 0.5,
        "mixed-hand" => tangents[0][3] = -1.0,
        "parallel-tangent" => tangents[0] = [0.0, 0.0, 1.0, 1.0],
        "cancel-tangent" => tangents[1] = [-1.0, 0.0, 0.0, 1.0],
        "cancel-normal" => vertices[1].normal = Vec3::new(0.0, 0.0, -1.0),
        "tiny-normal" => vertices[0].normal = Vec3::new(0.0, 0.0, 1.0 / 16_777_216.0),
        "basis-missing" | "zero-strength-invalid-basis" => {}
        _ => unreachable!(),
    }
    let mut mesh = MeshData::from_vertices(vertices, m.indices().to_vec()).unwrap();
    if !matches!(mode, "basis-missing" | "zero-strength-invalid-basis") {
        mesh.set_tangents(Some(tangents)).unwrap();
    }
    f.draws[0].mesh = Arc::new(mesh);
}
fn observe_denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    let good = make_source(BASE);
    let srgb = Arc::new(good.as_ref().clone().with_color_space(ColorSpace::Srgb));
    let filtered = Arc::new(good.as_ref().clone().with_filter(TextureFilter::Linear));
    let mips = Arc::new(good.as_ref().clone().with_mipmaps());
    let cpu_mips = Arc::new(good.as_ref().clone().with_cpu_mip_sampling(true));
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
        .with_color_space(ColorSpace::Linear)
        .with_filter(TextureFilter::Nearest),
    );
    let zero = make_source(Case {
        texels: ZERO_BLUE,
        ..BASE
    });
    assert_eq!(good.mip_levels(), 1);
    assert!(mips.mip_levels() > 1 && compressed.compressed_data().is_some());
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
    let over = (name == "source-size").then(|| {
        let width = r
            .device()
            .limits()
            .max_texture_dimension_2d
            .checked_add(1)
            .unwrap();
        assert!(u64::from(width) * 4 <= 16 * 1024 * 1024);
        Arc::new(
            Texture::new(width, 1, vec![255; width as usize * 4])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        )
    });
    let mut f = frame(BASE, false);
    let mut q = request(BASE, &good, 0);
    let mut size = DIM;
    let mut format = FORMAT;
    let mut renderable = true;
    let mut layers = 1;
    let mut mip_count = 1;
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
        "source-srgb" => {
            q.source = &srgb;
            err("UnsupportedSource", Some(0))
        }
        "source-filter" => {
            q.source = &filtered;
            err("UnsupportedSource", Some(0))
        }
        "source-stored-mips" => {
            q.source = &mips;
            err("UnsupportedSource", Some(0))
        }
        "source-cpu-mips" => {
            q.source = &cpu_mips;
            err("UnsupportedSource", Some(0))
        }
        "source-compressed" => {
            q.source = &compressed;
            err("UnsupportedSource", Some(0))
        }
        "source-size" => {
            q.source = over.as_ref().unwrap();
            assert_eq!(
                q.source.width(),
                r.device().limits().max_texture_dimension_2d + 1
            );
            err("Size", None)
        }
        "zero-invalid-source" => {
            Arc::make_mut(&mut f.draws[0].material).anisotropy = 0.0;
            q.source = &srgb;
            err("UnsupportedSource", Some(0))
        }
        "missing-chart" => {
            q.uv = CpuAnisotropyMapUv::Complementary;
            err("MissingSecondaryUv", Some(0))
        }
        "transform-nan" => {
            q.transform.rotation = f32::NAN;
            err("InvalidTransform", Some(0))
        }
        "transform-bound" => {
            q.transform.scale[0] = f32::MAX;
            err("InvalidTransform", Some(0))
        }
        "ordinary-dummy-transform" => {
            Arc::make_mut(&mut f.draws[0].material).base_color_uv.scale[0] = f32::MAX;
            err("UnsupportedSurface", Some(0))
        }
        "primary-domain" => {
            let m = &f.draws[0].mesh;
            let mut v = m.vertices().to_vec();
            for vv in &mut v {
                vv.uv = [f32::MAX, 0.25];
            }
            f.draws[0].mesh = Arc::new(
                MeshData::from_vertices(v, m.indices().to_vec())
                    .unwrap()
                    .with_tangents(m.tangents().unwrap().to_vec())
                    .unwrap(),
            );
            err("UnsupportedSurface", Some(0))
        }
        "basis-missing" | "zero-tangent" | "zero-hand" | "nonunit-hand" | "mixed-hand"
        | "parallel-tangent" | "cancel-tangent" | "cancel-normal" | "tiny-normal" => {
            edit_basis(&mut f, name);
            err("InvalidTangentBasis", Some(0))
        }
        "tiny-world-tangent" => {
            f.draws[0]
                .set_model(Mat4::from_scale(Vec3::new(0.25, 1.0, 1.0)))
                .unwrap();
            err("InvalidTangentBasis", Some(0))
        }
        "zero-strength-invalid-basis" => {
            edit_basis(&mut f, name);
            Arc::make_mut(&mut f.draws[0].material).anisotropy = 0.0;
            q.source = &zero;
            err("InvalidTangentBasis", Some(0))
        }
        "negative-model" => {
            f.draws[0]
                .set_model(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0)))
                .unwrap();
            err("UnsupportedSurface", Some(0))
        }
        "near-cancel-model" => {
            // Positive finite f64 determinant 2^-20, deliberately below
            // the six-triple f32 uncertainty margin. Ordinary Frame valid.
            let model = Mat4::from_cols([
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
            assert!(model.inverse().is_some());
            f.draws[0].set_model(model).unwrap();
            err("UnsupportedSurface", Some(0))
        }
        "rotation-bound" => {
            Arc::make_mut(&mut f.draws[0].material).anisotropy_rotation = f32::MAX;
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
        "selected" => {
            f.draws[0].selected = true;
            err("UnsupportedSurface", Some(0))
        }
        "unlit-selected" => {
            Arc::make_mut(&mut f.draws[0].material).unlit = true;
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
            Arc::make_mut(&mut f.draws[0].material).normal_texture = Some(good.clone());
            err("UnsupportedSurface", Some(0))
        }
        "legacy-ior" => {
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
        "bloom" => {
            f.post_process.bloom_enabled = true;
            err("UnsupportedProfile", None)
        }
        "jitter" => {
            f.apply_subpixel_jitter([0.125, 0.0]).unwrap();
            err("UnsupportedProfile", None)
        }
        "perspective-camera" => {
            let mut p = neutral(true, true);
            p.draws = f.draws;
            f = p;
            err("UnsupportedProfile", None)
        }
        "request-budget" | "unique-budget" => err("ResourceBudget", None),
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
            mip_count = 2;
            err("InvalidTarget", None)
        }
        "invalid-frame" => {
            f.clear[0] = f32::NAN;
            err("Frame", None)
        }
        "hidden-unbound-selected" => {
            f = group_frame(false, false);
            f.draws[0].selected = true;
            q.draw_index = 1;
            err("UnsupportedSurface", Some(0))
        }
        "late-invalid-source" => err("UnsupportedSource", Some(3)),
        "late-invalid-draw" => err("InvalidDraw", Some(usize::MAX)),
        "consumed-backend" => err("Backend", None),
        "tier1" => err("UnsupportedTier", None),
        _ => unreachable!(),
    };
    let qs = match name {
        "duplicate" => vec![q, q],
        "request-budget" => vec![q; 257],
        "unique-budget" => {
            f.draws.push(f.draws[0].clone());
            q.source = large.as_ref().unwrap();
            assert_eq!(q.source.rgba().len(), 16 * 1024 * 1024);
            assert_eq!(tiny.rgba().len(), 4);
            let mut r = q;
            r.draw_index = 1;
            r.source = &tiny;
            vec![q, r]
        }
        "late-invalid-source" => {
            f = group_frame(false, false);
            q.draw_index = 1;
            let mut r = q;
            r.draw_index = 3;
            r.source = &filtered;
            vec![q, r]
        }
        "late-invalid-draw" => {
            let mut r = q;
            r.draw_index = usize::MAX;
            vec![q, r]
        }
        _ => vec![q],
    };
    assert_eq!(
        f.validate().is_err(),
        name == "invalid-frame",
        "{name} portable frame"
    );
    let t = target(r, size, format, renderable, layers, mip_count);
    let expected_bytes = seed(r, &t);
    let before = read(r, &t);
    raw(mode, name, "deny-before", &before);
    assert_eq!(before, expected_bytes);
    if name == "consumed-backend" {
        real_fault(r);
        println!("R95_BACKEND mode={mode} real_callback=true consumed_once=true");
    }
    let observed = route.map(|call| call(r, &f, &t, &qs).unwrap_err());
    let after = read(r, &t);
    raw(mode, name, "deny-after", &after);
    assert_eq!(after, before);
    if let Some(e) = observed {
        assert_eq!(e, expected, "{mode} {name}");
    }
    let ordinal = expected
        .ordinal
        .map_or_else(|| "none".to_string(), |i| i.to_string());
    println!(
        "R95_DENIAL mode={mode} name={name} expected={} ordinal={ordinal} observed={} bytes={} unchanged=true",
        expected.kind,
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}
fn msaa_denial(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R95 actual MSAA color rejection"),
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
    let f = frame(BASE, false);
    let src = make_source(BASE);
    let q = [request(BASE, &src, 0)];
    let observed = route.map(|call| call(r, &f, &t, &q).unwrap_err());
    resolve(r, wgpu::LoadOp::Load);
    let after = read(r, &resolved);
    raw(mode, "msaa-target", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = observed {
        assert_eq!(e, err("InvalidTarget", None));
    }
    println!(
        "R95_DENIAL mode={mode} name=msaa-target expected=InvalidTarget ordinal=none observed={} bytes={} unchanged=true",
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}

fn recovery(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let f = frame(BASE, false);
    let t = color_target(r, DIM);
    let src = make_source(BASE);
    // Immediate retry: no explicit clear after the consumed backend denial.
    if let Some(call) = route {
        call(r, &f, &t, &[request(BASE, &src, 0)]).unwrap();
        let g = read(r, &t);
        raw(mode, "recovery", "mapped", &g);
        let b = read_after_ordinary(r, &frame(BASE, true), &t);
        raw(mode, "recovery", "baked", &b);
        assert_eq!(g, b);
    } else {
        let b = read_after_ordinary(r, &frame(BASE, true), &t);
        raw(mode, "recovery", "baked", &b);
    }
    let o = read_after_ordinary(r, &f, &t);
    raw(mode, "recovery", "ordinary", &o);
    println!(
        "R95_RECOVERY mode={mode} actual_mapped={} no_clear=true",
        route.is_some()
    );
}
/// Run exactly the same frozen native host fixture in old and desired workers.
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
        empty_control(&mut r, mode, route);
        msaa_denial(&mut r, mode, route);
        for name in DENIALS {
            observe_denial(&mut r, mode, name, route);
        }
        recovery(&mut r, mode, route);
        println!(
            "R95_PROFILE mode={mode} actual_mapped={} charts=22 intended=19 healthy=3 groups=2 denials=57",
            route.is_some()
        );
    }
    let mut r = renderer("tier1", 1, true);
    empty_control(&mut r, "tier1", route);
    observe_denial(&mut r, "tier1", "tier1", route);
    println!(
        "R95_TERMINAL actual_mapped={} charts=44 intended=38 healthy=6 groups=4 denials=115",
        route.is_some()
    );
}

//! R99 native vertex displacement: test-owned inputs and independent
//! position-only baked references. No dependency on the future GPU API.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuDisplacementMapUv,
    CpuDrawDisplacementMap, DirectionalLight, Draw, Fog, Frame, IblData, Material, NodeShadows,
    PointLight, ShadingModel, SoftwareFramebuffer, Texture, TextureFilter, TextureTransform,
    ToneMapMode,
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
const RED: Pixel = [255, 0, 0, 255];
const BLUE: Pixel = [0, 0, 255, 255];
const CYAN: Pixel = [0, 255, 255, 255];
const PBR: Pixel = [101, 164, 214, 255];
const PANEL: Rect = [16, 16, 32, 48];
const NO_SHADOWS: NodeShadows = NodeShadows {
    cast: false,
    receive: false,
};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Chart {
    Primary,
    Complementary,
}
#[derive(Clone, Debug)]
pub struct Request {
    pub draw_index: usize,
    pub source: Arc<Texture>,
    pub chart: Chart,
    pub transform: TextureTransform,
    pub scale: f32,
    pub bias: f32,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Denial {
    pub kind: &'static str,
    pub ordinal: Option<usize>,
    pub element: Option<usize>,
}
type Route = fn(&mut Renderer, &Frame, &wgpu::Texture, &[Request]) -> Result<Stats, Denial>;
fn err(kind: &'static str, ordinal: Option<usize>, element: Option<usize>) -> Denial {
    Denial {
        kind,
        ordinal,
        element,
    }
}
fn surface(i: usize) -> Denial {
    err("UnsupportedSurface", Some(i), None)
}
fn position(i: usize, v: usize) -> Denial {
    err("InvalidPosition", Some(i), Some(v))
}
fn normal(i: usize, v: usize) -> Denial {
    err("InvalidNormal", Some(i), Some(v))
}
#[derive(Clone, Copy)]
enum Camera {
    Ortho,
    Rotated,
    Odd,
    Perspective,
}
fn camera(c: Camera) -> (Mat4, Mat4, Vec3) {
    let w = match c {
        Camera::Rotated => Mat4::from_cols([
            0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 2.0, 1.0, 3.0, 1.0,
        ]),
        _ => Mat4::IDENTITY,
    };
    let p = match c {
        Camera::Odd => Mat4::orthographic_rh_zo(-1.0, 1.03125, -0.5, 0.53125, 0.5, 8.0).unwrap(),
        Camera::Perspective => {
            Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, 0.5, 8.0).unwrap()
        }
        _ => Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.5, 8.0).unwrap(),
    };
    (w, p, w.transform_point(Vec3::ZERO).unwrap())
}
fn neutral(c: Camera, lit: bool) -> Frame {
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
    f.layer_mask = 1;
    if lit {
        f.lights.directionals.push(DirectionalLight {
            direction: w.transform_vector(Vec3::Z),
            color: [1.0; 3],
            intensity: std::f32::consts::PI,
        });
    }
    f
}
fn push(
    s: &mut Scene,
    f: &mut Frame,
    mesh: Arc<MeshData>,
    mat: Arc<Material>,
    model: Mat4,
    layer: u32,
) {
    let n = s.add_root(Node::new("R99 displacement panel")).unwrap();
    f.draws.push(
        Draw::new(n, mesh, mat, model)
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
fn linear(width: u32, height: u32, pixels: Vec<u8>) -> Arc<Texture> {
    Arc::new(
        Texture::new(width, height, pixels)
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}
fn solid(red: u8) -> Arc<Texture> {
    linear(2, 2, [red, 0, 0, 255].repeat(4))
}
fn req(i: usize, source: &Arc<Texture>, scale: f32, bias: f32) -> Request {
    Request {
        draw_index: i,
        source: Arc::clone(source),
        chart: Chart::Primary,
        transform: TextureTransform::default(),
        scale,
        bias,
    }
}
const UVS: [[f32; 2]; 4] = [[0.25, 0.25], [0.75, 0.25], [0.75, 0.75], [0.25, 0.75]];
fn quad(
    c: Camera,
    rect: Rect,
    depth: f32,
    model: Mat4,
    authored: Vec3,
    auxiliary: &str,
    vertex: bool,
) -> Arc<MeshData> {
    let [l, t, r, b] = rect;
    let w = camera(c).0;
    let inv = model.inverse().unwrap();
    let v = [[l, b], [r, b], [r, t], [l, t]]
        .into_iter()
        .zip(UVS)
        .map(|([x, y], uv)| Vertex {
            position: inv
                .transform_point(
                    w.transform_point(Vec3::new(
                        x as f32 / 32.0 - 1.0,
                        1.0 - y as f32 / 32.0,
                        -depth,
                    ))
                    .unwrap(),
                )
                .unwrap(),
            normal: authored,
            uv,
        })
        .collect();
    let mut m = MeshData::from_vertices(v, vec![0, 1, 2, 0, 2, 3])
        .unwrap()
        .with_tangents(vec![[0.0, 1.0, 0.0, 1.0]; 4])
        .unwrap();
    if matches!(auxiliary, "complementary" | "decoy") {
        m.set_uv1(Some(UVS.map(|[u, v]| [1.0 - u, v]).to_vec()))
            .unwrap();
    } else if auxiliary == "retained-uv0" {
        m.set_uv1(Some(UVS.to_vec())).unwrap();
        m.set_source_uv0(Some(UVS.map(|[u, v]| [1.0 - u, v]).to_vec()))
            .unwrap();
    }
    if vertex {
        m.set_colors(Some(vec![[0.0, 1.0, 1.0, 1.0]; 4])).unwrap();
    }
    Arc::new(m)
}
// Bake only positions with literal dyadic distances. Retain every authored
// stream and the original indices, even the nonunit authored normals.
fn shifted(mesh: &MeshData, axis: Vec3, distance: &[f32]) -> Arc<MeshData> {
    assert_eq!(mesh.vertices().len(), distance.len());
    let v = mesh
        .vertices()
        .iter()
        .zip(distance)
        .map(|(v, &d)| {
            let mut out = *v;
            let step = axis * d;
            if step.x != 0.0 {
                out.position.x += step.x;
            }
            if step.y != 0.0 {
                out.position.y += step.y;
            }
            if step.z != 0.0 {
                out.position.z += step.z;
            }
            out
        })
        .collect();
    let mut m = MeshData::from_vertices(v, mesh.indices().to_vec()).unwrap();
    m.set_tangents(mesh.tangents().map(<[_]>::to_vec)).unwrap();
    m.set_uv1(mesh.uv1().map(<[_]>::to_vec)).unwrap();
    m.set_source_uv0(mesh.source_uv0().map(<[_]>::to_vec))
        .unwrap();
    m.set_colors(mesh.colors().map(<[_]>::to_vec)).unwrap();
    assert_eq!(mesh.indices(), m.indices());
    assert_eq!(mesh.tangents(), m.tangents());
    assert_eq!(mesh.uv1(), m.uv1());
    assert_eq!(mesh.source_uv0(), m.source_uv0());
    assert_eq!(mesh.colors(), m.colors());
    for (a, b) in mesh.vertices().iter().zip(m.vertices()) {
        assert_eq!(
            a.normal.to_array().map(f32::to_bits),
            b.normal.to_array().map(f32::to_bits)
        );
        assert_eq!(a.uv.map(f32::to_bits), b.uv.map(f32::to_bits));
    }
    Arc::new(m)
}
const CHARTS: [(&str, usize); 22] = [
    ("positive", 512),
    ("negative", 512),
    ("bias", 256),
    ("stretch", 256),
    ("intermediate", 768),
    ("decoy", 256),
    ("complementary", 256),
    ("retained-uv0", 256),
    ("repeat", 256),
    ("mirror", 256),
    ("quarter", 256),
    ("zero-factor", 0),
    ("zero-red", 0),
    ("negative-normal", 512),
    ("nonuniform", 512),
    ("rotated", 512),
    ("vertex-color", 512),
    ("depth-front", 512),
    ("depth-reverse", 512),
    ("depth-negative", 512),
    ("textured-standard", 512),
    ("source-alias", 512),
];
struct ChartCase {
    f: Frame,
    baked: Frame,
    q: Request,
    distances: [f32; 4],
    axis: Vec3,
}
fn chart(name: &str) -> ChartCase {
    let c = if name == "rotated" {
        Camera::Rotated
    } else {
        Camera::Ortho
    };
    let model = if name == "nonuniform" {
        Mat4::from_scale(Vec3::new(2.0, 1.0, 1.0))
    } else {
        Mat4::IDENTITY
    };
    let depth_case = matches!(
        name,
        "depth-front" | "depth-reverse" | "depth-negative" | "textured-standard"
    );
    let axis = if depth_case {
        Vec3::Z
    } else if name == "negative-normal" {
        -Vec3::X
    } else {
        camera(c).0.transform_vector(Vec3::X)
    };
    let depth = if name == "depth-negative" { 2.0 } else { 3.0 };
    let (reds, scale, bias, distances) = match name {
        "negative" => ([255; 4], -0.25, 0.0, [-0.25; 4]),
        "bias" => ([0; 4], 0.0, -0.125, [-0.125; 4]),
        "stretch" | "decoy" => ([0, 255, 0, 255], 0.25, 0.0, [0.0, 0.25, 0.25, 0.0]),
        "intermediate" => ([85, 170, 85, 170], 0.75, 0.0, [0.25, 0.5, 0.5, 0.25]),
        "complementary" | "retained-uv0" | "repeat" | "mirror" => {
            ([0, 255, 0, 255], 0.25, 0.0, [0.25, 0.0, 0.0, 0.25])
        }
        "quarter" => ([0, 0, 255, 255], 0.25, 0.0, [0.0, 0.25, 0.25, 0.0]),
        "zero-factor" => ([255; 4], -0.0, 0.0, [0.0; 4]),
        "zero-red" => ([0; 4], 0.25, 0.0, [0.0; 4]),
        "nonuniform" => ([255; 4], 0.125, 0.0, [0.125; 4]),
        "depth-front" | "depth-reverse" | "textured-standard" => ([255; 4], 1.0, 0.0, [1.0; 4]),
        "depth-negative" => ([255; 4], -1.0, 0.0, [-1.0; 4]),
        _ => ([255; 4], 0.25, 0.0, [0.25; 4]),
    };
    let source = if name == "source-alias" {
        solid(255)
    } else {
        let bytes: Vec<_> = reds
            .into_iter()
            .enumerate()
            .flat_map(|(i, red)| {
                [
                    red,
                    [251, 5, 239, 13][i],
                    [9, 245, 17, 231][i],
                    [0, 63, 191, 255][i],
                ]
            })
            .collect();
        Arc::new(
            Texture::new(2, 2, bytes)
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(
                    match name {
                        "repeat" => AddressMode::Repeat,
                        "mirror" => AddressMode::MirrorRepeat,
                        _ => AddressMode::ClampToEdge,
                    },
                    AddressMode::ClampToEdge,
                )
                .with_secondary_uv(name == "decoy"),
        )
    };
    let mut q = req(
        if name == "depth-reverse" { 1 } else { 0 },
        &source,
        scale,
        bias,
    );
    if matches!(name, "complementary" | "retained-uv0") {
        q.chart = Chart::Complementary;
    }
    q.transform = match name {
        "repeat" => TextureTransform {
            offset: [0.5, 0.0],
            ..Default::default()
        },
        "mirror" => TextureTransform {
            offset: [1.0, 0.0],
            ..Default::default()
        },
        "quarter" => TextureTransform {
            rotation: std::f32::consts::FRAC_PI_2,
            offset: [1.0, 0.0],
            ..Default::default()
        },
        _ => TextureTransform::default(),
    };
    let mut f = neutral(c, name == "textured-standard");
    let mut sc = Scene::new();
    let mat = match name {
        "source-alias" => Arc::new(Material {
            base_color: [1.0; 4],
            unlit: true,
            texture: Some(Arc::clone(&source)),
            ..Default::default()
        }),
        "vertex-color" => unlit([1.0; 3]),
        "textured-standard" => Arc::new(Material {
            base_color: [1.0; 4],
            roughness: 1.0,
            metallic: 0.0,
            ior: 1.5,
            specular: 1.0,
            texture: Some(linear(2, 2, [32, 96, 176, 255].repeat(4))),
            ..Default::default()
        }),
        _ => unlit([1.0, 0.0, 0.0]),
    };
    let occluder = |s: &mut Scene, f: &mut Frame| {
        push(
            s,
            f,
            quad(c, PANEL, 2.5, Mat4::IDENTITY, Vec3::Z, "", false),
            unlit([0.0, 0.0, 1.0]),
            Mat4::IDENTITY,
            1,
        )
    };
    if name == "depth-reverse" {
        occluder(&mut sc, &mut f);
    }
    let original = quad(
        c,
        PANEL,
        depth,
        model,
        axis * 4.0,
        name,
        name == "vertex-color",
    );
    push(&mut sc, &mut f, Arc::clone(&original), mat, model, 1);
    if depth_case && name != "depth-reverse" {
        occluder(&mut sc, &mut f);
    }
    let mut baked = f.clone();
    baked.draws[q.draw_index].mesh = shifted(&original, axis, &distances);
    f.validate().unwrap();
    baked.validate().unwrap();
    ChartCase {
        f,
        baked,
        q,
        distances,
        axis,
    }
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
    if std::env::var_os("TRIA_R99_GPU_VERTEX_DISPLACEMENT_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R99_ADAPTER mode={mode} samples={samples} info={a:?}");
    let l = r.device().limits();
    if !tier1 {
        assert!(
            l.max_bind_groups >= 4
                && l.max_bindings_per_bind_group >= 13
                && l.max_sampled_textures_per_shader_stage >= 8
                && l.max_samplers_per_shader_stage >= 7
                && l.max_uniform_buffers_per_shader_stage >= 4
                && l.max_storage_buffers_per_shader_stage >= 4
                && l.max_uniform_buffer_binding_size >= 256
                && l.max_buffer_size >= 256
                && l.max_texture_dimension_2d >= 2049
        );
    }
    println!(
        "R99_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={} max_dimension={}",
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
        label: Some("R99 caller color target"),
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
                label: Some("R99 complete color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R99_GPU_VERTEX_DISPLACEMENT_EVIDENCE") {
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
fn work(s: Stats) -> (u32, u32, u64, u32) {
    (s.instances, s.color_draws, s.triangles, s.shadow_draws)
}

// A reference mismatch is fatal at the end, never a tolerance or a replacement
// for actual output. Continue independent charts only to capture full diagnostics.
// Route/atomic/geometry/typed/mapped==baked comparisons remain immediate hard asserts.
fn exact_image(
    failures: &mut Vec<String>,
    mode: &str,
    name: &str,
    role: &str,
    got: &[u8],
    want: &[u8],
) {
    assert_eq!(got.len(), want.len());
    if got != want {
        let first = got.iter().zip(want).position(|(a, b)| a != b).unwrap();
        let msg = format!(
            "R99_REFERENCE_MISMATCH mode={mode} name={name} role={role} first_byte={first} actual={} expected={} pixel_delta={}",
            got[first],
            want[first],
            changes(got, want)
        );
        println!("{msg}");
        failures.push(msg);
    }
}
fn paint(out: &mut [u8], size: Size, rect: Rect, color: Pixel) {
    let [l, t, r, b] = rect;
    for y in t..b {
        for x in l..r {
            let i = ((y * size[0] + x) * 4) as usize;
            out[i..i + 4].copy_from_slice(&color);
        }
    }
}
fn painted(size: Size, rects: &[(Rect, Pixel)]) -> Vec<u8> {
    let mut out = BLACK.repeat((size[0] * size[1]) as usize);
    for &(r, c) in rects {
        paint(&mut out, size, r, c);
    }
    out
}
fn chart_rect(name: &str, baked: bool) -> (Rect, Pixel) {
    if matches!(
        name,
        "depth-front" | "depth-reverse" | "depth-negative" | "textured-standard"
    ) {
        let p = match (name, baked) {
            ("depth-negative", false) => RED,
            ("depth-negative", true) => BLUE,
            ("textured-standard", true) => PBR,
            (_, true) => RED,
            _ => BLUE,
        };
        return (PANEL, p);
    }
    let p = if name == "vertex-color" { CYAN } else { RED };
    let rect = if !baked {
        PANEL
    } else {
        match name {
            "negative" | "negative-normal" => [8, 16, 24, 48],
            "bias" => [12, 16, 28, 48],
            "stretch" | "decoy" | "quarter" => [16, 16, 40, 48],
            "intermediate" => [24, 16, 48, 48],
            "complementary" | "retained-uv0" | "repeat" | "mirror" => [24, 16, 32, 48],
            "zero-factor" | "zero-red" => PANEL,
            _ => [24, 16, 40, 48],
        }
    };
    (rect, p)
}
fn expected_chart(name: &str, baked: bool) -> Vec<u8> {
    painted(DIM, &[chart_rect(name, baked)])
}
fn calibration(r: &mut Renderer, mode: &str, failures: &mut Vec<String>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    let cells = [
        ([8, 16, 20, 48], RED),
        ([20, 16, 32, 48], [0, 255, 0, 255]),
        ([32, 16, 44, 48], BLUE),
        ([44, 16, 56, 48], [255; 4]),
    ];
    for (rect, color) in cells {
        let mat = unlit([
            f32::from(color[0]) / 255.0,
            f32::from(color[1]) / 255.0,
            f32::from(color[2]) / 255.0,
        ]);
        push(
            &mut s,
            &mut f,
            quad(Camera::Ortho, rect, 3.0, Mat4::IDENTITY, Vec3::Z, "", false),
            mat,
            Mat4::IDENTITY,
            1,
        );
    }
    let t = color_target(r, DIM);
    let (a, _) = ordinary(r, &f, &t);
    let (b, _) = ordinary(r, &f, &t);
    raw(mode, "calibration", "ordinary", &a);
    raw(mode, "calibration", "ordinary-repeat", &b);
    assert_eq!(a, b);
    exact_image(
        failures,
        mode,
        "calibration",
        "ordinary",
        &a,
        &painted(DIM, &cells),
    );
    println!("R99_CALIBRATION mode={mode} extrema=true nonblank=true");
}
fn raw_extra(mode: &str, name: &str, role: &str, ext: &str, bytes: &[u8]) {
    if let Some(root) = std::env::var_os("TRIA_R99_GPU_VERTEX_DISPLACEMENT_EVIDENCE") {
        let dir = PathBuf::from(root).join(mode);
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join(format!("{name}-{role}.{ext}"));
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}
fn geometry(m: &MeshData) -> Vec<u8> {
    let mut out = Vec::new();
    fn word(o: &mut Vec<u8>, v: u32) {
        o.extend_from_slice(&v.to_le_bytes());
    }
    fn floats(o: &mut Vec<u8>, v: impl IntoIterator<Item = f32>) {
        for x in v {
            word(o, x.to_bits());
        }
    }
    fn stream<const N: usize>(o: &mut Vec<u8>, s: Option<&[[f32; N]]>) {
        word(o, s.map_or(0, |v| v.len() as u32));
        if let Some(s) = s {
            for &a in s {
                floats(o, a);
            }
        }
    }
    word(&mut out, m.vertices().len() as u32);
    for v in m.vertices() {
        floats(&mut out, v.position.to_array());
        floats(&mut out, v.normal.to_array());
        floats(&mut out, v.uv);
    }
    word(&mut out, m.indices().len() as u32);
    for &i in m.indices() {
        word(&mut out, i);
    }
    stream(&mut out, m.tangents());
    stream(&mut out, m.uv1());
    stream(&mut out, m.source_uv0());
    stream(&mut out, m.colors());
    out
}
const CPU_CASES: [&str; 8] = [
    "positive",
    "intermediate",
    "complementary",
    "retained-uv0",
    "quarter",
    "zero-factor",
    "nonuniform",
    "vertex-color",
];
fn cpu_witness(name: &str) {
    let c = chart(name);
    let d = &c.f.draws[c.q.draw_index];
    let b = &c.baked.draws[c.q.draw_index];
    let original = geometry(&d.mesh);
    let uv = if c.q.chart == Chart::Primary {
        CpuDisplacementMapUv::Primary
    } else {
        CpuDisplacementMapUv::Complementary
    };
    for (i, v) in d.mesh.vertices().iter().enumerate() {
        let p = if c.q.chart == Chart::Primary {
            v.uv
        } else {
            d.mesh.secondary_sampling_uv().unwrap()[i]
        };
        let red = (255.0 * f64::from(c.q.source.sample(c.q.transform.apply(p))[0])).round() / 255.0;
        let displacement = (red * f64::from(c.q.scale) + f64::from(c.q.bias)) as f32;
        assert_eq!(displacement, c.distances[i]);
        assert_eq!(v.normal, c.axis * 4.0);
    }
    let actual =
        c.f.with_displacement_maps(&[CpuDrawDisplacementMap {
            draw_index: c.q.draw_index,
            source: &c.q.source,
            uv,
            transform: c.q.transform,
            scale: c.q.scale,
            bias: c.q.bias,
        }])
        .unwrap();
    let a = &actual.draws[c.q.draw_index];
    let actual_geom = geometry(&a.mesh);
    let baked_geom = geometry(&b.mesh);
    assert_eq!(actual_geom, baked_geom);
    assert_eq!(geometry(&d.mesh), original);
    assert_eq!(Arc::ptr_eq(&a.mesh, &d.mesh), name == "zero-factor");
    assert!(Arc::ptr_eq(&a.material, &d.material));
    assert_eq!(a.model, d.model);
    assert_eq!(a.layer_mask, d.layer_mask);
    assert_eq!(a.node, d.node);
    raw_extra("cpu", name, "original", "geom", &original);
    raw_extra("cpu", name, "hand-baked", "geom", &baked_geom);
    raw_extra("cpu", name, "snapshot", "geom", &actual_geom);
    let mut x = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    let mut y = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    x.render_with_workers(&actual, 1).unwrap();
    y.render_with_workers(&c.baked, 1).unwrap();
    assert_eq!(x.rgba8(), y.rgba8());
    let dx: Vec<_> = x
        .depth()
        .iter()
        .flat_map(|v| v.to_bits().to_le_bytes())
        .collect();
    let dy: Vec<_> = y
        .depth()
        .iter()
        .flat_map(|v| v.to_bits().to_le_bytes())
        .collect();
    assert_eq!(dx, dy);
    raw("cpu", name, "snapshot", x.rgba8());
    raw("cpu", name, "hand-baked", y.rgba8());
    raw_extra("cpu", name, "snapshot", "depth", &dx);
    raw_extra("cpu", name, "hand-baked", "depth", &dy);
    println!(
        "R99_CPU name={name} positions_bits=true streams=true rgba_depth=true neutral_arc={}",
        name == "zero-factor"
    );
}
fn observe_chart(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    gap: usize,
    route: Option<Route>,
    failures: &mut Vec<String>,
) {
    let c = chart(name);
    let orig = &c.f.draws[c.q.draw_index].mesh;
    let immutable = geometry(orig);
    r.clear_cache();
    let t = color_target(r, DIM);
    let (a, sa) = ordinary(r, &c.f, &t);
    let (a2, sa2) = ordinary(r, &c.f, &t);
    raw(mode, name, "ordinary", &a);
    raw(mode, name, "ordinary-repeat", &a2);
    assert_eq!(a, a2);
    assert_eq!(work(sa), work(sa2));
    assert_eq!((sa2.mesh_uploads, sa2.texture_uploads), (0, 0));
    let got = route.map(|call| {
        // Same-Arc height + ordinary base must upload just one source even
        // when the selected pass is cold and creates its private binding first.
        let alias = name == "source-alias";
        if alias {
            r.clear_cache();
        }
        let x = call(r, &c.f, &t, std::slice::from_ref(&c.q)).unwrap();
        let p = read(r, &t);
        raw(mode, name, "mapped", &p);
        let y = call(r, &c.f, &t, std::slice::from_ref(&c.q)).unwrap();
        let p2 = read(r, &t);
        raw(mode, name, "mapped-repeat", &p2);
        assert_eq!(p, p2);
        assert_eq!(work(x), work(sa));
        assert_eq!(work(y), work(sa));
        assert_eq!((x.mesh_uploads, x.texture_uploads), (u32::from(alias), 1));
        assert_eq!((y.mesh_uploads, y.texture_uploads), (0, 0));
        if alias {
            assert_eq!((x.resident_meshes, x.resident_textures), (1, 1));
        }
        p
    });
    let (b, _) = ordinary(r, &c.baked, &t);
    raw(mode, name, "baked", &b);
    if let Some(x) = got {
        assert_eq!(x, b, "{mode} {name} mapped versus hand-baked");
    }
    assert_eq!(geometry(orig), immutable);
    exact_image(
        failures,
        mode,
        name,
        "ordinary",
        &a,
        &expected_chart(name, false),
    );
    exact_image(
        failures,
        mode,
        name,
        "baked",
        &b,
        &expected_chart(name, true),
    );
    assert_eq!(changes(&a, &b), gap);
    println!(
        "R99_CHART mode={mode} name={name} gap={gap} actual_mapped={} repeated=true immutable=true height_cold_upload={} mesh_selected_upload={}",
        route.is_some(),
        u32::from(route.is_some()),
        u32::from(route.is_some() && name == "source-alias")
    );
}
struct Group {
    f: Frame,
    baked: Frame,
    qs: Vec<Request>,
    old: Vec<u8>,
    want: Vec<u8>,
    instances: u32,
    spans: u32,
    cold_base: u32,
    warm_height: u32,
    gap: usize,
}
fn source_group(extra: bool) -> (Frame, Vec<Request>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    let mesh = quad(
        Camera::Ortho,
        [24, 24, 40, 40],
        3.0,
        Mat4::IDENTITY,
        Vec3::X * 4.0,
        "",
        false,
    );
    let sources: Vec<_> = (0..4)
        .map(|_| linear(1024, 1024, [255, 0, 0, 255].repeat(1024 * 1024)))
        .collect();
    let mat = Arc::new(Material {
        base_color: [1.0; 4],
        unlit: true,
        texture: Some(Arc::clone(&sources[0])),
        ..Default::default()
    });
    let mut qs = Vec::new();
    for source in &sources {
        let i = f.draws.len();
        push(
            &mut s,
            &mut f,
            Arc::clone(&mesh),
            Arc::clone(&mat),
            Mat4::IDENTITY,
            1,
        );
        qs.push(req(i, source, 0.125, 0.0));
    }
    if extra {
        let i = f.draws.len();
        let source = linear(1, 1, vec![255, 0, 0, 255]);
        push(&mut s, &mut f, mesh, mat, Mat4::IDENTITY, 1);
        qs.push(req(i, &source, 0.125, 0.0));
    }
    assert_eq!(
        sources.iter().map(|t| t.rgba().len()).sum::<usize>(),
        16 * 1024 * 1024
    );
    assert!(Arc::ptr_eq(
        f.draws[0].material.texture.as_ref().unwrap(),
        &qs[0].source
    ));
    (f, qs)
}
fn cap_frame(n: usize, mesh: Option<Arc<MeshData>>) -> (Frame, Vec<Request>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    let mesh = mesh.unwrap_or_else(|| {
        quad(
            Camera::Ortho,
            [24, 24, 40, 40],
            3.0,
            Mat4::IDENTITY,
            Vec3::X * 4.0,
            "",
            false,
        )
    });
    let mat = unlit([1.0, 0.0, 0.0]);
    let source = solid(255);
    for _ in 0..n {
        push(
            &mut s,
            &mut f,
            Arc::clone(&mesh),
            Arc::clone(&mat),
            Mat4::IDENTITY,
            1,
        );
    }
    (f, (0..n).map(|i| req(i, &source, 0.125, 0.0)).collect())
}
fn group(name: &str) -> Group {
    if name == "original-ordinals" {
        let mut f = neutral(Camera::Ortho, false);
        let mut s = Scene::new();
        let mesh = quad(
            Camera::Ortho,
            [8, 16, 20, 48],
            3.0,
            Mat4::IDENTITY,
            Vec3::X * 4.0,
            "",
            false,
        );
        let mat = unlit([1.0, 0.0, 0.0]);
        let source = solid(255);
        for (offset, layer) in [(0.0, 2), (0.0, 1), (0.625, 1), (1.25, 1)] {
            push(
                &mut s,
                &mut f,
                Arc::clone(&mesh),
                Arc::clone(&mat),
                Mat4::from_translation(Vec3::new(offset, 0.0, 0.0)),
                layer,
            );
        }
        let mut baked = f.clone();
        baked.draws[1].mesh = shifted(&mesh, Vec3::X, &[0.125; 4]);
        baked.draws[3].mesh = shifted(&mesh, Vec3::X, &[-0.125; 4]);
        let qs = vec![req(1, &source, 0.125, 0.0), req(3, &source, -0.125, 0.0)];
        let old = painted(
            DIM,
            &[
                ([8, 16, 20, 48], RED),
                ([28, 16, 40, 48], RED),
                ([48, 16, 60, 48], RED),
            ],
        );
        let want = painted(
            DIM,
            &[
                ([12, 16, 24, 48], RED),
                ([28, 16, 40, 48], RED),
                ([44, 16, 56, 48], RED),
            ],
        );
        return Group {
            f,
            baked,
            qs,
            old,
            want,
            instances: 3,
            spans: 3,
            cold_base: 0,
            warm_height: 1,
            gap: 512,
        };
    }
    let (f, qs) = if name == "request-cap" {
        cap_frame(256, None)
    } else {
        source_group(false)
    };
    let mut baked = f.clone();
    let shifted = shifted(&f.draws[0].mesh, Vec3::X, &[0.125; 4]);
    for d in &mut baked.draws {
        d.mesh = Arc::clone(&shifted);
    }
    let old = painted(DIM, &[([24, 24, 40, 40], RED)]);
    let want = painted(DIM, &[([28, 24, 44, 40], RED)]);
    let cap = name == "request-cap";
    Group {
        f,
        baked,
        qs,
        old,
        want,
        instances: if cap { 256 } else { 4 },
        spans: if cap { 1 } else { 4 },
        cold_base: u32::from(!cap),
        warm_height: if cap { 1 } else { 3 },
        gap: 128,
    }
}
fn observe_group(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    route: Option<Route>,
    failures: &mut Vec<String>,
) {
    let mut g = group(name);
    g.f.validate().unwrap();
    g.baked.validate().unwrap();
    let m = Arc::clone(&g.f.draws[0].mesh);
    let immutable = geometry(&m);
    assert!(g.f.draws.iter().all(|d| Arc::ptr_eq(&m, &d.mesh)));
    let old_work = (g.instances, 1, u64::from(g.instances) * 2, 0);
    let selected_work = (g.instances, g.spans, u64::from(g.instances) * 2, 0);
    r.clear_cache();
    let t = color_target(r, DIM);
    let (a, sa) = ordinary(r, &g.f, &t);
    let (aa, saa) = ordinary(r, &g.f, &t);
    raw(mode, name, "ordinary", &a);
    raw(mode, name, "ordinary-repeat", &aa);
    assert_eq!(a, aa);
    assert_eq!(work(sa), old_work);
    assert_eq!(work(saa), old_work);
    assert_eq!((sa.mesh_uploads, sa.texture_uploads), (1, g.cold_base));
    assert_eq!((saa.mesh_uploads, saa.texture_uploads), (0, 0));
    let selected = route.map(|call| {
        let x = call(r, &g.f, &t, &g.qs).unwrap();
        let a = read(r, &t);
        raw(mode, name, "mapped", &a);
        let y = call(r, &g.f, &t, &g.qs).unwrap();
        let b = read(r, &t);
        raw(mode, name, "mapped-repeat", &b);
        g.qs.reverse();
        let z = call(r, &g.f, &t, &g.qs).unwrap();
        let c = read(r, &t);
        raw(mode, name, "mapped-reversed", &c);
        for st in [x, y, z] {
            assert_eq!(work(st), selected_work);
            assert_eq!(st.mesh_uploads, 0);
        }
        assert_eq!(x.texture_uploads, g.warm_height);
        assert_eq!((y.texture_uploads, z.texture_uploads), (0, 0));
        if name == "source-cap" {
            assert_eq!(x.resident_textures, 4);
        }
        assert_eq!(a, b);
        assert_eq!(a, c);
        a
    });
    let (b, _) = ordinary(r, &g.baked, &t);
    raw(mode, name, "baked", &b);
    if let Some(a) = selected {
        assert_eq!(a, b);
    }
    exact_image(failures, mode, name, "ordinary", &a, &g.old);
    exact_image(failures, mode, name, "baked", &b, &g.want);
    assert_eq!(changes(&a, &b), g.gap);
    assert_eq!(geometry(&m), immutable);
    println!(
        "R99_GROUP mode={mode} name={name} gap={} requests={} instances={} triangles={} old_draws=1 actual_mapped={} mapped_draws={} cold_base={} new_height={} immutable=true",
        g.gap,
        g.qs.len(),
        g.instances,
        u64::from(g.instances) * 2,
        route.is_some(),
        if route.is_some() { g.spans } else { 0 },
        g.cold_base,
        if route.is_some() { g.warm_height } else { 0 }
    );
}
fn grid_mesh() -> Arc<MeshData> {
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    for y in 0..=32 {
        for x in 0..=32 {
            vertices.push(Vertex {
                position: Vec3::new(x as f32 / 32.0 - 0.5, y as f32 / 32.0 - 0.5, -3.0),
                normal: Vec3::X * 4.0,
                uv: [0.25, 0.25],
            });
        }
    }
    for y in 0..32 {
        for x in 0..32 {
            let a = y * 33 + x;
            indices.extend([a, a + 1, a + 34, a, a + 34, a + 33]);
        }
    }
    assert_eq!(vertices.len(), 1089);
    assert_eq!(indices.len(), 6144);
    Arc::new(MeshData::from_vertices(vertices, indices).unwrap())
}
fn dense_frame(mesh: &Arc<MeshData>, mat: &Arc<Material>) -> Frame {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    for y in 0..8 {
        for x in 0..8 {
            let tx = (64.0 + 128.0 * x as f32) / 512.0 - 1.0;
            let ty = 1.0 - (64.0 + 128.0 * y as f32) / 512.0;
            let model = Mat4::from_cols([
                0.125, 0.0, 0.0, 0.0, 0.0, 0.125, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, tx, ty, 0.0, 1.0,
            ]);
            push(&mut s, &mut f, Arc::clone(mesh), Arc::clone(mat), model, 1);
        }
    }
    f
}
fn grid_image(shift: i32) -> Vec<u8> {
    let mut out = BLACK.repeat(1024 * 1024);
    for y in 0_u32..8 {
        for x in 0_i32..8 {
            let l = (32 + 128 * x + shift) as u32;
            let t = 32 + 128 * y;
            paint(&mut out, [1024, 1024], [l, t, l + 64, t + 64], RED);
        }
    }
    out
}
fn dense(r: &mut Renderer, mode: &str, route: Option<Route>, failures: &mut Vec<String>) {
    let src = grid_mesh();
    let old = geometry(&src);
    let a = shifted(&src, Vec3::X, &[0.25; 1089]);
    let b = shifted(&src, Vec3::X, &[-0.25; 1089]);
    let mat = unlit([1.0, 0.0, 0.0]);
    let h = solid(255);
    let f = dense_frame(&src, &mat);
    let fa = dense_frame(&a, &mat);
    let fb = dense_frame(&b, &mat);
    assert_eq!(f.draws.len() * src.vertices().len(), 69696);
    assert_eq!(f.draws.len() * src.indices().len(), 393216);
    let t = color_target(r, [1024, 1024]);
    r.clear_cache();
    let (unbound, _) = ordinary(r, &f, &t);
    raw(mode, "dense", "ordinary", &unbound);
    exact_image(
        failures,
        mode,
        "dense",
        "ordinary",
        &unbound,
        &grid_image(0),
    );
    r.clear_cache();
    let expected = (64, 1, 131072, 0);
    let mut refs = Vec::new();
    for (label, frame, shift, cold, resident) in [
        ("a-baked", &fa, 16, 1, 1),
        ("b-baked", &fb, -16, 1, 2),
        ("a-baked-return", &fa, 16, 0, 2),
    ] {
        let (im, st) = ordinary(r, frame, &t);
        raw(mode, "dense", label, &im);
        exact_image(failures, mode, "dense", label, &im, &grid_image(shift));
        assert_eq!(work(st), expected);
        assert_eq!(
            (
                st.mesh_uploads,
                st.resident_meshes,
                st.texture_uploads,
                st.resident_textures
            ),
            (cold, resident, 0, 0)
        );
        refs.push(im);
    }
    assert_eq!(refs[0], refs[2]);
    if let Some(call) = route {
        r.clear_cache();
        for (i, (label, scale, cold)) in [
            ("a-mapped", 0.25, 1),
            ("b-mapped", -0.25, 0),
            ("a-mapped-return", 0.25, 0),
        ]
        .into_iter()
        .enumerate()
        {
            let qs: Vec<_> = (0..64).map(|i| req(i, &h, scale, 0.0)).collect();
            let st = call(r, &f, &t, &qs).unwrap();
            let im = read(r, &t);
            raw(mode, "dense", label, &im);
            assert_eq!(im, refs[i]);
            assert_eq!(work(st), expected);
            assert_eq!(
                (
                    st.mesh_uploads,
                    st.resident_meshes,
                    st.texture_uploads,
                    st.resident_textures
                ),
                (cold, 1, cold, 1)
            );
        }
    }
    assert_eq!(geometry(&src), old);
    // Both independently baked Arcs and the original were live throughout A/B/A;
    // retire them only after measuring all resident-entry counters.
    drop((f, fa, fb, src, a, b, h, mat));
    let (im, st) = ordinary(r, &neutral(Camera::Ortho, false), &t);
    raw(mode, "dense", "retired-empty", &im);
    assert_eq!(im, BLACK.repeat(1024 * 1024));
    assert_eq!(
        (
            st.resident_meshes,
            st.resident_textures,
            st.mesh_uploads,
            st.texture_uploads
        ),
        (0, 0, 0, 0)
    );
    println!(
        "R99_DENSE mode={mode} actual_mapped={} instances=64 triangles=131072 vertices=69696 indices=393216 baked_mesh_uploads=1,1,0 baked_resident=1,2,2 selected_mesh_uploads={} selected_resident={} selected_texture_uploads={} retired=true nominal_mesh_bytes=129168 physical=false",
        route.is_some(),
        if route.is_some() {
            "1,0,0"
        } else {
            "not-called"
        },
        if route.is_some() {
            "1,1,1"
        } else {
            "not-called"
        },
        if route.is_some() {
            "1,0,0"
        } else {
            "not-called"
        }
    );
}
fn life_frame(c: Camera) -> Frame {
    let mut f = neutral(c, false);
    let mut s = Scene::new();
    let mat = unlit([1.0, 0.0, 0.0]);
    let mesh = quad(
        Camera::Ortho,
        [8, 24, 20, 40],
        3.0,
        Mat4::IDENTITY,
        Vec3::X * 4.0,
        "",
        false,
    );
    for offset in [0.0, 0.75] {
        push(
            &mut s,
            &mut f,
            Arc::clone(&mesh),
            Arc::clone(&mat),
            Mat4::from_translation(Vec3::new(offset, 0.0, 0.0)),
            1,
        );
    }
    f
}
fn life_image(odd: bool, step: i32) -> Vec<u8> {
    let (t, b) = if odd { (9, 25) } else { (24, 40) };
    let l = (8 + step) as u32;
    painted(
        if odd { [65, 33] } else { DIM },
        &[([l, t, l + 12, b], RED), ([32, t, 44, b], RED)],
    )
}
fn life(r: &mut Renderer, mode: &str, route: Option<Route>, failures: &mut Vec<String>) {
    let f = life_frame(Camera::Ortho);
    let mut fa = f.clone();
    let mut fb = f.clone();
    let mesh = &f.draws[0].mesh;
    fa.draws[0].mesh = shifted(mesh, Vec3::X, &[0.125; 4]);
    fb.draws[0].mesh = shifted(mesh, Vec3::X, &[-0.125; 4]);
    let mut fo = neutral(Camera::Odd, false);
    fo.draws = f.draws.clone();
    let mut fob = fo.clone();
    fob.draws[0].mesh = Arc::clone(&fa.draws[0].mesh);
    let h1 = solid(255);
    let h0 = solid(0);
    let a = req(0, &h1, 0.25, -0.125);
    let b = req(0, &h0, 0.25, -0.125);
    let t = color_target(r, DIM);
    let ot = color_target(r, [65, 33]);
    let (x, _) = ordinary(r, &f, &t);
    let (y, _) = ordinary(r, &fa, &t);
    let (z, _) = ordinary(r, &fb, &t);
    for (role, im, step) in [("ordinary", &x, 0), ("a-baked", &y, 4), ("b-baked", &z, -4)] {
        raw(mode, "life", role, im);
        exact_image(failures, mode, "life", role, im, &life_image(false, step));
    }
    let (ox, _) = ordinary(r, &fo, &ot);
    let (oy, _) = ordinary(r, &fob, &ot);
    raw(mode, "life", "resize-ordinary", &ox);
    raw(mode, "life", "resize-baked", &oy);
    exact_image(
        failures,
        mode,
        "life",
        "resize-ordinary",
        &ox,
        &life_image(true, 0),
    );
    exact_image(
        failures,
        mode,
        "life",
        "resize-baked",
        &oy,
        &life_image(true, 4),
    );
    r.clear_cache();
    if let Some(call) = route {
        for (role, q, want, mup, tup) in [
            ("a-mapped", &a, &y, 1, 1),
            ("b-mapped", &b, &z, 0, 1),
            ("a-returned", &a, &y, 0, 0),
        ] {
            let st = call(r, &f, &t, std::slice::from_ref(q)).unwrap();
            let im = read(r, &t);
            raw(mode, "life", role, &im);
            assert_eq!(&im, want);
            assert_eq!((st.mesh_uploads, st.texture_uploads), (mup, tup));
        }
    }
    let before = seed(r, &t);
    assert_eq!(read(r, &t), before);
    raw(mode, "late-missing-chart", "deny-before", &before);
    let mut late = req(1, &h1, 0.25, 0.0);
    late.chart = Chart::Complementary;
    let observed = route.map(|call| call(r, &f, &t, &[a.clone(), late]).unwrap_err());
    let after = read(r, &t);
    raw(mode, "late-missing-chart", "deny-after", &after);
    assert_eq!(after, before);
    if let Some(e) = observed {
        assert_eq!(e, err("MissingSecondaryUv", Some(1), None));
    }
    println!(
        "R99_DENIAL mode={mode} name=late-missing-chart expected=MissingSecondaryUv ordinal=1 element=none observed={} bytes={} unchanged=true",
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
    if let Some(call) = route {
        let st = call(r, &f, &t, std::slice::from_ref(&a)).unwrap();
        let im = read(r, &t);
        raw(mode, "life", "after-late-warm", &im);
        assert_eq!(im, y);
        assert_eq!((st.mesh_uploads, st.texture_uploads), (0, 0));
        let st = call(r, &fo, &ot, std::slice::from_ref(&a)).unwrap();
        let im = read(r, &ot);
        raw(mode, "life", "resize-mapped", &im);
        assert_eq!(im, oy);
        assert_eq!((st.mesh_uploads, st.texture_uploads), (0, 0));
    }
    let (ordinary_return, _) = ordinary(r, &f, &t);
    raw(mode, "life", "ordinary-return", &ordinary_return);
    assert_eq!(ordinary_return, x);
    r.clear_cache();
    if let Some(call) = route {
        let st = call(r, &f, &t, std::slice::from_ref(&a)).unwrap();
        let im = read(r, &t);
        raw(mode, "life", "a-after-clear", &im);
        assert_eq!(im, y);
        assert_eq!((st.mesh_uploads, st.texture_uploads), (1, 1));
    }
    let (final_ordinary, _) = ordinary(r, &f, &t);
    raw(mode, "life", "ordinary-after-clear", &final_ordinary);
    assert_eq!(final_ordinary, x);
    println!(
        "R99_LIFECYCLE mode={mode} actual_mapped={} aba=true source_swap=true factor_swap_dense=true late_warm={} clear=true resize=65x33 exact=true",
        route.is_some(),
        route.is_some()
    );
}
fn empty_control(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let c = chart("positive");
    let t = color_target(r, DIM);
    let (a, st) = ordinary(r, &c.f, &t);
    let (b, _) = ordinary(r, &c.f, &t);
    raw(mode, "empty", "ordinary", &a);
    raw(mode, "empty", "ordinary-repeat", &b);
    assert_eq!(a, b);
    assert_eq!(a, expected_chart("positive", false));
    if let Some(call) = route {
        let t2 = call(r, &c.f, &t, &[]).unwrap();
        let im = read(r, &t);
        raw(mode, "empty", "delegated", &im);
        assert_eq!(im, a);
        assert_eq!(work(st), work(t2));
    }
    println!(
        "R99_EMPTY mode={mode} actual_empty={} ordinary_exact=true",
        route.is_some()
    );
}
const DENIALS: [&str; 70] = [
    "ordinal",
    "duplicate",
    "hidden",
    "empty-draw",
    "missing-complementary",
    "scale-nan",
    "scale-large",
    "bias-nan",
    "bias-large",
    "source-space",
    "source-filter",
    "source-mips",
    "source-cpu-mips",
    "source-nearest-mips",
    "source-compressed",
    "source-texels",
    "transform-nan",
    "transform-offset",
    "transform-scale",
    "transform-angle",
    "primary-domain",
    "complementary-domain",
    "normal-zero",
    "normal-small",
    "normal-large",
    "unreferenced-normal",
    "position-domain",
    "possible-side-cross",
    "possible-near-cross",
    "possible-far-cross",
    "unreferenced-position",
    "topology",
    "blend",
    "mask",
    "selected-overlay",
    "caster",
    "posed",
    "physical",
    "competing-lobe",
    "normal-map",
    "vertex-alpha",
    "texture-linear",
    "texture-alpha",
    "texture-mips",
    "dummy-transform",
    "negative-model",
    "uncertain-model",
    "ambient",
    "ibl",
    "local-light",
    "fog",
    "bloom",
    "jitter",
    "camera-incoherent",
    "camera-perspective",
    "radiance-budget",
    "request-budget",
    "vertex-budget",
    "index-budget",
    "texture-budget",
    "cloned-arc-budget",
    "late-invalid-draw",
    "late-invalid-unbound",
    "hidden-invalid-unbound",
    "target-budget",
    "wrong-format",
    "missing-render-usage",
    "array-target",
    "mip-target",
    "invalid-frame",
];
fn edit_vertices(f: &mut Frame, i: usize, edit: impl FnOnce(&mut Vec<Vertex>)) {
    let m = &f.draws[i].mesh;
    let mut v = m.vertices().to_vec();
    let idx = m.indices().to_vec();
    edit(&mut v);
    f.draws[i].mesh = Arc::new(MeshData::from_vertices(v, idx).unwrap());
}
fn budget_mesh(vertices: bool) -> Arc<MeshData> {
    let g = quad(
        Camera::Ortho,
        [24, 24, 40, 40],
        3.0,
        Mat4::IDENTITY,
        Vec3::X * 4.0,
        "",
        false,
    );
    let mut v = g.vertices().to_vec();
    let idx = if vertices {
        let a = v[0];
        v.resize(4097, a);
        g.indices().to_vec()
    } else {
        [0, 1, 2].repeat(4097)
    };
    let m = Arc::new(MeshData::from_vertices(v, idx).unwrap());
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
fn observe_denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    let c = chart("positive");
    let mut f = c.f;
    let mut q = vec![c.q];
    let mut size = DIM;
    let mut format = FORMAT;
    let mut renderable = true;
    let mut layers = 1;
    let mut mips = 1;
    let expected = match name {
        "ordinal" => {
            q[0].draw_index = usize::MAX;
            err("InvalidDraw", Some(usize::MAX), None)
        }
        "duplicate" => {
            q.push(q[0].clone());
            err("DuplicateDraw", Some(0), None)
        }
        "hidden" => {
            f.draws[0].layer_mask = 0;
            err("InvalidDraw", Some(0), None)
        }
        "empty-draw" => {
            let v = f.draws[0].mesh.vertices().to_vec();
            f.draws[0].mesh = Arc::new(MeshData::from_vertices(v, Vec::new()).unwrap());
            err("InvalidDraw", Some(0), None)
        }
        "missing-complementary" => {
            q[0].chart = Chart::Complementary;
            err("MissingSecondaryUv", Some(0), None)
        }
        "scale-nan" | "scale-large" => {
            q[0].scale = if name == "scale-nan" { f32::NAN } else { 1.125 };
            err("InvalidScale", Some(0), None)
        }
        "bias-nan" | "bias-large" => {
            q[0].bias = if name == "bias-nan" {
                f32::INFINITY
            } else {
                -1.125
            };
            err("InvalidBias", Some(0), None)
        }
        "source-space" => {
            q[0].source = Arc::new(
                Texture::new(2, 2, vec![255; 16])
                    .unwrap()
                    .with_filter(TextureFilter::Nearest),
            );
            err("UnsupportedSource", Some(0), None)
        }
        "source-filter" => {
            q[0].source = Arc::new(
                Texture::new(2, 2, vec![255; 16])
                    .unwrap()
                    .with_color_space(ColorSpace::Linear),
            );
            err("UnsupportedSource", Some(0), None)
        }
        "source-mips" | "source-cpu-mips" | "source-nearest-mips" => {
            let t = Texture::new(2, 2, vec![255; 16])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest);
            q[0].source = Arc::new(match name {
                "source-mips" => t.with_mipmaps(),
                "source-cpu-mips" => t
                    .with_filter(TextureFilter::Linear)
                    .with_cpu_mip_sampling(true),
                _ => t.with_cpu_nearest_mip_sampling(true),
            });
            err("UnsupportedSource", Some(0), None)
        }
        "source-compressed" => {
            q[0].source = Arc::new(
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
            err("UnsupportedSource", Some(0), None)
        }
        "source-texels" => {
            q[0].source = linear(1025, 1024, vec![255; 1025 * 1024 * 4]);
            err("UnsupportedSource", Some(0), None)
        }
        "transform-nan" => {
            q[0].transform.rotation = f32::NAN;
            err("InvalidTransform", Some(0), None)
        }
        "transform-offset" => {
            q[0].transform.offset[0] = 17.0;
            err("InvalidTransform", Some(0), None)
        }
        "transform-scale" => {
            q[0].transform.scale[1] = -17.0;
            err("InvalidTransform", Some(0), None)
        }
        "transform-angle" => {
            q[0].transform.rotation = 7.0;
            err("InvalidTransform", Some(0), None)
        }
        "primary-domain" => {
            edit_vertices(&mut f, 0, |v| v[0].uv[0] = 17.0);
            err("InvalidTransform", Some(0), None)
        }
        "complementary-domain" => {
            q[0].chart = Chart::Complementary;
            Arc::make_mut(&mut f.draws[0].mesh)
                .set_uv1(Some(vec![[17.0, 0.5]; 4]))
                .unwrap();
            err("InvalidTransform", Some(0), None)
        }
        "normal-zero" | "normal-small" | "normal-large" => {
            edit_vertices(&mut f, 0, |v| {
                v[0].normal = Vec3::X
                    * match name {
                        "normal-zero" => 0.0,
                        "normal-small" => 1.0 / 1024.0,
                        _ => 32.0,
                    }
            });
            normal(0, 0)
        }
        "unreferenced-normal" => {
            edit_vertices(&mut f, 0, |v| {
                let mut a = v[0];
                a.normal = Vec3::ZERO;
                v.push(a);
            });
            normal(0, 4)
        }
        "position-domain" => {
            edit_vertices(&mut f, 0, |v| v[0].position.x = 17.0);
            position(0, 0)
        }
        "possible-side-cross" => {
            q[0].source = solid(0);
            edit_vertices(&mut f, 0, |v| v[0].position.x = 0.875);
            position(0, 0)
        }
        "possible-near-cross" => {
            q[0].source = solid(0);
            q[0].scale = 1.0;
            edit_vertices(&mut f, 0, |v| {
                v[0].normal = Vec3::Z * 4.0;
                v[0].position.z = -1.0;
            });
            position(0, 0)
        }
        "possible-far-cross" => {
            q[0].source = solid(0);
            q[0].scale = -1.0;
            edit_vertices(&mut f, 0, |v| {
                v[0].normal = Vec3::Z * 4.0;
                v[0].position.z = -7.5;
            });
            position(0, 0)
        }
        "unreferenced-position" => {
            edit_vertices(&mut f, 0, |v| {
                let mut a = v[0];
                a.position.x = 17.0;
                v.push(a);
            });
            position(0, 4)
        }
        "topology" => {
            let v = f.draws[0].mesh.vertices().to_vec();
            f.draws[0].mesh = Arc::new(
                MeshData::from_vertices_with_topology(v, vec![0, 1], Topology::LineList).unwrap(),
            );
            surface(0)
        }
        "blend" => {
            Arc::make_mut(&mut f.draws[0].material).blend = true;
            surface(0)
        }
        "mask" => {
            Arc::make_mut(&mut f.draws[0].material).alpha_cutoff = Some(0.5);
            surface(0)
        }
        "selected-overlay" => {
            f.draws[0].selected = true;
            surface(0)
        }
        "caster" => {
            f.draws[0].shadows.cast = true;
            surface(0)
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
            surface(0)
        }
        "physical" => {
            f.draws[0].material = Arc::new(Material {
                shading_model: ShadingModel::Physical,
                ..Default::default()
            });
            surface(0)
        }
        "competing-lobe" => {
            Arc::make_mut(&mut f.draws[0].material).clearcoat = 0.25;
            surface(0)
        }
        "normal-map" => {
            Arc::make_mut(&mut f.draws[0].material).normal_texture =
                Some(linear(1, 1, vec![128, 128, 255, 255]));
            surface(0)
        }
        "vertex-alpha" => {
            Arc::make_mut(&mut f.draws[0].mesh)
                .set_colors(Some(vec![[1.0, 1.0, 1.0, 0.5]; 4]))
                .unwrap();
            surface(0)
        }
        "texture-linear" => {
            Arc::make_mut(&mut f.draws[0].material).texture =
                Some(Arc::new(Texture::new(2, 2, vec![255; 16]).unwrap()));
            surface(0)
        }
        "texture-alpha" => {
            Arc::make_mut(&mut f.draws[0].material).texture =
                Some(linear(1, 1, vec![255, 255, 255, 128]));
            surface(0)
        }
        "texture-mips" => {
            Arc::make_mut(&mut f.draws[0].material).texture =
                Some(Arc::new((*solid(255)).clone().with_mipmaps()));
            surface(0)
        }
        "dummy-transform" => {
            Arc::make_mut(&mut f.draws[0].material).base_color_uv = TextureTransform {
                scale: [f32::MAX, 1.0],
                ..Default::default()
            };
            surface(0)
        }
        "negative-model" => {
            f.draws[0]
                .set_model(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0)))
                .unwrap();
            surface(0)
        }
        "uncertain-model" => {
            f.draws[0]
                .set_model(Mat4::from_cols([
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
                ]))
                .unwrap();
            surface(0)
        }
        "ambient" => {
            f.ambient = [0.25; 3];
            err("UnsupportedProfile", None, None)
        }
        "ibl" => {
            f.environment = Some(IblData::procedural_studio(1.0));
            err("UnsupportedProfile", None, None)
        }
        "local-light" => {
            f.lights.points.push(PointLight {
                position: Vec3::ZERO,
                color: [1.0; 3],
                intensity: 1.0,
                range: 8.0,
            });
            err("UnsupportedProfile", None, None)
        }
        "fog" => {
            f.lights.fog = Fog::Exp2 {
                color: [1.0; 3],
                density: 0.25,
            };
            err("UnsupportedProfile", None, None)
        }
        "bloom" => {
            f.post_process.bloom_enabled = true;
            err("UnsupportedProfile", None, None)
        }
        "jitter" => {
            f.apply_subpixel_jitter([0.125, 0.0]).unwrap();
            err("UnsupportedProfile", None, None)
        }
        "camera-incoherent" => {
            f.eye = Vec3::new(1.0, 0.0, 0.0);
            err("UnsupportedProfile", None, None)
        }
        "camera-perspective" => {
            let mut p = neutral(Camera::Perspective, false);
            p.draws = f.draws;
            f = p;
            err("UnsupportedProfile", None, None)
        }
        "radiance-budget" => {
            f.lights.directionals.push(DirectionalLight {
                direction: Vec3::Z,
                color: [1.0; 3],
                intensity: 65.0,
            });
            err("UnsupportedProfile", None, None)
        }
        "request-budget" => {
            (f, q) = cap_frame(257, None);
            err("ResourceBudget", None, None)
        }
        "vertex-budget" | "index-budget" => {
            (f, q) = cap_frame(256, Some(budget_mesh(name == "vertex-budget")));
            err("ResourceBudget", None, None)
        }
        "texture-budget" => {
            (f, q) = source_group(true);
            err("ResourceBudget", None, None)
        }
        "cloned-arc-budget" => {
            (f, q) = cap_frame(5, None);
            let shared = linear(1024, 1024, vec![255; 1024 * 1024 * 4]);
            for a in &mut q {
                a.source = Arc::new(
                    (*shared)
                        .clone()
                        .with_address_modes(AddressMode::Repeat, AddressMode::ClampToEdge),
                );
            }
            assert!(
                q.iter()
                    .all(|a| a.source.rgba().as_ptr() == shared.rgba().as_ptr())
            );
            for (i, a) in q.iter().enumerate() {
                assert!(q[..i].iter().all(|b| !Arc::ptr_eq(&a.source, &b.source)));
            }
            err("ResourceBudget", None, None)
        }
        "late-invalid-draw" => {
            let mut bad = q[0].clone();
            bad.draw_index = usize::MAX;
            q.push(bad);
            err("InvalidDraw", Some(usize::MAX), None)
        }
        "late-invalid-unbound" | "hidden-invalid-unbound" => {
            f = life_frame(Camera::Ortho);
            if name == "hidden-invalid-unbound" {
                f.draws[1].layer_mask = 0;
            }
            edit_vertices(&mut f, 1, |v| v[0].position.x = 17.0);
            position(1, 0)
        }
        "target-budget" => {
            size = [2049, 1];
            err("ResourceBudget", None, None)
        }
        "wrong-format" => {
            format = wgpu::TextureFormat::Rgba8Unorm;
            err("InvalidTarget", None, None)
        }
        "missing-render-usage" => {
            renderable = false;
            err("InvalidTarget", None, None)
        }
        "array-target" => {
            layers = 2;
            err("InvalidTarget", None, None)
        }
        "mip-target" => {
            mips = 2;
            err("InvalidTarget", None, None)
        }
        "invalid-frame" => {
            f.clear[0] = f32::NAN;
            err("Frame", None, None)
        }
        "tier1" => err("UnsupportedTier", None, None),
        _ => unreachable!(),
    };
    assert_eq!(
        f.validate().is_err(),
        name == "invalid-frame",
        "{name} portable validation"
    );
    let t = target(r, size, format, renderable, layers, mips);
    let before = seed(r, &t);
    assert_eq!(read(r, &t), before);
    raw(mode, name, "deny-before", &before);
    let observed = route.map(|call| call(r, &f, &t, &q).unwrap_err());
    let after = read(r, &t);
    raw(mode, name, "deny-after", &after);
    assert_eq!(before, after);
    if let Some(o) = observed {
        assert_eq!(o, expected, "{mode} {name}");
    }
    let fmt = |v: Option<usize>| v.map_or_else(|| "none".to_string(), |i| i.to_string());
    println!(
        "R99_DENIAL mode={mode} name={name} expected={} ordinal={} element={} observed={} bytes={} unchanged=true",
        expected.kind,
        fmt(expected.ordinal),
        fmt(expected.element),
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}
fn msaa_denial(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R99 actual MSAA color rejection"),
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
    let c = chart("positive");
    let observed = route.map(|call| call(r, &c.f, &t, std::slice::from_ref(&c.q)).unwrap_err());
    resolve(r, wgpu::LoadOp::Load);
    let after = read(r, &resolved);
    raw(mode, "msaa-target", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = observed {
        assert_eq!(e, err("InvalidTarget", None, None));
    }
    println!(
        "R99_DENIAL mode={mode} name=msaa-target expected=InvalidTarget ordinal=none element=none observed={} bytes={} unchanged=true",
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}

fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R99 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}

fn backend(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let c = chart("positive");
    let t = color_target(r, DIM);
    r.clear_cache();
    let (a, _) = ordinary(r, &c.f, &t);
    raw(mode, "backend", "ordinary", &a);
    assert_eq!(a, expected_chart("positive", false));
    let (b, _) = ordinary(r, &c.baked, &t);
    raw(mode, "backend", "baked", &b);
    assert_eq!(b, expected_chart("positive", true));
    if let Some(call) = route {
        call(r, &c.f, &t, std::slice::from_ref(&c.q)).unwrap();
        let im = read(r, &t);
        raw(mode, "backend", "warm-mapped", &im);
        assert_eq!(im, b);
    }
    let before = seed(r, &t);
    assert_eq!(read(r, &t), before);
    raw(mode, "consumed-backend", "deny-before", &before);
    real_fault(r);
    println!("R99_BACKEND mode={mode} real_callback=true consumed_once=true");
    let observed = route.map(|call| call(r, &c.f, &t, std::slice::from_ref(&c.q)).unwrap_err());
    let after = read(r, &t);
    raw(mode, "consumed-backend", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = observed {
        assert_eq!(e, err("Backend", None, None));
    }
    println!(
        "R99_DENIAL mode={mode} name=consumed-backend expected=Backend ordinal=none element=none observed={} bytes={} unchanged=true",
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
    if let Some(call) = route {
        // No explicit clear or intermediate ordinary submission before recovery.
        let st = call(r, &c.f, &t, std::slice::from_ref(&c.q)).unwrap();
        let im = read(r, &t);
        raw(mode, "backend", "recovered-mapped", &im);
        assert_eq!(im, b);
        assert_eq!((st.mesh_uploads, st.texture_uploads), (1, 1));
    }
    let (a2, _) = ordinary(r, &c.f, &t);
    raw(mode, "backend", "ordinary-return", &a2);
    assert_eq!(a, a2);
    println!(
        "R99_RECOVERY mode={mode} actual_mapped={} no_clear=true cold_retry={}",
        route.is_some(),
        route.is_some()
    );
}
pub fn run(route: Option<Route>) {
    let mut failures = Vec::new();
    for name in CPU_CASES {
        cpu_witness(name);
    }
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, samples, false);
        calibration(&mut r, mode, &mut failures);
        for (name, gap) in CHARTS {
            observe_chart(&mut r, mode, name, gap, route, &mut failures);
        }
        for name in ["original-ordinals", "request-cap", "source-cap"] {
            observe_group(&mut r, mode, name, route, &mut failures);
        }
        dense(&mut r, mode, route, &mut failures);
        life(&mut r, mode, route, &mut failures);
        empty_control(&mut r, mode, route);
        msaa_denial(&mut r, mode, route);
        for name in DENIALS {
            observe_denial(&mut r, mode, name, route);
        }
        backend(&mut r, mode, route);
        println!(
            "R99_PROFILE mode={mode} actual_mapped={} charts=22 intended=20 healthy=2 groups=3 denials=73",
            route.is_some()
        );
    }
    let mut r = renderer("tier1", 1, true);
    empty_control(&mut r, "tier1", route);
    observe_denial(&mut r, "tier1", "tier1", route);
    assert!(
        failures.is_empty(),
        "R99 independent reference mismatches:\n{}",
        failures.join("\n")
    );
    println!(
        "R99_TERMINAL actual_mapped={} charts=44 intended=40 healthy=4 groups=6 denials=147",
        route.is_some()
    );
}

//! R98 native world-space binary section volumes. Independent authored
//! baked rectangles and complete target witnesses; no prospective API here.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    DirectionalLight, Draw, Fog, Frame, IblData, Material, NodeShadows, PointLight, ShadingModel,
    Texture, TextureFilter, TextureTransform, ToneMapMode,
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
const GREEN: Pixel = [0, 255, 0, 255];
const CYAN: Pixel = [0, 255, 255, 255];
const PBR: Pixel = [101, 137, 205, 255];
const PANEL: Rect = [8, 8, 56, 56];
const COVER: Rect = [24, 24, 40, 40];
const NO_SHADOWS: NodeShadows = NodeShadows {
    cast: false,
    receive: false,
};

/// Test-owned description: no dependency on unavailable native API.
#[derive(Clone, Copy, Debug)]
pub struct Plane {
    pub normal: Vec3,
    pub constant: f32,
}
#[derive(Clone, Debug)]
pub struct Request {
    pub draw: usize,
    pub planes: Vec<Plane>,
    pub any: bool,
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
fn invalid_vertex(i: usize, n: usize) -> Denial {
    err("InvalidVertex", Some(i), Some(n))
}
fn invalid_triangle(i: usize, n: usize) -> Denial {
    err("InvalidTriangle", Some(i), Some(n))
}
fn plane(n: [f32; 3], constant: f32) -> Plane {
    Plane {
        normal: Vec3::new(n[0], n[1], n[2]),
        constant,
    }
}
fn request(draw: usize, planes: Vec<Plane>, any: bool) -> Request {
    Request { draw, planes, any }
}
fn single(draw: usize, n: [f32; 3], constant: f32) -> Request {
    request(draw, vec![plane(n, constant)], false)
}
fn x_cut(draw: usize, positive: bool, pixel: u32) -> Request {
    let x = pixel as f32 / 32.0 - 1.0;
    if positive {
        single(draw, [1.0, 0.0, 0.0], -x)
    } else {
        single(draw, [-1.0, 0.0, 0.0], x)
    }
}

#[derive(Clone, Copy)]
enum Camera {
    Ortho,
    Perspective,
    Rotated,
    Odd,
}
fn camera(c: Camera) -> (Mat4, Mat4, Vec3) {
    let w = match c {
        Camera::Perspective => Mat4::IDENTITY,
        Camera::Rotated => Mat4::from_cols([
            0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 2.0, 1.0, 3.0, 1.0,
        ]),
        _ => Mat4::from_translation(Vec3::new(0.0, 0.0, 2.0)),
    };
    let p = match c {
        Camera::Perspective => {
            let mut p =
                Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, 0.5, 8.0).unwrap();
            p.elements[0] = 1.0;
            p.elements[5] = 1.0;
            p
        }
        Camera::Odd => Mat4::orthographic_rh_zo(-1.0, 1.03125, -0.5, 0.53125, 0.5, 8.0).unwrap(),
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
    let n = s.add_root(Node::new("R98 section panel")).unwrap();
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
fn lit() -> Arc<Material> {
    Arc::new(Material {
        base_color: [0.125, 0.25, 0.625, 1.0],
        roughness: 1.0,
        metallic: 0.0,
        ior: 1.5,
        specular: 1.0,
        ..Default::default()
    })
}
fn budget_texture() -> Arc<Texture> {
    Arc::new(
        Texture::new(2048, 2048, vec![255; 16 * 1024 * 1024])
            .unwrap()
            .with_filter(TextureFilter::Nearest),
    )
}
fn small_texture() -> Arc<Texture> {
    Arc::new(
        Texture::new(
            2,
            2,
            vec![
                255, 0, 0, 255, 0, 255, 0, 255, 255, 255, 0, 255, 255, 0, 255, 255,
            ],
        )
        .unwrap()
        .with_filter(TextureFilter::Nearest),
    )
}
fn textured(t: Arc<Texture>, c: [f32; 3]) -> Arc<Material> {
    Arc::new(Material {
        base_color: [c[0], c[1], c[2], 1.0],
        unlit: true,
        texture: Some(t),
        ..Default::default()
    })
}
// The independent authored references preserve the UV of the full panel when
// baking a smaller rectangle. Perspective positive W is authored directly;
// the four corners and the independent cut point have exact dyadic depths.
fn quad(c: Camera, rect: Rect, depths: [f32; 2], model: Mat4, colors: bool) -> Arc<MeshData> {
    let [l, t, r, b] = rect;
    let [dl, dr] = depths;
    let w = camera(c).0;
    let inv = model.inverse().unwrap();
    let v = [(l, b, dl), (r, b, dr), (r, t, dr), (l, t, dl)].map(|(x, y, d)| {
        let span = if matches!(c, Camera::Perspective) {
            d
        } else {
            1.0
        };
        let world = w
            .transform_point(Vec3::new(
                (x as f32 / 32.0 - 1.0) * span,
                (1.0 - y as f32 / 32.0) * span,
                -d,
            ))
            .unwrap();
        Vertex {
            position: inv.transform_point(world).unwrap(),
            normal: w.transform_vector(Vec3::Z),
            uv: [(x as f32 - 8.0) / 48.0, (y as f32 - 8.0) / 48.0],
        }
    });
    let mut m = MeshData::from_vertices(v.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap();
    if colors {
        m = m.with_colors(vec![[0.0, 1.0, 1.0, 1.0]; 4]).unwrap();
    }
    Arc::new(m)
}
fn box_planes() -> Vec<Plane> {
    vec![
        plane([1.0, 0.0, 0.0], 0.5),
        plane([-1.0, 0.0, 0.0], 0.5),
        plane([0.0, 1.0, 0.0], 0.5),
        plane([0.0, -1.0, 0.0], 0.5),
        plane([0.0, 0.0, 1.0], 0.25),
        plane([0.0, 0.0, -1.0], 0.25),
    ]
}
// Expected rectangle areas are authored independently of the new plane
// evaluator. They are exact center-mask shapes, not sample-wise AA or caps.
const CHARTS: [(&str, usize); 20] = [
    ("single-x", 1152),
    ("single-negative", 1152),
    ("quadrant-all", 1728),
    ("quadrant-any", 576),
    ("six-box", 1280),
    ("six-box-permuted", 1280),
    ("disjoint-any", 768),
    ("disjoint-all", 2304),
    ("coplanar-positive-zero", 0),
    ("coplanar-negative-zero", 0),
    ("six-any-neutral", 0),
    ("repeated-scaled", 1152),
    ("bound-endpoints", 1152),
    ("perspective-correct", 1536),
    ("diagonal-center", 1128),
    ("rotated-world", 1152),
    ("nonuniform-world", 1152),
    ("lit-standard", 1152),
    ("texture", 1152),
    ("vertex", 1152),
];
const EXTRA_CHARTS: [(&str, usize); 2] = [("rear-first", 1152), ("near-occluder", 1024)];
fn kept_rects(name: &str) -> Vec<Rect> {
    match name {
        "single-negative" => vec![[8, 8, 32, 56]],
        "quadrant-all" => vec![[32, 8, 56, 32]],
        "quadrant-any" => vec![[8, 8, 56, 32], [32, 32, 56, 56]],
        "six-box" | "six-box-permuted" => vec![[16, 16, 48, 48]],
        "disjoint-any" => vec![[8, 8, 24, 56], [40, 8, 56, 56]],
        "disjoint-all" => vec![],
        "coplanar-positive-zero" | "coplanar-negative-zero" | "six-any-neutral" => vec![PANEL],
        "perspective-correct" => vec![[40, 8, 56, 56]],
        "diagonal-center" => (8..56).map(|y| [y, y, 56, y + 1]).collect(),
        _ => vec![[32, 8, 56, 56]],
    }
}
fn chart_request(name: &str, draw: usize) -> Request {
    match name {
        "single-negative" => x_cut(draw, false, 32),
        "quadrant-all" | "quadrant-any" => request(
            draw,
            vec![plane([1.0, 0.0, 0.0], 0.0), plane([0.0, 1.0, 0.0], 0.0)],
            name == "quadrant-any",
        ),
        "six-box" | "six-box-permuted" | "six-any-neutral" => {
            let mut p = box_planes();
            if name == "six-box-permuted" {
                p.reverse();
            }
            request(draw, p, name == "six-any-neutral")
        }
        "disjoint-any" | "disjoint-all" => request(
            draw,
            vec![
                plane([1.0, 0.0, 0.0], -0.25),
                plane([-1.0, 0.0, 0.0], -0.25),
            ],
            name == "disjoint-any",
        ),
        "coplanar-positive-zero" => single(draw, [0.0, 0.0, 1.0], 0.0),
        "coplanar-negative-zero" => single(draw, [-0.0, 0.0, -1.0], -0.0),
        "repeated-scaled" => request(
            draw,
            vec![
                plane([2.0, 0.0, 0.0], 0.0),
                plane([0.25, 0.0, 0.0], -0.0),
                plane([2.0, 0.0, 0.0], 0.0),
            ],
            false,
        ),
        "bound-endpoints" => request(
            draw,
            vec![
                plane([1.0 / 256.0, 0.0, 0.0], 0.0),
                plane([16.0, 0.0, 0.0], 256.0),
            ],
            false,
        ),
        "perspective-correct" => single(draw, [1.0, 0.0, 0.5], 0.75),
        "diagonal-center" => single(draw, [1.0, 1.0, 0.0], 1.0 / 64.0),
        "rotated-world" => single(draw, [0.0, 0.0, 1.0], -3.0),
        _ => x_cut(draw, true, 32),
    }
}
fn chart(name: &str, baked: bool) -> (Frame, Vec<Request>) {
    let c = match name {
        "perspective-correct" => Camera::Perspective,
        "rotated-world" => Camera::Rotated,
        _ => Camera::Ortho,
    };
    let model = if name == "nonuniform-world" {
        Mat4::from_cols([
            2.0, 0.0, 0.0, 0.0, 0.0, 0.5, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.5, -0.25, 0.0, 1.0,
        ])
    } else {
        Mat4::IDENTITY
    };
    let mut f = neutral(c, name == "lit-standard");
    let mut s = Scene::new();
    let front = if name == "lit-standard" {
        lit()
    } else if name == "texture" {
        textured(small_texture(), [1.0; 3])
    } else if name == "vertex" {
        unlit([1.0; 3])
    } else {
        unlit([1.0, 0.0, 0.0])
    };
    let rear = unlit([0.0, 0.0, 1.0]);
    let rd = if name == "perspective-correct" {
        6.0
    } else {
        3.0
    };
    if name == "rear-first" {
        push(
            &mut s,
            &mut f,
            quad(c, PANEL, [rd; 2], Mat4::IDENTITY, false),
            Arc::clone(&rear),
            Mat4::IDENTITY,
            1,
        );
    }
    let q = chart_request(name, f.draws.len());
    for rect in if baked { kept_rects(name) } else { vec![PANEL] } {
        let d = if name == "perspective-correct" {
            if baked { [3.0, 4.0] } else { [2.0, 4.0] }
        } else {
            [2.0; 2]
        };
        push(
            &mut s,
            &mut f,
            quad(c, rect, d, model, name == "vertex"),
            Arc::clone(&front),
            model,
            1,
        );
    }
    if name != "rear-first" {
        push(
            &mut s,
            &mut f,
            quad(c, PANEL, [rd; 2], Mat4::IDENTITY, false),
            rear,
            Mat4::IDENTITY,
            1,
        );
    }
    if name == "near-occluder" {
        push(
            &mut s,
            &mut f,
            quad(c, COVER, [1.25; 2], Mat4::IDENTITY, false),
            unlit([0.0, 1.0, 0.0]),
            Mat4::IDENTITY,
            1,
        );
    }
    f.validate().unwrap();
    (f, vec![q])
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
    if std::env::var_os("TRIA_R98_GPU_WORLD_CLIP_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R98_ADAPTER mode={mode} samples={samples} info={a:?}");
    let l = r.device().limits();
    if !tier1 {
        assert!(
            l.max_bind_groups >= 4
                && l.max_bindings_per_bind_group >= 11
                && l.max_sampled_textures_per_shader_stage >= 8
                && l.max_samplers_per_shader_stage >= 7
                && l.max_uniform_buffers_per_shader_stage >= 4
                && l.max_storage_buffers_per_shader_stage >= 4
                && l.max_uniform_buffer_binding_size >= 256
                && l.max_buffer_size >= 256
        );
    }
    println!(
        "R98_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={} max_dimension={}",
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
        label: Some("R98 caller color target"),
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
                label: Some("R98 complete color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R98_GPU_WORLD_CLIP_EVIDENCE") {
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
            "R98_REFERENCE_MISMATCH mode={mode} name={name} role={role} first_byte={first} actual={} expected={} pixel_delta={}",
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
fn front_pixel(name: &str, x: u32, y: u32) -> Pixel {
    match name {
        "lit-standard" => PBR,
        "vertex" => CYAN,
        "texture" => match (x < 32, y < 32) {
            (true, true) => RED,
            (false, true) => GREEN,
            (true, false) => [255, 255, 0, 255],
            (false, false) => [255, 0, 255, 255],
        },
        _ => RED,
    }
}
fn expected_chart(name: &str, baked: bool) -> Vec<u8> {
    let mut out = painted(DIM, &[(PANEL, BLUE)]);
    let rects = if baked { kept_rects(name) } else { vec![PANEL] };
    for [l, t, r, b] in rects {
        for y in t..b {
            for x in l..r {
                paint(&mut out, DIM, [x, y, x + 1, y + 1], front_pixel(name, x, y));
            }
        }
    }
    if name == "near-occluder" {
        paint(&mut out, DIM, COVER, GREEN);
    }
    out
}
fn calibration(r: &mut Renderer, mode: &str, failures: &mut Vec<String>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    for (i, c) in [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
        [1.0, 1.0, 1.0],
    ]
    .into_iter()
    .enumerate()
    {
        let x = 8 + (i as u32) * 12;
        push(
            &mut s,
            &mut f,
            quad(
                Camera::Ortho,
                [x, 16, x + 12, 48],
                [2.0; 2],
                Mat4::IDENTITY,
                false,
            ),
            unlit(c),
            Mat4::IDENTITY,
            1,
        );
    }
    let t = color_target(r, DIM);
    let (a, _) = ordinary(r, &f, &t);
    raw(mode, "calibration", "ordinary", &a);
    let (b, _) = ordinary(r, &f, &t);
    raw(mode, "calibration", "ordinary-repeat", &b);
    assert_eq!(a, b);
    let rects = [
        ([8, 16, 20, 48], RED),
        ([20, 16, 32, 48], GREEN),
        ([32, 16, 44, 48], BLUE),
        ([44, 16, 56, 48], [255; 4]),
    ];
    exact_image(
        failures,
        mode,
        "calibration",
        "ordinary",
        &a,
        &painted(DIM, &rects),
    );
    println!("R98_CALIBRATION mode={mode} extrema=true nonblank=true");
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
    assert_eq!(
        qs[0].any,
        matches!(name, "quadrant-any" | "disjoint-any" | "six-any-neutral")
    );
    let t = color_target(r, DIM);
    let original: Vec<_> = f
        .draws
        .iter()
        .map(|d| {
            (
                Arc::clone(&d.mesh),
                (*d.mesh).clone(),
                Arc::clone(&d.material),
                d.model,
            )
        })
        .collect();
    let (a, st) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let (a2, st2) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &a2);
    assert_eq!(a, a2);
    assert_eq!(work(st), work(st2));
    let (b, _) = ordinary(r, &chart(name, true).0, &t);
    raw(mode, name, "baked", &b);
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
    assert_eq!(changes(&a, &b), gap, "{mode} {name} exact old gap");
    if let Some(call) = route {
        let sa = call(r, &f, &t, &qs).unwrap();
        let x = read(r, &t);
        raw(mode, name, "mapped", &x);
        let sb = call(r, &f, &t, &qs).unwrap();
        let y = read(r, &t);
        raw(mode, name, "mapped-repeat", &y);
        let mut rev = qs.clone();
        rev[0].planes.reverse();
        let sc = call(r, &f, &t, &rev).unwrap();
        let z = read(r, &t);
        raw(mode, name, "mapped-reversed", &z);
        assert_eq!(x, b);
        assert_eq!(y, b);
        assert_eq!(z, b);
        for ss in [sa, sb, sc] {
            assert_eq!(work(ss), work(st));
            assert_eq!((ss.mesh_uploads, ss.texture_uploads), (0, 0));
        }
    }
    for (d, (ptr, m, mat, model)) in f.draws.iter().zip(original) {
        assert!(Arc::ptr_eq(&d.mesh, &ptr));
        assert_eq!(&*d.mesh, &m);
        assert!(Arc::ptr_eq(&d.material, &mat));
        assert_eq!(d.model, model);
    }
    println!(
        "R98_CHART mode={mode} name={name} gap={gap} actual_mapped={} exact=true",
        route.is_some()
    );
}

const GROUP: Rect = [4, 16, 16, 48];
fn grouping(reference: bool, large: bool) -> (Frame, Vec<Request>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    let src = quad(Camera::Ortho, GROUP, [2.0; 2], Mat4::IDENTITY, false);
    let mat = if large {
        textured(budget_texture(), [1.0, 0.0, 0.0])
    } else {
        unlit([1.0, 0.0, 0.0])
    };
    push(
        &mut s,
        &mut f,
        Arc::clone(&src),
        Arc::clone(&mat),
        Mat4::IDENTITY,
        0,
    );
    for i in 0..3 {
        let model = Mat4::from_translation(Vec3::new(i as f32 * 0.625, 0.0, 0.0));
        let m = if reference && i != 1 {
            let r = if i == 0 {
                [10, 16, 16, 48]
            } else {
                [44, 16, 50, 48]
            };
            quad(Camera::Ortho, r, [2.0; 2], model, false)
        } else {
            Arc::clone(&src)
        };
        push(&mut s, &mut f, m, Arc::clone(&mat), model, 1);
    }
    f.validate().unwrap();
    (f, vec![x_cut(1, true, 10), x_cut(3, false, 50)])
}
fn cap_frame(
    count: usize,
    reference: bool,
    mesh_override: Option<Arc<MeshData>>,
) -> (Frame, Vec<Request>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    let src = mesh_override.unwrap_or_else(|| {
        quad(
            Camera::Ortho,
            if reference {
                [32, 24, 40, 40]
            } else {
                [24, 24, 40, 40]
            },
            [2.0; 2],
            Mat4::IDENTITY,
            false,
        )
    });
    let mat = unlit([1.0, 0.0, 0.0]);
    for _ in 0..count {
        push(
            &mut s,
            &mut f,
            Arc::clone(&src),
            Arc::clone(&mat),
            Mat4::IDENTITY,
            1,
        );
    }
    f.validate().unwrap();
    (f, (0..count).map(|i| x_cut(i, true, 32)).collect())
}
fn observe_group(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    route: Option<Route>,
    failures: &mut Vec<String>,
) {
    let cap = name == "request-cap";
    let (f, mut qs, bf, old, baked, gap, w) = if cap {
        let (f, q) = cap_frame(256, false, None);
        (
            f,
            q,
            cap_frame(256, true, None).0,
            painted(DIM, &[([24, 24, 40, 40], RED)]),
            painted(DIM, &[([32, 24, 40, 40], RED)]),
            128,
            (256, 1, 512, 0),
        )
    } else {
        let (f, q) = grouping(false, true);
        let tex = f.draws[0].material.texture.as_ref().unwrap();
        assert!(
            f.draws
                .iter()
                .all(|d| Arc::ptr_eq(tex, d.material.texture.as_ref().unwrap()))
        );
        assert_eq!(tex.rgba().len(), 16 * 1024 * 1024);
        let mut bf = grouping(true, false).0;
        for d in &mut bf.draws {
            d.material = Arc::clone(&f.draws[0].material);
        }
        (
            f,
            q,
            bf,
            painted(
                DIM,
                &[
                    (GROUP, RED),
                    ([24, 16, 36, 48], RED),
                    ([44, 16, 56, 48], RED),
                ],
            ),
            painted(
                DIM,
                &[
                    ([10, 16, 16, 48], RED),
                    ([24, 16, 36, 48], RED),
                    ([44, 16, 50, 48], RED),
                ],
            ),
            384,
            (3, 1, 6, 0),
        )
    };
    r.clear_cache();
    let t = color_target(r, DIM);
    let original = Arc::clone(&f.draws[0].mesh);
    let old_mesh = (*original).clone();
    let (a, st) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let (a2, st2) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &a2);
    assert_eq!(a, a2);
    assert_eq!(work(st), w);
    assert_eq!(work(st2), w);
    assert_eq!(
        (st.mesh_uploads, st.texture_uploads),
        (1, if cap { 0 } else { 1 })
    );
    assert_eq!((st2.mesh_uploads, st2.texture_uploads), (0, 0));
    if let Some(call) = route {
        // Capture selected work against original cache *before* baked geometry
        // is uploaded. Bounds count source Arc identity, not test reference meshes.
        let sa = call(r, &f, &t, &qs).unwrap();
        let x = read(r, &t);
        raw(mode, name, "mapped", &x);
        let sb = call(r, &f, &t, &qs).unwrap();
        let y = read(r, &t);
        raw(mode, name, "mapped-repeat", &y);
        qs.reverse();
        let sc = call(r, &f, &t, &qs).unwrap();
        let z = read(r, &t);
        raw(mode, name, "mapped-reversed", &z);
        let desired = (w.0, if cap { 1 } else { 3 }, w.2, w.3);
        for ss in [sa, sb, sc] {
            assert_eq!(work(ss), desired);
            assert_eq!((ss.mesh_uploads, ss.texture_uploads), (0, 0));
        }
        let (b, _) = ordinary(r, &bf, &t);
        raw(mode, name, "baked", &b);
        assert_eq!(x, b);
        assert_eq!(y, b);
        assert_eq!(z, b);
        exact_image(failures, mode, name, "baked", &b, &baked);
        assert_eq!(changes(&a, &b), gap);
    } else {
        let (b, _) = ordinary(r, &bf, &t);
        raw(mode, name, "baked", &b);
        exact_image(failures, mode, name, "baked", &b, &baked);
        assert_eq!(changes(&a, &b), gap);
    }
    exact_image(failures, mode, name, "ordinary", &a, &old);
    assert!(f.draws.iter().all(|d| Arc::ptr_eq(&original, &d.mesh)));
    assert_eq!(&*original, &old_mesh);
    println!(
        "R98_GROUP mode={mode} name={name} gap={gap} requests={} actual_mapped={} old_draws=1 mapped_draws={} cold_mesh=1 cold_texture={} warm_uploads=0 immutable=true",
        qs.len(),
        route.is_some(),
        if route.is_some() {
            if cap { 1 } else { 3 }
        } else {
            0
        },
        if cap { 0 } else { 1 }
    );
}
fn life_frame(c: Camera, selected: Option<usize>) -> Frame {
    let mut f = neutral(c, false);
    let mut sc = Scene::new();
    // Odd projection maps original physical y=24..40 to exactly y=9..25.
    let a = [4, 24, 16, 40];
    let src = quad(Camera::Ortho, a, [2.0; 2], Mat4::IDENTITY, false);
    let mat = unlit([1.0, 0.0, 0.0]);
    for i in 0..2 {
        let model = Mat4::from_translation(Vec3::new(i as f32 * 0.625, 0.0, 0.0));
        let mesh = if selected == Some(i) {
            quad(
                Camera::Ortho,
                if i == 0 {
                    [10, 24, 16, 40]
                } else {
                    [24, 24, 30, 40]
                },
                [2.0; 2],
                model,
                false,
            )
        } else {
            Arc::clone(&src)
        };
        push(&mut sc, &mut f, mesh, Arc::clone(&mat), model, 1);
    }
    f
}
fn life(r: &mut Renderer, mode: &str, route: Option<Route>, failures: &mut Vec<String>) {
    let f = life_frame(Camera::Ortho, None);
    let fa = life_frame(Camera::Ortho, Some(0));
    let fb = life_frame(Camera::Ortho, Some(1));
    let t = color_target(r, DIM);
    let (a, _) = ordinary(r, &f, &t);
    raw(mode, "life", "ordinary", &a);
    let (b, _) = ordinary(r, &fa, &t);
    raw(mode, "life", "a-baked", &b);
    let (c, _) = ordinary(r, &fb, &t);
    raw(mode, "life", "b-baked", &c);
    for (label, img, refs) in [
        (
            "ordinary",
            &a,
            [([4, 24, 16, 40], RED), ([24, 24, 36, 40], RED)],
        ),
        (
            "a-baked",
            &b,
            [([10, 24, 16, 40], RED), ([24, 24, 36, 40], RED)],
        ),
        (
            "b-baked",
            &c,
            [([4, 24, 16, 40], RED), ([24, 24, 30, 40], RED)],
        ),
    ] {
        exact_image(failures, mode, "life", label, img, &painted(DIM, &refs));
    }
    assert_eq!(changes(&a, &b), 96);
    assert_eq!(changes(&a, &c), 96);
    assert_eq!(changes(&b, &c), 192);
    if let Some(call) = route {
        for (label, q, want) in [
            ("a-mapped", x_cut(0, true, 10), &b),
            ("b-mapped", x_cut(1, false, 30), &c),
            ("a-returned", x_cut(0, true, 10), &b),
        ] {
            call(r, &f, &t, &[q]).unwrap();
            let x = read(r, &t);
            raw(mode, "life", label, &x);
            assert_eq!(&x, want);
        }
    }
    let (a2, _) = ordinary(r, &f, &t);
    raw(mode, "life", "ordinary-interlude", &a2);
    assert_eq!(a, a2);
    r.clear_cache();
    let (a3, _) = ordinary(r, &f, &t);
    raw(mode, "life", "ordinary-after-clear", &a3);
    assert_eq!(a, a3);
    if let Some(call) = route {
        call(r, &f, &t, &[x_cut(0, true, 10)]).unwrap();
        let x = read(r, &t);
        raw(mode, "life", "a-after-clear", &x);
        assert_eq!(x, b);
    }
    let os = [65, 33];
    let ot = color_target(r, os);
    let of = life_frame(Camera::Odd, None);
    let ob = life_frame(Camera::Odd, Some(0));
    let (oa, _) = ordinary(r, &of, &ot);
    raw(mode, "life", "resize-ordinary", &oa);
    let (ba, _) = ordinary(r, &ob, &ot);
    raw(mode, "life", "resize-baked", &ba);
    exact_image(
        failures,
        mode,
        "life",
        "resize-ordinary",
        &oa,
        &painted(os, &[([4, 9, 16, 25], RED), ([24, 9, 36, 25], RED)]),
    );
    exact_image(
        failures,
        mode,
        "life",
        "resize-baked",
        &ba,
        &painted(os, &[([10, 9, 16, 25], RED), ([24, 9, 36, 25], RED)]),
    );
    assert_eq!(changes(&oa, &ba), 96);
    if let Some(call) = route {
        call(r, &of, &ot, &[x_cut(0, true, 10)]).unwrap();
        let x = read(r, &ot);
        raw(mode, "life", "resize-mapped", &x);
        assert_eq!(x, ba);
    }
    let (a4, _) = ordinary(r, &f, &t);
    raw(mode, "life", "resize-return", &a4);
    assert_eq!(a, a4);
    println!(
        "R98_LIFECYCLE mode={mode} actual_mapped={} aba=true clear=true resize=65x33 exact=true",
        route.is_some()
    );
}
fn empty_control(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    push(
        &mut s,
        &mut f,
        quad(Camera::Ortho, PANEL, [2.0; 2], Mat4::IDENTITY, false),
        unlit([1.0, 0.0, 0.0]),
        Mat4::IDENTITY,
        1,
    );
    let t = color_target(r, DIM);
    let (a, st) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary", &a);
    let (b, _) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary-repeat", &b);
    assert_eq!(a, b);
    assert_eq!(a, painted(DIM, &[(PANEL, RED)]));
    if let Some(call) = route {
        let st2 = call(r, &f, &t, &[]).unwrap();
        let x = read(r, &t);
        raw(mode, "empty", "delegated", &x);
        assert_eq!(x, a);
        assert_eq!(work(st), work(st2));
    }
    println!(
        "R98_EMPTY mode={mode} actual_empty={} ordinary_exact=true",
        route.is_some()
    );
}
const DENIALS: [&str; 62] = [
    "ordinal",
    "duplicate",
    "hidden",
    "empty-draw",
    "plane-empty",
    "plane-seven",
    "plane-zero",
    "plane-small",
    "plane-large",
    "plane-nan-normal",
    "plane-infinite-normal",
    "plane-nan-constant",
    "plane-infinite-constant",
    "plane-constant-large",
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
    "model-domain",
    "behind",
    "near-cross",
    "far-cross",
    "side-cross",
    "unreferenced-depth",
    "position-domain",
    "primary-domain",
    "degenerate-face",
    "projected-collinear",
    "ambient",
    "ibl",
    "local-light",
    "fog",
    "bloom",
    "jitter",
    "camera-incoherent",
    "camera-projective",
    "radiance-budget",
    "request-budget",
    "vertex-budget",
    "index-budget",
    "texture-budget",
    "late-invalid-draw",
    "late-invalid-plane",
    "late-invalid-unbound",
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
    let m = quad(
        Camera::Ortho,
        [24, 24, 40, 40],
        [2.0; 2],
        Mat4::IDENTITY,
        false,
    );
    let mut v = m.vertices().to_vec();
    let idx = if vertices {
        let a = v[0];
        v.resize(4097, a);
        m.indices().to_vec()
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
fn plane_error(draw: usize, element: usize) -> Denial {
    err("InvalidPlane", Some(draw), Some(element))
}
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R98 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
fn observe_denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    let (mut f, mut q) = chart("single-x", false);
    let mut size = DIM;
    let mut format = FORMAT;
    let mut renderable = true;
    let mut layers = 1;
    let mut mips = 1;
    let expected = match name {
        "ordinal" => {
            q[0].draw = usize::MAX;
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
        "plane-empty" => {
            q[0].planes.clear();
            err("InvalidPlaneCount", Some(0), None)
        }
        "plane-seven" => {
            q[0].planes = vec![plane([1.0, 0.0, 0.0], 0.0); 7];
            err("InvalidPlaneCount", Some(0), None)
        }
        "plane-zero" => {
            q[0].planes[0] = plane([0.0, -0.0, 0.0], 0.0);
            plane_error(0, 0)
        }
        "plane-small" => {
            q[0].planes[0].normal = Vec3::new(1.0 / 512.0, 0.0, 0.0);
            plane_error(0, 0)
        }
        "plane-large" => {
            q[0].planes[0].normal.x = 16.125;
            plane_error(0, 0)
        }
        "plane-nan-normal" => {
            q[0].planes[0].normal.y = f32::NAN;
            plane_error(0, 0)
        }
        "plane-infinite-normal" => {
            q[0].planes[0].normal.z = f32::INFINITY;
            plane_error(0, 0)
        }
        "plane-nan-constant" => {
            q[0].planes[0].constant = f32::NAN;
            plane_error(0, 0)
        }
        "plane-infinite-constant" => {
            q[0].planes[0].constant = f32::NEG_INFINITY;
            plane_error(0, 0)
        }
        "plane-constant-large" => {
            q[0].planes[0].constant = 256.125;
            plane_error(0, 0)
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
            Arc::make_mut(&mut f.draws[0].material).normal_texture = Some(Arc::new(
                Texture::new(1, 1, vec![128, 128, 255, 255])
                    .unwrap()
                    .with_color_space(tria_render::ColorSpace::Linear),
            ));
            surface(0)
        }
        "vertex-alpha" => {
            let n = f.draws[0].mesh.vertices().len();
            Arc::make_mut(&mut f.draws[0].mesh)
                .set_colors(Some(vec![[1.0, 1.0, 1.0, 0.5]; n]))
                .unwrap();
            surface(0)
        }
        "texture-linear" => {
            Arc::make_mut(&mut f.draws[0].material).texture =
                Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()));
            surface(0)
        }
        "texture-alpha" => {
            Arc::make_mut(&mut f.draws[0].material).texture = Some(Arc::new(
                Texture::new(1, 1, vec![255, 255, 255, 128])
                    .unwrap()
                    .with_filter(TextureFilter::Nearest),
            ));
            surface(0)
        }
        "texture-mips" => {
            Arc::make_mut(&mut f.draws[0].material).texture = Some(Arc::new(
                Texture::new(2, 2, vec![255; 16])
                    .unwrap()
                    .with_filter(TextureFilter::Nearest)
                    .with_mipmaps(),
            ));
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
        "model-domain" => {
            f.draws[0]
                .set_model(Mat4::from_translation(Vec3::new(32.0, 0.0, 0.0)))
                .unwrap();
            surface(0)
        }
        "behind" => {
            (f, q) = chart("perspective-correct", false);
            edit_vertices(&mut f, 0, |v| v[0].position.z = 1.0);
            invalid_vertex(0, 0)
        }
        "near-cross" => {
            edit_vertices(&mut f, 0, |v| v[0].position.z = 1.75);
            invalid_vertex(0, 0)
        }
        "far-cross" => {
            edit_vertices(&mut f, 0, |v| v[0].position.z = -7.0);
            invalid_vertex(0, 0)
        }
        "side-cross" => {
            edit_vertices(&mut f, 0, |v| v[0].position.x = 1.25);
            invalid_vertex(0, 0)
        }
        "unreferenced-depth" => {
            edit_vertices(&mut f, 0, |v| {
                let mut a = v[0];
                a.position.z = 2.0;
                v.push(a);
            });
            invalid_vertex(0, 4)
        }
        "position-domain" => {
            edit_vertices(&mut f, 0, |v| v[0].position.x = 17.0);
            invalid_vertex(0, 0)
        }
        "primary-domain" => {
            edit_vertices(&mut f, 0, |v| v[0].uv[0] = 131072.0);
            invalid_vertex(0, 0)
        }
        "degenerate-face" => {
            let v = f.draws[0].mesh.vertices().to_vec();
            let mut idx = f.draws[0].mesh.indices().to_vec();
            idx[1] = idx[0];
            f.draws[0].mesh = Arc::new(MeshData::from_vertices(v, idx).unwrap());
            invalid_triangle(0, 0)
        }
        "projected-collinear" => {
            edit_vertices(&mut f, 0, |v| {
                v[2].position.y = v[0].position.y;
                v[2].position.x = 0.0;
                v[2].position.z = -0.25;
            });
            invalid_triangle(0, 0)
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
            f.eye = Vec3::new(1.0, 0.0, 2.0);
            err("UnsupportedProfile", None, None)
        }
        "camera-projective" => {
            (f, q) = chart("perspective-correct", false);
            f.view_projection.elements[3] = 0.125;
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
            q = vec![x_cut(0, true, 32); 257];
            err("ResourceBudget", None, None)
        }
        "vertex-budget" | "index-budget" => {
            (f, q) = cap_frame(256, false, Some(budget_mesh(name == "vertex-budget")));
            err("ResourceBudget", None, None)
        }
        "texture-budget" => {
            (f, q) = grouping(false, true);
            let extra = Arc::new(
                Texture::new(1, 1, vec![255; 4])
                    .unwrap()
                    .with_filter(TextureFilter::Nearest),
            );
            assert_eq!(extra.rgba().len(), 4);
            assert_eq!(
                f.draws[1].material.texture.as_ref().unwrap().rgba().len(),
                16 * 1024 * 1024
            );
            Arc::make_mut(&mut f.draws[2].material).texture = Some(extra);
            err("ResourceBudget", None, None)
        }
        "late-invalid-draw" => {
            q.push(x_cut(usize::MAX, true, 32));
            err("InvalidDraw", Some(usize::MAX), None)
        }
        "late-invalid-plane" => {
            q.push(request(
                1,
                vec![plane([1.0, 0.0, 0.0], 0.0), plane([0.0; 3], 0.0)],
                true,
            ));
            plane_error(1, 1)
        }
        "late-invalid-unbound" => {
            edit_vertices(&mut f, 1, |v| v[0].position.z = -7.0);
            invalid_vertex(1, 0)
        }
        "target-budget" => {
            size = [2049, 2048];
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
        "consumed-backend" => err("Backend", None, None),
        "tier1" => err("UnsupportedTier", None, None),
        _ => unreachable!(),
    };
    assert_eq!(
        f.validate().is_err(),
        name == "invalid-frame",
        "{name} portable frame"
    );
    let t = target(r, size, format, renderable, layers, mips);
    let sentinel = seed(r, &t);
    let before = read(r, &t);
    raw(mode, name, "deny-before", &before);
    assert_eq!(before, sentinel);
    if name == "consumed-backend" {
        real_fault(r);
        println!("R98_BACKEND mode={mode} real_callback=true consumed_once=true");
    }
    let observed = route.map(|call| call(r, &f, &t, &q).unwrap_err());
    let after = read(r, &t);
    raw(mode, name, "deny-after", &after);
    assert_eq!(before, after);
    if let Some(o) = observed {
        assert_eq!(o, expected, "{mode} {name}");
    }
    let fmt = |v: Option<usize>| v.map_or_else(|| "none".to_string(), |i| i.to_string());
    println!(
        "R98_DENIAL mode={mode} name={name} expected={} ordinal={} element={} observed={} bytes={} unchanged=true",
        expected.kind,
        fmt(expected.ordinal),
        fmt(expected.element),
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
    if name == "late-invalid-plane" {
        // Same caller target, no clear_cache or hidden route after late atomic rejection.
        let (f, q) = chart("single-x", false);
        let (a, _) = ordinary(r, &f, &t);
        raw(mode, "late-return", "ordinary", &a);
        assert_eq!(a, expected_chart("single-x", false));
        if let Some(call) = route {
            call(r, &f, &t, &q).unwrap();
            let x = read(r, &t);
            raw(mode, "late-return", "mapped", &x);
            assert_eq!(x, expected_chart("single-x", true));
        }
        let (b, _) = ordinary(r, &f, &t);
        raw(mode, "late-return", "ordinary-repeat", &b);
        assert_eq!(a, b);
        println!(
            "R98_LATE_RETURN mode={mode} actual_mapped={} original_target=true no_clear=true",
            route.is_some()
        );
    }
}
fn msaa_denial(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R98 actual MSAA color rejection"),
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
    let (f, q) = chart("single-x", false);
    let observed = route.map(|call| call(r, &f, &t, &q).unwrap_err());
    resolve(r, wgpu::LoadOp::Load);
    let after = read(r, &resolved);
    raw(mode, "msaa-target", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = observed {
        assert_eq!(e, err("InvalidTarget", None, None));
    }
    println!(
        "R98_DENIAL mode={mode} name=msaa-target expected=InvalidTarget ordinal=none element=none observed={} bytes={} unchanged=true",
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}

fn recovery(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let (f, qs) = chart("single-x", false);
    let (bf, _) = chart("single-x", true);
    let t = color_target(r, DIM);
    let x = route.map(|call| {
        call(r, &f, &t, &qs).unwrap();
        let x = read(r, &t);
        raw(mode, "recovery", "mapped", &x);
        x
    });
    let (b, _) = ordinary(r, &bf, &t);
    raw(mode, "recovery", "baked", &b);
    if let Some(x) = x {
        assert_eq!(x, b);
    }
    let (a, _) = ordinary(r, &f, &t);
    raw(mode, "recovery", "ordinary", &a);
    assert_eq!(a, expected_chart("single-x", false));
    assert_eq!(b, expected_chart("single-x", true));
    assert_eq!(changes(&a, &b), 1152);
    println!(
        "R98_RECOVERY mode={mode} actual_mapped={} no_clear=true",
        route.is_some()
    );
}
pub fn run(route: Option<Route>) {
    let mut failures = Vec::new();
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, samples, false);
        calibration(&mut r, mode, &mut failures);
        for (name, gap) in CHARTS.into_iter().chain(EXTRA_CHARTS) {
            observe_chart(&mut r, mode, name, gap, route, &mut failures);
        }
        for name in ["original-ordinals", "request-cap"] {
            observe_group(&mut r, mode, name, route, &mut failures);
        }
        life(&mut r, mode, route, &mut failures);
        empty_control(&mut r, mode, route);
        msaa_denial(&mut r, mode, route);
        for name in DENIALS {
            observe_denial(&mut r, mode, name, route);
        }
        // No clear/cache reset before first return after genuine consumed callback.
        observe_denial(&mut r, mode, "consumed-backend", route);
        recovery(&mut r, mode, route);
        println!(
            "R98_PROFILE mode={mode} actual_mapped={} charts=22 intended=19 healthy=3 groups=2 denials=64",
            route.is_some()
        );
    }
    let mut r = renderer("tier1", 1, true);
    empty_control(&mut r, "tier1", route);
    observe_denial(&mut r, "tier1", "tier1", route);
    assert!(
        failures.is_empty(),
        "R98 independent reference mismatches:\n{}",
        failures.join("\n")
    );
    println!(
        "R98_TERMINAL actual_mapped={} charts=44 intended=38 healthy=6 groups=4 denials=129",
        route.is_some()
    );
}

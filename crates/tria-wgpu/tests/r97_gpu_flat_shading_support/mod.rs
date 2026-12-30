//! R97 native indexed geometric normals: independent baked faces and old authored controls.
//! No dependency on the prospective API in this module.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, DirectionalLight, Draw, Fog, Frame, IblData, Material, NodeShadows, PointLight,
    ShadingModel, Texture, TextureFilter, TextureTransform, ToneMapMode,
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
const OLD_A: Pixel = [80, 80, 236, 255];
const OLD_B: Pixel = [175, 80, 236, 255];
const FACE: [Pixel; 2] = [[210, 179, 210, 255], [45, 179, 210, 255]];
const LAMBERT: [Pixel; 2] = [[159, 123, 119, 255], [63, 47, 45, 255]];
const LAMBERT_OLD: Pixel = [116, 89, 86, 255];
const GGX: [Pixel; 2] = [[160, 128, 230, 255], [64, 50, 95, 255]];
const GGX_OLD: Pixel = [117, 93, 170, 255];
const PANEL: Rect = [16, 16, 48, 48];
const OCCLUDER: Rect = [24, 24, 40, 40];

/// Stable projection of the proposed native API. Old mode never calls a missing API.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Denial {
    /// Exact typed variant.
    pub kind: &'static str,
    /// Original draw ordinal.
    pub ordinal: Option<usize>,
    /// Original vertex or triangle index, depending on kind.
    pub element: Option<usize>,
}
type Route = fn(&mut Renderer, &Frame, &wgpu::Texture, &[usize]) -> Result<Stats, Denial>;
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
    let eye = w.transform_point(Vec3::ZERO).unwrap();
    (w, p, eye)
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
            direction: w.transform_vector(Vec3::new(0.6, 0.0, 0.8)),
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
    let n = s.add_root(Node::new("R97 indexed crease")).unwrap();
    f.draws.push(
        Draw::new(n, mesh, mat, model)
            .unwrap()
            .with_shadows(NO_SHADOWS)
            .with_layer_mask(layer),
    );
}
fn unit(v: [f64; 3]) -> Vec3 {
    let l = v.iter().map(|x| x * x).sum::<f64>().sqrt();
    assert!(l > 0.0 && l.is_finite());
    Vec3::new((v[0] / l) as f32, (v[1] / l) as f32, (v[2] / l) as f32)
}
fn unlit(c: [f32; 3]) -> Arc<Material> {
    Arc::new(Material {
        base_color: [c[0], c[1], c[2], 1.0],
        unlit: true,
        ..Default::default()
    })
}
fn normal_mat(double: bool) -> Arc<Material> {
    Arc::new(Material {
        shading_model: ShadingModel::Normal,
        roughness: 1.0,
        specular: 0.0,
        double_sided: double,
        ..Default::default()
    })
}
fn pbr(spec: bool, vertex: bool, texture: Option<Arc<Texture>>) -> Arc<Material> {
    let rgb = if spec {
        [50.0 / 128.0, 30.0 / 128.0, 115.0 / 128.0]
    } else if vertex {
        [49.0 / 64.0, 28.0 / 128.0, 26.0 / 128.0]
    } else {
        [49.0 / 128.0, 28.0 / 128.0, 26.0 / 128.0]
    };
    Arc::new(Material {
        base_color: [rgb[0], rgb[1], rgb[2], 1.0],
        roughness: 1.0,
        metallic: 0.0,
        ior: 1.5,
        specular: if spec { 1.0 } else { 0.0 },
        texture,
        ..Default::default()
    })
}
fn small_texture() -> Arc<Texture> {
    Arc::new(
        Texture::new(2, 1, vec![255, 255, 255, 255, 255, 0, 255, 255])
            .unwrap()
            .with_filter(TextureFilter::Nearest),
    )
}
fn budget_texture() -> Arc<Texture> {
    let t = Texture::new(2048, 2048, vec![255; 16 * 1024 * 1024])
        .unwrap()
        .with_filter(TextureFilter::Nearest);
    Arc::new(t)
}
fn quad(rect: Rect, depth: f32) -> Arc<MeshData> {
    let [l, t, r, b] = rect;
    let v = [(l, b), (r, b), (r, t), (l, t)].map(|(x, y)| Vertex {
        position: Vec3::new(x as f32 / 32.0 - 1.0, 1.0 - y as f32 / 32.0, -depth),
        normal: Vec3::Z,
        uv: [0.5; 2],
    });
    Arc::new(MeshData::from_vertices(v.to_vec(), vec![0, 1, 2, 0, 2, 3]).unwrap())
}
// The source has precisely six shared vertices and four triangles. The central
// edge shares positions, UV and authored normals; only the geometric face plane
// differs. A positive nonuniform model is compensated at authoring, not by a
// runtime normal helper. The four planes remain exact dyadic coordinates.
fn crease(
    rect: Rect,
    authored: u8,
    reverse: bool,
    nonuniform: bool,
    vertex_color: bool,
) -> Arc<MeshData> {
    let [l, t, r, b] = rect;
    let c = (l + r) / 2;
    let n = match authored {
        0 => unit([-7.0, -7.0, 16.0]),
        1 => unit([7.0, -7.0, 16.0]),
        _ => Vec3::ZERO,
    };
    let mut v = Vec::new();
    for (x, y, u, vv) in [
        (l, b, 0.0, 1.0),
        (c, b, 0.5, 1.0),
        (r, b, 1.0, 1.0),
        (l, t, 0.0, 0.0),
        (c, t, 0.5, 0.0),
        (r, t, 1.0, 0.0),
    ] {
        let xx = x as f32 / 32.0 - 1.0;
        let yy = 1.0 - y as f32 / 32.0;
        let z = -2.5 + (xx - (c as f32 / 32.0 - 1.0)).abs() - 0.625 * yy;
        let pos = if nonuniform {
            Vec3::new(xx * 0.5, yy * 2.0, z)
        } else {
            Vec3::new(xx, yy, z)
        };
        let normal = if nonuniform {
            Vec3::new(n.x * 2.0, n.y * 0.5, n.z)
        } else {
            n
        };
        v.push(Vertex {
            position: pos,
            normal,
            uv: [u, vv],
        });
    }
    let mut idx = vec![0, 1, 4, 0, 4, 3, 1, 2, 5, 1, 5, 4];
    if reverse {
        for tri in idx.as_chunks_mut::<3>().0 {
            tri.swap(1, 2);
        }
    }
    let mut m = MeshData::from_vertices(v, idx).unwrap();
    if vertex_color {
        m = m.with_colors(vec![[0.5, 1.0, 1.0, 1.0]; 6]).unwrap();
    }
    assert_eq!((m.vertices().len(), m.indices().len()), (6, 12));
    Arc::new(m)
}
// Independent test-only authored reference: widened cross from actual source
// object positions, correct the sign to the camera hemisphere (local +Z in
// these intentionally constructed camera/model pairs), duplicate each indexed
// triangle's original attributes. No proposed API, shader or product helper.
fn baked(mesh: &MeshData) -> Arc<MeshData> {
    let mut out = Vec::new();
    let mut idx = Vec::new();
    let mut colors = Vec::new();
    for tri in mesh.indices().as_chunks::<3>().0 {
        let a = mesh.vertices()[tri[0] as usize].position;
        let b = mesh.vertices()[tri[1] as usize].position;
        let c = mesh.vertices()[tri[2] as usize].position;
        let p = [
            f64::from(b.x) - f64::from(a.x),
            f64::from(b.y) - f64::from(a.y),
            f64::from(b.z) - f64::from(a.z),
        ];
        let q = [
            f64::from(c.x) - f64::from(a.x),
            f64::from(c.y) - f64::from(a.y),
            f64::from(c.z) - f64::from(a.z),
        ];
        let mut n = [
            p[1] * q[2] - p[2] * q[1],
            p[2] * q[0] - p[0] * q[2],
            p[0] * q[1] - p[1] * q[0],
        ];
        if n[2] < 0.0 {
            n = n.map(|v| -v);
        }
        let n = unit(n);
        for &i in tri {
            let mut v = mesh.vertices()[i as usize];
            v.normal = n;
            idx.push(out.len() as u32);
            out.push(v);
            if let Some(c) = mesh.colors() {
                colors.push(c[i as usize]);
            }
        }
    }
    let mut result = MeshData::from_vertices(out, idx).unwrap();
    if mesh.colors().is_some() {
        result = result.with_colors(colors).unwrap();
    }
    assert_eq!(result.vertices().len(), 12);
    for (&i, &j) in mesh.indices().iter().zip(result.indices()) {
        let a = mesh.vertices()[i as usize];
        let b = result.vertices()[j as usize];
        assert_eq!((a.position, a.uv), (b.position, b.uv));
    }
    Arc::new(result)
}
const CHARTS: [(&str, usize); 12] = [
    ("normal-a", 1024),
    ("normal-b", 1024),
    ("zero-authored", 0),
    ("lambert", 1024),
    ("ggx", 1024),
    ("vertex-color", 1024),
    ("base-texture", 1024),
    ("rear-double", 1024),
    ("rear-culled", 0),
    ("rotated-camera", 1024),
    ("nonuniform-model", 1024),
    ("occluder", 768),
];
fn chart(name: &str, reference: bool) -> Frame {
    let c = if name == "rotated-camera" {
        Camera::Rotated
    } else {
        Camera::Ortho
    };
    let lit = matches!(name, "lambert" | "ggx" | "vertex-color" | "base-texture");
    let mut f = neutral(c, lit);
    let mut sc = Scene::new();
    let nonuniform = name == "nonuniform-model";
    let mesh = crease(
        PANEL,
        if name == "normal-b" {
            1
        } else if name == "zero-authored" {
            2
        } else {
            0
        },
        matches!(name, "rear-double" | "rear-culled"),
        nonuniform,
        name == "vertex-color",
    );
    let mat = if lit {
        pbr(
            name == "ggx",
            name == "vertex-color",
            if name == "base-texture" {
                Some(small_texture())
            } else {
                None
            },
        )
    } else {
        normal_mat(name == "rear-double")
    };
    let model = if nonuniform {
        Mat4::from_scale(Vec3::new(2.0, 0.5, 1.0))
    } else {
        camera(c).0
    };
    push(
        &mut sc,
        &mut f,
        if reference { baked(&mesh) } else { mesh },
        mat,
        model,
        1,
    );
    if name == "occluder" {
        push(
            &mut sc,
            &mut f,
            quad(OCCLUDER, 1.25),
            unlit([1.0, 0.0, 1.0]),
            Mat4::IDENTITY,
            1,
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
    if std::env::var_os("TRIA_R97_GPU_FLAT_SHADING_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R97_ADAPTER mode={mode} samples={samples} info={a:?}");
    let l = r.device().limits();
    if !tier1 {
        assert!(
            l.max_bind_groups >= 4
                && l.max_bindings_per_bind_group >= 10
                && l.max_sampled_textures_per_shader_stage >= 8
                && l.max_samplers_per_shader_stage >= 7
                && l.max_uniform_buffers_per_shader_stage >= 3
                && l.max_storage_buffers_per_shader_stage >= 4
                && l.max_uniform_buffer_binding_size >= 256
                && l.max_buffer_size >= 256
        );
    }
    println!(
        "R97_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={} max_dimension={}",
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
        label: Some("R97 caller color target"),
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
                label: Some("R97 complete color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R97_GPU_FLAT_SHADING_EVIDENCE") {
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
        "R97_REFERENCE_MISMATCH mode={mode} name={name} field={field} actual={actual:?} expected={expected:?}"
    );
    println!("{diagnostic}");
    failures.push(diagnostic);
    false
}

fn paint(out: &mut [u8], size: Size, rect: Rect, c: Pixel) {
    let [l, t, r, b] = rect;
    for y in t..b {
        for x in l..r {
            let i = ((y * size[0] + x) * 4) as usize;
            out[i..i + 4].copy_from_slice(&c);
        }
    }
}
fn panels(size: Size, rects: &[(Rect, [Pixel; 2])], cover: Option<Rect>) -> Vec<u8> {
    let mut out = BLACK.repeat((size[0] * size[1]) as usize);
    for &(r, col) in rects {
        let c = (r[0] + r[2]) / 2;
        paint(&mut out, size, [r[0], r[1], c, r[3]], col[0]);
        paint(&mut out, size, [c, r[1], r[2], r[3]], col[1]);
    }
    if let Some(r) = cover {
        paint(&mut out, size, r, MAGENTA);
    }
    out
}
fn expected_chart(name: &str, b: bool) -> Vec<u8> {
    let c = match name {
        "rear-culled" => [BLACK; 2],
        "zero-authored" => FACE,
        "lambert" | "vertex-color" => {
            if b {
                LAMBERT
            } else {
                [LAMBERT_OLD; 2]
            }
        }
        "ggx" => {
            if b {
                GGX
            } else {
                [GGX_OLD; 2]
            }
        }
        "base-texture" => {
            if b {
                [LAMBERT[0], [63, 0, 45, 255]]
            } else {
                [LAMBERT_OLD, [116, 0, 86, 255]]
            }
        }
        _ => {
            if b {
                FACE
            } else if name == "normal-b" {
                [OLD_B; 2]
            } else {
                [OLD_A; 2]
            }
        }
    };
    panels(
        DIM,
        &[(PANEL, c)],
        if name == "occluder" {
            Some(OCCLUDER)
        } else {
            None
        },
    )
}
fn exact_image(
    failures: &mut Vec<String>,
    mode: &str,
    name: &str,
    role: &str,
    got: &[u8],
    want: &[u8],
) {
    let delta = changes(got, want);
    reference_eq(failures, mode, name, role, delta, 0);
}
fn calibration(r: &mut Renderer, mode: &str, failures: &mut Vec<String>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut s = Scene::new();
    let spans = [[0, 0, 20, 64], [20, 0, 44, 64], [44, 0, 64, 64]];
    let vals = [0.0, 0.25, 1.0];
    let mut expected = BLACK.repeat((SIZE * SIZE) as usize);
    for (i, &rect) in spans.iter().enumerate() {
        push(
            &mut s,
            &mut f,
            quad(rect, 2.0),
            unlit([vals[i]; 3]),
            Mat4::IDENTITY,
            1,
        );
        let code = [0, 137, 255][i];
        paint(&mut expected, DIM, rect, [code, code, code, 255]);
    }
    let t = color_target(r, DIM);
    let (a, _) = ordinary(r, &f, &t);
    raw(mode, "calibration", "flat", &a);
    let (b, _) = ordinary(r, &f, &t);
    raw(mode, "calibration", "repeat", &b);
    assert_eq!(a, b);
    exact_image(failures, mode, "calibration", "exact", &a, &expected);
    println!("R97_CALIBRATION mode={mode} codes=0,137,255 literal_repeat=true");
}
fn observe_chart(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    gap: usize,
    route: Option<Route>,
    failures: &mut Vec<String>,
) {
    let f = chart(name, false);
    let bf = chart(name, true);
    let t = color_target(r, DIM);
    let src = Arc::clone(&f.draws[0].mesh);
    let original = (*src).clone();
    let (a, st) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let (a2, s2) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &a2);
    assert_eq!(a, a2);
    assert_eq!(work(st), work(s2));
    assert_eq!(s2.mesh_uploads, 0);
    assert_eq!(s2.texture_uploads, 0);
    let (b, _) = ordinary(r, &bf, &t);
    raw(mode, name, "baked", &b);
    exact_image(
        failures,
        mode,
        name,
        "ordinary-code",
        &a,
        &expected_chart(name, false),
    );
    exact_image(
        failures,
        mode,
        name,
        "baked-code",
        &b,
        &expected_chart(name, true),
    );
    assert_eq!(changes(&a, &b), gap);
    assert_eq!(
        (st.instances, st.triangles, st.shadow_draws),
        if name == "occluder" {
            (2, 6, 0)
        } else {
            (1, 4, 0)
        }
    );
    if let Some(call) = route {
        let m = call(r, &f, &t, &[0]).unwrap();
        let x = read(r, &t);
        raw(mode, name, "mapped", &x);
        let m2 = call(r, &f, &t, &[0]).unwrap();
        let y = read(r, &t);
        raw(mode, name, "mapped-repeat", &y);
        assert_eq!(x, b);
        assert_eq!(y, b);
        assert_eq!(work(m), work(st));
        assert_eq!(work(m), work(m2));
        assert_eq!(
            (
                m.mesh_uploads,
                m.texture_uploads,
                m2.mesh_uploads,
                m2.texture_uploads
            ),
            (0, 0, 0, 0)
        );
    }
    assert!(Arc::ptr_eq(&src, &f.draws[0].mesh));
    assert_eq!(&*src, &original);
    println!(
        "R97_CHART mode={mode} name={name} gap={gap} actual_mapped={} instances={} triangles={} source_indices=12 immutable=true",
        route.is_some(),
        st.instances,
        st.triangles
    );
}
const BASE_GROUP: Rect = [4, 16, 16, 48];
fn grouping(reference: bool, large: bool) -> (Frame, Vec<usize>) {
    let mut f = neutral(Camera::Ortho, true);
    let mut sc = Scene::new();
    let src = crease(BASE_GROUP, 0, false, false, false);
    let face = baked(&src);
    let m = pbr(
        false,
        false,
        if large { Some(budget_texture()) } else { None },
    );
    // Hidden ordinal0 not present in the packed draw table. A/C requests
    // straddle ordinary B in the same source mesh/material instanced batch.
    push(
        &mut sc,
        &mut f,
        Arc::clone(&src),
        Arc::clone(&m),
        Mat4::IDENTITY,
        0,
    );
    for i in 0..3 {
        let mm = if reference && i != 1 {
            Arc::clone(&face)
        } else {
            Arc::clone(&src)
        };
        push(
            &mut sc,
            &mut f,
            mm,
            Arc::clone(&m),
            Mat4::from_translation(Vec3::new(i as f32 * 0.625, 0.0, 0.0)),
            1,
        );
    }
    f.validate().unwrap();
    (f, vec![1, 3])
}
fn cap_frame(
    count: usize,
    reference: bool,
    mesh_override: Option<Arc<MeshData>>,
) -> (Frame, Vec<usize>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut sc = Scene::new();
    let src = mesh_override.unwrap_or_else(|| crease([24, 24, 40, 40], 0, false, false, false));
    let src = if reference { baked(&src) } else { src };
    let mat = normal_mat(false);
    for _ in 0..count {
        push(
            &mut sc,
            &mut f,
            Arc::clone(&src),
            Arc::clone(&mat),
            Mat4::IDENTITY,
            1,
        );
    }
    f.validate().unwrap();
    (f, (0..count).collect())
}
fn observe_group(
    r: &mut Renderer,
    mode: &str,
    name: &str,
    route: Option<Route>,
    failures: &mut Vec<String>,
) {
    let cap = name == "request-cap";
    let (f, mut qs, bf, old_img, baked_img, gap, w) = if cap {
        let (f, q) = cap_frame(256, false, None);
        (
            f,
            q,
            cap_frame(256, true, None).0,
            panels(DIM, &[([24, 24, 40, 40], [OLD_A; 2])], None),
            panels(DIM, &[([24, 24, 40, 40], FACE)], None),
            256,
            (256, 1, 1024, 0),
        )
    } else {
        let (f, q) = grouping(false, true);
        // Exact shared logical 16MiB Arc across all original draws, including hidden.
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
        let rects: [[u32; 4]; 3] =
            std::array::from_fn(|i| [4 + 20 * i as u32, 16, 16 + 20 * i as u32, 48]);
        (
            f,
            q,
            bf,
            panels(
                DIM,
                &[
                    (rects[0], [LAMBERT_OLD; 2]),
                    (rects[1], [LAMBERT_OLD; 2]),
                    (rects[2], [LAMBERT_OLD; 2]),
                ],
                None,
            ),
            panels(
                DIM,
                &[
                    (rects[0], LAMBERT),
                    (rects[1], [LAMBERT_OLD; 2]),
                    (rects[2], LAMBERT),
                ],
                None,
            ),
            768,
            (3, 1, 12, 0),
        )
    };
    r.clear_cache();
    let t = color_target(r, DIM);
    let original = Arc::clone(&f.draws[0].mesh);
    let old_mesh = (*original).clone();
    let (a, s) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary", &a);
    let (a2, s2) = ordinary(r, &f, &t);
    raw(mode, name, "ordinary-repeat", &a2);
    assert_eq!(a, a2);
    assert_eq!(work(s), w);
    assert_eq!(work(s2), w);
    assert_eq!(
        (s.mesh_uploads, s.texture_uploads),
        (1, if cap { 0 } else { 1 })
    );
    assert_eq!((s2.mesh_uploads, s2.texture_uploads), (0, 0));
    let (b, _) = ordinary(r, &bf, &t);
    raw(mode, name, "baked", &b);
    exact_image(failures, mode, name, "ordinary-code", &a, &old_img);
    exact_image(failures, mode, name, "baked-code", &b, &baked_img);
    assert_eq!(changes(&a, &b), gap);
    if let Some(call) = route {
        let s3 = call(r, &f, &t, &qs).unwrap();
        let x = read(r, &t);
        raw(mode, name, "mapped", &x);
        let s4 = call(r, &f, &t, &qs).unwrap();
        let y = read(r, &t);
        raw(mode, name, "mapped-repeat", &y);
        qs.reverse();
        let s5 = call(r, &f, &t, &qs).unwrap();
        let z = read(r, &t);
        raw(mode, name, "mapped-reversed", &z);
        assert_eq!(x, b);
        assert_eq!(y, b);
        assert_eq!(z, b);
        let desired = (w.0, if cap { 1 } else { 3 }, w.2, w.3);
        for st in [s3, s4, s5] {
            assert_eq!(work(st), desired);
            assert_eq!((st.mesh_uploads, st.texture_uploads), (0, 0));
        }
    }
    assert!(f.draws.iter().all(|d| Arc::ptr_eq(&original, &d.mesh)));
    assert_eq!(&*original, &old_mesh);
    println!(
        "R97_GROUP mode={mode} name={name} gap={gap} requests={} actual_mapped={} old_draws=1 mapped_draws={} cold_mesh=1 cold_texture={} warm_uploads=0 immutable=true",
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
fn life_frame(c: Camera, sel: Option<usize>) -> Frame {
    let mut f = neutral(c, false);
    let mut sc = Scene::new();
    let src = crease([4, 24, 16, 40], 0, false, false, false);
    let face = baked(&src);
    let mat = normal_mat(false);
    for i in 0..2 {
        push(
            &mut sc,
            &mut f,
            if sel == Some(i) {
                Arc::clone(&face)
            } else {
                Arc::clone(&src)
            },
            Arc::clone(&mat),
            Mat4::from_translation(Vec3::new(i as f32 * 0.625, 0.0, 0.0)),
            1,
        );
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
    let (aa, _) = ordinary(r, &fa, &t);
    raw(mode, "life", "a-baked", &aa);
    let (bb, _) = ordinary(r, &fb, &t);
    raw(mode, "life", "b-baked", &bb);
    let rs = [[4, 24, 16, 40], [24, 24, 36, 40]];
    for (name, img, cs) in [
        ("ordinary", &a, [[OLD_A; 2]; 2]),
        ("a-baked", &aa, [FACE, [OLD_A; 2]]),
        ("b-baked", &bb, [[OLD_A; 2], FACE]),
    ] {
        exact_image(
            failures,
            mode,
            "life",
            name,
            img,
            &panels(DIM, &[(rs[0], cs[0]), (rs[1], cs[1])], None),
        );
    }
    assert_eq!(changes(&a, &aa), 192);
    assert_eq!(changes(&a, &bb), 192);
    assert_eq!(changes(&aa, &bb), 384);
    if let Some(call) = route {
        for (name, i, want) in [
            ("a-mapped", 0, &aa),
            ("b-mapped", 1, &bb),
            ("a-returned", 0, &aa),
        ] {
            call(r, &f, &t, &[i]).unwrap();
            let x = read(r, &t);
            raw(mode, "life", name, &x);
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
        call(r, &f, &t, &[0]).unwrap();
        let x = read(r, &t);
        raw(mode, "life", "a-after-clear", &x);
        assert_eq!(x, aa);
    }
    let oddsize = [65, 33];
    let ot = color_target(r, oddsize);
    let of = life_frame(Camera::Odd, None);
    let ob = life_frame(Camera::Odd, Some(0));
    let (o, _) = ordinary(r, &of, &ot);
    raw(mode, "life", "resize-ordinary", &o);
    let (b, _) = ordinary(r, &ob, &ot);
    raw(mode, "life", "resize-baked", &b);
    let rr = [[4, 9, 16, 25], [24, 9, 36, 25]];
    exact_image(
        failures,
        mode,
        "life",
        "resize-ordinary",
        &o,
        &panels(oddsize, &[(rr[0], [OLD_A; 2]), (rr[1], [OLD_A; 2])], None),
    );
    exact_image(
        failures,
        mode,
        "life",
        "resize-baked",
        &b,
        &panels(oddsize, &[(rr[0], FACE), (rr[1], [OLD_A; 2])], None),
    );
    assert_eq!(changes(&o, &b), 192);
    if let Some(call) = route {
        call(r, &of, &ot, &[0]).unwrap();
        let x = read(r, &ot);
        raw(mode, "life", "resize-mapped", &x);
        assert_eq!(x, b);
    }
    let (a4, _) = ordinary(r, &f, &t);
    raw(mode, "life", "resize-return", &a4);
    assert_eq!(a, a4);
    println!(
        "R97_LIFECYCLE mode={mode} actual_mapped={} aba=true clear=true resize=65x33 exact=true",
        route.is_some()
    );
}
fn empty_control(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let mut f = neutral(Camera::Ortho, false);
    let mut sc = Scene::new();
    push(
        &mut sc,
        &mut f,
        quad(PANEL, 2.0),
        unlit([1.0, 0.0, 1.0]),
        Mat4::IDENTITY,
        1,
    );
    let t = color_target(r, DIM);
    let (a, st) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary", &a);
    let (b, _) = ordinary(r, &f, &t);
    raw(mode, "empty", "ordinary-repeat", &b);
    assert_eq!(a, b);
    let expected = panels(DIM, &[(PANEL, [MAGENTA; 2])], None);
    assert_eq!(a, expected);
    if let Some(call) = route {
        let st2 = call(r, &f, &t, &[]).unwrap();
        let x = read(r, &t);
        raw(mode, "empty", "delegated", &x);
        assert_eq!(x, a);
        assert_eq!(work(st), work(st2));
    }
    println!(
        "R97_EMPTY mode={mode} actual_empty={} ordinary_exact=true",
        route.is_some()
    );
}

const DENIALS: [&str; 53] = [
    "ordinal",
    "duplicate",
    "hidden",
    "empty-draw",
    "selected-unlit",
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
    "camera-perspective",
    "camera-incoherent",
    "radiance-budget",
    "request-budget",
    "vertex-budget",
    "index-budget",
    "texture-budget",
    "late-invalid-draw",
    "late-invalid-geometry",
    "late-invalid-unbound",
    "target-budget",
    "wrong-format",
    "missing-render-usage",
    "array-target",
    "mip-target",
    "invalid-frame",
    "consumed-backend",
];
fn edit_vertices(f: &mut Frame, i: usize, edit: impl FnOnce(&mut Vec<Vertex>)) {
    let m = &f.draws[i].mesh;
    let mut v = m.vertices().to_vec();
    let idx = m.indices().to_vec();
    edit(&mut v);
    f.draws[i].mesh = Arc::new(MeshData::from_vertices(v, idx).unwrap());
}
fn budget_mesh(vertices: bool) -> Arc<MeshData> {
    let m = crease([24, 24, 40, 40], 0, false, false, false);
    let mut v = m.vertices().to_vec();
    let idx = if vertices {
        let a = v[0];
        v.resize(4097, a);
        m.indices().to_vec()
    } else {
        [0, 1, 4].repeat(4097)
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
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R97 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
fn observe_denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    let mut f = chart("normal-a", false);
    let mut q = vec![0];
    let mut size = DIM;
    let mut format = FORMAT;
    let mut renderable = true;
    let mut layers = 1;
    let mut mips = 1;
    let expected = match name {
        "ordinal" => {
            q[0] = usize::MAX;
            err("InvalidDraw", Some(usize::MAX), None)
        }
        "duplicate" => {
            q.push(0);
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
        "selected-unlit" => {
            f.draws[0].material = unlit([1.0; 3]);
            surface(0)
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
            Arc::make_mut(&mut f.draws[0].material).shading_model = ShadingModel::Physical;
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
                    .with_color_space(ColorSpace::Linear),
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
            f = chart("lambert", false);
            Arc::make_mut(&mut f.draws[0].material).texture =
                Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()));
            surface(0)
        }
        "texture-alpha" => {
            f = chart("lambert", false);
            Arc::make_mut(&mut f.draws[0].material).texture = Some(Arc::new(
                Texture::new(1, 1, vec![255, 255, 255, 128])
                    .unwrap()
                    .with_filter(TextureFilter::Nearest),
            ));
            surface(0)
        }
        "texture-mips" => {
            f = chart("lambert", false);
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
            edit_vertices(&mut f, 0, |v| v[0].position.z = 1.0);
            invalid_vertex(0, 0)
        }
        "near-cross" => {
            edit_vertices(&mut f, 0, |v| v[0].position.z = -0.25);
            invalid_vertex(0, 0)
        }
        "far-cross" => {
            edit_vertices(&mut f, 0, |v| v[0].position.z = -9.0);
            invalid_vertex(0, 0)
        }
        "unreferenced-depth" => {
            edit_vertices(&mut f, 0, |v| {
                let mut a = v[0];
                a.position.z = 0.0;
                v.push(a);
            });
            invalid_vertex(0, 6)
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
                v[4].position.y = v[0].position.y;
                v[4].position.x = v[1].position.x;
                v[4].position.z = -3.0;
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
        "camera-perspective" => {
            let mut p = neutral(Camera::Perspective, false);
            p.draws = f.draws;
            f = p;
            err("UnsupportedProfile", None, None)
        }
        "camera-incoherent" => {
            f.eye = Vec3::new(1.0, 0.0, 0.0);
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
            q = vec![0; 257];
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
            q.push(usize::MAX);
            err("InvalidDraw", Some(usize::MAX), None)
        }
        "late-invalid-geometry" | "late-invalid-unbound" => {
            f = life_frame(Camera::Ortho, None);
            edit_vertices(&mut f, 1, |v| v[0].position.z = -9.0);
            if name == "late-invalid-geometry" {
                q.push(1);
            }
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
        println!("R97_BACKEND mode={mode} real_callback=true consumed_once=true");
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
        "R97_DENIAL mode={mode} name={name} expected={} ordinal={} element={} observed={} bytes={} unchanged=true",
        expected.kind,
        fmt(expected.ordinal),
        fmt(expected.element),
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}
fn msaa_denial(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R97 actual MSAA color rejection"),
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
    let f = chart("normal-a", false);
    let q = [0];
    let observed = route.map(|call| call(r, &f, &t, &q).unwrap_err());
    resolve(r, wgpu::LoadOp::Load);
    let after = read(r, &resolved);
    raw(mode, "msaa-target", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = observed {
        assert_eq!(e, err("InvalidTarget", None, None));
    }
    println!(
        "R97_DENIAL mode={mode} name=msaa-target expected=InvalidTarget ordinal=none element=none observed={} bytes={} unchanged=true",
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}

fn recovery(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let f = chart("normal-a", false);
    let bf = chart("normal-a", true);
    let t = color_target(r, DIM);
    // First successful explicit call follows the actual consumed failure.
    let x = route.map(|call| {
        call(r, &f, &t, &[0]).unwrap();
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
    assert_eq!(changes(&a, &b), 1024);
    println!(
        "R97_RECOVERY mode={mode} actual_mapped={} no_clear=true",
        route.is_some()
    );
}
/// One actual legacy or desired complete native evidence route.
pub fn run(route: Option<Route>) {
    let mut failures = Vec::new();
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, samples, false);
        calibration(&mut r, mode, &mut failures);
        for (name, gap) in CHARTS {
            observe_chart(&mut r, mode, name, gap, route, &mut failures);
        }
        for name in ["original-ordinals", "request-cap"] {
            observe_group(&mut r, mode, name, route, &mut failures);
        }
        life(&mut r, mode, route, &mut failures);
        empty_control(&mut r, mode, route);
        msaa_denial(&mut r, mode, route);
        for name in DENIALS.into_iter().filter(|n| *n != "consumed-backend") {
            observe_denial(&mut r, mode, name, route);
        }
        observe_denial(&mut r, mode, "consumed-backend", route);
        recovery(&mut r, mode, route);
        println!(
            "R97_PROFILE mode={mode} actual_mapped={} charts=12 intended=10 healthy=2 groups=2 denials=54",
            route.is_some()
        );
    }
    let mut r = renderer("tier1", 1, true);
    empty_control(&mut r, "tier1", route);
    observe_denial(&mut r, "tier1", "tier1", route);
    assert!(
        failures.is_empty(),
        "R97 independent reference mismatches:\n{}",
        failures.join("\n")
    );
    println!(
        "R97_TERMINAL actual_mapped={} charts=24 intended=20 healthy=4 groups=4 denials=109",
        route.is_some()
    );
}

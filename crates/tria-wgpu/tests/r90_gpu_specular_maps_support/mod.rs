//! R90 independent two-slot dielectric specular scalar-baked chart fixture.
//! Old actual runs never fabricate mapped results or typed errors.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuSpecularMapSlot, CpuSpecularMapUv,
    CustomShaderSource, DirectionalLight, Draw, Frame, IblData, Material, NodeShadows,
    ShadingModel, Store, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{GpuError, Options, RenderTier, Renderer, Stats, wgpu};

const SIZE: u32 = 64;
const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const NO_SHADOWS: NodeShadows = NodeShadows {
    cast: false,
    receive: false,
};
type Rect = [u32; 4];
type Rgb = [u8; 3];
const CELLS: [Rect; 4] = [
    [16, 16, 32, 32],
    [32, 16, 48, 32],
    [16, 32, 32, 48],
    [32, 32, 48, 48],
];
const WHITE: Rgb = [255; 3];
const RED: Rgb = [255, 0, 0];
const GREEN: Rgb = [0, 255, 0];
const BLUE: Rgb = [0, 0, 255];
const COLOR: [Rgb; 4] = [RED, GREEN, BLUE, WHITE];
const MID: [Rgb; 4] = [[128, 255, 0], [255, 128, 0], [0, 128, 255], WHITE];
const INTENSITY: [u8; 4] = [0, 64, 128, 255];
const SENTINEL: [u8; 4] = [17, 83, 149, 211];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    intensity: Option<[u8; 4]>,
    color: Option<[Rgb; 4]>,
    baked_i: [u8; 4],
    baked_c: [Rgb; 4],
    strength: f32,
    tint: [f32; 3],
    ior: f32,
    metallic: f32,
    srgb: bool,
    grazing: bool,
    gap: usize,
}
const BASE: Case = Case {
    name: "both-primary",
    intensity: Some(INTENSITY),
    color: Some(COLOR),
    baked_i: INTENSITY,
    baked_c: COLOR,
    strength: 1.0,
    tint: [1.0; 3],
    ior: 1.5,
    metallic: 0.0,
    srgb: false,
    grazing: false,
    gap: 768,
};
// All baked chart permutations are independently authored, never sampled by
// renderer or Texture::sample. Reordered slots have separate chart controls.
const CASES: [Case; 19] = [
    Case {
        name: "white-neutral",
        intensity: Some([255; 4]),
        color: Some([WHITE; 4]),
        baked_i: [255; 4],
        baked_c: [WHITE; 4],
        gap: 0,
        ..BASE
    },
    Case {
        name: "intensity-alpha",
        color: None,
        baked_c: [WHITE; 4],
        ..BASE
    },
    Case {
        name: "color-rgb",
        intensity: None,
        baked_i: [255; 4],
        ..BASE
    },
    BASE,
    Case {
        name: "independent-complementary",
        baked_c: [GREEN, RED, WHITE, BLUE],
        gap: 1024,
        ..BASE
    },
    Case {
        name: "retained-source-uv0",
        baked_i: [128, 255, 0, 64],
        gap: 1024,
        ..BASE
    },
    Case {
        name: "independent-transforms",
        baked_i: [64, 0, 255, 128],
        baked_c: [GREEN, RED, WHITE, BLUE],
        gap: 768,
        ..BASE
    },
    Case {
        name: "decoy-channels-view",
        ..BASE
    },
    Case {
        name: "srgb-endpoints",
        srgb: true,
        ..BASE
    },
    Case {
        name: "linear-mid",
        intensity: None,
        color: Some(MID),
        baked_i: [255; 4],
        baked_c: MID,
        ..BASE
    },
    Case {
        name: "srgb-mid",
        intensity: None,
        color: Some(MID),
        baked_i: [255; 4],
        baked_c: MID,
        srgb: true,
        ..BASE
    },
    Case {
        name: "clamp-order",
        intensity: Some([0, 128, 255, 255]),
        color: Some([WHITE, [64, 255, 255], [255, 64, 255], WHITE]),
        baked_i: [0, 128, 255, 255],
        baked_c: [WHITE, [64, 255, 255], [255, 64, 255], WHITE],
        strength: 0.5,
        tint: [8.0, 4.0, 2.0],
        ior: 3.0,
        ..BASE
    },
    Case {
        name: "f90-only",
        ior: 1.0,
        grazing: true,
        ..BASE
    },
    Case {
        name: "full-metal",
        metallic: 1.0,
        gap: 0,
        ..BASE
    },
    Case {
        name: "zero-strength",
        strength: 0.0,
        gap: 0,
        ..BASE
    },
    Case {
        name: "no-light",
        gap: 0,
        ..BASE
    },
    Case {
        name: "group-physical",
        gap: 1152,
        ..BASE
    },
    Case {
        name: "occluder",
        gap: 256,
        ..BASE
    },
    Case {
        name: "shared-source-cap",
        intensity: Some([255; 4]),
        color: Some([WHITE; 4]),
        baked_i: [255; 4],
        baked_c: [WHITE; 4],
        gap: 0,
        ..BASE
    },
];

/// Test-only borrowed slot; not the future renderer route.
#[derive(Clone, Copy)]
pub struct Map<'a> {
    /// Immutable source Arc.
    pub source: &'a Arc<Texture>,
    /// Original chart, never inferred from the source view.
    pub uv: CpuSpecularMapUv,
    /// Independent explicit transform.
    pub transform: TextureTransform,
}
/// Test-only original ordinal and independent optional intensity/color maps.
#[derive(Clone, Copy)]
pub struct Request<'a> {
    /// Original frame ordinal.
    pub draw_index: usize,
    /// Optional alpha strength map.
    pub intensity: Option<Map<'a>>,
    /// Optional RGB tint map.
    pub color: Option<Map<'a>>,
}
/// Exact expected variant, ordinal and logical map slot.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Denial {
    /// Stable error kind.
    pub kind: &'static str,
    /// Optional affected original ordinal.
    pub ordinal: Option<usize>,
    /// Optional affected logical map slot.
    pub slot: Option<CpuSpecularMapSlot>,
}
type Route =
    for<'a> fn(&mut Renderer, &Frame, &wgpu::Texture, &[Request<'a>]) -> Result<Stats, Denial>;
fn error(kind: &'static str, ordinal: Option<usize>) -> Denial {
    Denial {
        kind,
        ordinal,
        slot: None,
    }
}
fn slot_error(kind: &'static str, slot: CpuSpecularMapSlot) -> Denial {
    Denial {
        kind,
        ordinal: Some(0),
        slot: Some(slot),
    }
}

fn sources(c: Case) -> (Option<Arc<Texture>>, Option<Arc<Texture>>) {
    if c.name == "shared-source-cap" {
        // Exact logical 16 MiB source, borrowed by BOTH independent slots.
        // The old fixture authors it on the CPU but makes no absent API call.
        let t = Arc::new(
            Texture::new(2048, 2048, vec![255; 16 * 1024 * 1024])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        );
        assert_eq!(t.rgba().len(), 16 * 1024 * 1024);
        return (Some(t.clone()), Some(t));
    }
    let decoy = c.name == "decoy-channels-view";
    let address = if c.name == "independent-transforms" {
        AddressMode::Repeat
    } else {
        AddressMode::ClampToEdge
    };
    let make = |pixels: Vec<u8>, space| {
        Arc::new(
            Texture::new(2, 2, pixels)
                .unwrap()
                .with_color_space(space)
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(address, AddressMode::ClampToEdge)
                .with_secondary_uv(decoy),
        )
    };
    let intensity = c.intensity.map(|a| {
        make(
            a.into_iter()
                .enumerate()
                .flat_map(|(i, alpha)| {
                    let rgb = [[17, 89, 211], [31, 149, 5], [127, 3, 207], [76, 199, 61]][i];
                    let [r, g, b] = if decoy { rgb.map(|v| 255 - v) } else { rgb };
                    [r, g, b, alpha]
                })
                .collect(),
            ColorSpace::Linear,
        )
    });
    let color = c.color.map(|rgb| {
        make(
            rgb.into_iter()
                .enumerate()
                .flat_map(|(i, [r, g, b])| {
                    let alpha = [0, 31, 199, 255][i];
                    [r, g, b, if decoy { 255 - alpha } else { alpha }]
                })
                .collect(),
            if c.srgb {
                ColorSpace::Srgb
            } else {
                ColorSpace::Linear
            },
        )
    });
    (intensity, color)
}

// Independent normalized byte and transfer formula, not renderer texture sampling.
fn decoded(v: u8, srgb: bool) -> f32 {
    if !srgb {
        return f32::from(v) / 255.0;
    }
    let x = f64::from(v) / 255.0;
    (if x <= 0.04045 {
        x / 12.92
    } else {
        ((x + 0.055) / 1.055).powf(2.4)
    }) as f32
}
fn material(c: Case, physical: bool, intensity: u8, color: Rgb) -> Arc<Material> {
    Arc::new(Material {
        base_color: if c.metallic == 1.0 {
            [0.3, 0.2, 0.1, 1.0]
        } else {
            [0.0, 0.0, 0.0, 1.0]
        },
        metallic: c.metallic,
        roughness: 0.5,
        ior: c.ior,
        specular: c.strength * (f32::from(intensity) / 255.0),
        specular_color: std::array::from_fn(|i| c.tint[i] * decoded(color[i], c.srgb)),
        shading_model: if physical {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    })
}
fn neutral(perspective: bool, lit: bool, grazing: bool) -> Frame {
    let p = if perspective {
        Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, 1.0, 5.0).unwrap()
    } else {
        Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap()
    };
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, p, Vec3::ZERO);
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
            direction: if grazing {
                Vec3::new(0.96, 0.0, -0.28)
            } else {
                Vec3::Z
            },
            color: [1.0; 3],
            intensity: 0.5,
        });
    }
    f
}
fn vertices([l, t, r, b]: Rect, z: f32, grazing: bool) -> [Vertex; 4] {
    [[l, b], [r, b], [r, t], [l, t]].map(|[x, y]| Vertex {
        position: Vec3::new(x as f32 / 32.0 - 1.0, 1.0 - y as f32 / 32.0, z),
        normal: if grazing {
            Vec3::new(0.8, 0.0, 0.6)
        } else {
            Vec3::Z
        },
        uv: [(x as f32 - 16.0) / 32.0, (y as f32 - 16.0) / 32.0],
    })
}
fn mesh(c: Case, rects: &[Rect], z: f32) -> Arc<MeshData> {
    let mut all = Vec::new();
    let mut indices = Vec::new();
    for &rect in rects {
        let start = u32::try_from(all.len()).unwrap();
        all.extend(vertices(rect, z, c.grazing));
        indices.extend([0, 1, 2, 0, 2, 3].map(|i| start + i));
    }
    let primary: Vec<_> = all.iter().map(|v| v.uv).collect();
    let mut m = MeshData::from_vertices(all, indices).unwrap();
    if c.name == "independent-complementary" {
        m.set_uv1(Some(primary.iter().map(|&[u, v]| [1.0 - u, v]).collect()))
            .unwrap();
    } else if c.name == "retained-source-uv0" {
        m.set_uv1(Some(primary.clone())).unwrap();
        m.set_source_uv0(Some(primary.iter().map(|&[u, v]| [u, 1.0 - v]).collect()))
            .unwrap();
    }
    Arc::new(m)
}
fn push(
    scene: &mut Scene,
    frame: &mut Frame,
    m: Arc<MeshData>,
    mat: Arc<Material>,
    model: Mat4,
    layer: u32,
) {
    let n = scene
        .add_root(Node::new("R90 original specular chart"))
        .unwrap();
    frame.draws.push(
        Draw::new(n, m, mat, model)
            .unwrap()
            .with_shadows(NO_SHADOWS)
            .with_layer_mask(layer),
    );
}
fn frame(c: Case, baked: bool) -> Frame {
    let mut f = neutral(false, c.name != "no-light", c.grazing);
    let mut s = Scene::new();
    if c.name == "group-physical" {
        let m = mesh(BASE, &[[8, 16, 20, 48]], -2.0);
        let standard = material(c, false, 255, WHITE);
        push(
            &mut s,
            &mut f,
            m.clone(),
            standard.clone(),
            Mat4::IDENTITY,
            0,
        );
        for (i, (intensity, color)) in [(0, RED), (255, WHITE), (128, BLUE), (128, BLUE)]
            .into_iter()
            .enumerate()
        {
            let mat = if baked {
                material(c, i == 3, intensity, color)
            } else if i == 3 {
                material(c, true, 255, WHITE)
            } else {
                standard.clone()
            };
            let model = Mat4::from_translation(Vec3::new(i as f32 * 14.0 / 32.0, 0.0, 0.0));
            push(&mut s, &mut f, m.clone(), mat, model, u32::MAX);
        }
    } else if baked {
        for (i, &rect) in CELLS.iter().enumerate() {
            push(
                &mut s,
                &mut f,
                mesh(c, &[rect], -2.0),
                material(c, false, c.baked_i[i], c.baked_c[i]),
                Mat4::IDENTITY,
                u32::MAX,
            );
        }
    } else {
        push(
            &mut s,
            &mut f,
            mesh(c, &CELLS, -2.0),
            material(c, false, 255, WHITE),
            Mat4::IDENTITY,
            u32::MAX,
        );
    }
    if c.name == "occluder" {
        push(
            &mut s,
            &mut f,
            mesh(BASE, &[[16, 16, 32, 48]], -1.5),
            Arc::new(Material {
                base_color: [0.0, 1.0, 0.0, 1.0],
                unlit: true,
                ..Default::default()
            }),
            Mat4::IDENTITY,
            u32::MAX,
        );
    }
    f.validate().unwrap();
    f
}
fn request<'a>(
    c: Case,
    i: Option<&'a Arc<Texture>>,
    color: Option<&'a Arc<Texture>>,
) -> Request<'a> {
    let mut it = TextureTransform::default();
    let mut ct = TextureTransform::default();
    if c.name == "independent-transforms" {
        it.offset[0] = 0.5;
        ct.scale[0] = -1.0;
        ct.offset[0] = 1.0;
    }
    Request {
        draw_index: 0,
        intensity: i.map(|source| Map {
            source,
            uv: if c.name == "retained-source-uv0" {
                CpuSpecularMapUv::Complementary
            } else {
                CpuSpecularMapUv::Primary
            },
            transform: it,
        }),
        color: color.map(|source| Map {
            source,
            uv: if c.name == "independent-complementary" {
                CpuSpecularMapUv::Complementary
            } else {
                CpuSpecularMapUv::Primary
            },
            transform: ct,
        }),
    }
}
fn requests<'a>(
    c: Case,
    i: Option<&'a Arc<Texture>>,
    color: Option<&'a Arc<Texture>>,
) -> Vec<Request<'a>> {
    if c.name != "group-physical" {
        return vec![request(c, i, color)];
    }
    let mut q = request(c, i, color);
    // B remains unbound. A/C/D each use both distinct sources, but their
    // chart uniforms are per-original-ordinal; C/D same texel not same transform.
    [
        (4, [0.375, 0.875], [0.125, 0.625]),
        (1, [0.25, 0.25], [0.25, 0.25]),
        (3, [0.25, 0.75], [0.25, 0.75]),
    ]
    .map(|(draw_index, io, co)| {
        q.draw_index = draw_index;
        q.intensity.as_mut().unwrap().transform = TextureTransform {
            scale: [0.0; 2],
            offset: io,
            rotation: 0.0,
        };
        q.color.as_mut().unwrap().transform = TextureTransform {
            scale: [0.0; 2],
            offset: co,
            rotation: 0.0,
        };
        q
    })
    .to_vec()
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
    if std::env::var_os("TRIA_R90_SPECULAR_MAPS_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R90_ADAPTER mode={mode} samples={samples} info={a:?}");
    let l = r.device().limits();
    if !tier1 {
        assert!(
            l.max_bind_groups >= 4
                && l.max_bindings_per_bind_group >= 15
                && l.max_sampled_textures_per_shader_stage >= 10
                && l.max_samplers_per_shader_stage >= 9
                && l.max_uniform_buffers_per_shader_stage >= 4
                && l.max_storage_buffers_per_shader_stage >= 4
                && l.max_uniform_buffer_binding_size >= 64
                && l.max_buffer_size >= 64
        );
    }
    println!(
        "R90_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={}",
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
fn extent() -> wgpu::Extent3d {
    wgpu::Extent3d {
        width: SIZE,
        height: SIZE,
        depth_or_array_layers: 1,
    }
}
fn target(r: &Renderer, format: wgpu::TextureFormat, renderable: bool) -> wgpu::Texture {
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R90 caller color sentinel"),
        size: extent(),
        mip_level_count: 1,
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
fn seed(r: &Renderer, t: &wgpu::Texture) {
    r.queue().write_texture(
        t.as_image_copy(),
        &SENTINEL.repeat((SIZE * SIZE) as usize),
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(SIZE * 4),
            rows_per_image: Some(SIZE),
        },
        extent(),
    );
}
fn read(r: &Renderer, t: &wgpu::Texture) -> Vec<u8> {
    let b = r.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R90 complete independent color readback"),
        size: u64::from(SIZE * SIZE * 4),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut e = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor { label: None });
    e.copy_texture_to_buffer(
        t.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &b,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(SIZE * 4),
                rows_per_image: Some(SIZE),
            },
        },
        extent(),
    );
    r.queue().submit([e.finish()]);
    let sl = b.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    sl.map_async(wgpu::MapMode::Read, move |v| tx.send(v).unwrap());
    let _ = r.device().poll(wgpu::Maintain::Wait);
    rx.try_recv().unwrap().unwrap();
    r.check_errors().unwrap();
    let bytes = sl.get_mapped_range().to_vec();
    b.unmap();
    assert_eq!(bytes.len(), (SIZE * SIZE * 4) as usize);
    bytes
}
fn raw(mode: &str, name: &str, role: &str, bytes: &[u8]) {
    assert_eq!(bytes.len(), (SIZE * SIZE * 4) as usize);
    if let Some(root) = std::env::var_os("TRIA_R90_SPECULAR_MAPS_EVIDENCE") {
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
fn stats(s: Stats, c: Case, baked: bool, mapped: bool) {
    let (instances, triangles, draws) = if c.name == "group-physical" {
        (4, 8, if mapped { 4 } else { 1 })
    } else if c.name == "occluder" {
        (if baked { 5 } else { 2 }, 10, if baked { 5 } else { 2 })
    } else {
        (if baked { 4 } else { 1 }, 8, if baked { 4 } else { 1 })
    };
    assert_eq!(
        (s.instances, s.triangles, s.color_draws, s.shadow_draws),
        (instances, triangles, draws, 0),
        "{}",
        c.name
    );
}
fn ordinary(r: &mut Renderer, c: Case, f: &Frame, t: &wgpu::Texture, baked: bool) -> Vec<u8> {
    stats(r.render(f, t).unwrap(), c, baked, false);
    read(r, t)
}
fn observe_chart(r: &mut Renderer, mode: &str, c: Case, route: Option<Route>) {
    let f = frame(c, false);
    let reference = frame(c, true);
    let (i, color) = sources(c);
    let q = requests(c, i.as_ref(), color.as_ref());
    if c.name == "shared-source-cap" {
        let request = q[0];
        let i = request.intensity.unwrap().source;
        let c = request.color.unwrap().source;
        assert!(Arc::ptr_eq(i, c));
        assert_eq!(i.rgba().len(), 16 * 1024 * 1024);
    }
    let t = target(r, FORMAT, true);
    let a = ordinary(r, c, &f, &t, false);
    raw(mode, c.name, "ordinary", &a);
    let b = ordinary(r, c, &reference, &t, true);
    raw(mode, c.name, "baked", &b);
    let repeat = ordinary(r, c, &f, &t, false);
    raw(mode, c.name, "ordinary-repeat", &repeat);
    assert_eq!(a, repeat, "{} ordinary repeat", c.name);
    let changed = changes(&a, &b);
    assert_eq!(changed, c.gap, "{} exact genuine old gap pixels", c.name);
    if c.name == "clamp-order" {
        // IOR3 yields F0IOR=.25: reducing original red tint from8 to4
        // simulates incorrectly clamping author's IOR-scaled tint BEFORE
        // map color. Exactly one cell distinguishes the two operations.
        let wrong = frame(
            Case {
                tint: [4.0, 4.0, 2.0],
                ..c
            },
            true,
        );
        let w = ordinary(r, c, &wrong, &t, true);
        raw(mode, c.name, "wrong-order-baked", &w);
        assert_eq!(changes(&w, &b), 256);
        println!("R90_CLAMP mode={mode} independent_wrong_order_gap=256");
    }
    if let Some(call) = route {
        let first = call(r, &f, &t, &q).unwrap();
        stats(first, c, false, true);
        let actual = read(r, &t);
        raw(mode, c.name, "mapped", &actual);
        assert_eq!(
            actual, b,
            "{} whole independent scalar-baked reference",
            c.name
        );
        let second = call(r, &f, &t, &q).unwrap();
        stats(second, c, false, true);
        let repeated = read(r, &t);
        raw(mode, c.name, "mapped-repeat", &repeated);
        assert_eq!(repeated, b, "{} mapped repeat", c.name);
        if c.name == "shared-source-cap" {
            assert_eq!(first.texture_uploads, 1);
            assert_eq!(second.texture_uploads, 0);
        }
        if c.name == "group-physical" {
            assert_eq!(first.texture_uploads, 2);
            assert_eq!(second.texture_uploads, 0);
            let mut rev = q.clone();
            rev.reverse();
            let st = call(r, &f, &t, &rev).unwrap();
            stats(st, c, false, true);
            assert_eq!(st.texture_uploads, 0);
            let out = read(r, &t);
            raw(mode, c.name, "mapped-reversed", &out);
            assert_eq!(out, b);
            println!(
                "R90_GROUP mode={mode} ordinary_draws=1 mapped_draws=4 visible=4 triangles=8 unique_source_uploads=2 repeated_uploads=0 reversed_exact=true"
            );
        }
    }
    if c.name == "shared-source-cap" {
        println!(
            "R90_SHARED_CAP mode={mode} unique_sources=1 logical_bytes=16777216 same_arc_two_slots=true upload_observed={} repeated_uploads={}",
            if route.is_some() { "1" } else { "not-called" },
            if route.is_some() { "0" } else { "not-called" }
        );
    }
    println!(
        "R90_CHART mode={mode} name={} gap={} intended={} actual_mapped={}",
        c.name,
        changed,
        c.gap > 0,
        route.is_some()
    );
}
fn empty_control(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let c = CASES[0];
    let f = frame(c, false);
    let t = target(r, FORMAT, true);
    let a = ordinary(r, c, &f, &t, false);
    raw(mode, "empty", "ordinary", &a);
    let b = ordinary(r, c, &f, &t, false);
    raw(mode, "empty", "ordinary-repeat", &b);
    assert_eq!(a, b);
    if let Some(call) = route {
        for role in ["mapped-empty", "mapped-empty-repeat"] {
            stats(call(r, &f, &t, &[]).unwrap(), c, false, false);
            let out = read(r, &t);
            raw(mode, "empty", role, &out);
            assert_eq!(out, a);
        }
    }
    println!(
        "R90_EMPTY mode={mode} ordinary_exact=true actual_empty={}",
        route.is_some()
    );
}
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R90 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
const DENIAL_NAMES: [&str; 35] = [
    "ordinal",
    "duplicate",
    "missing-both",
    "hidden",
    "empty-draw",
    "missing-intensity-chart",
    "missing-color-chart",
    "srgb-intensity",
    "filtered-intensity",
    "filtered-color",
    "stored-mips",
    "compressed",
    "nan-intensity-transform",
    "huge-color-transform",
    "ordinary-dummy-transform",
    "authored-custom",
    "blend",
    "mask",
    "selected",
    "caster",
    "posed",
    "competing-lobe",
    "legacy-ior",
    "ibl",
    "bloom",
    "request-budget",
    "unique-budget",
    "wrong-format",
    "missing-render-usage",
    "invalid-frame",
    "hidden-unbound-selected",
    "perspective-camera",
    "late-invalid-slot",
    "late-invalid-draw",
    "consumed-backend",
];
fn observe_denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    use CpuSpecularMapSlot::{Color, Intensity};
    let (i, c) = sources(BASE);
    let good = i.as_ref().unwrap();
    let good_color = c.as_ref().unwrap();
    let srgb = Arc::new(good.as_ref().clone().with_color_space(ColorSpace::Srgb));
    let filtered = Arc::new(good.as_ref().clone().with_filter(TextureFilter::Linear));
    let mips = Arc::new(good.as_ref().clone().with_mipmaps());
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
    assert_eq!(good.mip_levels(), 1);
    assert!(mips.mip_levels() > 1 && compressed.compressed_data().is_some());
    // Budget-only 16 MiB CPU source: no actual texture upload is allowed on denial.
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
    let mut f = frame(BASE, false);
    let mut q = request(BASE, Some(good), Some(good_color));
    let mut format = FORMAT;
    let mut renderable = true;
    let expected = match name {
        "ordinal" => {
            q.draw_index = usize::MAX;
            error("InvalidDraw", Some(usize::MAX))
        }
        "duplicate" => error("DuplicateDraw", Some(0)),
        "missing-both" => {
            q.intensity = None;
            q.color = None;
            error("MissingMaps", Some(0))
        }
        "hidden" => {
            f.draws[0].layer_mask = 0;
            error("InvalidDraw", Some(0))
        }
        "empty-draw" => {
            let v = f.draws[0].mesh.vertices().to_vec();
            f.draws[0].mesh = Arc::new(MeshData::from_vertices(v, Vec::new()).unwrap());
            error("InvalidDraw", Some(0))
        }
        "missing-intensity-chart" => {
            q.intensity.as_mut().unwrap().uv = CpuSpecularMapUv::Complementary;
            slot_error("MissingSecondaryUv", Intensity)
        }
        "missing-color-chart" => {
            q.color.as_mut().unwrap().uv = CpuSpecularMapUv::Complementary;
            slot_error("MissingSecondaryUv", Color)
        }
        "srgb-intensity" => {
            q.intensity.as_mut().unwrap().source = &srgb;
            slot_error("UnsupportedSource", Intensity)
        }
        "filtered-intensity" => {
            q.intensity.as_mut().unwrap().source = &filtered;
            slot_error("UnsupportedSource", Intensity)
        }
        "filtered-color" => {
            q.color.as_mut().unwrap().source = &filtered;
            slot_error("UnsupportedSource", Color)
        }
        "stored-mips" => {
            q.color.as_mut().unwrap().source = &mips;
            slot_error("UnsupportedSource", Color)
        }
        "compressed" => {
            q.intensity.as_mut().unwrap().source = &compressed;
            slot_error("UnsupportedSource", Intensity)
        }
        "nan-intensity-transform" => {
            q.intensity.as_mut().unwrap().transform.scale[0] = f32::NAN;
            slot_error("InvalidTransform", Intensity)
        }
        "huge-color-transform" => {
            q.color.as_mut().unwrap().transform.offset[0] = 65_537.0;
            slot_error("InvalidTransform", Color)
        }
        "ordinary-dummy-transform" => {
            Arc::make_mut(&mut f.draws[0].material).base_color_uv.scale[0] = f32::MAX;
            error("UnsupportedSurface", Some(0))
        }
        "authored-custom" => {
            let src = CustomShaderSource::new(
                "R90 authored custom denial",
                "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(0.0,1.0,0.0,1.0); }",
            );
            let mut st = Store::default();
            let handle = st.insert(src.clone());
            assert!(f.custom_shaders.insert(handle, Arc::new(src)).is_none());
            let mat = Arc::make_mut(&mut f.draws[0].material);
            mat.shading_model = ShadingModel::CustomShader(handle);
            mat.unlit = true;
            error("UnsupportedProfile", None)
        }
        "blend" => {
            Arc::make_mut(&mut f.draws[0].material).blend = true;
            error("UnsupportedSurface", Some(0))
        }
        "mask" => {
            Arc::make_mut(&mut f.draws[0].material).alpha_cutoff = Some(0.5);
            error("UnsupportedSurface", Some(0))
        }
        "selected" => {
            f.draws[0].selected = true;
            error("UnsupportedSurface", Some(0))
        }
        "caster" => {
            f.draws[0].shadows.cast = true;
            error("UnsupportedSurface", Some(0))
        }
        "posed" => {
            let vs = f.draws[0].mesh.vertices().len();
            f.draws[0].mesh = Arc::new(
                (*f.draws[0].mesh)
                    .clone()
                    .with_morph_targets(vec![MorphTarget {
                        position_deltas: vec![[0.0; 3]; vs],
                        ..Default::default()
                    }])
                    .unwrap(),
            );
            f.draws[0].morph_weights = vec![1.0];
            error("UnsupportedSurface", Some(0))
        }
        "competing-lobe" => {
            Arc::make_mut(&mut f.draws[0].material).clearcoat = 0.25;
            error("UnsupportedSurface", Some(0))
        }
        "legacy-ior" => {
            Arc::make_mut(&mut f.draws[0].material).ior = 0.0;
            error("UnsupportedSurface", Some(0))
        }
        "ibl" => {
            f.environment = Some(IblData::procedural_studio(1.0));
            error("UnsupportedProfile", None)
        }
        "bloom" => {
            f.post_process.bloom_enabled = true;
            error("UnsupportedProfile", None)
        }
        "request-budget" | "unique-budget" => error("ResourceBudget", None),
        "wrong-format" => {
            format = wgpu::TextureFormat::Rgba8Unorm;
            error("InvalidTarget", None)
        }
        "missing-render-usage" => {
            renderable = false;
            error("InvalidTarget", None)
        }
        "invalid-frame" => {
            f.clear[0] = f32::NAN;
            error("Frame", None)
        }
        "hidden-unbound-selected" => {
            f = frame(CASES[16], false);
            f.draws[0].selected = true;
            q.draw_index = 1;
            error("UnsupportedSurface", Some(0))
        }
        "perspective-camera" => {
            let mut p = neutral(true, true, false);
            p.draws = f.draws;
            f = p;
            error("UnsupportedProfile", None)
        }
        "late-invalid-slot" => Denial {
            kind: "UnsupportedSource",
            ordinal: Some(3),
            slot: Some(Color),
        },
        "late-invalid-draw" => error("InvalidDraw", Some(usize::MAX)),
        "consumed-backend" => error("Backend", None),
        "tier1" => error("UnsupportedTier", None),
        _ => unreachable!(),
    };
    let qs = match name {
        "duplicate" => vec![q, q],
        "request-budget" => vec![q; 257],
        "unique-budget" => {
            // Two slots on ONE original draw: independently validate their
            // union (16 MiB + 4 B), not only intensity or per-slot budgets.
            let big = large.as_ref().unwrap();
            assert_eq!(big.rgba().len(), 16 * 1024 * 1024);
            assert_eq!(tiny.rgba().len(), 4);
            q.intensity.as_mut().unwrap().source = big;
            q.color.as_mut().unwrap().source = &tiny;
            vec![q]
        }
        "late-invalid-slot" => {
            f = frame(CASES[16], false);
            q.draw_index = 1;
            let mut later = q;
            later.draw_index = 3;
            later.color.as_mut().unwrap().source = &filtered;
            vec![q, later]
        }
        "late-invalid-draw" => {
            let mut later = q;
            later.draw_index = usize::MAX;
            vec![q, later]
        }
        _ => vec![q],
    };
    assert_eq!(
        f.validate().is_err(),
        name == "invalid-frame",
        "{name} portable frame"
    );
    let t = target(r, format, renderable);
    seed(r, &t);
    let before = read(r, &t);
    raw(mode, name, "deny-before", &before);
    assert_eq!(before, SENTINEL.repeat((SIZE * SIZE) as usize));
    if name == "consumed-backend" {
        real_fault(r);
        println!("R90_BACKEND mode={mode} real_callback=true consumed_once=true");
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
    let slot = match expected.slot {
        Some(Intensity) => "intensity",
        Some(Color) => "color",
        None => "none",
    };
    println!(
        "R90_DENIAL mode={mode} name={name} expected={} ordinal={ordinal} slot={slot} observed={} unchanged=true",
        expected.kind,
        observed.map_or("not-called", |e| e.kind)
    );
}

/// Execute identical genuine legacy evidence in both attempts; only desired
/// has the explicit API. Old denied-target sentinels are no-call controls.
pub fn run(route: Option<Route>) {
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, samples, false);
        for c in CASES {
            observe_chart(&mut r, mode, c, route);
        }
        empty_control(&mut r, mode, route);
        for name in DENIAL_NAMES {
            observe_denial(&mut r, mode, name, route);
        }
        if let Some(call) = route {
            r.clear_cache();
            let c = BASE;
            let f = frame(c, false);
            let baked = frame(c, true);
            let (i, color) = sources(c);
            let t = target(&r, FORMAT, true);
            let reference = ordinary(&mut r, c, &baked, &t, true);
            let q = requests(c, i.as_ref(), color.as_ref());
            let s = call(&mut r, &f, &t, &q).unwrap();
            stats(s, c, false, true);
            let recovered = read(&r, &t);
            raw(mode, "recovery", "mapped", &recovered);
            assert_eq!(recovered, reference);
            println!("R90_RECOVERY mode={mode} actual_mapped=true baked_exact=true");
        }
    }
    let mut r = renderer("tier1", 1, true);
    empty_control(&mut r, "tier1", route);
    observe_denial(&mut r, "tier1", "tier1", route);
    println!(
        "R90_TERMINAL desired={} charts=38 intended=28 healthy=10 denials=71",
        route.is_some()
    );
}

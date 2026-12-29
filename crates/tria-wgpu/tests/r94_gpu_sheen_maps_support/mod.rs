//! R94 independent two-slot fabric sheen scalar-baked chart fixture.
//! Old actual runs never fabricate mapped results or typed errors.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuSheenMapSlot, CpuSheenMapUv,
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
type Size = [u32; 2];
const DIM: Size = [SIZE, SIZE];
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
const ROUGHNESS: [u8; 4] = [0, 64, 128, 255];
const SENTINEL: [u8; 4] = [17, 83, 149, 211];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    roughness: Option<[u8; 4]>,
    color: Option<[Rgb; 4]>,
    baked_r: [u8; 4],
    baked_c: [Rgb; 4],
    scalar: f32,
    tint: [f32; 3],
    base_lit: bool,
    srgb: bool,
    grazing: bool,
    gap: usize,
}
const BASE: Case = Case {
    name: "both-primary",
    roughness: Some(ROUGHNESS),
    color: Some(COLOR),
    baked_r: ROUGHNESS,
    baked_c: COLOR,
    scalar: 0.75,
    tint: [0.75, 0.5, 0.25],
    base_lit: false,
    srgb: false,
    grazing: false,
    gap: 768,
};
// Literal authored independent scalar-baked chart permutations, not a
// renderer texture sampler. The old ordinary shader is the actual lobe oracle.
const CASES: [Case; 24] = [
    Case {
        name: "white-neutral",
        roughness: Some([255; 4]),
        color: Some([WHITE; 4]),
        baked_r: [255; 4],
        baked_c: [WHITE; 4],
        gap: 0,
        ..BASE
    },
    Case {
        name: "roughness-alpha",
        color: None,
        baked_c: [WHITE; 4],
        gap: 768,
        ..BASE
    },
    Case {
        name: "roughness-decoy",
        color: None,
        baked_c: [WHITE; 4],
        gap: 768,
        ..BASE
    },
    Case {
        name: "color-rgb",
        roughness: None,
        baked_r: [255; 4],
        gap: 768,
        ..BASE
    },
    Case {
        name: "color-decoy",
        roughness: None,
        baked_r: [255; 4],
        gap: 768,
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
        baked_r: [128, 255, 0, 64],
        gap: 1024,
        ..BASE
    },
    Case {
        name: "independent-transforms",
        baked_r: [64, 0, 255, 128],
        baked_c: [GREEN, RED, WHITE, BLUE],
        gap: 768,
        ..BASE
    },
    Case {
        name: "mirror",
        baked_r: [64, 0, 255, 128],
        gap: 1024,
        ..BASE
    },
    Case {
        name: "quarter",
        baked_r: [64, 255, 0, 128],
        gap: 1024,
        ..BASE
    },
    Case {
        name: "decoy-channels-view",
        gap: 768,
        ..BASE
    },
    Case {
        name: "srgb-endpoints",
        srgb: true,
        gap: 768,
        ..BASE
    },
    Case {
        name: "linear-mid",
        roughness: None,
        color: Some(MID),
        baked_r: [255; 4],
        baked_c: MID,
        gap: 768,
        ..BASE
    },
    Case {
        name: "srgb-mid",
        roughness: None,
        color: Some(MID),
        baked_r: [255; 4],
        baked_c: MID,
        srgb: true,
        gap: 768,
        ..BASE
    },
    Case {
        name: "floor-order",
        color: None,
        baked_c: [WHITE; 4],
        scalar: 0.0625,
        grazing: true,
        gap: 768,
        ..BASE
    },
    Case {
        name: "floor-neutral",
        color: None,
        baked_c: [WHITE; 4],
        scalar: 0.02,
        grazing: true,
        gap: 0,
        ..BASE
    },
    Case {
        name: "zero-authored-tint",
        tint: [0.0; 3],
        base_lit: true,
        gap: 0,
        ..BASE
    },
    Case {
        name: "black-tint-base",
        roughness: None,
        color: Some([[0; 3]; 4]),
        baked_r: [255; 4],
        baked_c: [[0; 3]; 4],
        base_lit: true,
        gap: 1024,
        ..BASE
    },
    Case {
        name: "base-plus-sheen",
        base_lit: true,
        gap: 768,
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
        roughness: Some([255; 4]),
        color: Some([WHITE; 4]),
        baked_r: [255; 4],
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
    pub uv: CpuSheenMapUv,
    /// Independent explicit transform.
    pub transform: TextureTransform,
}
/// Test-only original ordinal and independent optional roughness/color maps.
#[derive(Clone, Copy)]
pub struct Request<'a> {
    /// Original frame ordinal.
    pub draw_index: usize,
    /// Optional linear alpha roughness map.
    pub roughness: Option<Map<'a>>,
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
    pub slot: Option<CpuSheenMapSlot>,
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
fn slot_error(kind: &'static str, slot: CpuSheenMapSlot) -> Denial {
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
    let decoy = matches!(
        c.name,
        "decoy-channels-view" | "roughness-decoy" | "color-decoy"
    );
    let address = match c.name {
        "independent-transforms" => AddressMode::Repeat,
        "mirror" => AddressMode::MirrorRepeat,
        _ => AddressMode::ClampToEdge,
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
    let roughness = c.roughness.map(|a| {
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
    (roughness, color)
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
fn material(c: Case, physical: bool, roughness: u8, color: Rgb) -> Arc<Material> {
    Arc::new(Material {
        base_color: if c.base_lit {
            [0.0625, 0.03125, 0.015625, 1.0]
        } else {
            [0.0, 0.0, 0.0, 1.0]
        },
        metallic: 0.0,
        roughness: 0.5,
        specular: if c.base_lit { 0.5 } else { 0.0 },
        sheen_roughness: c.scalar * (f32::from(roughness) / 255.0),
        sheen_color: std::array::from_fn(|i| c.tint[i] * decoded(color[i], c.srgb)),
        shading_model: if physical {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    })
}
fn neutral(perspective: bool, lit: bool) -> Frame {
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
            direction: Vec3::Z,
            color: [1.0; 3],
            intensity: 8.0,
        });
    }
    f
}
fn vertices([l, t, r, b]: Rect, z: f32, grazing: bool) -> [Vertex; 4] {
    [[l, b], [r, b], [r, t], [l, t]].map(|[x, y]| Vertex {
        position: Vec3::new(x as f32 / 32.0 - 1.0, 1.0 - y as f32 / 32.0, z),
        normal: if grazing {
            Vec3::new(0.99215674, 0.0, 0.125)
        } else {
            Vec3::new(0.6, 0.0, 0.8)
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
        .add_root(Node::new("R94 original sheen chart"))
        .unwrap();
    frame.draws.push(
        Draw::new(n, m, mat, model)
            .unwrap()
            .with_shadows(NO_SHADOWS)
            .with_layer_mask(layer),
    );
}
fn frame(c: Case, baked: bool) -> Frame {
    let mut f = neutral(false, c.name != "no-light");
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
        for (i, (roughness, color)) in [(0, RED), (255, WHITE), (128, BLUE), (128, BLUE)]
            .into_iter()
            .enumerate()
        {
            let mat = if baked {
                material(c, i == 3, roughness, color)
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
                material(c, false, c.baked_r[i], c.baked_c[i]),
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
                base_color: [1.0, 0.0, 1.0, 1.0],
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
    match c.name {
        "independent-transforms" => {
            it.offset[0] = 0.5;
            ct.scale[0] = -1.0;
            ct.offset[0] = 1.0;
        }
        "mirror" => it.offset[0] = 1.0,
        "quarter" => {
            it.rotation = std::f32::consts::FRAC_PI_2;
            it.offset[0] = 1.0;
        }
        _ => {}
    }
    Request {
        draw_index: 0,
        roughness: i.map(|source| Map {
            source,
            uv: if c.name == "retained-source-uv0" {
                CpuSheenMapUv::Complementary
            } else {
                CpuSheenMapUv::Primary
            },
            transform: it,
        }),
        color: color.map(|source| Map {
            source,
            uv: if c.name == "independent-complementary" {
                CpuSheenMapUv::Complementary
            } else {
                CpuSheenMapUv::Primary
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
        q.roughness.as_mut().unwrap().transform = TextureTransform {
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
    if std::env::var_os("TRIA_R94_SHEEN_MAPS_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R94_ADAPTER mode={mode} samples={samples} info={a:?}");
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
        "R94_LIMITS mode={mode} groups={} bindings={} textures={} samplers={} uniforms={} storage={} uniform_bytes={} buffer_bytes={} max_dimension={}",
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
        label: Some("R94 caller color target"),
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
                label: Some("R94 complete color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R94_SHEEN_MAPS_EVIDENCE") {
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
        let i = request.roughness.unwrap().source;
        let c = request.color.unwrap().source;
        assert!(Arc::ptr_eq(i, c));
        assert_eq!(i.rgba().len(), 16 * 1024 * 1024);
    }
    let t = color_target(r, DIM);
    let a = ordinary(r, c, &f, &t, false);
    raw(mode, c.name, "ordinary", &a);
    let b = ordinary(r, c, &reference, &t, true);
    raw(mode, c.name, "baked", &b);
    let repeat = ordinary(r, c, &f, &t, false);
    raw(mode, c.name, "ordinary-repeat", &repeat);
    assert_eq!(a, repeat, "{} ordinary repeat", c.name);
    let changed = changes(&a, &b);
    assert_eq!(changed, c.gap, "{} exact genuine old gap pixels", c.name);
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
                "R94_GROUP mode={mode} ordinary_draws=1 mapped_draws=4 visible=4 triangles=8 unique_source_uploads=2 repeated_uploads=0 reversed_exact=true"
            );
        }
    }
    if c.name == "shared-source-cap" {
        println!(
            "R94_SHARED_CAP mode={mode} unique_sources=1 logical_bytes=16777216 same_arc_two_slots=true upload_observed={} repeated_uploads={}",
            if route.is_some() { "1" } else { "not-called" },
            if route.is_some() { "0" } else { "not-called" }
        );
    }
    println!(
        "R94_CHART mode={mode} name={} gap={} intended={} actual_mapped={}",
        c.name,
        changed,
        c.gap > 0,
        route.is_some()
    );
}
fn empty_control(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let c = Case {
        tint: [0.0; 3],
        base_lit: true,
        ..BASE
    };
    let f = frame(c, false);
    let t = color_target(r, DIM);
    let a = ordinary(r, c, &f, &t, false);
    raw(mode, "empty", "ordinary", &a);
    let b = ordinary(r, c, &f, &t, false);
    raw(mode, "empty", "ordinary-repeat", &b);
    assert_eq!(a, b);
    assert_ne!(
        &a[(24 * SIZE as usize + 24) * 4..(24 * SIZE as usize + 24) * 4 + 3],
        &[0; 3]
    );
    if let Some(call) = route {
        for role in ["mapped-empty", "mapped-empty-repeat"] {
            stats(call(r, &f, &t, &[]).unwrap(), c, false, false);
            let out = read(r, &t);
            raw(mode, "empty", role, &out);
            assert_eq!(out, a);
        }
    }
    println!(
        "R94_EMPTY mode={mode} ordinary_exact=true actual_empty={}",
        route.is_some()
    );
}
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R94 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
const DENIAL_NAMES: [&str; 44] = [
    "ordinal",
    "duplicate",
    "missing-both",
    "hidden",
    "empty-draw",
    "missing-roughness-chart",
    "missing-color-chart",
    "srgb-roughness",
    "zero-invalid-source",
    "cpu-mip-source",
    "source-size",
    "filtered-roughness",
    "filtered-color",
    "stored-mips",
    "compressed",
    "nan-roughness-transform",
    "huge-color-transform",
    "ordinary-dummy-transform",
    "primary-domain",
    "authored-custom",
    "blend",
    "mask",
    "selected",
    "unlit-selected",
    "caster",
    "posed",
    "competing-lobe",
    "legacy-ior",
    "ibl",
    "bloom",
    "jitter",
    "request-budget",
    "unique-budget",
    "wrong-format",
    "missing-render-usage",
    "array-target",
    "mip-target",
    "target-budget",
    "invalid-frame",
    "hidden-unbound-selected",
    "perspective-camera",
    "late-invalid-slot",
    "late-invalid-draw",
    "consumed-backend",
];
fn observe_denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    use CpuSheenMapSlot::{Color, Roughness};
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
    let mut size = DIM;
    let mut layers = 1;
    let mut mip_count = 1;
    let cpu_mip = Arc::new(good.as_ref().clone().with_cpu_mip_sampling(true));
    let over_size = (name == "source-size").then(|| {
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
    let expected = match name {
        "ordinal" => {
            q.draw_index = usize::MAX;
            error("InvalidDraw", Some(usize::MAX))
        }
        "duplicate" => error("DuplicateDraw", Some(0)),
        "missing-both" => {
            q.roughness = None;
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
        "missing-roughness-chart" => {
            q.roughness.as_mut().unwrap().uv = CpuSheenMapUv::Complementary;
            slot_error("MissingSecondaryUv", Roughness)
        }
        "missing-color-chart" => {
            q.color.as_mut().unwrap().uv = CpuSheenMapUv::Complementary;
            slot_error("MissingSecondaryUv", Color)
        }
        "srgb-roughness" => {
            q.roughness.as_mut().unwrap().source = &srgb;
            slot_error("UnsupportedSource", Roughness)
        }
        "zero-invalid-source" => {
            Arc::make_mut(&mut f.draws[0].material).sheen_color = [0.0; 3];
            q.roughness.as_mut().unwrap().source = &srgb;
            slot_error("UnsupportedSource", Roughness)
        }
        "cpu-mip-source" => {
            q.color.as_mut().unwrap().source = &cpu_mip;
            slot_error("UnsupportedSource", Color)
        }
        "source-size" => {
            let over = over_size.as_ref().unwrap();
            assert_eq!(
                over.width(),
                r.device().limits().max_texture_dimension_2d + 1
            );
            assert_eq!(over.height(), 1);
            q.roughness.as_mut().unwrap().source = over;
            error("Size", None)
        }
        "filtered-roughness" => {
            q.roughness.as_mut().unwrap().source = &filtered;
            slot_error("UnsupportedSource", Roughness)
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
            q.roughness.as_mut().unwrap().source = &compressed;
            slot_error("UnsupportedSource", Roughness)
        }
        "nan-roughness-transform" => {
            q.roughness.as_mut().unwrap().transform.scale[0] = f32::NAN;
            slot_error("InvalidTransform", Roughness)
        }
        "huge-color-transform" => {
            q.color.as_mut().unwrap().transform.offset[0] = 65_537.0;
            slot_error("InvalidTransform", Color)
        }
        "ordinary-dummy-transform" => {
            Arc::make_mut(&mut f.draws[0].material).base_color_uv.scale[0] = f32::MAX;
            error("UnsupportedSurface", Some(0))
        }
        "primary-domain" => {
            let m = &f.draws[0].mesh;
            let mut v = m.vertices().to_vec();
            for p in &mut v {
                p.uv = [f32::MAX, 0.25];
            }
            f.draws[0].mesh = Arc::new(MeshData::from_vertices(v, m.indices().to_vec()).unwrap());
            error("UnsupportedSurface", Some(0))
        }
        "authored-custom" => {
            let src = CustomShaderSource::new(
                "R94 authored custom denial",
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
        "unlit-selected" => {
            Arc::make_mut(&mut f.draws[0].material).unlit = true;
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
        "jitter" => {
            f.apply_subpixel_jitter([0.125, 0.0]).unwrap();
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
        "array-target" => {
            layers = 2;
            error("InvalidTarget", None)
        }
        "mip-target" => {
            mip_count = 2;
            error("InvalidTarget", None)
        }
        "target-budget" => {
            size = [2049, 2048];
            error("ResourceBudget", None)
        }
        "invalid-frame" => {
            f.clear[0] = f32::NAN;
            error("Frame", None)
        }
        "hidden-unbound-selected" => {
            f = frame(CASES[21], false);
            f.draws[0].selected = true;
            q.draw_index = 1;
            error("UnsupportedSurface", Some(0))
        }
        "perspective-camera" => {
            let mut p = neutral(true, true);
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
            // union (16 MiB + 4 B), not only roughness or per-slot budgets.
            let big = large.as_ref().unwrap();
            assert_eq!(big.rgba().len(), 16 * 1024 * 1024);
            assert_eq!(tiny.rgba().len(), 4);
            q.roughness.as_mut().unwrap().source = big;
            q.color.as_mut().unwrap().source = &tiny;
            vec![q]
        }
        "late-invalid-slot" => {
            f = frame(CASES[21], false);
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
    let t = target(r, size, format, renderable, layers, mip_count);
    let sentinel = seed(r, &t);
    let before = read(r, &t);
    raw(mode, name, "deny-before", &before);
    assert_eq!(before, sentinel);
    if name == "consumed-backend" {
        real_fault(r);
        println!("R94_BACKEND mode={mode} real_callback=true consumed_once=true");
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
        Some(Roughness) => "roughness",
        Some(Color) => "color",
        None => "none",
    };
    println!(
        "R94_DENIAL mode={mode} name={name} expected={} ordinal={ordinal} slot={slot} observed={} bytes={} unchanged=true",
        expected.kind,
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}

fn read_after_ordinary(r: &mut Renderer, f: &Frame, t: &wgpu::Texture) -> Vec<u8> {
    r.render(f, t).unwrap();
    read(r, t)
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
            Arc::new(Material {
                base_color: [values[i], values[i], values[i], 1.0],
                unlit: true,
                ..Default::default()
            }),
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
    println!("R94_CALIBRATION mode={mode} codes=0,137,187,225,255 ideal_mid=188 exact=true");
}

fn lifecycle(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let a = Case {
        roughness: Some([64; 4]),
        color: Some([WHITE; 4]),
        baked_r: [64; 4],
        baked_c: [WHITE; 4],
        ..BASE
    };
    let b = Case {
        roughness: Some([255; 4]),
        color: Some([BLUE; 4]),
        baked_r: [255; 4],
        baked_c: [BLUE; 4],
        ..BASE
    };
    let f = frame(BASE, false);
    let fa = frame(a, true);
    let fb = frame(b, true);
    let (ai, ac) = sources(a);
    let (bi, bc) = sources(b);
    let qa = requests(a, ai.as_ref(), ac.as_ref());
    let qb = requests(b, bi.as_ref(), bc.as_ref());
    let t = color_target(r, DIM);
    let o = ordinary(r, BASE, &f, &t, false);
    raw(mode, "life", "ordinary", &o);
    let ba = ordinary(r, a, &fa, &t, true);
    raw(mode, "life", "a-baked", &ba);
    let bb = ordinary(r, b, &fb, &t, true);
    raw(mode, "life", "b-baked", &bb);
    assert_eq!(changes(&o, &ba), 1024);
    assert_eq!(changes(&o, &bb), 1024);
    assert_eq!(changes(&ba, &bb), 1024);
    if let Some(call) = route {
        for (role, q, expected, uploads) in [
            ("a-mapped", &qa, &ba, 2),
            ("b-mapped", &qb, &bb, 2),
            ("a-returned", &qa, &ba, 0),
        ] {
            let st = call(r, &f, &t, q).unwrap();
            stats(st, BASE, false, true);
            assert_eq!(st.texture_uploads, uploads);
            let out = read(r, &t);
            raw(mode, "life", role, &out);
            assert_eq!(&out, expected);
        }
    }
    let repeat = ordinary(r, BASE, &f, &t, false);
    raw(mode, "life", "ordinary-interlude", &repeat);
    assert_eq!(repeat, o);
    if let Some(call) = route {
        let st = call(r, &f, &t, &qa).unwrap();
        assert_eq!(st.texture_uploads, 0);
        let out = read(r, &t);
        raw(mode, "life", "a-after-interlude", &out);
        assert_eq!(out, ba);
    }
    r.clear_cache();
    let clear = ordinary(r, BASE, &f, &t, false);
    raw(mode, "life", "ordinary-after-clear", &clear);
    assert_eq!(clear, o);
    if let Some(call) = route {
        let st = call(r, &f, &t, &qa).unwrap();
        assert_eq!(st.texture_uploads, 2);
        let out = read(r, &t);
        raw(mode, "life", "a-after-clear", &out);
        assert_eq!(out, ba);
    }
    let rt = color_target(r, [65, 33]);
    let ro = ordinary(r, BASE, &f, &rt, false);
    raw(mode, "life", "resize-ordinary", &ro);
    let rb = ordinary(r, a, &fa, &rt, true);
    raw(mode, "life", "resize-baked", &rb);
    assert_ne!(ro, rb);
    if let Some(call) = route {
        call(r, &f, &rt, &qa).unwrap();
        let out = read(r, &rt);
        raw(mode, "life", "resize-mapped", &out);
        assert_eq!(out, rb);
    }
    println!(
        "R94_LIFECYCLE mode={mode} desired={} sources=aba clear=true resize=65x33 exact=true uploads={}",
        route.is_some(),
        if route.is_some() {
            "2,2,0,0,2"
        } else {
            "not-called"
        }
    );
}
// Multisampled color targets cannot be directly copied. This actual denial
// compares complete resolved before/after images, not hidden per-sample values.
fn msaa_denial(r: &mut Renderer, mode: &str, route: Option<Route>) {
    let t = r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R94 actual MSAA color rejection"),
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
    let (i, c) = sources(BASE);
    let q = requests(BASE, i.as_ref(), c.as_ref());
    let observed = route.map(|call| call(r, &f, &t, &q).unwrap_err());
    resolve(r, wgpu::LoadOp::Load);
    let after = read(r, &resolved);
    raw(mode, "msaa-target", "deny-after", &after);
    assert_eq!(before, after);
    if let Some(e) = observed {
        assert_eq!(e, error("InvalidTarget", None));
    }
    println!(
        "R94_DENIAL mode={mode} name=msaa-target expected=InvalidTarget ordinal=none slot=none observed={} bytes={} unchanged=true",
        observed.map_or("not-called", |e| e.kind),
        before.len()
    );
}
fn recovery(r: &mut Renderer, mode: &str, route: Option<Route>) {
    // Immediately after the genuine consumed fault denial, no cache clear.
    let f = frame(BASE, false);
    let reference = frame(BASE, true);
    let (i, c) = sources(BASE);
    let q = requests(BASE, i.as_ref(), c.as_ref());
    let t = color_target(r, DIM);
    let out = route.map(|call| {
        let st = call(r, &f, &t, &q).unwrap();
        stats(st, BASE, false, true);
        read(r, &t)
    });
    let ordinary = ordinary(r, BASE, &f, &t, false);
    raw(mode, "recovery", "ordinary", &ordinary);
    let baked = read_after_ordinary(r, &reference, &t);
    raw(mode, "recovery", "baked", &baked);
    assert_eq!(changes(&ordinary, &baked), BASE.gap);
    if let Some(out) = out {
        raw(mode, "recovery", "mapped", &out);
        assert_eq!(out, baked);
    }
    println!(
        "R94_RECOVERY mode={mode} actual_mapped={} ordinary_baked_gap=768 no_clear=true",
        route.is_some()
    );
}
/// Execute the same genuine legacy observations first in each native phase.
/// Old sentinels are no-call controls, not corrected typed errors.
pub fn run(route: Option<Route>) {
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, samples, false);
        calibration(&mut r, mode);
        for c in CASES {
            observe_chart(&mut r, mode, c, route);
        }
        lifecycle(&mut r, mode, route);
        empty_control(&mut r, mode, route);
        // Real MSAA target rejection, then the ordinary full denial matrix
        // whose last case is the genuine consumed backend error.
        msaa_denial(&mut r, mode, route);
        for name in DENIAL_NAMES {
            observe_denial(&mut r, mode, name, route);
        }
        recovery(&mut r, mode, route);
    }
    let mut r = renderer("tier1", 1, true);
    empty_control(&mut r, "tier1", route);
    observe_denial(&mut r, "tier1", "tier1", route);
    println!(
        "R94_TERMINAL desired={} charts=48 intended=38 healthy=10 denials=91",
        route.is_some()
    );
}

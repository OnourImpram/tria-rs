//! R77 explicit independent native green MASK oracle. No product instrumentation.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuDrawOpacityMask, CpuOpacityMaskUv,
    Draw, Frame, Material, NodeShadows, SoftwareFramebuffer, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, Stats, wgpu};

const SIZE: u32 = 64;
const FORMAT: wgpu::TextureFormat = wgpu::TextureFormat::Rgba8UnormSrgb;
const RED: [u8; 4] = [255, 0, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];

#[derive(Clone, Copy)]
pub struct Request<'a> {
    pub draw_index: usize,
    pub source: &'a Arc<Texture>,
    pub uv: CpuOpacityMaskUv,
    pub transform: TextureTransform,
}

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    green: [u8; 2],
    shift: bool,
    complementary: bool,
    factor: f32,
    vertex_alpha: f32,
    base_alpha: Option<[u8; 2]>,
    cutoff: f32,
    legacy: [bool; 2],
    desired: [bool; 2],
    standard: bool,
}

const BINARY: Case = Case {
    name: "green-decoy-binary",
    green: [0, 255],
    shift: false,
    complementary: false,
    factor: 1.0,
    vertex_alpha: 1.0,
    base_alpha: None,
    cutoff: 0.5,
    legacy: [true, true],
    desired: [false, true],
    standard: false,
};

const CASES: [Case; 10] = [
    BINARY,
    Case {
        name: "green-127-128",
        green: [127, 128],
        ..BINARY
    },
    Case {
        name: "repeat-shift",
        shift: true,
        desired: [true, false],
        ..BINARY
    },
    Case {
        name: "retained-source-uv0",
        complementary: true,
        desired: [true, false],
        ..BINARY
    },
    Case {
        name: "base-vertex-factor-intersection",
        factor: 0.5,
        vertex_alpha: 0.5,
        base_alpha: Some([255, 128]),
        cutoff: 0.2,
        legacy: [true, false],
        desired: [false, false],
        ..BINARY
    },
    Case {
        name: "inclusive-cutoff",
        factor: 0.5,
        ..BINARY
    },
    Case {
        name: "cutoff-zero",
        green: [0, 0],
        cutoff: 0.0,
        desired: [true, true],
        ..BINARY
    },
    Case {
        name: "white-green-noop",
        green: [255, 255],
        desired: [true, true],
        ..BINARY
    },
    Case {
        name: "base-alpha-retained",
        green: [255, 255],
        base_alpha: Some([0, 255]),
        legacy: [false, true],
        desired: [false, true],
        ..BINARY
    },
    // Standard shading, independent emissive-red endpoint and no direct or
    // ambient illumination. No claim about arbitrary lit cross-backend pixels.
    Case {
        name: "standard-emissive",
        standard: true,
        ..BINARY
    },
];

fn source(c: Case) -> Arc<Texture> {
    Arc::new(
        Texture::new(2, 1, vec![255, c.green[0], 255, 255, 0, c.green[1], 0, 0])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(
                if c.shift {
                    AddressMode::Repeat
                } else {
                    AddressMode::ClampToEdge
                },
                AddressMode::ClampToEdge,
            ),
    )
}

fn request(c: Case, t: &Arc<Texture>) -> Request<'_> {
    Request {
        draw_index: 2,
        source: t,
        uv: if c.complementary {
            CpuOpacityMaskUv::Complementary
        } else {
            CpuOpacityMaskUv::Primary
        },
        transform: TextureTransform {
            offset: [if c.shift { 0.5 } else { 0.0 }, 0.0],
            ..Default::default()
        },
    }
}

fn quad([l, b, r, t]: [f32; 4], z: f32, alpha: f32, complementary: bool) -> Arc<MeshData> {
    let uv = [[0.0, 1.0], [1.0, 1.0], [1.0, 0.0], [0.0, 0.0]];
    let mut mesh = MeshData::from_vertices(
        [[l, b], [r, b], [r, t], [l, t]]
            .into_iter()
            .zip(uv)
            .map(|([x, y], uv)| Vertex {
                position: Vec3::new(x, y, z),
                normal: Vec3::Z,
                uv,
            })
            .collect(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    mesh.set_colors(Some(vec![[1.0, 1.0, 1.0, alpha]; 4]))
        .unwrap();
    if complementary {
        // Actual source UV0 reverses U, independently of authored primary/UV1.
        mesh.set_uv1(Some(uv.to_vec())).unwrap();
        mesh.set_source_uv0(Some(uv.map(|[u, v]| [1.0 - u, v]).to_vec()))
            .unwrap();
    }
    Arc::new(mesh)
}

fn material(color: [f32; 4]) -> Arc<Material> {
    Arc::new(Material {
        base_color: color,
        unlit: true,
        ..Default::default()
    })
}

fn red_material(standard: bool, alpha: f32) -> Material {
    if standard {
        Material {
            base_color: [0.0, 0.0, 0.0, alpha],
            emissive: [1.0, 0.0, 0.0],
            ..Default::default()
        }
    } else {
        Material {
            base_color: [1.0, 0.0, 0.0, alpha],
            unlit: true,
            ..Default::default()
        }
    }
}

fn add(
    scene: &mut Scene,
    frame: &mut Frame,
    mesh: Arc<MeshData>,
    mat: Arc<Material>,
    model: Mat4,
    mask: u32,
) {
    let id = scene
        .add_root(Node::new("R77 ordinary static MASK"))
        .unwrap();
    frame.draws.push(
        Draw::new(id, mesh, mat, model)
            .unwrap()
            .with_layer_mask(mask)
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
}

fn background() -> (Scene, Frame) {
    let eye = Vec3::ZERO;
    let view = Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap();
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 1.0, 5.0).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.ambient = [0.0; 3];
    f.sun.color = [0.0; 3];
    f.lights.sun = None;
    f.lights.hemisphere = None;
    f.lights.environment = None;
    f.csm = None;
    f.environment = None;
    f.post_process.tone_map = ToneMapMode::Linear;
    f.post_process.outline_width = 0.0;
    let mut s = Scene::new();
    // Earlier hidden ordinal: request must refer to original Frame::draws[2].
    add(
        &mut s,
        &mut f,
        quad([-1.0, -1.0, 1.0, 1.0], -1.5, 1.0, false),
        material([0.0, 1.0, 0.0, 1.0]),
        Mat4::IDENTITY,
        0,
    );
    add(
        &mut s,
        &mut f,
        quad([-1.0, -1.0, 1.0, 1.0], -4.0, 1.0, false),
        material([0.0, 0.0, 1.0, 1.0]),
        Mat4::IDENTITY,
        u32::MAX,
    );
    (s, f)
}

fn frame(c: Case) -> Frame {
    let (mut s, mut f) = background();
    let mut m = red_material(c.standard, c.factor);
    m.alpha_cutoff = Some(c.cutoff);
    m.texture = c.base_alpha.map(|a| {
        Arc::new(
            Texture::new(2, 1, vec![255, 255, 255, a[0], 255, 255, 255, a[1]])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge),
        )
    });
    add(
        &mut s,
        &mut f,
        quad(
            [-0.5, -0.5, 0.5, 0.5],
            -2.0,
            c.vertex_alpha,
            c.complementary,
        ),
        Arc::new(m),
        Mat4::IDENTITY,
        u32::MAX,
    );
    assert_eq!(f.draws.len(), 3);
    f.validate().unwrap();
    f
}

fn reference(c: Case, visible: [bool; 2]) -> Frame {
    let (mut s, mut f) = background();
    for (half, show) in visible.into_iter().enumerate() {
        if show {
            let x = if half == 0 { -0.5 } else { 0.0 };
            add(
                &mut s,
                &mut f,
                quad([x, -0.5, x + 0.5, 0.5], -2.0, 1.0, false),
                Arc::new(red_material(c.standard, 1.0)),
                Mat4::IDENTITY,
                u32::MAX,
            );
        }
    }
    f.validate().unwrap();
    f
}

fn literal(visible: [bool; 2]) -> Vec<u8> {
    let mut out = Vec::with_capacity((SIZE * SIZE * 4) as usize);
    for y in 0..SIZE {
        for x in 0..SIZE {
            out.extend(
                if (16..48).contains(&y)
                    && ((visible[0] && (16..32).contains(&x))
                        || (visible[1] && (32..48).contains(&x)))
                {
                    RED
                } else {
                    BLUE
                },
            );
        }
    }
    out
}

fn group_background() -> (Scene, Frame) {
    let (mut s, mut f) = background();
    // A farther green quad is visible in the holes, but occluded by surviving
    // near red samples. This witnesses actual depth behavior by final color;
    // no GPU depth readback or opaque submission-order claim.
    add(
        &mut s,
        &mut f,
        quad([-0.75, -0.5, 0.75, 0.5], -3.0, 1.0, false),
        material([0.0, 1.0, 0.0, 1.0]),
        Mat4::IDENTITY,
        u32::MAX,
    );
    (s, f)
}

fn group_frame() -> Frame {
    let (mut s, mut f) = group_background();
    let mesh = quad([-0.25, -0.5, 0.25, 0.5], -2.0, 1.0, false);
    let mut m = red_material(false, 1.0);
    m.alpha_cutoff = Some(0.5);
    let m = Arc::new(m);
    for x in [-0.5, 0.0, 0.5] {
        add(
            &mut s,
            &mut f,
            mesh.clone(),
            m.clone(),
            Mat4::from_translation(Vec3::new(x, 0.0, 0.0)),
            u32::MAX,
        );
    }
    assert_eq!(f.draws.len(), 6);
    assert!(f.draws[3..].windows(2).all(
        |w| Arc::ptr_eq(&w[0].mesh, &w[1].mesh) && Arc::ptr_eq(&w[0].material, &w[1].material)
    ));
    f.validate().unwrap();
    f
}

fn group_ref(desired: bool) -> Frame {
    let (mut s, mut f) = group_background();
    let intervals = if desired {
        vec![[-0.5, -0.25], [-0.25, 0.0], [0.25, 0.75]]
    } else {
        vec![[-0.75, 0.75]]
    };
    for [l, r] in intervals {
        add(
            &mut s,
            &mut f,
            quad([l, -0.5, r, 0.5], -2.0, 1.0, false),
            material([1.0, 0.0, 0.0, 1.0]),
            Mat4::IDENTITY,
            u32::MAX,
        );
    }
    f.validate().unwrap();
    f
}

fn group_literal(desired: bool) -> Vec<u8> {
    let mut out = Vec::with_capacity((SIZE * SIZE * 4) as usize);
    for y in 0..SIZE {
        for x in 0..SIZE {
            let color = if !(16..48).contains(&y) || !(8..56).contains(&x) {
                BLUE
            } else if !desired || (16..32).contains(&x) || (40..56).contains(&x) {
                RED
            } else {
                GREEN
            };
            out.extend(color);
        }
    }
    out
}

fn group_requests(t: &Arc<Texture>) -> [Request<'_>; 2] {
    // Same source allocation and same mesh/material allocation; two distinct
    // per-draw transform bindings, plus one unbound adjacent original draw.
    [
        Request {
            draw_index: 4,
            source: t,
            uv: CpuOpacityMaskUv::Primary,
            transform: TextureTransform {
                offset: [0.5, 0.0],
                ..Default::default()
            },
        },
        Request {
            draw_index: 3,
            source: t,
            uv: CpuOpacityMaskUv::Primary,
            transform: TextureTransform::default(),
        },
    ]
}

fn changes(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(x, y)| x != y)
        .count()
}

fn write_raw(name: &str, b: &[u8]) {
    assert_eq!(b.len(), (SIZE * SIZE * 4) as usize);
    if let Some(root) = std::env::var_os("TRIA_R77_GPU_OPACITY_EVIDENCE") {
        let root = PathBuf::from(root);
        std::fs::create_dir_all(&root).unwrap();
        let p = root.join(format!("{name}.rgba"));
        assert!(!p.exists());
        std::fs::write(p, b).unwrap();
    }
}

fn cpu(f: &Frame, requests: &[Request<'_>]) -> Vec<u8> {
    let mut fb = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    let masks: Vec<_> = requests
        .iter()
        .map(|r| CpuDrawOpacityMask {
            draw_index: r.draw_index,
            source: r.source.as_ref(),
            uv: r.uv,
            transform: r.transform,
        })
        .collect();
    if masks.is_empty() {
        fb.render_with_workers(f, 1).unwrap();
    } else {
        fb.render_with_opacity_masks(f, &masks, 1).unwrap();
    }
    fb.pixels().as_flattened().to_vec()
}

fn cpu_cases() {
    for c in CASES {
        let t = source(c);
        let f = frame(c);
        let r = request(c, &t);
        let old = cpu(&f, &[]);
        let old_ref = cpu(&reference(c, c.legacy), &[]);
        let desired = cpu(&f, &[r]);
        let desired_ref = cpu(&reference(c, c.desired), &[]);
        assert_eq!(old, literal(c.legacy));
        assert_eq!(old_ref, old);
        assert_eq!(desired, literal(c.desired));
        assert_eq!(desired_ref, desired);
        for (role, b) in [
            ("ordinary", &old),
            ("reference-old", &old_ref),
            ("masked", &desired),
            ("reference-new", &desired_ref),
        ] {
            write_raw(&format!("cpu-{}-{role}", c.name), b);
        }
        println!(
            "R77_GPU_OPACITY_CPU case={} gap={} exact=true",
            c.name,
            changes(&old, &desired)
        );
    }
    let t = source(Case {
        shift: true,
        ..BINARY
    });
    let f = group_frame();
    let old = cpu(&f, &[]);
    let old_ref = cpu(&group_ref(false), &[]);
    let desired = cpu(&f, &group_requests(&t));
    let desired_ref = cpu(&group_ref(true), &[]);
    assert_eq!(old, group_literal(false));
    assert_eq!(old, old_ref);
    assert_eq!(desired, group_literal(true));
    assert_eq!(desired, desired_ref);
    for (role, b) in [
        ("ordinary", &old),
        ("reference-old", &old_ref),
        ("masked", &desired),
        ("reference-new", &desired_ref),
    ] {
        write_raw(&format!("cpu-group-{role}"), b);
    }
    println!(
        "R77_GPU_OPACITY_CPU case=group gap={} exact=true",
        changes(&old, &desired)
    );
}

fn renderer(mode: &str, role: &str, samples: u32, forced: bool) -> Renderer {
    let r = pollster::block_on(Renderer::headless(Options {
        force_fallback_adapter: true,
        sample_count: samples,
        shadow_size: 0,
        force_tier1: forced,
    }))
    .unwrap();
    let tier = if forced {
        RenderTier::WebGl2Downlevel
    } else {
        RenderTier::WebGpuFull
    };
    assert_eq!(r.tier(), tier);
    assert_eq!(r.sample_count(), samples);
    assert_eq!(r.format(), FORMAT);
    assert_eq!(r.hdr_format(), wgpu::TextureFormat::Rgba16Float);
    let a = r.adapter_info();
    assert_eq!(
        (a.backend, a.device_type),
        (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
    );
    assert!(a.name.to_lowercase().contains("llvmpipe"));
    println!(
        "R77_GPU_OPACITY_ADAPTER mode={mode} role={role} tier={tier:?} samples={samples} {a:?}"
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
fn target(r: &Renderer, format: wgpu::TextureFormat) -> wgpu::Texture {
    r.device().create_texture(&wgpu::TextureDescriptor {
        label: Some("R77 observation target"),
        size: extent(),
        mip_level_count: 1,
        sample_count: 1,
        dimension: wgpu::TextureDimension::D2,
        format,
        usage: wgpu::TextureUsages::RENDER_ATTACHMENT
            | wgpu::TextureUsages::COPY_DST
            | wgpu::TextureUsages::COPY_SRC,
        view_formats: &[],
    })
}
fn sentinel() -> Vec<u8> {
    (0..SIZE * SIZE)
        .flat_map(|i| {
            [
                (i * 3 % 251) as u8,
                (i * 7 % 251) as u8,
                (i * 11 % 251) as u8,
                (i * 13 % 251) as u8,
            ]
        })
        .collect()
}
fn upload(r: &Renderer, t: &wgpu::Texture, b: &[u8]) {
    r.queue().write_texture(
        t.as_image_copy(),
        b,
        wgpu::TexelCopyBufferLayout {
            offset: 0,
            bytes_per_row: Some(SIZE * 4),
            rows_per_image: Some(SIZE),
        },
        extent(),
    );
}
fn read(r: &Renderer, t: &wgpu::Texture) -> Vec<u8> {
    let buffer = r.device().create_buffer(&wgpu::BufferDescriptor {
        label: Some("R77 observation only"),
        size: u64::from(SIZE * SIZE * 4),
        usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
        mapped_at_creation: false,
    });
    let mut e = r
        .device()
        .create_command_encoder(&wgpu::CommandEncoderDescriptor {
            label: Some("R77 observation only"),
        });
    e.copy_texture_to_buffer(
        t.as_image_copy(),
        wgpu::TexelCopyBufferInfo {
            buffer: &buffer,
            layout: wgpu::TexelCopyBufferLayout {
                offset: 0,
                bytes_per_row: Some(SIZE * 4),
                rows_per_image: Some(SIZE),
            },
        },
        extent(),
    );
    r.queue().submit([e.finish()]);
    let s = buffer.slice(..);
    let (tx, rx) = std::sync::mpsc::sync_channel(1);
    s.map_async(wgpu::MapMode::Read, move |v| tx.send(v).unwrap());
    let _ = r.device().poll(wgpu::Maintain::Wait);
    rx.recv().unwrap().unwrap();
    r.check_errors().unwrap();
    let out = s.get_mapped_range().to_vec();
    buffer.unmap();
    out
}
fn ordinary(r: &mut Renderer, f: &Frame) -> Vec<u8> {
    r.render_to_rgba(f, SIZE, SIZE).unwrap().rgba
}

const DENIALS: [(&str, &str); 17] = [
    ("ordinal", "InvalidDraw"),
    ("duplicate", "DuplicateDraw"),
    ("missing-chart", "MissingSecondaryUv"),
    ("srgb", "UnsupportedSource"),
    ("linear", "UnsupportedSource"),
    ("compressed", "UnsupportedSource"),
    ("stored-mips", "UnsupportedSource"),
    ("nan-transform", "InvalidTransform"),
    ("huge-transform", "InvalidTransform"),
    ("caster", "UnsupportedSurface"),
    ("selected", "UnsupportedSurface"),
    ("opaque", "UnsupportedSurface"),
    ("blend", "UnsupportedSurface"),
    ("optical", "UnsupportedSurface"),
    ("posed", "UnsupportedSurface"),
    ("wrong-target", "InvalidTarget"),
    ("invalid-frame", "Frame"),
];
type RouteResult = Result<Stats, &'static str>;

fn denials(
    r: &mut Renderer,
    mode: &str,
    legacy: bool,
    route: &mut impl FnMut(&mut Renderer, &Frame, &wgpu::Texture, &[Request<'_>]) -> RouteResult,
) {
    let base = frame(BINARY);
    let good = source(BINARY);
    let srgb = Arc::new(good.as_ref().clone().with_color_space(ColorSpace::Srgb));
    let linear = Arc::new(good.as_ref().clone().with_filter(TextureFilter::Linear));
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
    let mips = Arc::new(good.as_ref().clone().with_mipmaps());
    assert_eq!(good.mip_levels(), 1);
    assert!(mips.mip_levels() > 1);
    assert!(compressed.compressed_data().is_some());
    let req = request(BINARY, &good);
    for (case, error) in DENIALS {
        let mut f = base.clone();
        let mut q = req;
        let mut duplicate = false;
        let mut format = FORMAT;
        match case {
            "ordinal" => q.draw_index = usize::MAX,
            "duplicate" => duplicate = true,
            "missing-chart" => q.uv = CpuOpacityMaskUv::Complementary,
            "srgb" => q.source = &srgb,
            "linear" => q.source = &linear,
            "compressed" => q.source = &compressed,
            "stored-mips" => q.source = &mips,
            "nan-transform" => q.transform.scale[0] = f32::NAN,
            "huge-transform" => q.transform.offset[0] = f32::MAX,
            "caster" => f.draws[2].shadows.cast = true,
            "selected" => f.draws[2].selected = true,
            "opaque" => Arc::make_mut(&mut f.draws[2].material).alpha_cutoff = None,
            "blend" => Arc::make_mut(&mut f.draws[2].material).blend = true,
            "optical" => Arc::make_mut(&mut f.draws[2].material).transmission = 0.5,
            "posed" => f.draws[2].morph_weights = vec![0.25],
            "wrong-target" => format = wgpu::TextureFormat::Rgba8Unorm,
            "invalid-frame" => f.clear[0] = f32::NAN,
            _ => unreachable!(),
        }
        assert_eq!(
            f.validate().is_err(),
            case == "invalid-frame",
            "{case} actual portable frame classification"
        );
        let q = if duplicate { vec![q, q] } else { vec![q] };
        let t = target(r, format);
        let literal = sentinel();
        upload(r, &t, &literal);
        let before = read(r, &t);
        assert_eq!(before, literal);
        let observed = if legacy {
            "not-called"
        } else {
            let e = route(r, &f, &t, &q).unwrap_err();
            assert_eq!(e, error, "{case} typed denial");
            e
        };
        let after = read(r, &t);
        assert_eq!(after, before);
        write_raw(&format!("{mode}-deny-{case}-before"), &before);
        write_raw(&format!("{mode}-deny-{case}-after"), &after);
        println!(
            "R77_GPU_OPACITY_DENIAL mode={mode} case={case} expected={error} observed={observed} unchanged=true"
        );
    }
}

pub fn run(
    legacy: bool,
    mut route: impl FnMut(&mut Renderer, &Frame, &wgpu::Texture, &[Request<'_>]) -> RouteResult,
) {
    let phase = if legacy { "legacy" } else { "desired" };
    cpu_cases();
    let mut unresolved = 0;
    let mut targets = 0;
    for (mode, samples) in [("full1", 1), ("full4", 4)] {
        let mut r = renderer(mode, "actual", samples, false);
        let mut ref_r = renderer(mode, "reference", samples, false);
        let mut red = 0;
        let mut rows = 0;
        for c in CASES {
            let f = frame(c);
            let source = source(c);
            let q = request(c, &source);
            let old = ordinary(&mut r, &f);
            let old_ref = ordinary(&mut ref_r, &reference(c, c.legacy));
            let desired_ref = ordinary(&mut ref_r, &reference(c, c.desired));
            assert_eq!(old, literal(c.legacy));
            assert_eq!(old_ref, old);
            assert_eq!(desired_ref, literal(c.desired));
            let t = target(&r, FORMAT);
            route(&mut r, &f, &t, &[]).unwrap();
            let empty = read(&r, &t);
            assert_eq!(empty, old);
            let stats = route(&mut r, &f, &t, &[q]).unwrap();
            assert_eq!(stats.shadow_draws, 0);
            let actual = read(&r, &t);
            assert_eq!(&actual, if legacy { &old_ref } else { &desired_ref });
            let gap = changes(&actual, &desired_ref);
            let needed = c.legacy != c.desired;
            assert_eq!(gap > 0, legacy && needed);
            red += u32::from(gap > 0);
            rows += u32::from(needed);
            for (role, b) in [
                ("ordinary", &old),
                ("reference-old", &old_ref),
                ("reference-new", &desired_ref),
                ("empty", &empty),
                ("actual", &actual),
            ] {
                write_raw(&format!("{mode}-{}-{role}", c.name), b);
            }
            println!(
                "R77_GPU_OPACITY_ROW mode={mode} case={} target={needed} gap={gap} exact=true empty=true",
                c.name
            );
        }
        let f = group_frame();
        let source = source(Case {
            shift: true,
            ..BINARY
        });
        let requests = group_requests(&source);
        let old = ordinary(&mut r, &f);
        let old_ref = ordinary(&mut ref_r, &group_ref(false));
        let desired_ref = ordinary(&mut ref_r, &group_ref(true));
        assert_eq!(old, group_literal(false));
        assert_eq!(old, old_ref);
        assert_eq!(desired_ref, group_literal(true));
        let t = target(&r, FORMAT);
        route(&mut r, &f, &t, &[]).unwrap();
        let empty = read(&r, &t);
        assert_eq!(empty, old);
        for (role, b) in [
            ("ordinary", &old),
            ("reference-old", &old_ref),
            ("reference-new", &desired_ref),
            ("empty", &empty),
        ] {
            write_raw(&format!("{mode}-group-{role}"), b);
        }
        for stage in ["cold", "warm", "after-clear"] {
            if stage == "after-clear" {
                r.clear_cache();
            }
            let stats = route(&mut r, &f, &t, &requests).unwrap();
            assert_eq!(stats.shadow_draws, 0);
            let actual = read(&r, &t);
            assert_eq!(&actual, if legacy { &old_ref } else { &desired_ref });
            write_raw(&format!("{mode}-group-{stage}"), &actual);
            let gap = changes(&actual, &desired_ref);
            assert_eq!(gap > 0, legacy);
            println!(
                "R77_GPU_OPACITY_GROUP mode={mode} stage={stage} gap={gap} shared_mesh_material=true same_source_distinct_transform=true depth_color_exact=true"
            );
        }
        red += u32::from(legacy);
        rows += 1;
        denials(&mut r, mode, legacy, &mut route);
        let after = ordinary(&mut r, &frame(BINARY));
        assert_eq!(after, literal(BINARY.legacy));
        write_raw(&format!("{mode}-ordinary-after"), &after);
        assert_eq!(rows, 8);
        assert_eq!(red, if legacy { 8 } else { 0 });
        targets += rows;
        unresolved += red;
        println!(
            "R77_GPU_OPACITY_MODE mode={mode} targets={rows} unresolved={red} healthy=3 denials=17 raw=92"
        );
    }
    let mut tier1 = renderer("tier1", "actual", 1, true);
    let mut ref_r = renderer("tier1", "reference", 1, true);
    let f = frame(BINARY);
    let old = ordinary(&mut tier1, &f);
    let expected = ordinary(&mut ref_r, &reference(BINARY, BINARY.legacy));
    assert_eq!(old, expected);
    assert_eq!(old, literal(BINARY.legacy));
    let t = target(&tier1, FORMAT);
    route(&mut tier1, &f, &t, &[]).unwrap();
    let empty = read(&tier1, &t);
    assert_eq!(empty, old);
    let literal = sentinel();
    upload(&tier1, &t, &literal);
    let before = read(&tier1, &t);
    assert_eq!(before, literal);
    let source = source(BINARY);
    let observed = if legacy {
        "not-called"
    } else {
        let e = route(&mut tier1, &f, &t, &[request(BINARY, &source)]).unwrap_err();
        assert_eq!(e, "UnsupportedTier");
        e
    };
    let after = read(&tier1, &t);
    assert_eq!(before, after);
    let ordinary_after = ordinary(&mut tier1, &f);
    assert_eq!(ordinary_after, old);
    for (role, b) in [
        ("ordinary", &old),
        ("reference", &expected),
        ("empty", &empty),
        ("before", &before),
        ("after", &after),
        ("ordinary-after", &ordinary_after),
    ] {
        write_raw(&format!("tier1-{role}"), b);
    }
    println!(
        "R77_GPU_OPACITY_TIER1 observed={observed} empty=true ordinary=true untouched=true raw=6"
    );
    assert_eq!(targets, 16);
    println!(
        "R77_GPU_OPACITY_DONE phase={phase} targets={targets} unresolved={unresolved} healthy=6 full_denials=34 tier1_denial=1 raw=234"
    );
    let expected = if legacy && std::env::var_os("TRIA_R77_EXPECT_OLD_RED").is_none() {
        16
    } else {
        0
    };
    assert_eq!(
        unresolved, expected,
        "R77 independent native green opacity MASK capability"
    );
}

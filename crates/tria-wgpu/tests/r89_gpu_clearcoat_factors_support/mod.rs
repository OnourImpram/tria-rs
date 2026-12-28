//! R89 independent packed clearcoat RG scalar-baked chart oracle.
//! Ordinary legacy renders never pretend to run the unavailable mapped route.
use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuClearcoatMapUv,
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
type Pair = [u8; 2];
const CELLS: [Rect; 4] = [
    [16, 16, 32, 32],
    [32, 16, 48, 32],
    [16, 32, 32, 48],
    [32, 32, 48, 48],
];
const FULL: Pair = [255, 255];
const OFF: Pair = [0, 255];
const FLOOR: Pair = [255, 0];
const PACKED: [Pair; 4] = [[0, 0], FLOOR, OFF, FULL];
const HORIZONTAL: [Pair; 4] = [FLOOR, [0, 0], FULL, OFF];
const VERTICAL: [Pair; 4] = [OFF, FULL, [0, 0], FLOOR];
const FRACTIONAL: [Pair; 4] = [OFF, [64, 128], [192, 192], FULL];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const SENTINEL: [u8; 4] = [17, 83, 149, 211];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    source: [Pair; 4],
    baked: [Pair; 4],
    changed: bool,
    amount: f32,
}
const BASE: Case = Case {
    name: "packed-four",
    source: PACKED,
    baked: PACKED,
    changed: true,
    amount: 1.0,
};
// The baked pairs are independent literal texel chart permutations, not a
// call to Texture::sample or the proposed renderer's UV or factor code.
const CASES: [Case; 14] = [
    Case {
        name: "white-neutral",
        source: [FULL; 4],
        baked: [FULL; 4],
        changed: false,
        ..BASE
    },
    Case {
        name: "red-zero",
        source: [OFF; 4],
        baked: [OFF; 4],
        ..BASE
    },
    Case {
        name: "green-split",
        source: [FLOOR, FULL, FLOOR, FULL],
        baked: [FLOOR, FULL, FLOOR, FULL],
        ..BASE
    },
    BASE,
    Case {
        name: "complementary",
        baked: HORIZONTAL,
        ..BASE
    },
    Case {
        name: "retained-source-uv0",
        baked: VERTICAL,
        ..BASE
    },
    Case {
        name: "repeat-shift",
        baked: HORIZONTAL,
        ..BASE
    },
    Case {
        name: "negative-u",
        baked: HORIZONTAL,
        ..BASE
    },
    Case {
        name: "group-physical",
        ..BASE
    },
    Case {
        name: "occluder",
        ..BASE
    },
    Case {
        name: "zero-amount",
        amount: 0.0,
        changed: false,
        ..BASE
    },
    Case {
        name: "decoy-ba",
        ..BASE
    },
    Case {
        name: "no-light",
        changed: false,
        ..BASE
    },
    Case {
        name: "half-authored-fractional",
        source: FRACTIONAL,
        baked: FRACTIONAL,
        amount: 0.5,
        ..BASE
    },
];

/// Test-local request independent of the not-yet-implemented public route.
#[derive(Clone, Copy)]
pub struct Request<'a> {
    /// Original frame ordinal.
    pub draw_index: usize,
    /// Borrowed texture Arc.
    pub source: &'a Arc<Texture>,
    /// Explicit chart, separate from the source's view flag.
    pub uv: CpuClearcoatMapUv,
    /// Explicit map transform.
    pub transform: TextureTransform,
}

/// Test-local exact typed classification, including an ordinal when relevant.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Denial {
    /// Stable expected variant name.
    pub kind: &'static str,
    /// Original named ordinal (if the variant has one).
    pub ordinal: Option<usize>,
}
type Route =
    for<'a> fn(&mut Renderer, &Frame, &wgpu::Texture, &[Request<'a>]) -> Result<Stats, Denial>;
fn error(kind: &'static str, ordinal: Option<usize>) -> Denial {
    Denial { kind, ordinal }
}

fn source(c: Case) -> Arc<Texture> {
    let decoy = c.name == "decoy-ba";
    let rgba = c
        .source
        .iter()
        .enumerate()
        .flat_map(|(i, &[r, g])| {
            let b = [17, 73, 149, 239][i];
            let a = [233, 31, 199, 53][i];
            [
                r,
                g,
                if decoy { 255 - b } else { b },
                if decoy { 255 - a } else { a },
            ]
        })
        .collect();
    Arc::new(
        Texture::new(2, 2, rgba)
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(
                if c.name == "repeat-shift" {
                    AddressMode::Repeat
                } else {
                    AddressMode::ClampToEdge
                },
                AddressMode::ClampToEdge,
            )
            .with_secondary_uv(decoy),
    )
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
            direction: Vec3::new(0.28, 0.0, 0.96),
            color: [1.0; 3],
            intensity: 3.0,
        });
    }
    f
}
fn material(amount: f32, physical: bool, factors: Pair) -> Arc<Material> {
    // Independent scalar authorship: exact RGBA8 normalized factor, then
    // existing scalar material behavior (including its roughness floor).
    Arc::new(Material {
        base_color: [0.2, 0.2, 0.2, 1.0],
        metallic: 0.0,
        roughness: 0.5,
        specular: 0.0,
        clearcoat: amount * (f32::from(factors[0]) / 255.0),
        clearcoat_roughness: 0.6 * (f32::from(factors[1]) / 255.0),
        shading_model: if physical {
            ShadingModel::Physical
        } else {
            ShadingModel::Standard
        },
        ..Default::default()
    })
}
fn vertices([l, t, r, b]: Rect, z: f32) -> [Vertex; 4] {
    // Same represented vertex arithmetic for mapped and scalar-baked draws.
    [[l, b], [r, b], [r, t], [l, t]].map(|[x, y]| Vertex {
        position: Vec3::new(x as f32 / 32.0 - 1.0, 1.0 - y as f32 / 32.0, z),
        normal: Vec3::Z,
        uv: [(x as f32 - 16.0) / 32.0, (y as f32 - 16.0) / 32.0],
    })
}
fn mesh(c: Case, rects: &[Rect], z: f32) -> Arc<MeshData> {
    let mut all = Vec::new();
    let mut indices = Vec::new();
    for &rect in rects {
        let start = u32::try_from(all.len()).unwrap();
        all.extend(vertices(rect, z));
        indices.extend([0, 1, 2, 0, 2, 3].map(|i| start + i));
    }
    let primary: Vec<_> = all.iter().map(|v| v.uv).collect();
    let mut m = MeshData::from_vertices(all, indices).unwrap();
    if c.name == "complementary" {
        m.set_uv1(Some(primary.iter().map(|&[u, v]| [1.0 - u, v]).collect()))
            .unwrap();
    } else if c.name == "retained-source-uv0" {
        // Deliberately contradictory UV1: the retained source UV0 wins.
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
        .add_root(Node::new("R89 original coat chart"))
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
        // One immutable mesh, one ordinary shared Standard material A/B/C,
        // separate authored Physical D. Hidden original ordinal0 precedes
        // the packed visible batch. D and C sample the same texel by distinct
        // exact transforms, so the optional binding runs remain distinct.
        let m = mesh(BASE, &[[8, 16, 20, 48]], -2.0);
        let standard = material(1.0, false, FULL);
        push(
            &mut s,
            &mut f,
            m.clone(),
            standard.clone(),
            Mat4::IDENTITY,
            0,
        );
        for (i, factors) in [[0, 0], FULL, FLOOR, FLOOR].into_iter().enumerate() {
            let mat = if baked {
                material(1.0, i == 3, factors)
            } else if i == 3 {
                material(1.0, true, FULL)
            } else {
                standard.clone()
            };
            let model = Mat4::from_translation(Vec3::new(i as f32 * 14.0 / 32.0, 0.0, 0.0));
            push(&mut s, &mut f, m.clone(), mat, model, u32::MAX);
        }
    } else if baked {
        for (&rect, factors) in CELLS.iter().zip(c.baked) {
            push(
                &mut s,
                &mut f,
                mesh(c, &[rect], -2.0),
                material(c.amount, false, factors),
                Mat4::IDENTITY,
                u32::MAX,
            );
        }
    } else {
        push(
            &mut s,
            &mut f,
            mesh(c, &CELLS, -2.0),
            material(c.amount, false, FULL),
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
fn request(c: Case, tex: &Arc<Texture>) -> Request<'_> {
    let mut transform = TextureTransform::default();
    if c.name == "repeat-shift" {
        transform.offset[0] = 0.5;
    }
    if c.name == "negative-u" {
        transform.scale[0] = -1.0;
        transform.offset[0] = 1.0;
    }
    Request {
        draw_index: 0,
        source: tex,
        uv: if matches!(c.name, "complementary" | "retained-source-uv0") {
            CpuClearcoatMapUv::Complementary
        } else {
            CpuClearcoatMapUv::Primary
        },
        transform,
    }
}
fn requests(c: Case, tex: &Arc<Texture>) -> Vec<Request<'_>> {
    if c.name != "group-physical" {
        return vec![request(c, tex)];
    }
    // Deliberately reverse authored request order; the original packed
    // record order must be A, B(unbound), C, D, not this list.
    [(4, [0.875, 0.25]), (1, [0.25, 0.25]), (3, [0.75, 0.25])]
        .map(|(draw_index, offset)| Request {
            draw_index,
            source: tex,
            uv: CpuClearcoatMapUv::Primary,
            transform: TextureTransform {
                scale: [0.0; 2],
                offset,
                rotation: 0.0,
            },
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
    if std::env::var_os("TRIA_R89_CLEARCOAT_FACTORS_EVIDENCE").is_some() {
        assert_eq!(
            (a.backend, a.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(a.name.to_lowercase().contains("llvmpipe"));
    }
    println!("R89_ADAPTER mode={mode} samples={samples} info={a:?}");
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
        label: Some("R89 caller color sentinel"),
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
        label: Some("R89 complete independent color readback"),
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
    if let Some(root) = std::env::var_os("TRIA_R89_CLEARCOAT_FACTORS_EVIDENCE") {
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
    let tex = source(c);
    let q = requests(c, &tex);
    let t = target(r, FORMAT, true);
    let a = ordinary(r, c, &f, &t, false);
    raw(mode, c.name, "ordinary", &a);
    let b = ordinary(r, c, &reference, &t, true);
    raw(mode, c.name, "baked", &b);
    let repeat = ordinary(r, c, &f, &t, false);
    raw(mode, c.name, "ordinary-repeat", &repeat);
    assert_eq!(a, repeat, "{} ordinary repeat", c.name);
    assert_eq!(a != b, c.changed, "{} genuine scalar-gap", c.name);
    let changed = changes(&a, &b);
    if let Some(call) = route {
        let s = call(r, &f, &t, &q).unwrap();
        stats(s, c, false, true);
        let actual = read(r, &t);
        raw(mode, c.name, "mapped", &actual);
        assert_eq!(
            actual, b,
            "{} entire independently baked scalar reference",
            c.name
        );
        let repeat_stats = call(r, &f, &t, &q).unwrap();
        stats(repeat_stats, c, false, true);
        let repeated = read(r, &t);
        raw(mode, c.name, "mapped-repeat", &repeated);
        assert_eq!(repeated, b, "{} mapped repeat", c.name);
        if c.name == "group-physical" {
            assert_eq!(s.texture_uploads, 1);
            assert_eq!(repeat_stats.texture_uploads, 0);
            let mut reversed = q.clone();
            reversed.reverse();
            let st = call(r, &f, &t, &reversed).unwrap();
            stats(st, c, false, true);
            assert_eq!(st.texture_uploads, 0);
            let reverse = read(r, &t);
            raw(mode, c.name, "mapped-reversed", &reverse);
            assert_eq!(reverse, b);
            println!(
                "R89_GROUP mode={mode} ordinary_draws=1 mapped_draws=4 visible=4 triangles=8 unique_source_uploads=1 repeated_uploads=0 reversed_exact=true"
            );
        }
    }
    println!(
        "R89_CHART mode={mode} name={} gap={} intended={} actual_mapped={}",
        c.name,
        changed,
        c.changed,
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
        "R89_EMPTY mode={mode} ordinary_exact=true actual_empty={}",
        route.is_some()
    );
}
fn real_fault(r: &Renderer) {
    let _invalid = r
        .device()
        .create_shader_module(wgpu::ShaderModuleDescriptor {
            label: Some("R89 genuine consumed backend diagnostic"),
            source: wgpu::ShaderSource::Wgsl("not valid WGSL".into()),
        });
    let _ = r.device().poll(wgpu::Maintain::Wait);
    assert!(matches!(r.check_errors(), Err(GpuError::Backend(_))));
    assert!(r.check_errors().is_ok());
}
const DENIAL_NAMES: [&str; 28] = [
    "ordinal",
    "duplicate",
    "hidden",
    "empty-draw",
    "missing-chart",
    "srgb",
    "linear",
    "stored-mips",
    "compressed",
    "nan-transform",
    "huge-transform",
    "authored-custom",
    "blend",
    "mask",
    "selected",
    "caster",
    "posed",
    "competing-lobe",
    "ibl",
    "bloom",
    "request-budget",
    "unique-budget",
    "wrong-format",
    "missing-render-usage",
    "invalid-frame",
    "hidden-unbound-selected",
    "perspective-camera",
    "consumed-backend",
];
fn observe_denial(r: &mut Renderer, mode: &str, name: &str, route: Option<Route>) {
    let good = source(BASE);
    let srgb = Arc::new(good.as_ref().clone().with_color_space(ColorSpace::Srgb));
    let linear = Arc::new(good.as_ref().clone().with_filter(TextureFilter::Linear));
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
    // Only the actual budget experiment materializes the 16 MiB caller CPU
    // source; it must not be uploaded or sampled on a rejected profile.
    let large = if name == "unique-budget" {
        Some(Arc::new(
            Texture::new(2048, 2048, vec![255; 16 * 1024 * 1024])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        ))
    } else {
        None
    };
    let tiny = Arc::new(
        Texture::new(1, 1, vec![255; 4])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    );
    let mut f = frame(BASE, false);
    let mut q = request(BASE, &good);
    let mut format = FORMAT;
    let mut renderable = true;
    let expected = match name {
        "ordinal" => {
            q.draw_index = usize::MAX;
            error("InvalidDraw", Some(usize::MAX))
        }
        "duplicate" => error("DuplicateDraw", Some(0)),
        "hidden" => {
            f.draws[0].layer_mask = 0;
            error("InvalidDraw", Some(0))
        }
        "empty-draw" => {
            let v = f.draws[0].mesh.vertices().to_vec();
            f.draws[0].mesh = Arc::new(MeshData::from_vertices(v, Vec::new()).unwrap());
            error("InvalidDraw", Some(0))
        }
        "missing-chart" => {
            q.uv = CpuClearcoatMapUv::Complementary;
            error("MissingSecondaryUv", Some(0))
        }
        "srgb" => {
            q.source = &srgb;
            error("UnsupportedSource", Some(0))
        }
        "linear" => {
            q.source = &linear;
            error("UnsupportedSource", Some(0))
        }
        "stored-mips" => {
            q.source = &mips;
            error("UnsupportedSource", Some(0))
        }
        "compressed" => {
            q.source = &compressed;
            error("UnsupportedSource", Some(0))
        }
        "nan-transform" => {
            q.transform.scale[0] = f32::NAN;
            error("InvalidTransform", Some(0))
        }
        "huge-transform" => {
            q.transform.offset[0] = 65_537.0;
            error("InvalidTransform", Some(0))
        }
        "authored-custom" => {
            let src = CustomShaderSource::new(
                "R89 authored custom denial",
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
            Arc::make_mut(&mut f.draws[0].material).sheen_color = [0.25; 3];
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
            f = frame(CASES[8], false);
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
        "consumed-backend" => error("Backend", None),
        "tier1" => error("UnsupportedTier", None),
        _ => unreachable!(),
    };
    let qs = match name {
        "duplicate" => vec![q, q],
        "request-budget" => vec![q; 257],
        "unique-budget" => {
            f = frame(CASES[8], false);
            let big = large.as_ref().unwrap();
            assert_eq!(big.rgba().len(), 16 * 1024 * 1024);
            assert_eq!(tiny.rgba().len(), 4);
            vec![
                Request {
                    draw_index: 1,
                    source: big,
                    ..q
                },
                Request {
                    draw_index: 3,
                    source: &tiny,
                    ..q
                },
            ]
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
        println!("R89_BACKEND mode={mode} real_callback=true consumed_once=true");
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
        "R89_DENIAL mode={mode} name={name} expected={} ordinal={ordinal} observed={} unchanged=true",
        expected.kind,
        observed.map_or("not-called", |e| e.kind)
    );
}

/// Execute the exact same legacy evidence prefix in both lanes. Only desired
/// supplies the future typed route. A legacy denial sentinel is a no-call.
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
            // The observed consumed callback must not poison a subsequent
            // valid explicit frame. Clear the cache and compare to a fresh
            // independent baked frame, without fabricating old capture data.
            r.clear_cache();
            let c = BASE;
            let f = frame(c, false);
            let baked = frame(c, true);
            let tex = source(c);
            let t = target(&r, FORMAT, true);
            let reference = ordinary(&mut r, c, &baked, &t, true);
            let s = call(&mut r, &f, &t, &requests(c, &tex)).unwrap();
            stats(s, c, false, true);
            let recovered = read(&r, &t);
            raw(mode, "recovery", "mapped", &recovered);
            assert_eq!(recovered, reference);
            println!("R89_RECOVERY mode={mode} actual_mapped=true baked_exact=true");
        }
    }
    let mut r = renderer("tier1", 1, true);
    empty_control(&mut r, "tier1", route);
    observe_denial(&mut r, "tier1", "tier1", route);
    println!(
        "R89_TERMINAL desired={} charts=28 intended=22 healthy=6 denials=57",
        route.is_some()
    );
}

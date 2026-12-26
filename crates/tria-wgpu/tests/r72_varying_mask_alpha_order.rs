//! Actual ordinary MASK threshold, varying decoded texture alpha with proven
//! uniform authored vertex alpha. Same-device independent uniform texture
//! references and raw UNORM normalization controls; no interpolated-alpha,
//! depth, shadow, selection, mip, compressed or performance claim.
#![cfg(not(target_arch = "wasm32"))]

use std::{path::PathBuf, sync::Arc};
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, Material, NodeShadows, SoftwareFramebuffer, Texture, TextureFilter,
    ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, Stats, wgpu};

const SIZE: u32 = 96;
const PIXELS: usize = SIZE as usize * SIZE as usize;
const COVERED: usize = 48 * 48;
const TEXEL_LOW: u8 = 17;
const TEXEL_HIGH: u8 = 191;
const ROLES: [&str; 6] = [
    "ref-lower",
    "ref-equal",
    "ref-above",
    "vary-lower",
    "vary-equal",
    "vary-above",
];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    texel: u8,
    factor: f32,
    vertex: f32,
    canonical: u32,
    legacy: u32,
    target: &'static str,
}

const CASES: [Case; 5] = [
    Case {
        name: "down",
        texel: TEXEL_LOW,
        factor: 0.1,
        vertex: 0.1,
        canonical: 0x3a2e_c340,
        legacy: 0x3a2e_c33f,
        target: "equal-missing",
    },
    Case {
        name: "up",
        texel: TEXEL_LOW,
        factor: 0.1,
        vertex: 0.3,
        canonical: 0x3b03_126f,
        legacy: 0x3b03_1270,
        target: "above-leak",
    },
    Case {
        name: "neutral",
        texel: TEXEL_LOW,
        factor: 0.5,
        vertex: 0.5,
        canonical: 0x3c88_8889,
        legacy: 0x3c88_8889,
        target: "control",
    },
    Case {
        name: "raw17",
        texel: TEXEL_LOW,
        factor: 1.0,
        vertex: 1.0,
        canonical: 0x3d88_8889,
        legacy: 0x3d88_8889,
        target: "control",
    },
    Case {
        name: "raw191",
        texel: TEXEL_HIGH,
        factor: 1.0,
        vertex: 1.0,
        canonical: 0x3f3f_bfc0,
        legacy: 0x3f3f_bfc0,
        target: "control",
    },
];

struct Textures {
    varying: Arc<Texture>,
    low: Arc<Texture>,
    high: Arc<Texture>,
}

impl Textures {
    fn new() -> Self {
        fn texture(a: u8, b: u8) -> Arc<Texture> {
            Arc::new(
                Texture::new(2, 1, vec![255, 255, 255, a, 255, 255, 255, b])
                    .unwrap()
                    .with_color_space(ColorSpace::Linear)
                    .with_filter(TextureFilter::Nearest),
            )
        }
        let result = Self {
            varying: texture(TEXEL_LOW, TEXEL_HIGH),
            low: texture(TEXEL_LOW, TEXEL_LOW),
            high: texture(TEXEL_HIGH, TEXEL_HIGH),
        };
        for t in [&result.varying, &result.low, &result.high] {
            assert_eq!((t.width(), t.height(), t.mip_levels()), (2, 1, 1));
            assert_eq!(t.color_space(), ColorSpace::Linear);
            assert_eq!(t.filter(), TextureFilter::Nearest);
            assert!(t.compressed_data().is_none());
        }
        assert_eq!(result.varying.constant_alpha_byte(), None);
        assert_eq!(result.low.constant_alpha_byte(), Some(TEXEL_LOW));
        assert_eq!(result.high.constant_alpha_byte(), Some(TEXEL_HIGH));
        assert_ne!(result.varying.rgba().as_ptr(), result.low.rgba().as_ptr());
        assert_ne!(result.varying.rgba().as_ptr(), result.high.rgba().as_ptr());
        result
    }

    fn uniform(&self, case: Case) -> &Arc<Texture> {
        if case.texel == TEXEL_LOW {
            &self.low
        } else {
            &self.high
        }
    }
}

fn uv(case: Case) -> [f32; 2] {
    [if case.texel == TEXEL_LOW { 0.25 } else { 0.75 }, 0.5]
}

fn cutoffs(case: Case, textures: &Textures) -> [f32; 3] {
    let sampled = f32::from(case.texel) / 255.0;
    // Independently prove the CPU nearest UNORM sample and the material's
    // established exact uniform-alpha representation agree. Both authored
    // byte values also agree with the rounded reciprocal form.
    assert_eq!(sampled, f32::from(case.texel) * (1.0_f32 / 255.0));
    assert_eq!(textures.varying.sample(uv(case))[3], sampled);
    assert_eq!(textures.uniform(case).sample(uv(case))[3], sampled);
    let canonical = (case.factor * case.vertex) * sampled;
    let legacy = (sampled * case.factor) * case.vertex;
    assert_eq!(canonical.to_bits(), case.canonical);
    assert_eq!(legacy.to_bits(), case.legacy);
    match case.target {
        "equal-missing" => assert_eq!(legacy, canonical.next_down()),
        "above-leak" => assert_eq!(legacy, canonical.next_up()),
        "control" => assert_eq!(legacy, canonical),
        _ => unreachable!(),
    }
    [canonical.next_down(), canonical, canonical.next_up()]
}

fn mesh(case: Case) -> Arc<MeshData> {
    let mut mesh = MeshData::from_vertices(
        [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]]
            .into_iter()
            .map(|[x, y]| Vertex {
                position: Vec3::new(x, y, 0.5),
                normal: Vec3::Z,
                uv: uv(case),
            })
            .collect(),
        vec![0, 1, 2, 0, 2, 3],
    )
    .unwrap();
    mesh.set_colors(Some(vec![[1.0, 1.0, 1.0, case.vertex]; 4]))
        .unwrap();
    assert!(mesh.colors().unwrap().iter().all(|v| v[3] == case.vertex));
    assert!(mesh.has_constant_vertex_alpha());
    Arc::new(mesh)
}

fn empty_frame() -> Frame {
    let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0);
    frame.clear = [0.0; 4];
    frame.csm = None;
    frame.environment = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.validate().unwrap();
    frame
}

fn frame(case: Case, mesh: &Arc<MeshData>, texture: &Arc<Texture>, cutoff: f32) -> Frame {
    let mut frame = empty_frame();
    let material = Arc::new(Material {
        base_color: [1.0, 0.0, 0.0, case.factor],
        texture: Some(Arc::clone(texture)),
        alpha_cutoff: Some(cutoff),
        unlit: true,
        double_sided: true,
        ..Default::default()
    });
    let node = Scene::new()
        .add_root(Node::new("R72 varying decoded alpha ordinary MASK"))
        .unwrap();
    frame.draws.push(
        Draw::new(node, Arc::clone(mesh), material, Mat4::IDENTITY)
            .unwrap()
            .with_shadows(NodeShadows {
                cast: false,
                receive: false,
            }),
    );
    frame.validate().unwrap();
    frame
}

struct Capture {
    rgba: Vec<u8>,
    stats: Option<Stats>,
}

fn covered(raw: &[u8]) -> usize {
    assert_eq!(raw.len(), PIXELS * 4);
    raw.as_chunks::<4>()
        .0
        .iter()
        .filter(|p| **p == [255, 0, 0, 255])
        .count()
}

fn visible_reference() -> Vec<u8> {
    let mut rgba = vec![0; PIXELS * 4];
    for y in 24..72 {
        for x in 24..72 {
            let i = (y * SIZE as usize + x) * 4;
            rgba[i..i + 4].copy_from_slice(&[255, 0, 0, 255]);
        }
    }
    rgba
}

fn write(scope: &str, case: &str, role: &str, raw: &[u8]) {
    if let Some(root) = std::env::var_os("TRIA_R72_MASK_ORDER_EVIDENCE") {
        let name = if case == "blank" {
            format!("{scope}-blank.rgba")
        } else {
            format!("{scope}-{case}-{role}.rgba")
        };
        let path = PathBuf::from(root).join(name);
        assert!(!path.exists());
        std::fs::write(path, raw).unwrap();
    }
}

fn record(scope: &str, case: &str, role: &str, cutoff: Option<f32>, cap: &Capture) {
    let count = covered(&cap.rgba);
    let cutoff = cutoff.map_or_else(|| "none".to_owned(), |c| format!("{:08x}", c.to_bits()));
    if let Some(s) = &cap.stats {
        assert_eq!(s.shadow_draws, 0);
        let nonblank = u32::from(case != "blank");
        assert_eq!(
            (s.instances, s.triangles, s.color_draws),
            (nonblank, u64::from(nonblank) * 2, nonblank)
        );
        println!(
            "R72_MASK_ROW scope={scope} case={case} role={role} cutoff={cutoff} covered={count} instances={} triangles={} draws={} shadow={} mesh={} uploads={} resident_meshes={} resident_textures={}",
            s.instances,
            s.triangles,
            s.color_draws,
            s.shadow_draws,
            s.mesh_uploads,
            s.texture_uploads,
            s.resident_meshes,
            s.resident_textures,
        );
    } else {
        println!(
            "R72_MASK_ROW scope={scope} case={case} role={role} cutoff={cutoff} covered={count} instances=- triangles=- draws=- shadow=- mesh=- uploads=- resident_meshes=- resident_textures=-"
        );
    }
    write(scope, case, role, &cap.rgba);
}

fn run_scope(scope: &str, mut render: impl FnMut(&Frame) -> Capture) -> usize {
    let textures = Textures::new();
    let blank = render(&empty_frame());
    let empty = vec![0; PIXELS * 4];
    let visible = visible_reference();
    assert_eq!(blank.rgba, empty, "blank actual control");
    record(scope, "blank", "blank", None, &blank);
    let mut old_red = 0;
    for case in CASES {
        let thresholds = cutoffs(case, &textures);
        let mesh = mesh(case);
        let mut rendered = Vec::new();
        for (i, role) in ROLES.into_iter().enumerate() {
            let tex = if i < 3 {
                textures.uniform(case)
            } else {
                &textures.varying
            };
            let cutoff = thresholds[i % 3];
            let cap = render(&frame(case, &mesh, tex, cutoff));
            record(scope, case.name, role, Some(cutoff), &cap);
            rendered.push(cap.rgba);
        }
        assert_eq!(covered(&rendered[0]), COVERED);
        assert_eq!(rendered[0], visible, "analytic visible quad reference");
        assert_eq!(rendered[1], rendered[0], "uniform texture equality proof");
        assert_eq!(rendered[2], blank.rgba, "uniform texture next-up proof");
        assert_eq!(rendered[3], rendered[0], "varying texture lower control");
        let mut red = 0;
        match case.target {
            "equal-missing" => {
                assert_eq!(rendered[5], blank.rgba, "downward next-up control");
                if rendered[4] != rendered[1] {
                    assert_eq!(
                        rendered[4], blank.rgba,
                        "only whole blank old failure allowed"
                    );
                    red = 1;
                }
            }
            "above-leak" => {
                assert_eq!(rendered[4], rendered[1], "upward equality control");
                if rendered[5] != rendered[2] {
                    assert_eq!(
                        rendered[5], visible,
                        "only whole visible old failure allowed"
                    );
                    red = 1;
                }
            }
            "control" => {
                assert_eq!(
                    rendered[4], rendered[1],
                    "unchanged normalization/equality control"
                );
                assert_eq!(
                    rendered[5], rendered[2],
                    "unchanged normalization/next-up control"
                );
            }
            _ => unreachable!(),
        }
        old_red += red;
        println!(
            "R72_MASK_CASE scope={scope} case={} texel={} factor={:08x} vertex={:08x} sampled={:08x} canonical={:08x} legacy={:08x} target={} red={red} uniform_proof=true analytic_visible=true varying_source=true",
            case.name,
            case.texel,
            case.factor.to_bits(),
            case.vertex.to_bits(),
            (f32::from(case.texel) / 255.0).to_bits(),
            case.canonical,
            case.legacy,
            case.target,
        );
    }
    old_red
}

#[test]
fn r72_cpu_varying_mask_alpha_order() {
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    let red = run_scope("cpu", |frame| {
        target.render(frame).unwrap();
        Capture {
            rgba: target.pixels().as_flattened().to_vec(),
            stats: None,
        }
    });
    assert_eq!(red, 0, "CPU canonical order must retain all controls");
    println!("R72_MASK_DONE scope=cpu profiles=1 cases=5 raw=31 red=0");
}

#[test]
#[ignore = "requires genuine native Vulkan Full1 Full4 forced Tier1"]
fn r72_gpu_varying_mask_alpha_order() {
    let mut red = 0;
    for (scope, forced, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("tier1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut renderer = pollster::block_on(Renderer::headless(Options {
            force_fallback_adapter: true,
            force_tier1: forced,
            sample_count: samples,
            shadow_size: 0,
        }))
        .unwrap();
        assert_eq!(renderer.tier(), tier);
        assert_eq!(renderer.sample_count(), samples);
        assert_eq!(renderer.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let adapter = renderer.adapter_info();
        assert_eq!(
            (adapter.backend, adapter.device_type),
            (wgpu::Backend::Vulkan, wgpu::DeviceType::Cpu)
        );
        assert!(adapter.name.to_lowercase().contains("llvmpipe"));
        println!("R72_MASK_ADAPTER scope={scope} tier={tier:?} samples={samples} {adapter:?}");
        red += run_scope(scope, |frame| {
            let image = renderer.render_to_rgba(frame, SIZE, SIZE).unwrap();
            assert_eq!((image.width, image.height), (SIZE, SIZE));
            renderer.check_errors().unwrap();
            Capture {
                rgba: image.rgba,
                stats: Some(image.stats),
            }
        });
    }
    println!("R72_MASK_DONE scope=gpu profiles=3 cases=15 raw=93 red={red}");
    assert_eq!(
        red, 0,
        "R72 varying decoded alpha MASK re-associated the proven uniform vertex multiplication"
    );
}

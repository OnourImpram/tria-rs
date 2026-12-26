//! Test-only independently authored native diffuse irradiance references.
//! No lightmap bake, product hook, special GPU shader, timing or cross-backend
//! exact color assumption. Each backend compares full same-mode bytes.
use std::{path::PathBuf, sync::Arc};

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CpuBakedLightmap, CpuBakedLightmapUv, Draw, Frame, Material,
    NodeShadows, SoftwareFramebuffer, Sun, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, RenderedImage, Renderer, wgpu};

pub const SIZE: u32 = 96;
const UV: [[f32; 2]; 4] = [[0., 1.], [1., 1.], [1., 0.], [0., 0.]];
const MODES: [(&str, bool, u32, RenderTier); 3] = [
    ("full1", false, 1, RenderTier::WebGpuFull),
    ("full4", false, 4, RenderTier::WebGpuFull),
    ("tier1", true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Chart {
    Primary,
    Complementary,
    Swapped,
}
#[derive(Clone, Copy)]
pub struct Case {
    name: &'static str,
    chart: Chart,
    target: bool,
}
const fn case(name: &'static str, chart: Chart, target: bool) -> Case {
    Case {
        name,
        chart,
        target,
    }
}
const CASES: [Case; 15] = [
    case("primary", Chart::Primary, true),
    case("complementary", Chart::Complementary, true),
    case("swapped-source-uv0", Chart::Swapped, true),
    case("rotate", Chart::Primary, true),
    case("negative-repeat", Chart::Primary, true),
    case("perspective", Chart::Complementary, true),
    case("linear-mip0", Chart::Primary, true),
    case("mask", Chart::Primary, true),
    case("metal-ao-vertex", Chart::Primary, true),
    case("direct-additive", Chart::Primary, true),
    case("selected-outline", Chart::Primary, true),
    case("zero-intensity", Chart::Primary, false),
    case("metal-one", Chart::Primary, false),
    case("ao-zero", Chart::Primary, false),
    case("empty-bindings", Chart::Primary, false),
];

pub struct Fixture {
    pub ordinary: Frame,
    reference: Frame,
    wrong_mip: Option<Frame>,
    pub source: Arc<Texture>,
    pub uv: CpuBakedLightmapUv,
    pub transform: TextureTransform,
    pub intensity: f32,
    pub active_request: bool,
    visible: u32,
}

fn transform(c: Case) -> TextureTransform {
    match c.name {
        "rotate" => TextureTransform {
            offset: [1., 0.],
            rotation: std::f32::consts::FRAC_PI_2,
            ..Default::default()
        },
        "negative-repeat" => TextureTransform {
            offset: [-0.5, 0.25],
            scale: [-1., 1.],
            rotation: 0.,
        },
        _ => TextureTransform::default(),
    }
}

fn lightmap(c: Case) -> Arc<Texture> {
    let (size, pixels, filter) = if c.name == "linear-mip0" {
        let mut pixels = Vec::with_capacity(64 * 64 * 4);
        for y in 0..64 {
            for x in 0..64 {
                let rgb = match (x % 2, y % 2) {
                    (0, 0) => [255, 0, 0],
                    (1, 0) => [0, 255, 0],
                    (0, 1) => [0, 0, 255],
                    _ => [255, 255, 0],
                };
                pixels.extend([rgb[0], rgb[1], rgb[2], (x + y) as u8]);
            }
        }
        (64, pixels, TextureFilter::Linear)
    } else if c.name == "direct-additive" {
        (
            2,
            vec![
                255, 0, 255, 0, 255, 0, 255, 64, 255, 0, 255, 128, 255, 0, 255, 255,
            ],
            TextureFilter::Nearest,
        )
    } else {
        (
            2,
            vec![
                255, 0, 0, 0, 0, 255, 0, 64, 0, 0, 255, 128, 255, 255, 0, 255,
            ],
            TextureFilter::Nearest,
        )
    };
    // Explicit lightmap chart ignores this source sampling-view bit. Set
    // it opposite the request, including the imported complementary UV0 case.
    let mut texture = Texture::new(size, size, pixels)
        .unwrap()
        .with_color_space(ColorSpace::Linear)
        .with_filter(filter)
        .with_address_modes(
            AddressMode::Repeat,
            if c.name == "negative-repeat" {
                AddressMode::MirrorRepeat
            } else {
                AddressMode::Repeat
            },
        )
        .with_secondary_uv(c.chart == Chart::Primary);
    if c.name == "linear-mip0" {
        texture.generate_mipmaps();
        texture = texture.with_cpu_mip_sampling(true);
        assert_eq!(texture.mip_levels(), 7);
        assert!(!texture.linear_level_zero());
    }
    Arc::new(texture)
}

fn quad(c: Case, rect: [u32; 4], chart: Chart, near: bool) -> Arc<MeshData> {
    let [x0, y0, x1, y1] = rect;
    let points = [[x0, y1], [x1, y1], [x1, y0], [x0, y0]];
    let vertices = points
        .into_iter()
        .enumerate()
        .map(|(i, [x, y])| {
            let nx = x as f32 / (SIZE as f32 / 2.) - 1.;
            let ny = 1. - y as f32 / (SIZE as f32 / 2.);
            // Genuine unequal clip W on the visible perspective panel.
            let position = if c.name == "perspective" {
                let depth = if near {
                    1.25
                } else if i == 0 || i == 3 {
                    2.
                } else {
                    4.
                };
                Vec3::new(nx * depth, ny * depth, -depth)
            } else {
                Vec3::new(nx, ny, if near { 0.25 } else { 0.5 })
            };
            Vertex {
                position,
                normal: Vec3::Z,
                uv: if chart == Chart::Primary {
                    UV[i]
                } else {
                    [0.125, 0.125]
                },
            }
        })
        .collect();
    let mut mesh = MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap();
    match chart {
        Chart::Primary => (),
        Chart::Complementary => mesh.set_uv1(Some(UV.to_vec())).unwrap(),
        Chart::Swapped => {
            mesh.set_uv1(Some(vec![[0.75, 0.75]; 4])).unwrap();
            mesh.set_source_uv0(Some(UV.to_vec())).unwrap();
        }
    }
    if chart != Chart::Primary {
        assert_eq!(mesh.secondary_sampling_uv(), Some(UV.as_slice()));
    }
    if c.name == "metal-ao-vertex" && !near {
        mesh.set_colors(Some(vec![[0.5, 1., 0.5, 1.]; 4])).unwrap();
    }
    Arc::new(mesh)
}

fn draw(
    scene: &mut Scene,
    mesh: Arc<MeshData>,
    material: Material,
    layer: u32,
    selected: bool,
) -> Draw {
    Draw::new(
        scene.add_root(Node::new("R69 lightmap proof")).unwrap(),
        mesh,
        Arc::new(material),
        Mat4::IDENTITY,
    )
    .unwrap()
    .with_layer_mask(layer)
    .with_selected(selected)
    .with_shadows(NodeShadows {
        cast: false,
        receive: false,
    })
}

fn fixture(c: Case) -> Fixture {
    let mut frame = if c.name == "perspective" {
        let mut projection =
            Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1., 1., 8.).unwrap();
        projection.elements[0] = 1.;
        projection.elements[5] = 1.;
        Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO)
    } else {
        Frame::new(Mat4::IDENTITY, Vec3::Z * 2.)
    };
    frame.clear = [0.; 4];
    frame.ambient = [0.; 3];
    frame.sun = Sun {
        direction: Vec3::Z,
        color: if c.name == "direct-additive" {
            [0.125, 0.25, 0.25]
        } else {
            [0.; 3]
        },
    };
    frame.lights.sun = Some(frame.sun);
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.lights.directionals.clear();
    frame.lights.points.clear();
    frame.lights.spots.clear();
    frame.lights.rects.clear();
    frame.lights.point_shadows.clear();
    frame.lights.spot_shadows.clear();
    frame.environment = None;
    frame.csm = None;
    frame.layer_mask = 1;
    frame.post_process.tone_map = ToneMapMode::Linear;
    if c.name == "selected-outline" {
        frame.post_process.outline_width = 2.;
        frame.post_process.outline_color = [1., 0.5, 0., 1.];
    }

    let mut scene = Scene::new();
    // Request ordinal1 stays original despite entirely filtered draw0.
    frame.draws.push(draw(
        &mut scene,
        quad(c, [12, 12, 84, 84], Chart::Primary, true),
        Material {
            unlit: true,
            base_color: [1., 0., 0., 1.],
            double_sided: true,
            ..Default::default()
        },
        2,
        false,
    ));
    let metallic = if c.name == "metal-one" {
        1.
    } else if c.name == "metal-ao-vertex" {
        0.5
    } else {
        0.
    };
    let ao = if c.name == "ao-zero" {
        0.
    } else if c.name == "metal-ao-vertex" {
        0.5
    } else {
        1.
    };
    let emissive = if matches!(c.name, "direct-additive" | "metal-one" | "ao-zero") {
        [0.125, 0.0625, 0.125]
    } else {
        [0.; 3]
    };
    let mut material = Material {
        base_color: [1., 0.5, 0.25, 1.],
        metallic,
        emissive,
        double_sided: true,
        ..Default::default()
    };
    if ao != 1. {
        material.occlusion_texture = Some(Arc::new(
            Texture::new(1, 1, vec![0, 0, 0, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear),
        ));
        material.occlusion_strength = 1. - ao;
    }
    if c.name == "mask" {
        material.alpha_cutoff = Some(0.5);
        material.texture = Some(Arc::new(
            Texture::new(2, 1, vec![255, 255, 255, 0, 255, 255, 255, 255])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest),
        ));
    }
    let rect = if c.name == "linear-mip0" {
        [36, 36, 60, 60]
    } else {
        [12, 12, 84, 84]
    };
    let target = quad(c, rect, c.chart, false);
    if c.name == "perspective" {
        let w = |index: usize| {
            let [x, y, z] = target.vertices()[index].position.to_array();
            frame.view_projection.transform_vec4([x, y, z, 1.])[3]
        };
        assert_eq!((w(0), w(1), w(2), w(3)), (2., 4., 4., 2.));
    }
    frame.draws.push(draw(
        &mut scene,
        target,
        material,
        1,
        c.name == "selected-outline",
    ));
    // A separate actual visible unlit sentinel is never a request target.
    frame.draws.push(draw(
        &mut scene,
        quad(c, [0, 0, 12, 12], Chart::Primary, true),
        Material {
            unlit: true,
            base_color: [1., 0., 1., 1.],
            double_sided: true,
            ..Default::default()
        },
        1,
        false,
    ));
    if c.name == "mask" {
        // Near occluder straddles the existing MASK coverage boundary.
        frame.draws.push(draw(
            &mut scene,
            quad(c, [42, 42, 54, 54], Chart::Primary, true),
            Material {
                unlit: true,
                base_color: [0., 0., 1., 1.],
                double_sided: true,
                ..Default::default()
            },
            1,
            false,
        ));
    }
    frame.validate().unwrap();

    let source = lightmap(c);
    let uv = if c.chart == Chart::Primary {
        CpuBakedLightmapUv::Primary
    } else {
        CpuBakedLightmapUv::Complementary
    };
    let transform = transform(c);
    let intensity = if c.name == "zero-intensity" {
        0.
    } else {
        std::f32::consts::PI * 0.5
    };
    let active_request = c.name != "empty-bindings";
    // Independent authoring: uniform power-of-two effective albedo and
    // Lambert factor, on the same mesh and hardware texture route. No
    // candidate lightmap API/shader is used to construct the reference.
    let mut reference = frame.clone();
    if c.target {
        let tint = if c.name == "metal-ao-vertex" {
            [0.5, 1., 0.5]
        } else {
            [1.; 3]
        };
        let emit: [f32; 3] =
            std::array::from_fn(|i| [1., 0.5, 0.25][i] * tint[i] * 0.5 * (1. - metallic) * ao);
        let m = Arc::make_mut(&mut reference.draws[1].material);
        if c.name == "direct-additive" {
            // The source is uniform (1,0,1), so an independently authored
            // ordinary emissive factor exactly adds the physical dyadic term.
            m.emissive = [emissive[0] + emit[0], emissive[1], emissive[2] + emit[2]];
        } else {
            m.emissive = emit;
            m.emissive_texture = Some(Arc::new(
                source
                    .as_ref()
                    .clone()
                    .with_secondary_uv(uv == CpuBakedLightmapUv::Complementary)
                    .with_linear_level_zero(true)
                    .with_cpu_mip_sampling(false),
            ));
            m.emissive_uv = transform;
        }
    }
    reference.validate().unwrap();
    let wrong_mip = (c.name == "linear-mip0").then(|| {
        let mut wrong = reference.clone();
        Arc::make_mut(&mut wrong.draws[1].material).emissive_texture =
            Some(Arc::new(source.as_ref().clone().with_secondary_uv(false)));
        wrong.validate().unwrap();
        wrong
    });
    Fixture {
        ordinary: frame,
        reference,
        wrong_mip,
        source,
        uv,
        transform,
        intensity,
        active_request,
        visible: if c.name == "mask" { 3 } else { 2 },
    }
}

fn evidence(mode: &str, c: Case, role: &str, ext: &str, bytes: &[u8]) {
    if let Some(root) = std::env::var_os("TRIA_R69_GPU_BAKED_LIGHTMAP_EVIDENCE") {
        let p = PathBuf::from(root).join(format!("{mode}-{}-{role}.{ext}", c.name));
        assert!(!p.exists());
        std::fs::write(p, bytes).unwrap();
    }
}

fn different(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}
fn alpha_exact(a: &[u8], b: &[u8]) -> bool {
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .all(|(a, b)| a[3] == b[3])
}
fn sentinel(b: &[u8]) {
    assert_eq!(b.len(), (SIZE * SIZE * 4) as usize);
    let i = (6 * SIZE + 6) as usize * 4;
    assert_eq!(&b[i..i + 4], &[255, 0, 255, 255]);
    let blank = (90 * SIZE + 90) as usize * 4;
    assert_eq!(&b[blank..blank + 4], &[0, 0, 0, 0]);
}
fn record_cpu(c: Case, role: &str, fb: &SoftwareFramebuffer) -> (Vec<u8>, Vec<u8>) {
    let rgba: Vec<u8> = fb.pixels().iter().flatten().copied().collect();
    let depth: Vec<u8> = fb.depth().iter().flat_map(|x| x.to_le_bytes()).collect();
    sentinel(&rgba);
    evidence("cpu", c, role, "rgba", &rgba);
    evidence("cpu", c, role, "depth-f32le", &depth);
    (rgba, depth)
}

pub fn exercise_cpu() {
    let mut count = 0usize;
    for c in CASES {
        let f = fixture(c);
        let requests: Vec<_> = f
            .active_request
            .then_some(CpuBakedLightmap {
                draw_index: 1,
                source: f.source.as_ref(),
                uv: f.uv,
                transform: f.transform,
                intensity: f.intensity,
            })
            .into_iter()
            .collect();
        let mut ordinary = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        ordinary.render_with_workers(&f.ordinary, 1).unwrap();
        let mut reference = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        reference.render_with_workers(&f.reference, 1).unwrap();
        let mut baked = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        baked
            .render_with_baked_lightmaps(&f.ordinary, &requests, 1)
            .unwrap();
        let mut repeated = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        repeated
            .render_with_baked_lightmaps(&f.ordinary, &requests, 4)
            .unwrap();
        let (a, d) = record_cpu(c, "ordinary", &ordinary);
        let (b, e) = record_cpu(c, "reference", &reference);
        let (q, qd) = record_cpu(c, "requested", &baked);
        let (u, ud) = record_cpu(c, "requested-repeat", &repeated);
        assert_eq!(d, e);
        assert_eq!(d, qd);
        assert_eq!(d, ud);
        assert!(alpha_exact(&a, &b));
        assert_eq!(q, b);
        assert_eq!(q, u);
        let diff = different(&a, &b);
        assert!(if c.target { diff > 100 } else { diff == 0 });
        println!(
            "R69_BAKED_CPU_ROW case={} target={} diff={diff} depth_exact=true requested_exact=true",
            c.name,
            u8::from(c.target)
        );
        count += 1;
    }
    assert_eq!(count, 15);
    println!("R69_BAKED_CPU_DONE rows={count}");
}

fn observe(mode: &str, c: Case, role: &str, f: &Fixture, image: RenderedImage) -> Vec<u8> {
    sentinel(&image.rgba);
    assert_eq!((image.width, image.height), (SIZE, SIZE));
    assert_eq!(image.stats.instances, f.visible);
    assert_eq!(image.stats.triangles, u64::from(f.visible) * 2);
    assert_eq!(image.stats.color_draws, f.visible);
    assert_eq!(image.stats.shadow_draws, 0);
    if role.ends_with("-repeat") {
        assert_eq!(image.stats.mesh_uploads + image.stats.texture_uploads, 0);
    }
    evidence(mode, c, role, "rgba", &image.rgba);
    println!(
        "R69_BAKED_FRAME mode={mode} case={} role={role} instances={} triangles={} color_draws={} shadow_draws={} mesh_uploads={} texture_uploads={}",
        c.name,
        image.stats.instances,
        image.stats.triangles,
        image.stats.color_draws,
        image.stats.shadow_draws,
        image.stats.mesh_uploads,
        image.stats.texture_uploads
    );
    image.rgba
}

pub fn exercise_gpu(
    corrected: bool,
    mut invoke: impl FnMut(&mut Renderer, &Fixture, &str) -> (RenderedImage, &'static str),
) {
    let mut old_total = 0usize;
    let mut rows = 0usize;
    for (mode, force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            force_fallback_adapter: true,
            shadow_size: 0,
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        let ad = gpu.adapter_info();
        assert_eq!(ad.backend, wgpu::Backend::Vulkan);
        assert_eq!(ad.device_type, wgpu::DeviceType::Cpu);
        assert!(ad.name.to_lowercase().contains("llvmpipe"));
        println!("R69_BAKED_ADAPTER mode={mode} tier={tier:?} samples={samples} {ad:?}");
        let mut old = 0;
        let mut targets = 0;
        let mut mip_controls = 0;
        for c in CASES {
            let f = fixture(c);
            gpu.clear_cache();
            let a = observe(
                mode,
                c,
                "ordinary",
                &f,
                gpu.render_to_rgba(&f.ordinary, SIZE, SIZE).unwrap(),
            );
            let ar = observe(
                mode,
                c,
                "ordinary-repeat",
                &f,
                gpu.render_to_rgba(&f.ordinary, SIZE, SIZE).unwrap(),
            );
            let b = observe(
                mode,
                c,
                "reference",
                &f,
                gpu.render_to_rgba(&f.reference, SIZE, SIZE).unwrap(),
            );
            let br = observe(
                mode,
                c,
                "reference-repeat",
                &f,
                gpu.render_to_rgba(&f.reference, SIZE, SIZE).unwrap(),
            );
            assert_eq!(a, ar);
            assert_eq!(b, br);
            assert!(alpha_exact(&a, &b));
            let diff = different(&a, &b);
            assert!(if c.target { diff > 100 } else { diff == 0 });
            if let Some(wrong) = &f.wrong_mip {
                let w = observe(
                    mode,
                    c,
                    "implicit-mip-control",
                    &f,
                    gpu.render_to_rgba(wrong, SIZE, SIZE).unwrap(),
                );
                let differences = different(&b, &w);
                assert!(
                    differences > 5,
                    "level-zero reference must differ from real implicit minification"
                );
                println!(
                    "R69_BAKED_MIP mode={mode} case={} diff={differences}",
                    c.name
                );
                mip_controls += 1;
            }
            let (r, status) = invoke(&mut gpu, &f, mode);
            let q = observe(mode, c, "requested", &f, r);
            let (retry, status2) = invoke(&mut gpu, &f, mode);
            let qr = observe(mode, c, "requested-repeat", &f, retry);
            assert_eq!(status, status2);
            assert_eq!(q, qr);
            let full_target = !force_tier1 && c.target;
            let was_old = full_target && q == a;
            if full_target {
                assert_eq!(&q, if corrected { &b } else { &a });
                old += usize::from(was_old);
                targets += 1;
            } else {
                assert_eq!(q, a);
            }
            let expected_status = if !corrected {
                "legacy"
            } else if !f.active_request || f.intensity == 0. {
                "no-active"
            } else if force_tier1 {
                "unsupported-tier"
            } else {
                "applied"
            };
            assert_eq!(status, expected_status);
            gpu.check_errors().unwrap();
            println!(
                "R69_BAKED_ROW mode={mode} case={} target={} full_target={} diff={diff} old={} status={status}",
                c.name,
                u8::from(c.target),
                u8::from(full_target),
                u8::from(was_old)
            );
            rows += 1;
        }
        assert_eq!(mip_controls, 1);
        assert_eq!(targets, if force_tier1 { 0 } else { 11 });
        println!(
            "R69_BAKED_MODE_DONE mode={mode} targets={targets} old={old} mip_controls={mip_controls}"
        );
        old_total += old;
    }
    assert_eq!(rows, 45);
    println!("R69_BAKED_DONE modes=3 rows={rows} old={old_total}");
    // The old hosted baseline opts into the expected desired-output assertion.
    // The ordinary render API must continue not to apply a profile after
    // the feature exists; its retained legacy compatibility test remains
    // green unless the explicit old-red gate is selected.
    if corrected || std::env::var_os("TRIA_R69_EXPECT_OLD_RED").is_some() {
        assert_eq!(
            old_total, 0,
            "R69 native GPU has no explicit baked diffuse irradiance binding"
        );
    } else {
        assert_eq!(
            old_total, 22,
            "ordinary API must retain the exact legacy no-lightmap output"
        );
    }
}

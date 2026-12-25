//! Test-first, actual same-device verification of the plain final composite.
use super::*;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{CsmSettings, Draw, Material, ToneMapMode};
use tria_scene::{Node, Scene};

const WIDTH: u32 = 81;
const HEIGHT: u32 = 63;
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];
const FORMATS: [TextureFormat; 4] = [
    TextureFormat::Rgba8UnormSrgb,
    TextureFormat::Bgra8UnormSrgb,
    TextureFormat::Rgba8Unorm,
    TextureFormat::Bgra8Unorm,
];

fn camera() -> Frame {
    let eye = Vec3::Z * 3.0;
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection = Mat4::perspective_rh_zo(1.0, WIDTH as f32 / HEIGHT as f32, 0.1, 16.0).unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}

fn draw(f: &mut Frame, mesh: MeshData, m: Material) {
    let mut scene = Scene::new();
    let id = scene.add_root(Node::new("post witness")).unwrap();
    f.draws
        .push(Draw::new(id, Arc::new(mesh), Arc::new(m), Mat4::IDENTITY).unwrap());
}

fn hdr_scene() -> Frame {
    let mut f = camera();
    let mesh = MeshData::plane(1.4, 1.4).unwrap();
    let n = mesh.vertices().len();
    draw(
        &mut f,
        mesh.with_colors(vec![[2.0, 0.0, 1.0, 1.0]; n]).unwrap(),
        Material {
            unlit: true,
            ..Default::default()
        },
    );
    f
}

fn at(im: &crate::RenderedImage, x: u32, y: u32) -> [u8; 4] {
    im.rgba.as_chunks::<4>().0[(y * WIDTH + x) as usize]
}
fn center(im: &crate::RenderedImage) -> [u8; 4] {
    at(im, WIDTH / 2, HEIGHT / 2)
}

struct Case {
    name: &'static str,
    frame: Frame,
    eligible: bool,
    // An independently named graph pass for requested actual effects.
    // The advanced trio is intentionally unsupported on Tier 1.
    pass: Option<&'static str>,
    advanced: bool,
    check: fn(&crate::RenderedImage),
}
fn visible(im: &crate::RenderedImage) {
    // Effects can change colors; still require genuine foreground and
    // nonuniform output, then compare every same-device byte.
    assert!(
        im.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .any(|p| p[0] > 0 || p[1] > 0 || p[2] > 0)
    );
    assert!(im.rgba.as_chunks::<4>().0.iter().any(|p| *p != center(im)));
}

fn positive() -> Vec<Case> {
    let mut clear = camera();
    clear.clear = [0.25, 0.0, 1.0, 0.25];
    let mut neutral = camera();
    neutral.post_process.tone_map = ToneMapMode::Reinhard;
    neutral.ambient = [0.0; 3];
    neutral.sun.color = [0.0; 3];
    draw(
        &mut neutral,
        MeshData::plane(1.4, 1.4).unwrap(),
        Material {
            base_color: [0.0, 0.0, 0.0, 1.0],
            emissive: [1.0 / 3.0, 0.0, 0.0],
            ..Default::default()
        },
    );
    let mut blend = camera();
    blend.clear = [0.0; 4];
    draw(
        &mut blend,
        MeshData::plane(1.4, 1.4).unwrap(),
        Material {
            unlit: true,
            blend: true,
            base_color: [1.0, 0.0, 0.0, 0.25],
            ..Default::default()
        },
    );
    vec![
        Case {
            name: "nonopaque_clear",
            frame: clear,
            eligible: true,
            pass: None,
            advanced: false,
            check: |im| {
                assert!(
                    im.rgba
                        .as_chunks::<4>()
                        .0
                        .iter()
                        .all(|p| *p == [137, 0, 255, 64])
                )
            },
        },
        Case {
            name: "hdr_clip",
            frame: hdr_scene(),
            eligible: true,
            pass: None,
            advanced: false,
            check: |im| {
                assert_eq!(center(im), [255, 0, 255, 255]);
                assert_eq!(at(im, 0, 0), [0, 0, 0, 255]);
            },
        },
        Case {
            name: "neutral_inline_reinhard",
            frame: neutral,
            eligible: true,
            pass: None,
            advanced: false,
            check: |im| {
                assert_eq!(center(im), [137, 0, 0, 255]);
                assert_eq!(at(im, 0, 0), [0, 0, 0, 255]);
            },
        },
        Case {
            name: "blend_alpha",
            frame: blend,
            eligible: true,
            pass: None,
            advanced: false,
            check: |im| {
                assert_eq!(center(im), [137, 0, 0, 64]);
                assert_eq!(at(im, 0, 0), [0, 0, 0, 0]);
            },
        },
    ]
}

type Fallback = (&'static str, Option<&'static str>, bool, fn(&mut Frame));
fn negative() -> Vec<Case> {
    let variants: [Fallback; 19] = [
        ("exposure", None, false, |f| f.post_process.exposure = 1.5),
        ("exposure_next_up", None, false, |f| {
            f.post_process.exposure = 1.0_f32.next_up()
        }),
        ("chromatic", None, false, |f| {
            f.post_process.chromatic_aberration = 0.5
        }),
        ("vignette", None, false, |f| f.post_process.vignette = 0.5),
        ("grain", None, false, |f| f.post_process.film_grain = 0.3),
        ("aces", None, false, |f| {
            f.post_process.tone_map = ToneMapMode::Aces
        }),
        ("agx", None, false, |f| {
            f.post_process.tone_map = ToneMapMode::AgX
        }),
        ("cineon", None, false, |f| {
            f.post_process.tone_map = ToneMapMode::Cineon
        }),
        ("neutral", None, false, |f| {
            f.post_process.tone_map = ToneMapMode::Neutral
        }),
        ("bloom", Some("bloom_down_0"), false, |f| {
            f.post_process.bloom_enabled = true
        }),
        ("ssao", Some("ssao"), false, |f| {
            f.post_process.ssao_enabled = true
        }),
        ("fxaa", Some("fxaa"), false, |f| {
            f.post_process.fxaa_enabled = true
        }),
        ("taa", Some("taa_resolve"), true, |f| {
            f.post_process.taa_enabled = true
        }),
        ("ssr", Some("ssr"), true, |f| {
            f.post_process.ssr_enabled = true
        }),
        ("fog", Some("froxel_apply"), true, |f| {
            f.post_process.volumetric_fog_enabled = true
        }),
        ("dof", Some("lens_apply"), false, |f| {
            f.post_process.dof_enabled = true
        }),
        ("motion", Some("motion_blur"), false, |f| {
            f.post_process.motion_blur_enabled = true;
            f.prev_view_projection = f.view_projection * Mat4::from_translation(Vec3::X * 0.15);
        }),
        ("outline", Some("outline_mask"), false, |f| {
            f.draws[0].selected = true
        }),
        ("shadow", Some("csm_shadow"), false, |f| {
            f.csm = Some(CsmSettings {
                cascade_count: 1,
                resolution: 32,
                ..Default::default()
            })
        }),
    ];
    variants
        .into_iter()
        .map(|(name, pass, advanced, change)| {
            let mut f = hdr_scene();
            change(&mut f);
            Case {
                name,
                frame: f,
                eligible: false,
                pass,
                advanced,
                check: visible,
            }
        })
        .collect()
}

fn graph_guard(gpu: &Renderer, case: &Case) {
    let names = gpu.plan().ordered_names().collect::<Vec<_>>();
    let expected_effect = case
        .pass
        .filter(|_| !case.advanced || gpu.tier() == RenderTier::WebGpuFull);
    if let Some(pass) = expected_effect {
        assert!(
            names.contains(&pass),
            "{} expected actual {pass}: {names:?}",
            case.name
        );
        assert!(names.len() > 2);
    } else {
        assert_eq!(names, ["scene_hdr", "post_composite"], "{}", case.name);
    }
}

#[test]
#[ignore = "actual software Vulkan adapter required; use explicit Vulkan ICD in the native gate"]
fn r45_plain_linear_post_specialization_preserves_exact_images_graph_and_stats() {
    let target = positive();
    let fallback = negative();
    assert_eq!((target.len(), fallback.len()), (4, 19));
    let (mut rows, mut red, mut chosen, mut generic) = (0, 0, 0, 0);
    for (force_tier1, samples, tier) in MODES {
        for format in FORMATS {
            let mut gpu = pollster::block_on(Renderer::headless_with_format(
                Options {
                    force_fallback_adapter: true,
                    force_tier1,
                    sample_count: samples,
                    ..Default::default()
                },
                format,
            ))
            .expect("actual software Vulkan adapter");
            assert_eq!(gpu.tier(), tier);
            assert_eq!(gpu.effective_samples, samples);
            assert_eq!(gpu.adapter.backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter.device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.format(), format);
            assert_eq!(gpu.hdr_format(), TextureFormat::Rgba16Float);
            println!(
                "R45_POST_ADAPTER {tier:?} samples={samples} format={format:?} hdr={:?} {:?}",
                gpu.hdr_format(),
                gpu.adapter
            );
            let cases = target.iter().chain(
                fallback
                    .iter()
                    .filter(|_| format == TextureFormat::Rgba8UnormSrgb),
            );
            for case in cases {
                case.frame.validate().unwrap();
                gpu.r45_force_general_post = true;
                gpu.invalidate_temporal_history();
                let _warm = gpu.render_to_rgba(&case.frame, WIDTH, HEIGHT).unwrap();
                gpu.invalidate_temporal_history();
                let reference = gpu.render_to_rgba(&case.frame, WIDTH, HEIGHT).unwrap();
                assert_eq!(gpu.r45_plain_post_draws, 0);
                (case.check)(&reference);
                graph_guard(&gpu, case);
                let graph = gpu.plan().clone();
                let alias = gpu.transient_aliasing_stats();
                assert_eq!(
                    reference.stats.mesh_uploads + reference.stats.texture_uploads,
                    0
                );
                gpu.r45_force_general_post = false;
                gpu.invalidate_temporal_history();
                let actual = gpu.render_to_rgba(&case.frame, WIDTH, HEIGHT).unwrap();
                assert_eq!(actual.rgba.len(), (WIDTH * HEIGHT * 4) as usize);
                assert_eq!(actual.rgba, reference.rgba, "{} full RGBA", case.name);
                assert_eq!(actual.stats, reference.stats, "{} stats", case.name);
                assert_eq!(gpu.plan(), &graph, "{} graph", case.name);
                assert_eq!(
                    gpu.transient_aliasing_stats(),
                    alias,
                    "{} aliasing",
                    case.name
                );
                let got = gpu.r45_plain_post_draws;
                let expected = u32::from(case.eligible);
                if got != expected {
                    red += 1;
                }
                chosen += usize::from(got == 1 && case.eligible);
                generic += usize::from(got == 0 && !case.eligible);
                rows += 1;
                gpu.check_errors().unwrap();
                println!(
                    "R45_POST_CASE {tier:?} samples={samples} format={format:?} name={} selected={got} expected={expected} rgba_exact=true stats_exact=true graph_exact=true alias_exact=true passes={}",
                    case.name,
                    graph.order().len()
                );
            }
        }
    }
    assert_eq!(rows, 105);
    println!(
        "R45_POST_SUMMARY modes=12 rows={rows} picked={chosen} fallback={generic} differing={red}"
    );
    assert_eq!(red, 0, "R45 missing dedicated plain-linear final composite");
}

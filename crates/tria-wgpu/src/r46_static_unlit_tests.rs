//! Test-first static unlit vertex/flat-tint specialization witnesses.
//! No product change or public instrumentation is present in the baseline.
use super::*;
use tria_geometry::{MeshData, MorphTarget, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CsmSettings, CustomShaderSource, Draw, Material, PointStyle, ShadingModel, SizeUnit,
    SkinPalette, Stage, ToneMapMode,
};
use tria_scene::{Node, Scene};

const W: u32 = 128;
const H: u32 = 96;
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];

fn scene() -> (Scene, Frame) {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
    f.clear = [0., 0., 0., 1.];
    f.post_process.tone_map = ToneMapMode::Linear;
    (Scene::new(), f)
}
fn m(color: [f32; 4]) -> Material {
    Material {
        unlit: true,
        base_color: color,
        ..Default::default()
    }
}
fn red() -> Material {
    m([1., 0., 0., 1.])
}
fn green() -> Material {
    m([0., 1., 0., 1.])
}
fn blue() -> Material {
    m([0., 0., 1., 1.])
}
fn plane(size: f32) -> Arc<MeshData> {
    Arc::new(MeshData::plane(size, size).unwrap())
}
fn offset(x: f32, y: f32, z: f32) -> Mat4 {
    Mat4::from_translation(Vec3::new(x, y, z))
}
fn make(s: &mut Scene, mesh: &Arc<MeshData>, material: Material, model: Mat4) -> Draw {
    let node = s.add_root(Node::new("R46 witness")).unwrap();
    Draw::new(node, mesh.clone(), Arc::new(material), model).unwrap()
}
fn add(s: &mut Scene, f: &mut Frame, mesh: &Arc<MeshData>, material: Material, model: Mat4) {
    f.draws.push(make(s, mesh, material, model));
}
fn xy(x: f32, y: f32) -> (u32, u32) {
    (
        ((x + 1.) * 0.5 * W as f32) as u32,
        ((1. - y) * 0.5 * H as f32) as u32,
    )
}
fn at(im: &crate::RenderedImage, x: f32, y: f32) -> [u8; 4] {
    let (px, py) = xy(x, y);
    im.rgba.as_chunks::<4>().0[(py * W + px) as usize]
}
fn nearby(
    im: &crate::RenderedImage,
    x: f32,
    y: f32,
    match_color: impl Fn([u8; 4]) -> bool,
) -> bool {
    let (px, py) = xy(x, y);
    (py - 3..=py + 3).any(|yy| {
        (px - 3..=px + 3).any(|xx| match_color(im.rgba.as_chunks::<4>().0[(yy * W + xx) as usize]))
    })
}
fn exact(actual: &[u8], expected: &[u8], label: &str) {
    assert_eq!(actual.len(), expected.len(), "{label} buffer length");
    let mut bad = actual
        .as_chunks::<4>()
        .0
        .iter()
        .zip(expected.as_chunks::<4>().0)
        .enumerate()
        .filter(|(_, (a, b))| a != b);
    if let Some((i, (a, b))) = bad.next() {
        panic!(
            "{label}: {} differing pixels, first ({},{}) actual={a:?} expected={b:?}",
            1 + bad.count(),
            i % W as usize,
            i / W as usize
        );
    }
}

struct Case {
    name: &'static str,
    frame: Frame,
    r44: u32,
    static_draws: u32,
    color_draws: u32,
    check: fn(&crate::RenderedImage),
}
fn cases() -> Vec<Case> {
    let mut out = Vec::new();

    // The material value is flat per instance, NOT a substitute for the
    // authored smoothly interpolated RGB or signed alpha. Strict Less
    // keeps the first equal-depth tint; farther background sees discarded
    // negative-alpha fragments, but never writes through the positive side.
    let (mut s, mut f) = scene();
    let geom = MeshData::plane(0.7, 0.7).unwrap();
    let colors = geom
        .vertices()
        .iter()
        .map(|v| {
            if v.position.x < 0. {
                [0.25, 1., 1., -1.]
            } else {
                [1., 1., 1., 1.]
            }
        })
        .collect();
    let tinted = Arc::new(geom.with_colors(colors).unwrap());
    let back = plane(0.7);
    add(
        &mut s,
        &mut f,
        &tinted,
        m([1., 0.25, 0., 1.]),
        offset(-0.5, 0., 0.25),
    );
    add(&mut s, &mut f, &tinted, green(), offset(-0.5, 0., 0.25));
    add(&mut s, &mut f, &tinted, green(), offset(0.5, 0., 0.25));
    for x in [-0.5, 0.5] {
        add(&mut s, &mut f, &back, blue(), offset(x, 0., 0.75));
    }
    out.push(Case {
        name: "flat_tint_varying_signed_alpha_tie",
        frame: f,
        r44: 2,
        static_draws: 2,
        color_draws: 2,
        check: |im| {
            assert_eq!(at(im, -0.7, 0.), BLUE);
            assert_eq!(at(im, 0.3, 0.), BLUE);
            let p = at(im, -0.3, 0.);
            assert!(p[0] > 150 && p[1] > 0 && p[1] < 200 && p[2] == 0 && p[3] == 255);
            assert_eq!(at(im, 0.7, 0.), GREEN);
        },
    });

    // Actual perspective near clipping, nonidentity model and vertex RGB.
    let mut s = Scene::new();
    let proj = Mat4::perspective_rh_zo(1., W as f32 / H as f32, 0.1, 10.).unwrap();
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, proj, Vec3::ZERO);
    f.clear = [0., 0., 0., 1.];
    f.post_process.tone_map = ToneMapMode::Linear;
    let v = |position| Vertex {
        position,
        normal: Vec3::Z,
        uv: [0., 0.],
    };
    let clipped = MeshData::from_vertices(
        vec![
            v(Vec3::new(-0.2, -0.2, -0.5)),
            v(Vec3::new(0.2, -0.2, -0.5)),
            v(Vec3::new(0., 0.025, -0.05)),
        ],
        vec![0, 1, 2],
    )
    .unwrap()
    .with_colors(vec![[1., 0., 0., 1.], [0., 1., 0., 1.], [0., 0., 1., 1.]])
    .unwrap();
    add(
        &mut s,
        &mut f,
        &Arc::new(clipped),
        m([0.75, 1., 0.25, 1.]),
        offset(0.03125, 0., 0.),
    );
    out.push(Case {
        name: "near_clip_separate_transform",
        frame: f,
        r44: 1,
        static_draws: 1,
        color_draws: 1,
        check: |im| {
            let n = im
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .filter(|p| p[..3] != [0; 3])
                .count();
            assert!(n > 100 && n < (W * H) as usize);
            assert!(
                im.rgba
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .any(|p| p[0] > 0 && p[1] > 0 && p[2] > 0)
            );
        },
    });

    // Same original shared mesh key: one rest instance, one active morph
    // plus skin. The entire group must retain R44's general vertex stage.
    let posed_mesh = || {
        let geom = MeshData::plane(0.32, 0.32).unwrap();
        let n = geom.vertices().len();
        geom.with_skinning(vec![[0; 4]; n], vec![[1., 0., 0., 0.]; n])
            .unwrap()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0.5, 0., 0.]; n],
                ..Default::default()
            }])
            .unwrap()
    };
    let (mut s, mut f) = scene();
    let posed = Arc::new(posed_mesh());
    f.skin_palettes
        .push(SkinPalette::new(vec![offset(0.25, 0., 0.)]));
    add(&mut s, &mut f, &posed, red(), offset(-0.625, 0., 0.25));
    let dynamic = make(&mut s, &posed, blue(), offset(0.125, 0., 0.25))
        .with_skin(0)
        .with_morph_weights(vec![0.5]);
    f.draws.push(dynamic);
    out.push(Case {
        name: "same_key_mixed_active_pose",
        frame: f,
        r44: 1,
        static_draws: 0,
        color_draws: 1,
        check: |im| {
            assert_eq!(at(im, -0.625, 0.), RED);
            assert_eq!(at(im, 0.125, 0.), BLACK);
            assert_eq!(at(im, 0.625, 0.), BLUE);
        },
    });

    // Conservative count-based exclusion even for zero weights / identity
    // palette; shader does not make a new deformation-equivalence claim.
    let (mut s, mut f) = scene();
    f.skin_palettes.push(SkinPalette::new(vec![Mat4::IDENTITY]));
    f.draws.push(
        make(
            &mut s,
            &Arc::new(posed_mesh()),
            red(),
            offset(-0.45, 0., 0.25),
        )
        .with_morph_weights(vec![0.0]),
    );
    f.draws.push(
        make(
            &mut s,
            &Arc::new(posed_mesh()),
            blue(),
            offset(0.45, 0., 0.25),
        )
        .with_skin(0),
    );
    out.push(Case {
        name: "zero_morph_identity_skin_fallback",
        frame: f,
        r44: 2,
        static_draws: 0,
        color_draws: 2,
        check: |im| {
            assert_eq!(at(im, -0.45, 0.), RED);
            assert_eq!(at(im, 0.45, 0.), BLUE);
        },
    });

    // Independently removed streams already pack skin_count=0, even with
    // a live moving palette. Both existing rest paths are static-eligible.
    let (mut s, mut f) = scene();
    f.skin_palettes
        .push(SkinPalette::new(vec![offset(0.4, 0., 0.)]));
    let mut a = posed_mesh();
    a.set_joints(None).unwrap();
    let mut b = posed_mesh();
    b.set_weights(None).unwrap();
    f.draws
        .push(make(&mut s, &Arc::new(a), red(), offset(-0.65, 0., 0.25)).with_skin(0));
    f.draws
        .push(make(&mut s, &Arc::new(b), blue(), offset(0.15, 0., 0.25)).with_skin(0));
    out.push(Case {
        name: "unpaired_stream_rest_eligible",
        frame: f,
        r44: 2,
        static_draws: 2,
        color_draws: 2,
        check: |im| {
            assert_eq!(at(im, -0.65, 0.), RED);
            assert_eq!(at(im, -0.25, 0.), BLACK);
            assert_eq!(at(im, 0.15, 0.), BLUE);
            assert_eq!(at(im, 0.55, 0.), BLACK);
        },
    });

    // Distinct original batches run static → general → R44 dynamic →
    // double-sided static → authored MASK(0) general → last static.
    // The raw paths after the final static need the old group 1 restored;
    // custom/flat/transparent have their original pass-specific groups.
    let (mut s, mut f) = scene();
    add(
        &mut s,
        &mut f,
        &plane(0.24),
        red(),
        offset(-0.78, 0.55, 0.25),
    );
    f.ambient = [0.; 3];
    f.sun.color = [0.; 3];
    add(
        &mut s,
        &mut f,
        &plane(0.24),
        Material {
            base_color: [0., 0., 0., 1.],
            emissive: [0., 0.25, 0.],
            ..Default::default()
        },
        offset(-0.39, 0.55, 0.25),
    );
    let geom = MeshData::plane(0.24, 0.24).unwrap();
    let n = geom.vertices().len();
    let morph = Arc::new(
        geom.with_morph_targets(vec![MorphTarget {
            position_deltas: vec![[0.25, 0., 0.]; n],
            ..Default::default()
        }])
        .unwrap(),
    );
    f.draws.push(
        make(
            &mut s,
            &morph,
            m([1., 0.25, 0., 1.]),
            offset(-0.125, 0.55, 0.25),
        )
        .with_morph_weights(vec![0.5]),
    );
    add(
        &mut s,
        &mut f,
        &plane(0.24),
        green(),
        offset(0.39, 0.55, 0.25) * Mat4::from_scale(Vec3::new(-1., 1., 1.)),
    );
    add(
        &mut s,
        &mut f,
        &plane(0.24),
        Material {
            alpha_cutoff: Some(0.),
            ..blue()
        },
        offset(0.78, 0.55, 0.25),
    );
    let mut last = make(&mut s, &plane(0.24), red(), offset(-0.78, 0.02, 0.25));
    last.shadows.cast = false;
    f.draws.push(last);
    let line = Arc::new(
        MeshData::from_lines(
            vec![v(Vec3::new(-0.1, 0., 0.)), v(Vec3::new(0.1, 0., 0.))],
            vec![0, 1],
        )
        .unwrap(),
    );
    add(
        &mut s,
        &mut f,
        &line,
        m([0., 1., 1., 1.]),
        offset(-0.39, 0.02, 0.25),
    );
    let dot = Arc::new(MeshData::from_points(vec![v(Vec3::ZERO)], vec![0]).unwrap());
    add(&mut s, &mut f, &dot, green(), offset(0., 0.02, 0.25));
    add(
        &mut s,
        &mut f,
        &dot,
        Material {
            point: Some(PointStyle {
                size: [14., 14.],
                units: SizeUnit::Pixels,
                ..Default::default()
            }),
            ..m([1., 0., 1., 1.])
        },
        offset(0.39, 0.02, 0.25),
    );
    let mut stage = Stage::default();
    let shader = CustomShaderSource::new(
        "R46 custom control",
        "@fragment fn fs_main() -> @location(0) vec4<f32> { return vec4<f32>(1.0,1.0,0.0,1.0); }",
    );
    let handle = stage.register_shader(shader.clone());
    f.custom_shaders.insert(handle, Arc::new(shader));
    add(
        &mut s,
        &mut f,
        &plane(0.24),
        Material {
            shading_model: ShadingModel::CustomShader(handle),
            double_sided: true,
            ..Default::default()
        },
        offset(0.78, 0.02, 0.25),
    );
    add(
        &mut s,
        &mut f,
        &plane(0.24),
        Material {
            blend: true,
            ..m([1., 0., 0., 0.25])
        },
        offset(0., -0.55, 0.25),
    );
    out.push(Case {
        name: "pipeline_transitions_then_raw_flat_custom_blend",
        frame: f,
        r44: 4,
        static_draws: 3,
        color_draws: 11,
        check: |im| {
            assert_eq!(at(im, -0.78, 0.55), RED);
            assert_eq!(at(im, -0.39, 0.55), [0, 137, 0, 255]);
            assert_eq!(at(im, 0., 0.55), [255, 137, 0, 255]);
            assert_eq!(at(im, 0.39, 0.55), GREEN);
            assert_eq!(at(im, 0.78, 0.55), BLUE);
            assert_eq!(at(im, -0.78, 0.02), RED);
            assert!(nearby(im, -0.39, 0.02, |p| p[0] == 0
                && p[1] > 0
                && p[2] > 0));
            assert!(nearby(im, 0., 0.02, |p| p[0] == 0 && p[1] > 0 && p[2] == 0));
            assert_eq!(at(im, 0.39, 0.02), [255, 0, 255, 255]);
            assert_eq!(at(im, 0.78, 0.02), [255, 255, 0, 255]);
            assert_eq!(at(im, 0., -0.55), [137, 0, 0, 255]);
        },
    });

    // Shared draw/material records still feed their original shadow and
    // outline pipelines, including an explicit caster-only draw.
    let (mut s, mut f) = scene();
    let geom = plane(0.8);
    f.csm = Some(CsmSettings {
        cascade_count: 1,
        resolution: 32,
        ..Default::default()
    });
    f.post_process.outline_width = 2.;
    f.post_process.outline_color = [0., 1., 0., 1.];
    add(&mut s, &mut f, &geom, red(), offset(0., 0., 0.25));
    f.draws[0].selected = true;
    f.shadow_casters
        .push(make(&mut s, &geom, blue(), offset(1.8, 0., 0.4)));
    out.push(Case {
        name: "selected_and_caster_unchanged",
        frame: f,
        r44: 1,
        static_draws: 1,
        color_draws: 1,
        check: |im| {
            assert_eq!(at(im, 0., 0.), RED);
            assert!(im.rgba.as_chunks::<4>().0.iter().any(|p| p[1] > 0));
            assert!(im.stats.shadow_draws >= 2);
        },
    });

    // Live old Frame retains its old material Arc; actual first render of
    // each frame precedes forced-reference paths. Recolor and clear cache,
    // then replay the old and new snapshots without stale rows.
    let (mut s, mut f) = scene();
    add(&mut s, &mut f, &plane(0.75), red(), offset(0., 0., 0.25));
    let mut edited = f.clone();
    edited.draws[0].material = Arc::new(green());
    let old_check = |im: &crate::RenderedImage| assert_eq!(at(im, 0., 0.), RED);
    let new_check = |im: &crate::RenderedImage| assert_eq!(at(im, 0., 0.), GREEN);
    out.push(Case {
        name: "cache_old",
        frame: f.clone(),
        r44: 1,
        static_draws: 1,
        color_draws: 1,
        check: old_check,
    });
    out.push(Case {
        name: "cache_edited",
        frame: edited.clone(),
        r44: 1,
        static_draws: 1,
        color_draws: 1,
        check: new_check,
    });
    out.push(Case {
        name: "cache_replay_old",
        frame: f,
        r44: 1,
        static_draws: 1,
        color_draws: 1,
        check: old_check,
    });
    out.push(Case {
        name: "cache_clear_replay_edited",
        frame: edited,
        r44: 1,
        static_draws: 1,
        color_draws: 1,
        check: new_check,
    });
    out
}

#[test]
#[ignore = "actual software Vulkan adapter required; use explicit Vulkan ICD in native gate"]
fn r46_static_unlit_vertex_flat_tint_specialization_preserves_exact_images_and_batches() {
    let cases = cases();
    assert_eq!(cases.len(), 11);
    let (mut rows, mut red_rows, mut target_draws, mut actual_draws) = (0, 0, 0, 0);
    for (force_tier1, samples, tier) in MODES {
        let create = || {
            pollster::block_on(Renderer::headless(Options {
                force_fallback_adapter: true,
                force_tier1,
                sample_count: samples,
                ..Default::default()
            }))
            .expect("actual software Vulkan adapter")
        };
        let mut gpu = if force_tier1 {
            create()
        } else {
            constrained_limit_tests::with_storage_stage_limit(4, create)
        };
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.effective_samples, samples);
        assert_eq!(gpu.adapter.backend, wgpu::Backend::Vulkan);
        assert_eq!(gpu.adapter.device_type, wgpu::DeviceType::Cpu);
        assert_eq!(gpu.hdr_format(), TextureFormat::Rgba16Float);
        if force_tier1 {
            assert!(!gpu.supports_first_instance);
        } else {
            assert_eq!(
                gpu.device().limits().max_storage_buffers_per_shader_stage,
                4
            );
        }
        println!(
            "R46_STATIC_ADAPTER {tier:?} samples={samples} storage_stage_limit={} first_instance={} {:?}",
            gpu.device().limits().max_storage_buffers_per_shader_stage,
            gpu.supports_first_instance,
            gpu.adapter
        );
        for case in &cases {
            case.frame.validate().unwrap();
            if case.name == "cache_clear_replay_edited" {
                gpu.clear_cache();
            }
            gpu.r44_force_general_unlit = false;
            gpu.r46_force_r44_vertex = false;
            let first = gpu.render_to_rgba(&case.frame, W, H).unwrap();
            let first_static = gpu.r46_static_unlit_draws;
            assert_eq!(gpu.r44_unlit_draws, case.r44);
            assert_eq!(first.stats.color_draws, case.color_draws);
            (case.check)(&first);
            let graph = gpu.plan().clone();
            let alias = gpu.transient_aliasing_stats();

            // R44 fragment optimization, original general vertex stage.
            gpu.r46_force_r44_vertex = true;
            let r44 = gpu.render_to_rgba(&case.frame, W, H).unwrap();
            assert_eq!(gpu.r46_static_unlit_draws, 0);
            assert_eq!(gpu.r44_unlit_draws, case.r44);
            exact(&first.rgba, &r44.rgba, "first/R44 exact RGBA");
            assert_eq!(gpu.plan(), &graph);

            // The older master selector must disable both optimizations.
            gpu.r46_force_r44_vertex = false;
            gpu.r44_force_general_unlit = true;
            let general = gpu.render_to_rgba(&case.frame, W, H).unwrap();
            assert_eq!(gpu.r46_static_unlit_draws, 0);
            assert_eq!(gpu.r44_unlit_draws, 0);
            exact(&r44.rgba, &general.rgba, "R44/general exact RGBA");
            assert_eq!(r44.stats, general.stats);
            assert_eq!(gpu.plan(), &graph);

            gpu.r44_force_general_unlit = false;
            let actual = gpu.render_to_rgba(&case.frame, W, H).unwrap();
            let got = gpu.r46_static_unlit_draws;
            assert_eq!(got, first_static);
            assert_eq!(gpu.r44_unlit_draws, case.r44);
            exact(&actual.rgba, &general.rgba, "static/general exact RGBA");
            exact(&actual.rgba, &first.rgba, "first/repeat exact RGBA");
            assert_eq!(actual.stats, general.stats);
            assert_eq!(actual.stats.mesh_uploads + actual.stats.texture_uploads, 0);
            assert_eq!(gpu.plan(), &graph);
            assert_eq!(gpu.transient_aliasing_stats(), alias);
            gpu.check_errors().unwrap();
            red_rows += usize::from(got != case.static_draws);
            target_draws += case.static_draws;
            actual_draws += got;
            rows += 1;
            println!(
                "R46_STATIC_CASE {tier:?} samples={samples} name={} static={got} expected={} r44={} color_draws={} rgba_exact=true r44_exact=true general_exact=true stats_exact=true graph_exact=true alias_exact=true",
                case.name, case.static_draws, case.r44, case.color_draws
            );
        }
    }
    assert_eq!((rows, target_draws), (33, 39));
    println!(
        "R46_STATIC_SUMMARY modes=3 rows={rows} target_draws={target_draws} actual_draws={actual_draws} differing={red_rows}"
    );
    assert_eq!(
        red_rows, 0,
        "R46 missing dedicated static unlit vertex/flat-tint fragment specialization"
    );
}

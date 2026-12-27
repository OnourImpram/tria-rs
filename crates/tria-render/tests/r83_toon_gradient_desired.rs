//! Explicit authored Toon gradients: full analytic/baked references and typed atomic denials.
mod r83_toon_gradient_support;
use r83_toon_gradient_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, CompressedFormat, CompressedMip, CpuDrawToonGradient,
    CpuToonGradientError, CsmSettings, CustomShaderSource, DebugLineBatch, EnvironmentLighting,
    Fog, Frame, FrameError, HemisphereLight, IblData, Material, ParticleBatch, ParticleInstance,
    PointLight, RectAreaLight, ShadingModel, SkinPalette, SoftwareFramebuffer, SplatBatch,
    SpotLight, Store, Sun, Texture, TextureFilter, ToneMapMode,
};

fn request(source: &Texture, draw_index: usize) -> CpuDrawToonGradient<'_> {
    CpuDrawToonGradient { draw_index, source }
}
fn render(
    frame: &Frame,
    requests: &[CpuDrawToonGradient<'_>],
    workers: usize,
) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_toon_gradients(frame, requests, workers)
        .unwrap();
    target
}
fn saved(label: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(label, worker, target);
    println!("R83_TOON_DESIRED case={label} workers={worker} attachments=exact");
}
fn reject(
    name: &str,
    frame: &Frame,
    requests: &[CpuDrawToonGradient<'_>],
    wanted: CpuToonGradientError,
    worker: usize,
) {
    if name == "invalid-camera" {
        assert_eq!(frame.validate().unwrap_err(), FrameError::InvalidCamera);
    } else {
        frame.validate().unwrap();
    }
    let mut target = s::sentinel();
    assert_eq!(
        target
            .render_with_toon_gradients(frame, requests, worker)
            .unwrap_err(),
        wanted
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R83_TOON_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}
type MaterialEdit = (&'static str, fn(&mut Material));

#[test]
fn r83_desired_toon_gradients_and_atomic_admission() {
    use CpuToonGradientError as E;
    for worker in [1, 4] {
        let base = s::chart(Case::Ramp);
        let bindings: Vec<_> = base
            .requests
            .iter()
            .map(|&(d, t)| request(&base.sources[t], d))
            .collect();
        let baseline = render(&base.frame, &bindings, worker);
        for case in s::CASES {
            let chart = s::chart(case);
            let requests: Vec<_> = chart
                .requests
                .iter()
                .map(|&(d, t)| request(&chart.sources[t], d))
                .collect();
            let old = s::ordinary(&chart.frame, worker);
            let actual = render(&chart.frame, &requests, worker);
            s::check(&old, case, false);
            s::check(&actual, case, true);
            s::exact_depth(&actual, &old);
            s::exact(&actual, &s::ordinary(&s::baked_reference(case), worker));
            if matches!(
                case,
                Case::Sun
                    | Case::OtherChannels
                    | Case::SourceView
                    | Case::Budget
                    | Case::Width256
                    | Case::NormalizedLight
                    | Case::StepsOne
                    | Case::Rotate
                    | Case::FourLights
            ) {
                s::exact(&actual, &baseline);
            }
            if matches!(case, Case::Hidden | Case::NoLights) {
                s::exact(&actual, &old);
            } else {
                assert_ne!(actual.pixels(), old.pixels(), "{}", s::name(case));
            }
            if case == Case::Reversed {
                let mut reverse = requests.clone();
                reverse.reverse();
                s::exact(&actual, &render(&chart.frame, &reverse, worker));
            }
            if case == Case::Ramp {
                assert_eq!(requests[0].draw_index, 1);
                assert_eq!(
                    chart
                        .frame
                        .pick_pixel([8, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(actual.pixels()[20 * 64 + 8], [99, 71, 50, 255]);
            }
            saved(&format!("desired-{}", s::name(case)), worker, &actual);
        }
        let empty = render(&base.frame, &[], worker);
        s::exact(&empty, &s::ordinary(&base.frame, worker));
        saved("desired-empty", worker, &empty);
        let clamped = render(
            &base.frame,
            &bindings,
            if worker == 1 { 0 } else { usize::MAX },
        );
        s::exact(&clamped, &baseline);
        saved("desired-worker-clamp", worker, &clamped);

        let source = &base.sources[0];
        let index = 1;
        let r = request(source, index);
        reject(
            "invalid-duplicate",
            &base.frame,
            &[r, r],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        let missing = request(source, usize::MAX);
        reject(
            "invalid-index",
            &base.frame,
            &[missing],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        reject(
            "invalid-valid-first",
            &base.frame,
            &[r, missing],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        let mut budget = s::chart(Case::Budget);
        let mut many: Vec<_> = budget
            .requests
            .iter()
            .map(|&(d, t)| request(&budget.sources[t], d))
            .collect();
        many.push(request(&budget.sources[0], budget.frame.draws.len()));
        budget.frame.draws.push(budget.frame.draws[0].clone());
        reject(
            "invalid-budget",
            &budget.frame,
            &many,
            E::TooManyDraws { count: 257 },
            worker,
        );

        let unsupported = E::UnsupportedSurface { draw_index: index };
        let mut bad = base.frame.clone();
        bad.draws[index].selected = true;
        reject("invalid-selected", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        bad.draws[index].shadows.cast = true;
        reject("invalid-caster", &bad, &[r], unsupported.clone(), worker);
        let edits: [MaterialEdit; 12] = [
            ("invalid-double-sided", |m| m.double_sided = true),
            ("invalid-unlit", |m| m.unlit = true),
            ("invalid-blend", |m| m.blend = true),
            ("invalid-mask", |m| m.alpha_cutoff = Some(0.5)),
            ("invalid-transmission", |m| m.transmission = 0.5),
            ("invalid-standard", |m| {
                m.shading_model = ShadingModel::Standard
            }),
            ("invalid-clearcoat", |m| m.clearcoat = 0.5),
            ("invalid-anisotropy", |m| m.anisotropy = 0.5),
            ("invalid-sheen", |m| m.sheen_color = [0.5; 3]),
            ("invalid-iridescence", |m| m.iridescence = 0.5),
            ("invalid-emissive", |m| m.emissive = [0.25; 3]),
            ("invalid-alpha", |m| m.base_color[3] = 0.5),
        ];
        for (label, edit) in edits {
            let mut bad = base.frame.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            reject(label, &bad, &[r], unsupported.clone(), worker);
        }
        let mut bad = base.frame.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R83 excluded custom",
            "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
        ));
        assert!(
            bad.custom_shaders
                .insert(handle, shaders.get(handle).unwrap().clone())
                .is_none()
        );
        Arc::make_mut(&mut bad.draws[index].material).shading_model =
            ShadingModel::CustomShader(handle);
        reject("invalid-custom", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).normal_texture =
            Some(Arc::new(source.clone()));
        reject(
            "invalid-tangent-map",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).texture = Some(Arc::new(source.clone()));
        reject("invalid-base-map", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        let vertices = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_lines(vertices[..2].to_vec(), vec![0, 1]).unwrap());
        reject("invalid-line", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        let vertices = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_points(vertices[..1].to_vec(), vec![0]).unwrap());
        reject("invalid-point", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        let count = bad.draws[index].mesh.vertices().len();
        bad.draws[index].mesh = Arc::new(
            (*bad.draws[index].mesh)
                .clone()
                .with_morph_targets(vec![MorphTarget {
                    position_deltas: vec![[0.125, 0., 0.]; count],
                    ..Default::default()
                }])
                .unwrap(),
        );
        bad.draws[index].morph_weights = vec![0.5];
        reject("invalid-morph", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        let count = bad.draws[index].mesh.vertices().len();
        bad.draws[index].mesh = Arc::new(
            (*bad.draws[index].mesh)
                .clone()
                .with_skinning(vec![[0; 4]; count], vec![[1., 0., 0., 0.]; count])
                .unwrap(),
        );
        bad.draws[index].skin_index = Some(0);
        bad.skin_palettes
            .push(SkinPalette::new(vec![Mat4::IDENTITY]));
        reject("invalid-skin", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        bad.draws[index]
            .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
            .unwrap();
        reject("invalid-reflected", &bad, &[r], unsupported, worker);
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[0].material).unlit = true;
        reject(
            "invalid-hidden",
            &bad,
            &[r, request(source, 0)],
            E::UnsupportedSurface { draw_index: 0 },
            worker,
        );

        let compressed = Texture::from_compressed(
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
        .with_filter(TextureFilter::Nearest);
        let bounded_source = |w, h| {
            Texture::new(w, h, vec![127; (w * h * 4) as usize])
                .unwrap()
                .with_color_space(ColorSpace::Linear)
                .with_filter(TextureFilter::Nearest)
                .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
        };
        for (label, bad) in [
            (
                "invalid-srgb",
                source.clone().with_color_space(ColorSpace::Srgb),
            ),
            (
                "invalid-linear-filter",
                source.clone().with_filter(TextureFilter::Linear),
            ),
            ("invalid-mip", source.clone().with_mipmaps()),
            ("invalid-compressed", compressed),
            (
                "invalid-repeat-u",
                source
                    .clone()
                    .with_address_modes(AddressMode::Repeat, AddressMode::ClampToEdge),
            ),
            (
                "invalid-mirror-v",
                source
                    .clone()
                    .with_address_modes(AddressMode::ClampToEdge, AddressMode::MirrorRepeat),
            ),
            ("invalid-height", bounded_source(4, 2)),
            ("invalid-width", bounded_source(257, 1)),
        ] {
            reject(
                label,
                &base.frame,
                &[request(&bad, index)],
                E::UnsupportedSource { draw_index: index },
                worker,
            );
        }

        let mut bad = Frame::new(base.frame.view_projection, base.frame.eye);
        bad.draws = base.frame.draws.clone();
        bad.layer_mask = base.frame.layer_mask;
        bad.post_process = base.frame.post_process;
        bad.lights = base.frame.lights.clone();
        bad.ambient = base.frame.ambient;
        bad.sun = base.frame.sun;
        reject(
            "invalid-camera-combined",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.apply_subpixel_jitter([0.125, 0.]).unwrap();
        reject("invalid-jitter", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.post_process.tone_map = ToneMapMode::Reinhard;
        reject("invalid-tone-map", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.post_process.exposure = 2.;
        reject("invalid-exposure", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.post_process.bloom_enabled = true;
        reject("invalid-bloom", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.post_process.outline_width = 2.;
        bad.draws[0].selected = true;
        bad.draws[0].layer_mask = base.frame.layer_mask;
        assert!(bad.has_outline());
        reject("invalid-outline", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        let mut lines = DebugLineBatch {
            depth_test: true,
            ..Default::default()
        };
        lines.push_line(Vec3::new(-0.5, 0., -2.), Vec3::new(0.5, 0., -2.), [1.; 4]);
        bad.debug_lines.push(lines);
        reject("invalid-overlay", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.particle_batches.push(ParticleBatch {
            instances: vec![ParticleInstance {
                position_size: [0., 0., -2., 0.25],
                color: [1., 0., 1., 0.5],
            }]
            .into(),
            additive: false,
            texture: None,
        });
        reject("invalid-particles", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.splat_batches.push(SplatBatch::default());
        reject("invalid-splats", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.ambient = [0.125; 3];
        reject("invalid-ambient", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.lights.hemisphere = Some(HemisphereLight {
            sky_color: [1.; 3],
            ground_color: [0.5; 3],
            intensity: 1.,
        });
        reject(
            "invalid-hemisphere",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.lights.environment = Some(EnvironmentLighting::studio(1.));
        reject("invalid-sh9", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.environment = Some(IblData::procedural_studio(1.));
        reject("invalid-ibl", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.lights.fog = Fog::Exp {
            color: [0.5; 3],
            density: 0.25,
        };
        reject("invalid-fog", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.lights.points.push(PointLight {
            position: Vec3::ZERO,
            color: [1.; 3],
            intensity: 1.,
            range: 8.,
        });
        reject(
            "invalid-point-light",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.lights.spots.push(SpotLight {
            position: Vec3::ZERO,
            direction: -Vec3::Z,
            color: [1.; 3],
            intensity: 1.,
            range: 8.,
            inner_angle: 0.2,
            outer_angle: 0.4,
        });
        reject(
            "invalid-spot-light",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.lights.rects.push(RectAreaLight::default());
        reject(
            "invalid-area-light",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.csm = Some(CsmSettings::default());
        reject("invalid-csm", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.frame.clone();
        bad.shadow_casters.push(bad.draws[0].clone());
        reject(
            "invalid-shadow-casters",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.lights.directionals = vec![bad.lights.directionals[0]; 5];
        reject(
            "invalid-light-budget",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.lights.directionals[0].intensity = 65.;
        reject(
            "invalid-light-radiance",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.lights.directionals[0].intensity = f32::MAX;
        bad.lights.directionals[0].color = [2.; 3];
        reject(
            "invalid-light-overflow",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.sun = Sun {
            direction: Vec3::X,
            color: [65.; 3],
        };
        bad.lights.sun = Some(bad.sun);
        reject(
            "invalid-sun-radiance",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.frame.clone();
        bad.eye.x = f32::NAN;
        reject(
            "invalid-camera",
            &bad,
            &[r],
            E::Frame(FrameError::InvalidCamera),
            worker,
        );
    }
    println!("R83_TOON_DESIRED_TERMINAL cases=25 images=172 raw_buffers=344 denials=118");
}

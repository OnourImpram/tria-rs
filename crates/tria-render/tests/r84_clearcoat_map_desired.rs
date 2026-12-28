//! Desired authored amount/red and roughness/green: raw analytic and atomic checks.
mod r84_clearcoat_map_support;
use r84_clearcoat_map_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuClearcoatMap, CpuClearcoatMapError,
    CpuClearcoatMapSlot, CpuClearcoatMapUv, CpuDrawClearcoatMaps, CsmSettings, CustomShaderSource,
    DebugLineBatch, EnvironmentLighting, Fog, Frame, FrameError, HemisphereLight, IblData,
    Material, ParticleBatch, ParticleInstance, PointLight, RectAreaLight, ShadingModel,
    SkinPalette, SoftwareFramebuffer, SplatBatch, SpotLight, Store, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};

fn map(sources: &[Texture; 2], m: s::Map) -> CpuClearcoatMap<'_> {
    CpuClearcoatMap {
        source: &sources[m.source],
        uv: if m.complementary {
            CpuClearcoatMapUv::Complementary
        } else {
            CpuClearcoatMapUv::Primary
        },
        transform: m.transform,
    }
}
fn binding(sources: &[Texture; 2], r: s::Request) -> CpuDrawClearcoatMaps<'_> {
    CpuDrawClearcoatMaps {
        draw_index: r.index,
        amount: r.amount.map(|m| map(sources, m)),
        roughness: r.roughness.map(|m| map(sources, m)),
    }
}
fn primary(source: &Texture) -> CpuClearcoatMap<'_> {
    CpuClearcoatMap {
        source,
        uv: CpuClearcoatMapUv::Primary,
        transform: TextureTransform::default(),
    }
}
fn render(
    frame: &Frame,
    requests: &[CpuDrawClearcoatMaps<'_>],
    workers: usize,
) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_clearcoat_maps(frame, requests, workers)
        .unwrap();
    target
}
fn saved(label: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(label, worker, target);
    println!("R84_COAT_DESIRED case={label} workers={worker} attachments=exact");
}
fn reject(
    name: &str,
    frame: &Frame,
    requests: &[CpuDrawClearcoatMaps<'_>],
    wanted: CpuClearcoatMapError,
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
            .render_with_clearcoat_maps(frame, requests, worker)
            .unwrap_err(),
        wanted
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R84_COAT_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}

type MaterialEdit = (&'static str, fn(&mut Material));
type FrameEdit = (&'static str, fn(&mut Frame));

#[test]
fn r84_desired_clearcoat_maps_and_atomic_admission() {
    use CpuClearcoatMapError as E;
    use CpuClearcoatMapSlot as Slot;
    for worker in [1, 4] {
        let both = s::chart(Case::Both);
        let initial: Vec<_> = both
            .requests
            .iter()
            .map(|&r| binding(&both.sources, r))
            .collect();
        let initial_result = render(&both.frame, &initial, worker);
        for case in s::CASES {
            let chart = s::chart(case);
            let requests: Vec<_> = chart
                .requests
                .iter()
                .map(|&r| binding(&chart.sources, r))
                .collect();
            let old = s::ordinary(&chart.frame, worker);
            let actual = render(&chart.frame, &requests, worker);
            s::check(&old, case, false);
            s::check(&actual, case, true);
            s::exact_depth(&actual, &old);
            if s::has_baked_reference(case) {
                s::exact(&actual, &s::ordinary(&s::baked_reference(case), worker));
            }
            if s::unchanged_case(case) {
                s::exact(&actual, &old);
            } else {
                assert_ne!(actual.pixels(), old.pixels(), "{}", s::name(case));
            }
            if matches!(case, Case::SourceView | Case::AlphaZero | Case::Budget) {
                s::exact(&actual, &initial_result);
            }
            if matches!(case, Case::SameSource | Case::RetainedComplement) {
                let split = s::chart(Case::SplitCharts);
                let split_req: Vec<_> = split
                    .requests
                    .iter()
                    .map(|&r| binding(&split.sources, r))
                    .collect();
                s::exact(&actual, &render(&split.frame, &split_req, worker));
            }
            if case == Case::PerspectiveComplement {
                let p = s::chart(Case::Perspective);
                let p_req: Vec<_> = p.requests.iter().map(|&r| binding(&p.sources, r)).collect();
                s::exact(&actual, &render(&p.frame, &p_req, worker));
            }
            if case == Case::Reversed {
                assert_eq!(
                    requests.iter().map(|r| r.draw_index).collect::<Vec<_>>(),
                    [2, 1]
                );
                s::exact(
                    &actual,
                    &render(&chart.frame, &[requests[1], requests[0]], worker),
                );
            }
            if case == Case::Both {
                assert_eq!(
                    chart
                        .frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(actual.pixels()[20 * 64 + 20], [0, 0, 0, 255]);
            }
            saved(&format!("desired-{}", s::name(case)), worker, &actual);
        }
        let empty = render(&both.frame, &[], worker);
        s::exact(&empty, &s::ordinary(&both.frame, worker));
        saved("desired-empty", worker, &empty);
        let clamped = render(
            &both.frame,
            &initial,
            if worker == 1 { 0 } else { usize::MAX },
        );
        s::exact(&clamped, &initial_result);
        saved("desired-worker-clamp", worker, &clamped);

        let base = &both.frame;
        let r = initial[0];
        let index = 1;
        let missing = CpuDrawClearcoatMaps {
            draw_index: usize::MAX,
            ..r
        };
        reject(
            "invalid-duplicate",
            base,
            &[r, r],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        reject(
            "invalid-index",
            base,
            &[missing],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        reject(
            "invalid-valid-first",
            base,
            &[r, missing],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        reject(
            "invalid-empty-maps",
            base,
            &[CpuDrawClearcoatMaps {
                amount: None,
                roughness: None,
                ..r
            }],
            E::MissingMaps { draw_index: index },
            worker,
        );
        let mut budget = s::chart(Case::Budget);
        let mut many: Vec<_> = budget
            .requests
            .iter()
            .map(|&r| binding(&budget.sources, r))
            .collect();
        many.push(CpuDrawClearcoatMaps {
            draw_index: budget.frame.draws.len(),
            ..r
        });
        budget.frame.draws.push(budget.frame.draws[0].clone());
        reject(
            "invalid-budget",
            &budget.frame,
            &many,
            E::TooManyDraws { count: 257 },
            worker,
        );

        let unsupported = E::UnsupportedSurface { draw_index: index };
        let edits: [MaterialEdit; 10] = [
            ("invalid-double-sided", |m| m.double_sided = true),
            ("invalid-unlit", |m| m.unlit = true),
            ("invalid-blend", |m| m.blend = true),
            ("invalid-mask", |m| m.alpha_cutoff = Some(0.5)),
            ("invalid-transmission", |m| m.transmission = 0.5),
            ("invalid-normal-mode", |m| {
                m.shading_model = ShadingModel::Normal
            }),
            ("invalid-toon-mode", |m| {
                m.shading_model = ShadingModel::Toon { steps: 3 }
            }),
            ("invalid-anisotropy", |m| m.anisotropy = 0.5),
            ("invalid-sheen", |m| m.sheen_color = [0.5; 3]),
            ("invalid-iridescence", |m| m.iridescence = 0.5),
        ];
        for (label, edit) in edits {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            reject(label, &bad, &[r], unsupported.clone(), worker);
        }
        let mut bad = base.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R84 excluded custom",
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
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).texture =
            Some(Arc::new(both.sources[0].clone()));
        reject("invalid-base-map", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).normal_texture =
            Some(Arc::new(both.sources[0].clone()));
        reject(
            "invalid-normal-map",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        bad.draws[index].selected = true;
        reject("invalid-selected", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.clone();
        bad.draws[index].shadows.cast = true;
        reject("invalid-caster", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.clone();
        let vertices = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_lines(vertices[..2].to_vec(), vec![0, 1]).unwrap());
        reject("invalid-line", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.clone();
        let vertices = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_points(vertices[..1].to_vec(), vec![0]).unwrap());
        reject("invalid-point", &bad, &[r], unsupported.clone(), worker);

        let mut bad = base.clone();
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
        let mut bad = base.clone();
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
        let mut bad = base.clone();
        bad.draws[index]
            .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
            .unwrap();
        reject("invalid-reflected", &bad, &[r], unsupported, worker);
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[0].material).unlit = true;
        reject(
            "invalid-hidden",
            &bad,
            &[r, CpuDrawClearcoatMaps { draw_index: 0, ..r }],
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
        for (label, bad) in [
            (
                "invalid-amount-srgb",
                both.sources[0].clone().with_color_space(ColorSpace::Srgb),
            ),
            (
                "invalid-amount-linear",
                both.sources[0].clone().with_filter(TextureFilter::Linear),
            ),
            ("invalid-amount-mip", both.sources[0].clone().with_mipmaps()),
            ("invalid-amount-compressed", compressed),
        ] {
            reject(
                label,
                base,
                &[CpuDrawClearcoatMaps {
                    amount: Some(primary(&bad)),
                    ..r
                }],
                E::UnsupportedSource {
                    draw_index: index,
                    slot: Slot::Amount,
                },
                worker,
            );
        }
        let bad = both.sources[1].clone().with_color_space(ColorSpace::Srgb);
        reject(
            "invalid-roughness-srgb",
            base,
            &[CpuDrawClearcoatMaps {
                roughness: Some(primary(&bad)),
                ..r
            }],
            E::UnsupportedSource {
                draw_index: index,
                slot: Slot::Roughness,
            },
            worker,
        );
        let zero = s::chart(Case::ZeroAmount);
        reject(
            "invalid-zero-amount-source",
            &zero.frame,
            &[CpuDrawClearcoatMaps {
                amount: Some(primary(&bad)),
                ..r
            }],
            E::UnsupportedSource {
                draw_index: index,
                slot: Slot::Amount,
            },
            worker,
        );
        reject(
            "invalid-hidden-source",
            base,
            &[
                r,
                CpuDrawClearcoatMaps {
                    draw_index: 0,
                    roughness: Some(primary(&bad)),
                    ..r
                },
            ],
            E::UnsupportedSource {
                draw_index: 0,
                slot: Slot::Roughness,
            },
            worker,
        );
        let missing_uv = CpuClearcoatMap {
            uv: CpuClearcoatMapUv::Complementary,
            ..primary(&both.sources[0])
        };
        reject(
            "invalid-amount-complement",
            base,
            &[CpuDrawClearcoatMaps {
                amount: Some(missing_uv),
                ..r
            }],
            E::MissingSecondaryUv {
                draw_index: index,
                slot: Slot::Amount,
            },
            worker,
        );
        reject(
            "invalid-roughness-complement",
            base,
            &[CpuDrawClearcoatMaps {
                roughness: Some(missing_uv),
                ..r
            }],
            E::MissingSecondaryUv {
                draw_index: index,
                slot: Slot::Roughness,
            },
            worker,
        );
        let nan = CpuClearcoatMap {
            transform: TextureTransform {
                rotation: f32::NAN,
                ..Default::default()
            },
            ..primary(&both.sources[0])
        };
        reject(
            "invalid-amount-nan-transform",
            base,
            &[CpuDrawClearcoatMaps {
                amount: Some(nan),
                ..r
            }],
            E::InvalidTransform {
                draw_index: index,
                slot: Slot::Amount,
            },
            worker,
        );
        let huge = CpuClearcoatMap {
            transform: TextureTransform {
                scale: [f32::MAX, 1.],
                ..Default::default()
            },
            ..primary(&both.sources[1])
        };
        reject(
            "invalid-roughness-huge-transform",
            base,
            &[CpuDrawClearcoatMaps {
                roughness: Some(huge),
                ..r
            }],
            E::InvalidTransform {
                draw_index: index,
                slot: Slot::Roughness,
            },
            worker,
        );

        let mut bad = Frame::new(base.view_projection, base.eye);
        bad.draws = base.draws.clone();
        bad.layer_mask = base.layer_mask;
        bad.post_process = base.post_process;
        bad.lights = base.lights.clone();
        bad.ambient = base.ambient;
        bad.sun = base.sun;
        reject(
            "invalid-camera-combined",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.apply_subpixel_jitter([0.125, 0.]).unwrap();
        reject("invalid-jitter", &bad, &[r], E::UnsupportedFrame, worker);
        let frame_edits: [FrameEdit; 7] = [
            ("invalid-tone-map", |f| {
                f.post_process.tone_map = ToneMapMode::Reinhard
            }),
            ("invalid-exposure", |f| f.post_process.exposure = 2.),
            ("invalid-bloom", |f| f.post_process.bloom_enabled = true),
            ("invalid-ambient", |f| f.ambient = [0.125; 3]),
            ("invalid-hemisphere", |f| {
                f.lights.hemisphere = Some(HemisphereLight {
                    sky_color: [1.; 3],
                    ground_color: [0.5; 3],
                    intensity: 1.,
                })
            }),
            ("invalid-sh9", |f| {
                f.lights.environment = Some(EnvironmentLighting::studio(1.))
            }),
            ("invalid-ibl", |f| {
                f.environment = Some(IblData::procedural_studio(1.))
            }),
        ];
        for (label, edit) in frame_edits {
            let mut bad = base.clone();
            edit(&mut bad);
            reject(label, &bad, &[r], E::UnsupportedFrame, worker);
        }
        let mut bad = base.clone();
        bad.post_process.outline_width = 2.;
        bad.draws[0].selected = true;
        bad.draws[0].layer_mask = base.layer_mask;
        assert!(bad.has_outline());
        reject("invalid-outline", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        let mut lines = DebugLineBatch {
            depth_test: true,
            ..Default::default()
        };
        lines.push_line(Vec3::new(-0.5, 0., -2.), Vec3::new(0.5, 0., -2.), [1.; 4]);
        bad.debug_lines.push(lines);
        reject("invalid-overlay", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.clone();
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
        let mut bad = base.clone();
        bad.splat_batches.push(SplatBatch::default());
        reject("invalid-splats", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.lights.fog = Fog::Exp {
            color: [0.5; 3],
            density: 0.25,
        };
        reject("invalid-fog", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.clone();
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
        let mut bad = base.clone();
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
        let mut bad = base.clone();
        bad.lights.rects.push(RectAreaLight::default());
        reject(
            "invalid-area-light",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.csm = Some(CsmSettings::default());
        reject("invalid-csm", &bad, &[r], E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.shadow_casters.push(bad.draws[0].clone());
        reject(
            "invalid-shadow-casters",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.lights.directionals = vec![bad.lights.directionals[0]; 5];
        reject(
            "invalid-light-budget",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.lights.directionals[0].intensity = 65.;
        reject(
            "invalid-light-radiance",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.lights.directionals[0].intensity = f32::MAX;
        bad.lights.directionals[0].color = [2.; 3];
        reject(
            "invalid-light-overflow",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.eye.x = f32::NAN;
        reject(
            "invalid-camera",
            &bad,
            &[r],
            E::Frame(FrameError::InvalidCamera),
            worker,
        );
    }
    println!("R84_COAT_DESIRED_TERMINAL cases=25 images=174 raw_buffers=348 denials=120");
}

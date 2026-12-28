//! Desired authored intensity/alpha and color/RGB: raw analytic and atomic checks.
mod r85_specular_map_support;
use r85_specular_map_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuDrawSpecularMaps, CpuSpecularMap,
    CpuSpecularMapError, CpuSpecularMapSlot, CpuSpecularMapUv, CsmSettings, CustomShaderSource,
    DebugLineBatch, EnvironmentLighting, Fog, Frame, FrameError, HemisphereLight, IblData,
    Material, ParticleBatch, ParticleInstance, PointLight, RectAreaLight, ShadingModel,
    SkinPalette, SoftwareFramebuffer, SplatBatch, SpotLight, Store, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};

fn map(sources: &[Texture; 2], m: s::Map) -> CpuSpecularMap<'_> {
    CpuSpecularMap {
        source: &sources[m.source],
        uv: if m.complementary {
            CpuSpecularMapUv::Complementary
        } else {
            CpuSpecularMapUv::Primary
        },
        transform: m.transform,
    }
}
fn binding(sources: &[Texture; 2], r: s::Request) -> CpuDrawSpecularMaps<'_> {
    CpuDrawSpecularMaps {
        draw_index: r.index,
        intensity: r.intensity.map(|m| map(sources, m)),
        color: r.color.map(|m| map(sources, m)),
    }
}
fn primary(source: &Texture) -> CpuSpecularMap<'_> {
    CpuSpecularMap {
        source,
        uv: CpuSpecularMapUv::Primary,
        transform: TextureTransform::default(),
    }
}
fn render(
    frame: &Frame,
    requests: &[CpuDrawSpecularMaps<'_>],
    workers: usize,
) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_specular_maps(frame, requests, workers)
        .unwrap();
    target
}
fn saved(label: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(label, worker, target);
    println!("R85_SPECULAR_DESIRED case={label} workers={worker} attachments=exact");
}
fn reject(
    name: &str,
    frame: &Frame,
    requests: &[CpuDrawSpecularMaps<'_>],
    wanted: CpuSpecularMapError,
    worker: usize,
) {
    if let CpuSpecularMapError::Frame(error) = &wanted {
        assert_eq!(&frame.validate().unwrap_err(), error);
    } else {
        frame.validate().unwrap();
    }
    let mut target = s::sentinel();
    assert_eq!(
        target
            .render_with_specular_maps(frame, requests, worker)
            .unwrap_err(),
        wanted
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R85_SPECULAR_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}

type MaterialEdit = (&'static str, fn(&mut Material));
type FrameEdit = (&'static str, fn(&mut Frame));

#[test]
fn r85_desired_specular_maps_and_atomic_admission() {
    use CpuSpecularMapError as E;
    use CpuSpecularMapSlot as Slot;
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
            let sources_before = chart.sources.clone();
            let actual = render(&chart.frame, &requests, worker);
            for (before, after) in sources_before.iter().zip(chart.sources.iter()) {
                assert_eq!(before.rgba(), after.rgba());
                assert_eq!(
                    [before.width(), before.height()],
                    [after.width(), after.height()]
                );
                assert_eq!(before.color_space(), after.color_space());
                assert_eq!(before.filter(), after.filter());
                assert_eq!(before.address_modes(), after.address_modes());
                assert_eq!(before.uses_secondary_uv(), after.uses_secondary_uv());
                assert_eq!(before.mip_levels(), after.mip_levels());
                assert_eq!(before.rgba().as_ptr(), after.rgba().as_ptr());
            }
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
            if matches!(case, Case::SourceView | Case::DecoyChannels | Case::Budget) {
                s::exact(&actual, &initial_result);
            }
            if case == Case::RetainedComplement {
                let split = s::chart(Case::SplitCharts);
                let req: Vec<_> = split
                    .requests
                    .iter()
                    .map(|&r| binding(&split.sources, r))
                    .collect();
                s::exact(&actual, &render(&split.frame, &req, worker));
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
                        .pick_pixel([12, 24], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(actual.pixels()[24 * 64 + 12], [39, 0, 4, 255]);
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

        // Alternating existing R84 and proposed R85 calls on one target must
        // never retain a previous borrowed map or silently compose sidecars.
        let mut coat = both.frame.clone();
        for draw in &mut coat.draws {
            let mat = Arc::make_mut(&mut draw.material);
            mat.specular = 0.;
            mat.clearcoat = 0.25;
            mat.clearcoat_roughness = 0.5;
        }
        let coat_map = tria_render::CpuDrawClearcoatMaps {
            draw_index: 1,
            amount: Some(tria_render::CpuClearcoatMap {
                source: &both.sources[0],
                uv: tria_render::CpuClearcoatMapUv::Primary,
                transform: TextureTransform::default(),
            }),
            roughness: None,
        };
        let mut target = s::sentinel();
        target
            .render_with_clearcoat_maps(&coat, &[coat_map], worker)
            .unwrap();
        let mut coat_oracle = s::sentinel();
        coat_oracle
            .render_with_clearcoat_maps(&coat, &[coat_map], worker)
            .unwrap();
        s::exact(&target, &coat_oracle);
        target
            .render_with_specular_maps(&both.frame, &initial, worker)
            .unwrap();
        s::exact(&target, &initial_result);
        target
            .render_with_clearcoat_maps(&coat, &[coat_map], worker)
            .unwrap();
        s::exact(&target, &coat_oracle);
        target.render_with_workers(&both.frame, worker).unwrap();
        s::exact(&target, &empty);

        let base = &both.frame;
        let r = initial[0];
        let index = 1;
        let missing = CpuDrawSpecularMaps {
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
            &[CpuDrawSpecularMaps {
                intensity: None,
                color: None,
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
        many.push(CpuDrawSpecularMaps {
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
        let edits: [MaterialEdit; 14] = [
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
            ("invalid-clearcoat", |m| m.clearcoat = 0.25),
            ("invalid-emissive", |m| m.emissive = [0.25; 3]),
            ("invalid-legacy-ior", |m| m.ior = 0.),
            ("invalid-alpha", |m| m.base_color[3] = 0.75),
        ];
        for (label, edit) in edits {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            reject(label, &bad, &[r], unsupported.clone(), worker);
        }
        let mut bad = base.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R85 excluded custom",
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
        // Valid ordinary material maps are outside this additive two-slot profile.
        for label in [
            "invalid-mr-map",
            "invalid-ao-map",
            "invalid-emissive-map",
            "invalid-matcap-map",
        ] {
            let mut bad = base.clone();
            let tex = Some(Arc::new(both.sources[0].clone()));
            let mat = Arc::make_mut(&mut bad.draws[index].material);
            match label {
                "invalid-mr-map" => mat.metallic_roughness_texture = tex,
                "invalid-ao-map" => mat.occlusion_texture = tex,
                "invalid-emissive-map" => mat.emissive_texture = tex,
                "invalid-matcap-map" => mat.matcap_texture = tex,
                _ => unreachable!(),
            }
            reject(label, &bad, &[r], unsupported.clone(), worker);
        }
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
            &[r, CpuDrawSpecularMaps { draw_index: 0, ..r }],
            E::UnsupportedSurface { draw_index: 0 },
            worker,
        );

        let compressed = |format| {
            Texture::from_compressed(
                4,
                4,
                format,
                vec![CompressedMip {
                    width: 4,
                    height: 4,
                    data: vec![0; 16],
                }],
            )
            .unwrap()
            .with_filter(TextureFilter::Nearest)
        };
        let i = &both.sources[0];
        let c = &both.sources[1];
        for (label, bad) in [
            (
                "invalid-intensity-srgb",
                i.clone().with_color_space(ColorSpace::Srgb),
            ),
            (
                "invalid-intensity-linear",
                i.clone().with_filter(TextureFilter::Linear),
            ),
            ("invalid-intensity-mip", i.clone().with_mipmaps()),
            (
                "invalid-intensity-active-mip",
                i.clone().with_cpu_nearest_mip_sampling(true),
            ),
            (
                "invalid-intensity-compressed",
                compressed(CompressedFormat::Bc7RgbaUnorm),
            ),
        ] {
            reject(
                label,
                base,
                &[CpuDrawSpecularMaps {
                    intensity: Some(primary(&bad)),
                    ..r
                }],
                E::UnsupportedSource {
                    draw_index: index,
                    slot: Slot::Intensity,
                },
                worker,
            );
        }
        for (label, bad) in [
            (
                "invalid-color-linear-filter",
                c.clone().with_filter(TextureFilter::Linear),
            ),
            ("invalid-color-mip", c.clone().with_mipmaps()),
            (
                "invalid-color-active-mip",
                c.clone().with_cpu_nearest_mip_sampling(true),
            ),
            (
                "invalid-color-compressed",
                compressed(CompressedFormat::Bc7RgbaUnormSrgb),
            ),
        ] {
            reject(
                label,
                base,
                &[CpuDrawSpecularMaps {
                    color: Some(primary(&bad)),
                    ..r
                }],
                E::UnsupportedSource {
                    draw_index: index,
                    slot: Slot::Color,
                },
                worker,
            );
        }
        let bad = c.clone().with_filter(TextureFilter::Linear);
        let invalid = Some(primary(&bad));
        for (case, label) in [
            (Case::ZeroStrength, "invalid-zero-strength-source"),
            (Case::FullMetal, "invalid-metal-source"),
        ] {
            let chart = s::chart(case);
            reject(
                label,
                &chart.frame,
                &[CpuDrawSpecularMaps {
                    color: invalid,
                    ..r
                }],
                E::UnsupportedSource {
                    draw_index: index,
                    slot: Slot::Color,
                },
                worker,
            );
        }
        reject(
            "invalid-hidden-source",
            base,
            &[
                r,
                CpuDrawSpecularMaps {
                    draw_index: 0,
                    color: invalid,
                    ..r
                },
            ],
            E::UnsupportedSource {
                draw_index: 0,
                slot: Slot::Color,
            },
            worker,
        );
        reject(
            "invalid-slot-after-valid",
            base,
            &[
                r,
                CpuDrawSpecularMaps {
                    draw_index: 2,
                    color: invalid,
                    ..r
                },
            ],
            E::UnsupportedSource {
                draw_index: 2,
                slot: Slot::Color,
            },
            worker,
        );
        for (label, slot, source) in [
            ("invalid-intensity-complement", Slot::Intensity, i),
            ("invalid-color-complement", Slot::Color, c),
        ] {
            let missing = Some(CpuSpecularMap {
                uv: CpuSpecularMapUv::Complementary,
                ..primary(source)
            });
            let binding = if slot == Slot::Intensity {
                CpuDrawSpecularMaps {
                    intensity: missing,
                    ..r
                }
            } else {
                CpuDrawSpecularMaps {
                    color: missing,
                    ..r
                }
            };
            reject(
                label,
                base,
                &[binding],
                E::MissingSecondaryUv {
                    draw_index: index,
                    slot,
                },
                worker,
            );
        }
        for (label, slot, source, transform) in [
            (
                "invalid-intensity-nan-transform",
                Slot::Intensity,
                i,
                TextureTransform {
                    rotation: f32::NAN,
                    ..Default::default()
                },
            ),
            (
                "invalid-color-huge-transform",
                Slot::Color,
                c,
                TextureTransform {
                    scale: [f32::MAX, 1.],
                    ..Default::default()
                },
            ),
            (
                "invalid-intensity-infinite-offset",
                Slot::Intensity,
                i,
                TextureTransform {
                    offset: [f32::INFINITY, 0.],
                    ..Default::default()
                },
            ),
            (
                "invalid-color-huge-offset",
                Slot::Color,
                c,
                TextureTransform {
                    offset: [f32::MAX, 0.],
                    ..Default::default()
                },
            ),
        ] {
            let map = Some(CpuSpecularMap {
                transform,
                ..primary(source)
            });
            let binding = if slot == Slot::Intensity {
                CpuDrawSpecularMaps {
                    intensity: map,
                    ..r
                }
            } else {
                CpuDrawSpecularMaps { color: map, ..r }
            };
            reject(
                label,
                base,
                &[binding],
                E::InvalidTransform {
                    draw_index: index,
                    slot,
                },
                worker,
            );
        }
        let mut big = s::chart(Case::SplitCharts);
        let draw = &mut big.frame.draws[index];
        Arc::make_mut(&mut draw.mesh)
            .set_uv1(Some(vec![[f32::MAX, 0.25]; 4]))
            .unwrap();
        let maps = [CpuDrawSpecularMaps {
            color: Some(CpuSpecularMap {
                uv: CpuSpecularMapUv::Complementary,
                ..primary(c)
            }),
            ..r
        }];
        reject(
            "invalid-selected-color-uv-domain",
            &big.frame,
            &maps,
            E::InvalidTransform {
                draw_index: index,
                slot: Slot::Color,
            },
            worker,
        );
        // The same unused out-of-scope chart is not implicitly selected by
        // either source. This positive reference is ordinary Both.
        s::exact(
            &render(&big.frame, &[r, initial[1]], worker),
            &initial_result,
        );
        let material_denials: [MaterialEdit; 7] = [
            ("invalid-strength-nan", |m| m.specular = f32::NAN),
            ("invalid-strength-negative", |m| m.specular = -0.125),
            ("invalid-strength-above-unit", |m| m.specular = 1.125),
            ("invalid-tint-infinite", |m| {
                m.specular_color[1] = f32::INFINITY
            }),
            ("invalid-ior-nan", |m| m.ior = f32::NAN),
            ("invalid-ior-low", |m| m.ior = 0.5),
            ("invalid-tint-negative", |m| m.specular_color[0] = -0.125),
        ];
        for (label, edit) in material_denials {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            let error = bad.validate().unwrap_err();
            assert_eq!(error.code(), "invalid_material");
            reject(label, &bad, &[r], E::Frame(error), worker);
        }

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
    println!("R85_SPECULAR_DESIRED_TERMINAL cases=32 images=236 raw_buffers=472 denials=168");
}

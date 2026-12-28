//! Desired explicit cloth color/RGB and roughness/alpha, complete visual and atomic checks.
mod r86_sheen_map_support;
use r86_sheen_map_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuDrawSheenMaps, CpuSheenMap, CpuSheenMapError,
    CpuSheenMapSlot, CpuSheenMapUv, CsmSettings, CustomShaderSource, DebugLineBatch,
    EnvironmentLighting, Fog, Frame, FrameError, HemisphereLight, IblData, Material, ParticleBatch,
    ParticleInstance, PointLight, RectAreaLight, ShadingModel, SkinPalette, SoftwareFramebuffer,
    SplatBatch, SpotLight, Store, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
fn map(sources: &[Texture; 2], m: s::Map) -> CpuSheenMap<'_> {
    CpuSheenMap {
        source: &sources[m.source],
        uv: if m.complementary {
            CpuSheenMapUv::Complementary
        } else {
            CpuSheenMapUv::Primary
        },
        transform: m.transform,
    }
}
fn binding(sources: &[Texture; 2], r: s::Request) -> CpuDrawSheenMaps<'_> {
    CpuDrawSheenMaps {
        draw_index: r.index,
        roughness: r.roughness.map(|m| map(sources, m)),
        color: r.color.map(|m| map(sources, m)),
    }
}
fn primary(source: &Texture) -> CpuSheenMap<'_> {
    CpuSheenMap {
        source,
        uv: CpuSheenMapUv::Primary,
        transform: TextureTransform::default(),
    }
}
fn render(frame: &Frame, requests: &[CpuDrawSheenMaps<'_>], workers: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_sheen_maps(frame, requests, workers)
        .unwrap();
    target
}
fn saved(label: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(label, worker, target);
    println!("R86_SHEEN_DESIRED case={label} workers={worker} attachments=exact");
}
fn reject(
    name: &str,
    frame: &Frame,
    requests: &[CpuDrawSheenMaps<'_>],
    wanted: CpuSheenMapError,
    worker: usize,
) {
    if let CpuSheenMapError::Frame(error) = &wanted {
        assert_eq!(&frame.validate().unwrap_err(), error);
    } else {
        frame.validate().unwrap();
    }
    let mut target = s::sentinel();
    assert_eq!(
        target
            .render_with_sheen_maps(frame, requests, worker)
            .unwrap_err(),
        wanted
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R86_SHEEN_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}
type MaterialEdit = (&'static str, fn(&mut Material));
type FrameEdit = (&'static str, fn(&mut Frame));
#[test]
fn r86_desired_sheen_maps_and_atomic_admission() {
    use CpuSheenMapError as E;
    use CpuSheenMapSlot as Slot;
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
            let before = chart.sources.clone();
            let actual = render(&chart.frame, &requests, worker);
            for (a, b) in before.iter().zip(chart.sources.iter()) {
                assert_eq!(a.rgba(), b.rgba());
                assert_eq!([a.width(), a.height()], [b.width(), b.height()]);
                assert_eq!(a.color_space(), b.color_space());
                assert_eq!(a.filter(), b.filter());
                assert_eq!(a.address_modes(), b.address_modes());
                assert_eq!(a.uses_secondary_uv(), b.uses_secondary_uv());
                assert_eq!(a.mip_levels(), b.mip_levels());
                assert_eq!(a.rgba().as_ptr(), b.rgba().as_ptr());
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
            if matches!(
                case,
                Case::SourceView | Case::RoughnessDecoy | Case::ColorDecoy | Case::Budget
            ) {
                s::exact(&actual, &initial_result);
            }
            if case == Case::RetainedComplement {
                let split = s::chart(Case::Complementary);
                let req: Vec<_> = split
                    .requests
                    .iter()
                    .map(|&r| binding(&split.sources, r))
                    .collect();
                s::exact(&actual, &render(&split.frame, &req, worker));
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
                s::exact(
                    &actual,
                    &render(&chart.frame, &[requests[1], requests[0]], worker),
                );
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
        // Alternating prior specular maps, ordinary and new sheen on one target.
        let mut spec = both.frame.clone();
        for draw in &mut spec.draws {
            let m = Arc::make_mut(&mut draw.material);
            m.sheen_color = [0.; 3];
            m.specular = 0.5;
        }
        let prior = tria_render::CpuDrawSpecularMaps {
            draw_index: 1,
            intensity: Some(tria_render::CpuSpecularMap {
                source: &both.sources[0],
                uv: tria_render::CpuSpecularMapUv::Primary,
                transform: TextureTransform::default(),
            }),
            color: None,
        };
        let mut prior_target = s::sentinel();
        prior_target
            .render_with_specular_maps(&spec, &[prior], worker)
            .unwrap();
        let mut target = s::sentinel();
        target
            .render_with_sheen_maps(&both.frame, &initial, worker)
            .unwrap();
        s::exact(&target, &initial_result);
        target
            .render_with_specular_maps(&spec, &[prior], worker)
            .unwrap();
        s::exact(&target, &prior_target);
        target.render_with_workers(&both.frame, worker).unwrap();
        s::exact(&target, &empty);
        target
            .render_with_sheen_maps(&both.frame, &initial, worker)
            .unwrap();
        s::exact(&target, &initial_result);
        saved("desired-alternating", worker, &target);

        let base = &both.frame;
        let r = initial[0];
        let index = 1;
        let missing = CpuDrawSheenMaps {
            draw_index: usize::MAX,
            ..r
        };
        let mut budget = s::chart(Case::Budget);
        let mut many: Vec<_> = budget
            .requests
            .iter()
            .map(|&r| binding(&budget.sources, r))
            .collect();
        many.push(CpuDrawSheenMaps {
            draw_index: budget.frame.draws.len(),
            ..r
        });
        budget.frame.draws.push(budget.frame.draws[0].clone());
        reject(
            "invalid-over-budget",
            &budget.frame,
            &many,
            E::TooManyDraws { count: 257 },
            worker,
        );
        reject(
            "invalid-ordinal-out-of-range",
            base,
            &[missing],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        reject(
            "invalid-duplicate-ordinal",
            base,
            &[r, r],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        reject(
            "invalid-empty-map-binding",
            base,
            &[CpuDrawSheenMaps {
                roughness: None,
                color: None,
                ..r
            }],
            E::MissingMaps { draw_index: index },
            worker,
        );
        reject(
            "invalid-valid-first-invalid-later",
            base,
            &[r, missing],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        let bad_color = both.sources[1].clone().with_filter(TextureFilter::Linear);
        reject(
            "invalid-both-slots-second-invalid",
            base,
            &[
                r,
                CpuDrawSheenMaps {
                    draw_index: 2,
                    color: Some(primary(&bad_color)),
                    ..r
                },
            ],
            E::UnsupportedSource {
                draw_index: 2,
                slot: Slot::Color,
            },
            worker,
        );
        let unsupported = E::UnsupportedSurface { draw_index: index };
        let edits: [MaterialEdit; 14] = [
            ("invalid-double-sided", |m| m.double_sided = true),
            ("invalid-legacy-unlit-flag", |m| m.unlit = true),
            ("invalid-authored-unlit", |m| {
                m.shading_model = ShadingModel::Unlit
            }),
            ("invalid-normal-model", |m| {
                m.shading_model = ShadingModel::Normal
            }),
            ("invalid-depth-model", |m| {
                m.shading_model = ShadingModel::Depth
            }),
            ("invalid-matcap-model", |m| {
                m.shading_model = ShadingModel::Matcap
            }),
            ("invalid-toon-model", |m| {
                m.shading_model = ShadingModel::Toon { steps: 3 }
            }),
            ("invalid-blend", |m| m.blend = true),
            ("invalid-mask", |m| m.alpha_cutoff = Some(0.5)),
            ("invalid-coverage-alpha", |m| m.base_color[3] = 0.75),
            ("invalid-transmission", |m| m.transmission = 0.5),
            ("invalid-anisotropy", |m| m.anisotropy = 0.5),
            ("invalid-iridescence", |m| m.iridescence = 0.5),
            ("invalid-clearcoat", |m| m.clearcoat = 0.25),
        ];
        for (name, edit) in edits {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            reject(name, &bad, &[r], unsupported.clone(), worker);
        }
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).emissive = [0.25; 3];
        reject("invalid-emission", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.clone();
        let mut shaders = Store::default();
        let h = shaders.insert(CustomShaderSource::new(
            "R86 excluded",
            "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
        ));
        assert!(
            bad.custom_shaders
                .insert(h, shaders.get(h).unwrap().clone())
                .is_none()
        );
        Arc::make_mut(&mut bad.draws[index].material).shading_model = ShadingModel::CustomShader(h);
        reject(
            "invalid-authored-custom",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
        for label in [
            "invalid-ordinary-base-map",
            "invalid-ordinary-normal-map",
            "invalid-ordinary-MR-map",
            "invalid-ordinary-AO-map",
            "invalid-ordinary-emission-map",
            "invalid-ordinary-matcap-map",
        ] {
            let mut bad = base.clone();
            let tex = Some(Arc::new(both.sources[0].clone()));
            let m = Arc::make_mut(&mut bad.draws[index].material);
            match label {
                "invalid-ordinary-base-map" => m.texture = tex,
                "invalid-ordinary-normal-map" => m.normal_texture = tex,
                "invalid-ordinary-MR-map" => m.metallic_roughness_texture = tex,
                "invalid-ordinary-AO-map" => m.occlusion_texture = tex,
                "invalid-ordinary-emission-map" => m.emissive_texture = tex,
                "invalid-ordinary-matcap-map" => m.matcap_texture = tex,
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
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_lines(verts[..2].to_vec(), vec![0, 1]).unwrap());
        reject("invalid-line", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.clone();
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_points(verts[..1].to_vec(), vec![0]).unwrap());
        reject("invalid-point", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.clone();
        let n = bad.draws[index].mesh.vertices().len();
        bad.draws[index].mesh = Arc::new(
            (*bad.draws[index].mesh)
                .clone()
                .with_morph_targets(vec![MorphTarget {
                    position_deltas: vec![[0.125, 0., 0.]; n],
                    ..Default::default()
                }])
                .unwrap(),
        );
        bad.draws[index].morph_weights = vec![0.5];
        reject("invalid-morph", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.clone();
        let n = bad.draws[index].mesh.vertices().len();
        bad.draws[index].mesh = Arc::new(
            (*bad.draws[index].mesh)
                .clone()
                .with_skinning(vec![[0; 4]; n], vec![[1., 0., 0., 0.]; n])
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
        reject(
            "invalid-reflected-model",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        bad.draws[index].normal = Mat4::from_scale(Vec3::new(2., 1., 1.));
        reject(
            "invalid-normal-matrix-mismatch",
            &bad,
            &[r],
            E::Frame(FrameError::Transform(bad.draws[index].node)),
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[0].material).unlit = true;
        reject(
            "invalid-hidden-unsupported-surface",
            &bad,
            &[r, CpuDrawSheenMaps { draw_index: 0, ..r }],
            E::UnsupportedSurface { draw_index: 0 },
            worker,
        );

        let compressed = |fmt| {
            Texture::from_compressed(
                4,
                4,
                fmt,
                vec![CompressedMip {
                    width: 4,
                    height: 4,
                    data: vec![0; 16],
                }],
            )
            .unwrap()
            .with_filter(TextureFilter::Nearest)
        };
        let rough = &both.sources[0];
        let color = &both.sources[1];
        for (label, bad) in [
            (
                "invalid-roughness-srgb",
                rough.clone().with_color_space(ColorSpace::Srgb),
            ),
            (
                "invalid-roughness-filter",
                rough.clone().with_filter(TextureFilter::Linear),
            ),
            ("invalid-roughness-mips", rough.clone().with_mipmaps()),
            (
                "invalid-roughness-cpu-mip",
                rough
                    .clone()
                    .with_filter(TextureFilter::Linear)
                    .with_cpu_mip_sampling(true),
            ),
            (
                "invalid-roughness-cpu-nearest-mip",
                rough.clone().with_cpu_nearest_mip_sampling(true),
            ),
            (
                "invalid-roughness-compressed",
                compressed(CompressedFormat::Bc7RgbaUnorm),
            ),
        ] {
            reject(
                label,
                base,
                &[CpuDrawSheenMaps {
                    roughness: Some(primary(&bad)),
                    ..r
                }],
                E::UnsupportedSource {
                    draw_index: index,
                    slot: Slot::Roughness,
                },
                worker,
            );
        }
        for (label, bad) in [
            (
                "invalid-color-filter",
                color.clone().with_filter(TextureFilter::Linear),
            ),
            ("invalid-color-mips", color.clone().with_mipmaps()),
            (
                "invalid-color-cpu-mip",
                color
                    .clone()
                    .with_filter(TextureFilter::Linear)
                    .with_cpu_mip_sampling(true),
            ),
            (
                "invalid-color-cpu-nearest-mip",
                color.clone().with_cpu_nearest_mip_sampling(true),
            ),
            (
                "invalid-color-compressed",
                compressed(CompressedFormat::Bc7RgbaUnormSrgb),
            ),
        ] {
            reject(
                label,
                base,
                &[CpuDrawSheenMaps {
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
        let invalid = Some(primary(&bad_color));
        let c = s::chart(Case::ZeroTint);
        reject(
            "invalid-zero-authored-tint-invalid-source",
            &c.frame,
            &[CpuDrawSheenMaps {
                color: invalid,
                ..r
            }],
            E::UnsupportedSource {
                draw_index: index,
                slot: Slot::Color,
            },
            worker,
        );
        let bad_rough = rough.clone().with_color_space(ColorSpace::Srgb);
        let c = s::chart(Case::ZeroRoughness);
        reject(
            "invalid-zero-authored-roughness-invalid-source",
            &c.frame,
            &[CpuDrawSheenMaps {
                roughness: Some(primary(&bad_rough)),
                color: None,
                ..r
            }],
            E::UnsupportedSource {
                draw_index: index,
                slot: Slot::Roughness,
            },
            worker,
        );
        reject(
            "invalid-hidden-invalid-source",
            base,
            &[
                r,
                CpuDrawSheenMaps {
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

        for (label, slot, source) in [
            (
                "invalid-roughness-complement-missing",
                Slot::Roughness,
                rough,
            ),
            ("invalid-color-complement-missing", Slot::Color, color),
        ] {
            let missing = Some(CpuSheenMap {
                uv: CpuSheenMapUv::Complementary,
                ..primary(source)
            });
            let b = if slot == Slot::Roughness {
                CpuDrawSheenMaps {
                    roughness: missing,
                    ..r
                }
            } else {
                CpuDrawSheenMaps {
                    color: missing,
                    ..r
                }
            };
            reject(
                label,
                base,
                &[b],
                E::MissingSecondaryUv {
                    draw_index: index,
                    slot,
                },
                worker,
            );
        }
        for (label, slot, source, tr) in [
            (
                "invalid-roughness-transform-nan",
                Slot::Roughness,
                rough,
                TextureTransform {
                    rotation: f32::NAN,
                    ..Default::default()
                },
            ),
            (
                "invalid-color-transform-inf",
                Slot::Color,
                color,
                TextureTransform {
                    offset: [f32::INFINITY, 0.],
                    ..Default::default()
                },
            ),
            (
                "invalid-roughness-scale-bound",
                Slot::Roughness,
                rough,
                TextureTransform {
                    scale: [f32::MAX, 1.],
                    ..Default::default()
                },
            ),
            (
                "invalid-color-offset-bound",
                Slot::Color,
                color,
                TextureTransform {
                    offset: [f32::MAX, 0.],
                    ..Default::default()
                },
            ),
        ] {
            let m = Some(CpuSheenMap {
                transform: tr,
                ..primary(source)
            });
            let b = if slot == Slot::Roughness {
                CpuDrawSheenMaps { roughness: m, ..r }
            } else {
                CpuDrawSheenMaps { color: m, ..r }
            };
            reject(
                label,
                base,
                &[b],
                E::InvalidTransform {
                    draw_index: index,
                    slot,
                },
                worker,
            );
        }
        let mut big = s::chart(Case::Complementary);
        Arc::make_mut(&mut big.frame.draws[index].mesh)
            .set_uv1(Some(vec![[f32::MAX, 0.25]; 4]))
            .unwrap();
        for (label, slot, source) in [
            (
                "invalid-roughness-selected-uv-domain",
                Slot::Roughness,
                rough,
            ),
            ("invalid-color-selected-uv-domain", Slot::Color, color),
        ] {
            let m = Some(CpuSheenMap {
                uv: CpuSheenMapUv::Complementary,
                ..primary(source)
            });
            let b = if slot == Slot::Roughness {
                CpuDrawSheenMaps { roughness: m, ..r }
            } else {
                CpuDrawSheenMaps { color: m, ..r }
            };
            reject(
                label,
                &big.frame,
                &[b],
                E::InvalidTransform {
                    draw_index: index,
                    slot,
                },
                worker,
            );
        }
        // Huge unused complementary stream cannot select either slot; conversely
        // a bounded retained chart does not excuse a huge selected transform.
        s::exact(&render(&big.frame, &initial, worker), &initial_result);
        let mut c = s::chart(Case::Complementary);
        let prior_mesh = &c.frame.draws[index].mesh;
        let mut vertices = prior_mesh.vertices().to_vec();
        for v in &mut vertices {
            v.uv = [f32::MAX, 0.25];
        }
        let mesh = MeshData::from_vertices(vertices, prior_mesh.indices().to_vec())
            .unwrap()
            .with_uv1(prior_mesh.uv1().unwrap().to_vec())
            .unwrap();
        c.frame.draws[index].mesh = Arc::new(mesh);
        let valid_comp = CpuSheenMap {
            uv: CpuSheenMapUv::Complementary,
            ..primary(color)
        };
        reject(
            "invalid-primary-vs-comp-invalid-domain",
            &c.frame,
            &[CpuDrawSheenMaps {
                roughness: Some(primary(rough)),
                color: Some(valid_comp),
                ..r
            }],
            E::InvalidTransform {
                draw_index: index,
                slot: Slot::Roughness,
            },
            worker,
        );

        let material_denials: [MaterialEdit; 6] = [
            ("invalid-sheen-tint-nan", |m| m.sheen_color[0] = f32::NAN),
            ("invalid-sheen-tint-negative", |m| m.sheen_color[1] = -0.125),
            ("invalid-sheen-tint-above-unit", |m| {
                m.sheen_color[2] = 1.125
            }),
            ("invalid-sheen-roughness-nan", |m| {
                m.sheen_roughness = f32::NAN
            }),
            ("invalid-sheen-roughness-negative", |m| {
                m.sheen_roughness = -0.125
            }),
            ("invalid-sheen-roughness-above-unit", |m| {
                m.sheen_roughness = 1.125
            }),
        ];
        for (label, edit) in material_denials {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            let (field, value) = match label {
                "invalid-sheen-tint-nan" => ("sheen_color[0]", f32::NAN),
                "invalid-sheen-tint-negative" => ("sheen_color[1]", -0.125),
                "invalid-sheen-tint-above-unit" => ("sheen_color[2]", 1.125),
                "invalid-sheen-roughness-nan" => ("sheen_roughness", f32::NAN),
                "invalid-sheen-roughness-negative" => ("sheen_roughness", -0.125),
                "invalid-sheen-roughness-above-unit" => ("sheen_roughness", 1.125),
                _ => unreachable!(),
            };
            let error = FrameError::InvalidMaterial(tria_render::FieldIssue {
                field,
                value,
                expected: "a number from 0 to 1",
            });
            assert_eq!(bad.validate().unwrap_err(), error);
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
            "invalid-combined-camera",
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
            ("invalid-environment-SH", |f| {
                f.lights.environment = Some(EnvironmentLighting::studio(1.))
            }),
            ("invalid-IBL", |f| {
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
        reject("invalid-CSM", &bad, &[r], E::UnsupportedFrame, worker);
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
            "invalid-radiance-bound",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.lights.directionals[0].intensity = f32::MAX;
        bad.lights.directionals[0].color = [2.; 3];
        reject(
            "invalid-radiance-overflow",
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
    println!("R86_SHEEN_DESIRED_TERMINAL cases=36 images=256 raw_buffers=512 denials=178");
}

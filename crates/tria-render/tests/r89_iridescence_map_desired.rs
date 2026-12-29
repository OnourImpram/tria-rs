//! Explicit mapped iridescence data channels, full native visual and atomic admission.
mod r89_iridescence_map_support;
use CpuIridescenceMapError as E;
use CpuIridescenceMapSlot as Slot;
use r89_iridescence_map_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuDrawIridescenceMaps, CpuIridescenceMap,
    CpuIridescenceMapError, CpuIridescenceMapSlot, CpuIridescenceMapUv, CpuIridescenceThicknessMap,
    CustomShaderSource, DirectionalLight, EnvironmentLighting, Frame, FrameError, HemisphereLight,
    Material, ShadingModel, SkinPalette, SoftwareFramebuffer, Store, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};
type MaterialEdit = (&'static str, fn(&mut Material));
type FrameEdit = (&'static str, fn(&mut Frame));

fn map(sources: &[Texture; 2], m: s::Map) -> CpuIridescenceMap<'_> {
    CpuIridescenceMap {
        source: &sources[m.source],
        uv: if m.complementary {
            CpuIridescenceMapUv::Complementary
        } else {
            CpuIridescenceMapUv::Primary
        },
        transform: m.transform,
    }
}
fn binding(sources: &[Texture; 2], r: s::Request) -> CpuDrawIridescenceMaps<'_> {
    CpuDrawIridescenceMaps {
        draw_index: r.index,
        intensity: r.intensity.map(|m| map(sources, m)),
        thickness: r.thickness.map(|m| CpuIridescenceThicknessMap {
            map: map(sources, m),
            minimum_nm: r.range[0],
            maximum_nm: r.range[1],
        }),
    }
}
fn primary(source: &Texture) -> CpuIridescenceMap<'_> {
    CpuIridescenceMap {
        source,
        uv: CpuIridescenceMapUv::Primary,
        transform: TextureTransform::default(),
    }
}
fn bind_slot<'a>(
    r: CpuDrawIridescenceMaps<'a>,
    slot: Slot,
    map: CpuIridescenceMap<'a>,
) -> CpuDrawIridescenceMaps<'a> {
    match slot {
        Slot::Intensity => CpuDrawIridescenceMaps {
            intensity: Some(map),
            ..r
        },
        Slot::Thickness => CpuDrawIridescenceMaps {
            thickness: Some(CpuIridescenceThicknessMap {
                map,
                minimum_nm: 100.,
                maximum_nm: 400.,
            }),
            ..r
        },
    }
}
fn render(f: &Frame, r: &[CpuDrawIridescenceMaps<'_>], w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.render_with_iridescence_maps(f, r, w).unwrap();
    t
}
fn saved(label: &str, w: usize, t: &SoftwareFramebuffer) {
    s::record(label, w, t);
    println!("R89_IRIDESCENCE_DESIRED case={label} workers={w} attachments=exact");
}
fn reject(label: &str, f: &Frame, r: &[CpuDrawIridescenceMaps<'_>], wanted: E, w: usize) {
    if let E::Frame(error) = &wanted {
        assert_eq!(&f.validate().unwrap_err(), error);
    } else {
        f.validate().unwrap();
    }
    let mut t = s::sentinel();
    assert_eq!(t.render_with_iridescence_maps(f, r, w).unwrap_err(), wanted);
    s::unchanged(&t);
    saved(label, w, &t);
    println!("R89_IRIDESCENCE_DENIAL case={label} workers={w} typed=exact atomic=exact");
}
fn invalid(label: &str) -> String {
    format!("invalid-{label}")
}

#[test]
fn r89_desired_iridescence_maps_and_atomic_admission() {
    for w in [1, 4] {
        let both = s::chart(Case::Both);
        let initial: Vec<_> = both
            .requests
            .iter()
            .map(|&r| binding(&both.sources, r))
            .collect();
        let initial_result = render(&both.frame, &initial, w);
        for case in s::CASES {
            let chart = s::chart(case);
            let requests: Vec<_> = chart
                .requests
                .iter()
                .map(|&r| binding(&chart.sources, r))
                .collect();
            let before = chart.sources.clone();
            let old = s::ordinary(&chart.frame, w);
            let actual = render(&chart.frame, &requests, w);
            for (a, b) in before.iter().zip(chart.sources.iter()) {
                assert_eq!(a.rgba(), b.rgba());
                assert_eq!(a.rgba().as_ptr(), b.rgba().as_ptr());
                assert_eq!([a.width(), a.height()], [b.width(), b.height()]);
                assert_eq!(a.color_space(), b.color_space());
                assert_eq!(a.filter(), b.filter());
                assert_eq!(a.address_modes(), b.address_modes());
                assert_eq!(a.uses_secondary_uv(), b.uses_secondary_uv());
                assert_eq!(a.mip_levels(), b.mip_levels());
            }
            s::check(&old, case, false);
            s::check(&actual, case, true);
            s::exact_depth(&actual, &old);
            s::exact(&actual, &render(&chart.frame, &requests, 1));
            if s::has_baked_reference(case) {
                s::exact(&actual, &s::ordinary(&s::baked_reference(case), w));
            }
            if s::unchanged_case(case) {
                s::exact(&actual, &old);
            } else {
                assert_ne!(actual.pixels(), old.pixels(), "{}", s::name(case));
            }
            if matches!(case, Case::SourceView | Case::Decoys | Case::Budget) {
                s::exact(&actual, &initial_result);
            }
            if case == Case::SharedViews {
                let c = s::chart(Case::SharedSource);
                let rr: Vec<_> = c.requests.iter().map(|&r| binding(&c.sources, r)).collect();
                s::exact(&actual, &render(&c.frame, &rr, w));
            }
            if case == Case::RetainedComplement {
                let c = s::chart(Case::Complementary);
                let rr: Vec<_> = c.requests.iter().map(|&r| binding(&c.sources, r)).collect();
                s::exact(&actual, &render(&c.frame, &rr, w));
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
                    &render(&chart.frame, &[requests[1], requests[0]], w),
                );
            }
            if case == Case::NegativeZeroThickness {
                assert_eq!(actual.pixels()[24 * 64 + 12], [0, 0, 0, 255]);
                assert_eq!(old.pixels()[24 * 64 + 12], [120, 120, 120, 255]);
            }
            saved(&format!("desired-{}", s::name(case)), w, &actual);
        }
        let empty = render(&both.frame, &[], w);
        s::exact(&empty, &s::ordinary(&both.frame, w));
        saved("desired-empty", w, &empty);
        let clamped = render(&both.frame, &initial, if w == 1 { 0 } else { usize::MAX });
        s::exact(&clamped, &initial_result);
        saved("desired-worker-clamp", w, &clamped);
        let mut target = s::sentinel();
        target
            .render_with_iridescence_maps(&both.frame, &initial, w)
            .unwrap();
        s::exact(&target, &initial_result);
        target.render_with_workers(&both.frame, w).unwrap();
        s::exact(&target, &empty);
        target
            .render_with_iridescence_maps(&both.frame, &initial, w)
            .unwrap();
        s::exact(&target, &initial_result);
        saved("desired-alternating", w, &target);

        let base = &both.frame;
        let r = initial[0];
        let index = 1;
        let missing = CpuDrawIridescenceMaps {
            draw_index: usize::MAX,
            ..r
        };
        let mut budget = s::chart(Case::Budget);
        let mut many: Vec<_> = budget
            .requests
            .iter()
            .map(|&r| binding(&budget.sources, r))
            .collect();
        many.push(CpuDrawIridescenceMaps {
            draw_index: budget.frame.draws.len(),
            ..r
        });
        budget.frame.draws.push(budget.frame.draws[0].clone());
        reject(
            "invalid-over-budget",
            &budget.frame,
            &many,
            E::TooManyDraws { count: 257 },
            w,
        );
        reject(
            "invalid-ordinal",
            base,
            &[missing],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            w,
        );
        reject(
            "invalid-duplicate",
            base,
            &[r, r],
            E::DuplicateDraw { draw_index: index },
            w,
        );
        reject(
            "invalid-missing-maps",
            base,
            &[CpuDrawIridescenceMaps {
                intensity: None,
                thickness: None,
                ..r
            }],
            E::MissingMaps { draw_index: index },
            w,
        );
        reject(
            "invalid-valid-first-invalid-later",
            base,
            &[r, missing],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            w,
        );
        let bad_source = both.sources[1].clone().with_color_space(ColorSpace::Srgb);
        let bad_binding = bind_slot(
            CpuDrawIridescenceMaps { draw_index: 2, ..r },
            Slot::Thickness,
            primary(&bad_source),
        );
        reject(
            "invalid-valid-first-second-source",
            base,
            &[r, bad_binding],
            E::UnsupportedSource {
                draw_index: 2,
                slot: Slot::Thickness,
            },
            w,
        );
        let hidden = bind_slot(
            CpuDrawIridescenceMaps { draw_index: 0, ..r },
            Slot::Intensity,
            primary(&bad_source),
        );
        reject(
            "invalid-hidden-source",
            base,
            &[r, hidden],
            E::UnsupportedSource {
                draw_index: 0,
                slot: Slot::Intensity,
            },
            w,
        );
        let zero = s::chart(Case::ZeroIntensity);
        reject(
            "invalid-zero-strength-source",
            &zero.frame,
            &[bind_slot(r, Slot::Thickness, primary(&bad_source))],
            E::UnsupportedSource {
                draw_index: index,
                slot: Slot::Thickness,
            },
            w,
        );
        let zero_thickness = s::chart(Case::ZeroThickness);
        let zero_request = binding(&zero_thickness.sources, zero_thickness.requests[0]);
        reject(
            "invalid-zero-thickness-source",
            &zero_thickness.frame,
            &[bind_slot(
                zero_request,
                Slot::Intensity,
                primary(&bad_source),
            )],
            E::UnsupportedSource {
                draw_index: index,
                slot: Slot::Intensity,
            },
            w,
        );
        let mut t = render(base, &initial, w);
        assert_eq!(
            t.render_with_iridescence_maps(base, &[r, missing], w)
                .unwrap_err(),
            E::InvalidDraw {
                draw_index: usize::MAX
            }
        );
        s::exact(&t, &initial_result);
        saved("invalid-invalid-later-nonuniform", w, &t);
        println!(
            "R89_IRIDESCENCE_DENIAL case=invalid-invalid-later-nonuniform workers={w} typed=exact atomic=exact"
        );

        let range_of = |min, max| CpuIridescenceThicknessMap {
            map: primary(&both.sources[1]),
            minimum_nm: min,
            maximum_nm: max,
        };
        for (label, lo, hi) in [
            ("negative-minimum", -0.125, 100.),
            ("negative-maximum", -0.25, -0.125),
            ("reversed", 400., 100.),
            ("nan-minimum", f32::NAN, 400.),
            ("nan-maximum", 100., f32::NAN),
            ("inf-minimum", f32::INFINITY, f32::INFINITY),
            ("inf-maximum", 100., f32::INFINITY),
            ("above-limit", 100., 2000.125),
        ] {
            let b = CpuDrawIridescenceMaps {
                thickness: Some(range_of(lo, hi)),
                ..r
            };
            reject(
                &invalid(&format!("range-{label}")),
                base,
                &[b],
                E::InvalidThicknessRange { draw_index: index },
                w,
            );
        }
        reject(
            "invalid-hidden-range",
            base,
            &[
                r,
                CpuDrawIridescenceMaps {
                    draw_index: 0,
                    thickness: Some(range_of(400., 100.)),
                    ..r
                },
            ],
            E::InvalidThicknessRange { draw_index: 0 },
            w,
        );
        for (label, thick, ior, with_map) in [
            ("scalar-too-large", 2000.125, 1.3, false),
            ("scalar-too-large-with-map", 2000.125, 1.3, true),
            ("ior-too-large", 400., 4.125, true),
        ] {
            let mut bad = base.clone();
            let m = Arc::make_mut(&mut bad.draws[index].material);
            m.iridescence_thickness = thick;
            m.iridescence_ior = ior;
            let b = if with_map {
                r
            } else {
                CpuDrawIridescenceMaps {
                    thickness: None,
                    ..r
                }
            };
            reject(
                &invalid(label),
                &bad,
                &[b],
                E::InvalidFilmParameters { draw_index: index },
                w,
            );
        }
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[0].material).iridescence_ior = 4.125;
        reject(
            "invalid-hidden-ior-too-large",
            &bad,
            &[r, CpuDrawIridescenceMaps { draw_index: 0, ..r }],
            E::InvalidFilmParameters { draw_index: 0 },
            w,
        );

        for (slot, which, source) in [
            (Slot::Intensity, "intensity", &both.sources[0]),
            (Slot::Thickness, "thickness", &both.sources[1]),
        ] {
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
                ("srgb", source.clone().with_color_space(ColorSpace::Srgb)),
                ("filter", source.clone().with_filter(TextureFilter::Linear)),
                ("mips", source.clone().with_mipmaps()),
                (
                    "cpu-mip",
                    source
                        .clone()
                        .with_filter(TextureFilter::Linear)
                        .with_cpu_mip_sampling(true),
                ),
                (
                    "cpu-nearest-mip",
                    source.clone().with_cpu_nearest_mip_sampling(true),
                ),
                ("compressed", compressed),
            ] {
                reject(
                    &invalid(&format!("{which}-{label}")),
                    base,
                    &[bind_slot(r, slot, primary(&bad))],
                    E::UnsupportedSource {
                        draw_index: index,
                        slot,
                    },
                    w,
                );
            }
            let comp = CpuIridescenceMap {
                uv: CpuIridescenceMapUv::Complementary,
                ..primary(source)
            };
            reject(
                &invalid(&format!("{which}-missing-complement")),
                base,
                &[bind_slot(r, slot, comp)],
                E::MissingSecondaryUv {
                    draw_index: index,
                    slot,
                },
                w,
            );
            for (label, tr) in [
                (
                    "nan-transform",
                    TextureTransform {
                        rotation: f32::NAN,
                        ..Default::default()
                    },
                ),
                (
                    "inf-offset",
                    TextureTransform {
                        offset: [f32::INFINITY, 0.],
                        ..Default::default()
                    },
                ),
                (
                    "scale-bound",
                    TextureTransform {
                        scale: [f32::MAX, 1.],
                        ..Default::default()
                    },
                ),
                (
                    "offset-bound",
                    TextureTransform {
                        offset: [f32::MAX, 0.],
                        ..Default::default()
                    },
                ),
            ] {
                let m = CpuIridescenceMap {
                    transform: tr,
                    ..primary(source)
                };
                reject(
                    &invalid(&format!("{which}-{label}")),
                    base,
                    &[bind_slot(r, slot, m)],
                    E::InvalidTransform {
                        draw_index: index,
                        slot,
                    },
                    w,
                );
            }
            let mut c = s::chart(Case::Complementary);
            Arc::make_mut(&mut c.frame.draws[index].mesh)
                .set_uv1(Some(vec![[f32::MAX, 0.25]; 4]))
                .unwrap();
            reject(
                &invalid(&format!("{which}-selected-complement-domain")),
                &c.frame,
                &[bind_slot(r, slot, comp)],
                E::InvalidTransform {
                    draw_index: index,
                    slot,
                },
                w,
            );
            s::exact(&render(&c.frame, &initial, w), &initial_result);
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
            // Explicitly keep the other slot on the bounded complementary chart.
            let other = if slot == Slot::Intensity {
                Slot::Thickness
            } else {
                Slot::Intensity
            };
            let othermap = CpuIridescenceMap {
                uv: CpuIridescenceMapUv::Complementary,
                ..primary(source)
            };
            let b = bind_slot(bind_slot(r, other, othermap), slot, primary(source));
            reject(
                &invalid(&format!("{which}-selected-primary-domain")),
                &c.frame,
                &[b],
                E::InvalidTransform {
                    draw_index: index,
                    slot,
                },
                w,
            );
        }
        let unsupported = E::UnsupportedSurface { draw_index: index };
        let edits: [MaterialEdit; 15] = [
            ("double-sided", |m| m.double_sided = true),
            ("legacy-unlit", |m| m.unlit = true),
            ("authored-unlit", |m| m.shading_model = ShadingModel::Unlit),
            ("normal", |m| m.shading_model = ShadingModel::Normal),
            ("depth", |m| m.shading_model = ShadingModel::Depth),
            ("matcap", |m| m.shading_model = ShadingModel::Matcap),
            ("toon", |m| {
                m.shading_model = ShadingModel::Toon { steps: 3 }
            }),
            ("blend", |m| m.blend = true),
            ("mask", |m| m.alpha_cutoff = Some(0.5)),
            ("alpha", |m| m.base_color[3] = 0.75),
            ("transmission", |m| m.transmission = 0.5),
            ("anisotropy", |m| m.anisotropy = 0.5),
            ("sheen", |m| m.sheen_color = [0.25; 3]),
            ("clearcoat", |m| m.clearcoat = 0.25),
            ("emissive", |m| m.emissive = [0.25; 3]),
        ];
        for (label, edit) in edits {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            reject(&invalid(label), &bad, &[r], unsupported.clone(), w);
        }
        let mut bad = base.clone();
        let mut shaders = Store::default();
        let h = shaders.insert(CustomShaderSource::new(
            "R89 excluded",
            "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
        ));
        assert!(
            bad.custom_shaders
                .insert(h, shaders.get(h).unwrap().clone())
                .is_none()
        );
        Arc::make_mut(&mut bad.draws[index].material).shading_model = ShadingModel::CustomShader(h);
        reject("invalid-custom", &bad, &[r], unsupported.clone(), w);
        Arc::make_mut(&mut bad.draws[index].material).unlit = true;
        reject(
            "invalid-custom-legacy-unlit",
            &bad,
            &[r],
            unsupported.clone(),
            w,
        );
        for label in [
            "base-texture",
            "normal-texture",
            "mr-texture",
            "ao-texture",
            "emissive-texture",
            "matcap-texture",
        ] {
            let mut bad = base.clone();
            let tex = Some(Arc::new(both.sources[0].clone()));
            let m = Arc::make_mut(&mut bad.draws[index].material);
            match label {
                "base-texture" => m.texture = tex,
                "normal-texture" => m.normal_texture = tex,
                "mr-texture" => m.metallic_roughness_texture = tex,
                "ao-texture" => m.occlusion_texture = tex,
                "emissive-texture" => m.emissive_texture = tex,
                "matcap-texture" => m.matcap_texture = tex,
                _ => unreachable!(),
            }
            reject(&invalid(label), &bad, &[r], unsupported.clone(), w);
        }
        let mut bad = base.clone();
        bad.draws[index].selected = true;
        reject("invalid-selected", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        bad.draws[index].shadows.cast = true;
        reject("invalid-caster", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_lines(verts[..2].to_vec(), vec![0, 1]).unwrap());
        reject("invalid-lines", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_points(verts[..1].to_vec(), vec![0]).unwrap());
        reject("invalid-points", &bad, &[r], unsupported.clone(), w);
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
        reject("invalid-morph", &bad, &[r], unsupported.clone(), w);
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
        reject("invalid-skin", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        bad.draws[index]
            .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
            .unwrap();
        reject("invalid-reflected", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        bad.draws[index].normal = Mat4::from_scale(Vec3::new(2., 1., 1.));
        reject(
            "invalid-normal-mismatch",
            &bad,
            &[r],
            E::Frame(FrameError::Transform(bad.draws[index].node)),
            w,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[0].material).unlit = true;
        reject(
            "invalid-hidden-unsupported",
            &bad,
            &[r, CpuDrawIridescenceMaps { draw_index: 0, ..r }],
            E::UnsupportedSurface { draw_index: 0 },
            w,
        );

        let field_edits: [MaterialEdit; 8] = [
            ("strength-nan", |m| m.iridescence = f32::NAN),
            ("strength-negative", |m| m.iridescence = -0.125),
            ("strength-over", |m| m.iridescence = 1.125),
            ("ior-nan", |m| m.iridescence_ior = f32::NAN),
            ("ior-below", |m| m.iridescence_ior = 0.5),
            ("thickness-nan", |m| m.iridescence_thickness = f32::NAN),
            ("thickness-negative", |m| m.iridescence_thickness = -0.125),
            ("thickness-inf", |m| m.iridescence_thickness = f32::INFINITY),
        ];
        for (label, edit) in field_edits {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            let error = bad.validate().unwrap_err();
            let (field, value) = match label {
                "strength-nan" => ("iridescence", f32::NAN),
                "strength-negative" => ("iridescence", -0.125),
                "strength-over" => ("iridescence", 1.125),
                "ior-nan" => ("iridescence_ior", f32::NAN),
                "ior-below" => ("iridescence_ior", 0.5),
                "thickness-nan" => ("iridescence_thickness", f32::NAN),
                "thickness-negative" => ("iridescence_thickness", -0.125),
                "thickness-inf" => ("iridescence_thickness", f32::INFINITY),
                _ => unreachable!(),
            };
            match &error {
                FrameError::InvalidMaterial(issue) => {
                    assert_eq!(issue.field, field);
                    assert_eq!(issue.value.to_bits(), value.to_bits());
                }
                _ => panic!("wrong ordinary validation: {error:?}"),
            }
            reject(&invalid(label), &bad, &[r], E::Frame(error), w);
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
            w,
        );
        let mut bad = base.clone();
        bad.apply_subpixel_jitter([0.125, 0.]).unwrap();
        reject("invalid-jitter", &bad, &[r], E::UnsupportedFrame, w);
        let frame_edits: [FrameEdit; 9] = [
            ("tone-map", |f| {
                f.post_process.tone_map = ToneMapMode::Reinhard
            }),
            ("exposure", |f| f.post_process.exposure = 2.),
            ("bloom", |f| f.post_process.bloom_enabled = true),
            ("ambient", |f| f.ambient = [0.125; 3]),
            ("hemisphere", |f| {
                f.lights.hemisphere = Some(HemisphereLight {
                    sky_color: [1.; 3],
                    ground_color: [0.5; 3],
                    intensity: 1.,
                })
            }),
            ("environment-sh", |f| {
                f.lights.environment = Some(EnvironmentLighting::studio(1.))
            }),
            ("five-directional", |f| {
                for _ in 0..4 {
                    f.lights.directionals.push(DirectionalLight {
                        direction: Vec3::Z,
                        color: [1.; 3],
                        intensity: 1.,
                    });
                }
            }),
            ("radiance-overflow", |f| {
                f.lights.directionals[0].intensity = f32::MAX;
                f.lights.directionals[0].color = [2.; 3];
            }),
            ("sun-overflow", |f| {
                f.sun.color = [65.; 3];
                f.lights.sun = Some(f.sun);
            }),
        ];
        for (label, edit) in frame_edits {
            let mut bad = base.clone();
            edit(&mut bad);
            reject(&invalid(label), &bad, &[r], E::UnsupportedFrame, w);
        }
        let mut bad = base.clone();
        bad.eye.x = f32::NAN;
        reject(
            "invalid-camera",
            &bad,
            &[r],
            E::Frame(FrameError::InvalidCamera),
            w,
        );
    }
    println!(
        "R89_IRIDESCENCE_DESIRED_TERMINAL cases=35 unchanged=4 baked=33 denials=202 images=278 raw_buffers=556"
    );
}

//! Explicit diffuse-only roughness and complete direct-light/atomic controls.
mod r91_diffuse_roughness_support;
use r91_diffuse_roughness_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuDiffuseRoughnessError as E,
    CpuDiffuseRoughnessMap, CpuDiffuseRoughnessMapUv, CpuDrawDiffuseRoughness, DirectionalLight,
    EnvironmentLighting, Fog, Frame, FrameError, HemisphereLight, IblData, Material, PointLight,
    ShadingModel, SkinPalette, SoftwareFramebuffer, Texture, TextureFilter, TextureTransform,
    ToneMapMode,
};
type MaterialEdit = (&'static str, fn(&mut Material));
type FrameEdit = (&'static str, fn(&mut Frame));

fn bind(source: &Texture, r: s::Request) -> CpuDrawDiffuseRoughness<'_> {
    CpuDrawDiffuseRoughness {
        draw_index: r.index,
        roughness: r.roughness,
        map: r.map.map(|m| CpuDiffuseRoughnessMap {
            source,
            uv: if m.complementary {
                CpuDiffuseRoughnessMapUv::Complementary
            } else {
                CpuDiffuseRoughnessMapUv::Primary
            },
            transform: m.transform,
        }),
    }
}
fn map(source: &Texture) -> CpuDiffuseRoughnessMap<'_> {
    CpuDiffuseRoughnessMap {
        source,
        uv: CpuDiffuseRoughnessMapUv::Primary,
        transform: TextureTransform::default(),
    }
}
fn requests(c: &s::Chart) -> Vec<CpuDrawDiffuseRoughness<'_>> {
    c.requests.iter().map(|&r| bind(&c.source, r)).collect()
}
fn render(f: &Frame, requests: &[CpuDrawDiffuseRoughness<'_>], w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.render_with_diffuse_roughness(f, requests, w).unwrap();
    t
}
fn save(label: &str, w: usize, t: &SoftwareFramebuffer) {
    s::record(label, w, t);
    println!("R91_DIFFUSE_ROUGHNESS_DESIRED case={label} workers={w} attachments=exact");
}
fn reject(label: &str, f: &Frame, r: &[CpuDrawDiffuseRoughness<'_>], wanted: E, w: usize) -> usize {
    if let E::Frame(e) = &wanted {
        assert_eq!(&f.validate().unwrap_err(), e);
    } else {
        f.validate().unwrap();
    }
    let mut t = s::sentinel();
    assert_eq!(
        t.render_with_diffuse_roughness(f, r, w).unwrap_err(),
        wanted
    );
    s::unchanged(&t);
    s::record(label, w, &t);
    println!("R91_DIFFUSE_ROUGHNESS_DENIAL case={label} workers={w} typed=exact atomic=exact");
    1
}
fn invalid(n: &str) -> String {
    format!("invalid-{n}")
}

#[test]
fn r91_desired_diffuse_roughness_and_atomic_admission() {
    for w in [1, 4] {
        let c = s::chart(Case::Chart);
        let initial = requests(&c);
        let base = &c.frame;
        let initial_result = render(base, &initial, w);
        let mut changed = 0;
        let mut count = 0;
        for case in s::CASES {
            let c = s::chart(case);
            let req = requests(&c);
            let before = c.source.clone();
            let old = s::ordinary(&c.frame, w);
            let actual = render(&c.frame, &req, w);
            assert_eq!(before.rgba(), c.source.rgba());
            assert_eq!(before.rgba().as_ptr(), c.source.rgba().as_ptr());
            assert_eq!(
                [before.width(), before.height()],
                [c.source.width(), c.source.height()]
            );
            assert_eq!(before.color_space(), c.source.color_space());
            assert_eq!(before.filter(), c.source.filter());
            assert_eq!(before.address_modes(), c.source.address_modes());
            assert_eq!(before.uses_secondary_uv(), c.source.uses_secondary_uv());
            assert_eq!(before.mip_levels(), c.source.mip_levels());
            s::check(&old, case, false);
            s::check(&actual, case, true);
            s::exact_depth(&old, &actual);
            s::exact(&actual, &render(&c.frame, &req, 1));
            if s::has_baked(case) {
                s::exact(&actual, &s::ordinary(&s::baked(case), w));
            }
            let diff = actual.pixels() != old.pixels();
            assert_eq!(diff, !s::unchanged_case(case));
            changed += usize::from(diff);
            if matches!(case, Case::SourceView | Case::Decoys | Case::Budget) {
                s::exact(&actual, &initial_result);
            }
            if matches!(
                case,
                Case::ScalarZero
                    | Case::ScalarNegativeZero
                    | Case::ScalarTiny
                    | Case::ScalarEpsilon
                    | Case::ScalarAboveEpsilon
                    | Case::RedZero
            ) {
                s::exact(&actual, &s::ordinary(&s::standard_zero(), w));
            }
            if case == Case::Chart {
                assert_eq!(
                    c.frame
                        .pick_pixel([12, 24], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
                assert_eq!(actual.pixels()[24 * 64 + 12], [170, 124, 89, 255]);
            }
            if case == Case::SpecWide {
                let spec = s::chart(Case::SpecOnly);
                assert_ne!(
                    actual.pixels(),
                    render(&spec.frame, &requests(&spec), w).pixels()
                );
            }
            save(&format!("desired-{}", s::name(case)), w, &actual);
        }
        assert_eq!(changed, 31);
        let ordinary = render(base, &[], w);
        s::exact(&ordinary, &s::ordinary(base, w));
        save("desired-empty", w, &ordinary);
        let ibl = s::ibl_frame();
        let old = s::ordinary(&ibl, w);
        let mut t = render(base, &initial, w);
        t.render_with_diffuse_roughness(&ibl, &[], w).unwrap();
        s::exact(&t, &old);
        save("desired-reuse-ordinary-ibl", w, &t);
        for (label, workers) in [
            ("desired-workers-zero", 0),
            ("desired-workers-max", usize::MAX),
        ] {
            let t = render(base, &initial, workers);
            s::exact(&t, &initial_result);
            save(label, w, &t);
        }
        let r = initial[0];
        let index = r.draw_index;
        let bad = CpuDrawDiffuseRoughness {
            draw_index: usize::MAX,
            ..r
        };
        count += reject(
            "invalid-ordinal",
            base,
            &[bad],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            w,
        );
        count += reject(
            "invalid-duplicate",
            base,
            &[r, r],
            E::DuplicateDraw { draw_index: index },
            w,
        );
        count += reject(
            "invalid-budget",
            base,
            &vec![r; 257],
            E::TooManyDraws { count: 257 },
            w,
        );
        for (label, value) in [
            ("scalar-negative", -0.125),
            ("scalar-over-one", 1.125),
            ("scalar-nan", f32::NAN),
            ("scalar-pos-inf", f32::INFINITY),
            ("scalar-neg-inf", f32::NEG_INFINITY),
            ("scalar-max", f32::MAX),
            ("scalar-negative-tiny", -f32::from_bits(1)),
        ] {
            count += reject(
                &invalid(label),
                base,
                &[CpuDrawDiffuseRoughness {
                    roughness: value,
                    ..r
                }],
                E::InvalidRoughness { draw_index: index },
                w,
            );
        }
        count += reject(
            "invalid-hidden-scalar",
            base,
            &[
                r,
                CpuDrawDiffuseRoughness {
                    draw_index: 0,
                    roughness: f32::NAN,
                    ..r
                },
            ],
            E::InvalidRoughness { draw_index: 0 },
            w,
        );
        let source = &c.source;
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
        for (label, tex) in [
            (
                "source-srgb",
                source.clone().with_color_space(ColorSpace::Srgb),
            ),
            (
                "source-filter",
                source.clone().with_filter(TextureFilter::Linear),
            ),
            ("source-mips", source.clone().with_mipmaps()),
            (
                "source-cpu-mip",
                source
                    .clone()
                    .with_filter(TextureFilter::Linear)
                    .with_cpu_mip_sampling(true),
            ),
            (
                "source-cpu-nearest",
                source.clone().with_cpu_nearest_mip_sampling(true),
            ),
            ("source-compressed", compressed),
        ] {
            count += reject(
                &invalid(label),
                base,
                &[CpuDrawDiffuseRoughness {
                    map: Some(map(&tex)),
                    ..r
                }],
                E::UnsupportedSource { draw_index: index },
                w,
            );
        }
        let srgb = source.clone().with_color_space(ColorSpace::Srgb);
        count += reject(
            "invalid-hidden-source",
            base,
            &[
                r,
                CpuDrawDiffuseRoughness {
                    draw_index: 0,
                    map: Some(map(&srgb)),
                    ..r
                },
            ],
            E::UnsupportedSource { draw_index: 0 },
            w,
        );
        count += reject(
            "invalid-zero-source",
            base,
            &[CpuDrawDiffuseRoughness {
                roughness: 0.,
                map: Some(map(&srgb)),
                ..r
            }],
            E::UnsupportedSource { draw_index: index },
            w,
        );
        let metal = s::chart(Case::FullMetal);
        count += reject(
            "invalid-full-metal-source",
            &metal.frame,
            &[CpuDrawDiffuseRoughness {
                map: Some(map(&srgb)),
                ..r
            }],
            E::UnsupportedSource { draw_index: index },
            w,
        );
        let comp = CpuDiffuseRoughnessMap {
            uv: CpuDiffuseRoughnessMapUv::Complementary,
            ..map(source)
        };
        count += reject(
            "invalid-missing-complement",
            base,
            &[CpuDrawDiffuseRoughness {
                map: Some(comp),
                ..r
            }],
            E::MissingSecondaryUv { draw_index: index },
            w,
        );
        for (label, transform) in [
            (
                "transform-nan",
                TextureTransform {
                    rotation: f32::NAN,
                    ..Default::default()
                },
            ),
            (
                "transform-inf",
                TextureTransform {
                    offset: [f32::INFINITY, 0.],
                    ..Default::default()
                },
            ),
            (
                "transform-scale-bound",
                TextureTransform {
                    scale: [f32::MAX, 1.],
                    ..Default::default()
                },
            ),
            (
                "transform-offset-bound",
                TextureTransform {
                    offset: [f32::MAX, 0.],
                    ..Default::default()
                },
            ),
        ] {
            count += reject(
                &invalid(label),
                base,
                &[CpuDrawDiffuseRoughness {
                    map: Some(CpuDiffuseRoughnessMap {
                        transform,
                        ..map(source)
                    }),
                    ..r
                }],
                E::InvalidTransform { draw_index: index },
                w,
            );
        }
        let mut bad = s::chart(Case::Complementary).frame;
        Arc::make_mut(&mut bad.draws[index].mesh)
            .set_uv1(Some(vec![[f32::MAX, 0.25]; 4]))
            .unwrap();
        count += reject(
            "invalid-complement-domain",
            &bad,
            &[CpuDrawDiffuseRoughness {
                map: Some(comp),
                ..r
            }],
            E::InvalidTransform { draw_index: index },
            w,
        );
        let mut bad = base.clone();
        let mesh = &bad.draws[index].mesh;
        let mut vertices = mesh.vertices().to_vec();
        for v in &mut vertices {
            v.uv = [f32::MAX, 0.25];
        }
        bad.draws[index].mesh =
            Arc::new(MeshData::from_vertices(vertices, mesh.indices().to_vec()).unwrap());
        count += reject(
            "invalid-primary-domain",
            &bad,
            &[r],
            E::InvalidTransform { draw_index: index },
            w,
        );
        let mut bad = s::chart(Case::RetainedComplement).frame;
        Arc::make_mut(&mut bad.draws[index].mesh)
            .set_source_uv0(Some(vec![[f32::MAX, 0.25]; 4]))
            .unwrap();
        count += reject(
            "invalid-retained-domain",
            &bad,
            &[CpuDrawDiffuseRoughness {
                map: Some(comp),
                ..r
            }],
            E::InvalidTransform { draw_index: index },
            w,
        );

        let unsupported = E::UnsupportedSurface { draw_index: index };
        let edits: [MaterialEdit; 18] = [
            ("standard", |m| m.shading_model = ShadingModel::Standard),
            ("double", |m| m.double_sided = true),
            ("legacy-unlit", |m| m.unlit = true),
            ("unlit", |m| m.shading_model = ShadingModel::Unlit),
            ("toon", |m| {
                m.shading_model = ShadingModel::Toon { steps: 3 }
            }),
            ("normal", |m| m.shading_model = ShadingModel::Normal),
            ("depth", |m| m.shading_model = ShadingModel::Depth),
            ("matcap", |m| m.shading_model = ShadingModel::Matcap),
            ("blend", |m| m.blend = true),
            ("mask", |m| m.alpha_cutoff = Some(0.5)),
            ("alpha", |m| m.base_color[3] = 0.75),
            ("transmission", |m| m.transmission = 0.5),
            ("anisotropy", |m| m.anisotropy = 0.5),
            ("sheen", |m| m.sheen_color = [0.25; 3]),
            ("clearcoat", |m| m.clearcoat = 0.25),
            ("iridescence", |m| m.iridescence = 0.5),
            ("emissive", |m| m.emissive = [0.25; 3]),
            ("ior-sentinel", |m| m.ior = 0.),
        ];
        for (label, edit) in edits {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            count += reject(&invalid(label), &bad, &[r], unsupported.clone(), w);
        }
        for label in [
            "base-texture",
            "normal-texture",
            "mr-texture",
            "ao-texture",
            "emissive-texture",
            "matcap-texture",
        ] {
            let mut bad = base.clone();
            let tex = Some(Arc::new(source.clone()));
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
            count += reject(&invalid(label), &bad, &[r], unsupported.clone(), w);
        }
        let mut bad = base.clone();
        bad.draws[index].selected = true;
        count += reject("invalid-selected", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        bad.draws[index].shadows.cast = true;
        count += reject("invalid-caster", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_lines(verts[..2].to_vec(), vec![0, 1]).unwrap());
        count += reject("invalid-lines", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_points(verts[..1].to_vec(), vec![0]).unwrap());
        count += reject("invalid-points", &bad, &[r], unsupported.clone(), w);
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
        count += reject("invalid-morph", &bad, &[r], unsupported.clone(), w);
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
        count += reject("invalid-skin", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        bad.draws[index]
            .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
            .unwrap();
        count += reject("invalid-reflected", &bad, &[r], unsupported.clone(), w);
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[0].material).shading_model = ShadingModel::Standard;
        count += reject(
            "invalid-hidden-standard",
            &bad,
            &[r, CpuDrawDiffuseRoughness { draw_index: 0, ..r }],
            E::UnsupportedSurface { draw_index: 0 },
            w,
        );
        let mut bad = base.clone();
        bad.draws[index].normal = Mat4::from_scale(Vec3::new(2., 1., 1.));
        count += reject(
            "invalid-normal-transform",
            &bad,
            &[r],
            E::Frame(FrameError::Transform(bad.draws[index].node)),
            w,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).roughness = f32::NAN;
        let err = bad.validate().unwrap_err();
        if let FrameError::InvalidMaterial(issue) = &err {
            assert_eq!(issue.field, "roughness");
            assert_eq!(issue.value.to_bits(), f32::NAN.to_bits());
        } else {
            panic!("wrong ordinary validation: {err:?}");
        }
        count += reject("invalid-material-roughness", &bad, &[r], E::Frame(err), w);
        let mut bad = Frame::new(base.view_projection, base.eye);
        bad.draws = base.draws.clone();
        bad.layer_mask = base.layer_mask;
        bad.post_process = base.post_process;
        bad.lights = base.lights.clone();
        bad.ambient = base.ambient;
        bad.sun = base.sun;
        count += reject(
            "invalid-combined-camera",
            &bad,
            &[r],
            E::UnsupportedFrame,
            w,
        );
        let mut bad = base.clone();
        bad.apply_subpixel_jitter([0.125, 0.]).unwrap();
        count += reject("invalid-jitter", &bad, &[r], E::UnsupportedFrame, w);
        let frames: [FrameEdit; 14] = [
            ("tonemap", |f| {
                f.post_process.tone_map = ToneMapMode::Reinhard
            }),
            ("exposure", |f| f.post_process.exposure = 2.),
            ("bloom", |f| f.post_process.bloom_enabled = true),
            ("fxaa", |f| f.post_process.fxaa_enabled = true),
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
            ("ibl", |f| {
                f.environment = Some(IblData::procedural_studio(1.))
            }),
            ("point", |f| {
                f.lights.points.push(PointLight {
                    position: Vec3::Z,
                    color: [1.; 3],
                    intensity: 1.,
                    range: 5.,
                })
            }),
            ("fog", |f| {
                f.lights.fog = Fog::Exp2 {
                    color: [0.25; 3],
                    density: 0.5,
                }
            }),
            ("too-many-lights", |f| {
                for _ in 0..4 {
                    f.lights.directionals.push(DirectionalLight {
                        direction: Vec3::Z,
                        color: [1.; 3],
                        intensity: 1.,
                    })
                }
            }),
            ("radiance-overflow", |f| {
                f.lights.directionals[0].intensity = f32::MAX;
                f.lights.directionals[0].color = [2.; 3];
            }),
            ("sun-over-limit", |f| {
                f.sun.color = [65.; 3];
                f.lights.sun = Some(f.sun);
            }),
            ("radiance-over-limit", |f| {
                f.lights.directionals[0].intensity = 65.
            }),
        ];
        for (label, edit) in frames {
            let mut bad = base.clone();
            edit(&mut bad);
            count += reject(&invalid(label), &bad, &[r], E::UnsupportedFrame, w);
        }
        let mut bad = base.clone();
        bad.eye.x = f32::NAN;
        count += reject(
            "invalid-camera",
            &bad,
            &[r],
            E::Frame(FrameError::InvalidCamera),
            w,
        );
        count += reject(
            "invalid-camera-precedence",
            &bad,
            &[CpuDrawDiffuseRoughness {
                roughness: f32::NAN,
                ..r
            }],
            E::Frame(FrameError::InvalidCamera),
            w,
        );
        let mut t = render(base, &initial, w);
        assert_eq!(
            t.render_with_diffuse_roughness(
                base,
                &[
                    r,
                    CpuDrawDiffuseRoughness {
                        draw_index: usize::MAX,
                        ..r
                    }
                ],
                w
            )
            .unwrap_err(),
            E::InvalidDraw {
                draw_index: usize::MAX
            }
        );
        s::exact(&t, &initial_result);
        s::record("invalid-later-nonuniform", w, &t);
        println!(
            "R91_DIFFUSE_ROUGHNESS_DENIAL case=invalid-later-nonuniform workers={w} typed=exact atomic=exact"
        );
        count += 1;
        assert_eq!(count, 81);
    }
    println!(
        "R91_DIFFUSE_ROUGHNESS_DESIRED_TERMINAL cases=36 changed=31 neutral=5 controls=4 denials=81 raw_buffers=484"
    );
}

//! Explicit indirect AO for selected static native draws, complete typed atomic controls.
mod r92_ibl_occlusion_support;
use r92_ibl_occlusion_support as s;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuIblOcclusionError as E, DirectionalLight,
    EnvironmentLighting, EnvironmentMap, Fog, Frame, FrameError, HemisphereLight, IblData,
    Material, PointLight, ShadingModel, SkinPalette, SoftwareFramebuffer, Texture, TextureFilter,
    ToneMapMode,
};
type MaterialEdit = (&'static str, fn(&mut Material));
type FrameEdit = (&'static str, fn(&mut Frame));
fn render(f: &Frame, ordinals: &[usize], w: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.render_with_ibl_occlusion(f, ordinals, w).unwrap();
    t
}
fn save(n: &str, w: usize, t: &SoftwareFramebuffer) {
    s::record(n, w, t);
    println!("R92_IBL_OCCLUSION_DESIRED case={n} workers={w} attachments=exact");
}
fn reject(n: &str, f: &Frame, ordinals: &[usize], error: E, w: usize) -> usize {
    if let E::Frame(e) = &error {
        assert_eq!(&f.validate().unwrap_err(), e);
    } else {
        f.validate().unwrap();
    }
    let mut t = s::sentinel();
    assert_eq!(
        t.render_with_ibl_occlusion(f, ordinals, w).unwrap_err(),
        error
    );
    s::unchanged(&t);
    s::record(n, w, &t);
    println!("R92_IBL_OCCLUSION_DENIAL case={n} workers={w} typed=exact atomic=exact");
    1
}
fn bad(n: &str) -> String {
    format!("invalid-{n}")
}
fn frame_denial(n: &str, f: &Frame, ordinals: &[usize], w: usize) -> usize {
    reject(n, f, ordinals, E::Frame(f.validate().unwrap_err()), w)
}

#[test]
fn r92_desired_ibl_occlusion_and_atomic_admission() {
    for w in [1, 4] {
        let initial = s::chart("diffuse-chart");
        let base = &initial.frame;
        let index = 1;
        let first = render(base, &initial.ordinals, w);
        let mut changed = 0;
        let mut count = 0;
        for case in s::CASES {
            let c = s::chart(case);
            let source = c.frame.draws[index]
                .material
                .occlusion_texture
                .as_ref()
                .unwrap()
                .clone();
            let original = c.frame.draws[index].material.clone();
            let old = s::ordinary(&c.frame, w);
            let actual = render(&c.frame, &c.ordinals, w);
            let after = c.frame.draws[index]
                .material
                .occlusion_texture
                .as_ref()
                .unwrap();
            assert!(
                Arc::ptr_eq(&original, &c.frame.draws[index].material)
                    && Arc::ptr_eq(&source, after)
            );
            assert_eq!(source.rgba(), after.rgba());
            assert_eq!(source.rgba().as_ptr(), after.rgba().as_ptr());
            assert_eq!(
                [source.width(), source.height()],
                [after.width(), after.height()]
            );
            assert_eq!(source.color_space(), after.color_space());
            assert_eq!(source.filter(), after.filter());
            assert_eq!(source.uses_secondary_uv(), after.uses_secondary_uv());
            assert_eq!(source.address_modes(), after.address_modes());
            assert_eq!(source.mip_levels(), after.mip_levels());
            s::check(&old, case, false);
            s::check(&actual, case, true);
            s::exact_depth(&old, &actual);
            s::exact(&actual, &render(&c.frame, &c.ordinals, 1));
            if !s::perspective(case) {
                s::exact(&actual, &s::ordinary(&s::baked(case), w));
            }
            if let Some(f) = s::physical_baked(case) {
                s::exact(&actual, &s::ordinary(&f, w));
            }
            let diff = actual.pixels() != old.pixels();
            assert_eq!(diff, s::changed(case));
            changed += usize::from(diff);
            if matches!(case, "decoys" | "budget") {
                s::exact(&actual, &first);
            }
            if case == "diffuse-quarter" {
                assert_eq!(actual.pixels()[24 * 64 + 12], [145, 69, 15, 255]);
            }
            if case == "spec-grazing-smooth" {
                assert_eq!(actual.pixels()[24 * 64 + 12], [63, 76, 79, 255]);
            }
            if case == "diffuse-chart" {
                assert_eq!(
                    c.frame
                        .pick_pixel([12, 24], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
            }
            save(&format!("desired-{case}"), w, &actual);
        }
        assert_eq!(changed, 24);
        let t = render(base, &[], w);
        s::exact(&t, &s::ordinary(base, w));
        save("desired-empty", w, &t);
        let f = s::no_ibl();
        let mut t = render(base, &initial.ordinals, w);
        t.render_with_ibl_occlusion(&f, &[], w).unwrap();
        s::exact(&t, &s::ordinary(&f, w));
        save("desired-reuse-no-ibl", w, &t);
        for (n, workers) in [
            ("desired-workers-zero", 0),
            ("desired-workers-max", usize::MAX),
        ] {
            let t = render(base, &initial.ordinals, workers);
            s::exact(&t, &first);
            save(n, w, &t);
        }
        count += reject(
            "invalid-ordinal",
            base,
            &[usize::MAX],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            w,
        );
        count += reject(
            "invalid-duplicate",
            base,
            &[index, index],
            E::DuplicateDraw { draw_index: index },
            w,
        );
        count += reject(
            "invalid-budget",
            base,
            &[index; 257],
            E::TooManyDraws { count: 257 },
            w,
        );
        let source = s::texture("diffuse-chart");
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
        let mut f = base.clone();
        Arc::make_mut(&mut f.draws[index].material).occlusion_texture = None;
        count += reject(
            "invalid-no-source",
            &f,
            &[index],
            E::UnsupportedSource { draw_index: index },
            w,
        );
        for (n, tex) in [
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
            let mut f = base.clone();
            Arc::make_mut(&mut f.draws[index].material).occlusion_texture = Some(Arc::new(tex));
            count += reject(
                &bad(n),
                &f,
                &[index],
                E::UnsupportedSource { draw_index: index },
                w,
            );
        }
        let mut f = base.clone();
        Arc::make_mut(&mut f.draws[0].material).occlusion_texture =
            Some(Arc::new(source.clone().with_color_space(ColorSpace::Srgb)));
        count += reject(
            "invalid-hidden-source",
            &f,
            &[index, 0],
            E::UnsupportedSource { draw_index: 0 },
            w,
        );
        let mut f = base.clone();
        let mat = Arc::make_mut(&mut f.draws[index].material);
        mat.occlusion_strength = 0.;
        mat.occlusion_texture = Some(Arc::new(source.clone().with_color_space(ColorSpace::Srgb)));
        count += reject(
            "invalid-zero-strength-source",
            &f,
            &[index],
            E::UnsupportedSource { draw_index: index },
            w,
        );
        let mut f = s::chart("spec-front-smooth").frame;
        Arc::make_mut(&mut f.draws[index].material).occlusion_texture =
            Some(Arc::new(source.clone().with_color_space(ColorSpace::Srgb)));
        count += reject(
            "invalid-metal-source",
            &f,
            &[index],
            E::UnsupportedSource { draw_index: index },
            w,
        );
        let mut f = base.clone();
        Arc::make_mut(&mut f.draws[index].material).occlusion_texture =
            Some(Arc::new(source.clone().with_secondary_uv(true)));
        let err = f.validate().unwrap_err();
        assert!(matches!(&err,FrameError::InvalidMaterial(issue) if issue.field=="secondary_uv"));
        count += reject("invalid-missing-complement", &f, &[index], E::Frame(err), w);
        for (n, value, rotation) in [
            ("transform-nan", f32::NAN, true),
            ("transform-inf", f32::INFINITY, false),
        ] {
            let mut f = base.clone();
            let m = Arc::make_mut(&mut f.draws[index].material);
            if rotation {
                m.occlusion_uv.rotation = value;
            } else {
                m.occlusion_uv.offset[0] = value;
            }
            count += frame_denial(&bad(n), &f, &[index], w);
        }
        for (n, scale) in [
            ("transform-scale-bound", true),
            ("transform-offset-bound", false),
        ] {
            let mut f = base.clone();
            let m = Arc::make_mut(&mut f.draws[index].material);
            if scale {
                m.occlusion_uv.scale[0] = f32::MAX;
            } else {
                m.occlusion_uv.offset[0] = f32::MAX;
            }
            count += reject(
                &bad(n),
                &f,
                &[index],
                E::InvalidTransform { draw_index: index },
                w,
            );
        }
        let mut f = base.clone();
        let m = &f.draws[index].mesh;
        let mut v = m.vertices().to_vec();
        for a in &mut v {
            a.uv = [f32::MAX, 0.25];
        }
        f.draws[index].mesh = Arc::new(MeshData::from_vertices(v, m.indices().to_vec()).unwrap());
        count += reject(
            "invalid-primary-domain",
            &f,
            &[index],
            E::InvalidTransform { draw_index: index },
            w,
        );
        let mut f = s::chart("complementary").frame;
        Arc::make_mut(&mut f.draws[index].mesh)
            .set_uv1(Some(vec![[f32::MAX, 0.25]; 4]))
            .unwrap();
        count += reject(
            "invalid-complement-domain",
            &f,
            &[index],
            E::InvalidTransform { draw_index: index },
            w,
        );
        let mut f = s::chart("retained-complement").frame;
        Arc::make_mut(&mut f.draws[index].mesh)
            .set_source_uv0(Some(vec![[f32::MAX, 0.25]; 4]))
            .unwrap();
        count += reject(
            "invalid-retained-domain",
            &f,
            &[index],
            E::InvalidTransform { draw_index: index },
            w,
        );
        let unsupported = E::UnsupportedSurface { draw_index: index };
        let edits: [MaterialEdit; 17] = [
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
            ("ior-sentinel", |m| m.ior = 0.),
            ("emission-over-limit", |m| {
                m.emissive = [2.; 3];
                m.emissive_strength = 64.;
            }),
        ];
        for (n, edit) in edits {
            let mut f = base.clone();
            edit(Arc::make_mut(&mut f.draws[index].material));
            count += reject(&bad(n), &f, &[index], unsupported.clone(), w);
        }
        for n in [
            "base-texture",
            "normal-texture",
            "mr-texture",
            "emissive-texture",
            "matcap-texture",
        ] {
            let mut f = base.clone();
            let mat = Arc::make_mut(&mut f.draws[index].material);
            let tex = Some(Arc::new(source.clone()));
            match n {
                "base-texture" => mat.texture = tex,
                "normal-texture" => mat.normal_texture = tex,
                "mr-texture" => mat.metallic_roughness_texture = tex,
                "emissive-texture" => mat.emissive_texture = tex,
                "matcap-texture" => mat.matcap_texture = tex,
                _ => unreachable!(),
            }
            count += reject(&bad(n), &f, &[index], unsupported.clone(), w);
        }
        let mut f = base.clone();
        f.draws[index].selected = true;
        count += reject("invalid-selected", &f, &[index], unsupported.clone(), w);
        let mut f = base.clone();
        f.draws[index].shadows.cast = true;
        count += reject("invalid-caster", &f, &[index], unsupported.clone(), w);
        let mut f = base.clone();
        let v = f.draws[index].mesh.vertices();
        f.draws[index].mesh = Arc::new(MeshData::from_lines(v[..2].to_vec(), vec![0, 1]).unwrap());
        count += reject("invalid-lines", &f, &[index], unsupported.clone(), w);
        let mut f = base.clone();
        let v = f.draws[index].mesh.vertices();
        f.draws[index].mesh = Arc::new(MeshData::from_points(v[..1].to_vec(), vec![0]).unwrap());
        count += reject("invalid-points", &f, &[index], unsupported.clone(), w);
        let mut f = base.clone();
        let n = f.draws[index].mesh.vertices().len();
        f.draws[index].mesh = Arc::new(
            (*f.draws[index].mesh)
                .clone()
                .with_morph_targets(vec![MorphTarget {
                    position_deltas: vec![[0.125, 0., 0.]; n],
                    ..Default::default()
                }])
                .unwrap(),
        );
        f.draws[index].morph_weights = vec![0.5];
        count += reject("invalid-morph", &f, &[index], unsupported.clone(), w);
        let mut f = base.clone();
        let n = f.draws[index].mesh.vertices().len();
        f.draws[index].mesh = Arc::new(
            (*f.draws[index].mesh)
                .clone()
                .with_skinning(vec![[0; 4]; n], vec![[1., 0., 0., 0.]; n])
                .unwrap(),
        );
        f.draws[index].skin_index = Some(0);
        f.skin_palettes.push(SkinPalette::new(vec![Mat4::IDENTITY]));
        count += reject("invalid-skin", &f, &[index], unsupported.clone(), w);
        let mut f = base.clone();
        f.draws[index]
            .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
            .unwrap();
        count += reject("invalid-reflected", &f, &[index], unsupported.clone(), w);
        for (n, color) in [
            ("vertex-alpha", [1., 1., 1., 0.75]),
            ("vertex-color", [2., 1., 1., 1.]),
        ] {
            let mut f = base.clone();
            Arc::make_mut(&mut f.draws[index].mesh)
                .set_colors(Some(vec![color; 4]))
                .unwrap();
            count += reject(&bad(n), &f, &[index], unsupported.clone(), w);
        }
        let mut f = base.clone();
        Arc::make_mut(&mut f.draws[0].material).unlit = true;
        count += reject(
            "invalid-hidden-surface",
            &f,
            &[index, 0],
            E::UnsupportedSurface { draw_index: 0 },
            w,
        );
        let mut f = base.clone();
        f.draws[index].normal = Mat4::from_scale(Vec3::new(2., 1., 1.));
        count += frame_denial("invalid-normal-transform", &f, &[index], w);
        let mut f = base.clone();
        Arc::make_mut(&mut f.draws[index].material).occlusion_strength = f32::NAN;
        let err = f.validate().unwrap_err();
        assert!(
            matches!(&err,FrameError::InvalidMaterial(issue)if issue.field=="occlusion_strength"&&issue.value.to_bits()==f32::NAN.to_bits())
        );
        count += reject("invalid-strength", &f, &[index], E::Frame(err), w);
        let mut f = base.clone();
        Arc::make_mut(&mut f.draws[0].material).occlusion_strength = -0.25;
        count += frame_denial("invalid-hidden-strength", &f, &[index], w);
        let mut f = Frame::new(base.view_projection, base.eye);
        f.draws = base.draws.clone();
        f.layer_mask = base.layer_mask;
        f.post_process = base.post_process;
        f.lights = base.lights.clone();
        f.environment = base.environment.clone();
        f.ambient = base.ambient;
        f.sun = base.sun;
        f.csm = None;
        count += reject(
            "invalid-combined-camera",
            &f,
            &[index],
            E::UnsupportedFrame,
            w,
        );
        let mut f = base.clone();
        f.apply_subpixel_jitter([0.125, 0.]).unwrap();
        count += reject("invalid-jitter", &f, &[index], E::UnsupportedFrame, w);
        let frames: [FrameEdit; 19] = [
            ("no-ibl", |f| f.environment = None),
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
                for _ in 0..5 {
                    f.lights.directionals.push(DirectionalLight {
                        direction: Vec3::Z,
                        color: [1.; 3],
                        intensity: 1.,
                    });
                }
            }),
            ("sun-over-limit", |f| {
                f.sun.color = [65.; 3];
                f.lights.sun = Some(f.sun);
            }),
            ("radiance-over-limit", |f| {
                f.lights.directionals.push(DirectionalLight {
                    direction: Vec3::Z,
                    color: [1.; 3],
                    intensity: 65.,
                })
            }),
            ("radiance-overflow", |f| {
                f.lights.directionals.push(DirectionalLight {
                    direction: Vec3::Z,
                    color: [2.; 3],
                    intensity: f32::MAX,
                })
            }),
            ("ibl-intensity", |f| {
                f.environment.as_mut().unwrap().intensity = 65.
            }),
            ("ibl-map-range", |f| {
                f.environment.as_mut().unwrap().map = EnvironmentMap::ProceduralSky {
                    zenith: [65.; 3],
                    horizon: [0.; 3],
                    ground: [0.; 3],
                }
            }),
            ("ibl-sh-range", |f| {
                f.environment.as_mut().unwrap().sh9.sh_coefficients[2] = [-65.; 3]
            }),
            ("ibl-product-range", |f| {
                let e = f.environment.as_mut().unwrap();
                e.intensity = 64.;
                e.map = EnvironmentMap::ProceduralSky {
                    zenith: [2.; 3],
                    horizon: [2.; 3],
                    ground: [2.; 3],
                };
            }),
            ("hdr-range", |f| {
                f.environment.as_mut().unwrap().map = EnvironmentMap::EquirectangularHdr {
                    width: 2,
                    height: 2,
                    data: vec![65.; 12].into(),
                }
            }),
        ];
        for (n, e) in frames {
            let mut f = base.clone();
            e(&mut f);
            count += reject(&bad(n), &f, &[index], E::UnsupportedFrame, w);
        }
        let mut f = base.clone();
        f.environment.as_mut().unwrap().map = EnvironmentMap::EquirectangularHdr {
            width: 1025,
            height: 1024,
            data: vec![0.; 1025 * 1024 * 3].into(),
        };
        count += reject("invalid-hdr-budget", &f, &[index], E::UnsupportedFrame, w);
        let mut f = base.clone();
        f.environment = Some(IblData::procedural_studio(f32::NAN));
        count += frame_denial("invalid-ibl-nan", &f, &[index], w);
        let mut f = base.clone();
        f.eye.x = f32::NAN;
        count += reject(
            "invalid-camera",
            &f,
            &[index],
            E::Frame(FrameError::InvalidCamera),
            w,
        );
        count += reject(
            "invalid-camera-precedence",
            &f,
            &[usize::MAX],
            E::Frame(FrameError::InvalidCamera),
            w,
        );
        let mut t = render(base, &initial.ordinals, w);
        assert_eq!(
            t.render_with_ibl_occlusion(base, &[index, usize::MAX], w)
                .unwrap_err(),
            E::InvalidDraw {
                draw_index: usize::MAX
            }
        );
        s::exact(&t, &first);
        s::record("invalid-later-nonuniform", w, &t);
        println!(
            "R92_IBL_OCCLUSION_DENIAL case=invalid-later-nonuniform workers={w} typed=exact atomic=exact"
        );
        count += 1;
        assert_eq!(count, 82);
    }
    println!(
        "R92_IBL_OCCLUSION_DESIRED_TERMINAL cases=34 changed=24 neutral=10 controls=4 denials=82 raw_buffers=480"
    );
}

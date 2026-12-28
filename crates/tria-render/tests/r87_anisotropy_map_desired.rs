//! Desired borrowed anisotropy orientation/strength maps and atomic admission.
mod r87_anisotropy_map_support;
use r87_anisotropy_map_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuAnisotropyMapError, CpuAnisotropyMapUv,
    CpuDrawAnisotropyMap, CustomShaderSource, DebugLineBatch, EnvironmentLighting, Fog, Frame,
    FrameError, HemisphereLight, IblData, Material, PointLight, ShadingModel, SkinPalette,
    SoftwareFramebuffer, Store, Texture, TextureFilter, TextureTransform, ToneMapMode,
};
fn binding(source: &Texture, r: s::Request) -> CpuDrawAnisotropyMap<'_> {
    CpuDrawAnisotropyMap {
        draw_index: r.index,
        source,
        uv: if r.complementary {
            CpuAnisotropyMapUv::Complementary
        } else {
            CpuAnisotropyMapUv::Primary
        },
        transform: r.transform,
    }
}
fn requests(c: &s::Chart) -> Vec<CpuDrawAnisotropyMap<'_>> {
    c.requests.iter().map(|&r| binding(&c.source, r)).collect()
}
fn render(f: &Frame, requests: &[CpuDrawAnisotropyMap<'_>], workers: usize) -> SoftwareFramebuffer {
    let mut t = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    t.render_with_anisotropy_maps(f, requests, workers).unwrap();
    t
}
fn saved(label: &str, w: usize, t: &SoftwareFramebuffer) {
    s::record(label, w, t);
    println!("R87_ANISOTROPY_DESIRED case={label} workers={w} attachments=exact");
}
fn reject(
    name: &str,
    f: &Frame,
    r: &[CpuDrawAnisotropyMap<'_>],
    want: CpuAnisotropyMapError,
    w: usize,
) {
    if let CpuAnisotropyMapError::Frame(e) = &want {
        assert_eq!(&f.validate().unwrap_err(), e);
    } else {
        f.validate().unwrap();
    }
    let mut t = s::sentinel();
    assert_eq!(
        t.render_with_anisotropy_maps(f, r, w).unwrap_err(),
        want,
        "{name}"
    );
    s::unchanged(&t);
    saved(name, w, &t);
    println!("R87_ANISOTROPY_DENIAL case={name} workers={w} typed=exact atomic=exact");
}
type MaterialEdit = (&'static str, fn(&mut Material));
type FrameEdit = (&'static str, fn(&mut Frame));
#[test]
fn r87_desired_anisotropy_maps_and_atomic_admission() {
    use CpuAnisotropyMapError as E;
    use CpuAnisotropyMapUv as U;
    for worker in [1, 4] {
        let pattern = s::chart(Case::Pattern);
        let rr = requests(&pattern);
        let expected = render(&pattern.frame, &rr, worker);
        for case in s::CASES {
            let c = s::chart(case);
            let req = requests(&c);
            let source = c.source.clone();
            let old = s::ordinary(&c.frame, worker);
            let actual = render(&c.frame, &req, worker);
            s::check(&old, case, false);
            s::check(&actual, case, true);
            s::exact_depth(&actual, &old);
            assert_eq!(source.rgba(), c.source.rgba());
            assert_eq!(source.rgba().as_ptr(), c.source.rgba().as_ptr());
            assert_eq!(
                [source.width(), source.height()],
                [c.source.width(), c.source.height()]
            );
            assert_eq!(source.color_space(), c.source.color_space());
            assert_eq!(source.filter(), c.source.filter());
            assert_eq!(source.address_modes(), c.source.address_modes());
            assert_eq!(source.uses_secondary_uv(), c.source.uses_secondary_uv());
            assert_eq!(source.mip_levels(), c.source.mip_levels());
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
                Case::AlphaDecoy | Case::Antipodal | Case::SourceView | Case::Budget
            ) {
                s::exact(&actual, &expected);
            }
            let paired = match case {
                Case::RetainedComplement => Some(Case::Complementary),
                Case::PerspectiveComplement => Some(Case::Perspective),
                Case::ModelQuarter => Some(Case::TurnQuarter),
                Case::ZeroBlue => Some(Case::ZeroAuthored),
                _ => None,
            };
            if let Some(p) = paired {
                let q = s::chart(p);
                s::exact(&actual, &render(&q.frame, &requests(&q), worker));
            }
            if case == Case::Pattern {
                assert_eq!(actual.pixels()[24 * 64 + 12], [152, 114, 85, 255]);
                assert_eq!(actual.pixels()[24 * 64 + 20], [74, 56, 41, 255]);
                s::exact(&actual, &render(&c.frame, &[req[1], req[0]], worker));
                assert_eq!(
                    c.frame
                        .pick_pixel([12, 24], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
            }
            saved(&format!("desired-{}", s::name(case)), worker, &actual);
        }
        let empty = render(&pattern.frame, &[], worker);
        s::exact(&empty, &s::ordinary(&pattern.frame, worker));
        saved("desired-empty", worker, &empty);
        let clamped = render(
            &pattern.frame,
            &rr,
            if worker == 1 { 0 } else { usize::MAX },
        );
        s::exact(&clamped, &expected);
        saved("desired-worker-clamp", worker, &clamped);
        // Alternate real previous mapped sheen, new anisotropy, empty ordinary
        // and previous mapped sheen on the same target to catch sticky sidecars.
        let mut cloth = s::chart(Case::ZeroAuthored).frame;
        for d in &mut cloth.draws {
            let m = Arc::make_mut(&mut d.material);
            m.base_color = [0., 0., 0., 1.];
            m.metallic = 0.;
            m.specular = 0.;
            m.sheen_color = [1.; 3];
            m.sheen_roughness = 0.5;
        }
        let cloth_req = tria_render::CpuDrawSheenMaps {
            draw_index: 1,
            roughness: Some(tria_render::CpuSheenMap {
                source: &pattern.source,
                uv: tria_render::CpuSheenMapUv::Primary,
                transform: TextureTransform::default(),
            }),
            color: None,
        };
        let mut old_cloth = s::sentinel();
        old_cloth
            .render_with_sheen_maps(&cloth, &[cloth_req], worker)
            .unwrap();
        let mut reuse = s::sentinel();
        reuse
            .render_with_sheen_maps(&cloth, &[cloth_req], worker)
            .unwrap();
        s::exact(&reuse, &old_cloth);
        reuse
            .render_with_anisotropy_maps(&pattern.frame, &rr, worker)
            .unwrap();
        s::exact(&reuse, &expected);
        reuse.render_with_workers(&pattern.frame, worker).unwrap();
        s::exact(&reuse, &empty);
        reuse
            .render_with_sheen_maps(&cloth, &[cloth_req], worker)
            .unwrap();
        s::exact(&reuse, &old_cloth);
        reuse
            .render_with_anisotropy_maps(&pattern.frame, &rr, worker)
            .unwrap();
        s::exact(&reuse, &expected);
        saved("desired-alternating-prior-sheen", worker, &reuse);
        // Each rejected call must leave the full sentinel color and depth words.
        let f = &pattern.frame;
        let r = rr[0];
        let index = r.draw_index;
        let unsupported = E::UnsupportedSurface { draw_index: index };
        let basis = E::InvalidTangentBasis { draw_index: index };
        let invalid = CpuDrawAnisotropyMap {
            draw_index: usize::MAX,
            ..r
        };
        let mut budget = s::chart(Case::Budget);
        budget.frame.draws.push(budget.frame.draws[0].clone());
        let mut many = requests(&budget);
        many.push(CpuDrawAnisotropyMap {
            draw_index: 256,
            ..r
        });
        reject(
            "invalid-over-budget",
            &budget.frame,
            &many,
            E::TooManyDraws { count: 257 },
            worker,
        );
        reject(
            "invalid-ordinal",
            f,
            &[invalid],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        reject(
            "invalid-duplicate",
            f,
            &[r, r],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        reject(
            "invalid-valid-then-ordinal",
            f,
            &[r, invalid],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        let srgb = pattern.source.clone().with_color_space(ColorSpace::Srgb);
        reject(
            "invalid-second-source",
            f,
            &[
                r,
                CpuDrawAnisotropyMap {
                    draw_index: 2,
                    source: &srgb,
                    ..r
                },
            ],
            E::UnsupportedSource { draw_index: 2 },
            worker,
        );
        let edits: [MaterialEdit; 15] = [
            ("invalid-double-sided", |m| m.double_sided = true),
            ("invalid-legacy-unlit", |m| m.unlit = true),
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
            ("invalid-alpha", |m| m.base_color[3] = 0.5),
            ("invalid-transmission", |m| m.transmission = 0.5),
            ("invalid-iridescence", |m| m.iridescence = 0.5),
            ("invalid-coat", |m| m.clearcoat = 0.25),
            ("invalid-sheen", |m| m.sheen_color = [0.25; 3]),
            ("invalid-emission", |m| m.emissive = [0.25; 3]),
        ];
        for (label, edit) in edits {
            let mut b = f.clone();
            edit(Arc::make_mut(&mut b.draws[index].material));
            reject(label, &b, &[r], unsupported.clone(), worker);
        }
        let mut b = f.clone();
        let mut shaders = Store::default();
        let h = shaders.insert(CustomShaderSource::new(
            "R87 excluded",
            "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
        ));
        assert!(
            b.custom_shaders
                .insert(h, shaders.get(h).unwrap().clone())
                .is_none()
        );
        Arc::make_mut(&mut b.draws[index].material).shading_model = ShadingModel::CustomShader(h);
        reject(
            "invalid-authored-custom",
            &b,
            &[r],
            unsupported.clone(),
            worker,
        );
        for label in [
            "invalid-base-map",
            "invalid-normal-map",
            "invalid-mr-map",
            "invalid-ao-map",
            "invalid-emission-map",
            "invalid-matcap-map",
        ] {
            let mut b = f.clone();
            let m = Arc::make_mut(&mut b.draws[index].material);
            let src = Some(Arc::new(pattern.source.clone()));
            match label {
                "invalid-base-map" => m.texture = src,
                "invalid-normal-map" => m.normal_texture = src,
                "invalid-mr-map" => m.metallic_roughness_texture = src,
                "invalid-ao-map" => m.occlusion_texture = src,
                "invalid-emission-map" => m.emissive_texture = src,
                "invalid-matcap-map" => m.matcap_texture = src,
                _ => unreachable!(),
            }
            reject(label, &b, &[r], unsupported.clone(), worker);
        }
        let mut b = f.clone();
        b.draws[index].selected = true;
        reject("invalid-selected", &b, &[r], unsupported.clone(), worker);
        let mut b = f.clone();
        b.draws[index].shadows.cast = true;
        reject("invalid-caster", &b, &[r], unsupported.clone(), worker);
        let mut b = f.clone();
        let v = b.draws[index].mesh.vertices();
        b.draws[index].mesh = Arc::new(MeshData::from_lines(v[..2].to_vec(), vec![0, 1]).unwrap());
        reject("invalid-line", &b, &[r], unsupported.clone(), worker);
        let mut b = f.clone();
        let v = b.draws[index].mesh.vertices();
        b.draws[index].mesh = Arc::new(MeshData::from_points(v[..1].to_vec(), vec![0]).unwrap());
        reject("invalid-point", &b, &[r], unsupported.clone(), worker);
        let mut b = f.clone();
        let n = b.draws[index].mesh.vertices().len();
        b.draws[index].mesh = Arc::new(
            (*b.draws[index].mesh)
                .clone()
                .with_morph_targets(vec![MorphTarget {
                    position_deltas: vec![[0.125, 0., 0.]; n],
                    ..Default::default()
                }])
                .unwrap(),
        );
        b.draws[index].morph_weights = vec![0.5];
        reject("invalid-morph", &b, &[r], unsupported.clone(), worker);
        let mut b = f.clone();
        let n = b.draws[index].mesh.vertices().len();
        b.draws[index].mesh = Arc::new(
            (*b.draws[index].mesh)
                .clone()
                .with_skinning(vec![[0; 4]; n], vec![[1., 0., 0., 0.]; n])
                .unwrap(),
        );
        b.draws[index].skin_index = Some(0);
        b.skin_palettes.push(SkinPalette::new(vec![Mat4::IDENTITY]));
        reject("invalid-skin", &b, &[r], unsupported.clone(), worker);
        let mut b = f.clone();
        b.draws[index]
            .set_model(Mat4::from_scale(Vec3::new(-1., 1., 1.)))
            .unwrap();
        reject("invalid-reflection", &b, &[r], unsupported.clone(), worker);
        let mut b = f.clone();
        b.draws[index].normal = Mat4::from_scale(Vec3::new(2., 1., 1.));
        reject(
            "invalid-normal-matrix",
            &b,
            &[r],
            E::Frame(FrameError::Transform(b.draws[index].node)),
            worker,
        );
        let mut b = f.clone();
        Arc::make_mut(&mut b.draws[0].material).unlit = true;
        reject(
            "invalid-hidden-surface",
            &b,
            &[r, CpuDrawAnisotropyMap { draw_index: 0, ..r }],
            E::UnsupportedSurface { draw_index: 0 },
            worker,
        );

        for (label, tangents) in [
            ("invalid-missing-tangent", None),
            ("invalid-zero-tangent", Some(vec![[0., 0., 0., 1.]; 4])),
            ("invalid-parallel-tangent", Some(vec![[0., 0., 1., 1.]; 4])),
            ("invalid-zero-hand", Some(vec![[1., 0., 0., 0.]; 4])),
            ("invalid-nonunit-hand", Some(vec![[1., 0., 0., 0.5]; 4])),
            (
                "invalid-mixed-hand",
                Some(vec![
                    [1., 0., 0., 1.],
                    [1., 0., 0., -1.],
                    [1., 0., 0., 1.],
                    [1., 0., 0., 1.],
                ]),
            ),
            (
                "invalid-tangent-domain",
                Some(vec![[f32::MAX, 0., 0., 1.]; 4]),
            ),
        ] {
            let mut b = f.clone();
            Arc::make_mut(&mut b.draws[index].mesh)
                .set_tangents(tangents)
                .unwrap();
            reject(label, &b, &[r], basis.clone(), worker);
        }
        let mut b = f.clone();
        Arc::make_mut(&mut b.draws[0].mesh)
            .set_tangents(None)
            .unwrap();
        reject(
            "invalid-hidden-tangent",
            &b,
            &[r, CpuDrawAnisotropyMap { draw_index: 0, ..r }],
            E::InvalidTangentBasis { draw_index: 0 },
            worker,
        );
        let mut b = s::chart(Case::ZeroAuthored).frame;
        Arc::make_mut(&mut b.draws[index].mesh)
            .set_tangents(None)
            .unwrap();
        reject(
            "invalid-zero-strength-tangent",
            &b,
            &[r],
            basis.clone(),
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
            ("invalid-srgb-source", srgb.clone()),
            (
                "invalid-filter",
                pattern.source.clone().with_filter(TextureFilter::Linear),
            ),
            ("invalid-stored-mips", pattern.source.clone().with_mipmaps()),
            (
                "invalid-active-linear-mip",
                pattern
                    .source
                    .clone()
                    .with_filter(TextureFilter::Linear)
                    .with_cpu_mip_sampling(true),
            ),
            (
                "invalid-active-nearest-mip",
                pattern.source.clone().with_cpu_nearest_mip_sampling(true),
            ),
            ("invalid-compressed", compressed),
        ] {
            reject(
                label,
                f,
                &[CpuDrawAnisotropyMap { source: &bad, ..r }],
                E::UnsupportedSource { draw_index: index },
                worker,
            );
        }
        let zero = s::chart(Case::ZeroAuthored);
        reject(
            "invalid-zero-strength-source",
            &zero.frame,
            &[CpuDrawAnisotropyMap { source: &srgb, ..r }],
            E::UnsupportedSource { draw_index: index },
            worker,
        );
        reject(
            "invalid-hidden-source",
            f,
            &[
                r,
                CpuDrawAnisotropyMap {
                    draw_index: 0,
                    source: &srgb,
                    ..r
                },
            ],
            E::UnsupportedSource { draw_index: 0 },
            worker,
        );
        reject(
            "invalid-complement-missing",
            f,
            &[CpuDrawAnisotropyMap {
                uv: U::Complementary,
                ..r
            }],
            E::MissingSecondaryUv { draw_index: index },
            worker,
        );
        for (label, transform) in [
            (
                "invalid-map-rotation-nan",
                TextureTransform {
                    rotation: f32::NAN,
                    ..Default::default()
                },
            ),
            (
                "invalid-map-offset-inf",
                TextureTransform {
                    offset: [f32::INFINITY, 0.],
                    ..Default::default()
                },
            ),
            (
                "invalid-map-scale-bound",
                TextureTransform {
                    scale: [f32::MAX, 1.],
                    ..Default::default()
                },
            ),
            (
                "invalid-map-offset-bound",
                TextureTransform {
                    offset: [f32::MAX, 0.],
                    ..Default::default()
                },
            ),
        ] {
            reject(
                label,
                f,
                &[CpuDrawAnisotropyMap { transform, ..r }],
                E::InvalidTransform { draw_index: index },
                worker,
            );
        }
        let mut big = s::chart(Case::Complementary);
        Arc::make_mut(&mut big.frame.draws[index].mesh)
            .set_uv1(Some(vec![[f32::MAX, 0.25]; 4]))
            .unwrap();
        reject(
            "invalid-selected-uv-domain",
            &big.frame,
            &[CpuDrawAnisotropyMap {
                uv: U::Complementary,
                ..r
            }],
            E::InvalidTransform { draw_index: index },
            worker,
        );
        s::exact(&render(&big.frame, &rr, worker), &expected);
        // Existing validation errors remain typed Frame, not a scoped map denial.
        for (label, edit) in [
            (
                "invalid-anisotropy-nan",
                (|m: &mut Material| m.anisotropy = f32::NAN) as fn(&mut Material),
            ),
            ("invalid-anisotropy-negative", |m: &mut Material| {
                m.anisotropy = -0.125
            }),
            ("invalid-anisotropy-above-unit", |m: &mut Material| {
                m.anisotropy = 1.125
            }),
            ("invalid-authored-angle-inf", |m: &mut Material| {
                m.anisotropy_rotation = f32::INFINITY
            }),
        ] {
            let mut b = f.clone();
            edit(Arc::make_mut(&mut b.draws[index].material));
            let e = b.validate().unwrap_err();
            assert!(matches!(&e, FrameError::InvalidMaterial(_)));
            reject(label, &b, &[r], E::Frame(e), worker);
        }
        let edits: [FrameEdit; 11] = [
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
            ("invalid-sh", |f| {
                f.lights.environment = Some(EnvironmentLighting::studio(1.))
            }),
            ("invalid-ibl", |f| {
                f.environment = Some(IblData::procedural_studio(1.))
            }),
            ("invalid-fog", |f| {
                f.lights.fog = Fog::Exp {
                    color: [0.; 3],
                    density: 0.25,
                }
            }),
            ("invalid-point-light", |f| {
                f.lights.points.push(PointLight {
                    position: Vec3::Z,
                    color: [1.; 3],
                    intensity: 1.,
                    range: 8.,
                })
            }),
            ("invalid-radiance", |f| {
                f.lights.directionals[0].intensity = 65.
            }),
            ("invalid-many-lights", |f| {
                let l = f.lights.directionals[0];
                f.lights.directionals.extend([l; 4]);
            }),
        ];
        for (label, edit) in edits {
            let mut b = f.clone();
            edit(&mut b);
            reject(label, &b, &[r], E::UnsupportedFrame, worker);
        }
        let mut b = f.clone();
        let mut lines = DebugLineBatch {
            depth_test: true,
            ..Default::default()
        };
        lines.push_line(Vec3::new(-0.5, 0., -2.), Vec3::new(0.5, 0., -2.), [1.; 4]);
        b.debug_lines.push(lines);
        reject("invalid-overlay", &b, &[r], E::UnsupportedFrame, worker);
        let mut b = f.clone();
        b.eye.x = f32::NAN;
        reject(
            "invalid-camera",
            &b,
            &[r],
            E::Frame(FrameError::InvalidCamera),
            worker,
        );
    }
    println!("R87_ANISOTROPY_DESIRED_TERMINAL cases=28 baked=26 positives=31 denials=76");
}

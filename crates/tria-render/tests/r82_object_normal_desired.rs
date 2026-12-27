//! Additive object-space maps, complete independent color/depth and atomic rejections.
mod r82_object_normal_support;
use r82_object_normal_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuDrawObjectNormalMap, CpuObjectNormalMapError,
    CpuObjectNormalMapUv, CustomShaderSource, DebugLineBatch, Frame, FrameError, Material,
    ParticleBatch, ParticleInstance, ShadingModel, SkinPalette, SoftwareFramebuffer, SplatBatch,
    Store, Texture, TextureFilter, TextureTransform, ToneMapMode,
};

fn binding(source: &Texture, r: s::Request) -> CpuDrawObjectNormalMap<'_> {
    CpuDrawObjectNormalMap {
        draw_index: r.index,
        source,
        uv: if r.complementary {
            CpuObjectNormalMapUv::Complementary
        } else {
            CpuObjectNormalMapUv::Primary
        },
        transform: r.transform,
    }
}
fn request(source: &Texture, index: usize) -> CpuDrawObjectNormalMap<'_> {
    CpuDrawObjectNormalMap {
        draw_index: index,
        source,
        uv: CpuObjectNormalMapUv::Primary,
        transform: TextureTransform::default(),
    }
}
fn render(
    frame: &Frame,
    requests: &[CpuDrawObjectNormalMap<'_>],
    workers: usize,
) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_object_normal_maps(frame, requests, workers)
        .unwrap();
    target
}
fn saved(label: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(label, worker, target);
    println!("R82_OBJECT_DESIRED case={label} workers={worker} attachments=exact");
}
fn reject(
    name: &str,
    frame: &Frame,
    requests: &[CpuDrawObjectNormalMap<'_>],
    wanted: CpuObjectNormalMapError,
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
            .render_with_object_normal_maps(frame, requests, worker)
            .unwrap_err(),
        wanted
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R82_OBJECT_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}

type MaterialEdit = (&'static str, fn(&mut Material));

#[test]
fn r82_desired_object_normal_maps_and_atomic_admission() {
    use CpuObjectNormalMapError as E;
    for worker in [1, 4] {
        let identity = s::chart(Case::Identity);
        let identity_request = request(&identity.source, 1);
        let identity_result = render(&identity.frame, &[identity_request], worker);
        for case in s::CASES {
            let chart = s::chart(case);
            let requests: Vec<_> = chart
                .requests
                .iter()
                .map(|&r| binding(&chart.source, r))
                .collect();
            let old = s::ordinary(&chart.frame, worker);
            s::check(&old, case, false);
            let actual = render(&chart.frame, &requests, worker);
            s::check(&actual, case, true);
            s::exact_depth(&actual, &old);
            if s::has_baked_reference(case) {
                s::exact(&actual, &s::ordinary(&s::baked_reference(case), worker));
            }
            if matches!(case, Case::Hidden | Case::Back | Case::PriorTangent) {
                s::exact(&actual, &old);
            }
            if matches!(
                case,
                Case::AuthoredHandPositive
                    | Case::AuthoredHandNegative
                    | Case::AlphaZero
                    | Case::MaterialScaleZero
                    | Case::MaterialScaleNegative
                    | Case::SourceViewFlag
                    | Case::Complementary
                    | Case::RetainedComplementary
                    | Case::Budget
            ) {
                s::exact(&actual, &identity_result);
            }
            if case == Case::Identity {
                assert_eq!(requests[0].draw_index, 1);
                assert_eq!(
                    chart
                        .frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.5))
                );
            }
            if case == Case::PairReversed {
                s::exact(
                    &actual,
                    &render(&chart.frame, &[requests[1], requests[0]], worker),
                );
            }
            if case == Case::PerspectiveComplementary {
                let p = s::chart(Case::Perspective);
                s::exact(&actual, &render(&p.frame, &[request(&p.source, 1)], worker));
            }
            saved(&format!("desired-{}", s::name(case)), worker, &actual);
        }
        let empty = render(&identity.frame, &[], worker);
        s::exact(&empty, &s::ordinary(&identity.frame, worker));
        saved("desired-empty", worker, &empty);
        let clamped = render(
            &identity.frame,
            &[identity_request],
            if worker == 1 { 0 } else { usize::MAX },
        );
        s::exact(&clamped, &identity_result);
        saved("desired-worker-clamp", worker, &clamped);

        let base = &identity;
        let r = identity_request;
        let index = 1;
        reject(
            "invalid-duplicate",
            &base.frame,
            &[r, r],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        let missing = request(&base.source, usize::MAX);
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
            .map(|&r| binding(&budget.source, r))
            .collect();
        many.push(request(&budget.source, budget.frame.draws.len()));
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

        let edits: [MaterialEdit; 10] = [
            ("invalid-double-sided", |m| m.double_sided = true),
            ("invalid-unlit", |m| m.unlit = true),
            ("invalid-blend", |m| m.blend = true),
            ("invalid-mask", |m| m.alpha_cutoff = Some(0.5)),
            ("invalid-transmission", |m| m.transmission = 0.5),
            ("invalid-physical", |m| {
                m.shading_model = ShadingModel::Physical
            }),
            ("invalid-clearcoat", |m| m.clearcoat = 0.5),
            ("invalid-anisotropy", |m| m.anisotropy = 0.5),
            ("invalid-sheen", |m| m.sheen_color = [0.5; 3]),
            ("invalid-iridescence", |m| m.iridescence = 0.5),
        ];
        for (label, edit) in edits {
            let mut bad = base.frame.clone();
            edit(Arc::make_mut(&mut bad.draws[index].material));
            reject(label, &bad, &[r], unsupported.clone(), worker);
        }
        let mut bad = base.frame.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R82 excluded custom",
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
            Some(Arc::new(base.source.clone()));
        reject(
            "invalid-tangent-map",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).texture = Some(Arc::new(base.source.clone()));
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
        let mesh = (*bad.draws[index].mesh)
            .clone()
            .with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0.125, 0., 0.]; count],
                ..Default::default()
            }])
            .unwrap();
        bad.draws[index].mesh = Arc::new(mesh);
        bad.draws[index].morph_weights = vec![0.5];
        reject("invalid-morph", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        let count = bad.draws[index].mesh.vertices().len();
        let mesh = (*bad.draws[index].mesh)
            .clone()
            .with_skinning(vec![[0; 4]; count], vec![[1., 0., 0., 0.]; count])
            .unwrap();
        bad.draws[index].mesh = Arc::new(mesh);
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
            &[r, request(&base.source, 0)],
            E::UnsupportedSurface { draw_index: 0 },
            worker,
        );

        let wrong = CpuDrawObjectNormalMap {
            transform: TextureTransform {
                rotation: f32::NAN,
                ..r.transform
            },
            ..r
        };
        reject(
            "invalid-transform",
            &base.frame,
            &[wrong],
            E::InvalidTransform { draw_index: index },
            worker,
        );
        let wrong = CpuDrawObjectNormalMap {
            transform: TextureTransform {
                scale: [f32::MAX, 1.],
                offset: [f32::MAX, 0.],
                rotation: 0.,
            },
            ..r
        };
        reject(
            "invalid-transform-overflow",
            &base.frame,
            &[wrong],
            E::InvalidTransform { draw_index: index },
            worker,
        );
        let wrong = CpuDrawObjectNormalMap {
            uv: CpuObjectNormalMapUv::Complementary,
            ..r
        };
        reject(
            "invalid-missing-secondary",
            &base.frame,
            &[wrong],
            E::MissingSecondaryUv { draw_index: index },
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
        for (label, source) in [
            (
                "invalid-srgb",
                base.source.clone().with_color_space(ColorSpace::Srgb),
            ),
            (
                "invalid-linear-filter",
                base.source.clone().with_filter(TextureFilter::Linear),
            ),
            ("invalid-mip", base.source.clone().with_mipmaps()),
            ("invalid-compressed", compressed),
        ] {
            reject(
                label,
                &base.frame,
                &[request(&source, index)],
                E::UnsupportedSource { draw_index: index },
                worker,
            );
        }

        let mut bad = Frame::new(base.frame.view_projection, base.frame.eye);
        bad.draws = base.frame.draws.clone();
        bad.layer_mask = base.frame.layer_mask;
        bad.post_process = base.frame.post_process;
        reject(
            "invalid-camera-combined",
            &bad,
            &[r],
            E::UnsupportedFrame,
            worker,
        );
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
        bad.eye.x = f32::NAN;
        reject(
            "invalid-camera",
            &bad,
            &[r],
            E::Frame(FrameError::InvalidCamera),
            worker,
        );
    }
    println!("R82_OBJECT_DESIRED_TERMINAL cases=24 images=134 raw_buffers=268 denials=82");
}

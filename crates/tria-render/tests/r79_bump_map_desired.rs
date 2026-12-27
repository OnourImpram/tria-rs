//! Explicit native scalar height bindings, with complete independent color/depth oracles.
mod r79_bump_map_support;
use r79_bump_map_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CompressedFormat, CompressedMip, CpuBumpMapError, CpuBumpMapUv, CpuDrawBumpMap,
    CustomShaderSource, DebugLineBatch, Frame, FrameError, ParticleBatch, ParticleInstance,
    ShadingModel, SkinPalette, SoftwareFramebuffer, SplatBatch, Store, Texture, TextureFilter,
    TextureTransform, ToneMapMode,
};

fn binding<'a>(src: &'a Texture, r: s::Request) -> CpuDrawBumpMap<'a> {
    CpuDrawBumpMap {
        draw_index: r.index,
        source: src,
        uv: if r.complementary {
            CpuBumpMapUv::Complementary
        } else {
            CpuBumpMapUv::Primary
        },
        transform: r.transform,
        scale: r.scale,
    }
}

fn request(source: &Texture, index: usize) -> CpuDrawBumpMap<'_> {
    CpuDrawBumpMap {
        draw_index: index,
        source,
        uv: CpuBumpMapUv::Primary,
        transform: TextureTransform::default(),
        scale: 1.,
    }
}

fn render(frame: &Frame, requests: &[CpuDrawBumpMap<'_>], workers: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_bump_maps(frame, requests, workers)
        .unwrap();
    target
}

fn saved(name: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(name, worker, target);
    println!("R79_BUMP_DESIRED case={name} workers={worker} attachments=exact");
}

fn reject(
    name: &str,
    frame: &Frame,
    requests: &[CpuDrawBumpMap<'_>],
    wanted: CpuBumpMapError,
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
            .render_with_bump_maps(frame, requests, worker)
            .unwrap_err(),
        wanted
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R79_BUMP_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}

#[test]
fn r79_desired_scalar_bump_maps_and_atomic_admission() {
    use CpuBumpMapError as E;
    for worker in [1, 4] {
        for case in s::CASES {
            let chart = s::chart(case);
            let requests: Vec<_> = chart
                .requests
                .iter()
                .map(|&r| binding(&chart.source, r))
                .collect();
            let ordinary = s::ordinary(&chart.frame, worker);
            s::check(&ordinary, case, false);
            let target = render(&chart.frame, &requests, worker);
            s::check(&target, case, true);
            assert!(
                ordinary
                    .depth()
                    .iter()
                    .zip(target.depth())
                    .all(|(x, y)| x.to_bits() == y.to_bits())
            );
            if matches!(
                case,
                Case::Hidden
                    | Case::Back
                    | Case::ZeroScale
                    | Case::ConstantRed
                    | Case::ConstantUv
                    | Case::PriorNormal
            ) {
                s::exact(&target, &ordinary);
            }
            if matches!(case, Case::LitZ | Case::LitX) {
                s::exact(&target, &s::ordinary(&s::baked_reference(case), worker));
            }
            if case == Case::XClamp {
                assert_eq!(requests[0].draw_index, 1);
                assert_eq!(
                    chart
                        .frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.25))
                );
            }
            if case == Case::PairReversed {
                let reverse = [requests[1], requests[0]];
                s::exact(&target, &render(&chart.frame, &reverse, worker));
            }
            saved(&format!("desired-{}", s::name(case)), worker, &target);
        }
        let base = s::chart(Case::XClamp);
        let index = base.requests[0].index;
        let r = request(&base.source, index);
        let ordinary = render(&base.frame, &[], worker);
        s::exact(&ordinary, &s::ordinary(&base.frame, worker));
        s::check(&ordinary, Case::XClamp, false);
        saved("desired-empty", worker, &ordinary);
        let clamped = render(&base.frame, &[r], if worker == 1 { 0 } else { usize::MAX });
        s::check(&clamped, Case::XClamp, true);
        s::exact(&clamped, &render(&base.frame, &[r], worker));
        saved("desired-worker-clamp", worker, &clamped);

        reject(
            "invalid-duplicate",
            &base.frame,
            &[r, r],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        let bad_index = request(&base.source, usize::MAX);
        reject(
            "invalid-index",
            &base.frame,
            &[bad_index],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        reject(
            "invalid-valid-first",
            &base.frame,
            &[r, bad_index],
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
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).double_sided = true;
        reject(
            "invalid-double-sided",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).unlit = true;
        reject("invalid-unlit", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).blend = true;
        reject("invalid-blend", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).alpha_cutoff = Some(0.5);
        reject("invalid-mask", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).transmission = 0.5;
        reject(
            "invalid-transmission",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.frame.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R79 excluded custom",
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
        Arc::make_mut(&mut bad.draws[index].material).shading_model = ShadingModel::Physical;
        reject("invalid-physical", &bad, &[r], unsupported.clone(), worker);
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).normal_texture =
            Some(Arc::new(base.source.clone()));
        reject(
            "invalid-normal-map",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.frame.clone();
        Arc::make_mut(&mut bad.draws[index].material).anisotropy = 0.5;
        reject(
            "invalid-anisotropy",
            &bad,
            &[r],
            unsupported.clone(),
            worker,
        );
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

        for (name, scale) in [
            ("invalid-scale-nan", f32::NAN),
            ("invalid-scale-range", 1.25),
        ] {
            let bad = CpuDrawBumpMap { scale, ..r };
            reject(
                name,
                &base.frame,
                &[bad],
                E::InvalidScale { draw_index: index },
                worker,
            );
        }
        let bad = CpuDrawBumpMap {
            transform: TextureTransform {
                rotation: f32::NAN,
                ..r.transform
            },
            ..r
        };
        reject(
            "invalid-transform",
            &base.frame,
            &[bad],
            E::InvalidTransform { draw_index: index },
            worker,
        );
        let bad = CpuDrawBumpMap {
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
            &[bad],
            E::InvalidTransform { draw_index: index },
            worker,
        );
        let bad = CpuDrawBumpMap {
            uv: CpuBumpMapUv::Complementary,
            ..r
        };
        reject(
            "invalid-missing-secondary",
            &base.frame,
            &[bad],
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
        for (name, source) in [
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
            let bad = request(&source, index);
            reject(
                name,
                &base.frame,
                &[bad],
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
    println!("R79_BUMP_DESIRED_TERMINAL images=126 raw_buffers=252 denials=76");
}

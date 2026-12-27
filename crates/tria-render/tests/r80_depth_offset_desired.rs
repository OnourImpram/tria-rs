//! Explicit native triangle depth offsets: full independently authored color/depth charts and atomic denials.
mod r80_depth_offset_support;
use r80_depth_offset_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CpuDepthOffsetError, CpuDrawDepthOffset, CustomShaderSource, DebugLineBatch, Frame, FrameError,
    ParticleBatch, ParticleInstance, ShadingModel, SkinPalette, SoftwareFramebuffer, SplatBatch,
    Store, Texture, ToneMapMode,
};

type EffectDenial = (&'static str, fn(&mut Frame));

fn request(draw_index: usize, offset: f32) -> CpuDrawDepthOffset {
    CpuDrawDepthOffset { draw_index, offset }
}
fn render(frame: &Frame, requests: &[CpuDrawDepthOffset], worker: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_depth_offsets(frame, requests, worker)
        .unwrap();
    target
}
fn save(name: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(name, worker, target);
    println!("R80_DEPTH_OFFSET_DESIRED case={name} workers={worker} attachments=exact");
}
fn reject(
    name: &str,
    frame: &Frame,
    requests: &[CpuDrawDepthOffset],
    wanted: CpuDepthOffsetError,
    worker: usize,
) {
    if name == "invalid-camera" {
        assert_eq!(frame.validate().unwrap_err(), FrameError::InvalidCamera);
    } else {
        frame.validate().unwrap();
    }
    let clear = [11, 29, 47, 83];
    let bits = 0x7fc0_1234;
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target.clear(clear, f32::from_bits(bits));
    assert_eq!(
        target
            .render_with_depth_offsets(frame, requests, worker)
            .unwrap_err(),
        wanted
    );
    assert!(target.pixels().iter().all(|p| *p == clear));
    assert!(target.depth().iter().all(|v| v.to_bits() == bits));
    save(name, worker, &target);
    println!("R80_DEPTH_OFFSET_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}

fn desired_delta(case: Case) -> (usize, usize) {
    match case {
        Case::Chronology | Case::SharedOrdinal => (384, 384),
        Case::PositiveFirst => (576, 0),
        Case::ShiftNegative
        | Case::ShiftPositive
        | Case::NearExactZero
        | Case::MaxNegative
        | Case::MaxPositive => (0, 576),
        Case::StrictTie
        | Case::Backface
        | Case::ReflectedBack
        | Case::FarEdgeNegative
        | Case::Subulp => (0, 0),
        Case::HiddenOrdinal
        | Case::DoubleSided
        | Case::ReflectedFront
        | Case::NearNegative
        | Case::FarExactOne
        | Case::Budget => (576, 576),
        Case::Perspective => (0, 256),
        Case::SideClipped => (0, 384),
    }
}
fn check_delta(a: &SoftwareFramebuffer, b: &SoftwareFramebuffer, case: Case) {
    let changed_color = a
        .pixels()
        .iter()
        .zip(b.pixels())
        .filter(|(x, y)| x != y)
        .count();
    let changed_depth = a
        .depth()
        .iter()
        .zip(b.depth())
        .filter(|(x, y)| x.to_bits() != y.to_bits())
        .count();
    assert_eq!(
        (changed_color, changed_depth),
        desired_delta(case),
        "{} literal changes",
        s::name(case)
    );
    if case == Case::Perspective {
        // Independent analytic old depth check is performed separately. One
        // represented depth addition must then be exact against every actual
        // old sample, not merely within the analytic perspective tolerance.
        for (&old, &new) in a.depth().iter().zip(b.depth()) {
            let wanted = if old == 1. { 1. } else { old - 1. / 64. };
            assert_eq!(new.to_bits(), wanted.to_bits());
        }
    }
}

#[test]
fn r80_desired_polygon_depth_offsets_and_atomic_admission() {
    use CpuDepthOffsetError as E;
    for worker in [1, 4] {
        for case in s::CASES {
            let (frame, bound) = s::chart(case);
            let requests: Vec<_> = bound.iter().map(|r| request(r.index, r.offset)).collect();
            let before = s::picks(&frame, case);
            let ordinary = s::ordinary(&frame, worker);
            s::check(&ordinary, case, false);
            let target = render(&frame, &requests, worker);
            s::check(&target, case, true);
            check_delta(&ordinary, &target, case);
            assert_eq!(s::picks(&frame, case), before);
            if case == Case::Budget {
                let reverse: Vec<_> = bound
                    .iter()
                    .rev()
                    .map(|r| request(r.index, r.offset))
                    .collect();
                s::exact(&target, &render(&frame, &reverse, worker));
            }
            save(&format!("desired-{}", s::name(case)), worker, &target);
        }
        let (base, bound) = s::chart(Case::Chronology);
        let index = bound[0].index;
        let bias = bound[0].offset;
        let r = request(index, bias);
        let ordinary = s::ordinary(&base, worker);
        let exact = render(&base, &[], worker);
        s::exact(&ordinary, &exact);
        save("desired-empty", worker, &exact);
        for (name, z) in [("desired-zero-pos", 0.), ("desired-zero-neg", -0.)] {
            let t = render(&base, &[request(index, z)], worker);
            s::exact(&ordinary, &t);
            save(name, worker, &t);
        }
        for (name, workers) in [
            ("desired-worker-zero", 0),
            ("desired-worker-high", usize::MAX),
        ] {
            let t = render(&base, &[request(index, bias)], workers);
            s::check(&t, Case::Chronology, true);
            check_delta(&ordinary, &t, Case::Chronology);
            s::exact(&t, &render(&base, &[request(index, bias)], worker));
            save(name, worker, &t);
        }

        let unsupported = E::UnsupportedDraw { draw_index: index };
        let wrong = request(usize::MAX, bias);
        reject(
            "invalid-index",
            &base,
            &[wrong],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        reject(
            "invalid-duplicate",
            &base,
            &[request(index, bias), request(index, -bias)],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        reject(
            "invalid-duplicate-zero",
            &base,
            &[request(index, 0.), request(index, -0.)],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        let (budget, many) = s::chart(Case::Budget);
        let mut too_many: Vec<_> = many.iter().map(|v| request(v.index, v.offset)).collect();
        too_many.push(request(0, 0.));
        reject(
            "invalid-budget",
            &budget,
            &too_many,
            E::TooManyDraws { count: 257 },
            worker,
        );
        for (name, offset) in [
            ("invalid-nan", f32::NAN),
            ("invalid-pos-inf", f32::INFINITY),
            ("invalid-neg-inf", f32::NEG_INFINITY),
            ("invalid-above-cap", f32::from_bits(0x3d80_0001)),
            ("invalid-below-cap", -f32::from_bits(0x3d80_0001)),
        ] {
            reject(
                name,
                &base,
                &[request(index, offset)],
                E::InvalidOffset { draw_index: index },
                worker,
            );
        }
        reject(
            "invalid-valid-first",
            &base,
            &[request(index, bias), request(usize::MAX, bias)],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        let (hidden, _) = s::chart(Case::HiddenOrdinal);
        reject(
            "invalid-hidden-offset",
            &hidden,
            &[request(0, f32::NAN)],
            E::InvalidOffset { draw_index: 0 },
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).unlit = false;
        reject(
            "invalid-zero-unsupported",
            &bad,
            &[request(index, 0.)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        bad.draws[index].selected = true;
        reject(
            "invalid-selected",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        bad.draws[index].shadows.cast = true;
        reject(
            "invalid-caster",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R80 excluded custom",
            "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
        ));
        assert!(
            bad.custom_shaders
                .insert(handle, shaders.get(handle).unwrap().clone())
                .is_none()
        );
        // Deny the authored custom binding even when legacy unlit overrides its effective shading.
        Arc::make_mut(&mut bad.draws[index].material).shading_model =
            ShadingModel::CustomShader(handle);
        reject(
            "invalid-custom",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).unlit = false;
        reject(
            "invalid-lit",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).blend = true;
        reject(
            "invalid-blend",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).alpha_cutoff = Some(0.5);
        reject(
            "invalid-mask",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).transmission = 0.5;
        reject(
            "invalid-transmission",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).texture =
            Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()));
        reject(
            "invalid-texture",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_points(verts[..1].to_vec(), vec![0]).unwrap());
        reject(
            "invalid-point",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_lines(verts[..2].to_vec(), vec![0, 1]).unwrap());
        reject(
            "invalid-line",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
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
        reject(
            "invalid-morph",
            &bad,
            &[request(index, bias)],
            unsupported.clone(),
            worker,
        );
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
        reject(
            "invalid-skin",
            &bad,
            &[request(index, bias)],
            unsupported,
            worker,
        );
        let mut bad = base.clone();
        bad.post_process.outline_width = 2.;
        bad.draws[0].selected = true;
        assert!(bad.has_outline());
        reject(
            "invalid-outline",
            &bad,
            &[request(index, bias)],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        let mut lines = DebugLineBatch {
            depth_test: true,
            ..Default::default()
        };
        lines.push_line(Vec3::new(-0.5, 0., -2.), Vec3::new(0.5, 0., -2.), [1.; 4]);
        bad.debug_lines.push(lines);
        reject(
            "invalid-overlay",
            &bad,
            &[request(index, bias)],
            E::UnsupportedFrame,
            worker,
        );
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
        reject(
            "invalid-particles",
            &bad,
            &[request(index, bias)],
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.splat_batches.push(SplatBatch::default());
        reject(
            "invalid-splats",
            &bad,
            &[request(index, bias)],
            E::UnsupportedFrame,
            worker,
        );
        let effect_denials: [EffectDenial; 7] = [
            ("invalid-bloom", |f| f.post_process.bloom_enabled = true),
            ("invalid-ssao", |f| f.post_process.ssao_enabled = true),
            ("invalid-taa", |f| f.post_process.taa_enabled = true),
            ("invalid-ssr", |f| f.post_process.ssr_enabled = true),
            ("invalid-dof", |f| f.post_process.dof_enabled = true),
            ("invalid-exposure", |f| f.post_process.exposure = 2.),
            ("invalid-tone-map", |f| {
                f.post_process.tone_map = ToneMapMode::Reinhard
            }),
        ];
        for (name, mutate) in effect_denials {
            let mut bad = base.clone();
            mutate(&mut bad);
            reject(
                name,
                &bad,
                &[request(index, bias)],
                E::UnsupportedFrame,
                worker,
            );
        }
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
    println!("R80_DEPTH_OFFSET_DESIRED_TERMINAL images=124 raw_buffers=248 denials=72");
}

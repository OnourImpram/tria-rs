//! Native opt-in additive blended mesh draw contract, with independent analytic full buffers.
mod r78_additive_mesh_support;
use r78_additive_mesh_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CompressedFormat, CompressedMip, CpuAdditiveBlendError, CustomShaderSource, DebugLineBatch,
    Frame, FrameError, ParticleBatch, ParticleInstance, ShadingModel, SkinPalette,
    SoftwareFramebuffer, SplatBatch, Store, Texture, TextureFilter, ToneMapMode,
};

fn render(frame: &Frame, bound: &[usize], worker: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_additive_blended_draws(frame, bound, worker)
        .unwrap();
    target
}
fn saved(name: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(name, worker, target);
    println!("R78_ADDITIVE_MESH_DESIRED case={name} workers={worker} attachments=exact");
}
fn reject(
    name: &str,
    frame: &Frame,
    bound: &[usize],
    wanted: CpuAdditiveBlendError,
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
            .render_with_additive_blended_draws(frame, bound, worker)
            .unwrap_err(),
        wanted
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R78_ADDITIVE_MESH_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}
fn tex() -> Texture {
    Texture::new(2, 1, vec![255; 8])
        .unwrap()
        .with_filter(TextureFilter::Nearest)
}

#[test]
fn r78_desired_additive_blended_draws_and_atomic_admission() {
    use CpuAdditiveBlendError as E;
    for worker in [1, 4] {
        for case in s::CASES {
            let (frame, bound) = s::chart(case);
            let ordinary = s::ordinary(&frame, worker);
            s::check(&ordinary, case, false);
            let target = render(&frame, &bound, worker);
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
                Case::BeforeOpaque
                    | Case::ZeroAlpha
                    | Case::Back
                    | Case::Behind
                    | Case::EqualDepth
                    | Case::Hidden
            ) {
                s::exact(&target, &ordinary);
            }
            if case == Case::Single {
                assert_eq!(bound, [2]);
                assert_eq!(
                    frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((2, 0.25))
                );
            }
            let name = format!("desired-{}", s::name(case));
            saved(&name, worker, &target);
        }
        let (base, bound) = s::chart(Case::Single);
        let empty = render(&base, &[], worker);
        s::check(&empty, Case::Single, false);
        s::exact(&empty, &s::ordinary(&base, worker));
        saved("desired-empty", worker, &empty);
        let clamped = render(&base, &bound, if worker == 1 { 0 } else { usize::MAX });
        s::check(&clamped, Case::Single, true);
        s::exact(&clamped, &render(&base, &bound, worker));
        saved("desired-worker-clamp", worker, &clamped);
        let index = bound[0];
        let unsupported = E::UnsupportedDraw { draw_index: index };
        reject(
            "invalid-duplicate",
            &base,
            &[index, index],
            E::DuplicateDraw { draw_index: index },
            worker,
        );
        reject(
            "invalid-index",
            &base,
            &[usize::MAX],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        reject(
            "invalid-valid-first",
            &base,
            &[index, usize::MAX],
            E::InvalidDraw {
                draw_index: usize::MAX,
            },
            worker,
        );
        let (mut over, mut requests) = s::chart(Case::Budget);
        requests.push(over.draws.len());
        over.draws.push(over.draws[0].clone());
        reject(
            "invalid-budget",
            &over,
            &requests,
            E::TooManyDraws { count: 257 },
            worker,
        );
        let mut bad = base.clone();
        bad.draws[index].selected = true;
        reject(
            "invalid-selected",
            &bad,
            &bound,
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        bad.draws[index].shadows.cast = true;
        reject("invalid-caster", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let mat = Arc::make_mut(&mut bad.draws[index].material);
        mat.blend = false;
        mat.base_color[3] = 1.;
        reject("invalid-opaque", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).alpha_cutoff = Some(0.5);
        reject("invalid-mask", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).transmission = 0.5;
        reject(
            "invalid-transmission",
            &bad,
            &bound,
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).unlit = false;
        reject("invalid-lit", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R78 shader override",
            "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
        ));
        assert!(
            bad.custom_shaders
                .insert(handle, shaders.get(handle).unwrap().clone())
                .is_none()
        );
        Arc::make_mut(&mut bad.draws[index].material).shading_model =
            ShadingModel::CustomShader(handle);
        reject("invalid-custom", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let vertices = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_lines(vertices[..2].to_vec(), vec![0, 1]).unwrap());
        reject("invalid-line", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let vertices = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_points(vertices[..1].to_vec(), vec![0]).unwrap());
        reject("invalid-point", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let mesh = (*bad.draws[index].mesh).clone();
        let count = mesh.vertices().len();
        bad.draws[index].mesh = Arc::new(
            mesh.with_morph_targets(vec![MorphTarget {
                position_deltas: vec![[0.125, 0., 0.]; count],
                ..Default::default()
            }])
            .unwrap(),
        );
        bad.draws[index].morph_weights = vec![0.5];
        reject("invalid-morph", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let mesh = (*bad.draws[index].mesh).clone();
        let count = mesh.vertices().len();
        bad.draws[index].mesh = Arc::new(
            mesh.with_skinning(vec![[0; 4]; count], vec![[1., 0., 0., 0.]; count])
                .unwrap(),
        );
        bad.draws[index].skin_index = Some(0);
        bad.skin_palettes
            .push(SkinPalette::new(vec![Mat4::IDENTITY]));
        reject("invalid-skin", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let mesh = (*bad.draws[index].mesh).clone();
        let count = mesh.vertices().len();
        bad.draws[index].mesh =
            Arc::new(mesh.with_colors(vec![[1.25, 1., 1., 0.5]; count]).unwrap());
        reject(
            "invalid-vertex-color",
            &bad,
            &bound,
            unsupported.clone(),
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).normal_texture = Some(Arc::new(tex()));
        reject(
            "invalid-other-map",
            &bad,
            &bound,
            unsupported.clone(),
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
        for (name, texture) in [
            (
                "invalid-linear-filter",
                tex().with_filter(TextureFilter::Linear),
            ),
            ("invalid-stored-mip", tex().with_mipmaps()),
            (
                "invalid-nearest-mip",
                tex().with_cpu_nearest_mip_sampling(true),
            ),
            (
                "invalid-linear-mip",
                tex()
                    .with_filter(TextureFilter::Linear)
                    .with_cpu_mip_sampling(true),
            ),
            ("invalid-compressed", compressed),
            ("invalid-secondary-view", tex().with_secondary_uv(true)),
        ] {
            let mut bad = base.clone();
            Arc::make_mut(&mut bad.draws[index].material).texture = Some(Arc::new(texture));
            reject(name, &bad, &bound, unsupported.clone(), worker);
        }
        let mut bad = base.clone();
        let mat = Arc::make_mut(&mut bad.draws[index].material);
        mat.texture = Some(Arc::new(tex()));
        mat.base_color_uv.scale = [f32::MAX, 1.];
        mat.base_color_uv.offset = [f32::MAX, 0.];
        reject("invalid-uv-overflow", &bad, &bound, unsupported, worker);

        let mut bad = base.clone();
        bad.post_process.tone_map = ToneMapMode::Reinhard;
        reject(
            "invalid-tone-map",
            &bad,
            &bound,
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.post_process.exposure = 2.;
        reject(
            "invalid-exposure",
            &bad,
            &bound,
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.post_process.bloom_enabled = true;
        reject("invalid-bloom", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.post_process.ssao_enabled = true;
        reject("invalid-ssao", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.post_process.dof_enabled = true;
        reject("invalid-dof", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.post_process.outline_width = 2.;
        bad.draws[1].selected = true;
        reject("invalid-outline", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        let mut lines = DebugLineBatch {
            depth_test: true,
            ..Default::default()
        };
        lines.push_line(Vec3::new(-0.5, 0., -2.), Vec3::new(0.5, 0., -2.), [1.; 4]);
        bad.debug_lines.push(lines);
        reject("invalid-overlay", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.particle_batches.push(ParticleBatch {
            instances: vec![ParticleInstance {
                position_size: [0., 0., -2., 0.25],
                color: [1., 0., 1., 0.5],
            }]
            .into(),
            additive: true,
            texture: None,
        });
        reject(
            "invalid-particles",
            &bad,
            &bound,
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.splat_batches.push(SplatBatch::default());
        reject("invalid-splats", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.eye.x = f32::NAN;
        reject(
            "invalid-camera",
            &bad,
            &bound,
            E::Frame(FrameError::InvalidCamera),
            worker,
        );
    }
    println!("R78_ADDITIVE_MESH_DESIRED_TERMINAL images=114 raw_buffers=228 denials=68");
}

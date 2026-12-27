//! Proposed native standalone depth-only draws, preserving original order and depth.
mod r77_depth_only_support;
use r77_depth_only_support as s;
use s::Case;
use std::sync::Arc;
use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    CpuDepthOnlyError, CustomShaderSource, DebugLineBatch, Frame, FrameError, ShadingModel,
    SkinPalette, SoftwareFramebuffer, Store, Texture,
};

fn render(frame: &Frame, bound: &[usize], worker: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(64, 64).unwrap();
    target
        .render_with_depth_only_draws(frame, bound, worker)
        .unwrap();
    target
}
fn saved(name: &str, worker: usize, target: &SoftwareFramebuffer) {
    s::record(name, worker, target);
    println!("R77_DEPTH_ONLY_DESIRED case={name} workers={worker} attachments=exact");
}
fn reject(name: &str, frame: &Frame, bound: &[usize], wanted: CpuDepthOnlyError, worker: usize) {
    if name != "invalid-camera" {
        frame.validate().unwrap();
    } else {
        assert_eq!(frame.validate().unwrap_err(), FrameError::InvalidCamera);
    }
    let mut target = s::sentinel();
    assert_eq!(
        target
            .render_with_depth_only_draws(frame, bound, worker)
            .unwrap_err(),
        wanted
    );
    s::unchanged(&target);
    saved(name, worker, &target);
    println!("R77_DEPTH_ONLY_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}

#[test]
fn r77_desired_depth_only_draw_color_preservation_and_atomic_admission() {
    use CpuDepthOnlyError as E;
    for worker in [1, 4] {
        for case in s::CASES {
            let (frame, bound) = s::chart(case);
            let ordinary = s::ordinary(&frame, worker);
            s::check(&ordinary, case, false);
            let target = render(&frame, &bound, worker);
            s::check(&target, case, true);
            // All current authored shapes have ordinary opaque depth writes.
            // The new option can suppress HDR writes only, not depth or culling.
            assert!(
                ordinary
                    .depth()
                    .iter()
                    .zip(target.depth())
                    .all(|(a, b)| a.to_bits() == b.to_bits())
            );
            if matches!(case, Case::Hidden | Case::Back) {
                s::exact(&ordinary, &target);
            }
            if case == Case::Early {
                assert_eq!(
                    frame
                        .pick_pixel([20, 20], s::SIZE)
                        .unwrap()
                        .map(|h| (h.draw, h.depth)),
                    Some((1, 0.25))
                );
                assert_eq!(bound, [1]);
            }
            let name = format!("desired-{}", s::name(case));
            saved(&name, worker, &target);
        }
        let (base, bound) = s::chart(Case::Early);
        let empty = render(&base, &[], worker);
        s::check(&empty, Case::Early, false);
        s::exact(&empty, &s::ordinary(&base, worker));
        saved("desired-empty", worker, &empty);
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
        over.draws.push(over.draws[0].clone());
        requests.push(256);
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
        Arc::make_mut(&mut bad.draws[index].material).alpha_cutoff = Some(0.5);
        reject("invalid-mask", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).blend = true;
        reject("invalid-blend", &bad, &bound, unsupported.clone(), worker);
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
        Arc::make_mut(&mut bad.draws[index].material).texture =
            Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()));
        reject("invalid-texture", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[index].material).unlit = false;
        reject("invalid-lit", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R77 shader",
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
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_lines(verts[..2].to_vec(), vec![0, 1]).unwrap());
        reject("invalid-line", &bad, &bound, unsupported.clone(), worker);
        let mut bad = base.clone();
        let verts = bad.draws[index].mesh.vertices();
        bad.draws[index].mesh =
            Arc::new(MeshData::from_points(verts[..1].to_vec(), vec![0]).unwrap());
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
        reject("invalid-skin", &bad, &bound, unsupported, worker);
        let mut bad = base.clone();
        bad.post_process.ssao_enabled = true;
        reject("invalid-ssao", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.post_process.dof_enabled = true;
        reject("invalid-dof", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.post_process.bloom_enabled = true;
        reject("invalid-bloom", &bad, &bound, E::UnsupportedFrame, worker);
        let mut bad = base.clone();
        bad.post_process.outline_width = 2.;
        bad.draws[2].selected = true;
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
        bad.eye.x = f32::NAN;
        reject(
            "invalid-camera",
            &bad,
            &bound,
            E::Frame(FrameError::InvalidCamera),
            worker,
        );
    }
    println!("R77_DEPTH_ONLY_DESIRED_TERMINAL images=80 raw_buffers=160 denials=44");
}

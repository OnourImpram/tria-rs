//! Proposed independent native CPU panorama/IBL yaw. Same full old authoring
//! controls, fixed frame/camera, source identity and typed atomic denials.
mod r81_environment_yaw_support;
use r81_environment_yaw_support as s;
use s::Angle as A;
use std::f32::consts::{FRAC_PI_2, PI};
use std::sync::Arc;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, CpuEnvironmentYaw, CpuEnvironmentYawError as E, CpuYawBackground,
    CustomShaderSource, DebugLineBatch, EnvironmentBackgroundFallback as B, EnvironmentMap, Frame,
    FrameError, IblData, Material, ParticleBatch, ParticleInstance, ShadingModel, SkinPalette,
    SoftwareFramebuffer, SplatBatch, SplatRecord, Store, Texture, ToneMapMode,
};

fn background(source: &EnvironmentMap, intensity: f32, yaw: f32) -> CpuYawBackground<'_> {
    CpuYawBackground {
        source,
        intensity,
        yaw,
    }
}
fn request(source: Option<CpuYawBackground<'_>>, yaw: Option<f32>) -> CpuEnvironmentYaw<'_> {
    CpuEnvironmentYaw {
        background: source,
        lighting_yaw: yaw,
    }
}
fn render(frame: &Frame, options: CpuEnvironmentYaw<'_>, workers: usize) -> SoftwareFramebuffer {
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target
        .render_with_environment_yaw(frame, options, workers)
        .unwrap();
    target
}
fn reject(name: &str, frame: &Frame, options: CpuEnvironmentYaw<'_>, wanted: E, worker: usize) {
    if name == "invalid-frame-camera" {
        assert_eq!(frame.validate().unwrap_err(), FrameError::InvalidCamera);
    } else {
        frame.validate().unwrap();
    }
    let color = [11, 29, 47, 83];
    let bits = 0x7fc0_1234;
    let mut target = SoftwareFramebuffer::new(s::SIZE[0], s::SIZE[1]).unwrap();
    target.clear(color, f32::from_bits(bits));
    assert_eq!(
        target
            .render_with_environment_yaw(frame, options, worker)
            .unwrap_err(),
        wanted
    );
    assert!(target.pixels().iter().all(|p| *p == color));
    assert!(target.depth().iter().all(|d| d.to_bits() == bits));
    s::record("denial", name, worker, &target);
    println!("R81_ENV_YAW_DENIAL case={name} workers={worker} typed=exact atomic=exact");
}
type FrameDenial = (&'static str, fn(&mut Frame));
type MaterialDenial = (&'static str, fn(&mut Material));

#[test]
fn r81_desired_independent_yaw_and_atomic_admission() {
    let light = s::lighting_map();
    let sky = s::background(A::Zero);
    let light_revision = s::source_revision(&light);
    let sky_revision = s::source_revision(&sky);
    let base = s::diffuse_frame(&light, A::Zero);
    let original = base.environment.clone();
    let before = s::picks(&base);
    for worker in [1, 4] {
        let ordinary = s::legacy_render(&base, None, 0., worker);
        for case in s::CHARTS {
            let opts = request(
                case.background.map(|a| background(&sky, 0.5, a.radians())),
                case.lighting.map(A::radians),
            );
            let target = render(&base, opts, worker);
            // Independently authored old source-column, first-order SH and
            // ordinary-render equivalents, not another new option call.
            let reference = s::diffuse_frame(&light, case.lighting.unwrap_or(A::Zero));
            let old_sky = case.background.map(s::background);
            let old = s::legacy_render(&reference, old_sky.as_ref(), 0.5, worker);
            s::check_chart(&old, case);
            s::check_chart(&target, case);
            s::exact(&target, &old);
            assert_eq!(s::picks(&base), before);
            assert_eq!(base.environment, original);
            assert_eq!(
                s::source_revision(&base.environment.as_ref().unwrap().map),
                light_revision
            );
            assert_eq!(s::source_revision(&sky), sky_revision);
            s::record("desired", case.name, worker, &target);
        }

        let mirror = s::mirror_frame(&light, A::Zero);
        let mirror_picks = s::picks(&mirror);
        let mirror_env = mirror.environment.clone();
        for (name, angle) in s::MIRRORS {
            let target = render(&mirror, request(None, Some(angle.radians())), worker);
            let reference = s::mirror_frame(&light, angle);
            let old = s::legacy_render(&reference, None, 0., worker);
            s::check_mirror(&target, angle);
            s::check_mirror(&old, angle);
            s::exact(&target, &old);
            assert_eq!(s::picks(&mirror), mirror_picks);
            assert_eq!(mirror.environment, mirror_env);
            s::record("desired", name, worker, &target);
        }
        for (name, angle, off_axis, intensity) in s::SKIES {
            let frame = s::sky_frame(off_axis);
            let target = render(
                &frame,
                request(Some(background(&sky, intensity, angle.radians())), None),
                worker,
            );
            let map = s::background(angle);
            let old = s::legacy_render(&frame, Some(&map), intensity, worker);
            s::check_sky(&target, angle, off_axis, intensity);
            s::exact(&target, &old);
            assert!(frame.environment.is_none());
            s::record("desired", name, worker, &target);
        }
        let both = || request(Some(background(&sky, 0.5, FRAC_PI_2)), Some(-FRAC_PI_2));
        let target = render(&base, both(), worker);
        for (name, w) in [("worker-zero", 0), ("worker-high", usize::MAX)] {
            let t = render(&base, both(), w);
            s::exact(&t, &target);
            s::record("desired", name, worker, &t);
        }
        s::exact(&ordinary, &s::legacy_render(&base, None, 0., worker));

        let beyond = f32::from_bits(PI.to_bits() + 1);
        for (name, yaw) in [
            ("nan", f32::NAN),
            ("pos-inf", f32::INFINITY),
            ("neg-inf", f32::NEG_INFINITY),
            ("above", beyond),
            ("below", -beyond),
        ] {
            reject(
                &format!("invalid-background-{name}"),
                &base,
                request(Some(background(&sky, 0.5, yaw)), Some(FRAC_PI_2)),
                E::InvalidBackgroundYaw,
                worker,
            );
            reject(
                &format!("invalid-lighting-{name}"),
                &base,
                request(Some(background(&sky, 0.5, FRAC_PI_2)), Some(yaw)),
                E::InvalidLightingYaw,
                worker,
            );
        }
        let mut bad = base.clone();
        bad.environment = None;
        reject(
            "invalid-lighting-missing",
            &bad,
            request(Some(background(&sky, 0.5, FRAC_PI_2)), Some(0.)),
            E::MissingLighting,
            worker,
        );
        let mut bad = base.clone();
        bad.environment = Some(IblData::procedural_studio(1.));
        reject(
            "invalid-lighting-procedural",
            &bad,
            request(None, Some(-0.)),
            E::UnsupportedLightingSource,
            worker,
        );
        let malformed = EnvironmentMap::EquirectangularHdr {
            width: 2,
            height: 2,
            data: vec![0.; 3].into(),
        };
        let procedural = IblData::procedural_studio(1.);
        for (name, map) in [
            ("invalid-background-procedural", &procedural.map),
            ("invalid-background-shape", &malformed),
        ] {
            reject(
                name,
                &base,
                request(Some(background(map, 1., 0.)), Some(FRAC_PI_2)),
                E::Background(B::UnsupportedSource),
                worker,
            );
        }
        for (name, intensity) in [("negative", -1.), ("nan", f32::NAN)] {
            reject(
                &format!("invalid-background-intensity-{name}"),
                &base,
                request(Some(background(&sky, intensity, 0.)), None),
                E::Background(B::InvalidIntensity),
                worker,
            );
        }
        let hot = EnvironmentMap::EquirectangularHdr {
            width: 1,
            height: 1,
            data: vec![65505., 0., 0.].into(),
        };
        reject(
            "invalid-background-range",
            &base,
            request(Some(background(&hot, 1., 0.)), None),
            E::Background(B::RadianceRange),
            worker,
        );
        reject(
            "invalid-background-ortho",
            &mirror,
            request(Some(background(&sky, 0.5, FRAC_PI_2)), None),
            E::Background(B::UnsupportedCamera),
            worker,
        );
        let mut bad = base.clone();
        bad.projection = Mat4::IDENTITY;
        bad.unjittered_projection = Mat4::IDENTITY;
        reject(
            "invalid-lighting-combined",
            &bad,
            request(None, Some(0.)),
            E::UnsupportedCamera,
            worker,
        );
        let mut bad = base.clone();
        bad.apply_subpixel_jitter([0.125, 0.]).unwrap();
        reject(
            "invalid-lighting-jitter",
            &bad,
            request(None, Some(FRAC_PI_2)),
            E::UnsupportedCamera,
            worker,
        );

        let frames: [FrameDenial; 4] = [
            ("invalid-frame-tone", |f| {
                f.post_process.tone_map = ToneMapMode::Reinhard
            }),
            ("invalid-frame-exposure", |f| f.post_process.exposure = 2.),
            ("invalid-frame-fxaa", |f| f.post_process.fxaa_enabled = true),
            ("invalid-frame-alpha", |f| f.clear[3] = 0.5),
        ];
        for (name, edit) in frames {
            let mut bad = base.clone();
            edit(&mut bad);
            reject(name, &bad, both(), E::UnsupportedFrame, worker);
        }
        let mut bad = base.clone();
        let mut lines = DebugLineBatch {
            depth_test: true,
            ..Default::default()
        };
        lines.push_line(Vec3::new(-0.25, 0., -2.), Vec3::new(0.25, 0., -2.), [1.; 4]);
        bad.debug_lines.push(lines);
        reject(
            "invalid-frame-overlay",
            &bad,
            both(),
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
            ..Default::default()
        });
        reject(
            "invalid-frame-particles",
            &bad,
            both(),
            E::UnsupportedFrame,
            worker,
        );
        let mut bad = base.clone();
        bad.splat_batches.push(SplatBatch {
            splats: vec![SplatRecord {
                position: [0., 0., -2.],
                opacity: 0.5,
                scale_or_conic: [0.125; 3],
                radius_px: 1.,
                rotation: [0., 0., 0., 1.],
                color: [1., 0., 0., 0.5],
            }]
            .into(),
            ..Default::default()
        });
        reject(
            "invalid-frame-splats",
            &bad,
            both(),
            E::UnsupportedFrame,
            worker,
        );
        let materials: [MaterialDenial; 7] = [
            ("invalid-draw-texture", |m| {
                m.texture = Some(Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap()))
            }),
            ("invalid-draw-normal", |m| {
                m.normal_texture = Some(Arc::new(
                    Texture::new(1, 1, vec![128, 128, 255, 255])
                        .unwrap()
                        .with_color_space(ColorSpace::Linear),
                ))
            }),
            ("invalid-draw-blend", |m| m.blend = true),
            ("invalid-draw-mask", |m| m.alpha_cutoff = Some(0.5)),
            ("invalid-draw-optical", |m| m.transmission = 0.5),
            ("invalid-draw-coat", |m| m.clearcoat = 0.5),
            ("invalid-draw-anisotropy", |m| m.anisotropy = 0.5),
        ];
        for (name, edit) in materials {
            let mut bad = base.clone();
            edit(Arc::make_mut(&mut bad.draws[0].material));
            reject(
                name,
                &bad,
                both(),
                E::UnsupportedDraw { draw_index: 0 },
                worker,
            );
        }
        let mut bad = base.clone();
        bad.draws[0].selected = true; // outline width zero; draw admission still required
        reject(
            "invalid-draw-selected",
            &bad,
            both(),
            E::UnsupportedDraw { draw_index: 0 },
            worker,
        );
        let mut bad = base.clone();
        bad.draws[0].shadows.cast = true;
        reject(
            "invalid-draw-caster",
            &bad,
            both(),
            E::UnsupportedDraw { draw_index: 0 },
            worker,
        );
        let mut bad = base.clone();
        let count = bad.draws[0].mesh.vertices().len();
        bad.draws[0].mesh = Arc::new(
            (*bad.draws[0].mesh)
                .clone()
                .with_skinning(vec![[0; 4]; count], vec![[1., 0., 0., 0.]; count])
                .unwrap(),
        );
        bad.draws[0].skin_index = Some(0);
        bad.skin_palettes
            .push(SkinPalette::new(vec![Mat4::IDENTITY]));
        reject(
            "invalid-draw-pose",
            &bad,
            both(),
            E::UnsupportedDraw { draw_index: 0 },
            worker,
        );
        let mut bad = base.clone();
        Arc::make_mut(&mut bad.draws[3].material).blend = true; // authored hidden draw still validates
        reject(
            "invalid-draw-hidden",
            &bad,
            request(None, Some(0.)),
            E::UnsupportedDraw { draw_index: 3 },
            worker,
        );
        let mut bad = base.clone();
        let mut shaders = Store::default();
        let handle = shaders.insert(CustomShaderSource::new(
            "R81 excluded custom",
            "@fragment fn fs_main() -> @location(0) vec4f { return vec4f(1.0); }",
        ));
        assert!(
            bad.custom_shaders
                .insert(handle, shaders.get(handle).unwrap().clone())
                .is_none()
        );
        Arc::make_mut(&mut bad.draws[0].material).shading_model =
            ShadingModel::CustomShader(handle);
        reject(
            "invalid-draw-custom",
            &bad,
            both(),
            E::UnsupportedDraw { draw_index: 0 },
            worker,
        );
        let mut bad = base.clone();
        bad.eye.x = f32::NAN;
        reject(
            "invalid-frame-camera",
            &bad,
            both(),
            E::Frame(FrameError::InvalidCamera),
            worker,
        );
        s::exact(&ordinary, &s::legacy_render(&base, None, 0., worker));
    }
    println!(
        "R81_ENV_YAW_DESIRED_TERMINAL charts=21 mirrors=5 skies=3 extra_workers=2 denials=40 workers=2 images=142 raw=284"
    );
}

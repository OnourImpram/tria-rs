//! R112 test-only CPU/GPU billboard coverage contract.
//! Portable finite nonpositive sizes are accepted but CPU projection and
//! particle-pick deliberately give them no coverage. Raw signed GPU geometry
//! must not turn a disabled negative-size instance into a visible sprite.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Frame, FrameError, ParticleBatch, ParticleInstance, SoftwareFramebuffer, Texture,
    TextureFilter, ToneMapMode,
};
use tria_wgpu::{GpuError, Options, RenderTier, Renderer};

const SIDE: u32 = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];

fn instance(x: f32, size: f32, color: [f32; 4]) -> ParticleInstance {
    ParticleInstance {
        position_size: [x, 0.0, -2.0, size],
        color,
    }
}

fn frame(texture: Option<&Arc<Texture>>, additive: bool, instances: &[ParticleInstance]) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    if !instances.is_empty() {
        frame.particle_batches.push(ParticleBatch {
            instances: instances.to_vec().into(),
            additive,
            texture: texture.cloned(),
        });
    }
    frame
}

fn counts(bytes: &[u8]) -> (usize, usize) {
    assert_eq!(bytes.len(), (SIDE * SIDE * 4) as usize);
    let mut left = 0;
    let mut right = 0;
    for (i, pixel) in bytes.as_chunks::<4>().0.iter().enumerate() {
        if *pixel != BLACK {
            if i % (SIDE as usize) < SIDE as usize / 2 {
                left += 1;
            } else {
                right += 1;
            }
        }
    }
    (left, right)
}

fn hash(bytes: &[u8]) -> u64 {
    bytes.iter().fold(0xcbf29ce484222325u64, |h, byte| {
        (h ^ u64::from(*byte)).wrapping_mul(0x100000001b3)
    })
}

fn read(
    gpu: &mut Renderer,
    mode: &str,
    name: &str,
    frame: &Frame,
    pick_left: bool,
    pick_right: bool,
) -> (Vec<u8>, Vec<u8>) {
    frame.validate().unwrap();
    let mut cpu = SoftwareFramebuffer::new(SIDE, SIDE).unwrap();
    cpu.render_with_workers(frame, 1).unwrap();
    let mut many = SoftwareFramebuffer::new(SIDE, SIDE).unwrap();
    many.render_with_workers(frame, 4).unwrap();
    assert_eq!(cpu.pixels(), many.pixels());
    assert_eq!(cpu.depth(), many.depth());
    let left = frame
        .pick_particle_pixel([16, 32], [SIDE, SIDE])
        .unwrap()
        .is_some();
    let right = frame
        .pick_particle_pixel([48, 32], [SIDE, SIDE])
        .unwrap()
        .is_some();
    assert_eq!((left, right), (pick_left, pick_right));
    let cpu = cpu.pixels().as_flattened().to_vec();
    let image = gpu.render_to_rgba(frame, SIDE, SIDE).unwrap();
    gpu.check_errors().unwrap();
    let (cl, cr) = counts(&cpu);
    let (gl, gr) = counts(&image.rgba);
    println!(
        "R112_PARTICLE_SIZE_ROW tier={:?} mode={mode} name={name} cpu_left={cl} cpu_right={cr} gpu_left={gl} gpu_right={gr} pick_left={left} pick_right={right} cpu_fnv={:016x} gpu_fnv={:016x}",
        gpu.tier(),
        hash(&cpu),
        hash(&image.rgba)
    );
    (cpu, image.rgba)
}

#[test]
#[ignore = "requires a native GPU or software adapter"]
fn r112_nonpositive_particle_size_must_not_render() {
    let sprite = Arc::new(
        Texture::new(1, 1, vec![255, 255, 255, 255])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    );
    let red = [1.0, 0.0, 0.0, 1.0];
    let green = [0.0, 1.0, 0.0, 1.0];
    let left = instance(-0.5, 0.25, red);
    let right = instance(0.5, 0.25, green);
    let zero = instance(-0.5, 0.0, red);
    let minus_zero = instance(-0.5, -0.0, red);
    let negative = instance(-0.5, -0.25, red);
    let baseline = frame(None, false, &[]);
    let mut observations = Vec::new();
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let expected = if force_tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        };
        assert_eq!(gpu.tier(), expected);
        assert_eq!(gpu.sample_count(), 1);
        println!(
            "R112_PARTICLE_SIZE_ADAPTER tier={:?} {:?}",
            gpu.tier(),
            gpu.adapter_info()
        );
        for (mode, texture, additive) in [
            ("plain-alpha", None, false),
            ("plain-additive", None, true),
            ("textured-alpha", Some(&sprite), false),
            ("textured-additive", Some(&sprite), true),
        ] {
            let mut capture = |name: &str, instances: &[ParticleInstance], l: bool, r: bool| {
                read(
                    &mut gpu,
                    mode,
                    name,
                    &frame(texture, additive, instances),
                    l,
                    r,
                )
            };
            let (cpu_blank, blank) = capture("blank", &[], false, false);
            assert!(cpu_blank.as_chunks::<4>().0.iter().all(|p| *p == BLACK));
            assert!(blank.as_chunks::<4>().0.iter().all(|p| *p == BLACK));
            let (cl, gl) = capture("positive-left", &[left], true, false);
            assert!(counts(&cl).0 > 0 && counts(&gl).0 > 0);
            assert_eq!((counts(&cl).1, counts(&gl).1), (0, 0));
            let (cr, gr) = capture("positive-right", &[right], false, true);
            assert!(counts(&cr).1 > 0 && counts(&gr).1 > 0);
            assert_eq!((counts(&cr).0, counts(&gr).0), (0, 0));
            let (cz, gz) = capture("zero", &[zero], false, false);
            assert_eq!(cz, cpu_blank);
            assert_eq!(gz, blank);
            let (cmz, gmz) = capture("minus-zero", &[minus_zero], false, false);
            assert_eq!(cmz, cpu_blank);
            assert_eq!(gmz, blank);
            let (cn, gn) = capture("negative", &[negative], false, false);
            assert_eq!(cn, cpu_blank);
            let (cm, gm) = capture("mixed", &[negative, right], false, true);
            assert_eq!(cm, cr);
            // Independently retain the valid right image, not only its count.
            for (row, reference) in gm
                .as_chunks::<{ SIDE as usize * 4 }>()
                .0
                .iter()
                .zip(gr.as_chunks::<{ SIDE as usize * 4 }>().0.iter())
            {
                assert_eq!(&row[SIDE as usize * 2..], &reference[SIDE as usize * 2..]);
            }
            let (crec, grec) = capture("recovery", &[right], false, true);
            assert_eq!(crec, cr);
            assert_eq!(grec, gr);
            observations.push((gn == blank, gm == gr, counts(&gn).0, counts(&gm).0));
        }
        let invalid = frame(None, false, &[instance(0.0, f32::NAN, red)]);
        assert!(matches!(invalid.validate(), Err(FrameError::InvalidBatch)));
        assert!(matches!(
            gpu.render_to_rgba(&invalid, SIDE, SIDE),
            Err(GpuError::Frame(FrameError::InvalidBatch))
        ));
        gpu.check_errors().unwrap();
        let recovered = gpu.render_to_rgba(&baseline, SIDE, SIDE).unwrap();
        assert!(
            recovered
                .rgba
                .as_chunks::<4>()
                .0
                .iter()
                .all(|p| *p == BLACK)
        );
        println!(
            "R112_PARTICLE_SIZE_DENIAL tier={:?} typed=true recovered=true",
            gpu.tier()
        );
    }
    // Complete both negotiated tiers and all healthy references before a
    // single deterministic OLD-red assertion. No timing or physical claim.
    assert_eq!(
        observations,
        vec![(true, true, 0, 0); 8],
        "R112_NONPOSITIVE_PARTICLE_SIZE_MUST_NOT_RENDER"
    );
}

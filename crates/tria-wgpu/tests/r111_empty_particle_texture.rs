//! R111 native test-only witness for cold decoded sprite residency.
//! Prepared skips zero-instance batches; they should not start a cold decoded
//! texture allocation, but extent errors and real consumers remain observable.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Frame, ParticleBatch, ParticleInstance, Texture, TextureFilter, ToneMapMode,
};
use tria_wgpu::{GpuError, Options, RenderTier, RenderedImage, Renderer};

const SIZE: u32 = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];

fn sprite(pixel: [u8; 4]) -> Arc<Texture> {
    Arc::new(
        Texture::new(2, 2, pixel.repeat(4))
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}

fn frame(batches: &[(&Arc<Texture>, usize)]) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    for &(texture, count) in batches {
        frame.particle_batches.push(ParticleBatch {
            instances: vec![
                ParticleInstance {
                    position_size: [0.0, 0.0, -2.0, 0.25],
                    color: [1.0, 1.0, 1.0, 1.0],
                };
                count
            ]
            .into(),
            additive: false,
            texture: Some(texture.clone()),
        });
    }
    frame.validate().unwrap();
    frame
}

fn metrics(image: &RenderedImage) -> (u32, usize) {
    (image.stats.texture_uploads, image.stats.resident_textures)
}

fn read(gpu: &mut Renderer, name: &str, batches: &[(&Arc<Texture>, usize)]) -> RenderedImage {
    let image = gpu.render_to_rgba(&frame(batches), SIZE, SIZE).unwrap();
    assert_eq!(image.rgba.len(), (SIZE * SIZE * 4) as usize);
    let pixels = image
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .filter(|p| **p != BLACK)
        .count();
    let hash = image.rgba.iter().fold(0xcbf29ce484222325u64, |h, byte| {
        (h ^ u64::from(*byte)).wrapping_mul(0x100000001b3)
    });
    let (uploads, resident) = metrics(&image);
    println!(
        "R111_SPRITE_ROW tier={:?} name={name} uploads={uploads} resident={resident} pixels={pixels} fnv={hash:016x}",
        gpu.tier()
    );
    gpu.check_errors().unwrap();
    image
}

#[test]
#[ignore = "requires a genuine native GPU or software adapter"]
fn r111_cold_decoded_empty_particle_texture_has_no_residency_or_upload() {
    let a = sprite([255, 255, 255, 255]);
    let b = sprite([255, 64, 0, 255]);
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
            "R111_SPRITE_ADAPTER tier={:?} {:?}",
            gpu.tier(),
            gpu.adapter_info()
        );
        gpu.clear_cache();
        let baseline = read(&mut gpu, "baseline", &[]);
        assert_eq!(metrics(&baseline), (0, 0));
        assert!(baseline.rgba.as_chunks::<4>().0.iter().all(|p| *p == BLACK));

        let cold = read(&mut gpu, "cold_empty", &[(&a, 0)]);
        let repeat = read(&mut gpu, "repeat_empty", &[(&a, 0)]);
        assert_eq!(cold.rgba, baseline.rgba);
        assert_eq!(repeat.rgba, baseline.rgba);
        let active = read(&mut gpu, "activate", &[(&a, 1)]);
        assert_ne!(active.rgba, baseline.rgba);
        let warm = read(&mut gpu, "warm", &[(&a, 1)]);
        assert_eq!(metrics(&warm), (0, 1));
        assert_eq!(warm.rgba, active.rgba);
        let retained = read(&mut gpu, "resident_empty", &[(&a, 0)]);
        assert_eq!(metrics(&retained), (0, 1));
        assert_eq!(retained.rgba, baseline.rgba);

        gpu.clear_cache();
        let reference = read(&mut gpu, "active_reference", &[(&a, 1)]);
        assert_eq!(metrics(&reference), (1, 1));
        assert_eq!(reference.rgba, active.rgba);

        gpu.clear_cache();
        let mixed = read(&mut gpu, "mixed_distinct", &[(&a, 0), (&b, 1)]);
        gpu.clear_cache();
        let b_reference = read(&mut gpu, "b_reference", &[(&b, 1)]);
        assert_eq!(metrics(&b_reference), (1, 1));
        assert_ne!(b_reference.rgba, baseline.rgba);
        assert_ne!(b_reference.rgba, reference.rgba);
        assert_eq!(mixed.rgba, b_reference.rgba);

        gpu.clear_cache();
        let alias = read(&mut gpu, "shared_source", &[(&b, 0), (&b, 1)]);
        assert_eq!(metrics(&alias), (1, 1));
        assert_eq!(alias.rgba, b_reference.rgba);

        gpu.clear_cache();
        let max = gpu.device().limits().max_texture_dimension_2d;
        let width = max.checked_add(1).unwrap();
        let too_wide = Arc::new(Texture::new(width, 1, vec![255; width as usize * 4]).unwrap());
        match gpu.render_to_rgba(&frame(&[(&too_wide, 0)]), SIZE, SIZE) {
            Err(GpuError::Size {
                width: w,
                height: h,
                max: m,
            }) => {
                assert_eq!((w, h, m), (width, 1, max));
            }
            other => panic!("unexpected empty sprite extent result: {other:?}"),
        }
        println!(
            "R111_SPRITE_EXTENT tier={:?} width={width} height=1 max={max} typed=true",
            gpu.tier()
        );
        gpu.check_errors().unwrap();
        let recovered = read(&mut gpu, "recovered", &[(&a, 1)]);
        assert_eq!(metrics(&recovered), (1, 1));
        assert_eq!(recovered.rgba, reference.rgba);

        observations.extend([
            metrics(&cold),
            metrics(&repeat),
            metrics(&active),
            metrics(&mixed),
        ]);
    }
    // Complete both negotiated tiers and every healthy image comparison before
    // classifying the target transition.
    assert_eq!(
        observations,
        [(0, 0), (0, 0), (1, 1), (1, 1)].repeat(2),
        "R111_COLD_EMPTY_DECODED_TEXTURE_MUST_NOT_ALLOCATE"
    );
}

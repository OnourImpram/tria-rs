//! Supplemental index-order, camera, depth and bounded fallback controls.
use super::{ParticleBandIndex, ParticleBatch, ParticleInstance, split};
use crate::{Frame, SoftwareFramebuffer, Texture, ToneMapMode};
use std::sync::Arc;
use tria_math::{Mat4, Vec3};

const W: usize = 128;
const H: usize = 512;

fn particle(x: f32, y: f32, z: f32, size: f32, color: [f32; 4]) -> ParticleInstance {
    ParticleInstance {
        position_size: [x, y, z, size],
        color,
    }
}

fn batch(instances: Vec<ParticleInstance>, textured: bool, additive: bool) -> ParticleBatch {
    ParticleBatch {
        instances: instances.into(),
        additive,
        texture: textured.then(|| Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap())),
    }
}

fn base() -> Frame {
    let mut f = Frame::new(Mat4::IDENTITY, Vec3::Z);
    f.clear = [0.0, 0.0, 0.0, 1.0];
    f.post_process.tone_map = ToneMapMode::Linear;
    f
}

#[test]
fn r104_particle_band_safety_crossing_order_and_depth() {
    let mut f = base();
    for (textured, additive, c) in [
        (true, false, [1.0, 0.0, 0.0, 0.01]),
        (false, true, [0.0, 0.0, 1.0, 0.01]),
    ] {
        let y = 1.0 - 16.0 / H as f32;
        let four = [
            particle(0.0, y, 0.25, 1.0 / 64.0, c),
            particle(10.0, y, 0.25, 1.0 / 64.0, c),
            particle(0.0, y, 0.25, 0.0, c),
            particle(0.0, y, 1.0, 1.0 / 64.0, c),
        ];
        f.particle_batches
            .push(batch(four.repeat(128), textured, additive));
    }
    f.validate().unwrap();
    let index = ParticleBandIndex::prepare(&f, W, H, 17).unwrap();
    assert_eq!(index.entries.len(), 512);
    assert_eq!(index.bands.len(), 64);
    let expected: Vec<_> = (0..512).collect();
    assert_eq!(index.bands[0], expected);
    assert_eq!(index.bands[1], expected);
    assert!(index.bands[2..].iter().all(Vec::is_empty));
    let mut depth = vec![1.0_f32; W * H];
    // Strict depth equality must reject the first visible occurrence.
    depth[7 * W + 63] = 0.25;
    let mut direct_depth = depth.clone();
    let mut indexed_depth = depth.clone();
    let clear = [0.0, 0.0, 0.0, 1.0];
    let mut direct = vec![clear; W * H];
    let mut indexed = direct.clone();
    for mut band in split(W, H, 17, &mut direct_depth, &mut direct) {
        band.draw_particles(&f);
    }
    for mut band in split(W, H, 17, &mut indexed_depth, &mut indexed) {
        band.draw_indexed_particles(&index);
    }
    assert!(
        direct
            .iter()
            .zip(&indexed)
            .all(|(a, b)| a.map(f32::to_bits) == b.map(f32::to_bits))
    );
    assert_eq!(direct_depth, depth);
    assert_eq!(indexed_depth, depth);
    assert_eq!(indexed[7 * W + 63], clear);
    assert!(indexed[7 * W + 64][0] > 0.0 && indexed[7 * W + 64][2] > 0.0);
    println!("R104_PARTICLE_SAFETY_ORDER_DEPTH_PASSED");
}

#[test]
fn r104_particle_band_safety_camera_and_caps() {
    let eye = Vec3::new(1.0, 2.0, 4.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let projection =
        Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, W as f32 / H as f32, 0.5, 8.0)
            .unwrap();
    let mut f = Frame::new_with_camera(view, projection, eye);
    let p = particle(0.0, 0.0, 0.0, 0.02, [1.0, 0.2, 0.4, 0.1]);
    f.particle_batches.push(batch(vec![p; 1024], true, false));
    f.validate().unwrap();
    assert!(ParticleBandIndex::prepare(&f, W, H, 1).is_none());
    let index = ParticleBandIndex::prepare(&f, W, H, 17).unwrap();
    assert_eq!(index.entries.len(), 1024);
    let mut direct = SoftwareFramebuffer::new(W as u32, H as u32).unwrap();
    let mut indexed = SoftwareFramebuffer::new(W as u32, H as u32).unwrap();
    direct.render_with_workers(&f, 1).unwrap();
    indexed.render_with_workers(&f, 17).unwrap();
    assert_eq!(direct.rgba8(), indexed.rgba8());
    assert_eq!(direct.depth(), indexed.depth());

    let mut capped = base();
    let full = particle(0.0, 0.0, 0.5, 2.0, [1.0; 4]);
    // 4097 full-height occurrences × 64 bands > 262144 references.
    capped
        .particle_batches
        .push(batch(vec![full; 4097], true, false));
    assert!(ParticleBandIndex::prepare(&capped, W, H, 17).is_none());
    let mut sparse = base();
    sparse
        .particle_batches
        .push(batch(vec![full; 1023], true, false));
    assert!(ParticleBandIndex::prepare(&sparse, W, H, 17).is_none());
    let mut oversized = base();
    oversized
        .particle_batches
        .push(batch(vec![full; 65_537], true, false));
    assert!(ParticleBandIndex::prepare(&oversized, W, H, 17).is_none());
    println!("R104_PARTICLE_SAFETY_CAMERA_CAPS_PASSED");
}

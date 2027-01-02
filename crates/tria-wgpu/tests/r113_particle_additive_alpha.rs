//! Test-only R113: additive particle RGB preserves existing destination alpha.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Frame, ParticleBatch, ParticleInstance, SoftwareFramebuffer, Texture,
    TextureFilter, ToneMapMode,
};
use tria_wgpu::{Options, RenderTier, Renderer};

const SIDE: u32 = 64;
const CASES: [&str; 7] = [
    "blank",
    "ordinary",
    "ordinary2",
    "additive",
    "mixed",
    "zero",
    "recovery",
];

fn authored_frame(clear: f32, sprite: Option<&Arc<Texture>>, case: &str) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut f = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    f.clear = [0.0, 0.0, 0.0, clear];
    f.post_process.tone_map = ToneMapMode::Linear;
    let add = |f: &mut Frame, additive, color| {
        f.particle_batches.push(ParticleBatch {
            instances: vec![ParticleInstance {
                position_size: [0.0, 0.0, -2.0, 0.25],
                color,
            }]
            .into(),
            additive,
            texture: sprite.cloned(),
        });
    };
    let green = [0.0, 1.0, 0.0, 0.5];
    let red = [1.0, 0.0, 0.0, 0.5];
    match case {
        "blank" => {}
        "ordinary" | "recovery" => add(&mut f, false, green),
        "ordinary2" => {
            add(&mut f, false, green);
            add(&mut f, false, red);
        }
        "additive" => add(&mut f, true, red),
        "mixed" => {
            add(&mut f, false, green);
            add(&mut f, true, red);
        }
        "zero" => add(&mut f, true, [1.0, 0.0, 0.0, 0.0]),
        _ => unreachable!(),
    }
    f
}

fn bytes(gpu: &mut Renderer, f: &Frame) -> [Vec<u8>; 2] {
    f.validate().unwrap();
    let mut cpu = SoftwareFramebuffer::new(SIDE, SIDE).unwrap();
    cpu.render_with_workers(f, 1).unwrap();
    let mut many = SoftwareFramebuffer::new(SIDE, SIDE).unwrap();
    many.render_with_workers(f, 4).unwrap();
    assert_eq!(cpu.pixels(), many.pixels());
    assert_eq!(cpu.depth(), many.depth());
    let image = gpu.render_to_rgba(f, SIDE, SIDE).unwrap();
    gpu.check_errors().unwrap();
    assert_eq!((image.width, image.height), (SIDE, SIDE));
    [cpu.pixels().as_flattened().to_vec(), image.rgba]
}

fn alpha_diff(a: &[u8], b: &[u8]) -> usize {
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(x, y)| x[3] != y[3])
        .count()
}

fn same_rgb(a: &[u8], b: &[u8]) -> bool {
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .all(|(x, y)| x[..3] == y[..3])
}

fn hash(b: &[u8]) -> u64 {
    b.iter().fold(0xcbf29ce484222325u64, |h, byte| {
        (h ^ u64::from(*byte)).wrapping_mul(0x100000001b3)
    })
}

#[test]
#[ignore = "requires an actual native GPU or software adapter"]
fn r113_additive_particle_alpha_preserves_destination() {
    let sprite = Arc::new(
        Texture::new(1, 1, vec![255, 255, 255, 255])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    );
    let raw = std::env::var_os("TRIA_R113_RAW");
    if let Some(path) = &raw {
        std::fs::create_dir_all(path).unwrap();
    }
    let mut bad = 0;
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let tier = if force_tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        };
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), 1);
        let hdr = gpu.hdr_format();
        assert!(matches!(
            hdr,
            wgpu::TextureFormat::Rgba16Float | wgpu::TextureFormat::Rgba8Unorm
        ));
        println!(
            "R113_PARTICLE_ALPHA_ADAPTER tier={tier:?} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        for (mode, tex) in [("plain", None), ("textured", Some(&sprite))] {
            let mut opaque: Vec<[Vec<u8>; 2]> = Vec::new();
            for (label, clear, base, once, twice) in [
                ("opaque", 1.0, 255, 255, 255),
                ("transparent", 0.0, 0, 128, 191),
                ("partial", 0.25, 64, 159, 207),
            ] {
                let mut bank = Vec::new();
                for case in CASES {
                    let result = bytes(&mut gpu, &authored_frame(clear, tex, case));
                    for (backend, b) in ["cpu", "gpu"].into_iter().zip(&result) {
                        assert_eq!(b.len(), (SIDE * SIDE * 4) as usize);
                        if let Some(path) = &raw {
                            std::fs::write(
                                std::path::Path::new(path)
                                    .join(format!("{tier:?}-{mode}-{label}-{case}-{backend}.rgba")),
                                b,
                            )
                            .unwrap();
                        }
                    }
                    bank.push(result);
                }
                for backend in 0..2 {
                    let blank = &bank[0][backend];
                    let ordinary = &bank[1][backend];
                    let ordinary2 = &bank[2][backend];
                    let additive = &bank[3][backend];
                    let mixed = &bank[4][backend];
                    assert_eq!(&bank[5][backend], blank);
                    assert_eq!(&bank[6][backend], ordinary);
                    assert!(
                        blank
                            .as_chunks::<4>()
                            .0
                            .iter()
                            .all(|p| *p == [0, 0, 0, base])
                    );
                    let mut positive = 0;
                    for (i, p) in ordinary.as_chunks::<4>().0.iter().enumerate() {
                        let x = i % SIDE as usize;
                        let y = i / SIDE as usize;
                        let inside = (24..40).contains(&x) && (24..40).contains(&y);
                        let q = ordinary2.as_chunks::<4>().0[i];
                        let a = additive.as_chunks::<4>().0[i];
                        let m = mixed.as_chunks::<4>().0[i];
                        assert_eq!(p[0], 0);
                        assert_eq!(p[2], 0);
                        assert_eq!(q[2], 0);
                        assert_eq!(a[1], 0);
                        assert_eq!(a[2], 0);
                        assert_eq!(m[2], 0);
                        if !inside {
                            assert_eq!(
                                (*p, q, a, m),
                                (
                                    [0, 0, 0, base],
                                    [0, 0, 0, base],
                                    [0, 0, 0, base],
                                    [0, 0, 0, base]
                                )
                            );
                        } else if p[1] > 0 {
                            positive += 1;
                            assert!(a[0] > 0 && m[0] > 0 && m[1] > 0);
                        }
                        if mode == "textured" {
                            let expected_once = if inside { once } else { base };
                            let expected_twice = if inside { twice } else { base };
                            let tolerance =
                                u8::from(backend == 1 && hdr == wgpu::TextureFormat::Rgba8Unorm);
                            assert!(p[3].abs_diff(expected_once) <= tolerance);
                            assert!(q[3].abs_diff(expected_twice) <= tolerance);
                        }
                    }
                    assert!(positive > 0);
                    if mode == "textured" {
                        assert_eq!(positive, 256);
                    }
                    let center = ((SIDE / 2 * SIDE + SIDE / 2) * 4) as usize;
                    if label != "opaque" {
                        assert!(ordinary[center + 3] > base);
                        assert!(ordinary2[center + 3] > ordinary[center + 3]);
                    }
                    if label == "opaque" {
                        assert!(bank.iter().all(|row| {
                            row[backend].as_chunks::<4>().0.iter().all(|p| p[3] == 255)
                        }));
                    } else {
                        for (current, reference) in bank.iter().zip(&opaque) {
                            assert!(same_rgb(&current[backend], &reference[backend]));
                        }
                    }
                    let d1 = alpha_diff(additive, blank);
                    let d2 = alpha_diff(mixed, ordinary);
                    if backend == 0 || label == "opaque" {
                        assert_eq!((d1, d2), (0, 0));
                    } else {
                        bad += usize::from(d1 != 0) + usize::from(d2 != 0);
                    }
                    println!(
                        "R113_PARTICLE_ALPHA_ROW tier={tier:?} mode={mode} clear={label} backend={} additive_diff={d1} mixed_diff={d2} positive={positive} hashes={}",
                        ["cpu", "gpu"][backend],
                        bank.iter()
                            .map(|row| format!("{:016x}", hash(&row[backend])))
                            .collect::<Vec<_>>()
                            .join(",")
                    );
                }
                if label == "opaque" {
                    opaque = bank;
                }
            }
        }
    }
    println!("R113_PARTICLE_ALPHA_TERMINAL targets=16 bad={bad}");
    assert_eq!(bad, 0, "R113_ADDITIVE_PARTICLE_DESTINATION_ALPHA");
}

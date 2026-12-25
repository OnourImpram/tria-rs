//! A projected 3DGS conic is Y-up in pixel coordinates, including its xy term.
//! Test the same SplatCloud-produced records in the CPU and real GPU renderers.
#![cfg(not(target_arch = "wasm32"))]
use tria_math::{Mat4, Quat, Vec3};
use tria_render::{Frame, SoftwareFramebuffer, SplatBatch, SplatRecord, ToneMapMode};
use tria_splats::{GaussianSplat, SplatCloud};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 65;
const CENTER: u32 = SIZE / 2;
const OFFSET: u32 = 5;

// An odd viewport puts the optical center exactly on a pixel center.
// right/up in top-left images is (+5,-5); in NDC it is (+5,+5).
const PIXELS: [(u32, u32); 3] = [
    (CENTER, CENTER),
    (CENTER + OFFSET, CENTER - OFFSET),
    (CENTER + OFFSET, CENTER + OFFSET),
];

fn scene(angle: f32, isotropic: bool) -> (Frame, [f32; 3], [f32; 2]) {
    let eye = Vec3::new(0.0, 0.0, 3.0);
    let view = Mat4::look_at_rh(eye, Vec3::ZERO, Vec3::Y).unwrap();
    let proj = Mat4::perspective_rh_zo(1., 1., 0.1, 10.).unwrap();
    let cloud = SplatCloud::from_splats(vec![GaussianSplat {
        position: Vec3::ZERO,
        scale: if isotropic {
            Vec3::new(0.24, 0.24, 0.08)
        } else {
            Vec3::new(0.45, 0.055, 0.08)
        },
        rotation: Quat::from_axis_angle(Vec3::Z, angle).unwrap(),
        opacity: 0.9,
        color: [1.0, 0.0, 0.0],
    }]);
    let projected = cloud.project_and_sort(view, proj, SIZE, SIZE, 0.05);
    assert_eq!(projected.len(), 1);
    let p = projected[0];
    assert!(p.ndc_pos[0].abs() < 1e-6 && p.ndc_pos[1].abs() < 1e-6);
    assert!((p.ndc_pos[2] - 3.0).abs() < 1e-6);
    assert!(p.radius_px > 8.0);
    let [a, b, c] = p.conic;
    assert!((a - c).abs() < 1e-5);
    let alpha = |dy: f32| {
        let dx = OFFSET as f32;
        p.rgba[3] * (-0.5 * (a * dx * dx + 2.0 * b * dx * dy + c * dy * dy)).exp()
    };
    let analytical = [alpha(OFFSET as f32), alpha(-(OFFSET as f32))];
    if isotropic {
        assert!(b.abs() < 1e-5);
        assert!((analytical[0] - analytical[1]).abs() < 1e-5);
        assert!(analytical[0] > 0.2);
    } else if angle > 0.0 {
        assert!(b < -0.1);
        assert!(analytical[0] > 0.5 && analytical[1] < 0.004);
    } else {
        assert!(b > 0.1);
        assert!(analytical[1] > 0.5 && analytical[0] < 0.004);
    }
    let mut f = Frame::new_with_camera(view, proj, eye);
    f.clear = [0., 0., 0., 1.];
    f.post_process.tone_map = ToneMapMode::Linear;
    f.splat_batches.push(SplatBatch {
        splats: vec![SplatRecord {
            position: p.ndc_pos,
            opacity: p.rgba[3],
            scale_or_conic: p.conic,
            radius_px: p.radius_px,
            rotation: [0., 0., 0., 1.],
            color: p.rgba,
        }]
        .into(),
        projected: true,
        model: Mat4::IDENTITY,
    });
    (f, p.conic, analytical)
}

fn sample(image: &[[u8; 4]]) -> [[u8; 4]; 3] {
    assert_eq!(image.len(), (SIZE * SIZE) as usize);
    PIXELS.map(|(x, y)| image[(y * SIZE + x) as usize])
}

fn sample_gpu(image: &[u8]) -> [[u8; 4]; 3] {
    assert_eq!(image.len(), (4 * SIZE * SIZE) as usize);
    PIXELS.map(|(x, y)| {
        let i = (4 * (y * SIZE + x)) as usize;
        image[i..i + 4].try_into().unwrap()
    })
}

fn raw_evidence(backend: &str, angle: f32, isotropic: bool, rgba: &[u8]) {
    if let Some(dir) = std::env::var_os("TRIA_EWA_EVIDENCE_DIR") {
        let case = if isotropic {
            "isotropic"
        } else if angle > 0.0 {
            "plus"
        } else {
            "minus"
        };
        let path = std::path::PathBuf::from(dir).join(format!("{backend}-{case}.rgba"));
        std::fs::write(path, rgba).unwrap();
    }
}

fn check(label: &str, samples: [[[u8; 4]; 3]; 3]) {
    for pixels in samples {
        assert!(
            pixels[0][0] > 150,
            "{label}: missing central splat {pixels:?}"
        );
        for p in pixels {
            assert!(
                p[1] <= 2 && p[2] <= 2 && p[3] == 255,
                "{label}: wrong color/background {p:?}"
            );
        }
    }
    let iso = samples[0];
    assert!(
        iso[1][0] > 80 && iso[1][0].abs_diff(iso[2][0]) <= 2,
        "{label}: isotropic b=0 control {iso:?}"
    );
    let plus = samples[1];
    let minus = samples[2];
    assert!(
        plus[1][0] > 100 && plus[2][0] <= 5 && minus[2][0] > 100 && minus[1][0] <= 5,
        "{label}: PROJECTED_CONIC_Y_UP plus={plus:?} minus={minus:?}; expected brighter right/up for +45 and right/down for -45"
    );
}

const CASES: [(f32, bool); 3] = [
    (0.0, true),
    (core::f32::consts::FRAC_PI_4, false),
    (-core::f32::consts::FRAC_PI_4, false),
];

#[test]
fn cpu_projected_anisotropic_conic_uses_y_up() {
    let samples = CASES.map(|(angle, iso)| {
        let (f, conic, analytic) = scene(angle, iso);
        let mut cpu = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        cpu.render(&f).unwrap();
        raw_evidence("cpu-native", angle, iso, cpu.pixels().as_flattened());
        let got = sample(cpu.pixels());
        println!("CPU angle={angle} isotropic={iso} conic={conic:?} analytic_alpha={analytic:?} actual={got:?}");
        got
    });
    check("CPU", samples);
}

#[test]
#[ignore = "requires real GPU adapter"]
fn gpu_projected_anisotropic_conic_uses_y_up() {
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        let label = gpu.backend_label();
        let tier = if force_tier1 {
            RenderTier::WebGl2Downlevel
        } else {
            RenderTier::WebGpuFull
        };
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), 1);
        println!("ADAPTER {label}: {:?}", gpu.adapter_info());
        if std::env::var_os("TRIA_EWA_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        }
        let backend = if force_tier1 { "gpu-tier1" } else { "gpu-full" };
        let samples = CASES.map(|(angle, iso)| {
            let (f, conic, analytic) = scene(angle, iso);
            let img = gpu.render_to_rgba(&f, SIZE, SIZE).unwrap();
            raw_evidence(backend, angle, iso, &img.rgba);
            let got = sample_gpu(&img.rgba);
            println!("{label} force_tier1={force_tier1} angle={angle} isotropic={iso} conic={conic:?} analytic_alpha={analytic:?} actual={got:?}");
            got
        });
        check(&label, samples);
    }
}

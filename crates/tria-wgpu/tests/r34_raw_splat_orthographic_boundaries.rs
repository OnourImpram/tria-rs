//! R34 finite orthographic scale boundaries. The original zoom contract
//! fixture remains unchanged. Unknown camera and nonrepresentable scaled
//! intermediate footprints preserve the established safe legacy fallback.
#![cfg(not(target_arch = "wasm32"))]

use tria_math::{Mat4, Vec3};
use tria_render::{Frame, SoftwareFramebuffer, SplatBatch, SplatRecord, ToneMapMode};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

fn projection(bounds: [f32; 4]) -> Mat4 {
    let [l, r, b, t] = bounds;
    Mat4::orthographic_rh_zo(l, r, b, t, 0.0, 4.0).unwrap()
}

fn frame(projection: Mat4) -> Frame {
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

#[test]
fn orthographic_raw_splat_scale_and_finite_footprint_boundaries() {
    let unit = projection([-1.0, 1.0, -1.0, 1.0]);
    let zoom = projection([-0.5, 0.5, -1.0, 1.0]);
    let flipped = projection([0.5, -0.5, 1.0, -1.0]);
    assert_eq!(frame(unit).raw_splat_orthographic_scales(), None);
    assert_eq!(
        frame(zoom).raw_splat_orthographic_scales(),
        Some([2.0, 1.0])
    );
    assert_eq!(
        frame(flipped).raw_splat_orthographic_scales(),
        Some([2.0, 1.0])
    );

    let perspective = Mat4::perspective_rh_zo(1.0, 1.0, 0.5, 8.0).unwrap();
    assert_eq!(frame(perspective).raw_splat_orthographic_scales(), None);
    let mut custom = zoom;
    custom.elements[4] = 0.125;
    assert_eq!(frame(custom).raw_splat_orthographic_scales(), None);
    let mut nonstandard_depth = zoom;
    nonstandard_depth.elements[14] = 0.25;
    assert_eq!(
        frame(nonstandard_depth).raw_splat_orthographic_scales(),
        None
    );
    assert_eq!(frame(Mat4::IDENTITY).raw_splat_orthographic_scales(), None);
    let mut combined = Frame::new(zoom, Vec3::ZERO);
    assert_eq!(combined.raw_splat_orthographic_scales(), None);
    combined
        .apply_subpixel_jitter([0.03125, -0.015625])
        .unwrap();
    assert_eq!(combined.raw_splat_orthographic_scales(), None);
    combined.apply_subpixel_jitter([0.0; 2]).unwrap();
    assert_eq!(combined.raw_splat_orthographic_scales(), None);

    let mut camera = frame(zoom);
    camera.apply_subpixel_jitter([0.03125, -0.015625]).unwrap();
    assert_eq!(camera.raw_splat_orthographic_scales(), Some([2.0, 1.0]));
    camera.apply_subpixel_jitter([0.0; 2]).unwrap();
    assert_eq!(camera.raw_splat_orthographic_scales(), Some([2.0, 1.0]));

    let (conic, radius) =
        Frame::raw_splat_orthographic_footprint([2.0, 1.0], [4.0; 2], 64.0).unwrap();
    let vx = 64.0_f32 + 0.3;
    let vy = 16.0_f32 + 0.3;
    let det = vx * vy;
    assert_eq!(conic, [vy / det, 0.0, vx / det]);
    assert_eq!(radius, 3.0 * vx.sqrt());

    // These are finite stored projection coefficients. Do not accept a
    // scaled sigma that overflows, or two finite variances whose product
    // cannot be represented. The caller can retain its old finite footprint.
    assert!(Frame::raw_splat_orthographic_footprint([f32::MAX, 1.0], [4.0; 2], 64.0).is_none());
    let scale = 1.0e10_f32;
    let variance = (4.0 * scale).powi(2) + 0.3;
    assert!(variance.is_finite() && !(variance * variance).is_finite());
    assert!(Frame::raw_splat_orthographic_footprint([scale; 2], [4.0; 2], 64.0).is_none());
    // Tiny finite axes still have a finite positive .3 low-pass footprint.
    let tiny =
        Frame::raw_splat_orthographic_footprint([f32::MIN_POSITIVE; 2], [4.0; 2], 64.0).unwrap();
    assert!(tiny.0[0].is_finite() && tiny.0[0] > 0.0);
    assert!(tiny.0[2].is_finite() && tiny.0[2] > 0.0);
    assert!(tiny.1.is_finite() && tiny.1 >= 1.0);
    assert!(Frame::raw_splat_orthographic_footprint([f32::NAN, 1.0], [4.0; 2], 64.0).is_none());
    println!(
        "R34_ORTHO_BOUNDARY_MATH canonical=true unit=true flipped=true perspective=true custom=true combined=true jitter=true sigma_overflow=true determinant_overflow=true tiny_finite=true"
    );
}

fn raw(projection: Mat4, scale: f32) -> Frame {
    let mut f = frame(projection);
    f.splat_batches.push(SplatBatch {
        splats: vec![SplatRecord {
            position: [0.0, 0.0, -2.0],
            opacity: 0.8,
            scale_or_conic: [scale; 3],
            radius_px: 0.0,
            rotation: [0.0, 0.0, 0.0, 1.0],
            color: [1.0, 0.0, 0.0, 0.8],
        }]
        .into(),
        projected: false,
        model: Mat4::IDENTITY,
    });
    f
}

struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<f32>>,
}

impl Capture {
    fn count(&self) -> usize {
        self.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|&&p| p != [0, 0, 0, 255])
            .count()
    }
    fn diff(&self, other: &Self) -> usize {
        assert_eq!(self.rgba.len(), other.rgba.len());
        self.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .zip(other.rgba.as_chunks::<4>().0)
            .filter(|(a, b)| a != b)
            .count()
    }
}

fn boundary_cases(mode: &str, render: &mut impl FnMut(&Frame) -> Capture) {
    let unit = projection([-1.0, 1.0, -1.0, 1.0]);
    let legacy = render(&raw(unit, 0.125));
    let big = render(&raw(unit, 0.25));
    assert!(legacy.count() > 0 && big.count() > legacy.count());
    let mut extreme = unit;
    extreme.elements[0] = 1.0e10;
    extreme.elements[5] = 1.0e10;
    assert_eq!(
        frame(extreme).raw_splat_orthographic_scales(),
        Some([1.0e10; 2])
    );

    for (name, actual, reference) in [
        // Matrix is finite and canonical, but the scaled determinant
        // overflows. A normal-scale raw splat must keep its safe legacy
        // footprint rather than emitting a NaN/zero conic.
        (
            "determinant_overflow",
            render(&raw(extreme, 0.125)),
            &legacy,
        ),
        // A mirrored canonical ortho camera has the same isotropic
        // footprint as the corresponding absolute zoom; center unchanged.
        (
            "flipped_zoom",
            render(&raw(projection([0.5, -0.5, 0.5, -0.5]), 0.125)),
            &big,
        ),
    ] {
        let diff = actual.diff(reference);
        let depth = match (&actual.depth, &reference.depth) {
            (Some(a), Some(b)) => {
                assert_eq!(a, b);
                assert!(a.iter().all(|&z| z == 1.0));
                "0"
            }
            (None, None) => "na",
            _ => panic!("inconsistent depth capability"),
        };
        println!(
            "R34_ORTHO_BOUNDARY {mode} case={name} color_diff={diff} depth_diff={depth} coverage={} reference_coverage={}",
            actual.count(),
            reference.count()
        );
        assert_eq!(diff, 0, "{mode} {name}");
        assert!(actual.count() > 0);
    }
}

#[test]
fn cpu_orthographic_raw_splat_finite_and_flipped_bounds() {
    let mut render = |f: &Frame| {
        let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        target.render_with_workers(f, 1).unwrap();
        Capture {
            rgba: target.pixels().as_flattened().to_vec(),
            depth: Some(target.depth().to_vec()),
        }
    };
    boundary_cases("CPU", &mut render);
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_orthographic_raw_splat_finite_and_flipped_bounds() {
    for (force_tier1, samples, tier) in MODES {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), tier);
        assert_eq!(gpu.sample_count(), samples);
        if std::env::var_os("TRIA_R34_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        }
        println!(
            "R34_ORTHO_BOUNDARY_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        let mut render = |f: &Frame| Capture {
            rgba: gpu.render_to_rgba(f, SIZE, SIZE).unwrap().rgba,
            depth: None,
        };
        boundary_cases(&mode, &mut render);
        gpu.check_errors().unwrap();
    }
}

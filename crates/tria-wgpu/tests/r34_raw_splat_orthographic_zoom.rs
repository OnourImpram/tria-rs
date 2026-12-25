//! R34 test-only world-space isotropic raw splat orthographic footprint.
//! Each CPU/GPU backend has its own exact raw-scaled/projected references;
//! this is not a CPU-vs-GPU coverage-parity or full covariance test.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, Material, SoftwareFramebuffer, SplatBatch, SplatRecord, ToneMapMode,
};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const SCALE: f32 = 0.125;
const OPACITY: f32 = 0.8;
const CENTER: (u32, u32) = (32, 32);
const X_PROBE: (u32, u32) = (48, 32);
const Y_PROBE: (u32, u32) = (32, 48);
const BLACK: [u8; 4] = [0, 0, 0, 255];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

fn neutral(mut frame: Frame) -> Frame {
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn ortho(eye: Vec3, bounds: [f32; 4]) -> Frame {
    let [left, right, bottom, top] = bounds;
    let projection = Mat4::orthographic_rh_zo(left, right, bottom, top, 0.0, 4.0).unwrap();
    neutral(Frame::new_with_camera(
        Mat4::from_translation(-eye),
        projection,
        eye,
    ))
}

fn wide() -> Frame {
    ortho(Vec3::ZERO, [-1.0, 1.0, -1.0, 1.0])
}

fn zoom() -> Frame {
    ortho(Vec3::ZERO, [-0.5, 0.5, -0.5, 0.5])
}

fn asymmetric_x() -> Frame {
    ortho(Vec3::ZERO, [-0.25, 0.75, -1.0, 1.0])
}

fn raw(mut frame: Frame, mean: Vec3, scale: f32, opacity: f32) -> Frame {
    frame.splat_batches.push(SplatBatch {
        splats: vec![SplatRecord {
            position: mean.to_array(),
            opacity,
            scale_or_conic: [scale; 3],
            radius_px: 0.0,
            rotation: [0.0, 0.0, 0.0, 1.0],
            color: [1.0, 0.0, 0.0, opacity],
        }]
        .into(),
        projected: false,
        model: Mat4::IDENTITY,
    });
    frame
}

fn projected(mut frame: Frame, pixel_sigmas: [f32; 2]) -> Frame {
    // Independent already-projected reference: unit raw sigma .125 at
    // scale-one orthographic projection has sigma 4 pixels, scale-two 8.
    // Keep the established .3 low pass, symmetric conic and 3-sigma
    // conservative square support, not any full anisotropic projection.
    let [sx, sy] = pixel_sigmas;
    let vx = sx * sx + 0.3;
    let vy = sy * sy + 0.3;
    let det = vx * vy;
    let radius = 3.0 * vx.max(vy).sqrt();
    frame.splat_batches.push(SplatBatch {
        splats: vec![SplatRecord {
            // The established non-perspective projected route uses clip
            // depth in [0,1], so .5 matches z=-2 with near0/far4.
            position: [0.0, 0.0, 0.5],
            opacity: OPACITY,
            scale_or_conic: [vy / det, 0.0, vx / det],
            radius_px: radius,
            rotation: [0.0, 0.0, 0.0, 1.0],
            color: [1.0, 0.0, 0.0, OPACITY],
        }]
        .into(),
        projected: true,
        model: Mat4::IDENTITY,
    });
    frame
}

fn blocker(mut frame: Frame) -> Frame {
    let node = Scene::new()
        .add_root(Node::new("opaque splat blocker"))
        .unwrap();
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(MeshData::plane(2.0, 2.0).unwrap()),
            Arc::new(Material {
                unlit: true,
                base_color: [0.0, 0.0, 1.0, 1.0],
                double_sided: true,
                ..Default::default()
            }),
            Mat4::from_translation(Vec3::new(0.0, 0.0, -1.0)),
        )
        .unwrap(),
    );
    frame.sort();
    frame
}

struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<f32>>,
}

impl Capture {
    fn pixel(&self, (x, y): (u32, u32)) -> [u8; 4] {
        let offset = ((y * SIZE + x) * 4) as usize;
        self.rgba[offset..offset + 4].try_into().unwrap()
    }

    fn color_diff(&self, other: &Self) -> usize {
        assert_eq!(self.rgba.len(), (SIZE * SIZE * 4) as usize);
        assert_eq!(self.rgba.len(), other.rgba.len());
        self.rgba
            .as_chunks::<4>()
            .0
            .iter()
            .zip(other.rgba.as_chunks::<4>().0)
            .filter(|(a, b)| a != b)
            .count()
    }

    fn depth_diff(&self, other: &Self) -> Option<usize> {
        match (&self.depth, &other.depth) {
            (Some(a), Some(b)) => {
                assert_eq!(a.len(), (SIZE * SIZE) as usize);
                assert_eq!(a.len(), b.len());
                Some(a.iter().zip(b).filter(|(a, b)| a != b).count())
            }
            (None, None) => None,
            _ => panic!("inconsistent same-backend depth capability"),
        }
    }

    fn depth_text(&self, other: &Self) -> String {
        self.depth_diff(other)
            .map_or_else(|| "na".to_owned(), |n| n.to_string())
    }

    fn untouched_depth(&self) -> bool {
        self.depth
            .as_ref()
            .is_none_or(|d| d.iter().all(|&z| z == 1.0))
    }
}

fn control(mode: &str, label: &str, actual: &Capture, reference: &Capture, clear: &Capture) {
    let color_diff = actual.color_diff(reference);
    let depth_diff = actual.depth_diff(reference);
    println!(
        "R34_ORTHO_SPLAT_CONTROL {mode} case={label} color_diff={color_diff} depth_diff={} coverage={} reference_coverage={}",
        actual.depth_text(reference),
        actual.color_diff(clear),
        reference.color_diff(clear)
    );
    assert_eq!(color_diff, 0, "{mode} {label}");
    assert!(depth_diff.is_none_or(|n| n == 0), "{mode} {label}");
}

fn witness(
    mode: &str,
    label: &str,
    actual: &Capture,
    reference: &Capture,
    old_wide: &Capture,
    clear: &Capture,
    failures: &mut Vec<String>,
) {
    let ref_diff = actual.color_diff(reference);
    let wide_diff = actual.color_diff(old_wide);
    assert!(actual.color_diff(clear) > 0);
    assert!(actual.untouched_depth() && reference.untouched_depth());
    assert!(actual.depth_diff(reference).is_none_or(|n| n == 0));
    println!(
        "R34_ORTHO_SPLAT_WITNESS {mode} case={label} reference_diff={ref_diff} old_wide_diff={wide_diff} depth_diff={} coverage={} reference_coverage={} wide_coverage={} actual_x={:?} reference_x={:?} actual_y={:?} reference_y={:?}",
        actual.depth_text(reference),
        actual.color_diff(clear),
        reference.color_diff(clear),
        old_wide.color_diff(clear),
        actual.pixel(X_PROBE),
        reference.pixel(X_PROBE),
        actual.pixel(Y_PROBE),
        reference.pixel(Y_PROBE)
    );
    if ref_diff != 0 {
        failures.push(format!("{mode} {label} reference_diff={ref_diff}"));
    }
}

fn cases(mode: &str, render: &mut impl FnMut(&Frame) -> Capture, failures: &mut Vec<String>) {
    let mean = Vec3::new(0.0, 0.0, -2.0);
    let eye = Vec3::new(2.0, 1.0, 3.0);
    let clear = render(&wide());
    assert_eq!(clear.pixel(CENTER), BLACK);
    assert_eq!(clear.pixel(X_PROBE), BLACK);
    assert_eq!(clear.pixel(Y_PROBE), BLACK);
    assert!(clear.untouched_depth());

    let wide_raw = render(&raw(wide(), mean, SCALE, OPACITY));
    let wide_projected = render(&projected(wide(), [4.0, 4.0]));
    control(mode, "unit_projected", &wide_raw, &wide_projected, &clear);
    let big_raw = render(&raw(wide(), mean, 2.0 * SCALE, OPACITY));
    let big_projected = render(&projected(wide(), [8.0, 8.0]));
    control(mode, "scaled_projected", &big_raw, &big_projected, &clear);
    let x_projected = render(&projected(wide(), [8.0, 4.0]));

    // Positive same-backend footprints are intentionally distinct before
    // testing the camera zoom. At x48 the old wide raw footprint is black,
    // both expanded references are colored. X-only expansion remains
    // black at y48; uniform expansion is colored there.
    let wide_coverage = wide_raw.color_diff(&clear);
    let uniform_coverage = big_raw.color_diff(&clear);
    let x_coverage = x_projected.color_diff(&clear);
    assert!(wide_coverage > 0 && x_coverage > wide_coverage);
    assert!(uniform_coverage > x_coverage);
    assert!(wide_raw.pixel(CENTER)[0] > 0);
    assert_eq!(wide_raw.pixel(X_PROBE), BLACK);
    assert_eq!(wide_raw.pixel(Y_PROBE), BLACK);
    assert!(big_raw.pixel(X_PROBE)[0] > 0 && big_raw.pixel(Y_PROBE)[0] > 0);
    assert!(x_projected.pixel(X_PROBE)[0] > 0);
    assert_eq!(x_projected.pixel(Y_PROBE), BLACK);
    assert!(
        [
            &wide_raw,
            &wide_projected,
            &big_raw,
            &big_projected,
            &x_projected,
        ]
        .into_iter()
        .all(Capture::untouched_depth)
    );
    println!(
        "R34_ORTHO_SPLAT_REFERENCE {mode} wide_coverage={wide_coverage} uniform_coverage={uniform_coverage} x_coverage={x_coverage} wide_x={:?} wide_y={:?} uniform_x={:?} uniform_y={:?} x_x={:?} x_y={:?}",
        wide_raw.pixel(X_PROBE),
        wide_raw.pixel(Y_PROBE),
        big_raw.pixel(X_PROBE),
        big_raw.pixel(Y_PROBE),
        x_projected.pixel(X_PROBE),
        x_projected.pixel(Y_PROBE)
    );

    // Legacy combined-only identity, and a real translated camera at
    // unit projection scale, both preserve the old wide raw footprint.
    let identity = raw(
        neutral(Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0)),
        Vec3::new(0.0, 0.0, 0.5),
        SCALE,
        OPACITY,
    );
    control(
        mode,
        "legacy_identity",
        &render(&identity),
        &wide_raw,
        &clear,
    );
    let translated_wide = raw(
        ortho(eye, [-1.0, 1.0, -1.0, 1.0]),
        eye + mean,
        SCALE,
        OPACITY,
    );
    control(
        mode,
        "translated_unit",
        &render(&translated_wide),
        &wide_raw,
        &clear,
    );

    // Already projected screen-space conics must not gain another
    // orthographic scale when the camera changes.
    control(
        mode,
        "projected_uniform",
        &render(&projected(zoom(), [8.0, 8.0])),
        &big_projected,
        &clear,
    );
    control(
        mode,
        "projected_asymmetric",
        &render(&projected(asymmetric_x(), [8.0, 4.0])),
        &x_projected,
        &clear,
    );
    let empty_zoom = render(&zoom());
    control(mode, "clear_camera", &empty_zoom, &clear, &clear);
    control(
        mode,
        "zero_opacity",
        &render(&raw(zoom(), mean, SCALE, 0.0)),
        &empty_zoom,
        &clear,
    );
    let near_blocker = render(&blocker(zoom()));
    assert!(near_blocker.pixel(CENTER)[2] > 0 && near_blocker.pixel(X_PROBE)[2] > 0);
    assert_eq!(near_blocker.pixel(CENTER)[0], 0);
    if let Some(depth) = &near_blocker.depth {
        assert_eq!(depth[(CENTER.1 * SIZE + CENTER.0) as usize], 0.25);
    }
    control(
        mode,
        "opaque_blocker",
        &render(&blocker(raw(zoom(), mean, SCALE, OPACITY))),
        &near_blocker,
        &clear,
    );

    // Distinct camera zoom witnesses. 2× world sigma at the wide camera
    // is the same physical screen footprint as 2× orthographic zoom at
    // the original sigma. Asymmetric X-only zoom (center world x=.25)
    // needs independent x and y pixel variance, supplied above.
    witness(
        mode,
        "uniform_zoom",
        &render(&raw(zoom(), mean, SCALE, OPACITY)),
        &big_raw,
        &wide_raw,
        &clear,
        failures,
    );
    witness(
        mode,
        "translated_zoom",
        &render(&raw(
            ortho(eye, [-0.5, 0.5, -0.5, 0.5]),
            eye + mean,
            SCALE,
            OPACITY,
        )),
        &big_raw,
        &wide_raw,
        &clear,
        failures,
    );
    witness(
        mode,
        "asymmetric_x_zoom",
        &render(&raw(
            asymmetric_x(),
            Vec3::new(0.25, 0.0, -2.0),
            SCALE,
            OPACITY,
        )),
        &x_projected,
        &wide_raw,
        &clear,
        failures,
    );
}

#[test]
fn cpu_raw_isotropic_splat_obeys_orthographic_zoom() {
    let mut failures = Vec::new();
    let mut render = |frame: &Frame| {
        let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        target.render_with_workers(frame, 1).unwrap();
        Capture {
            rgba: target.pixels().as_flattened().to_vec(),
            depth: Some(target.depth().to_vec()),
        }
    };
    cases("CPU", &mut render, &mut failures);
    println!(
        "R34_ORTHO_SPLAT_SUMMARY CPU witnesses=3 controls=9 references=1 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R34_ORTHO_RAW_SPLAT_ZOOM_RED {failures:#?}"
    );
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_raw_isotropic_splat_obeys_orthographic_zoom() {
    let mut failures = Vec::new();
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
            "R34_ORTHO_SPLAT_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        let mut render = |frame: &Frame| Capture {
            rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
            depth: None,
        };
        cases(&mode, &mut render, &mut failures);
        gpu.check_errors().unwrap();
    }
    println!(
        "R34_ORTHO_SPLAT_SUMMARY GPU witnesses=9 controls=27 references=3 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R34_ORTHO_RAW_SPLAT_ZOOM_RED {failures:#?}"
    );
}

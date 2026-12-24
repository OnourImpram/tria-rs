//! R32 contract witness for ordinary unstyled raw alpha-BLEND primitives.
//! Test-only; compare each renderer to its own exact controls instead of assuming
//! native line/point coverage equals software DDA coverage.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{DebugLineBatch, Draw, Frame, Material, SoftwareFramebuffer, ToneMapMode};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const LEFT: f32 = 8.5;
const RIGHT: f32 = 56.5;
const MID: f32 = 32.5;

#[derive(Clone, Copy, Debug)]
enum Raw {
    Line,
    Point,
}

const SHAPES: [Raw; 2] = [Raw::Line, Raw::Point];
const ALPHAS: [f32; 4] = [0.0, 0.5, 0.999, 1.0];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

impl Raw {
    fn topology(self) -> Topology {
        match self {
            Self::Line => Topology::LineList,
            Self::Point => Topology::PointList,
        }
    }
}

fn ndc_x(pixel: f32) -> f32 {
    pixel * (2.0 / SIZE as f32) - 1.0
}

fn ndc_y(pixel: f32) -> f32 {
    1.0 - pixel * (2.0 / SIZE as f32)
}

fn raw_mesh(kind: Raw, scale: f32) -> MeshData {
    let vertex = |pixel: f32| Vertex {
        position: Vec3::new(ndc_x(pixel) * scale, ndc_y(MID) * scale, 0.0),
        normal: Vec3::Z,
        uv: [0.0; 2],
    };
    match kind {
        Raw::Line => MeshData::from_lines(vec![vertex(LEFT), vertex(RIGHT)], vec![0, 1]).unwrap(),
        Raw::Point => MeshData::from_points(vec![vertex(MID)], vec![0]).unwrap(),
    }
}

fn material(rgb: [f32; 3], alpha: f32, blend: bool, cutoff: Option<f32>) -> Material {
    Material {
        unlit: true,
        base_color: [rgb[0], rgb[1], rgb[2], alpha],
        blend,
        alpha_cutoff: cutoff,
        double_sided: true,
        ..Default::default()
    }
}

const RED: [f32; 3] = [1.0, 0.0, 0.0];
const BLUE: [f32; 3] = [0.0, 0.0, 1.0];
const HALF_BLUE: [f32; 3] = [0.0, 0.0, 0.5];

fn neutral(mut frame: Frame) -> Frame {
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn add(frame: &mut Frame, scene: &mut Scene, name: &str, mesh: MeshData, mat: Material, z: f32) {
    let node = scene.add_root(Node::new(name)).unwrap();
    frame.draws.push(
        Draw::new(
            node,
            Arc::new(mesh),
            Arc::new(mat),
            Mat4::from_translation(Vec3::Z * z),
        )
        .unwrap(),
    );
}

fn debug(frame: &mut Frame, depth_test: bool) {
    let mut batch = DebugLineBatch {
        depth_test,
        ..Default::default()
    };
    batch.push_line(
        Vec3::new(ndc_x(LEFT), ndc_y(MID), 0.5),
        Vec3::new(ndc_x(RIGHT), ndc_y(MID), 0.5),
        [0.0, 1.0, 0.0, 1.0],
    );
    frame.debug_lines.push(batch);
}

fn depth_frame(raw: Option<(Raw, Material)>, debug_depth: Option<bool>, blocker: bool) -> Frame {
    let mut frame = neutral(Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0));
    let mut scene = Scene::new();
    if blocker {
        add(
            &mut frame,
            &mut scene,
            "near opaque blocker",
            MeshData::plane(1.8, 1.8).unwrap(),
            material(BLUE, 1.0, false, None),
            0.1,
        );
    }
    if let Some((kind, mat)) = raw {
        add(
            &mut frame,
            &mut scene,
            "raw red primitive",
            raw_mesh(kind, 1.0),
            mat,
            0.25,
        );
    }
    if let Some(depth_test) = debug_depth {
        debug(&mut frame, depth_test);
    }
    frame.sort();
    frame
}

fn order_frame(kind: Raw, raw_near: bool, reverse: bool, reference: bool) -> Frame {
    // Exact axis-aligned perspective. Positive view depths 2 and 4 and
    // unit focal lengths produce identical binary-representable NDC x/y.
    // Raw line endpoints project to pixel centers 8.5 and 56.5: 48
    // DDA intervals, not fractional-length duplicate-sample witnesses.
    let eye = Vec3::Z * 3.0;
    let view = Mat4::from_translation(-eye);
    let mut projection =
        Mat4::perspective_rh_zo(core::f32::consts::FRAC_PI_2, 1.0, 0.1, 10.0).unwrap();
    projection.elements[0] = 1.0;
    projection.elements[5] = 1.0;
    let mut frame = neutral(Frame::new_with_camera(view, projection, eye));
    let (raw_z, plane_z) = if raw_near { (1.0, -1.0) } else { (-1.0, 1.0) };
    let raw_depth = 3.0 - raw_z;
    let plane_depth = 3.0 - plane_z;
    let mut parts = [
        (
            raw_mesh(kind, raw_depth),
            if raw_near {
                material(RED, 0.5, true, None)
            } else if reference {
                material(HALF_BLUE, 1.0, false, None)
            } else {
                material(BLUE, 0.5, true, None)
            },
            raw_z,
            "raw blend",
        ),
        (
            MeshData::plane(1.8 * plane_depth, 1.8 * plane_depth).unwrap(),
            if !raw_near {
                material(RED, 0.5, true, None)
            } else if reference {
                material(HALF_BLUE, 1.0, false, None)
            } else {
                material(BLUE, 0.5, true, None)
            },
            plane_z,
            "transparent plane",
        ),
    ];
    if reverse {
        parts.swap(0, 1);
    }
    let mut scene = Scene::new();
    for (mesh, mat, z, name) in parts {
        add(&mut frame, &mut scene, name, mesh, mat, z);
    }
    frame.sort();
    let far_topology = if raw_near {
        Topology::TriangleList
    } else {
        kind.topology()
    };
    assert_eq!(frame.draws[0].mesh.topology(), far_topology);
    // Reference: on black, the isolated far blue BLEND(.5) has exactly
    // the same color as an opaque primitive of linear blue=.5. It is
    // behind the near red draw and thus cannot occlude it. Compare complete
    // same-backend RGBA, including partial MSAA line/point coverage.
    frame
}

struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<f32>>,
}

impl Capture {
    fn depth_writes(&self) -> Option<usize> {
        self.depth
            .as_ref()
            .map(|depth| depth.iter().filter(|&&z| z != 1.0).count())
    }

    fn untouched_depth(&self) -> bool {
        self.depth_writes().is_none_or(|n| n == 0)
    }

    fn depth_text(&self) -> String {
        self.depth_writes()
            .map_or_else(|| "na".to_owned(), |n| n.to_string())
    }

    fn center(&self) -> [u8; 4] {
        let at = ((SIZE / 2 * SIZE + SIZE / 2) * 4) as usize;
        self.rgba[at..at + 4].try_into().unwrap()
    }
}

fn pixel_diff(a: &Capture, b: &Capture) -> usize {
    assert_eq!(a.rgba.len(), (SIZE * SIZE * 4) as usize);
    assert_eq!(a.rgba.len(), b.rgba.len());
    a.rgba
        .as_chunks::<4>()
        .0
        .iter()
        .zip(b.rgba.as_chunks::<4>().0)
        .filter(|(x, y)| x != y)
        .count()
}

fn overlap(clear: &Capture, a: &Capture, b: &Capture) -> usize {
    assert_eq!(clear.rgba.len(), a.rgba.len());
    assert_eq!(a.rgba.len(), b.rgba.len());
    clear
        .rgba
        .as_chunks::<4>()
        .0
        .iter()
        .zip(a.rgba.as_chunks::<4>().0)
        .zip(b.rgba.as_chunks::<4>().0)
        .filter(|((c, x), y)| c != x && c != y)
        .count()
}

fn depth_cases(mode: &str, render: &mut impl FnMut(&Frame) -> Capture, failures: &mut Vec<String>) {
    let clear = render(&depth_frame(None, None, false));
    let debug_only = render(&depth_frame(None, Some(true), false));
    let debug_always = render(&depth_frame(None, Some(false), false));
    let blocker = render(&depth_frame(None, None, true));
    assert_ne!(pixel_diff(&clear, &debug_only), 0, "fixture debug is blank");
    assert_eq!(pixel_diff(&debug_only, &debug_always), 0);
    assert!(debug_only.untouched_depth());
    for kind in SHAPES {
        let opaque = || material(RED, 1.0, false, None);
        let opaque_raw = render(&depth_frame(Some((kind, opaque())), None, false));
        let opaque_test = render(&depth_frame(Some((kind, opaque())), Some(true), false));
        let opaque_always = render(&depth_frame(Some((kind, opaque())), Some(false), false));
        let shared = overlap(&clear, &opaque_raw, &debug_only);
        let opaque_blocked = pixel_diff(&opaque_test, &opaque_always);
        assert!(
            shared > 0,
            "fixture lacks common actual coverage: {mode} {kind:?}"
        );
        assert!(opaque_blocked > 0, "opaque raw must block later debug");
        if let Some(n) = opaque_raw.depth_writes() {
            assert!(n > 0, "opaque raw must write actual CPU depth");
        }
        let pass_mask = material(RED, 0.0, false, Some(0.0));
        let accepted = render(&depth_frame(Some((kind, pass_mask)), Some(true), false));
        assert_eq!(pixel_diff(&accepted, &opaque_test), 0, "MASK0 control");
        assert_eq!(accepted.depth, opaque_test.depth);
        let fail_mask = material(RED, 0.25, false, Some(0.5));
        let rejected = render(&depth_frame(Some((kind, fail_mask)), Some(true), false));
        assert_eq!(
            pixel_diff(&rejected, &debug_only),
            0,
            "rejected MASK control"
        );
        assert!(rejected.untouched_depth());
        let blocked = render(&depth_frame(
            Some((kind, material(RED, 0.5, true, None))),
            None,
            true,
        ));
        assert_eq!(pixel_diff(&blocked, &blocker), 0, "near opaque blocker");
        assert_eq!(blocked.depth, blocker.depth);
        eprintln!(
            "R32_RAW_BLEND_CONTROL {mode} kind={kind:?} overlap={shared} opaque_blocked={opaque_blocked} mask_exact=true opaque_blocker_exact=true"
        );

        for alpha in ALPHAS {
            let blend = || material(RED, alpha, true, None);
            let raw = render(&depth_frame(Some((kind, blend())), None, false));
            let tested = render(&depth_frame(Some((kind, blend())), Some(true), false));
            let always = render(&depth_frame(Some((kind, blend())), Some(false), false));
            let visible = pixel_diff(&raw, &clear);
            let debug_diff = pixel_diff(&tested, &always);
            if alpha == 0.0 {
                assert_eq!(visible, 0, "zero-alpha raw must contribute no color");
                assert_eq!(pixel_diff(&always, &debug_only), 0);
            } else {
                assert!(visible > 0, "fixture nonzero blend is blank");
            }
            eprintln!(
                "R32_RAW_BLEND_DEPTH {mode} kind={kind:?} alpha_bits={:08x} colored={visible} debug_diff={debug_diff} raw_depth={} tested_depth={} always_depth={}",
                alpha.to_bits(),
                raw.depth_text(),
                tested.depth_text(),
                always.depth_text()
            );
            if debug_diff != 0
                || !raw.untouched_depth()
                || !tested.untouched_depth()
                || !always.untouched_depth()
            {
                failures.push(format!(
                    "{mode} {kind:?} alpha={alpha} debug_diff={debug_diff} raw_depth={} tested_depth={} always_depth={}",
                    raw.depth_text(),
                    tested.depth_text(),
                    always.depth_text()
                ));
            }
        }
    }
}

fn order_cases(mode: &str, render: &mut impl FnMut(&Frame) -> Capture, failures: &mut Vec<String>) {
    for kind in SHAPES {
        for raw_near in [true, false] {
            let actual = render(&order_frame(kind, raw_near, false, false));
            let reversed = render(&order_frame(kind, raw_near, true, false));
            let reference = render(&order_frame(kind, raw_near, false, true));
            let expected = reference.center();
            assert!(
                expected[0] > 0 && expected[2] > 0 && expected[3] == 255,
                "fixture has no actual red/blue center overlap: {mode} {kind:?} {raw_near} {expected:?}"
            );
            if let Some(n) = reference.depth_writes() {
                assert!(n > 0, "opaque precomposed far reference must write depth");
            }
            let diff = pixel_diff(&actual, &reference);
            let reversed_diff = pixel_diff(&reversed, &reference);
            eprintln!(
                "R32_RAW_BLEND_ORDER {mode} kind={kind:?} raw_near={raw_near} diff={diff} reversed_diff={reversed_diff} actual_depth={} reversed_depth={} center={:?} reference_center={expected:?}",
                actual.depth_text(),
                reversed.depth_text(),
                actual.center()
            );
            if diff != 0
                || reversed_diff != 0
                || !actual.untouched_depth()
                || !reversed.untouched_depth()
            {
                failures.push(format!(
                    "{mode} {kind:?} raw_near={raw_near} diff={diff} reversed_diff={reversed_diff} actual_depth={} reversed_depth={}",
                    actual.depth_text(),
                    reversed.depth_text()
                ));
            }
        }
    }
}

#[test]
fn cpu_raw_blend_depth_and_order() {
    let mut failures = Vec::new();
    let mut render = |frame: &Frame| {
        let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
        target.render_with_workers(frame, 1).unwrap();
        Capture {
            rgba: target.pixels().as_flattened().to_vec(),
            depth: Some(target.depth().to_vec()),
        }
    };
    depth_cases("CPU", &mut render, &mut failures);
    order_cases("CPU", &mut render, &mut failures);
    assert!(
        failures.is_empty(),
        "R32_RAW_BLEND_CONTRACT_RED {failures:#?}"
    );
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_raw_blend_depth_and_order() {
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
        if std::env::var_os("TRIA_R32_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        }
        eprintln!(
            "R32_RAW_BLEND_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        let mut render = |frame: &Frame| Capture {
            rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
            depth: None,
        };
        depth_cases(&mode, &mut render, &mut failures);
        order_cases(&mode, &mut render, &mut failures);
        gpu.check_errors().unwrap();
    }
    assert!(
        failures.is_empty(),
        "R32_RAW_BLEND_CONTRACT_RED {failures:#?}"
    );
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_raw_blend_original_buffer_reused_across_mask() {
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
        if std::env::var_os("TRIA_R32_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
        }
        eprintln!(
            "R32_RAW_BLEND_CACHE_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let empty = neutral(Frame::new(Mat4::IDENTITY, Vec3::Z * 2.0));
        let clear = gpu.render_to_rgba(&empty, SIZE, SIZE).unwrap();
        let mut frame = empty.clone();
        let mesh = Arc::new(
            raw_mesh(Raw::Line, 1.0)
                .with_colors(vec![[1., 1., 1., 0.2], [1., 1., 1., 0.8]])
                .unwrap(),
        );
        let node = Scene::new().add_root(Node::new("one raw source")).unwrap();
        frame.draws.push(
            Draw::new(
                node,
                mesh,
                Arc::new(material(RED, 1.0, false, None)),
                Mat4::from_translation(Vec3::Z * 0.25),
            )
            .unwrap(),
        );
        let opaque = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        assert_eq!(opaque.stats.mesh_uploads, 1);
        assert_eq!(opaque.stats.resident_meshes, 1);
        assert_ne!(opaque.rgba, clear.rgba);

        frame.draws[0].material = Arc::new(material(RED, 1.0, true, None));
        let blend_before = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        assert_eq!(blend_before.stats.mesh_uploads, 0);
        assert_eq!(blend_before.stats.resident_meshes, 1);
        assert_ne!(blend_before.rgba, clear.rgba);
        assert_ne!(blend_before.rgba, opaque.rgba);

        frame.draws[0].material = Arc::new(material(RED, 1.0, false, Some(0.0)));
        let masked = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        assert_eq!(masked.stats.mesh_uploads, 1);
        assert_eq!(masked.stats.resident_meshes, 1);
        assert_eq!(masked.rgba, opaque.rgba);

        frame.draws[0].material = Arc::new(material(RED, 1.0, true, None));
        let blend_after = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        assert_eq!(blend_after.stats.mesh_uploads, 0);
        assert_eq!(blend_after.stats.resident_meshes, 1);
        assert_eq!(blend_after.rgba, blend_before.rgba);

        frame.draws[0].material = Arc::new(material(RED, 1.0, false, Some(0.0)));
        let masked_again = gpu.render_to_rgba(&frame, SIZE, SIZE).unwrap();
        assert_eq!(masked_again.stats.mesh_uploads, 0);
        assert_eq!(masked_again.stats.resident_meshes, 1);
        assert_eq!(masked_again.rgba, opaque.rgba);

        drop(frame);
        let retired = gpu.render_to_rgba(&empty, SIZE, SIZE).unwrap();
        assert_eq!(retired.stats.resident_meshes, 0);
        assert_eq!(retired.stats.mesh_uploads, 0);
        assert_eq!(retired.rgba, clear.rgba);
        gpu.check_errors().unwrap();
        eprintln!(
            "R32_RAW_BLEND_CACHE {tier:?} samples={samples} opaque=1 blend=0 mask=1 blend_again=0 mask_again=0 retired=0 exact_rgba=true"
        );
    }
}

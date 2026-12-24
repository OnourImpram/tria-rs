//! R36 test-only static model reflection and authored tangent-frame sign.
//! Exact same-backend baked geometry/color oracles, with double-sided
//! material to isolate tangent orientation from mirrored culling policy.
//! No skinning, picking visibility, tangent synthesis or shader ABI change.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, Material, ShadingModel, SoftwareFramebuffer, Texture, TextureFilter,
    ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const CENTER: [u32; 2] = [32, 32];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    scale: [f32; 2],
    // Hand-enumerated covered pixel ranges, including geometry oracle.
    rect: [u32; 4],
    reflected: bool,
}

const CASES: [Case; 5] = [
    Case {
        name: "identity",
        scale: [1.0, 1.0],
        rect: [16, 16, 48, 48],
        reflected: false,
    },
    Case {
        name: "positive_nonuniform",
        scale: [1.5, 0.75],
        rect: [8, 20, 56, 44],
        reflected: false,
    },
    Case {
        name: "mirror_x",
        scale: [-1.0, 1.0],
        rect: [16, 16, 48, 48],
        reflected: true,
    },
    Case {
        name: "mirror_y",
        scale: [1.0, -1.0],
        rect: [16, 16, 48, 48],
        reflected: true,
    },
    Case {
        name: "double_mirror",
        scale: [-1.0, -1.0],
        rect: [16, 16, 48, 48],
        reflected: false,
    },
];

#[derive(Clone, Copy)]
enum Bake {
    Model,
    CorrectWorldTangent,
    UnadjustedWorldTangent,
}

#[derive(Clone, Copy, Debug)]
enum Appearance {
    Normal,
    Pbr,
    NoMap,
    ZeroScale,
    Fallback,
}

fn texture() -> Arc<Texture> {
    // Decoded linear vector ≈(.00391, .80140, .59812) after normalization.
    // The independent display code for +Y is 230; -Y is 25.
    Arc::new(
        Texture::new(1, 1, vec![128, 230, 204, 255])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}

fn material(kind: Appearance, map: &Arc<Texture>) -> Arc<Material> {
    let pbr = matches!(kind, Appearance::Pbr);
    Arc::new(Material {
        base_color: [0.8, 0.65, 0.35, 1.0],
        metallic: 0.0,
        roughness: 0.8,
        normal_texture: (!matches!(kind, Appearance::NoMap)).then(|| map.clone()),
        normal_scale: if matches!(kind, Appearance::ZeroScale) {
            0.0
        } else {
            1.0
        },
        shading_model: if pbr {
            ShadingModel::Standard
        } else {
            ShadingModel::Normal
        },
        // Deliberately isolate authored normal/tangent orientation.
        // Mirrored single-sided winding is a different subject.
        double_sided: true,
        ..Default::default()
    })
}

fn frame(
    case: Case,
    hand: f32,
    bake: Bake,
    kind: Appearance,
    material: Arc<Material>,
    node: NodeId,
) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    // Strong ordinary directional contrast for the PBR witness;
    // +Y normal has direct illumination, -Y normal does not.
    frame.ambient = [0.05; 3];
    frame.sun.direction = Vec3::new(0.0, 1.0, 0.5).try_normalize().unwrap();
    frame.sun.color = [3.0; 3];

    let translation = Mat4::from_translation(Vec3::new(0.0, 0.0, -2.0));
    let [sx, sy] = case.scale;
    let original = MeshData::plane(1.0, 1.0).unwrap();
    let mut vertices = original.vertices().to_vec();
    for vertex in &mut vertices {
        // Same authored UV convention as the existing R24 signed
        // normal-scale test, including intentionally opposite signs.
        if hand > 0.0 {
            vertex.uv[1] = 1.0 - vertex.uv[1];
        }
        if !matches!(bake, Bake::Model) {
            // Independent baking: this is not the renderer's tangent
            // transform or a matrix determinant implementation.
            vertex.position.x *= sx;
            vertex.position.y *= sy;
            // For these diagonal, nonsingular XY model scales and
            // normal +Z, the inverse-transpose normal is exactly +Z.
            assert_eq!(vertex.normal, Vec3::Z);
        }
    }
    let mut mesh = MeshData::from_vertices(vertices, original.indices().to_vec()).unwrap();
    if !matches!(kind, Appearance::Fallback) {
        let tangent_x = if matches!(bake, Bake::Model) {
            1.0
        } else {
            sx.signum()
        };
        // Authored local T=+X, N=+Z, B=wY. After diagonal XY
        // transform, desired B follows sy and T follows sx; sign that
        // reconstructs B from cross(N,T) is sx_sign * sy_sign * w.
        let tangent_sign = match bake {
            Bake::Model | Bake::UnadjustedWorldTangent => hand,
            Bake::CorrectWorldTangent => {
                if case.reflected {
                    -hand
                } else {
                    hand
                }
            }
        };
        mesh.set_tangents(Some(vec![
            [tangent_x, 0.0, 0.0, tangent_sign];
            mesh.vertices().len()
        ]))
        .unwrap();
    }
    let model = if matches!(bake, Bake::Model) {
        translation.mul_mat4(Mat4::from_scale(Vec3::new(sx, sy, 1.0)))
    } else {
        translation
    };
    // The original triangle indices/order are deliberately unchanged for
    // all baked references. Same world geometry, UV, normals, and depth.
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), material, model).unwrap());
    frame.sort();
    frame
}

struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<f32>>,
}

impl Capture {
    fn pixel(&self, [x, y]: [u32; 2]) -> [u8; 4] {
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

    fn depth_exact(&self, other: &Self) {
        assert_eq!(self.depth, other.depth, "independent baked depth");
    }

    fn coverage(&self, case: Case) -> usize {
        let [left, top, right, bottom] = case.rect;
        let mut count = 0;
        for y in 0..SIZE {
            for x in 0..SIZE {
                let expected = (left..right).contains(&x) && (top..bottom).contains(&y);
                let pixel = self.pixel([x, y]);
                assert_eq!(pixel[3], 255);
                assert_eq!(
                    pixel != BLACK,
                    expected,
                    "independent rectangle: {} ({x},{y}) {pixel:?}",
                    case.name
                );
                if let Some(depth) = &self.depth {
                    assert_eq!(
                        depth[(y * SIZE + x) as usize],
                        if expected { 0.5 } else { 1.0 }
                    );
                }
                count += usize::from(expected);
            }
        }
        assert_eq!(count, ((right - left) * (bottom - top)) as usize);
        count
    }

    fn cpu(&self) -> bool {
        self.depth.is_some()
    }
}

fn capture_cpu(frame: &Frame, workers: usize) -> Capture {
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    target.render_with_workers(frame, workers).unwrap();
    Capture {
        rgba: target.pixels().as_flattened().to_vec(),
        depth: Some(target.depth().to_vec()),
    }
}

fn geometry_controls(actual: &Frame, expected: &Frame, capture: &Capture) {
    if capture.cpu() {
        let workers = capture_cpu(actual, 4);
        assert_eq!(workers.rgba, capture.rgba, "worker color");
        workers.depth_exact(capture);
        assert!(actual.pick_pixel(CENTER, [SIZE; 2]).unwrap().is_some());
        for pixel in [CENTER, [20, 24], [26, 40], [0, 0]] {
            assert_eq!(
                actual.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                expected.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                "independent transformed pick {pixel:?}"
            );
        }
        assert!(actual.pick_pixel([0, 0], [SIZE; 2]).unwrap().is_none());
    }
}

// Analytical view-space Normal display for the chosen oblique normal
// texel, using camera axes +X,+Y,+Z. No shader or renderer calculation.
fn analytic_normal(case: Case, hand: f32, unadjusted: bool) -> [u8; 4] {
    let [sx, sy] = case.scale;
    let red = if sx > 0.0 { 128 } else { 127 };
    let by = (if unadjusted { sx.signum() } else { sy.signum() }) * hand;
    [red, if by > 0.0 { 230 } else { 25 }, 204, 255]
}

fn normal_code(capture: &Capture, expected: [u8; 4]) {
    let pixel = capture.pixel(CENTER);
    if capture.cpu() {
        assert_eq!(pixel, expected, "analytic CPU center normal color");
    } else {
        // Exact same-backend full RGBA reference remains strict. The
        // independently predicted +/-Y code is the decisive GPU oracle,
        // not a claim that all CPU/GPU channel rounding is identical.
        assert_eq!(pixel[1], expected[1], "analytic GPU center Y");
        assert_eq!(pixel[3], 255);
    }
}

fn witness(
    mode: &str,
    case: Case,
    hand: f32,
    kind: Appearance,
    captures: [&Capture; 3],
    failures: &mut Vec<String>,
) {
    let [actual, correct, old_sign] = captures;
    let coverage = actual.coverage(case);
    assert_eq!(correct.coverage(case), coverage);
    assert_eq!(old_sign.coverage(case), coverage);
    actual.depth_exact(correct);
    actual.depth_exact(old_sign);
    let expected_center = analytic_normal(case, hand, false);
    let wrong_center = analytic_normal(case, hand, true);
    let ref_diff = actual.color_diff(correct);
    let legacy_diff = actual.color_diff(old_sign);
    let separation = correct.color_diff(old_sign);
    assert!(separation > 0, "independent bases must be visually different");
    match kind {
        Appearance::Normal => {
            normal_code(correct, expected_center);
            normal_code(old_sign, wrong_center);
            assert_eq!(separation, coverage);
        }
        Appearance::Pbr => {
            // Independent reference bases actually see the one-sided
            // +Y directional light differently. No full PBR analytic
            // RGB or CPU/GPU parity assertion.
            let good = correct.pixel(CENTER)[0];
            let wrong = old_sign.pixel(CENTER)[0];
            assert!(
                if expected_center[1] == 230 {
                    good > wrong
                } else {
                    good < wrong
                },
                "PBR directional contrast failed: {good}, {wrong}"
            );
        }
        _ => unreachable!(),
    }
    if ref_diff != 0 {
        // The only accepted expected-red runtime is exactly the baked
        // unadjusted-hand-sign image. No unrelated rendering mismatch
        // can become a claimed tangent-orientation defect.
        assert_eq!(legacy_diff, 0, "not the guarded unadjusted-sign image");
        assert_eq!(ref_diff, separation, "wrong-sign difference size");
        failures.push(format!(
            "{mode} {} hand={hand:+.0} kind={kind:?}",
            case.name
        ));
    } else {
        assert_eq!(legacy_diff, separation);
    }
    let geometry = if actual.cpu() { "exact" } else { "na" };
    println!(
        "R36_TANGENT_WITNESS {mode} case={} hand={hand:+.0} kind={kind:?} coverage={coverage} reference_diff={ref_diff} legacy_diff={legacy_diff} separation={separation} depth={geometry} pick={geometry} worker={geometry} actual={:?} expected={:?} legacy={:?}",
        case.name,
        actual.pixel(CENTER),
        correct.pixel(CENTER),
        old_sign.pixel(CENTER)
    );
}

fn control(
    mode: &str,
    case: Case,
    hand: f32,
    kind: Appearance,
    actual: &Capture,
    reference: &Capture,
) {
    let coverage = actual.coverage(case);
    assert_eq!(reference.coverage(case), coverage);
    assert_eq!(
        actual.color_diff(reference),
        0,
        "positive whole-image control"
    );
    actual.depth_exact(reference);
    let center = reference.pixel(CENTER);
    match kind {
        Appearance::Normal => normal_code(reference, analytic_normal(case, hand, false)),
        Appearance::NoMap | Appearance::ZeroScale => {
            // Neutral normal display at half-code can round to 127 or
            // 128 on an HDR target. Whole-image same-backend reference
            // above is still exact, including every channel.
            assert_eq!(center[0], center[1]);
            assert!([127, 128].contains(&center[1]));
            assert_eq!(center[2], 255);
        }
        Appearance::Fallback => {
            // Derivative/cotangent normal map control is genuinely
            // nonneutral; no authored tangent or sign is synthesized.
            assert!(center[1] < 64 || center[1] > 192);
        }
        Appearance::Pbr => unreachable!(),
    }
    let geometry = if actual.cpu() { "exact" } else { "na" };
    println!(
        "R36_TANGENT_CONTROL {mode} case={} hand={hand:+.0} kind={kind:?} coverage={coverage} reference_diff=0 depth={geometry} pick={geometry} worker={geometry} center={center:?}",
        case.name
    );
}

fn run_cases(
    mode: &str,
    render: &mut impl FnMut(&Frame) -> Capture,
    failures: &mut Vec<String>,
) {
    let node = Scene::new()
        .add_root(Node::new("static tangent parity"))
        .unwrap();
    let map = texture();
    for hand in [1.0, -1.0] {
        for case in CASES {
            let normal = material(Appearance::Normal, &map);
            let actual_frame = frame(
                case,
                hand,
                Bake::Model,
                Appearance::Normal,
                normal.clone(),
                node,
            );
            let reference_frame = frame(
                case,
                hand,
                Bake::CorrectWorldTangent,
                Appearance::Normal,
                normal.clone(),
                node,
            );
            let actual = render(&actual_frame);
            let correct = render(&reference_frame);
            geometry_controls(&actual_frame, &reference_frame, &actual);
            if case.reflected {
                let old_sign = render(&frame(
                    case,
                    hand,
                    Bake::UnadjustedWorldTangent,
                    Appearance::Normal,
                    normal,
                    node,
                ));
                witness(
                    mode,
                    case,
                    hand,
                    Appearance::Normal,
                    [&actual, &correct, &old_sign],
                    failures,
                );
            } else {
                control(mode, case, hand, Appearance::Normal, &actual, &correct);
                continue;
            }

            // A second actual ordinary PBR image witness with the same
            // independent geometry and positive directional contrast.
            let pbr = material(Appearance::Pbr, &map);
            let actual_frame = frame(
                case,
                hand,
                Bake::Model,
                Appearance::Pbr,
                pbr.clone(),
                node,
            );
            let reference_frame = frame(
                case,
                hand,
                Bake::CorrectWorldTangent,
                Appearance::Pbr,
                pbr.clone(),
                node,
            );
            let actual = render(&actual_frame);
            let correct = render(&reference_frame);
            let old_sign = render(&frame(
                case,
                hand,
                Bake::UnadjustedWorldTangent,
                Appearance::Pbr,
                pbr,
                node,
            ));
            geometry_controls(&actual_frame, &reference_frame, &actual);
            witness(
                mode,
                case,
                hand,
                Appearance::Pbr,
                [&actual, &correct, &old_sign],
                failures,
            );

            // Geometric normal, zero scale, and derivative-only normal
            // mapping must not receive an unrelated sign/winding change.
            let no_map = material(Appearance::NoMap, &map);
            for kind in [
                Appearance::NoMap,
                Appearance::ZeroScale,
                Appearance::Fallback,
            ] {
                let actual_frame = frame(case, hand, Bake::Model, kind, material(kind, &map), node);
                let expected_kind = if matches!(kind, Appearance::ZeroScale) {
                    Appearance::NoMap
                } else {
                    kind
                };
                let reference_frame = frame(
                    case,
                    hand,
                    Bake::CorrectWorldTangent,
                    expected_kind,
                    if matches!(expected_kind, Appearance::NoMap) {
                        no_map.clone()
                    } else {
                        material(expected_kind, &map)
                    },
                    node,
                );
                let actual = render(&actual_frame);
                let expected = render(&reference_frame);
                geometry_controls(&actual_frame, &reference_frame, &actual);
                control(mode, case, hand, kind, &actual, &expected);
            }
        }
    }
}

#[test]
fn cpu_static_mirrored_model_preserves_authored_tangent_frame_handedness() {
    let mut failures = Vec::new();
    let mut render = |frame: &Frame| capture_cpu(frame, 1);
    run_cases("CPU", &mut render, &mut failures);
    println!(
        "R36_TANGENT_SUMMARY CPU witnesses=8 controls=18 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R36 mirrored model lost authored tangent handedness {failures:#?}"
    );
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_static_mirrored_model_preserves_authored_tangent_frame_handedness() {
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
        if std::env::var_os("TRIA_R36_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R36_TANGENT_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        let mut render = |frame: &Frame| Capture {
            rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
            depth: None,
        };
        run_cases(&mode, &mut render, &mut failures);
        gpu.check_errors().unwrap();
    }
    println!(
        "R36_TANGENT_SUMMARY GPU witnesses=24 controls=54 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R36 mirrored model lost authored tangent handedness {failures:#?}"
    );
}

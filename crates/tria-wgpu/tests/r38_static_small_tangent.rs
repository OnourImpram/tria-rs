//! R38 test-only static authored tangent direction under ordinary model contraction.
//! Independent baked/absent references, genuine interpolated-source cancellation,
//! and same-draw disjoint tangent axes. No skin/morph, culling or extreme-scale claim.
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

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Profile {
    ConstantX,
    CancelX,
    MixedAxes,
}

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    scale: [f32; 3],
    profile: Profile,
}

impl Case {
    fn rects(self) -> &'static [[u32; 4]] {
        if self.profile == Profile::MixedAxes {
            &[[4, 16, 28, 48], [36, 16, 60, 48]]
        } else {
            &[[16, 16, 48, 48]]
        }
    }

    fn covers(self, [x, y]: [u32; 2]) -> bool {
        self.rects().iter().any(|&[left, top, right, bottom]| {
            (left..right).contains(&x) && (top..bottom).contains(&y)
        })
    }

    fn coverage(self) -> usize {
        self.rects()
            .iter()
            .map(|&[left, top, right, bottom]| ((right - left) * (bottom - top)) as usize)
            .sum()
    }

    fn probe(self) -> [u32; 2] {
        if self.profile == Profile::MixedAxes {
            [16, 32]
        } else if self.profile == Profile::CancelX {
            [20, 32]
        } else {
            CENTER
        }
    }
}

const CONSTANT_WITNESSES: [Case; 4] = [
    Case {
        name: "uniform_quarter",
        scale: [0.25; 3],
        profile: Profile::ConstantX,
    },
    Case {
        name: "uniform_eighth",
        scale: [0.125; 3],
        profile: Profile::ConstantX,
    },
    Case {
        name: "nonuniform_x",
        scale: [0.25, 2.0, 1.0],
        profile: Profile::ConstantX,
    },
    Case {
        name: "mirror_small_x",
        scale: [-0.25, 2.0, 1.0],
        profile: Profile::ConstantX,
    },
];

const CANCELLATION_WITNESSES: [Case; 3] = [
    Case {
        name: "cancel_uniform",
        scale: [0.25; 3],
        profile: Profile::CancelX,
    },
    Case {
        name: "cancel_nonuniform_x",
        scale: [0.25, 2.0, 1.0],
        profile: Profile::CancelX,
    },
    Case {
        name: "mixed_axes",
        scale: [0.25, 2.0, 1.0],
        profile: Profile::MixedAxes,
    },
];

const POSITIVE_SCALES: [Case; 2] = [
    Case {
        name: "identity",
        scale: [1.0; 3],
        profile: Profile::ConstantX,
    },
    Case {
        name: "expansion",
        scale: [2.0; 3],
        profile: Profile::ConstantX,
    },
];

#[derive(Clone, Copy, PartialEq, Eq)]
enum Bake {
    Model,
    Desired,
    Legacy,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Appearance {
    Normal,
    Pbr,
    Absent,
    ZeroVector,
    NoMap,
    ZeroScale,
}

fn texture() -> Arc<Texture> {
    // Linear map vector (205/255, 1/255, 153/255); no texture
    // filtering or UV/normal-space conversion ambiguity.
    Arc::new(
        Texture::new(1, 1, vec![230, 128, 204, 255])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}

fn material(kind: Appearance, map: &Arc<Texture>) -> Arc<Material> {
    Arc::new(Material {
        base_color: [0.8, 0.65, 0.35, 1.0],
        metallic: 0.0,
        roughness: 0.8,
        normal_texture: (kind != Appearance::NoMap).then(|| map.clone()),
        normal_scale: if kind == Appearance::ZeroScale {
            0.0
        } else {
            1.0
        },
        shading_model: if kind == Appearance::Pbr {
            ShadingModel::Standard
        } else {
            ShadingModel::Normal
        },
        double_sided: true,
        ..Default::default()
    })
}

fn frame(
    case: Case,
    hand: f32,
    bake: Bake,
    kind: Appearance,
    map: &Arc<Texture>,
    node: NodeId,
) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.ambient = [0.05; 3];
    frame.sun.direction = Vec3::X;
    frame.sun.color = [3.0; 3];

    let [sx, sy, sz] = case.scale;
    let mut vertices = Vec::new();
    let mut indices = Vec::new();
    let mut tangents = Vec::new();
    let absent =
        kind == Appearance::Absent || (bake == Bake::Legacy && case.profile != Profile::MixedAxes);

    for (part, &[left, top, right, bottom]) in case.rects().iter().enumerate() {
        // Pixel-rectangle oracle defines the geometry independently:
        // NDC X=2*x/64−1, Y=1−2*y/64. All sizes, centers and model
        // scales here are powers-of-two multiples, exactly represented.
        let width = (right - left) as f32 / 32.0;
        let height = (bottom - top) as f32 / 32.0;
        let center_x = (left + right) as f32 / 64.0 - 1.0;
        let center_y = 1.0 - (top + bottom) as f32 / 64.0;
        let original = MeshData::plane(width / sx.abs(), height / sy.abs()).unwrap();
        let offset = vertices.len() as u32;

        for mut vertex in original.vertices().iter().copied() {
            let world_x = vertex.position.x * sx;
            let local_direction = match case.profile {
                Profile::ConstantX => Vec3::X,
                Profile::CancelX if world_x < 0.0 => Vec3::X,
                Profile::CancelX => -Vec3::X,
                Profile::MixedAxes if part == 0 => Vec3::X,
                Profile::MixedAxes if world_x < 0.0 => Vec3::Y,
                Profile::MixedAxes => -Vec3::Y,
            };
            let tangent = if kind == Appearance::ZeroVector || (bake == Bake::Legacy && part == 0) {
                [0.0; 4]
            } else if bake == Bake::Model {
                [local_direction.x, local_direction.y, 0.0, hand]
            } else if case.profile == Profile::MixedAxes && part == 1 {
                // The right-hand patch's existing high-world-magnitude
                // branch and true low-world cancellation are both valid.
                // Independent baked *world* amplitude 2 retains those
                // exact old branch boundaries, not a source-unit threshold
                // imposed on previously accepted high-world directions.
                [0.0, 2.0 * local_direction.y, 0.0, hand]
            } else {
                let world_hand = if sx < 0.0 && hand != 0.0 { -hand } else { hand };
                [local_direction.x * sx.signum(), 0.0, 0.0, world_hand]
            };
            tangents.push(tangent);

            // World UV gradient ratio is |dU/dX| / |dV/dY| = 1/4,
            // including both .75-wide mixed patches. A constant normal
            // map keeps the only contrast in the basis, not sampling.
            vertex.uv[0] *= width * 0.25;
            vertex.uv[1] *= height;
            vertex.position.x += center_x / sx;
            vertex.position.y += center_y / sy;
            if bake != Bake::Model {
                vertex.position.x *= sx;
                vertex.position.y *= sy;
            }
            assert_eq!(vertex.normal, Vec3::Z);
            vertices.push(vertex);
        }
        indices.extend(original.indices().iter().map(|index| *index + offset));
    }
    let mut mesh = MeshData::from_vertices(vertices, indices).unwrap();
    if !absent {
        mesh.set_tangents(Some(tangents)).unwrap();
    }
    let translation = Mat4::from_translation(Vec3::new(0.0, 0.0, -2.0));
    let model = if bake == Bake::Model {
        translation.mul_mat4(Mat4::from_scale(Vec3::new(sx, sy, sz)))
    } else {
        translation
    };
    frame
        .draws
        .push(Draw::new(node, Arc::new(mesh), material(kind, map), model).unwrap());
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
        let mut count = 0;
        for y in 0..SIZE {
            for x in 0..SIZE {
                let expected = case.covers([x, y]);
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
        assert_eq!(count, case.coverage());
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
        assert!(actual.pick_pixel([20, 24], [SIZE; 2]).unwrap().is_some());
        for pixel in [CENTER, [20, 24], [26, 40], [44, 40], [0, 0]] {
            assert_eq!(
                actual.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                expected.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                "independent transformed pick {pixel:?}"
            );
        }
        assert!(actual.pick_pixel([0, 0], [SIZE; 2]).unwrap().is_none());
    }
}

// Independent display code: normalizing (205,1,153) gives X≈.8014,
// normalizing (205/4,1,153) gives X≈.3177. Normal diagnostic encodes
// signed axis component linearly as (component/2+.5)*255. One code of
// channel rounding is allowed only for the analytic probe, never the
// same-backend image/depth comparison.
fn axis_code(positive: bool, authored: bool) -> u8 {
    match (positive, authored) {
        (true, true) => 230,
        (false, true) => 25,
        (true, false) => 168,
        (false, false) => 87,
    }
}

fn check_code(pixel: [u8; 4], axis: usize, expected: u8) {
    assert_eq!(pixel[3], 255);
    assert!(
        pixel[axis].abs_diff(expected) <= 1,
        "independent axis code: {pixel:?} axis={axis} expected={expected}"
    );
}

fn reference_oracle(case: Case, desired: &Capture, legacy: &Capture) -> usize {
    let positive = case.scale[0] > 0.0;
    let separation = match case.profile {
        Profile::ConstantX => {
            // Every pixel in the independently known rectangle has a
            // constant authored direction; the absent image is distinct.
            for y in 16..48 {
                for x in 16..48 {
                    check_code(desired.pixel([x, y]), 0, axis_code(positive, true));
                    check_code(legacy.pixel([x, y]), 0, axis_code(positive, false));
                }
            }
            1024
        }
        Profile::CancelX => {
            // Local +X to −X: |source tangent|≤.5 over the middle
            // half of the plane. Thresholds land between pixel centers
            // at x=24 and x=40. Exactly 16*32 central pixels retain
            // derivative fallback; the outer 16*32 retain authored axes.
            for y in 16..48 {
                for x in 16..48 {
                    let old = legacy.pixel([x, y]);
                    check_code(old, 0, axis_code(true, false));
                    let good = desired.pixel([x, y]);
                    if (24..40).contains(&x) {
                        assert_eq!(good, old, "true source cancellation ({x},{y})");
                    } else {
                        check_code(good, 0, axis_code(x < 24, true));
                        assert_ne!(good, old);
                    }
                }
            }
            512
        }
        Profile::MixedAxes => {
            // One draw, same model: left patch constant +X is valid but
            // contracted; right interpolates +Y to −Y with expanded
            // world amplitude 2. Only the left patch should change.
            // |world Y tangent|≤.5 at center six columns [45,51).
            for y in 16..48 {
                for x in 4..28 {
                    check_code(desired.pixel([x, y]), 0, axis_code(true, true));
                    check_code(legacy.pixel([x, y]), 0, axis_code(true, false));
                }
                for x in 36..60 {
                    let good = desired.pixel([x, y]);
                    assert_eq!(
                        good,
                        legacy.pixel([x, y]),
                        "unchanged right patch ({x},{y})"
                    );
                    if (45..51).contains(&x) {
                        check_code(good, 0, axis_code(true, false));
                    } else {
                        check_code(good, 1, axis_code(x < 45, true));
                    }
                }
            }
            768
        }
    };
    assert_eq!(desired.color_diff(legacy), separation);
    separation
}

fn witness(
    mode: &str,
    case: Case,
    hand: f32,
    kind: Appearance,
    captures: [&Capture; 3],
    failures: &mut Vec<String>,
) {
    let [actual, desired, legacy] = captures;
    let coverage = actual.coverage(case);
    assert_eq!(desired.coverage(case), coverage);
    assert_eq!(legacy.coverage(case), coverage);
    actual.depth_exact(desired);
    actual.depth_exact(legacy);
    let separation = if kind == Appearance::Normal {
        reference_oracle(case, desired, legacy)
    } else {
        // Ordinary PBR witness: the +X authored bump sees more +X
        // direct illumination than the weaker stretched-UV fallback.
        let probe = case.probe();
        assert!(desired.pixel(probe)[0] > legacy.pixel(probe)[0]);
        let count = desired.color_diff(legacy);
        assert!(count > 0);
        count
    };
    let reference_diff = actual.color_diff(desired);
    let legacy_diff = actual.color_diff(legacy);
    if reference_diff != 0 {
        assert_eq!(
            legacy_diff, 0,
            "only the exact old fallback image is guarded red"
        );
        assert_eq!(reference_diff, separation);
        failures.push(format!(
            "{mode} {} hand={hand:+.1} kind={kind:?}",
            case.name
        ));
    } else {
        assert_eq!(legacy_diff, separation);
    }
    let geometry = if actual.cpu() { "exact" } else { "na" };
    let probe = case.probe();
    println!(
        "R38_TANGENT_WITNESS {mode} case={} hand={hand:+.1} kind={kind:?} coverage={coverage} reference_diff={reference_diff} legacy_diff={legacy_diff} separation={separation} depth={geometry} pick={geometry} worker={geometry} actual={:?} expected={:?} legacy={:?}",
        case.name,
        actual.pixel(probe),
        desired.pixel(probe),
        legacy.pixel(probe)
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
    let center = reference.pixel(case.probe());
    match kind {
        Appearance::Normal => check_code(center, 0, axis_code(true, true)),
        Appearance::Absent | Appearance::ZeroVector => {
            check_code(center, 0, axis_code(case.scale[0] > 0.0, false));
        }
        Appearance::NoMap | Appearance::ZeroScale => {
            assert!([127, 128].contains(&center[0]));
            assert!([127, 128].contains(&center[1]));
            assert_eq!(center[2], 255);
        }
        Appearance::Pbr => unreachable!(),
    }
    let geometry = if actual.cpu() { "exact" } else { "na" };
    println!(
        "R38_TANGENT_CONTROL {mode} case={} hand={hand:+.1} kind={kind:?} coverage={coverage} reference_diff=0 depth={geometry} pick={geometry} worker={geometry} center={center:?}",
        case.name
    );
}

fn run_cases(mode: &str, render: &mut impl FnMut(&Frame) -> Capture, failures: &mut Vec<String>) {
    let node = Scene::new()
        .add_root(Node::new("static tangent magnitude"))
        .unwrap();
    let map = texture();

    // Constant authored witnesses: both hand signs and the pre-existing
    // explicit signed-zero hand semantics. Reference is independently
    // baked world geometry/unit direction; legacy has no tangent stream.
    let mut cases = Vec::new();
    for case in CONSTANT_WITNESSES {
        for hand in [1.0, -1.0] {
            cases.push((case, hand, Appearance::Normal));
        }
    }
    for hand in [0.0, -0.0] {
        cases.push((CONSTANT_WITNESSES[0], hand, Appearance::Normal));
    }
    for case in CANCELLATION_WITNESSES {
        cases.push((case, 1.0, Appearance::Normal));
    }
    for case in [CONSTANT_WITNESSES[0], CONSTANT_WITNESSES[2]] {
        cases.push((case, 1.0, Appearance::Pbr));
    }
    assert_eq!(cases.len(), 15);
    for (case, hand, kind) in cases {
        let actual_frame = frame(case, hand, Bake::Model, kind, &map, node);
        let desired_frame = frame(case, hand, Bake::Desired, kind, &map, node);
        let legacy_frame = frame(case, hand, Bake::Legacy, kind, &map, node);
        let actual = render(&actual_frame);
        let desired = render(&desired_frame);
        let legacy = render(&legacy_frame);
        geometry_controls(&actual_frame, &desired_frame, &actual);
        witness(
            mode,
            case,
            hand,
            kind,
            [&actual, &desired, &legacy],
            failures,
        );
    }

    let mut controls = Vec::new();
    for case in POSITIVE_SCALES {
        for hand in [1.0, -1.0, 0.0, -0.0] {
            controls.push((case, hand, Appearance::Normal));
        }
    }
    for case in CONSTANT_WITNESSES.into_iter().chain(CANCELLATION_WITNESSES) {
        for kind in [
            Appearance::Absent,
            Appearance::ZeroVector,
            Appearance::NoMap,
            Appearance::ZeroScale,
        ] {
            controls.push((case, 1.0, kind));
        }
    }
    assert_eq!(controls.len(), 36);
    for (case, hand, kind) in controls {
        let actual_frame = frame(case, hand, Bake::Model, kind, &map, node);
        let reference_kind = match kind {
            Appearance::ZeroVector => Appearance::Absent,
            Appearance::ZeroScale => Appearance::NoMap,
            _ => kind,
        };
        let reference_frame = frame(case, hand, Bake::Desired, reference_kind, &map, node);
        let actual = render(&actual_frame);
        let reference = render(&reference_frame);
        geometry_controls(&actual_frame, &reference_frame, &actual);
        control(mode, case, hand, kind, &actual, &reference);
    }
}

#[test]
fn cpu_static_small_model_preserves_authored_tangent_direction() {
    let mut failures = Vec::new();
    let mut render = |frame: &Frame| capture_cpu(frame, 1);
    run_cases("CPU", &mut render, &mut failures);
    println!(
        "R38_TANGENT_SUMMARY CPU witnesses=15 controls=36 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R38 static model contraction lost authored tangent direction {failures:#?}"
    );
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_static_small_model_preserves_authored_tangent_direction() {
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
        if std::env::var_os("TRIA_R38_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R38_TANGENT_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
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
        "R38_TANGENT_SUMMARY GPU witnesses=45 controls=108 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R38 static model contraction lost authored tangent direction {failures:#?}"
    );
}

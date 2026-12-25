//! R42 test-only: authored tangent handedness under reflected skeletal
//! linear blends. Independently baked geometry and same-backend images.
//! Pure XY signed permutations isolate the handedness from R41 normal
//! transforms and from single-sided reflected winding policy.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, Material, ShadingModel, SkinPalette, SoftwareFramebuffer, Texture,
    TextureFilter, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const CENTER: [u32; 2] = [32, 32];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const COVERAGE: usize = 1024;
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy, Debug)]
enum Case {
    SingleReflectX,
    MixedReflectX,
    SingleReflectY,
    SkinModelReflectX,
    Identity,
    MixedIdentity,
    QuarterTurn,
    DoubleAxisSkin,
    ModelOnlyReflectX,
    ZeroWeights,
    TinyWeights,
    UnpairedJoints,
    UnpairedWeights,
    Unbound,
    InactiveReflection,
}

const WITNESSES: [Case; 4] = [
    Case::SingleReflectX,
    Case::MixedReflectX,
    Case::SingleReflectY,
    Case::SkinModelReflectX,
];
const POSITIVE: [Case; 11] = [
    Case::Identity,
    Case::MixedIdentity,
    Case::QuarterTurn,
    Case::DoubleAxisSkin,
    Case::ModelOnlyReflectX,
    Case::ZeroWeights,
    Case::TinyWeights,
    Case::UnpairedJoints,
    Case::UnpairedWeights,
    Case::Unbound,
    Case::InactiveReflection,
];
const PBR_POSITIVE: [Case; 3] = [Case::Identity, Case::MixedIdentity, Case::ModelOnlyReflectX];
const COMPAT: [Case; 2] = [Case::SingleReflectX, Case::SkinModelReflectX];

impl Case {
    fn label(self) -> &'static str {
        match self {
            Self::SingleReflectX => "single_reflect_x",
            Self::MixedReflectX => "mixed_reflect_x",
            Self::SingleReflectY => "single_reflect_y",
            Self::SkinModelReflectX => "skin_model_reflect_x",
            Self::Identity => "identity",
            Self::MixedIdentity => "mixed_identity",
            Self::QuarterTurn => "quarter_turn",
            Self::DoubleAxisSkin => "double_axis_skin",
            Self::ModelOnlyReflectX => "model_only_reflect_x",
            Self::ZeroWeights => "zero_weights",
            Self::TinyWeights => "tiny_weights",
            Self::UnpairedJoints => "unpaired_joints",
            Self::UnpairedWeights => "unpaired_weights",
            Self::Unbound => "unbound",
            Self::InactiveReflection => "inactive_reflection",
        }
    }

    fn skin_reflected(self) -> bool {
        matches!(
            self,
            Self::SingleReflectX
                | Self::MixedReflectX
                | Self::SingleReflectY
                | Self::SkinModelReflectX
        )
    }

    fn model_reflected(self) -> bool {
        matches!(self, Self::SkinModelReflectX | Self::ModelOnlyReflectX)
    }

    fn palette(self) -> Vec<Mat4> {
        let rx = Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0));
        match self {
            // Mixed *source* determinants: result is exactly diag(-1,1,1).
            Self::MixedReflectX => {
                vec![Mat4::IDENTITY, Mat4::from_scale(Vec3::new(-3.0, 1.0, 1.0))]
            }
            // The same source parity mix instead yields exactly identity.
            // This catches "any mirrored joint" rather than blended parity.
            Self::MixedIdentity => vec![Mat4::from_scale(Vec3::new(3.0, 1.0, 1.0)), rx],
            Self::SingleReflectY => vec![Mat4::from_scale(Vec3::new(1.0, -1.0, 1.0))],
            Self::QuarterTurn => vec![Mat4::from_cols([
                0.0, 1.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
            ])],
            Self::DoubleAxisSkin => vec![Mat4::from_scale(Vec3::new(-1.0, -1.0, 1.0))],
            Self::Identity | Self::ModelOnlyReflectX => vec![Mat4::IDENTITY],
            Self::InactiveReflection => vec![Mat4::IDENTITY, rx],
            // In the rest controls a real reflected palette is available,
            // but cannot affect the mesh without positive paired binding.
            _ => vec![rx],
        }
    }

    fn joints(self) -> [u16; 4] {
        match self {
            Self::MixedReflectX | Self::MixedIdentity => [0, 1, 0, 0],
            Self::InactiveReflection => [0, 1, 1, 1],
            _ => [0; 4],
        }
    }

    fn weights(self) -> [f32; 4] {
        match self {
            Self::MixedReflectX | Self::MixedIdentity => [1.0, 1.0, 0.0, 0.0],
            Self::ZeroWeights => [0.0; 4],
            Self::TinyWeights => [1e-6, 0.0, 0.0, 0.0],
            _ => [1.0, 0.0, 0.0, 0.0],
        }
    }

    // Independent combined world XY directions, explicitly enumerated.
    // Not a matrix multiplication, renderer determinant or skinning call.
    fn axes(self) -> [[i32; 2]; 2] {
        match self {
            Self::SingleReflectX | Self::MixedReflectX | Self::ModelOnlyReflectX => {
                [[-1, 0], [0, 1]]
            }
            Self::SingleReflectY => [[1, 0], [0, -1]],
            Self::DoubleAxisSkin => [[-1, 0], [0, -1]],
            Self::QuarterTurn => [[0, 1], [-1, 0]],
            _ => [[1, 0], [0, 1]],
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Hand {
    Plus,
    Minus,
    PlusZero,
    MinusZero,
    Absent,
}

impl Hand {
    fn label(self) -> &'static str {
        match self {
            Self::Plus => "plus",
            Self::Minus => "minus",
            Self::PlusZero => "plus_zero",
            Self::MinusZero => "minus_zero",
            Self::Absent => "absent",
        }
    }

    fn value(self) -> Option<f32> {
        match self {
            Self::Plus => Some(1.0),
            Self::Minus => Some(-1.0),
            Self::PlusZero => Some(0.0),
            Self::MinusZero => Some(-0.0),
            Self::Absent => None,
        }
    }
}

#[derive(Clone, Copy, Debug)]
enum Appearance {
    Normal,
    Pbr,
    NoMap,
    ZeroScale,
}

#[derive(Clone, Copy)]
enum Variant {
    Live,
    Desired,
    Legacy,
}

fn normal_map() -> Arc<Texture> {
    Arc::new(
        Texture::new(1, 1, vec![128, 218, 218, 255])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}

fn frame(
    case: Case,
    hand: Hand,
    appearance: Appearance,
    variant: Variant,
    map: &Arc<Texture>,
    node: NodeId,
) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.ambient = [0.02; 3];
    frame.sun.direction = (Vec3::Y + Vec3::Z).try_normalize().unwrap();
    frame.sun.color = [2.0; 3];

    let original = MeshData::plane(1.0, 1.0).unwrap();
    let mut vertices = original.vertices().to_vec();
    let live = matches!(variant, Variant::Live);
    let [t, y] = case.axes();
    for vertex in &mut vertices {
        // As in the existing R36 authored-hand control: +w has V
        // increasing with local +Y; -w retains the source plane's UVs.
        if hand == Hand::Plus {
            vertex.uv[1] = 1.0 - vertex.uv[1];
        }
        if !live {
            let p = vertex.position;
            vertex.position = Vec3::new(
                p.x * t[0] as f32 + p.y * y[0] as f32,
                p.x * t[1] as f32 + p.y * y[1] as f32,
                p.z,
            );
        }
        // All represented combined XY transforms leave +Z exactly
        // unchanged: the forward and inverse-transpose normals coincide.
        assert_eq!(vertex.normal, Vec3::Z);
    }
    let mut mesh = MeshData::from_vertices(vertices, original.indices().to_vec()).unwrap();
    let count = mesh.vertices().len();
    if let Some(w) = hand.value() {
        let parity = match variant {
            Variant::Live => false,
            Variant::Desired => case.skin_reflected() != case.model_reflected(),
            Variant::Legacy => case.model_reflected(),
        };
        // Zero/absent authored hands are the existing compatibility
        // sentinel, not valid nonzero glTF tangent handedness.
        let w = if w != 0.0 && parity { -w } else { w };
        let xy = if live { [1, 0] } else { t };
        mesh.set_tangents(Some(vec![[xy[0] as f32, xy[1] as f32, 0.0, w]; count]))
            .unwrap();
    }
    if live {
        if !matches!(case, Case::UnpairedJoints) {
            mesh.set_joints(Some(vec![case.joints(); count])).unwrap();
        }
        if !matches!(case, Case::UnpairedWeights) {
            mesh.set_weights(Some(vec![case.weights(); count])).unwrap();
        }
        frame.skin_palettes.push(SkinPalette::new(case.palette()));
    }
    let material = Arc::new(Material {
        base_color: [0.6, 0.6, 0.6, 1.0],
        metallic: 0.0,
        roughness: 1.0,
        specular: 0.0,
        normal_texture: (!matches!(appearance, Appearance::NoMap)).then(|| map.clone()),
        normal_scale: if matches!(appearance, Appearance::ZeroScale) {
            0.0
        } else {
            1.0
        },
        shading_model: if matches!(appearance, Appearance::Pbr) {
            ShadingModel::Standard
        } else {
            ShadingModel::Normal
        },
        double_sided: true,
        ..Default::default()
    });
    let mut model = Mat4::from_translation(Vec3::new(0.0, 0.0, -2.0));
    if live && case.model_reflected() {
        model = model.mul_mat4(Mat4::from_scale(Vec3::new(-1.0, 1.0, 1.0)));
    }
    let mut draw = Draw::new(node, Arc::new(mesh), material, model).unwrap();
    if live && !matches!(case, Case::Unbound) {
        draw = draw.with_skin(0);
    }
    frame.draws.push(draw);
    frame.sort();
    frame
}

struct Capture {
    rgba: Vec<u8>,
    depth: Option<Vec<f32>>,
}

impl Capture {
    fn pixel(&self, [x, y]: [u32; 2]) -> [u8; 4] {
        let offset = (4 * (y * SIZE + x)) as usize;
        self.rgba[offset..offset + 4].try_into().unwrap()
    }

    fn center(&self) -> [u8; 4] {
        self.pixel(CENTER)
    }

    fn diff(&self, other: &Self) -> usize {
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

    fn coverage(&self) {
        assert_eq!(self.rgba.len(), (SIZE * SIZE * 4) as usize);
        let mut count = 0;
        for y in 0..SIZE {
            for x in 0..SIZE {
                let inside = (16..48).contains(&x) && (16..48).contains(&y);
                let p = self.pixel([x, y]);
                assert_eq!(p[3], 255);
                assert_eq!(p != BLACK, inside, "exact independent square ({x},{y})");
                if let Some(depth) = &self.depth {
                    assert_eq!(
                        depth[(y * SIZE + x) as usize],
                        if inside { 0.5 } else { 1.0 },
                    );
                }
                count += usize::from(inside);
            }
        }
        assert_eq!(count, COVERAGE);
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

fn geometry_controls(live: &Frame, desired: &Frame, actual: &Capture, expected: &Capture) {
    actual.coverage();
    expected.coverage();
    assert_eq!(actual.depth, expected.depth);
    if actual.depth.is_some() {
        let workers = capture_cpu(live, 4);
        assert_eq!(workers.rgba, actual.rgba);
        assert_eq!(workers.depth, actual.depth);
        for pixel in [CENTER, [20, 24], [26, 40], [0, 0]] {
            assert_eq!(
                live.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                desired.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                "independent posed geometry pick {pixel:?}",
            );
        }
        assert!(live.pick_pixel(CENTER, [SIZE; 2]).unwrap().is_some());
        assert!(live.pick_pixel([0, 0], [SIZE; 2]).unwrap().is_none());
    }
}

// Independent integer direction of decoded linear [128,218,218]:
// proportional to (1,181,181) in source tangent space. Desired B
// follows the explicitly enumerated local +Y axis times authored hand;
// the old branch reconstructs B from Z cross T and model-only parity.
fn analytic_normal(case: Case, hand: Hand, appearance: Appearance, legacy: bool) -> [u8; 4] {
    if matches!(appearance, Appearance::NoMap | Appearance::ZeroScale) {
        return [128, 128, 255, 255];
    }
    let [t, y] = case.axes();
    let h = if hand == Hand::Minus { -1 } else { 1 };
    let (bx, by) = match hand {
        Hand::Absent => (y[0], y[1]),
        Hand::PlusZero | Hand::MinusZero => (-t[1], t[0]),
        Hand::Plus | Hand::Minus => {
            if legacy {
                let sign = if case.model_reflected() { -h } else { h };
                (-t[1] * sign, t[0] * sign)
            } else {
                (y[0] * h, y[1] * h)
            }
        }
    };
    let d = [t[0] + 181 * bx, t[1] + 181 * by, 181];
    let length = (1.0_f64 + 2.0 * 181.0 * 181.0).sqrt();
    let [r, g, b] = d.map(|v| ((f64::from(v) / length + 1.0) * 127.5).round() as u8);
    [r, g, b, 255]
}

fn normal_code(capture: &Capture, expected: [u8; 4]) {
    let actual = capture.center();
    if capture.depth.is_some() {
        assert_eq!(actual, expected, "analytic CPU Normal probe");
    } else {
        // Same-backend full-image comparisons remain exact. Only the
        // independent analytical GPU display-code comparison permits 1 LSB.
        assert!(
            actual[..3]
                .iter()
                .zip(expected[..3].iter())
                .all(|(&a, &b)| a.abs_diff(b) <= 1),
            "analytic GPU Normal probe {actual:?}, {expected:?}",
        );
        assert_eq!(actual[3], 255);
    }
}

fn gray([r, g, b, a]: [u8; 4]) -> u8 {
    assert_eq!(r, g);
    assert_eq!(g, b);
    assert_eq!(a, 255);
    assert!(r > 0);
    r
}

fn run_witnesses(
    mode: &str,
    render: &mut impl FnMut(&Frame) -> Capture,
    map: &Arc<Texture>,
    node: NodeId,
    failures: &mut Vec<String>,
) {
    for case in WITNESSES {
        for hand in [Hand::Plus, Hand::Minus] {
            for appearance in [Appearance::Normal, Appearance::Pbr] {
                let live = frame(case, hand, appearance, Variant::Live, map, node);
                let desired_frame = frame(case, hand, appearance, Variant::Desired, map, node);
                let actual = render(&live);
                let desired = render(&desired_frame);
                let legacy = render(&frame(case, hand, appearance, Variant::Legacy, map, node));
                geometry_controls(&live, &desired_frame, &actual, &desired);
                legacy.coverage();
                assert_eq!(actual.depth, legacy.depth);
                let good = analytic_normal(case, hand, appearance, false);
                let bad = analytic_normal(case, hand, appearance, true);
                match appearance {
                    Appearance::Normal => {
                        normal_code(&desired, good);
                        normal_code(&legacy, bad);
                    }
                    Appearance::Pbr => {
                        let lit = gray(desired.center());
                        let old = gray(legacy.center());
                        if good[1] > bad[1] {
                            assert!(
                                lit > old && lit - old >= 20,
                                "positive-Y directional contrast"
                            );
                        } else {
                            assert!(
                                old > lit && old - lit >= 20,
                                "negative-Y directional contrast"
                            );
                        }
                    }
                    _ => unreachable!(),
                }
                let diff = actual.diff(&desired);
                let legacy_diff = actual.diff(&legacy);
                let separation = desired.diff(&legacy);
                assert_eq!(
                    separation, COVERAGE,
                    "independent bases differ on every pixel"
                );
                if diff != 0 {
                    assert_eq!(legacy_diff, 0, "not the independent legacy hand image");
                    assert_eq!(diff, separation);
                    failures.push(format!(
                        "{mode} case={} hand={} appearance={appearance:?}",
                        case.label(),
                        hand.label(),
                    ));
                } else {
                    assert_eq!(legacy_diff, separation);
                }
                let geo = if actual.depth.is_some() {
                    "exact"
                } else {
                    "na"
                };
                println!(
                    "R42_SKIN_TANGENT_WITNESS {mode} case={} hand={} appearance={appearance:?} coverage=1024 desired_diff={diff} legacy_diff={legacy_diff} separation={separation} depth={geo} pick={geo} worker={geo} actual={:?} desired={:?} legacy={:?}",
                    case.label(),
                    hand.label(),
                    actual.center(),
                    desired.center(),
                    legacy.center(),
                );
            }
        }
    }
}

fn control(
    mode: &str,
    case: Case,
    hand: Hand,
    appearance: Appearance,
    render: &mut impl FnMut(&Frame) -> Capture,
    map: &Arc<Texture>,
    node: NodeId,
) -> Capture {
    let live = frame(case, hand, appearance, Variant::Live, map, node);
    let desired_frame = frame(case, hand, appearance, Variant::Desired, map, node);
    let actual = render(&live);
    let desired = render(&desired_frame);
    geometry_controls(&live, &desired_frame, &actual, &desired);
    assert_eq!(
        actual.rgba, desired.rgba,
        "same-backend full positive image"
    );
    if matches!(appearance, Appearance::Pbr) {
        gray(desired.center());
    } else {
        normal_code(&desired, analytic_normal(case, hand, appearance, false));
    }
    let geo = if actual.depth.is_some() {
        "exact"
    } else {
        "na"
    };
    println!(
        "R42_SKIN_TANGENT_CONTROL {mode} case={} hand={} appearance={appearance:?} coverage=1024 desired_diff=0 depth={geo} pick={geo} worker={geo} center={:?}",
        case.label(),
        hand.label(),
        desired.center(),
    );
    actual
}

fn run_controls(
    mode: &str,
    render: &mut impl FnMut(&Frame) -> Capture,
    map: &Arc<Texture>,
    node: NodeId,
) {
    for case in POSITIVE {
        for hand in [Hand::Plus, Hand::Minus] {
            control(mode, case, hand, Appearance::Normal, render, map, node);
        }
    }
    for case in PBR_POSITIVE {
        for hand in [Hand::Plus, Hand::Minus] {
            control(mode, case, hand, Appearance::Pbr, render, map, node);
        }
    }
    for case in COMPAT {
        for appearance in [Appearance::NoMap, Appearance::ZeroScale] {
            control(mode, case, Hand::Plus, appearance, render, map, node);
        }
        let plus = control(
            mode,
            case,
            Hand::PlusZero,
            Appearance::Normal,
            render,
            map,
            node,
        );
        let minus = control(
            mode,
            case,
            Hand::MinusZero,
            Appearance::Normal,
            render,
            map,
            node,
        );
        let absent = control(
            mode,
            case,
            Hand::Absent,
            Appearance::Normal,
            render,
            map,
            node,
        );
        assert_eq!(plus.rgba, minus.rgba, "signed-zero visual compatibility");
        assert_eq!(plus.depth, minus.depth);
        let separation = plus.diff(&absent);
        if matches!(case, Case::SingleReflectX) {
            assert_eq!(
                separation, COVERAGE,
                "distinct absent-tangent derivative control"
            );
        }
        println!(
            "R42_SKIN_TANGENT_COMPAT {mode} case={} zero_pair_exact=true absent_diff={separation}",
            case.label(),
        );
    }
}

fn run_cases(mode: &str, render: &mut impl FnMut(&Frame) -> Capture, failures: &mut Vec<String>) {
    let node = Scene::new()
        .add_root(Node::new("independent skin tangent oracle"))
        .unwrap();
    let map = normal_map();
    run_witnesses(mode, render, &map, node, failures);
    run_controls(mode, render, &map, node);
}

#[test]
fn cpu_reflected_skin_preserves_authored_tangent_handedness() {
    let mut failures = Vec::new();
    run_cases("CPU", &mut |frame| capture_cpu(frame, 1), &mut failures);
    println!(
        "R42_SKIN_TANGENT_SUMMARY CPU witnesses=16 controls=38 compat=2 differing={}",
        failures.len(),
    );
    assert_eq!(
        failures.len(),
        0,
        "R42 skin tangent handedness gap {failures:#?}",
    );
}

#[test]
#[ignore = "requires a native WebGPU adapter"]
fn gpu_reflected_skin_preserves_authored_tangent_handedness() {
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
        if std::env::var_os("TRIA_R42_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R42_SKIN_TANGENT_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info(),
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        run_cases(
            &mode,
            &mut |frame| Capture {
                rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
                depth: None,
            },
            &mut failures,
        );
        gpu.check_errors().unwrap();
    }
    println!(
        "R42_SKIN_TANGENT_SUMMARY GPU witnesses=48 controls=114 compat=6 differing={}",
        failures.len(),
    );
    assert_eq!(
        failures.len(),
        0,
        "R42 skin tangent handedness gap {failures:#?}",
    );
}

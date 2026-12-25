//! R41 test-only: posed, nonuniform skeletal normals versus independently baked
//! geometry. No tangent, skin handedness, singular/projective or ABI claim.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, Material, ShadingModel, SkinPalette, SoftwareFramebuffer, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy, Debug)]
enum Case {
    NonuniformSingle,
    NonuniformBlend,
    Identity,
    Translation,
    UniformScale,
    QuarterTurn,
    TranslationBlend,
    ZeroWeights,
    TinyWeights,
    Unpaired,
    Unbound,
}

const CASES: [Case; 11] = [
    Case::NonuniformSingle,
    Case::NonuniformBlend,
    Case::Identity,
    Case::Translation,
    Case::UniformScale,
    Case::QuarterTurn,
    Case::TranslationBlend,
    Case::ZeroWeights,
    Case::TinyWeights,
    Case::Unpaired,
    Case::Unbound,
];

impl Case {
    fn label(self) -> &'static str {
        match self {
            Self::NonuniformSingle => "nonuniform_single",
            Self::NonuniformBlend => "nonuniform_blend",
            Self::Identity => "identity",
            Self::Translation => "translation",
            Self::UniformScale => "uniform_scale",
            Self::QuarterTurn => "quarter_turn",
            Self::TranslationBlend => "translation_blend",
            Self::ZeroWeights => "zero_weights",
            Self::TinyWeights => "tiny_weights",
            Self::Unpaired => "unpaired",
            Self::Unbound => "unbound",
        }
    }

    fn witness(self) -> bool {
        matches!(self, Self::NonuniformSingle | Self::NonuniformBlend)
    }

    fn palette(self) -> Vec<Mat4> {
        // Real authored matrices and valid positive influence streams for
        // the live path. The baked path never invokes matrix normal transforms.
        let nonuniform = Mat4::from_scale(Vec3::new(2.0, 1.0, 0.5));
        match self {
            Self::NonuniformBlend => vec![
                Mat4::from_scale(Vec3::new(1.0, 1.0, 0.25)),
                Mat4::from_scale(Vec3::new(3.0, 1.0, 0.75)),
            ],
            Self::Identity => vec![Mat4::IDENTITY],
            Self::Translation => vec![Mat4::from_translation(Vec3::new(0.25, -0.125, 0.25))],
            Self::UniformScale => vec![Mat4::from_scale(Vec3::new(2.0, 2.0, 2.0))],
            Self::QuarterTurn => vec![Mat4::from_cols([
                0.0, 1.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
            ])],
            Self::TranslationBlend => vec![
                Mat4::from_translation(Vec3::new(0.125, 0.0, 0.125)),
                Mat4::from_translation(Vec3::new(0.375, -0.25, 0.375)),
            ],
            _ => vec![nonuniform],
        }
    }

    fn weights(self) -> [f32; 4] {
        match self {
            Self::NonuniformBlend | Self::TranslationBlend => [1.0, 1.0, 0.0, 0.0],
            Self::ZeroWeights => [0.0; 4],
            Self::TinyWeights => [1e-6, 0.0, 0.0, 0.0],
            _ => [1.0, 0.0, 0.0, 0.0],
        }
    }

    fn rect(self) -> [u32; 4] {
        // Exact projected axis-aligned rectangle, independently enumerated:
        // left, top, right, bottom. All four edges are integer screen edges.
        match self {
            Self::NonuniformSingle | Self::NonuniformBlend => [24, 24, 40, 40],
            Self::Translation | Self::TranslationBlend => [36, 28, 44, 44],
            Self::UniformScale => [24, 16, 40, 48],
            Self::QuarterTurn => [24, 28, 40, 36],
            _ => [28, 24, 36, 40],
        }
    }

    fn probe(self) -> [u32; 2] {
        let [left, top, right, bottom] = self.rect();
        [(left + right) / 2, (top + bottom) / 2]
    }

    fn expected_code(self, legacy: bool) -> [u8; 4] {
        // Independent Normal-view display codes for the analytical directions.
        // (n+1)*255/2 rounded, camera axes X/Y/Z, no shader calculation here.
        if self.witness() {
            if legacy {
                [251, 128, 158, 255]
            } else {
                [158, 128, 251, 255]
            }
        } else if matches!(self, Self::QuarterTurn) {
            [128, 218, 218, 255]
        } else {
            [218, 128, 218, 255]
        }
    }
}

#[derive(Clone, Copy)]
enum Variant {
    Live,
    Desired,
    Legacy,
}

#[derive(Clone, Copy, Debug)]
enum Appearance {
    Normal,
    Pbr,
}

#[derive(Clone, Copy)]
struct Quad {
    a: Vec3,
    b: Vec3,
    center: Vec3,
    normal: Vec3,
}

fn rest_quad() -> Quad {
    // Positive-Z CCW winding: A×B ∝ (1,0,1).
    Quad {
        a: Vec3::new(0.125, 0.0, -0.125),
        b: Vec3::new(0.0, 0.25, 0.0),
        center: Vec3::ZERO,
        normal: Vec3::new(1.0, 0.0, 1.0) * core::f32::consts::FRAC_1_SQRT_2,
    }
}

fn baked_quad(case: Case, variant: Variant) -> Quad {
    let mut q = rest_quad();
    if matches!(variant, Variant::Live) {
        return q;
    }
    // Independent baked geometry and normal oracle. Every transform's
    // vertex positions are explicit arithmetic, NOT Mat4::transform_point,
    // JointPalette::deform, or inverse-transpose code from the renderer.
    match case {
        Case::NonuniformSingle | Case::NonuniformBlend => {
            q.a = Vec3::new(0.25, 0.0, -0.0625);
            // Cross of posed A and B gives (1,0,4), while the old forward
            // normal transform gives (4,0,1). Both are unit-length below.
            let direction = if matches!(variant, Variant::Legacy) {
                Vec3::new(4.0, 0.0, 1.0)
            } else {
                Vec3::new(1.0, 0.0, 4.0)
            };
            q.normal = direction / 17.0_f32.sqrt();
        }
        Case::Translation | Case::TranslationBlend => {
            q.center = Vec3::new(0.25, -0.125, 0.25);
        }
        Case::UniformScale => {
            q.a = Vec3::new(0.25, 0.0, -0.25);
            q.b = Vec3::new(0.0, 0.5, 0.0);
        }
        Case::QuarterTurn => {
            q.a = Vec3::new(0.0, 0.125, -0.125);
            q.b = Vec3::new(-0.25, 0.0, 0.0);
            q.normal = Vec3::new(0.0, 1.0, 1.0) * core::f32::consts::FRAC_1_SQRT_2;
        }
        _ => {}
    }
    q
}

fn frame(case: Case, variant: Variant, appearance: Appearance, node: NodeId) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.ambient = [0.02; 3];
    frame.sun.direction = Vec3::Z;
    frame.sun.color = [2.0; 3];

    let Quad {
        a,
        b,
        center,
        normal,
    } = baked_quad(case, variant);
    let vertices = [
        (center - a - b, [0.0, 1.0]),
        (center + a - b, [1.0, 1.0]),
        (center + a + b, [1.0, 0.0]),
        (center - a + b, [0.0, 0.0]),
    ]
    .into_iter()
    .map(|(position, uv)| Vertex {
        position,
        normal,
        uv,
    })
    .collect();
    let mut mesh = MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap();
    let live = matches!(variant, Variant::Live);
    if live {
        let joints = if matches!(case, Case::NonuniformBlend | Case::TranslationBlend) {
            [0, 1, 0, 0]
        } else {
            [0; 4]
        };
        mesh.set_joints(Some(vec![joints; 4])).unwrap();
        if !matches!(case, Case::Unpaired) {
            mesh.set_weights(Some(vec![case.weights(); 4])).unwrap();
        }
        frame.skin_palettes.push(SkinPalette::new(case.palette()));
    }
    let material = Arc::new(Material {
        base_color: [0.6, 0.6, 0.6, 1.0],
        metallic: 0.0,
        roughness: 1.0,
        specular: 0.0,
        shading_model: match appearance {
            Appearance::Normal => ShadingModel::Normal,
            Appearance::Pbr => ShadingModel::Standard,
        },
        // Geometry is front-facing in all fixtures; the explicit two-sided
        // flag keeps this a normal-transform test, not a culling test.
        double_sided: true,
        ..Default::default()
    });
    let model = Mat4::from_translation(Vec3::new(0.0, 0.0, -2.0));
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
        let i = (4 * (y * SIZE + x)) as usize;
        self.rgba[i..i + 4].try_into().unwrap()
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

    fn coverage(&self, case: Case) -> usize {
        let [left, top, right, bottom] = case.rect();
        let mut count = 0;
        for y in 0..SIZE {
            for x in 0..SIZE {
                let expected = (left..right).contains(&x) && (top..bottom).contains(&y);
                let pixel = self.pixel([x, y]);
                assert_eq!(pixel[3], 255);
                assert_eq!(pixel != BLACK, expected, "{} ({x},{y})", case.label());
                if let Some(depth) = &self.depth {
                    let d = depth[(y * SIZE + x) as usize];
                    if expected {
                        assert!(d > 0.0 && d < 1.0, "visible geometry depth");
                    } else {
                        assert_eq!(d, 1.0);
                    }
                }
                count += usize::from(expected);
            }
        }
        assert_eq!(count, ((right - left) * (bottom - top)) as usize);
        count
    }

    fn center(&self, case: Case) -> [u8; 4] {
        self.pixel(case.probe())
    }

    fn normal_code(&self, case: Case, legacy: bool) {
        let actual = self.center(case);
        let expected = case.expected_code(legacy);
        if self.depth.is_some() {
            assert_eq!(actual, expected, "independent analytic CPU Normal color");
        } else {
            // The same-backend full image comparison remains exact;
            // allow one display code only against the independent
            // analytical expectation across native GPU encoders.
            assert!(
                actual[..3]
                    .iter()
                    .zip(&expected[..3])
                    .all(|(&a, &b)| a.abs_diff(b) <= 1)
            );
            assert_eq!(actual[3], 255);
        }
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

fn geometry_controls(case: Case, live: &Frame, baked: &Frame, actual: &Capture, desired: &Capture) {
    assert_eq!(
        actual.depth, desired.depth,
        "same independently baked depth"
    );
    if actual.depth.is_some() {
        let other = capture_cpu(live, 4);
        assert_eq!(other.rgba, actual.rgba);
        assert_eq!(other.depth, actual.depth);
        let [left, top, right, bottom] = case.rect();
        for pixel in [case.probe(), [left, top], [right - 1, bottom - 1], [0, 0]] {
            assert_eq!(
                live.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                baked.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                "independent posed geometry pick {pixel:?}"
            );
        }
        assert!(live.pick_pixel(case.probe(), [SIZE; 2]).unwrap().is_some());
        assert!(live.pick_pixel([0, 0], [SIZE; 2]).unwrap().is_none());
    }
}

fn gray(pixel: [u8; 4]) -> u8 {
    // Ordinary neutral standard-material directional light, not a second
    // analytic BRDF implementation. Compare exact baked pixels on each
    // backend and require a large independent illumination separation.
    assert_eq!(pixel[0], pixel[1]);
    assert_eq!(pixel[1], pixel[2]);
    assert_eq!(pixel[3], 255);
    assert!(pixel[0] > 0);
    pixel[0]
}

fn run_cases(mode: &str, render: &mut impl FnMut(&Frame) -> Capture, failures: &mut Vec<String>) {
    let node = Scene::new()
        .add_root(Node::new("independent skin normal oracle"))
        .unwrap();
    for case in CASES {
        for appearance in [Appearance::Normal, Appearance::Pbr] {
            let live = frame(case, Variant::Live, appearance, node);
            let desired_frame = frame(case, Variant::Desired, appearance, node);
            let actual = render(&live);
            let desired = render(&desired_frame);
            let coverage = actual.coverage(case);
            assert_eq!(desired.coverage(case), coverage);
            geometry_controls(case, &live, &desired_frame, &actual, &desired);
            let geo = if actual.depth.is_some() {
                "exact"
            } else {
                "na"
            };
            let diff = actual.diff(&desired);
            match appearance {
                Appearance::Normal => desired.normal_code(case, false),
                Appearance::Pbr => {
                    gray(desired.center(case));
                }
            }
            if case.witness() {
                let legacy = render(&frame(case, Variant::Legacy, appearance, node));
                assert_eq!(legacy.coverage(case), coverage);
                assert_eq!(actual.depth, legacy.depth);
                let separation = desired.diff(&legacy);
                let old_diff = actual.diff(&legacy);
                assert_eq!(
                    separation, coverage,
                    "distinct independent normals on every covered pixel"
                );
                match appearance {
                    Appearance::Normal => legacy.normal_code(case, true),
                    Appearance::Pbr => {
                        let lit = gray(desired.center(case));
                        let old = gray(legacy.center(case));
                        assert!(lit > old && lit - old >= 20, "directional normal contrast");
                    }
                }
                if diff != 0 {
                    // Only the exact old forward-normal baked image is a
                    // valid baseline red. An arbitrary mismatch is not it.
                    assert_eq!(old_diff, 0, "not the independently baked legacy image");
                    assert_eq!(diff, separation);
                    failures.push(format!(
                        "{mode} case={} appearance={appearance:?}",
                        case.label()
                    ));
                } else {
                    assert_eq!(old_diff, separation);
                }
                println!(
                    "R41_SKIN_NORMAL_WITNESS {mode} case={} appearance={appearance:?} coverage={coverage} desired_diff={diff} legacy_diff={old_diff} separation={separation} depth={geo} pick={geo} worker={geo} actual={:?} desired={:?} legacy={:?}",
                    case.label(),
                    actual.center(case),
                    desired.center(case),
                    legacy.center(case)
                );
            } else {
                assert_eq!(diff, 0, "positive whole-image pose control");
                println!(
                    "R41_SKIN_NORMAL_CONTROL {mode} case={} appearance={appearance:?} coverage={coverage} desired_diff=0 depth={geo} pick={geo} worker={geo} center={:?}",
                    case.label(),
                    desired.center(case)
                );
            }
        }
    }
}

#[test]
fn cpu_skinned_nonuniform_normals_match_baked_inverse_transpose() {
    let mut failures = Vec::new();
    run_cases("CPU", &mut |frame| capture_cpu(frame, 1), &mut failures);
    println!(
        "R41_SKIN_NORMAL_SUMMARY CPU witnesses=4 controls=18 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R41 skin normal inverse-transpose gap {failures:#?}"
    );
}

#[test]
#[ignore = "requires a native WebGPU adapter"]
fn gpu_skinned_nonuniform_normals_match_baked_inverse_transpose() {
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
        if std::env::var_os("TRIA_R41_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R41_SKIN_NORMAL_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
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
        "R41_SKIN_NORMAL_SUMMARY GPU witnesses=12 controls=54 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R41 skin normal inverse-transpose gap {failures:#?}"
    );
}

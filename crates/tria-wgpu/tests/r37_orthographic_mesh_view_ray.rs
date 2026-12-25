//! R37: test-only ordinary orthographic mesh view-ray oracle.
//! Explicit known standard camera versus legacy combined-only frames.
//! No physical GPU/cross-backend parity or fog/culling claims.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Fog, Frame, Material, NodeShadows, ShadingModel, SoftwareFramebuffer,
    Texture, TextureFilter, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const CENTER: [u32; 2] = [32, 32];
const BLACK: [u8; 4] = [0, 0, 0, 255];
const RED: [u8; 4] = [255, 0, 0, 255];
const GREEN: [u8; 4] = [0, 255, 0, 255];
const BLUE: [u8; 4] = [0, 0, 255, 255];
const GRAY: [u8; 4] = [153, 153, 153, 255];
const SHIFTS: [i32; 3] = [0, 4, -4];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

#[derive(Clone, Copy)]
struct Case {
    name: &'static str,
    half: f32,
    back: Vec3,
    rect: [u32; 2],
}

const CASES: [Case; 3] = [
    Case {
        name: "z_unit",
        half: 1.0,
        back: Vec3::Z,
        rect: [20, 44],
    },
    Case {
        name: "z_zoom",
        half: 0.5,
        back: Vec3::Z,
        rect: [8, 56],
    },
    Case {
        name: "x_unit",
        half: 1.0,
        back: Vec3::X,
        rect: [20, 44],
    },
];

fn model(case: Case) -> Mat4 {
    if case.back == Vec3::X {
        // Exact proper cardinal rotation: local X→-Z, Y→Y, Z→X.
        Mat4::from_cols([
            0.0, 0.0, -1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0,
        ])
    } else {
        Mat4::IDENTITY
    }
}

#[derive(Clone, Copy)]
struct Camera {
    eye: Vec3,
    back: Vec3,
    model: Mat4,
    view: Mat4,
    projection: Mat4,
}

impl Camera {
    fn vp(self) -> Mat4 {
        self.projection.mul_mat4(self.view)
    }

    fn orthographic(case: Case, shift: i32) -> Self {
        let s = shift as f32;
        let eye = case.back * 4.0 + Vec3::Y * s;
        let view = Mat4::look_at_rh(eye, eye - case.back, Vec3::Y).unwrap();
        let b = case.half;
        // Translate the projection center opposite the eye translation.
        // Exact power-of-two bounds preserve the represented combined VP
        // coefficients; cancellation may change only the sign bit of zero.
        let projection = Mat4::orthographic_rh_zo(-b, b, -b - s, b - s, 0.0, 8.0).unwrap();
        Self {
            eye,
            back: case.back,
            model: model(case),
            view,
            projection,
        }
    }

    fn perspective(shift: i32) -> Self {
        let eye = Vec3::new(0.0, shift as f32, 4.0);
        Self {
            eye,
            back: Vec3::Z,
            model: Mat4::IDENTITY,
            view: Mat4::look_at_rh(eye, eye - Vec3::Z, Vec3::Y).unwrap(),
            projection: Mat4::perspective_rh_zo(std::f32::consts::FRAC_PI_2, 1.0, 0.1, 8.0)
                .unwrap(),
        }
    }
}

struct Setup {
    node: NodeId,
    mesh: Arc<MeshData>,
    matcap: Arc<Texture>,
}

impl Setup {
    fn new() -> Self {
        let node = Scene::new()
            .add_root(Node::new("orthographic mesh view ray"))
            .unwrap();
        let mesh = MeshData::plane(0.75, 0.75).unwrap();
        assert_eq!(mesh.vertices().len(), 4);
        assert!(mesh.vertices().iter().all(|v| {
            v.position.x.abs() == 0.375
                && v.position.y.abs() == 0.375
                && v.position.z == 0.0
                && v.normal == Vec3::Z
        }));
        Self {
            node,
            mesh: Arc::new(mesh),
            // Top/middle/bottom independent nearest-sampled pure sRGB rows.
            matcap: Arc::new(
                Texture::new(1, 3, [RED, GREEN, BLUE].concat())
                    .unwrap()
                    .with_color_space(ColorSpace::Srgb)
                    .with_filter(TextureFilter::Nearest),
            ),
        }
    }

    fn frame(&self, camera: Camera, material: Material, legacy: bool) -> Frame {
        let mut f = if legacy {
            Frame::new(camera.vp(), camera.eye)
        } else {
            Frame::new_with_camera(camera.view, camera.projection, camera.eye)
        };
        assert_eq!(f.view_projection, camera.vp());
        f.clear = [0.0, 0.0, 0.0, 1.0];
        f.post_process.tone_map = ToneMapMode::Linear;
        f.ambient = [0.0; 3];
        f.sun.direction = camera.back;
        f.sun.color = [0.5; 3];
        // Default LightingRig includes both hemisphere and SH fill.
        // Neither belongs in the independent pure directional GGX oracle.
        f.lights.sun = Some(f.sun);
        f.lights.hemisphere = None;
        f.lights.environment = None;
        f.lights.fog = Fog::None;
        f.environment = None;
        assert!(f.lights.directionals.is_empty());
        assert!(f.lights.points.is_empty());
        assert!(f.lights.spots.is_empty());
        assert!(f.lights.rects.is_empty());
        assert!(f.csm.is_none());
        let mut draw = Draw::new(
            self.node,
            self.mesh.clone(),
            Arc::new(material),
            camera.model,
        )
        .unwrap();
        draw.shadows = NodeShadows {
            cast: false,
            receive: false,
        };
        f.draws.push(draw);
        f.sort();
        f
    }

    fn matcap(&self) -> Material {
        Material {
            base_color: [1.0; 4],
            matcap_texture: Some(self.matcap.clone()),
            shading_model: ShadingModel::Matcap,
            double_sided: true,
            ..Default::default()
        }
    }
}

fn unlit(rgb: [f32; 3]) -> Material {
    Material {
        base_color: [rgb[0], rgb[1], rgb[2], 1.0],
        shading_model: ShadingModel::Unlit,
        double_sided: true,
        ..Default::default()
    }
}

fn pure_rgb(color: [u8; 4]) -> [f32; 3] {
    [color[0], color[1], color[2]].map(|c| f32::from(c) / 255.0)
}

fn pbr() -> Material {
    Material {
        base_color: [0.5, 0.5, 0.5, 1.0],
        metallic: 1.0,
        roughness: 0.5,
        shading_model: ShadingModel::Standard,
        double_sided: true,
        ..Default::default()
    }
}

fn diagnostic(kind: ShadingModel) -> Material {
    Material {
        base_color: [1.0; 4],
        shading_model: kind,
        double_sided: true,
        ..Default::default()
    }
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
        assert_eq!(self.depth, other.depth, "same-VP exact depth");
    }

    fn cpu(&self) -> bool {
        self.depth.is_some()
    }

    fn ortho_coverage(&self, case: Case) -> usize {
        let [lo, hi] = case.rect;
        let mut count = 0;
        for y in 0..SIZE {
            for x in 0..SIZE {
                let inside = (lo..hi).contains(&x) && (lo..hi).contains(&y);
                let pixel = self.pixel([x, y]);
                assert_eq!(pixel[3], 255);
                assert_eq!(pixel != BLACK, inside, "{} ({x},{y}) {pixel:?}", case.name);
                if let Some(depth) = &self.depth {
                    assert_eq!(
                        depth[(y * SIZE + x) as usize].to_bits(),
                        (if inside { 0.5_f32 } else { 1.0_f32 }).to_bits()
                    );
                }
                count += usize::from(inside);
            }
        }
        assert_eq!(count, ((hi - lo) * (hi - lo)) as usize);
        count
    }

    fn ortho_solid(&self, case: Case, color: [u8; 4]) {
        self.ortho_coverage(case);
        let [lo, hi] = case.rect;
        for y in lo..hi {
            for x in lo..hi {
                assert_eq!(self.pixel([x, y]), color, "independent solid oracle");
            }
        }
    }

    fn nonempty(&self) -> usize {
        let mut count = 0;
        for p in self.rgba.as_chunks::<4>().0 {
            assert_eq!(p[3], 255);
            count += usize::from(*p != BLACK);
        }
        assert!(count > 0);
        count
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

fn same_vp(actual: Mat4, reference: Mat4) {
    // Exact nonzero coefficients, with the two IEEE zero signs treated
    // as the same finite projection coefficient.
    assert!(
        actual
            .elements
            .iter()
            .zip(reference.elements)
            .all(|(&a, b)| { a.to_bits() == b.to_bits() || (a == 0.0 && b == 0.0) })
    );
}

fn geometry_controls(actual: &Frame, reference: &Frame, capture: &Capture) {
    same_vp(actual.view_projection, reference.view_projection);
    if capture.cpu() {
        let workers = capture_cpu(actual, 4);
        assert_eq!(workers.rgba, capture.rgba, "requested worker budget color");
        workers.depth_exact(capture);
        assert!(actual.pick_pixel(CENTER, [SIZE; 2]).unwrap().is_some());
        assert!(actual.pick_pixel([0, 0], [SIZE; 2]).unwrap().is_none());
        for pixel in [CENTER, [24, 25], [40, 39], [0, 0]] {
            assert_eq!(
                actual.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                reference.pick_pixel(pixel, [SIZE; 2]).unwrap(),
                "same-VP geometric pick {pixel:?}"
            );
        }
    }
}

fn legacy_color(shift: i32) -> [u8; 4] {
    if shift > 0 {
        BLUE
    } else if shift < 0 {
        RED
    } else {
        GREEN
    }
}

fn gray_code(p: [u8; 4]) -> u8 {
    assert_eq!(p[0], p[1]);
    assert_eq!(p[1], p[2]);
    assert_eq!(p[3], 255);
    p[0]
}

fn control(mode: &str, case: Case, shift: i32, kind: &str, capture: &Capture) {
    let coverage = capture.ortho_coverage(case);
    let geometry = if capture.cpu() { "exact" } else { "na" };
    println!(
        "R37_ORTHO_VIEW_CONTROL {mode} case={} shift={shift} kind={kind} coverage={coverage} same_vp=true oracle=true depth={geometry} center={:?}",
        case.name,
        capture.pixel(CENTER)
    );
}

#[allow(clippy::too_many_arguments)]
fn witness(
    mode: &str,
    case: Case,
    shift: i32,
    kind: &str,
    actual: &Capture,
    desired: &Capture,
    legacy: &Capture,
    failures: &mut Vec<String>,
) {
    let count = actual.ortho_coverage(case);
    assert_eq!(desired.ortho_coverage(case), count);
    assert_eq!(legacy.ortho_coverage(case), count);
    actual.depth_exact(desired);
    actual.depth_exact(legacy);
    let reference_diff = actual.color_diff(desired);
    let legacy_diff = actual.color_diff(legacy);
    let separation = desired.color_diff(legacy);
    assert!(
        separation > 0,
        "independent desired/legacy image separation"
    );
    if kind == "matcap" {
        assert_eq!(separation, count);
        assert_eq!(desired.pixel(CENTER), GREEN);
        assert_eq!(legacy.pixel(CENTER), legacy_color(shift));
    } else {
        assert_eq!(desired.pixel(CENTER), GRAY);
    }
    if reference_diff != 0 {
        // Only the exact legacy image is a meaningful expected-red outcome.
        assert_eq!(legacy_diff, 0, "unrelated appearance mismatch");
        assert_eq!(reference_diff, separation);
        failures.push(format!(
            "{mode} case={} shift={shift} kind={kind} reference_diff={reference_diff}",
            case.name
        ));
    } else {
        assert_eq!(legacy_diff, separation);
    }
    let geometry = if actual.cpu() { "exact" } else { "na" };
    println!(
        "R37_ORTHO_VIEW_WITNESS {mode} case={} shift={shift} kind={kind} coverage={count} same_vp=true reference_diff={reference_diff} legacy_diff={legacy_diff} separation={separation} depth={geometry} pick={geometry} worker={geometry} actual={:?} expected={:?} legacy={:?}",
        case.name,
        actual.pixel(CENTER),
        desired.pixel(CENTER),
        legacy.pixel(CENTER)
    );
}

fn run_orthographic(
    setup: &Setup,
    mode: &str,
    render: &mut impl FnMut(&Frame) -> Capture,
    failures: &mut Vec<String>,
) {
    for case in CASES {
        let centered = Camera::orthographic(case, 0);
        let green_frame = setup.frame(centered, unlit(pure_rgb(GREEN)), false);
        let green = render(&green_frame);
        green.ortho_solid(case, GREEN);
        // Independent constant metallic GGX oracle at v=n=l=+camera-back:
        // r=.5 ⇒ alpha²=1/16; D=16/π, G=1, F=.5, nl=nv=1,
        // radiance=.5 ⇒ outgoing linear radiance 1/π.
        let linear = std::f32::consts::FRAC_1_PI;
        let gray_frame = setup.frame(centered, unlit([linear; 3]), false);
        let gray = render(&gray_frame);
        gray.ortho_solid(case, GRAY);
        println!(
            "R37_ORTHO_VIEW_REFERENCE {mode} case={} coverage={} matcap={:?} pbr={:?}",
            case.name,
            green.ortho_coverage(case),
            green.pixel(CENTER),
            gray.pixel(CENTER)
        );
        for shift in SHIFTS {
            let camera = Camera::orthographic(case, shift);
            same_vp(camera.vp(), centered.vp());

            let actual_frame = setup.frame(camera, setup.matcap(), false);
            let known = render(&actual_frame);
            geometry_controls(&actual_frame, &green_frame, &known);
            known.depth_exact(&green);
            let legacy_frame = setup.frame(camera, setup.matcap(), true);
            let legacy = render(&legacy_frame);
            let expected_old = legacy_color(shift);
            let old_ref_frame = setup.frame(camera, unlit(pure_rgb(expected_old)), true);
            let old_ref = render(&old_ref_frame);
            old_ref.ortho_solid(case, expected_old);
            assert_eq!(
                legacy.color_diff(&old_ref),
                0,
                "legacy combined-only Matcap"
            );
            legacy.depth_exact(&old_ref);
            control(mode, case, shift, "legacy_matcap", &legacy);
            if shift == 0 {
                assert_eq!(known.color_diff(&green), 0, "centered orthographic Matcap");
                control(mode, case, shift, "matcap_center", &known);
            } else {
                witness(
                    mode, case, shift, "matcap", &known, &green, &legacy, failures,
                );
            }

            let actual_frame = setup.frame(camera, pbr(), false);
            let known = render(&actual_frame);
            geometry_controls(&actual_frame, &gray_frame, &known);
            let legacy = render(&setup.frame(camera, pbr(), true));
            legacy.ortho_coverage(case);
            legacy.depth_exact(&gray);
            assert_ne!(
                legacy.color_diff(&gray),
                0,
                "old eye-relative GGX image must differ"
            );
            let old_center = gray_code(legacy.pixel(CENTER));
            // Analytic old center: near aligned when s=0 (~153);
            // s=±4 gives ≈56. Small display rounding variation is
            // allowed here only; desired and legacy whole-image equality
            // checks above and below are exact on each backend.
            if shift == 0 {
                assert!(old_center.abs_diff(153) <= 1, "centered legacy GGX");
            } else {
                assert!((53..=60).contains(&old_center), "shifted legacy GGX");
            }
            control(mode, case, shift, "legacy_pbr", &legacy);
            witness(mode, case, shift, "pbr", &known, &gray, &legacy, failures);

            if shift != 0 {
                for (kind, material) in [
                    ("unlit_shift", unlit([1.0, 0.0, 1.0])),
                    ("normal_shift", diagnostic(ShadingModel::Normal)),
                    ("depth_shift", diagnostic(ShadingModel::Depth)),
                ] {
                    let frame = setup.frame(camera, material.clone(), false);
                    let reference_frame = setup.frame(centered, material, false);
                    let actual = render(&frame);
                    let reference = render(&reference_frame);
                    assert_eq!(actual.ortho_coverage(case), reference.ortho_coverage(case));
                    assert_eq!(actual.color_diff(&reference), 0, "same-VP {kind} control");
                    actual.depth_exact(&reference);
                    geometry_controls(&frame, &reference_frame, &actual);
                    let center = actual.pixel(CENTER);
                    match kind {
                        "unlit_shift" => assert_eq!(center, [255, 0, 255, 255]),
                        "normal_shift" => {
                            assert_eq!(center[0], center[1]);
                            assert!([127, 128].contains(&center[0]));
                            assert_eq!(center[2], 255);
                        }
                        "depth_shift" => assert!([127, 128].contains(&gray_code(center))),
                        _ => unreachable!(),
                    }
                    control(mode, case, shift, kind, &actual);
                }
            }
        }
    }
}

fn run_perspective(setup: &Setup, mode: &str, render: &mut impl FnMut(&Frame) -> Capture) {
    for shift in [3, -3] {
        let camera = Camera::perspective(shift);
        // FOV 90°, world-square mean is at screen y~56 or 8.
        // This point is strictly inside all four sample positions.
        let pixel = [32, if shift > 0 { 56 } else { 8 }];
        let expected_color = legacy_color(shift);
        let actual = render(&setup.frame(camera, setup.matcap(), false));
        let combined = render(&setup.frame(camera, setup.matcap(), true));
        let reference = render(&setup.frame(camera, unlit(pure_rgb(expected_color)), true));
        let coverage = actual.nonempty();
        assert_eq!(coverage, reference.nonempty());
        assert_eq!(actual.color_diff(&combined), 0);
        assert_eq!(actual.color_diff(&reference), 0);
        assert_eq!(actual.pixel(pixel), expected_color);
        actual.depth_exact(&combined);
        actual.depth_exact(&reference);
        println!(
            "R37_ORTHO_VIEW_PERSPECTIVE {mode} shift={shift} kind=matcap coverage={coverage} legacy_diff=0 reference_diff=0 center={:?}",
            actual.pixel(pixel)
        );

        let actual = render(&setup.frame(camera, pbr(), false));
        let combined = render(&setup.frame(camera, pbr(), true));
        assert_eq!(actual.nonempty(), coverage);
        assert_eq!(
            actual.color_diff(&combined),
            0,
            "perspective legacy view ray"
        );
        actual.depth_exact(&combined);
        let center = gray_code(actual.pixel(pixel));
        // Analytic view-to-eye inclination 3:4 ⇒ near sRGB 69,
        // not the parallel orthographic head-on highlight (153).
        assert!((65..=73).contains(&center), "perspective GGX witness");
        println!(
            "R37_ORTHO_VIEW_PERSPECTIVE {mode} shift={shift} kind=pbr coverage={coverage} legacy_diff=0 center={:?}",
            actual.pixel(pixel)
        );
    }
}

#[test]
fn cpu_orthographic_mesh_shading_uses_parallel_view_rays() {
    let setup = Setup::new();
    let mut failures = Vec::new();
    let mut render = |frame: &Frame| capture_cpu(frame, 1);
    run_orthographic(&setup, "CPU", &mut render, &mut failures);
    run_perspective(&setup, "CPU", &mut render);
    println!(
        "R37_ORTHO_VIEW_SUMMARY CPU witnesses=15 controls=43 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R37_ORTHOGRAPHIC_MESH_VIEW_RAY_RED {failures:#?}"
    );
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_orthographic_mesh_shading_uses_parallel_view_rays() {
    let setup = Setup::new();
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
        if std::env::var_os("TRIA_R37_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R37_ORTHO_VIEW_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        let mut render = |frame: &Frame| Capture {
            rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
            depth: None,
        };
        run_orthographic(&setup, &mode, &mut render, &mut failures);
        run_perspective(&setup, &mode, &mut render);
        gpu.check_errors().unwrap();
    }
    println!(
        "R37_ORTHO_VIEW_SUMMARY GPU witnesses=45 controls=129 differing={}",
        failures.len()
    );
    assert_eq!(
        failures.len(),
        0,
        "R37_ORTHOGRAPHIC_MESH_VIEW_RAY_RED {failures:#?}"
    );
}

//! R61 test-first: reflected nonuniform skin normal live-vs-independent baked oracle.
//! Separate from R41/R42. Native software Vulkan only; no timing/ABI/winding change.
#![cfg(not(target_arch = "wasm32"))]

use std::{fs, path::Path, sync::Arc};

use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    Draw, Frame, Material, ShadingModel, SkinPalette, SoftwareFramebuffer, ToneMapMode,
};
use tria_scene::{Node, NodeId, Scene};
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: u32 = 64;
const BLACK: [u8; 4] = [0, 0, 0, 255];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Case {
    ReflectedSingle,
    ReflectedBlend,
    ReflectedInactiveNonAffine,
    ReflectedUniform,
    PositiveNonuniform,
    NonAffineActive,
    Identity,
    ZeroWeights,
    TinyWeights,
    Unpaired,
    Unbound,
}
const CASES: [Case; 11] = [
    Case::ReflectedSingle,
    Case::ReflectedBlend,
    Case::ReflectedInactiveNonAffine,
    Case::ReflectedUniform,
    Case::PositiveNonuniform,
    Case::NonAffineActive,
    Case::Identity,
    Case::ZeroWeights,
    Case::TinyWeights,
    Case::Unpaired,
    Case::Unbound,
];

impl Case {
    fn label(self) -> &'static str {
        match self {
            Self::ReflectedSingle => "reflected-single",
            Self::ReflectedBlend => "reflected-blend",
            Self::ReflectedInactiveNonAffine => "reflected-inactive-nonaffine",
            Self::ReflectedUniform => "reflected-uniform",
            Self::PositiveNonuniform => "positive-nonuniform",
            Self::NonAffineActive => "nonaffine-active",
            Self::Identity => "identity",
            Self::ZeroWeights => "zero-weights",
            Self::TinyWeights => "tiny-weights",
            Self::Unpaired => "unpaired",
            Self::Unbound => "unbound",
        }
    }

    fn witness(self) -> bool {
        matches!(
            self,
            Self::ReflectedSingle | Self::ReflectedBlend | Self::ReflectedInactiveNonAffine
        )
    }

    fn palette(self) -> Vec<Mat4> {
        let reflected = Mat4::from_scale(Vec3::new(-2.0, 1.0, 0.5));
        let mut nonaffine = reflected;
        // Each authored rest vertex has x + z == 0 exactly. Thus the
        // homogeneous w remains 1 at every vertex despite non-affine rows.
        nonaffine.elements[3] = 1.0;
        nonaffine.elements[11] = 1.0;
        match self {
            Self::ReflectedBlend => vec![
                Mat4::from_scale(Vec3::new(-1.0, 1.0, 0.25)),
                Mat4::from_scale(Vec3::new(-3.0, 1.0, 0.75)),
            ],
            Self::ReflectedInactiveNonAffine => vec![reflected, nonaffine],
            Self::NonAffineActive => vec![nonaffine],
            Self::ReflectedUniform => vec![Mat4::from_scale(Vec3::new(-2.0, 2.0, 2.0))],
            Self::PositiveNonuniform => vec![Mat4::from_scale(Vec3::new(2.0, 1.0, 0.5))],
            Self::Identity => vec![Mat4::IDENTITY],
            _ => vec![reflected],
        }
    }

    fn influences(self) -> ([u16; 4], [f32; 4]) {
        match self {
            Self::ReflectedBlend => ([0, 1, 0, 0], [1.0, 1.0, 0.0, 0.0]),
            Self::ReflectedInactiveNonAffine => ([0, 1, 1, 1], [1.0, 0.0, 0.0, 0.0]),
            Self::ZeroWeights => ([0; 4], [0.0; 4]),
            Self::TinyWeights => ([0; 4], [1e-6, 0.0, 0.0, 0.0]),
            _ => ([0; 4], [1.0, 0.0, 0.0, 0.0]),
        }
    }

    fn rect(self) -> [u32; 4] {
        if self.witness() || matches!(self, Self::NonAffineActive | Self::PositiveNonuniform) {
            [24, 24, 40, 40]
        } else if self == Self::ReflectedUniform {
            [24, 16, 40, 48]
        } else {
            [28, 24, 36, 40]
        }
    }

    fn expected_code(self, legacy: bool) -> [u8; 4] {
        // Analytical display RGB from n in camera axes and (n+1)*255/2.
        if self.witness() {
            if legacy {
                [4, 128, 158, 255]
            } else {
                [97, 128, 251, 255]
            }
        } else {
            match self {
                Self::NonAffineActive => [4, 128, 158, 255],
                Self::PositiveNonuniform => [158, 128, 251, 255],
                Self::ReflectedUniform => [37, 128, 218, 255],
                _ => [218, 128, 218, 255],
            }
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Variant {
    Live,
    Desired,
    Legacy,
}

#[derive(Clone, Copy)]
enum Appearance {
    Normal,
    Pbr,
}
impl Appearance {
    fn label(self) -> &'static str {
        match self {
            Self::Normal => "normal",
            Self::Pbr => "pbr",
        }
    }
}

fn frame(case: Case, variant: Variant, appearance: Appearance, node: NodeId) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame.ambient = [0.02; 3];
    frame.sun.direction = Vec3::Z;
    frame.sun.color = [2.0; 3];

    let mut a = Vec3::new(0.125, 0.0, -0.125);
    let mut b = Vec3::new(0.0, 0.25, 0.0);
    let mut normal = Vec3::new(1.0, 0.0, 1.0) * core::f32::consts::FRAC_1_SQRT_2;
    if variant != Variant::Live {
        // Independent binary-exact posed positions, no renderer matrix
        // operation or animation bake API in either reference.
        if case.witness() || case == Case::NonAffineActive {
            a = Vec3::new(-0.25, 0.0, -0.0625);
            // Det<0: oriented inverse transpose is (-1,0,4)/sqrt17;
            // the original forward transform is (-4,0,1)/sqrt17.
            let direction = if variant == Variant::Legacy || case == Case::NonAffineActive {
                Vec3::new(-4.0, 0.0, 1.0)
            } else {
                Vec3::new(-1.0, 0.0, 4.0)
            };
            normal = direction / 17.0_f32.sqrt();
        } else if case == Case::PositiveNonuniform {
            a = Vec3::new(0.25, 0.0, -0.0625);
            normal = Vec3::new(1.0, 0.0, 4.0) / 17.0_f32.sqrt();
        } else if case == Case::ReflectedUniform {
            a = Vec3::new(-0.25, 0.0, -0.25);
            b = Vec3::new(0.0, 0.5, 0.0);
            normal = Vec3::new(-1.0, 0.0, 1.0) * core::f32::consts::FRAC_1_SQRT_2;
        }
    }
    let vertices = [
        (-a - b, [0.0, 1.0]),
        (a - b, [1.0, 1.0]),
        (a + b, [1.0, 0.0]),
        (-a + b, [0.0, 0.0]),
    ]
    .into_iter()
    .map(|(position, uv)| Vertex {
        position,
        normal,
        uv,
    })
    .collect();
    let mut mesh = MeshData::from_vertices(vertices, vec![0, 1, 2, 0, 2, 3]).unwrap();
    if variant == Variant::Live {
        let (joints, weights) = case.influences();
        mesh.set_joints(Some(vec![joints; 4])).unwrap();
        if case != Case::Unpaired {
            mesh.set_weights(Some(vec![weights; 4])).unwrap();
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
        // Reflected winding itself stays unchanged. Authored and baked
        // references have identical index order; two-sided is explicit.
        double_sided: true,
        ..Default::default()
    });
    let mut draw = Draw::new(
        node,
        Arc::new(mesh),
        material,
        Mat4::from_translation(Vec3::new(0.0, 0.0, -2.0)),
    )
    .unwrap();
    if variant == Variant::Live && case != Case::Unbound {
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
    fn pixel(&self, x: u32, y: u32) -> [u8; 4] {
        let at = (4 * (y * SIZE + x)) as usize;
        self.rgba[at..at + 4].try_into().unwrap()
    }

    fn coverage(&self, case: Case) -> usize {
        assert_eq!(self.rgba.len(), (SIZE * SIZE * 4) as usize);
        let [left, top, right, bottom] = case.rect();
        let mut visible = 0;
        for y in 0..SIZE {
            for x in 0..SIZE {
                let inside = (left..right).contains(&x) && (top..bottom).contains(&y);
                let color = self.pixel(x, y);
                assert_eq!(color[3], 255);
                assert_eq!(color != BLACK, inside, "{} {x},{y}", case.label());
                if let Some(depth) = &self.depth {
                    let d = depth[(y * SIZE + x) as usize];
                    if inside {
                        assert!(d > 0.0 && d < 1.0);
                    } else {
                        assert_eq!(d, 1.0);
                    }
                }
                visible += usize::from(inside);
            }
        }
        assert_eq!(visible, ((right - left) * (bottom - top)) as usize);
        visible
    }

    fn difference(&self, other: &Self) -> usize {
        assert_eq!(self.rgba.len(), other.rgba.len());
        let (a, ar) = self.rgba.as_chunks::<4>();
        let (b, br) = other.rgba.as_chunks::<4>();
        assert!(ar.is_empty() && br.is_empty());
        a.iter().zip(b).filter(|(a, b)| a != b).count()
    }

    fn validate_color(&self, case: Case, appearance: Appearance, legacy: bool) -> u8 {
        let center = self.pixel(32, 32);
        match appearance {
            Appearance::Normal => {
                let expected = case.expected_code(legacy);
                if self.depth.is_some() {
                    assert_eq!(center, expected, "CPU analytical Normal-view code");
                } else {
                    assert!(
                        center[..3]
                            .iter()
                            .zip(&expected[..3])
                            .all(|(&a, &b)| a.abs_diff(b) <= 1)
                    );
                    assert_eq!(center[3], 255);
                }
            }
            Appearance::Pbr => {
                assert!(center[0] > 0);
                assert_eq!(center[0], center[1]);
                assert_eq!(center[1], center[2]);
                assert_eq!(center[3], 255);
            }
        }
        center[0]
    }

    fn save(&self, dir: &Path, stem: &str) {
        fs::write(dir.join(format!("{stem}.rgba")), &self.rgba).unwrap();
        if let Some(depth) = &self.depth {
            assert_eq!(depth.len(), (SIZE * SIZE) as usize);
            let bytes: Vec<u8> = depth.iter().flat_map(|v| v.to_le_bytes()).collect();
            fs::write(dir.join(format!("{stem}.f32le")), bytes).unwrap();
        }
    }
}

fn cpu(frame: &Frame, repeat: bool) -> Capture {
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    target
        .render_with_workers(frame, if repeat { 4 } else { 1 })
        .unwrap();
    Capture {
        rgba: target.pixels().as_flattened().to_vec(),
        depth: Some(target.depth().to_vec()),
    }
}

fn gpu(renderer: &mut Renderer, frame: &Frame) -> Capture {
    let result = renderer.render_to_rgba(frame, SIZE, SIZE).unwrap();
    assert_eq!([result.width, result.height], [SIZE; 2]);
    assert_eq!(result.stats.instances, 1);
    assert_eq!(result.stats.triangles, 2);
    assert_eq!(result.stats.color_draws, 1);
    assert_eq!(result.stats.shadow_draws, 0);
    // render_to_rgba performs actual native readback/poll; do not replace
    // with a synthetic or logical fence.
    renderer.check_errors().unwrap();
    Capture {
        rgba: result.rgba,
        depth: None,
    }
}

fn run_cases(
    mode: &str,
    root: Option<&Path>,
    capture: &mut impl FnMut(&Frame, bool) -> Capture,
) -> usize {
    let node = Scene::new()
        .add_root(Node::new("reflected skin normal oracle"))
        .unwrap();
    let mut failures = 0;
    for case in CASES {
        for appearance in [Appearance::Normal, Appearance::Pbr] {
            let stem = format!("{mode}.{}.{}", case.label(), appearance.label());
            let live_frame = frame(case, Variant::Live, appearance, node);
            let desired_frame = frame(case, Variant::Desired, appearance, node);
            let live = capture(&live_frame, false);
            let desired = capture(&desired_frame, false);
            let legacy = case
                .witness()
                .then(|| capture(&frame(case, Variant::Legacy, appearance, node), false));
            // Revisit the original immutable live frame after separate
            // reference draws on the same renderer; CPU repeat uses 4 workers.
            let repeat = capture(&live_frame, true);
            let coverage = live.coverage(case);
            assert_eq!(desired.coverage(case), coverage);
            assert_eq!(repeat.rgba, live.rgba);
            assert_eq!(repeat.depth, live.depth);
            assert_eq!(desired.depth, live.depth);
            let geometry = if live.depth.is_some() {
                let [left, top, right, bottom] = case.rect();
                for p in [[32, 32], [left, top], [right - 1, bottom - 1], [0, 0]] {
                    assert_eq!(
                        live_frame.pick_pixel(p, [SIZE; 2]).unwrap(),
                        desired_frame.pick_pixel(p, [SIZE; 2]).unwrap()
                    );
                }
                assert!(
                    live_frame
                        .pick_pixel([32, 32], [SIZE; 2])
                        .unwrap()
                        .is_some()
                );
                assert!(live_frame.pick_pixel([0, 0], [SIZE; 2]).unwrap().is_none());
                "exact"
            } else {
                "native-readback"
            };
            let desired_color = desired.validate_color(case, appearance, false);
            let diff = live.difference(&desired);
            let (old_diff, contrast) = if let Some(legacy) = &legacy {
                assert_eq!(legacy.coverage(case), coverage);
                assert_eq!(legacy.depth, live.depth);
                let old_color = legacy.validate_color(case, appearance, true);
                if matches!(appearance, Appearance::Pbr) {
                    assert!(desired_color > old_color && desired_color - old_color >= 20);
                }
                let contrast = desired.difference(legacy);
                assert_eq!(contrast, coverage);
                let old_diff = live.difference(legacy);
                if diff == 0 {
                    assert_eq!(old_diff, contrast);
                } else {
                    assert_eq!(diff, contrast);
                    assert_eq!(old_diff, 0, "not the independent legacy image");
                    failures += 1;
                }
                (old_diff, contrast)
            } else {
                assert_eq!(diff, 0, "positive control changed");
                (0, 0)
            };
            if let Some(root) = root {
                live.save(root, &format!("{stem}.live"));
                desired.save(root, &format!("{stem}.desired"));
                repeat.save(root, &format!("{stem}.repeat"));
                if let Some(legacy) = &legacy {
                    legacy.save(root, &format!("{stem}.legacy"));
                }
            }
            println!(
                "R61_SKIN_CASE mode={mode} case={} appearance={} target={} coverage={coverage} desired_diff={diff} legacy_diff={old_diff} contrast={contrast} geometry={geometry} repeat_exact=true",
                case.label(),
                appearance.label(),
                case.witness()
            );
        }
    }
    failures
}

fn evidence_root() -> Option<std::path::PathBuf> {
    std::env::var_os("TRIA_R61_SKIN_RAW").map(|path| {
        let root = std::path::PathBuf::from(path);
        fs::create_dir(&root).unwrap();
        root
    })
}

#[test]
fn cpu_reflected_nonuniform_skin_normals_match_baked_inverse_transpose() {
    let root = evidence_root();
    let red = run_cases("cpu", root.as_deref(), &mut cpu);
    println!("R61_SKIN_DONE scope=cpu rows=22 targets=6 controls=16 rgba=72 depth=72 red={red}");
    assert_eq!(red, 0, "R61 reflected nonuniform skin normal gap");
}

#[test]
#[ignore = "requires a native WebGPU adapter"]
fn gpu_reflected_nonuniform_skin_normals_match_baked_inverse_transpose() {
    let root = evidence_root();
    let mut red = 0;
    for (mode, force_tier1, samples, tier) in [
        ("full1", false, 1, RenderTier::WebGpuFull),
        ("full4", false, 4, RenderTier::WebGpuFull),
        ("downlevel1", true, 1, RenderTier::WebGl2Downlevel),
    ] {
        let mut renderer = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            shadow_size: 0,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(renderer.tier(), tier);
        assert_eq!(renderer.sample_count(), samples);
        assert_eq!(renderer.adapter_info().backend, wgpu::Backend::Vulkan);
        assert_eq!(renderer.adapter_info().device_type, wgpu::DeviceType::Cpu);
        assert_eq!(renderer.adapter_info().driver, "llvmpipe");
        assert_eq!(renderer.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        println!(
            "R61_SKIN_ADAPTER mode={mode} tier={tier:?} samples={samples} hdr={:?} {:?}",
            renderer.hdr_format(),
            renderer.adapter_info()
        );
        red += run_cases(mode, root.as_deref(), &mut |frame, _| {
            gpu(&mut renderer, frame)
        });
        renderer.check_errors().unwrap();
    }
    println!("R61_SKIN_DONE scope=gpu rows=66 targets=18 controls=48 rgba=216 depth=0 red={red}");
    assert_eq!(red, 0, "R61 reflected nonuniform skin normal gap");
}

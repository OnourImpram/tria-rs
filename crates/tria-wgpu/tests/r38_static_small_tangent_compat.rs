//! R38 compatibility controls for static low-world tangent restoration.
//! The original guarded contraction/cancellation fixture is unchanged.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;

use tria_geometry::{MeshData, MorphTarget};
use tria_math::{Mat4, Vec3};
use tria_render::{
    ColorSpace, Draw, Frame, Material, ShadingModel, SkinPalette, SoftwareFramebuffer, Texture,
    TextureFilter, ToneMapMode,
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
    LowSource,
    Parallel,
    ZeroVector,
    MorphActive,
    MorphZero,
    MorphUnbound,
    SkinBound,
    SkinZeroWeights,
    SkinUnpaired,
}

impl Case {
    fn restored(self) -> bool {
        matches!(self, Self::MorphUnbound | Self::SkinUnpaired)
    }
}

const CASES: [Case; 9] = [
    Case::LowSource,
    Case::Parallel,
    Case::ZeroVector,
    Case::MorphActive,
    Case::MorphZero,
    Case::MorphUnbound,
    Case::SkinBound,
    Case::SkinZeroWeights,
    Case::SkinUnpaired,
];

fn frame(case: Case, reference: bool, node: NodeId) -> Frame {
    let projection = Mat4::orthographic_rh_zo(-1.0, 1.0, -1.0, 1.0, 0.0, 4.0).unwrap();
    let mut frame = Frame::new_with_camera(Mat4::IDENTITY, projection, Vec3::ZERO);
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.post_process.tone_map = ToneMapMode::Linear;

    let width = if reference { 1.0 } else { 4.0 };
    let original = MeshData::plane(width, width).unwrap();
    let mut vertices = original.vertices().to_vec();
    for vertex in &mut vertices {
        vertex.uv[0] *= 0.25;
    }
    let mut mesh = MeshData::from_vertices(vertices, original.indices().to_vec()).unwrap();
    let count = mesh.vertices().len();
    if !reference || case.restored() {
        let tangent = if reference {
            [1.0, 0.0, 0.0, 1.0]
        } else {
            match case {
                Case::LowSource => [0.25, 0.0, 0.0, 1.0],
                Case::Parallel => [0.0, 0.0, 1.0, 1.0],
                Case::ZeroVector => [0.0, 0.0, 0.0, 1.0],
                _ => [1.0, 0.0, 0.0, 1.0],
            }
        };
        mesh.set_tangents(Some(vec![tangent; count])).unwrap();
    }

    let morph = !reference
        && matches!(
            case,
            Case::MorphActive | Case::MorphZero | Case::MorphUnbound
        );
    if morph {
        mesh.set_morph_targets(vec![MorphTarget {
            name: None,
            position_deltas: Vec::new(),
            normal_deltas: Vec::new(),
            tangent_deltas: vec![[0.25, 0.0, 0.0]; count],
        }])
        .unwrap();
    }

    let skin = !reference
        && matches!(
            case,
            Case::SkinBound | Case::SkinZeroWeights | Case::SkinUnpaired
        );
    if skin {
        mesh.set_joints(Some(vec![[0; 4]; count])).unwrap();
        if !matches!(case, Case::SkinUnpaired) {
            let weights = if matches!(case, Case::SkinBound) {
                [1.0, 0.0, 0.0, 0.0]
            } else {
                [0.0; 4]
            };
            mesh.set_weights(Some(vec![weights; count])).unwrap();
        }
        frame
            .skin_palettes
            .push(SkinPalette::new(vec![Mat4::IDENTITY]));
    }

    let texture = Arc::new(
        Texture::new(1, 1, vec![230, 128, 204, 255])
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    );
    let material = Arc::new(Material {
        normal_texture: Some(texture),
        normal_scale: 1.0,
        shading_model: ShadingModel::Normal,
        double_sided: true,
        ..Default::default()
    });
    let translation = Mat4::from_translation(Vec3::new(0.0, 0.0, -2.0));
    let model = if reference {
        translation
    } else {
        translation.mul_mat4(Mat4::from_scale(Vec3::new(0.25, 0.25, 0.25)))
    };
    let mut draw = Draw::new(node, Arc::new(mesh), material, model).unwrap();
    if morph && !matches!(case, Case::MorphUnbound) {
        draw = draw.with_morph_weights(vec![if matches!(case, Case::MorphActive) {
            1.0
        } else {
            0.0
        }]);
    }
    if skin {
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

fn cpu(frame: &Frame, workers: usize) -> Capture {
    let mut target = SoftwareFramebuffer::new(SIZE, SIZE).unwrap();
    target.render_with_workers(frame, workers).unwrap();
    Capture {
        rgba: target.pixels().as_flattened().to_vec(),
        depth: Some(target.depth().to_vec()),
    }
}

fn coverage(capture: &Capture) -> usize {
    assert_eq!(capture.rgba.len(), (SIZE * SIZE * 4) as usize);
    let mut count = 0;
    for y in 0..SIZE {
        for x in 0..SIZE {
            let i = (y * SIZE + x) as usize;
            let pixel: [u8; 4] = capture.rgba[i * 4..i * 4 + 4].try_into().unwrap();
            let covered = (16..48).contains(&x) && (16..48).contains(&y);
            assert_eq!(pixel[3], 255);
            assert_eq!(pixel != BLACK, covered, "independent rectangle ({x},{y})");
            if let Some(depth) = &capture.depth {
                assert_eq!(depth[i], if covered { 0.5 } else { 1.0 });
            }
            count += usize::from(covered);
        }
    }
    assert_eq!(count, 1024);
    count
}

fn run_cases(mode: &str, render: &mut impl FnMut(&Frame) -> Capture) {
    let node = Scene::new()
        .add_root(Node::new("static tangent compatibility"))
        .unwrap();
    for case in CASES {
        let actual_frame = frame(case, false, node);
        let expected_frame = frame(case, true, node);
        let actual = render(&actual_frame);
        let expected = render(&expected_frame);
        assert_eq!(coverage(&actual), coverage(&expected));
        assert_eq!(actual.rgba, expected.rgba, "whole-image {case:?}");
        assert_eq!(actual.depth, expected.depth);
        let idx = ((32 * SIZE + 32) * 4) as usize;
        let center: [u8; 4] = actual.rgba[idx..idx + 4].try_into().unwrap();
        let code = if case.restored() { 230 } else { 168 };
        assert!(center[0].abs_diff(code) <= 1, "{case:?} {center:?}");
        let geometry = if actual.depth.is_some() {
            let worker = cpu(&actual_frame, 4);
            assert_eq!(worker.rgba, actual.rgba);
            assert_eq!(worker.depth, actual.depth);
            for point in [[32, 32], [20, 24], [0, 0]] {
                assert_eq!(
                    actual_frame.pick_pixel(point, [SIZE; 2]).unwrap(),
                    expected_frame.pick_pixel(point, [SIZE; 2]).unwrap()
                );
            }
            assert!(
                actual_frame
                    .pick_pixel([32, 32], [SIZE; 2])
                    .unwrap()
                    .is_some()
            );
            assert!(
                actual_frame
                    .pick_pixel([0, 0], [SIZE; 2])
                    .unwrap()
                    .is_none()
            );
            "exact"
        } else {
            "na"
        };
        println!(
            "R38_TANGENT_COMPAT_CONTROL {mode} case={case:?} restored={} coverage=1024 reference_diff=0 depth={geometry} pick={geometry} worker={geometry} center={center:?}",
            case.restored()
        );
    }
}

#[test]
fn cpu_static_tangent_restoration_preserves_degenerate_and_bound_pose_paths() {
    run_cases("CPU", &mut |frame| cpu(frame, 1));
    println!("R38_TANGENT_COMPAT_SUMMARY CPU controls=9");
}

#[test]
#[ignore = "requires a real adapter"]
fn gpu_static_tangent_restoration_preserves_degenerate_and_bound_pose_paths() {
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
            "R38_TANGENT_COMPAT_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mode = format!("GPU {tier:?} samples={samples}");
        run_cases(&mode, &mut |frame| Capture {
            rgba: gpu.render_to_rgba(frame, SIZE, SIZE).unwrap().rgba,
            depth: None,
        });
        gpu.check_errors().unwrap();
    }
    println!("R38_TANGENT_COMPAT_SUMMARY GPU controls=27");
}

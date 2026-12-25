//! R45 test-first direct GPU MR selector compatibility. The native facade
//! fixture separately tests real glTF JSON/GLB adoption and round-trip.
//! Same-backend baked references only; no physical-device or GPU/CPU parity claim.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria_geometry::{MeshData, Topology, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{
    AddressMode, ColorSpace, Frame, Material, Stage, Texture, TextureFilter, TextureTransform,
    ToneMapMode,
};
use tria_scene::Node;
use tria_wgpu::{Options, RenderTier, Renderer, wgpu};

const SIZE: [u32; 2] = [81, 63];
const POS: [[f32; 3]; 8] = [
    [-0.875, -0.625, 0.25],
    [-0.125, -0.625, 0.25],
    [-0.125, 0.625, 0.25],
    [-0.875, 0.625, 0.25],
    [0.125, -0.625, 0.25],
    [0.875, -0.625, 0.25],
    [0.875, 0.625, 0.25],
    [0.125, 0.625, 0.25],
];
const BASE: [u8; 8] = [230, 80, 70, 255, 70, 180, 230, 255];
const ORM: [u8; 8] = [64, 64, 0, 255, 192, 204, 255, 255];
const MODES: [(bool, u32, RenderTier); 3] = [
    (false, 1, RenderTier::WebGpuFull),
    (false, 4, RenderTier::WebGpuFull),
    (true, 1, RenderTier::WebGl2Downlevel),
];

fn texture(data: &[u8], space: ColorSpace, alternate: bool) -> Arc<Texture> {
    Arc::new(
        Texture::new((data.len() / 4) as u32, 1, data.to_vec())
            .unwrap()
            .with_color_space(space)
            .with_filter(TextureFilter::Nearest)
            .with_address_modes(AddressMode::ClampToEdge, AddressMode::ClampToEdge)
            .with_secondary_uv(alternate),
    )
}
fn material(base: Arc<Texture>, mr: Arc<Texture>, transformed: bool) -> Material {
    Material {
        texture: Some(base),
        metallic_roughness_texture: Some(mr),
        base_color: [0.8, 0.9, 1., 1.],
        metallic: 0.75,
        roughness: 0.8,
        metallic_roughness_uv: if transformed {
            TextureTransform {
                offset: [1., 0.],
                scale: [0.5, 1.],
                rotation: std::f32::consts::FRAC_PI_2,
            }
        } else {
            TextureTransform::default()
        },
        ..Material::default()
    }
}
fn primary_uv() -> [[f32; 2]; 8] {
    std::array::from_fn(|i| if i < 4 { [0.25; 2] } else { [0.75; 2] })
}
fn other_uv(varying: bool) -> [[f32; 2]; 8] {
    if varying {
        [
            [0.125, 0.25],
            [0.875, 0.75],
            [0.875, 0.75],
            [0.125, 0.25],
            [0.125, 0.25],
            [0.875, 0.75],
            [0.875, 0.75],
            [0.125, 0.25],
        ]
    } else {
        std::array::from_fn(|i| if i < 4 { [0.75; 2] } else { [0.25; 2] })
    }
}
fn mesh(uv: &[[f32; 2]], start: usize, end: usize) -> MeshData {
    let vertices = (start..end)
        .map(|i| Vertex {
            position: Vec3::from_array(POS[i]),
            normal: Vec3::Z,
            uv: uv[i],
        })
        .collect();
    let mut indices = vec![0, 1, 2, 0, 2, 3];
    if end - start == 8 {
        indices.extend([4, 5, 6, 4, 6, 7]);
    }
    MeshData::from_vertices_with_topology(vertices, indices, Topology::TriangleList).unwrap()
}
fn attach(stage: &mut Stage, mesh: MeshData, material: Material) {
    let mesh = stage.meshes.insert(mesh);
    let material = stage.materials.insert(material);
    let node = stage.scene.add_root(Node::new("Quad")).unwrap();
    stage.attach(node, mesh, material).unwrap();
}
fn frame(stage: &Stage, vp: Mat4) -> Frame {
    let mut frame = stage.extract(vp, Vec3::Z * 2., false).unwrap();
    frame.clear = [0.; 4];
    frame.ambient = [0.18; 3];
    frame.sun.direction = Vec3::new(0.2, 0.15, 1.).try_normalize().unwrap();
    frame.sun.color = [0.8; 3];
    frame.lights.sun = Some(frame.sun);
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn target(primary_set: usize, alternate: bool, transformed: bool, varying: bool) -> Stage {
    let primary = primary_uv();
    let other = other_uv(varying);
    let mut geometry = mesh(&primary, 0, 8);
    if primary_set == 1 {
        geometry.set_uv1(Some(primary.to_vec())).unwrap();
        geometry.set_source_uv0(Some(other.to_vec())).unwrap();
    } else {
        geometry.set_uv1(Some(other.to_vec())).unwrap();
    }
    let mat = material(
        texture(
            if varying { &[255; 8] } else { &BASE },
            ColorSpace::Srgb,
            false,
        ),
        texture(&ORM, ColorSpace::Linear, alternate),
        transformed,
    );
    let mut stage = Stage::default();
    attach(&mut stage, geometry, mat);
    stage
}
fn selected_column(uv: [f32; 2], transformed: bool) -> usize {
    let [u, v] = uv.map(f64::from);
    let x = if transformed {
        let (s, c) = std::f64::consts::FRAC_PI_2.sin_cos();
        1. + 0.5 * u * c - v * s
    } else {
        u
    };
    assert!((x - 0.5).abs() > 0.2);
    usize::from(x > 0.5)
}
// One-pixel MR data selected analytically, preserving every authored factor and
// all geometry/base-color sample coordinates. No alternate selector in refs.
fn baked(alternate: bool, transformed: bool) -> Stage {
    let primary = primary_uv();
    let coords = if alternate { other_uv(false) } else { primary };
    let mut stage = Stage::default();
    for start in [0, 4] {
        let col = selected_column(coords[start], transformed);
        let mat = material(
            texture(&BASE, ColorSpace::Srgb, false),
            texture(&ORM[4 * col..4 * col + 4], ColorSpace::Linear, false),
            false,
        );
        attach(&mut stage, mesh(&primary, start, start + 4), mat);
    }
    stage
}
fn varying_reference() -> Stage {
    let mut stage = Stage::default();
    let mat = material(
        texture(&[255; 8], ColorSpace::Srgb, false),
        texture(&ORM, ColorSpace::Linear, false),
        false,
    );
    attach(&mut stage, mesh(&other_uv(true), 0, 8), mat);
    stage
}
fn diff(a: &[u8], b: &[u8]) -> usize {
    assert_eq!(a.len(), (SIZE[0] * SIZE[1] * 4) as usize);
    assert_eq!(a.len(), b.len());
    a.as_chunks::<4>()
        .0
        .iter()
        .zip(b.as_chunks::<4>().0)
        .filter(|(a, b)| a != b)
        .count()
}
fn coverage(a: &[u8]) -> usize {
    a.as_chunks::<4>().0.iter().filter(|p| p[3] != 0).count()
}

#[test]
#[ignore = "requires native WebGPU adapter"]
fn r45_gpu_desired_alternate_mr_exact_baked_and_clipped_reference() {
    let mut all_exact = true;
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
        if std::env::var_os("TRIA_R45_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R45_MR_GPU_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mut render = |stage: &Stage, vp| {
            gpu.render_to_rgba(&frame(stage, vp), SIZE[0], SIZE[1])
                .unwrap()
                .rgba
        };
        for transformed in [false, true] {
            let primary_reference = render(&baked(false, transformed), Mat4::IDENTITY);
            let desired_reference = render(&baked(true, transformed), Mat4::IDENTITY);
            let effect = diff(&primary_reference, &desired_reference);
            assert!(effect > 100 && coverage(&desired_reference) > 500);
            for primary in [0, 1] {
                let ordinary = render(&target(primary, false, transformed, false), Mat4::IDENTITY);
                assert_eq!(
                    diff(&ordinary, &primary_reference),
                    0,
                    "ordinary MR reference control"
                );
                let actual = render(&target(primary, true, transformed, false), Mat4::IDENTITY);
                let differing = diff(&actual, &desired_reference);
                let old_equal = diff(&actual, &primary_reference) == 0;
                println!(
                    "R45_MR_GPU/constant {tier:?} samples={samples} primary={primary} transformed={transformed} differing={differing} old_equal={old_equal} reference_effect={effect} coverage={}",
                    coverage(&actual)
                );
                all_exact &= differing == 0 && !old_equal;
            }
        }
        let vp = Mat4::from_cols([
            1., 0., 0., 0.5, 0., 1., 0., 0., 0., 0., 1., 0., 0., 0., 0., 1.,
        ]);
        let desired = render(&varying_reference(), vp);
        let legacy = render(&target(0, false, false, true), vp);
        let effect = diff(&desired, &legacy);
        assert!(effect > 100 && coverage(&desired) > 500);
        for primary in [0, 1] {
            let actual = render(&target(primary, true, false, true), vp);
            let differing = diff(&actual, &desired);
            let old_equal = diff(&actual, &legacy) == 0;
            println!(
                "R45_MR_GPU/clipped {tier:?} samples={samples} primary={primary} differing={differing} old_equal={old_equal} reference_effect={effect} coverage={}",
                coverage(&actual)
            );
            all_exact &= differing == 0 && !old_equal;
        }
    }
    assert!(all_exact, "R45 desired actual GPU complementary MR");
}

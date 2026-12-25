//! R40 actual native GPU built-in PBR sampling-view controls.
//! The facade fixture separately verifies glTF import/export with these two
//! stream conventions; this standalone geometry avoids cross-crate test paths.
//! All comparisons are same-backend, not physical-device or CPU/GPU parity.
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
const BASE: [u8; 8] = [255, 0, 0, 255, 0, 0, 255, 255];
const AO: [u8; 8] = [255, 0, 0, 255, 0, 0, 0, 255];
const EMISSION: [u8; 8] = [0, 255, 0, 255, 255, 255, 0, 255];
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

fn material(base: Arc<Texture>, ao: Arc<Texture>, emission: Arc<Texture>) -> Material {
    Material {
        texture: Some(base),
        occlusion_texture: Some(ao),
        emissive_texture: Some(emission),
        emissive: [0.25; 3],
        metallic: 0.0,
        roughness: 1.0,
        ..Material::default()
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
    let node = stage.scene.add_root(Node::new("quad")).unwrap();
    stage.attach(node, mesh, material).unwrap();
}

fn frame(stage: &Stage, vp: Mat4) -> Frame {
    let mut frame = stage.extract(vp, Vec3::Z * 2.0, false).unwrap();
    frame.clear = [0.0, 0.0, 0.0, 1.0];
    frame.ambient = [0.25; 3];
    frame.sun.direction = Vec3::Z;
    frame.sun.color = [0.0; 3];
    frame.lights.sun = None;
    frame.lights.hemisphere = None;
    frame.lights.environment = None;
    frame.post_process.tone_map = ToneMapMode::Linear;
    frame
}

fn primary_uv() -> [[f32; 2]; 8] {
    std::array::from_fn(|i| if i < 4 { [0.25, 0.5] } else { [0.75, 0.5] })
}

fn other_uv(varying: bool) -> [[f32; 2]; 8] {
    if varying {
        [
            [0.125, 0.5],
            [0.875, 0.5],
            [0.875, 0.5],
            [0.125, 0.5],
            [0.875, 0.5],
            [0.125, 0.5],
            [0.125, 0.5],
            [0.875, 0.5],
        ]
    } else {
        std::array::from_fn(|i| if i < 4 { [0.75, 0.5] } else { [0.25, 0.5] })
    }
}

fn transforms(material: &mut Material) {
    material.occlusion_uv = TextureTransform {
        offset: [1.0, 0.0],
        scale: [-1.0, 1.0],
        rotation: 0.0,
    };
    material.emissive_uv = TextureTransform {
        offset: [0.125, 0.0],
        scale: [0.75, 1.0],
        rotation: 0.0,
    };
}

// The texture flags are independent of the physical authored set numbers.
// Primary-UV1 geometry keeps a duplicate uv1 and the actual complementary UV0,
// exactly as do the core glTF and Draco importers.
fn target(primary: usize, flags: [bool; 2], varying: bool) -> Stage {
    let primary_coords = primary_uv();
    let other = other_uv(varying);
    let mut geometry = mesh(&primary_coords, 0, 8);
    if primary == 1 {
        geometry.set_uv1(Some(primary_coords.to_vec())).unwrap();
        geometry.set_source_uv0(Some(other.to_vec())).unwrap();
    } else {
        geometry.set_uv1(Some(other.to_vec())).unwrap();
    }
    let mut material = material(
        texture(
            if varying { &[255; 8] } else { &BASE },
            ColorSpace::Srgb,
            false,
        ),
        texture(&AO, ColorSpace::Linear, flags[0]),
        texture(&EMISSION, ColorSpace::Srgb, flags[1]),
    );
    transforms(&mut material);
    let mut stage = Stage::default();
    attach(&mut stage, geometry, material);
    stage
}

// Independent reference: split the quads, choose the exact sampled texel
// analytically for each slot, and use a one-pixel texture with no selector.
fn baked(flags: [bool; 2]) -> Stage {
    let primary = primary_uv();
    let other = other_uv(false);
    let mut stage = Stage::default();
    for start in [0, 4] {
        let ao_u = if flags[0] {
            other[start][0]
        } else {
            primary[start][0]
        };
        let em_u = if flags[1] {
            other[start][0]
        } else {
            primary[start][0]
        };
        let ao_start = 4 * usize::from(1.0 - ao_u > 0.5);
        let em_start = 4 * usize::from(0.125 + 0.75 * em_u > 0.5);
        let material = material(
            texture(&BASE, ColorSpace::Srgb, false),
            texture(&AO[ao_start..ao_start + 4], ColorSpace::Linear, false),
            texture(&EMISSION[em_start..em_start + 4], ColorSpace::Srgb, false),
        );
        attach(&mut stage, mesh(&primary, start, start + 4), material);
    }
    stage
}

// With a uniform white base, putting the varying alternate coordinates in
// ordinary Vertex::uv is an independent one-stream clipped/perspective oracle.
fn varying_reference() -> Stage {
    let mut stage = Stage::default();
    let mut material = material(
        texture(&[255; 8], ColorSpace::Srgb, false),
        texture(&AO, ColorSpace::Linear, false),
        texture(&EMISSION, ColorSpace::Srgb, false),
    );
    transforms(&mut material);
    attach(&mut stage, mesh(&other_uv(true), 0, 8), material);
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

#[test]
#[ignore = "requires a native WebGPU adapter"]
fn gpu_dual_uv_slot_views_match_independent_baked_and_clipped_references() {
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
        if std::env::var_os("TRIA_R40_REQUIRE_SOFTWARE_VULKAN").is_some() {
            assert_eq!(gpu.adapter_info().backend, wgpu::Backend::Vulkan);
            assert_eq!(gpu.adapter_info().device_type, wgpu::DeviceType::Cpu);
            assert_eq!(gpu.adapter_info().driver, "llvmpipe");
            assert_eq!(gpu.hdr_format(), wgpu::TextureFormat::Rgba16Float);
        }
        println!(
            "R40_DUAL_UV_GPU_ADAPTER {tier:?} samples={samples} hdr={:?} {:?}",
            gpu.hdr_format(),
            gpu.adapter_info()
        );
        let mut render = |stage: &Stage, vp| {
            gpu.render_to_rgba(&frame(stage, vp), SIZE[0], SIZE[1])
                .unwrap()
                .rgba
        };
        let legacy = render(&baked([false, false]), Mat4::IDENTITY);
        for primary in [0, 1] {
            let ordinary = render(&target(primary, [false, false], false), Mat4::IDENTITY);
            assert_eq!(diff(&legacy, &ordinary), 0);
            for flags in [[true, false], [false, true], [true, true]] {
                let expected = render(&baked(flags), Mat4::IDENTITY);
                let actual = render(&target(primary, flags, false), Mat4::IDENTITY);
                let separation = diff(&expected, &legacy);
                let differing = diff(&actual, &expected);
                println!(
                    "R40_DUAL_UV_GPU {tier:?} samples={samples} primary={primary} ao={} emissive={} differing={differing} separation={separation}",
                    flags[0], flags[1]
                );
                assert_eq!(differing, 0);
                assert!(separation > 500);
            }
            let vp = Mat4::from_cols([
                1.0, 0.0, 0.0, 0.5, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
            ]);
            let expected = render(&varying_reference(), vp);
            let actual = render(&target(primary, [true, true], true), vp);
            let old = render(&target(primary, [false, false], true), vp);
            let differing = diff(&actual, &expected);
            let separation = diff(&old, &expected);
            println!(
                "R40_DUAL_UV_GPU_CLIP {tier:?} samples={samples} primary={primary} differing={differing} separation={separation}"
            );
            assert_eq!(differing, 0);
            assert!(separation > 100);
        }
        gpu.check_errors().unwrap();
    }
    println!("R40_DUAL_UV_GPU_SUMMARY modes=3 constant=18 clipped=6");
}

//! Adapter witness for the finite effective IOR of the authored legacy
//! zero sentinel. No new optics or shader ABI is introduced.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{Draw, Frame, IblData, Material, ShadingModel};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer};

#[test]
#[ignore = "requires WebGPU adapter with full and forced downlevel tiers"]
fn zero_ior_matches_large_reference_with_direct_and_environment_lighting() {
    let mesh = Arc::new(MeshData::plane(1.5, 1.5).unwrap());
    let node = Scene::new().add_root(Node::new("legacy ior")).unwrap();
    for (force_tier1, expected) in [
        (false, RenderTier::WebGpuFull),
        (true, RenderTier::WebGl2Downlevel),
    ] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        assert_eq!(gpu.tier(), expected);
        eprintln!("GPU R26 {:?}, adapter {:?}", gpu.tier(), gpu.adapter_info());
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::new(0.5, 0.3, 2.));
        frame.clear = [0.01, 0.02, 0.05, 0.];
        frame.sun.direction = Vec3::new(0.7, 0.2, 0.7).try_normalize().unwrap();
        frame.sun.color = [4.; 3];
        frame.draws.push(
            Draw::new(
                node,
                mesh.clone(),
                Arc::new(Material::default()),
                Mat4::from_translation(Vec3::Z * 0.25),
            )
            .unwrap(),
        );
        for ibl in [false, true] {
            frame.environment = ibl.then(|| IblData::procedural_studio(1.2));
            for (specular, specular_color, transmission) in [
                (1., [1.; 3], 0.),
                (0.65, [0.4, 0.75, 0.9], 0.),
                (0.65, [0.4, 0.75, 0.9], 0.5),
            ] {
                let mut image = |ior| {
                    frame.draws[0].material = Arc::new(Material {
                        base_color: [0.8, 0.45, 0.2, 1.],
                        metallic: 0.,
                        roughness: 0.6,
                        ior,
                        specular,
                        specular_color,
                        transmission,
                        double_sided: true,
                        shading_model: ShadingModel::Physical,
                        ..Default::default()
                    });
                    gpu.render_to_rgba(&frame, 81, 63).unwrap().rgba
                };
                let reference = image(1e10);
                assert!(reference.as_chunks::<4>().0.iter().any(|p| p[3] != 0));
                let zero = image(0.);
                let different_pixels = reference
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .zip(zero.as_chunks::<4>().0)
                    .filter(|(a, b)| *a != *b)
                    .count();
                assert_eq!(
                    different_pixels, 0,
                    "{expected:?}, IBL {ibl}, transmission {transmission}"
                );
                assert!(
                    reference == image(-0.),
                    "negative zero is the same sentinel"
                );
                assert!(reference != image(1.), "IOR 1 is not legacy mode");
            }
        }
    }
}

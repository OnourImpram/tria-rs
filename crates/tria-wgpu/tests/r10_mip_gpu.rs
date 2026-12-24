//! Actual-adapter test of the automatically generated and explicit NPOT
//! mip chains. CPU Texture::sample intentionally samples level zero, so
//! compare high-footprint GPU minification to an independently derived 1x1.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::{MeshData, Vertex};
use tria_math::{Mat4, Vec3};
use tria_render::{ColorSpace, Draw, Frame, Material, Texture};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, Renderer};

#[test]
#[ignore = "requires WebGPU adapter"]
fn odd_texture_edges_contribute_to_generated_gpu_minification() {
    let plane = MeshData::plane(2., 2.).unwrap();
    let mesh = Arc::new(
        MeshData::from_vertices(
            plane
                .vertices()
                .iter()
                .map(|v| Vertex {
                    // Huge footprint in both directions, so even anisotropic sampling
                    // must use the terminal mip rather than a base-level texel.
                    uv: [v.uv[0] * 512., v.uv[1] * 512.],
                    ..*v
                })
                .collect(),
            plane.indices().to_vec(),
        )
        .unwrap(),
    );
    let node = Scene::new()
        .add_root(Node::new("NPOT minification"))
        .unwrap();
    let frame = |tex: Texture| {
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
        frame.clear = [0., 0., 0., 1.];
        frame.draws.push(
            Draw::new(
                node,
                mesh.clone(),
                Arc::new(Material {
                    unlit: true,
                    texture: Some(Arc::new(tex)),
                    ..Default::default()
                }),
                Mat4::from_translation(Vec3::Z * 0.5),
            )
            .unwrap(),
        );
        frame
    };
    for force_tier1 in [false, true] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count: 1,
            shadow_size: 0,
            force_tier1,
            ..Default::default()
        }))
        .unwrap();
        for (w, h) in [(3, 1), (1, 3), (2, 1)] {
            for color_space in [ColorSpace::Linear, ColorSpace::Srgb] {
                let expected_byte = match (w * h, color_space) {
                    (3, ColorSpace::Linear) => 85,
                    (3, ColorSpace::Srgb) => 156,
                    (2, ColorSpace::Linear) => 128,
                    (2, ColorSpace::Srgb) => 188,
                    _ => unreachable!(),
                };
                let rgba: Vec<u8> = (0..w * h)
                    .flat_map(|i| {
                        let v = if i == w * h - 1 { 255 } else { 0 };
                        [v, v, v, 255]
                    })
                    .collect();
                let source = Texture::new(w, h, rgba)
                    .unwrap()
                    .with_color_space(color_space);
                let reference =
                    Texture::new(1, 1, vec![expected_byte, expected_byte, expected_byte, 255])
                        .unwrap()
                        .with_color_space(color_space);
                let expected = gpu.render_to_rgba(&frame(reference), 64, 64).unwrap().rgba;
                let center = 4 * (32 * 64 + 32);
                assert!(
                    expected[center] > 80,
                    "reference must produce a visible image"
                );
                for explicit in [false, true] {
                    let texture = if explicit {
                        source.clone().with_mipmaps()
                    } else {
                        source.clone()
                    };
                    let actual = gpu.render_to_rgba(&frame(texture), 64, 64).unwrap().rgba;
                    let changed = actual.iter().zip(&expected).filter(|(a, b)| a != b).count();
                    assert_eq!(
                        changed,
                        0,
                        "{} {w}x{h} {color_space:?} explicit={explicit}",
                        gpu.backend_label()
                    );
                }
            }
        }
        eprintln!(
            "NPOT and even minification byte-exact on {}",
            gpu.backend_label()
        );
    }
}

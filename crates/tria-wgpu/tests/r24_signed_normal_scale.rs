//! Adapter-required signed normal scale witness. CPU fixture tests cover the
//! independent glTF/scene serialization path.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria_geometry::MeshData;
use tria_math::{Mat4, Vec3};
use tria_render::{ColorSpace, Draw, Frame, Material, Texture, TextureFilter};
use tria_scene::{Node, Scene};
use tria_wgpu::{Options, RenderTier, Renderer};

fn map(rgb: [u8; 4]) -> Arc<Texture> {
    Arc::new(
        Texture::new(1, 1, rgb.to_vec())
            .unwrap()
            .with_color_space(ColorSpace::Linear)
            .with_filter(TextureFilter::Nearest),
    )
}

fn plane(handedness: f32) -> Arc<MeshData> {
    // Make both tangent bases consistent with their UV orientation. The
    // built-in plane's V increases towards -Y, so +1 mirrors V.
    let base = MeshData::plane(1.5, 1.5).unwrap();
    let mut vertices = base.vertices().to_vec();
    if handedness > 0. {
        for vertex in &mut vertices {
            vertex.uv[1] = 1. - vertex.uv[1];
        }
    }
    let mut mesh = MeshData::from_vertices(vertices, base.indices().to_vec()).unwrap();
    mesh.set_tangents(Some(vec![[1., 0., 0., handedness]; mesh.vertices().len()]))
        .unwrap();
    Arc::new(mesh)
}

#[test]
#[ignore = "requires WebGPU adapter with full and forced downlevel tiers"]
fn signed_normal_scale_matches_complemented_texture_and_preserves_zero() {
    let original = map([218, 220, 218, 255]);
    let complement = map([37, 35, 218, 255]);
    let node = Scene::new().add_root(Node::new("normal scale")).unwrap();
    for (force_tier1, expected_tier) in [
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
        assert_eq!(gpu.tier(), expected_tier);
        eprintln!(
            "GPU signed normal scale {:?}, adapter {:?}",
            gpu.tier(),
            gpu.adapter_info()
        );
        let mut positive_maps = Vec::new();
        for handedness in [1., -1.] {
            let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 2.);
            frame.clear = [0.; 4];
            frame.sun.direction = Vec3::new(0.7, 0.2, 0.7);
            frame.sun.color = [4.; 3];
            frame.draws.push(
                Draw::new(
                    node,
                    plane(handedness),
                    Arc::new(Material::default()),
                    Mat4::from_translation(Vec3::Z * 0.25),
                )
                .unwrap(),
            );
            let mut image = |texture: Option<Arc<Texture>>, normal_scale| {
                frame.draws[0].material = Arc::new(Material {
                    base_color: [0.8, 0.8, 0.8, 1.],
                    metallic: 0.,
                    roughness: 0.8,
                    normal_texture: texture,
                    normal_scale,
                    double_sided: true,
                    ..Default::default()
                });
                gpu.render_to_rgba(&frame, 81, 63).unwrap().rgba
            };
            let none = image(None, 1.);
            assert_eq!(none, image(Some(original.clone()), 0.));
            assert_eq!(none, image(Some(original.clone()), -0.0));
            for scale in [0.5, 1., 2.] {
                let negative = image(Some(original.clone()), -scale);
                let reference = image(Some(complement.clone()), scale);
                assert_eq!(
                    negative, reference,
                    "{expected_tier:?}, handedness {handedness}, signed scale {scale}"
                );
                assert_ne!(negative, image(Some(original.clone()), scale));
            }
            positive_maps.push(image(Some(original.clone()), 1.));
        }
        // A nontrivial light and map must actually distinguish the bases.
        assert_ne!(positive_maps[0], positive_maps[1], "{expected_tier:?}");
    }
}

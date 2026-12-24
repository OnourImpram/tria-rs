//! Exact actual GPU pixel equivalence for compact and deliberately unshared material tables.
#![cfg(not(target_arch = "wasm32"))]
use std::sync::Arc;
use tria::{
    prelude::*,
    render::{Draw, NodeShadows, Texture},
};
use tria_wgpu::{Options, Renderer};

#[test]
#[ignore = "requires WebGPU adapter"]
fn shared_and_unique_texture_bindings_draw_identical_full_and_downlevel_pixels() {
    let mut scene = Scene::new();
    let mesh = Arc::new(MeshData::plane(0.6, 0.7).unwrap());
    let tex = Arc::new(Texture::new(1, 1, vec![255; 4]).unwrap());
    let shared = Arc::new(Material {
        texture: Some(tex.clone()),
        base_color: [1., 0.2, 0.1, 1.],
        unlit: true,
        ..Default::default()
    });
    let mask = Arc::new(Material {
        texture: Some(Arc::new(
            Texture::new(2, 1, vec![255, 255, 255, 255, 255, 255, 255, 0]).unwrap(),
        )),
        base_color: [0., 1., 0., 1.],
        alpha_cutoff: Some(0.5),
        unlit: true,
        ..Default::default()
    });
    let translucent = Arc::new(Material {
        texture: Some(tex),
        base_color: [0., 0., 1., 0.5],
        unlit: true,
        blend: true,
        ..Default::default()
    });
    let eye = Vec3::Z * 3.;
    let mut frame = Frame::new(Mat4::IDENTITY, eye);
    for (at, material) in [
        (Vec3::new(-0.65, 0., 0.4), shared.clone()),
        (Vec3::new(0., 0., 0.4), shared.clone()),
        (Vec3::new(0.65, 0., 0.4), mask.clone()),
        (Vec3::new(0.15, 0.12, 0.3), translucent.clone()),
        (Vec3::new(0.35, -0.12, 0.2), translucent.clone()),
        (Vec3::new(-0.65, 0.7, 0.4), shared.clone()),
    ] {
        let id = scene.add_root(Node::new("panel")).unwrap();
        let i = frame.draws.len();
        frame.draws.push(
            Draw::new(id, mesh.clone(), material, Mat4::from_translation(at))
                .unwrap()
                .with_selected(i == 2)
                .with_shadows(NodeShadows {
                    cast: true,
                    receive: i != 1,
                }),
        );
    }
    // Reference with one independent texture identity per draw, keeping every
    // sampler byte and packed material value identical to its shared counterpart.
    // Different texture keys deliberately prevent table sharing; rendered pixels
    // must not depend on material row index or the number of opaque batches.
    let reference = |source: &Frame| {
        let mut f = source.clone();
        for draw in &mut f.draws {
            let mut material = draw.material.as_ref().clone();
            material.texture = material
                .texture
                .as_ref()
                .map(|t| Arc::new(t.as_ref().clone()));
            draw.material = Arc::new(material);
        }
        f
    };
    for (sample_count, force_tier1) in [(1, false), (4, false), (1, true)] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            sample_count,
            force_tier1,
            shadow_size: 64,
            ..Default::default()
        }))
        .unwrap();
        for mutate in [false, true] {
            let mut copy = frame.clone();
            if mutate {
                let edited = Arc::new(Material {
                    base_color: [0.2, 0.7, 1., 1.],
                    ..shared.as_ref().clone()
                });
                copy.draws[0].material = edited.clone();
                copy.draws[1].material = edited;
            }
            let actual = gpu.render_to_rgba(&copy, 80, 64).unwrap();
            let other = gpu.render_to_rgba(&reference(&copy), 80, 64).unwrap();
            assert_eq!(actual.stats.instances, other.stats.instances);
            assert_eq!(actual.stats.triangles, other.stats.triangles);
            assert!(
                actual.stats.color_draws < other.stats.color_draws,
                "shared material/texture draws should batch"
            );
            assert_eq!(actual.rgba, other.rgba);
            assert!(
                actual
                    .rgba
                    .as_chunks::<4>()
                    .0
                    .iter()
                    .any(|p| p[0] > 60 && p[1] < 100)
            );
        }
        eprintln!(
            "{}: shared vs unique binding exact pixel parity",
            gpu.backend_label()
        );
    }
}

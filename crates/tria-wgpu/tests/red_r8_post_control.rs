//! GPU readback baseline for graph, size and cache lifecycle changes.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria::{
    prelude::*,
    render::{Draw, PostProcessConfig},
};
use tria_wgpu::{Options, RenderTier, Renderer};

#[test]
#[ignore = "requires WebGPU adapter"]
fn post_pixels_survive_graph_switch_resize_clear_and_temporal_invalidation() {
    let mut scene = Scene::new();
    let id = scene.add_root(Node::new("panel")).unwrap();
    let mesh = Arc::new(MeshData::plane(1.3, 1.3).unwrap());
    let material = Arc::new(Material {
        base_color: [1.0, 0.2, 0.1, 1.0],
        unlit: true,
        ..Default::default()
    });
    let eye = Vec3::Z * 3.0;
    let mut frame = Frame::new(Mat4::IDENTITY, eye);
    frame
        .draws
        .push(Draw::new(id, mesh, material, Mat4::from_translation(Vec3::Z * 0.4)).unwrap());
    for (samples, force_tier1) in [(1, false), (4, false), (1, true)] {
        let mut gpu = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            sample_count: samples,
            ..Default::default()
        }))
        .unwrap();
        frame.post_process = PostProcessConfig::cinematic();
        let first = gpu.render_to_rgba(&frame, 64, 64).unwrap();
        assert_eq!(first.stats.triangles, 2);
        let stable = gpu.render_to_rgba(&frame, 64, 64).unwrap();
        assert_eq!(first.rgba, stable.rgba);
        assert_eq!(stable.stats.mesh_uploads, 0);
        let resized = gpu.render_to_rgba(&frame, 80, 48).unwrap();
        assert_eq!(resized.rgba.len(), 80 * 48 * 4);
        assert_eq!(resized.stats.mesh_uploads, 0);
        assert_eq!(first.rgba, gpu.render_to_rgba(&frame, 64, 64).unwrap().rgba);

        gpu.clear_cache();
        let cleared = gpu.render_to_rgba(&frame, 64, 64).unwrap();
        assert_eq!(cleared.rgba, first.rgba);
        assert_eq!(cleared.stats.mesh_uploads, 1);
        frame.post_process = PostProcessConfig::default();
        let neutral = gpu.render_to_rgba(&frame, 64, 64).unwrap();
        assert_ne!(neutral.rgba, first.rgba);
        frame.post_process = PostProcessConfig::cinematic();
        assert_eq!(first.rgba, gpu.render_to_rgba(&frame, 64, 64).unwrap().rgba);

        if gpu.tier() == RenderTier::WebGpuFull {
            frame.post_process = PostProcessConfig {
                taa_enabled: true,
                ..Default::default()
            };
            let initial = gpu.render_to_rgba(&frame, 64, 64).unwrap();
            for _ in 0..4 {
                let next = gpu.render_to_rgba(&frame, 64, 64).unwrap();
                assert_eq!(next.stats.triangles, 2);
                assert_eq!(next.rgba.len(), initial.rgba.len());
            }
            gpu.invalidate_temporal_history();
            assert_eq!(
                gpu.render_to_rgba(&frame, 64, 64).unwrap().rgba,
                initial.rgba
            );
            gpu.clear_cache();
            assert_eq!(
                gpu.render_to_rgba(&frame, 64, 64).unwrap().rgba,
                initial.rgba
            );
        }
        eprintln!(
            "{}: stable graph / resize / cache clear / graph switch / eligible TAA passed",
            gpu.backend_label()
        );
    }
}

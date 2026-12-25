//! Actual GPU pixel control for dynamic draw-storage/ID upload lifetime.
#![cfg(not(target_arch = "wasm32"))]

use std::sync::Arc;
use tria::{prelude::*, render::Draw};
use tria_wgpu::{Options, Renderer};

#[test]
#[ignore = "requires WebGPU adapter"]
fn incremental_draw_uploads_match_fully_invalidated_reference() {
    let mut scene = Scene::new();
    let mesh = Arc::new(MeshData::plane(0.08, 0.17).unwrap());
    let shared = Arc::new(Material {
        base_color: [0.9, 0.1, 0.2, 1.0],
        unlit: true,
        ..Default::default()
    });
    let translucent = Arc::new(Material {
        base_color: [0.2, 0.2, 0.9, 0.5],
        unlit: true,
        blend: true,
        ..Default::default()
    });
    let edited = Arc::new(Material {
        base_color: [0.1, 1.0, 0.2, 1.0],
        unlit: true,
        ..Default::default()
    });
    let all: Vec<Draw> = (0..180)
        .map(|i| {
            let node = scene.add_root(Node::new("draw upload fixture")).unwrap();
            let at = Vec3::new(
                (i % 20) as f32 * 0.095 - 0.9,
                (i / 20) as f32 * 0.19 - 0.75,
                0.4,
            );
            Draw::new(
                node,
                mesh.clone(),
                if i % 13 == 0 {
                    translucent.clone()
                } else {
                    shared.clone()
                },
                Mat4::from_translation(at),
            )
            .unwrap()
            .with_selected(i == 16)
        })
        .collect();
    for (sample_count, force_tier1) in [(1, false), (4, false), (1, true)] {
        let options = Options {
            sample_count,
            force_tier1,
            ..Default::default()
        };
        let mut candidate = pollster::block_on(Renderer::headless(options)).unwrap();
        let mut reference = pollster::block_on(Renderer::headless(options)).unwrap();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.);
        let compare = |candidate: &mut Renderer, reference: &mut Renderer, frame: &Frame| {
            let a = candidate.render_to_rgba(frame, 80, 64).unwrap();
            reference.clear_cache(); // forces complete ID/draw-record uploads every time
            let b = reference.render_to_rgba(frame, 80, 64).unwrap();
            assert_eq!(a.stats.instances, b.stats.instances);
            assert_eq!(a.stats.triangles, b.stats.triangles);
            assert_eq!(a.stats.color_draws, b.stats.color_draws);
            assert_eq!(
                a.rgba, b.rgba,
                "incremental upload must match cleared reference"
            );
            a.rgba
        };
        frame.draws = all[..40].to_vec();
        let first = compare(&mut candidate, &mut reference, &frame);
        assert_eq!(compare(&mut candidate, &mut reference, &frame), first);
        for draw in &mut frame.draws[4..8] {
            draw.set_model(Mat4::from_translation(Vec3::new(-0.15, 0.15, 0.1)))
                .unwrap();
        }
        let moved = compare(&mut candidate, &mut reference, &frame);
        assert_ne!(moved, first);
        // New GPU allocations for both sequential IDs and draw record storage,
        // then one growing suffix within their larger retained allocation.
        frame.draws.extend_from_slice(&all[40..100]);
        compare(&mut candidate, &mut reference, &frame);
        frame.draws.extend_from_slice(&all[100..120]);
        compare(&mut candidate, &mut reference, &frame);
        frame.draws[10].material = edited.clone();
        compare(&mut candidate, &mut reference, &frame);
        frame.draws.rotate_left(16);
        compare(&mut candidate, &mut reference, &frame);
        frame.draws.truncate(20);
        compare(&mut candidate, &mut reference, &frame);
        frame.draws = all[..90].to_vec();
        compare(&mut candidate, &mut reference, &frame);
        frame.draws.clear();
        compare(&mut candidate, &mut reference, &frame);
        frame.draws = all.clone();
        let restored = compare(&mut candidate, &mut reference, &frame);
        candidate.clear_cache();
        assert_eq!(compare(&mut candidate, &mut reference, &frame), restored);
    }
}

#[cfg(all(test, not(target_arch = "wasm32")))]
mod constrained_limit_audit {
    use super::*;
    use std::cell::Cell;
    use tria_geometry::MeshData;
    use tria_math::{Mat4, Vec3};
    use tria_render::{DebugLineBatch, Draw, Material};
    use tria_scene::{Node, Scene};

    const STORAGE_LIMIT: u32 = 49_152;
    const BUFFER_LIMIT: u64 = 131_072;
    thread_local! {
        static TEST_LIMITS: Cell<Option<(u32, u64)>> = const { Cell::new(None) };
    }

    pub(super) fn constrain(mut limits: wgpu::Limits) -> wgpu::Limits {
        TEST_LIMITS.with(|test| {
            if let Some((storage, buffer)) = test.get() {
                limits.max_storage_buffer_binding_size = storage;
                limits.max_buffer_size = buffer;
            }
        });
        limits
    }

    fn renderer(force_tier1: bool) -> Renderer {
        TEST_LIMITS.with(|test| test.set(Some((STORAGE_LIMIT, BUFFER_LIMIT))));
        let result = pollster::block_on(Renderer::headless(Options {
            force_tier1,
            ..Default::default()
        }));
        TEST_LIMITS.with(|test| test.set(None));
        let gpu = result.unwrap();
        let limits = gpu.device().limits();
        assert_eq!(limits.max_storage_buffer_binding_size, STORAGE_LIMIT);
        assert_eq!(limits.max_buffer_size, BUFFER_LIMIT);
        println!(
            "actual device tier {:?}, adapter {:?}, storage_limit {}, buffer_limit {}",
            gpu.tier(),
            gpu.adapter,
            limits.max_storage_buffer_binding_size,
            limits.max_buffer_size
        );
        gpu
    }

    fn frame(count: usize) -> Frame {
        let mesh = Arc::new(MeshData::plane(0.18, 0.18).unwrap());
        let material = Arc::new(Material {
            base_color: [1.0, 0.2, 0.1, 1.0],
            unlit: true,
            ..Default::default()
        });
        let mut scene = Scene::new();
        let mut frame = Frame::new(Mat4::IDENTITY, Vec3::Z * 3.0);
        frame.clear = [0.0, 0.0, 0.0, 1.0];
        for i in 0..count {
            let node = scene.add_root(Node::new("limit fixture")).unwrap();
            frame.draws.push(
                Draw::new(
                    node,
                    mesh.clone(),
                    material.clone(),
                    Mat4::from_translation(Vec3::new(
                        (i % 5) as f32 * 0.32 - 0.64,
                        (i / 5 % 4) as f32 * 0.40 - 0.60,
                        0.4,
                    )),
                )
                .unwrap(),
            );
        }
        frame
    }

    fn draw_buffer_size(gpu: &Renderer) -> Option<u64> {
        match &gpu.cache.frame_data {
            FrameDataStore::StorageBuffers(s) => Some(s.draw_records.size()),
            FrameDataStore::DataTextures(_) => None,
        }
    }

    fn covered(image: &crate::RenderedImage) -> usize {
        image
            .rgba
            .as_chunks::<4>()
            .0
            .iter()
            .filter(|p| p[0] > 0 || p[1] > 0 || p[2] > 0)
            .count()
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn storage_binding_limit_observed() {
        for count in [250, 400] {
            let mut gpu = renderer(false);
            let requested = count * size_of::<crate::gpu_types_v5::DrawRecordV5>();
            let baseline = gpu.render_to_rgba(&frame(1), 64, 64).unwrap();
            assert!(covered(&baseline) > 0);
            println!(
                "warm draw capacity {:?}, coverage {}",
                draw_buffer_size(&gpu),
                covered(&baseline)
            );
            let result = gpu.render_to_rgba(&frame(count), 64, 64);
            println!(
                "frame count {count}, requested {requested}, allocation {:?}, error {:?}",
                draw_buffer_size(&gpu),
                result.as_ref().err()
            );
            // Both the payload that fits, but rounds beyond the binding limit,
            // and one above the binding limit must currently expose the bug.
            assert!(
                matches!(&result, Err(GpuError::Backend(message)) if message.contains("binding") || message.contains("Binding"))
            );
            assert_eq!(draw_buffer_size(&gpu), Some(65_536));
            let next = gpu.render_to_rgba(&frame(1), 64, 64);
            println!("small follow frame error {:?}", next.as_ref().err());
            assert!(
                next.is_err(),
                "invalid oversized cached bind group poisoned following valid draw"
            );
            gpu.clear_cache();
            let cleared = gpu.render_to_rgba(&frame(1), 64, 64);
            println!("small post-clear error {:?}", cleared.as_ref().err());
            assert!(
                cleared.is_err(),
                "cache clear cannot fix retained oversized storage buffer"
            );
        }
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn morph_storage_binding_limit_observed() {
        use tria_geometry::MorphTarget;
        let mut gpu = renderer(false);
        let small = frame(1);
        let mut large = small.clone();
        let mesh = MeshData::plane(0.18, 0.18).unwrap();
        let vertices = mesh.vertices().len();
        assert_eq!(vertices, 4);
        let targets = 257;
        large.draws[0].mesh = Arc::new(
            mesh.with_morph_targets(vec![
                MorphTarget {
                    position_deltas: vec![[0.0, 0.0, 0.0]; vertices],
                    ..Default::default()
                };
                targets
            ])
            .unwrap(),
        );
        large.draws[0].morph_weights = vec![0.0];
        let warm = gpu.render_to_rgba(&small, 64, 64).unwrap();
        let failed = gpu.render_to_rgba(&large, 64, 64);
        println!(
            "morph vertices {vertices} targets {targets}, requested {} bytes, error {:?}",
            vertices * targets * 48,
            failed.as_ref().err()
        );
        assert!(
            matches!(&failed, Err(GpuError::Backend(message)) if message.contains("binding") || message.contains("Binding"))
        );
        let next = gpu.render_to_rgba(&small, 64, 64).unwrap();
        assert_eq!(next.rgba, warm.rgba);
    }

    #[test]
    #[ignore = "actual constrained GPU device"]
    fn rejected_late_upload_leaves_old_binding_observed() {
        for force_tier1 in [false, true] {
            let mut gpu = renderer(force_tier1);
            let valid = frame(20);
            let mut initial = valid.clone();
            initial.draws.truncate(1);
            let first = gpu.render_to_rgba(&initial, 64, 64).unwrap();
            let old_group = gpu.pbr_draw_group.as_ref().unwrap().clone();
            let old_capacity = draw_buffer_size(&gpu);
            let mut rejected = valid.clone();
            let mut debug = DebugLineBatch::default();
            for _ in 0..2400 {
                debug.push_line(Vec3::ZERO, Vec3::X, [1.0; 4]);
            }
            rejected.debug_lines.push(debug);
            let result = gpu.render_to_rgba(&rejected, 64, 64);
            println!(
                "tier {:?}, warm capacity {:?}, new capacity {:?}, late error {:?}",
                gpu.tier(),
                old_capacity,
                draw_buffer_size(&gpu),
                result.as_ref().err()
            );
            assert!(matches!(
                &result,
                Err(GpuError::BufferTooLarge {
                    size: 134_400,
                    max: BUFFER_LIMIT
                })
            ));
            assert_eq!(gpu.pbr_draw_group.as_ref(), Some(&old_group));
            let actual = gpu.render_to_rgba(&valid, 64, 64).unwrap();
            let group_reused = gpu.pbr_draw_group.as_ref() == Some(&old_group);
            let mut reference = renderer(force_tier1);
            let expected = reference.render_to_rgba(&valid, 64, 64).unwrap();
            println!(
                "tier {:?} successful valid follow draw stats {:?}, old binding reused {group_reused}, warm coverage {}, follow coverage {}, reference coverage {}",
                gpu.tier(),
                actual.stats,
                covered(&first),
                covered(&actual),
                covered(&expected)
            );
            assert!(group_reused);
            assert_ne!(
                actual.rgba, expected.rgba,
                "actual stale binding must differ from fresh reference"
            );
            assert_eq!(actual.stats.instances, expected.stats.instances);
            gpu.clear_cache();
            let cleared = gpu.render_to_rgba(&valid, 64, 64).unwrap();
            assert_eq!(
                cleared.rgba, expected.rgba,
                "cache clear repairs stale binding"
            );
            println!(
                "tier {:?}, cache-clear coverage {} matches fresh reference",
                gpu.tier(),
                covered(&cleared)
            );
        }
    }
}

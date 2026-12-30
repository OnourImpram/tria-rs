//! Higher-level scene helpers, interactive 3D transform gizmo, authoritative Stage
//! undo/redo history, debug `LineList` wireframes, and [`tria_render::Stage`] bridge
//! adapters connecting physics, Gaussian splats, particles, LOD/octree culling, and
//! spatial 3D audio for Tria.rs.

mod adapters;
mod drag;
mod gizmo;
mod helpers;
mod history;

pub use adapters::{
    StageLodBinding, StageLodManager, particle_system_to_batch, projected_splats_to_batch,
    push_particle_system, push_splat_cloud, splat_cloud_to_raw_batch, sync_audio_to_stage,
    sync_particle_system, sync_physics_to_stage, sync_projected_splats,
};
pub use drag::{DragControls, DragPlane};
pub use gizmo::{
    GizmoAxis, GizmoBasis, GizmoMode, GizmoSpace, TransformGizmo, orthonormal_basis_from_mat4,
    sync_gizmo_to_physics,
};
pub use helpers::{
    LightGizmoDesc, aabb_helper, attach_helper, axes_helper, axes_line_mesh, bounding_box_helper,
    camera_frustum_batch, camera_frustum_helper, grid_helper, grid_line_mesh, light_gizmo,
    push_debug_batch, skeleton_batch, skeleton_helper,
};
pub use history::{
    EditCommand, EditHistory, EditHistoryError, EditHistoryKind, EditHistoryPreview, TombstoneEntry,
};

#[cfg(test)]
mod tests {
    use super::*;
    use tria_audio::{AudioClip, AudioSource, SpatialAudioEngine, SpatialSource};
    use tria_geometry::{Aabb, Frustum, Topology, icosahedron};
    use tria_lod::{LodGroup, LodLevel, simplify_mesh_qem};
    use tria_math::{Mat4, Vec3};
    use tria_particles::presets as particle_presets;
    use tria_physics::{PhysicsBridge, PhysicsWorld, RigidBody};
    use tria_render::{Material, Stage};
    use tria_scene::Node;
    use tria_splats::procedural_gallery_cloud;

    #[test]
    fn helpers_produce_even_line_segment_counts_and_line_meshes() {
        assert_eq!(grid_helper(5.0, 4, [0.5, 0.5, 0.5, 1.0]).vertices.len(), 20);
        assert_eq!(axes_helper(Vec3::ZERO, 1.0).vertices.len(), 6);
        let aabb = Aabb::new(-Vec3::ONE, Vec3::ONE).unwrap();
        assert_eq!(aabb_helper(aabb, [1.0, 1.0, 0.0, 1.0]).vertices.len(), 24);

        let grid_m = grid_line_mesh(5.0, 4).unwrap();
        assert_eq!(grid_m.topology(), Topology::LineList);
        assert_eq!(grid_m.primitive_count(), 10);

        let axes_m = axes_line_mesh(Vec3::ZERO, 2.0).unwrap();
        assert_eq!(axes_m.topology(), Topology::LineList);
        assert!(axes_m.colors().is_some());

        let bb_m = bounding_box_helper(aabb).unwrap();
        assert_eq!(bb_m.primitive_count(), 12);

        let skel_m = skeleton_helper(
            &[Vec3::ZERO, Vec3::Y, Vec3::new(0.0, 2.0, 0.0)],
            &[None, Some(0), Some(1)],
        )
        .unwrap();
        assert_eq!(skel_m.primitive_count(), 2);

        let vp = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.5, 50.0)
            .unwrap()
            .mul_mat4(Mat4::look_at_rh(Vec3::new(0.0, 2.0, 6.0), Vec3::ZERO, Vec3::Y).unwrap());
        assert_eq!(camera_frustum_helper(vp).unwrap().primitive_count(), 12);
        assert_eq!(camera_frustum_batch(vp, [1.0; 4]).vertices.len(), 24);

        let pt = light_gizmo(&LightGizmoDesc::Point {
            position: Vec3::ZERO,
            radius: 1.0,
            segments: 12,
        })
        .unwrap();
        assert_eq!(pt.primitive_count(), 36);
        let sp = light_gizmo(&LightGizmoDesc::Spot {
            position: Vec3::Y * 3.0,
            direction: -Vec3::Y,
            range: 4.0,
            outer_angle: 0.4,
            segments: 16,
        })
        .unwrap();
        assert_eq!(sp.primitive_count(), 20);
        let dir = light_gizmo(&LightGizmoDesc::Directional {
            origin: Vec3::ZERO,
            direction: -Vec3::Y,
            length: 2.0,
        })
        .unwrap();
        assert_eq!(dir.primitive_count(), 3);
    }

    #[test]
    fn stage_adapters_wire_all_subsystems_end_to_end() {
        let mut stage = Stage::default();

        // 1. Physics -> Stage
        let mut world = PhysicsWorld::default();
        world.add_body(RigidBody::static_plane(Vec3::Y, 0.0));
        let body = world.add_body(RigidBody::dynamic_sphere(
            Vec3::new(0.0, 2.0, 0.0),
            0.5,
            1.0,
        ));
        let phys_node = stage.scene.add_root(Node::new("phys_ball")).unwrap();
        let mesh_hi = icosahedron(0.5, 2).unwrap();
        let mesh_lo = simplify_mesh_qem(&mesh_hi, 32).unwrap();
        let h_hi = stage.meshes.insert(mesh_hi.clone());
        let h_lo = stage.meshes.insert(mesh_lo);
        let h_mat = stage.materials.insert(Material::default());
        stage.attach(phys_node, h_hi, h_mat).unwrap();
        let mut bridge = PhysicsBridge::new();
        bridge.bind(body, phys_node);
        for _ in 0..30 {
            world.step(1.0 / 60.0);
        }
        assert_eq!(sync_physics_to_stage(&bridge, &world, &mut stage), 1);

        // 2. Helper LineList attachment
        let _gizmo = attach_helper(
            &mut stage,
            "world_grid",
            grid_line_mesh(10.0, 10).unwrap(),
            [0.4, 0.4, 0.45, 1.0],
        )
        .unwrap();
        push_debug_batch(&mut stage, axes_helper(Vec3::ZERO, 2.0));

        // 3. Splats -> Stage (raw + projected)
        let view = Mat4::look_at_rh(Vec3::new(0.0, 2.0, 6.0), Vec3::ZERO, Vec3::Y).unwrap();
        let proj = Mat4::perspective_rh_zo(1.0, 16.0 / 9.0, 0.1, 100.0).unwrap();
        let cloud = procedural_gallery_cloud(7, 128);
        let sb_idx = push_splat_cloud(&mut stage, &cloud, Mat4::IDENTITY);
        sync_projected_splats(&mut stage, sb_idx, &cloud, view, proj, 1280, 720, 0.05);
        assert!(stage.splat_batches[sb_idx].projected);
        assert!(!stage.splat_batches[sb_idx].splats.is_empty());

        // 4. Particles -> Stage
        let mut particles = particle_presets::fountain(Vec3::ZERO, 3);
        for _ in 0..20 {
            particles.step(1.0 / 60.0);
        }
        let pb_idx = push_particle_system(&mut stage, &particles, true, None);
        particles.step(1.0 / 60.0);
        sync_particle_system(&mut stage, pb_idx, &particles);
        assert_eq!(
            stage.particle_batches[pb_idx].instances.len(),
            particles.active_count()
        );

        // 5. LOD + Octree culling -> Stage
        let mut lod_mgr = StageLodManager::new(
            Aabb::new(Vec3::new(-50.0, -50.0, -50.0), Vec3::new(50.0, 50.0, 50.0)).unwrap(),
            4,
            4,
        );
        lod_mgr.add_binding(StageLodBinding {
            node: phys_node,
            local_bounds: mesh_hi.bounds().unwrap(),
            levels: LodGroup::new(
                vec![
                    LodLevel {
                        max_distance: 3.0,
                        payload: h_hi,
                    },
                    LodLevel {
                        max_distance: 40.0,
                        payload: h_lo,
                    },
                ],
                0.5,
            ),
            material: h_mat,
            layer_mask: u32::MAX,
            active_level: None,
        });
        let frustum = Frustum::from_view_projection(proj.mul_mat4(view)).unwrap();
        let (vis, swaps) = lod_mgr.update(&mut stage, Vec3::new(0.0, 2.0, 6.0), &frustum);
        assert_eq!(vis, 1);
        assert_eq!(swaps, 1);

        // 6. Audio sync from Stage
        let mut audio = SpatialAudioEngine::default();
        audio.add_source(
            AudioSource::new(
                SpatialSource::default(),
                AudioClip::sine(440.0, 0.1, 48_000, 0.5),
            )
            .with_node(phys_node),
        );
        sync_audio_to_stage(&mut audio, &stage, None, 1.0 / 60.0);
        let mut pcm = vec![0.0_f32; 128 * 2];
        audio.mix_stereo_f32(&mut pcm, 128, 48_000);
        assert!(pcm.iter().any(|&s| s.abs() > 1e-4));

        // 7. Extract validated Frame!
        let frame = stage
            .extract_with_camera(view, proj, Vec3::new(0.0, 2.0, 6.0), true)
            .unwrap();
        assert_eq!(frame.splat_batches.len(), 1);
        assert_eq!(frame.particle_batches.len(), 1);
        assert_eq!(frame.debug_lines.len(), 1);
        assert!(frame.draws.len() >= 2);
    }
}

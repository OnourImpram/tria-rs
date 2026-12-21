//! Scene and [`Stage`] bridge adapters connecting `tria-physics`, `tria-splats`,
//! `tria-particles`, `tria-lod`, and `tria-audio` directly into `tria-render::Stage`.

use std::sync::Arc;

use tria_audio::SpatialAudioEngine;
use tria_geometry::{Aabb, Frustum, MeshData};
use tria_lod::{LodGroup, OctreeCullingIndex};
use tria_math::{Mat4, Vec3};
use tria_particles::ParticleSystem;
use tria_physics::{PhysicsBridge, PhysicsWorld};
use tria_render::{
    Handle, Material, ParticleBatch, ParticleInstance, SplatBatch, SplatRecord, Stage, Texture,
};
use tria_scene::NodeId;
use tria_splats::{ProjectedSplat2D, SplatCloud};

/// Synchronizes physics body poses into bound nodes on `stage.scene`.
pub fn sync_physics_to_stage(
    bridge: &PhysicsBridge,
    world: &PhysicsWorld,
    stage: &mut Stage,
) -> usize {
    bridge.sync_to_scene(world, &mut stage.scene)
}

/// Converts a raw [`SplatCloud`] into a GPU/CPU-ready [`SplatBatch`] (`projected = false`).
#[must_use]
pub fn splat_cloud_to_raw_batch(cloud: &SplatCloud, model: Mat4) -> SplatBatch {
    let splats = cloud
        .raw_records()
        .into_iter()
        .map(|r| SplatRecord {
            position: r.position,
            opacity: r.opacity,
            scale_or_conic: r.scale,
            radius_px: 0.0,
            rotation: r.rotation_xyzw,
            color: r.color,
        })
        .collect();
    SplatBatch {
        splats,
        projected: false,
        model,
    }
}

/// Converts pre-projected 2D EWA splats into a back-to-front sorted [`SplatBatch`] (`projected = true`).
#[must_use]
pub fn projected_splats_to_batch(projected: &[ProjectedSplat2D]) -> SplatBatch {
    let splats = projected
        .iter()
        .map(|p| SplatRecord {
            position: p.ndc_pos,
            opacity: p.rgba[3],
            scale_or_conic: p.conic,
            radius_px: p.radius_px,
            rotation: [0.0, 0.0, 0.0, 1.0],
            color: p.rgba,
        })
        .collect();
    SplatBatch {
        splats,
        projected: true,
        model: Mat4::IDENTITY,
    }
}

/// Appends a raw [`SplatCloud`] batch to `stage.splat_batches` and returns its slot index.
pub fn push_splat_cloud(stage: &mut Stage, cloud: &SplatCloud, model: Mat4) -> usize {
    let idx = stage.splat_batches.len();
    stage
        .splat_batches
        .push(splat_cloud_to_raw_batch(cloud, model));
    idx
}

/// Re-projects `cloud` with true anisotropic EWA covariance and updates `stage.splat_batches[batch_index]`.
#[allow(clippy::too_many_arguments)]
pub fn sync_projected_splats(
    stage: &mut Stage,
    batch_index: usize,
    cloud: &SplatCloud,
    view: Mat4,
    proj: Mat4,
    viewport_width: u32,
    viewport_height: u32,
    min_opacity: f32,
) {
    let projected =
        cloud.project_and_sort(view, proj, viewport_width, viewport_height, min_opacity);
    let batch = projected_splats_to_batch(&projected);
    if let Some(slot) = stage.splat_batches.get_mut(batch_index) {
        *slot = batch;
    } else if batch_index == stage.splat_batches.len() {
        stage.splat_batches.push(batch);
    }
}

/// Converts a [`ParticleSystem`] snapshot into a [`ParticleBatch`].
#[must_use]
pub fn particle_system_to_batch(
    system: &ParticleSystem,
    additive: bool,
    texture: Option<Arc<Texture>>,
) -> ParticleBatch {
    let instances = system
        .to_gpu_instances()
        .into_iter()
        .map(|p| ParticleInstance {
            position_size: p.position_size,
            color: p.color,
        })
        .collect();
    ParticleBatch {
        instances,
        additive,
        texture,
    }
}

/// Appends a [`ParticleSystem`] batch to `stage.particle_batches` and returns its slot index.
pub fn push_particle_system(
    stage: &mut Stage,
    system: &ParticleSystem,
    additive: bool,
    texture: Option<Arc<Texture>>,
) -> usize {
    let idx = stage.particle_batches.len();
    stage
        .particle_batches
        .push(particle_system_to_batch(system, additive, texture));
    idx
}

/// Refreshes particle instances in `stage.particle_batches[batch_index]` in place.
pub fn sync_particle_system(stage: &mut Stage, batch_index: usize, system: &ParticleSystem) {
    if let Some(slot) = stage.particle_batches.get_mut(batch_index) {
        slot.instances.clear();
        slot.instances.reserve(system.active_count());
        for p in system.to_gpu_instances() {
            slot.instances.push(ParticleInstance {
                position_size: p.position_size,
                color: p.color,
            });
        }
    }
}

/// Synchronizes listener and source poses of a [`SpatialAudioEngine`] from `stage.scene`.
pub fn sync_audio_to_stage(
    audio: &mut SpatialAudioEngine,
    stage: &Stage,
    listener_node: Option<NodeId>,
    dt: f32,
) {
    audio.sync_from_scene(&stage.scene, listener_node, dt);
}

/// One LOD-managed scene node binding stored inside [`StageLodManager`].
#[derive(Clone, Debug)]
pub struct StageLodBinding {
    /// Bound scene node.
    pub node: NodeId,
    /// Local-space bounding box used to compute world bounds for octree culling.
    pub local_bounds: Aabb,
    /// Distance-based LOD group yielding mesh handles.
    pub levels: LodGroup<Handle<MeshData>>,
    /// Material handle re-attached when swapping LOD meshes.
    pub material: Handle<Material>,
    /// Layer mask preserved across LOD mesh swaps.
    pub layer_mask: u32,
    /// Currently attached LOD index (`None` before first update).
    pub active_level: Option<usize>,
}

/// Integrates [`OctreeCullingIndex`] frustum culling and [`LodGroup`] mesh swapping on a [`Stage`].
#[derive(Clone, Debug)]
pub struct StageLodManager {
    bindings: Vec<StageLodBinding>,
    index: OctreeCullingIndex,
}

impl StageLodManager {
    /// Creates an empty manager covering `world_bounds`.
    #[must_use]
    pub fn new(world_bounds: Aabb, capacity: usize, max_depth: usize) -> Self {
        Self {
            bindings: Vec::new(),
            index: OctreeCullingIndex::new(world_bounds, capacity, max_depth),
        }
    }

    /// Registers a node and its LOD mesh levels.
    pub fn add_binding(&mut self, binding: StageLodBinding) {
        self.bindings.push(binding);
    }

    /// Updates octree visibility and swaps LOD meshes on `stage` for `camera_pos` and `frustum`.
    ///
    /// Returns `(visible_count, lod_swaps)`.
    pub fn update(
        &mut self,
        stage: &mut Stage,
        camera_pos: Vec3,
        frustum: &Frustum,
    ) -> (usize, usize) {
        let mut world_entries = Vec::with_capacity(self.bindings.len());
        let mut centers = Vec::with_capacity(self.bindings.len());
        for (i, b) in self.bindings.iter().enumerate() {
            let world_m = stage.scene.world_matrix(b.node).unwrap_or(Mat4::IDENTITY);
            let wb = b
                .local_bounds
                .transformed(world_m)
                .unwrap_or(b.local_bounds);
            centers.push(wb.center());
            world_entries.push((i as u64, wb));
        }
        self.index.rebuild(world_entries);
        let visible_ids = self.index.query_frustum(frustum);
        let mut visible_flags = vec![false; self.bindings.len()];
        for id in visible_ids {
            if let Some(flag) = visible_flags.get_mut(id as usize) {
                *flag = true;
            }
        }

        let mut visible_count = 0usize;
        let mut swaps = 0usize;
        for (i, b) in self.bindings.iter_mut().enumerate() {
            let vis = visible_flags[i];
            if let Some(mut node) = stage.scene.node_mut(b.node) {
                node.set_visible(vis);
            }
            if !vis {
                continue;
            }
            visible_count += 1;
            let dist = (centers[i] - camera_pos).length();
            if let Some((lvl_idx, &mesh_handle)) = b.levels.select(dist)
                && b.active_level != Some(lvl_idx)
            {
                stage.detach(b.node);
                if stage.attach(b.node, mesh_handle, b.material).is_ok() {
                    stage.set_node_layer_mask(b.node, b.layer_mask);
                    b.active_level = Some(lvl_idx);
                    swaps += 1;
                }
            }
        }
        (visible_count, swaps)
    }
}

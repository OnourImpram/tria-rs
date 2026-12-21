//! Scene-local deformation bindings. A sample never feeds a previous sample into the skin.
//!
//! Supports both CPU vertex deformation (`sample`) for `SoftwareFramebuffer` parity and
//! GPU skinning palette + morph-weight emission (`sample_gpu`) preserving rest mesh buffers.
use crate::{
    ImportError,
    animation::{AnimationError, Clip, Playback, Skin},
    assets::{Animation, AssetError, Primitive},
    prelude::*,
    render::Handle,
};
use std::{
    collections::HashMap,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
};

type SkinBinding = (Handle<MeshData>, Handle<Material>, Option<u32>);
type CpuBinding = (Handle<MeshData>, Handle<Material>);

pub(crate) struct Deform {
    pub source: usize,
    pub node: NodeId,
    pub primitive: Arc<Primitive>,
    pub weights: Arc<[f32]>,
    pub skin: Option<Arc<Skin>>,
    pub handle: Handle<MeshData>,
    pub material: Handle<Material>,
}

/// Animation channels bound to a particular stage and its typed mesh handles.
/// Evaluate morph targets before skinning. Updates preserve previously extracted frames.
#[derive(Default)]
pub struct Motion {
    pub(crate) animations: Vec<(Animation, Option<Clip>)>,
    pub(crate) shapes: Vec<Deform>,
    pub(crate) rest: Vec<(NodeId, Transform)>,
    gpu_mode: AtomicBool,
}

impl Motion {
    /// Animation names and durations in original file order.
    pub fn clips(&self) -> impl ExactSizeIterator<Item = (&str, f32)> {
        self.animations
            .iter()
            .map(|(a, _)| (a.name.as_str(), a.duration))
    }

    fn resolve_tick(
        &self,
        index: usize,
        time: f32,
        playback: Playback,
    ) -> Result<(&Animation, Option<&Clip>, f32), ImportError> {
        let (a, clip) = self
            .animations
            .get(index)
            .ok_or(AssetError::Invalid("animation index"))?;
        if !time.is_finite() || !a.duration.is_finite() || a.duration < 0. {
            return Err(AnimationError::InvalidTime.into());
        }
        let d = f64::from(a.duration);
        let t = f64::from(time);
        let tick = if d == 0. {
            0.
        } else {
            match playback {
                Playback::Repeat => t.rem_euclid(d),
                Playback::Once => t.clamp(0., d),
                Playback::PingPong => d - (t.rem_euclid(2. * d) - d).abs(),
            }
        } as f32;
        Ok((a, clip.as_ref(), tick))
    }

    fn with_trs_rollback(
        &self,
        stage: &mut Stage,
        clip: Option<&Clip>,
        tick: f32,
        f: impl FnOnce(&mut Stage) -> Result<(), ImportError>,
    ) -> Result<(), ImportError> {
        let mut backup = Vec::with_capacity(self.rest.len());
        for &(id, _) in &self.rest {
            let n = stage
                .scene
                .node(id)
                .ok_or(AnimationError::MissingTarget(id))?;
            backup.push((id, *n.transform()));
        }
        for &(id, base) in &self.rest {
            *stage.scene.node_mut(id).unwrap().transform_mut() = base;
        }
        let result = (|| {
            if let Some(clip) = clip {
                clip.apply(&mut stage.scene, tick, Playback::Once)?;
            }
            f(stage)
        })();
        if result.is_err() {
            for (id, base) in backup {
                *stage.scene.node_mut(id).unwrap().transform_mut() = base;
            }
        }
        result
    }

    /// Sample a source animation including TRS, weights and joints on the CPU.
    /// Untracked channels animated by other clips return to their imported transforms
    /// on clip switches. Errors roll back transforms and leave mesh contents untouched.
    pub fn sample(
        &self,
        stage: &mut Stage,
        index: usize,
        time: f32,
        playback: Playback,
    ) -> Result<(), ImportError> {
        let (a, clip, tick) = self.resolve_tick(index, time, playback)?;
        self.with_trs_rollback(stage, clip, tick, |stage| {
            if self.gpu_mode.load(Ordering::Relaxed) {
                self.rebind_nodes_cpu(stage)?;
                stage.skin_palettes.clear();
                self.gpu_mode.store(false, Ordering::Relaxed);
            }
            self.deform(stage, Some((a, tick)))
        })
    }

    /// Sample a source animation for GPU skinning and morphing without mutating CPU
    /// rest vertex buffers.
    ///
    /// Updates node TRS transforms, writes joint matrix palettes into
    /// `stage.skin_palettes`, attaches `draw.skin_index` on skinned primitives,
    /// and writes active morph target weights via `stage.set_node_morph_weights`.
    pub fn sample_gpu(
        &self,
        stage: &mut Stage,
        index: usize,
        time: f32,
        playback: Playback,
    ) -> Result<(), ImportError> {
        let (a, clip, tick) = self.resolve_tick(index, time, playback)?;
        self.with_trs_rollback(stage, clip, tick, |stage| {
            if self.shapes.is_empty() {
                return Ok(());
            }
            let world = stage.scene.world_nodes().map_err(AnimationError::Scene)?;
            let mut palette_by_node: HashMap<NodeId, u32> = HashMap::new();
            let mut palettes: Vec<SkinPalette> = Vec::new();
            let mut weights_by_source: HashMap<usize, Option<Vec<f32>>> = HashMap::new();
            let mut morph_updates: HashMap<NodeId, Vec<f32>> = HashMap::new();
            let mut node_bindings: HashMap<NodeId, Vec<SkinBinding>> = HashMap::new();

            for item in &self.shapes {
                if stage.meshes.get(item.handle).is_none() || stage.scene.node(item.node).is_none()
                {
                    return Err(FrameError::StaleResource(item.node).into());
                }
                let skin_idx = if let Some(skin) = &item.skin {
                    match palette_by_node.get(&item.node) {
                        Some(&existing) => Some(existing),
                        None => {
                            let computed = skin.palette_from_world(&world, item.node)?;
                            let id = u32::try_from(palettes.len())
                                .map_err(|_| AssetError::Limit("GPU skin palette count"))?;
                            palettes.push(SkinPalette::new(computed.matrices().to_vec()));
                            palette_by_node.insert(item.node, id);
                            Some(id)
                        }
                    }
                } else {
                    None
                };

                if !item.primitive.morph_targets.is_empty() {
                    let weights = weights_by_source
                        .entry(item.source)
                        .or_insert(a.weights(item.source, tick)?);
                    let active = weights.as_deref().unwrap_or(&item.weights);
                    morph_updates
                        .entry(item.node)
                        .or_insert_with(|| active.to_vec());
                }

                node_bindings.entry(item.node).or_default().push((
                    item.handle,
                    item.material,
                    skin_idx,
                ));
            }

            let switched_to_gpu = !self.gpu_mode.load(Ordering::Relaxed);
            if switched_to_gpu {
                for item in &self.shapes {
                    stage
                        .meshes
                        .replace(item.handle, item.primitive.mesh.clone())
                        .expect("prevalidated destination");
                }
                for (node, list) in node_bindings {
                    stage.detach(node);
                    for (mesh, mat, skin_idx) in list {
                        stage.attach_skinned(node, mesh, mat, skin_idx)?;
                    }
                }
                self.gpu_mode.store(true, Ordering::Relaxed);
            }

            stage.skin_palettes = palettes;
            for (node, weights) in morph_updates {
                stage.set_node_morph_weights(node, weights);
            }
            Ok(())
        })
    }

    /// Rebuild local geometry from base weights and current joint transforms.
    /// Useful for poses constructed in the mixer or edited interactively.
    pub fn refresh(&self, stage: &mut Stage) -> Result<(), ImportError> {
        if self.gpu_mode.load(Ordering::Relaxed) {
            self.rebind_nodes_cpu(stage)?;
            stage.skin_palettes.clear();
            self.gpu_mode.store(false, Ordering::Relaxed);
        }
        self.deform(stage, None)
    }

    fn rebind_nodes_cpu(&self, stage: &mut Stage) -> Result<(), ImportError> {
        let mut by_node: HashMap<NodeId, Vec<CpuBinding>> = HashMap::new();
        for item in &self.shapes {
            if stage.meshes.get(item.handle).is_none() || stage.scene.node(item.node).is_none() {
                return Err(FrameError::StaleResource(item.node).into());
            }
            by_node
                .entry(item.node)
                .or_default()
                .push((item.handle, item.material));
        }
        for (node, list) in by_node {
            stage.detach(node);
            for (mesh, mat) in list {
                stage.attach_skinned(node, mesh, mat, None)?;
            }
        }
        Ok(())
    }

    fn deform(
        &self,
        stage: &mut Stage,
        sample: Option<(&Animation, f32)>,
    ) -> Result<(), ImportError> {
        if self.shapes.is_empty() {
            return Ok(());
        }
        let world = stage.scene.world_nodes().map_err(AnimationError::Scene)?;
        let mut palettes = HashMap::new();
        let mut values = HashMap::new();
        let mut pending = Vec::with_capacity(self.shapes.len());
        for item in &self.shapes {
            if stage.meshes.get(item.handle).is_none() || stage.scene.node(item.node).is_none() {
                return Err(FrameError::StaleResource(item.node).into());
            }
            let p = &item.primitive;
            let shaped;
            let rest = if p.morph_targets.is_empty() {
                &p.mesh
            } else {
                let weights = if let Some((anim, t)) = sample {
                    if let std::collections::hash_map::Entry::Vacant(e) = values.entry(item.source)
                    {
                        e.insert(anim.weights(item.source, t)?);
                    }
                    values[&item.source].as_deref().unwrap_or(&item.weights)
                } else {
                    &item.weights
                };
                shaped = p.morphed(weights)?;
                &shaped
            };
            let next = if let Some(skin) = &item.skin {
                if let std::collections::hash_map::Entry::Vacant(e) = palettes.entry(item.node) {
                    e.insert(skin.palette_from_world(&world, item.node)?);
                }
                palettes[&item.node].deform(
                    rest,
                    p.influences
                        .as_deref()
                        .ok_or(AssetError::Invalid("skin weights missing"))?,
                )?
            } else {
                rest.clone()
            };
            pending.push((item.handle, next))
        }
        for (key, mesh) in pending {
            stage
                .meshes
                .replace(key, mesh)
                .expect("prevalidated destination");
        }
        Ok(())
    }
}

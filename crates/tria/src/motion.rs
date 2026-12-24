//! Scene-local deformation bindings. A sample never feeds a previous sample into the skin.
//!
//! Supports both CPU vertex deformation (`sample`) for `SoftwareFramebuffer` parity and
//! GPU skinning palette + morph-weight emission (`sample_gpu`) preserving rest mesh buffers.
use crate::{
    ImportError,
    animation::{AnimationError, Clip, Playback, Skin},
    assets::{Animation, AssetError, Primitive},
    prelude::*,
    render::{Handle, NodeBinding},
};
use std::{
    collections::{HashMap, HashSet},
    sync::{Arc, Mutex},
};

type MeshUpdates = Vec<(Handle<MeshData>, MeshData)>;
type SkinBindings = HashMap<NodeId, HashMap<Handle<MeshData>, Option<u32>>>;
type BindingUpdates = HashMap<NodeId, Vec<NodeBinding>>;

/// Palette slots belonging to this motion, not to the rest of the stage.
#[derive(Default)]
struct GpuMode {
    active: bool,
    slots: HashMap<NodeId, u32>,
}

pub(crate) struct Deform {
    pub source: usize,
    pub node: NodeId,
    pub primitive: Arc<Primitive>,
    pub weights: Arc<[f32]>,
    pub skin: Option<Arc<Skin>>,
    pub handle: Handle<MeshData>,
}

/// Animation channels bound to a particular stage and its typed mesh handles.
/// Evaluate morph targets before skinning. Updates preserve previously extracted frames.
#[derive(Default)]
pub struct Motion {
    pub(crate) animations: Vec<(Animation, Option<Clip>)>,
    pub(crate) shapes: Vec<Deform>,
    pub(crate) rest: Vec<(NodeId, Transform)>,
    gpu_mode: Mutex<GpuMode>,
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
            self.deform_cpu(stage, Some((a, tick)))
        })
    }

    /// Sample a source animation for GPU skinning and morphing without mutating CPU
    /// rest vertex buffers. Instances of the same source primitive share the
    /// immutable rest allocation; their mesh handles, palettes and weights remain
    /// independent.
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
            let mut mode = self
                .gpu_mode
                .lock()
                .map_err(|_| AnimationError::InvalidPose)?;
            let world = stage.scene.world_nodes().map_err(AnimationError::Scene)?;
            let mut slots = HashMap::new();
            let mut palettes = Vec::new();
            let mut next_slot = stage.skin_palettes.len();
            let mut weights_by_source = HashMap::new();
            let mut morph_updates = HashMap::new();
            let mut bindings = SkinBindings::new();
            let mut meshes = Vec::new();
            let mut rest_by_primitive = HashMap::new();

            // Prepare all changes before modifying the stage. In particular, a missing
            // material or bad pose cannot leave a mixture of CPU and GPU bindings.
            for item in &self.shapes {
                if stage.meshes.get(item.handle).is_none() || stage.scene.node(item.node).is_none()
                {
                    return Err(FrameError::StaleResource(item.node).into());
                }
                let skin_idx = if let Some(skin) = &item.skin {
                    let slot = match slots.entry(item.node) {
                        std::collections::hash_map::Entry::Occupied(e) => *e.get(),
                        std::collections::hash_map::Entry::Vacant(e) => {
                            let computed = skin.palette_from_world(&world, item.node)?;
                            let slot = if let Some(&id) = mode.slots.get(&item.node) {
                                if id as usize >= stage.skin_palettes.len() {
                                    return Err(FrameError::StaleResource(item.node).into());
                                }
                                id
                            } else {
                                let id = u32::try_from(next_slot)
                                    .map_err(|_| AssetError::Limit("GPU skin palette count"))?;
                                next_slot += 1;
                                id
                            };
                            palettes.push((slot, SkinPalette::new(computed.matrices().to_vec())));
                            *e.insert(slot)
                        }
                    };
                    Some(slot)
                } else {
                    None
                };

                if !item.primitive.morph_targets.is_empty() {
                    if let std::collections::hash_map::Entry::Vacant(e) =
                        weights_by_source.entry(item.source)
                    {
                        e.insert(a.weights(item.source, tick)?);
                    }
                    let active = weights_by_source[&item.source]
                        .as_deref()
                        .unwrap_or(&item.weights);
                    morph_updates
                        .entry(item.node)
                        .or_insert_with(|| active.to_vec());
                }
                bindings
                    .entry(item.node)
                    .or_default()
                    .insert(item.handle, skin_idx);
                if !mode.active {
                    // The importer retains one immutable Primitive allocation per
                    // source mesh/primitive. Clone its rest data at most once for
                    // this transition, not once per live instance. Separate
                    // destination handles still carry each node's own weights and
                    // palette, and CPU sampling will replace each independently.
                    let rest = rest_by_primitive
                        .entry(Arc::as_ptr(&item.primitive))
                        .or_insert_with(|| Arc::new(item.primitive.mesh.clone()));
                    meshes.push((item.handle, rest.clone()));
                }
            }

            let bindings = Self::prepare_bindings(stage, &bindings)?;
            // All destinations, palettes and morph values are now validated.
            for (key, mesh) in meshes {
                stage
                    .meshes
                    .replace_shared(key, mesh)
                    .expect("prevalidated destination");
            }
            Self::commit_bindings(stage, bindings);
            for (slot, palette) in palettes {
                if slot as usize == stage.skin_palettes.len() {
                    stage.skin_palettes.push(palette);
                } else {
                    stage.skin_palettes[slot as usize] = palette;
                }
            }
            for (node, weights) in morph_updates {
                stage.set_node_morph_weights(node, weights);
            }
            mode.active = true;
            mode.slots = slots;
            Ok(())
        })
    }

    /// Rebuild local geometry from base weights and current joint transforms.
    /// Useful for poses constructed in the mixer or edited interactively.
    pub fn refresh(&self, stage: &mut Stage) -> Result<(), ImportError> {
        self.deform_cpu(stage, None)
    }

    /// Change skin indices on the existing imported mesh handles, not all draws at a node.
    /// Material replacements, duplicate instances of the same handle, layer masks and
    /// application-added draw bindings otherwise stay as they were.
    fn prepare_bindings(
        stage: &Stage,
        plans: &SkinBindings,
    ) -> Result<BindingUpdates, ImportError> {
        let mut updates = HashMap::new();
        for (&node, imports) in plans {
            let mut found = HashSet::new();
            let mut list = stage.node_bindings(node).to_vec();
            for binding in &mut list {
                if stage.materials.get(binding.material).is_none()
                    || stage.meshes.get(binding.mesh).is_none()
                {
                    return Err(FrameError::StaleResource(node).into());
                }
                if let Some(&index) = imports.get(&binding.mesh) {
                    binding.skin_index = index;
                    found.insert(binding.mesh);
                }
            }
            if found.len() != imports.len() {
                return Err(FrameError::StaleResource(node).into());
            }
            updates.insert(node, list);
        }
        Ok(updates)
    }

    fn commit_bindings(stage: &mut Stage, bindings: BindingUpdates) {
        for (node, list) in bindings {
            stage
                .restore_node_bindings(node, list)
                .expect("prevalidated bindings");
        }
    }

    fn commit_meshes(stage: &mut Stage, meshes: MeshUpdates) {
        for (key, mesh) in meshes {
            stage
                .meshes
                .replace(key, mesh)
                .expect("prevalidated destination");
        }
    }

    fn deform_cpu(
        &self,
        stage: &mut Stage,
        sample: Option<(&Animation, f32)>,
    ) -> Result<(), ImportError> {
        let mut mode = self
            .gpu_mode
            .lock()
            .map_err(|_| AnimationError::InvalidPose)?;
        let pending = self.prepare_deform(stage, sample)?;
        if mode.active {
            let mut plans = SkinBindings::new();
            let mut morph_nodes = HashSet::new();
            for item in &self.shapes {
                plans
                    .entry(item.node)
                    .or_default()
                    .insert(item.handle, None);
                if !item.primitive.morph_targets.is_empty() {
                    morph_nodes.insert(item.node);
                }
            }
            let bindings = Self::prepare_bindings(stage, &plans)?;
            // Retire only our own palette slots, keeping indices of application-owned
            // palettes stable. A slot still referenced by a different draw is kept.
            let world = stage.scene.world_nodes().map_err(AnimationError::Scene)?;
            let referenced: HashSet<_> = world
                .iter()
                .flat_map(|node| {
                    let list = bindings
                        .get(&node.id)
                        .map_or_else(|| stage.node_bindings(node.id), Vec::as_slice);
                    list.iter().filter_map(|binding| binding.skin_index)
                })
                .collect();
            let retired: HashSet<_> = mode
                .slots
                .values()
                .copied()
                .filter(|i| !referenced.contains(i) && (*i as usize) < stage.skin_palettes.len())
                .collect();
            // Commit only once deformation and every binding update can succeed.
            Self::commit_meshes(stage, pending);
            Self::commit_bindings(stage, bindings);
            for node in morph_nodes {
                stage.set_node_morph_weights(node, Vec::new());
            }
            for &slot in &retired {
                stage.skin_palettes[slot as usize] = SkinPalette::default();
            }
            while stage
                .skin_palettes
                .len()
                .checked_sub(1)
                .and_then(|i| u32::try_from(i).ok())
                .is_some_and(|i| retired.contains(&i))
            {
                stage.skin_palettes.pop();
            }
            *mode = GpuMode::default();
        } else {
            Self::commit_meshes(stage, pending);
        }
        Ok(())
    }

    fn prepare_deform(
        &self,
        stage: &Stage,
        sample: Option<(&Animation, f32)>,
    ) -> Result<MeshUpdates, ImportError> {
        if self.shapes.is_empty() {
            return Ok(Vec::new());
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
        Ok(pending)
    }
}

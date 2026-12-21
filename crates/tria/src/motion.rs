//! Scene-local deformation bindings. A sample never feeds a previous sample into the skin.
use crate::{
    ImportError,
    animation::{AnimationError, Clip, Playback, Skin},
    assets::{Animation, AssetError, Primitive},
    prelude::*,
    render::Handle,
};
use std::{collections::HashMap, sync::Arc};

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
}

impl Motion {
    /// Animation names and durations in original file order.
    pub fn clips(&self) -> impl ExactSizeIterator<Item = (&str, f32)> {
        self.animations
            .iter()
            .map(|(a, _)| (a.name.as_str(), a.duration))
    }

    /// Sample a source animation including TRS, weights and joints. Untracked channels
    /// animated by other clips return to their imported transforms on clip switches.
    /// Errors roll back transforms and leave mesh contents untouched.
    pub fn sample(
        &self,
        stage: &mut Stage,
        index: usize,
        time: f32,
        playback: Playback,
    ) -> Result<(), ImportError> {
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
                clip.apply(&mut stage.scene, tick, Playback::Once)?
            }
            self.deform(stage, Some((a, tick)))
        })();
        if result.is_err() {
            for (id, base) in backup {
                *stage.scene.node_mut(id).unwrap().transform_mut() = base;
            }
        }
        result
    }

    /// Rebuild local geometry from base weights and current joint transforms.
    /// Useful for poses constructed in the mixer or edited interactively.
    pub fn refresh(&self, stage: &mut Stage) -> Result<(), ImportError> {
        self.deform(stage, None)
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

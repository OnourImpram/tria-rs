//! Retain source indices until an instance has allocated its scene-local IDs.

use super::{Reader, access::Usage, raw, vec3};
use crate::{Asset, AssetError, Instance, Limits, Result, charge};
use std::{collections::HashSet, ops::Range, sync::Arc};
use tria_animation::{Clip, Interpolation, Skin, Track};
use tria_math::{Mat4, Quat, Vec3};
use tria_scene::NodeId;

/// A joint list indexed by source node, reusable across scene instances.
#[derive(Clone, Debug)]
pub struct AssetSkin {
    /// Source joint indices, in the order referenced by vertex influences.
    pub joints: Vec<usize>,
    /// One inverse bind per joint. Extra accessor elements are not retained;
    /// identity matrices are used when the accessor is absent.
    pub inverse_bind_matrices: Vec<Mat4>,
}

impl AssetSkin {
    /// Resolve joint IDs for one scene. All joints must be present.
    pub fn bind(&self, instance: &Instance) -> Result<Skin> {
        self.bind_nodes(&instance.nodes)
    }

    /// Bind when the scene has already moved into a renderer or application.
    pub fn bind_nodes(&self, nodes: &[Option<NodeId>]) -> Result<Skin> {
        let joints = self
            .joints
            .iter()
            .map(|&i| {
                nodes
                    .get(i)
                    .copied()
                    .flatten()
                    .ok_or(AssetError::Invalid("joint missing from scene"))
            })
            .collect::<Result<Vec<_>>>()?;
        Skin::new(joints, self.inverse_bind_matrices.clone())
            .map_err(|_| AssetError::Invalid("skin binding"))
    }
}

/// Imported animation with transform and morph-weight channels.
#[derive(Clone, Debug)]
pub struct Animation {
    /// Source name.
    pub name: String,
    /// Last key time across all channels, in seconds.
    pub duration: f32,
    channels: Vec<Channel>,
    // Shared by every clip in the imported asset; one range per morph-bearing
    // EXT group, not one channel or key allocation per generated child.
    instance_morph_aliases: Option<Arc<[InstanceMorphAlias]>>,
}

/// Generated mesh-bearing children resolve morph weights from their authored
/// instancing parent. Ranges are disjoint and ordered by append position.
#[derive(Clone, Debug)]
pub(super) struct InstanceMorphAlias {
    pub(super) source_node: usize,
    pub(super) children: Range<usize>,
}

#[derive(Clone, Debug)]
struct Channel {
    node: usize,
    times: Vec<f32>,
    mode: Interpolation,
    values: Values,
}

#[derive(Clone, Debug)]
enum Values {
    Translation(Vec<Vec3>),
    Scale(Vec<Vec3>),
    Rotation(Vec<Quat>),
    Morph { count: usize, weights: Vec<f32> },
}

/// Borrowed source morph-weight channel, retaining exactly the key layout used
/// by glTF. Targets are source node indices, not live scene node IDs.
#[derive(Clone, Copy, Debug)]
pub struct MorphWeightChannel<'a> {
    /// Source index of the node whose weights are animated.
    pub node: usize,
    /// Increasing key times in seconds.
    pub times: &'a [f32],
    /// Number of morph targets (weights per key value).
    pub target_count: usize,
    /// Interpolation between keys.
    pub interpolation: Interpolation,
    /// Flattened key values. Cubic keys contain incoming tangent, value and
    /// outgoing tangent blocks, each of length `target_count`.
    pub values: &'a [f32],
}

impl Animation {
    /// Source morph channels without sampling or baking their key values.
    /// Generated EXT instance children do not duplicate the authored channels.
    pub fn morph_channels(&self) -> impl Iterator<Item = MorphWeightChannel<'_>> {
        self.channels.iter().filter_map(|channel| {
            let Values::Morph { count, weights } = &channel.values else {
                return None;
            };
            Some(MorphWeightChannel {
                node: channel.node,
                times: &channel.times,
                target_count: *count,
                interpolation: channel.mode,
                values: weights,
            })
        })
    }

    /// Bind translation, scale and rotation tracks to one scene. Returns
    /// `None` when no transform tracks target that scene. Morph weights are
    /// evaluated separately by [`Self::weights`].
    pub fn clip(&self, instance: &Instance) -> Result<Option<Clip>> {
        self.clip_for_nodes(&instance.nodes)
    }

    /// Resolve targets after transferring the instance's scene into a stage.
    pub fn clip_for_nodes(&self, nodes: &[Option<NodeId>]) -> Result<Option<Clip>> {
        let mut tracks = Vec::new();
        for channel in &self.channels {
            let Some(id) = nodes.get(channel.node).copied().flatten() else {
                continue;
            };
            let track = match &channel.values {
                Values::Translation(data) => {
                    Track::translation(id, channel.times.clone(), data.clone(), channel.mode)
                }
                Values::Scale(data) => {
                    Track::scale(id, channel.times.clone(), data.clone(), channel.mode)
                }
                Values::Rotation(data) => {
                    Track::rotation(id, channel.times.clone(), data.clone(), channel.mode)
                }
                Values::Morph { .. } => continue,
            }
            .map_err(|_| AssetError::Invalid("animation keys"))?;
            tracks.push(track);
        }
        if tracks.is_empty() {
            return Ok(None);
        }
        Clip::new(&self.name, tracks)
            .and_then(|clip| clip.with_duration(self.duration))
            .map(Some)
            .map_err(|_| AssetError::Invalid("animation clip"))
    }

    /// Apply the same time mapping as transform playback and sample weights.
    pub fn weights_at(
        &self,
        node: usize,
        time: f32,
        playback: tria_animation::Playback,
    ) -> Result<Option<Vec<f32>>> {
        let mapped = playback
            .sample_time(time, self.duration)
            .map_err(|_| AssetError::Invalid("sample time"))?;
        self.weights(node, mapped)
    }

    /// Sample the weight channel for a source node. Generated mesh-bearing
    /// EXT instance children sample their authored parent's shared morph
    /// channel. Time is clamped to the channel interval. For looping playback,
    /// wrap at the animation duration before calling this method.
    pub fn weights(&self, node: usize, time: f32) -> Result<Option<Vec<f32>>> {
        if !time.is_finite() {
            return Err(AssetError::Invalid("sample time"));
        }
        let node = self
            .instance_morph_aliases
            .as_deref()
            .and_then(|aliases| {
                let index = aliases.partition_point(|alias| alias.children.start <= node);
                let alias = aliases.get(index.checked_sub(1)?)?;
                alias.children.contains(&node).then_some(alias.source_node)
            })
            .unwrap_or(node);
        for channel in self.channels.iter().filter(|c| c.node == node) {
            let Values::Morph { count, weights } = &channel.values else {
                continue;
            };
            let times = &channel.times;
            let hi = times.partition_point(|&t| t <= time).min(times.len() - 1);
            let lo = if time >= times[hi] {
                hi
            } else {
                hi.saturating_sub(1)
            };
            let dt = times[hi] - times[lo];
            let u = if lo == hi {
                0.
            } else {
                (time - times[lo]) / dt
            };
            let mut out = Vec::with_capacity(*count);
            for i in 0..*count {
                let value = match channel.mode {
                    Interpolation::Step => weights[lo * count + i],
                    Interpolation::Linear => {
                        weights[lo * count + i] * (1. - u) + weights[hi * count + i] * u
                    }
                    Interpolation::CubicSpline => {
                        let a = (lo * 3 + 1) * count + i;
                        let b = (hi * 3 + 1) * count + i;
                        let u2 = u * u;
                        let u3 = u2 * u;
                        (2. * u3 - 3. * u2 + 1.) * weights[a]
                            + (u3 - 2. * u2 + u) * dt * weights[a + count]
                            + (3. * u2 - 2. * u3) * weights[b]
                            + (u3 - u2) * dt * weights[b - count]
                    }
                };
                if !value.is_finite() {
                    return Err(AssetError::Invalid("morph interpolation overflow"));
                }
                out.push(value);
            }
            return Ok(Some(out));
        }
        Ok(None)
    }
}

pub(super) fn bind_instance_morph_aliases(
    animations: &mut [Animation],
    aliases: Vec<InstanceMorphAlias>,
) {
    if aliases.is_empty() || animations.is_empty() {
        return;
    }
    let shared: Arc<[InstanceMorphAlias]> = aliases.into();
    for animation in animations {
        animation.instance_morph_aliases = Some(Arc::clone(&shared));
    }
}

pub(super) fn load(
    doc: &raw::Document,
    reader: &Reader<'_>,
    asset: &mut Asset,
    limits: &mut Limits,
) -> Result<()> {
    for skin in &doc.skins {
        let n = skin.joints.len();
        let mut unique = HashSet::new();
        if n == 0
            || n > 65536
            || skin
                .joints
                .iter()
                .any(|&i| i >= doc.nodes.len() || !unique.insert(i))
        {
            return Err(AssetError::Invalid("skin joints"));
        }
        let inverse_bind_matrices = match skin.inverse_bind_matrices {
            None => {
                charge(&mut limits.max_samples, n, "joint matrices")?;
                vec![Mat4::IDENTITY; n]
            }
            Some(id) => {
                // glTF 2.0 permits accessor.count >= skin.joints.len().
                // Budget the entire declaration, not just the used prefix,
                // and validate its full base/sparse layout before retaining
                // exactly one matrix per joint.
                let count = reader.at(id)?.count;
                if count < n {
                    return Err(AssetError::Invalid("inverse bind matrix count"));
                }
                charge(&mut limits.max_samples, count, "joint matrices")?;
                reader
                    .values_prefix::<16>(id, Usage::Floats, count, n)?
                    .into_iter()
                    .map(Mat4::from_cols)
                    .collect()
            }
        };
        if inverse_bind_matrices
            .iter()
            .any(|m| !m.is_affine() || m.inverse().is_none())
        {
            return Err(AssetError::Invalid("inverse bind matrix"));
        }
        asset.skins.push(AssetSkin {
            joints: skin.joints.clone(),
            inverse_bind_matrices,
        });
    }
    // Compute the palette requirement once per mesh, even when shared by many nodes.
    let joint_counts: Vec<Option<usize>> = asset
        .meshes
        .iter()
        .map(|mesh| {
            let mut required = 0;
            for p in &mesh.primitives {
                for influence in p.influences.as_ref()? {
                    for (index, weight) in influence.joints.into_iter().zip(influence.weights) {
                        if weight > 0. {
                            required = required.max(index as usize + 1);
                        }
                    }
                }
            }
            Some(required)
        })
        .collect();
    for node in &asset.nodes {
        if let Some(id) = node.skin {
            let skin = asset
                .skins
                .get(id)
                .ok_or(AssetError::Invalid("node skin index"))?;
            let required = node
                .mesh
                .and_then(|m| joint_counts[m])
                .ok_or(AssetError::Invalid("missing skin attributes"))?;
            if required > skin.joints.len() {
                return Err(AssetError::Invalid("joint index outside skin"));
            }
        }
        if let Some(weights) = &node.weights {
            let count = node.mesh.map(|m| asset.meshes[m].weights.len());
            if count != Some(weights.len()) || weights.iter().any(|v| !v.is_finite()) {
                return Err(AssetError::Invalid("node morph weight count or value"));
            }
        }
    }
    for animation in &doc.animations {
        let mut channels = Vec::new();
        let mut targets = HashSet::new();
        let mut duration = 0.0_f32;
        for channel in &animation.channels {
            let Some(node) = channel.target.node else {
                continue;
            };
            let path = channel.target.path.as_str();
            if node >= doc.nodes.len() || !targets.insert((node, path)) {
                return Err(AssetError::Invalid("unknown or duplicate animation target"));
            }
            let sampler = animation
                .samplers
                .get(channel.sampler)
                .ok_or(AssetError::Invalid("animation sampler index"))?;
            let mode = match sampler.interpolation.as_deref().unwrap_or("LINEAR") {
                "STEP" => Interpolation::Step,
                "LINEAR" => Interpolation::Linear,
                "CUBICSPLINE" => Interpolation::CubicSpline,
                _ => return Err(AssetError::Invalid("animation interpolation")),
            };
            let n = reader.at(sampler.input)?.count;
            charge(&mut limits.max_samples, n, "animation times")?;
            let mut times: Vec<_> = reader
                .values::<1>(sampler.input, Usage::Floats, n)?
                .into_iter()
                .map(|x| x[0])
                .collect();
            if times.is_empty() || times[0] < 0. || times.iter().any(|t| !t.is_finite()) {
                return Err(AssetError::Invalid("animation key times"));
            }
            let keep_indices: Option<Vec<usize>> = if times.windows(2).any(|v| v[0] >= v[1]) {
                if !limits.allow_duplicate_key_times || times.windows(2).any(|v| v[0] > v[1]) {
                    return Err(AssetError::Invalid("animation key times"));
                }
                let mut keep = Vec::with_capacity(times.len());
                for i in 0..times.len() {
                    if i + 1 == times.len() || times[i] < times[i + 1] {
                        keep.push(i);
                    }
                }
                let removed = times.len() - keep.len();
                times = keep.iter().map(|&i| times[i]).collect();
                asset.warnings.push(format!(
                    "collapsed {removed} duplicate animation timestamp(s) on sampler {}",
                    channel.sampler
                ));
                Some(keep)
            } else {
                None
            };
            duration = duration.max(*times.last().unwrap());
            // A single cubic key is nonconforming glTF, but has an
            // unambiguous constant value. Accept it for compatibility;
            // GlbExport emits that constant as STEP.
            let cubic = mode == Interpolation::CubicSpline;
            let samples = n
                .checked_mul(if cubic { 3 } else { 1 })
                .ok_or(AssetError::Limit("animation count"))?;
            let id = sampler.output;
            let outputs = reader.at(id)?.count;
            charge(&mut limits.max_samples, outputs, "animation samples")?;
            let stride = if cubic { 3 } else { 1 };
            let values = match path {
                "translation" | "scale" => {
                    let mut data: Vec<_> = reader
                        .values::<3>(id, Usage::Floats, samples)?
                        .into_iter()
                        .map(vec3)
                        .collect();
                    if let Some(keep) = &keep_indices {
                        data = filter_keys(&data, keep, stride);
                    }
                    if path == "translation" {
                        Values::Translation(data)
                    } else {
                        Values::Scale(data)
                    }
                }
                "rotation" => {
                    let mut data: Vec<_> = reader
                        .values::<4>(id, Usage::AnimationNormalized, samples)?
                        .into_iter()
                        .map(|[x, y, z, w]| Quat::new(w, x, y, z))
                        .collect();
                    if let Some(keep) = &keep_indices {
                        data = filter_keys(&data, keep, stride);
                    }
                    if data
                        .iter()
                        .enumerate()
                        .any(|(i, q)| (!cubic || i % 3 == 1) && q.try_normalize().is_none())
                    {
                        return Err(AssetError::Invalid("animation rotation"));
                    }
                    Values::Rotation(data)
                }
                "weights" => {
                    let count = asset.nodes[node]
                        .mesh
                        .map(|m| asset.meshes[m].weights.len())
                        .unwrap_or(0);
                    if count == 0 || samples.checked_mul(count) != Some(outputs) {
                        return Err(AssetError::Invalid("animation morph target count"));
                    }
                    let mut weights: Vec<_> = reader
                        .values::<1>(id, Usage::AnimationNormalized, outputs)?
                        .into_iter()
                        .map(|x| x[0])
                        .collect();
                    if let Some(keep) = &keep_indices {
                        weights = filter_keys(&weights, keep, stride * count);
                    }
                    Values::Morph { count, weights }
                }
                _ => return Err(AssetError::Invalid("animation target path")),
            };
            channels.push(Channel {
                node,
                times,
                mode,
                values,
            });
        }
        asset.animations.push(Animation {
            name: animation.name.clone(),
            duration,
            channels,
            instance_morph_aliases: None,
        });
    }
    Ok(())
}

fn filter_keys<T: Copy>(data: &[T], keep: &[usize], stride: usize) -> Vec<T> {
    let mut out = Vec::with_capacity(keep.len() * stride);
    for &idx in keep {
        let start = idx * stride;
        out.extend_from_slice(&data[start..start + stride]);
    }
    out
}

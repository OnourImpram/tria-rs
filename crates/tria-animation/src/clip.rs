use std::collections::{BTreeMap, BTreeSet};

use tria_scene::{NodeId, Scene};

use crate::{AnimationError, Property, Sample, Track};

/// Behavior outside a clip's interval [0, duration].
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum Playback {
    /// Clamp to the first or last frame.
    #[default]
    Once,
    /// Wrap the clip. Exact multiples of the duration map to zero.
    Repeat,
    /// Alternate forward and reverse traversal.
    PingPong,
}

impl Playback {
    /// Maps a clock time into the clip interval. Use the same mapping for
    /// linked morph channels or other properties animated outside this crate.
    pub fn sample_time(self, time: f32, duration: f32) -> Result<f32, AnimationError> {
        if !time.is_finite() || !duration.is_finite() || duration < 0.0 {
            return Err(AnimationError::InvalidTime);
        }
        if duration == 0.0 {
            return Ok(0.0);
        }
        let time = f64::from(time);
        let duration = f64::from(duration);
        Ok(match self {
            Self::Once => time.clamp(0.0, duration),
            Self::Repeat => time.rem_euclid(duration),
            Self::PingPong => duration - (time.rem_euclid(2.0 * duration) - duration).abs(),
        } as f32)
    }
}

/// Named set of tracks with unique node/property pairs. Duration is the
/// maximum final key time unless extended with [`Self::with_duration`].
/// A single frame at time zero is supported.
#[derive(Clone, Debug, PartialEq)]
pub struct Clip {
    name: String,
    tracks: Vec<Track>,
    duration: f32,
}

impl Clip {
    /// Validates clip channel uniqueness and computes the playback duration.
    pub fn new(name: impl Into<String>, tracks: Vec<Track>) -> Result<Self, AnimationError> {
        if tracks.is_empty() {
            return Err(AnimationError::EmptyClip);
        }
        let mut channels = BTreeSet::new();
        let mut duration = 0.0_f32;
        for track in &tracks {
            if !channels.insert((track.target(), track.property())) {
                return Err(AnimationError::DuplicateChannel);
            }
            duration = duration.max(*track.times().last().expect("validated nonempty track"));
        }
        Ok(Self {
            name: name.into(),
            tracks,
            duration,
        })
    }

    /// Extends the duration to synchronize with external channels, including
    /// morph weights or tracks omitted while selecting an imported scene.
    /// Each track holds its last value until wraparound. The new duration
    /// must be finite and no shorter than the current clip.
    pub fn with_duration(mut self, duration: f32) -> Result<Self, AnimationError> {
        if !duration.is_finite() || duration < self.duration {
            return Err(AnimationError::InvalidTime);
        }
        self.duration = duration;
        Ok(self)
    }

    /// Human-readable clip name.
    #[must_use]
    pub fn name(&self) -> &str {
        &self.name
    }

    /// Tracks in source order.
    #[must_use]
    pub fn tracks(&self) -> &[Track] {
        &self.tracks
    }

    /// Playback duration in seconds.
    #[must_use]
    pub const fn duration(&self) -> f32 {
        self.duration
    }

    /// Samples the clip without reading or mutating the scene.
    pub fn sample(&self, time: f32, playback: Playback) -> Result<Pose, AnimationError> {
        let time = playback.sample_time(time, self.duration)?;
        let mut result = Pose::default();
        for track in &self.tracks {
            result
                .channels
                .insert((track.target(), track.property()), track.sample(time)?);
        }
        Ok(result)
    }

    /// Applies the clip atomically, leaving untracked properties unchanged.
    pub fn apply(
        &self,
        scene: &mut Scene,
        time: f32,
        playback: Playback,
    ) -> Result<(), AnimationError> {
        self.sample(time, playback)?.apply(scene)
    }
}

/// Sparse, validated animation result, detached from mutable scene access.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Pose {
    channels: BTreeMap<(NodeId, Property), Sample>,
}

impl Pose {
    /// Sample for one node and local property, if present.
    #[must_use]
    pub fn get(&self, id: NodeId, property: Property) -> Option<Sample> {
        self.channels.get(&(id, property)).copied()
    }

    /// Iterates the sampled channels in node and property order.
    pub fn channels(&self) -> impl ExactSizeIterator<Item = (NodeId, Property, Sample)> + '_ {
        self.channels
            .iter()
            .map(|(&(id, property), &sample)| (id, property, sample))
    }

    /// Stages and validates all changes first. Missing targets and invalid
    /// local transforms leave the scene untouched.
    pub fn apply(&self, scene: &mut Scene) -> Result<(), AnimationError> {
        let mut edits = BTreeMap::new();
        for (id, _, sample) in self.channels() {
            let current = scene
                .node(id)
                .ok_or(AnimationError::MissingTarget(id))?
                .transform();
            sample.write(edits.entry(id).or_insert(*current));
        }
        if edits.values().any(|local| local.matrix().is_none()) {
            return Err(AnimationError::InvalidPose);
        }
        for (id, local) in edits {
            *scene
                .node_mut(id)
                .expect("target checked before commit")
                .transform_mut() = local;
        }
        Ok(())
    }
}

/// A clip sample contributing to one mixer evaluation.
#[derive(Clone, Copy, Debug)]
pub struct Layer<'a> {
    /// Borrowed clip.
    pub clip: &'a Clip,
    /// Clip-local playback time in seconds.
    pub time: f32,
    /// Time mapping mode.
    pub playback: Playback,
    /// Finite non-negative weight.
    pub weight: f32,
}

/// Weighted blend of override layers with a fixed captured rest pose.
/// Untracked properties use their captured rest values in each layer.
/// If the weight total is below one, the remainder goes to rest. Totals
/// above one are normalized. Rotations use a normalized quaternion mean
/// with signs aligned to the largest contributor (earliest layer wins ties).
#[derive(Clone, Debug)]
pub struct Mixer {
    rest: Pose,
}

impl Mixer {
    /// Captures only the channels addressed by the supplied clips. Capturing
    /// once avoids drift when blending repeatedly into the same scene.
    pub fn new(scene: &Scene, clips: &[&Clip]) -> Result<Self, AnimationError> {
        let mut rest = Pose::default();
        for clip in clips {
            for track in clip.tracks() {
                let key = (track.target(), track.property());
                let node = scene
                    .node(key.0)
                    .ok_or(AnimationError::MissingTarget(key.0))?;
                rest.channels
                    .insert(key, Sample::read(key.1, *node.transform())?);
            }
        }
        Ok(Self { rest })
    }

    /// Original captured channels.
    #[must_use]
    pub const fn rest_pose(&self) -> &Pose {
        &self.rest
    }

    /// Evaluates all nonzero layers without modifying the scene.
    pub fn sample(&self, layers: &[Layer<'_>]) -> Result<Pose, AnimationError> {
        let mut inputs = Vec::with_capacity(layers.len());
        let mut total = 0.0_f64;
        for layer in layers {
            if !layer.weight.is_finite() || layer.weight < 0.0 {
                return Err(AnimationError::InvalidWeight);
            }
            if layer.weight == 0.0 {
                continue;
            }
            let pose = layer.clip.sample(layer.time, layer.playback)?;
            if pose
                .channels
                .keys()
                .any(|key| !self.rest.channels.contains_key(key))
            {
                return Err(AnimationError::UnknownChannel);
            }
            let weight = f64::from(layer.weight);
            total += weight;
            inputs.push((pose, weight));
        }

        let residual = (1.0 - total).max(0.0);
        let mut result = Pose::default();
        for (id, property, base) in self.rest.channels() {
            let contributions = inputs
                .iter()
                .map(|(pose, weight)| (pose.get(id, property).unwrap_or(base), *weight))
                .chain(core::iter::once((base, residual)));
            let mut reference = base.components();
            let mut maximum = 0.0;
            for (sample, weight) in contributions.clone() {
                if weight > maximum {
                    reference = sample.components();
                    maximum = weight;
                }
            }

            let mut sum = [0.0; 4];
            for (sample, weight) in contributions {
                let v = sample.components();
                let flip = property == Property::Rotation
                    && v.into_iter()
                        .zip(reference)
                        .map(|(a, b)| a * b)
                        .sum::<f32>()
                        < 0.0;
                let factor = if flip { -weight } else { weight };
                for (entry, value) in sum.iter_mut().zip(v) {
                    *entry += factor * f64::from(value);
                }
            }
            let components = sum.map(|value| (value / total.max(1.0)) as f32);
            result.channels.insert(
                (id, property),
                Sample::from_components(property, components)?,
            );
        }
        Ok(result)
    }

    /// Blends and transactionally commits the resulting pose. An empty layer
    /// list restores all captured channels.
    pub fn apply(&self, scene: &mut Scene, layers: &[Layer<'_>]) -> Result<(), AnimationError> {
        self.sample(layers)?.apply(scene)
    }
}

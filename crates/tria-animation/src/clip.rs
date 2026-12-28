use std::collections::{BTreeMap, BTreeSet};

use tria_math::Quat;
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

/// Strict target-map validation failures from [`Clip::remap_targets`].
/// No scene access or changes to the original clip occur.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ClipRemapError {
    /// The original ID appeared more than once, even in identical pairs.
    DuplicateSource(NodeId),
    /// More than one original ID maps to this destination ID.
    DuplicateDestination(NodeId),
    /// A tracked original ID has no explicit destination.
    MissingMapping(NodeId),
}

impl std::fmt::Display for ClipRemapError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::DuplicateSource(id) => {
                write!(f, "duplicate clip mapping source node {}", id.get())
            }
            Self::DuplicateDestination(id) => {
                write!(f, "duplicate clip mapping destination node {}", id.get())
            }
            Self::MissingMapping(id) => write!(f, "missing clip mapping for node {}", id.get()),
        }
    }
}

impl std::error::Error for ClipRemapError {}

/// Named set of tracks with unique node/property pairs. Duration is the
/// maximum final key time unless extended with [`Self::with_duration`].
/// A single frame at time zero is supported.
#[derive(Clone, Debug, PartialEq)]
pub struct Clip {
    name: String,
    tracks: Vec<Track>,
    /// The tracks by node and property, so that sampling needs no sort.
    order: Vec<usize>,
    duration: f32,
}

/// Indices of the tracks by node and property.
fn order(tracks: &[Track]) -> Vec<usize> {
    let mut order: Vec<usize> = (0..tracks.len()).collect();
    order.sort_unstable_by_key(|i| (tracks[*i].target(), tracks[*i].property()));
    order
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
            order: order(&tracks),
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

    /// Creates an independent clip with explicitly remapped track targets.
    ///
    /// The entire mapping must be one-to-one: duplicate source or destination
    /// IDs are errors, including unused pairs. Every tracked original ID must
    /// be mapped; an intentional identity mapping must also be explicit.
    /// Extra unique pairs, such as unanimated nodes from a subtree copy, are
    /// accepted. Mapping order does not affect the returned track order.
    ///
    /// The name, duration, interpolation, key times and represented key values
    /// (including quaternion keys and cubic tangents) are copied unchanged.
    /// The original clip is untouched. This does not inspect a scene, infer
    /// target IDs from names, convert between local reference poses, or clone
    /// skin, morph or other external animation state. The existing application
    /// and mixer APIs still validate live targets and sampled values.
    ///
    /// ```
    /// use tria_animation::{Clip, ClipRemapError, Interpolation, Track};
    /// use tria_math::Vec3;
    /// use tria_scene::{Node, Scene};
    ///
    /// let mut scene = Scene::new();
    /// let old = scene.add_root(Node::new("prop"))?;
    /// let track = Track::translation(old, vec![0.0], vec![Vec3::ZERO], Interpolation::Step)?;
    /// let clip = Clip::new("still", vec![track])?;
    /// assert_eq!(clip.remap_targets(&[]), Err(ClipRemapError::MissingMapping(old)));
    /// let mapping = scene.duplicate_subtree(old, None)?;
    /// let copy = clip.remap_targets(&mapping)?;
    /// assert_eq!(copy.tracks()[0].target(), mapping[0].1);
    /// # Ok::<(), Box<dyn std::error::Error>>(())
    /// ```
    pub fn remap_targets(&self, mapping: &[(NodeId, NodeId)]) -> Result<Self, ClipRemapError> {
        let mut targets = BTreeMap::new();
        let mut destinations = BTreeSet::new();
        for &(source, destination) in mapping {
            if targets.insert(source, destination).is_some() {
                return Err(ClipRemapError::DuplicateSource(source));
            }
            if !destinations.insert(destination) {
                return Err(ClipRemapError::DuplicateDestination(destination));
            }
        }

        // Validate the complete map before copying any potentially large
        // key arrays. Track order and all validated payloads stay unchanged.
        let remapped = self
            .tracks
            .iter()
            .map(|track| {
                targets
                    .get(&track.target())
                    .copied()
                    .ok_or(ClipRemapError::MissingMapping(track.target()))
            })
            .collect::<Result<Vec<_>, _>>()?;
        let tracks: Vec<Track> = self
            .tracks
            .iter()
            .cloned()
            .zip(remapped)
            .map(|(track, target)| track.with_target(target))
            .collect();
        Ok(Self {
            name: self.name.clone(),
            order: order(&tracks),
            tracks,
            duration: self.duration,
        })
    }

    /// Returns an independent clip with its key times and explicit duration
    /// multiplied by a finite positive `time_scale`. A scale of two makes
    /// playback take twice as many seconds; one half makes it twice as fast.
    ///
    /// Track order, targets, interpolation and represented key values are
    /// unchanged. Cubic incoming and outgoing tangents are derivatives per
    /// second, not key values: divide every tangent component by the time scale.
    /// Quaternion key values are not normalized a second time.
    ///
    /// Times and derivatives are evaluated in `f64` and stored as `f32`.
    /// Reject a nonfinite result, a positive time or nonzero derivative that
    /// rounds to zero, or collapsed key intervals. Represented rounding can
    /// change the sampled curve, especially when keys are closely spaced. The
    /// original clip is untouched on success or failure; a unit scale is a
    /// bit-exact copy.
    /// This does not retime external morph or skin animation state.
    pub fn retimed(&self, time_scale: f32) -> Result<Self, AnimationError> {
        if !time_scale.is_finite() || time_scale <= 0.0 {
            return Err(AnimationError::InvalidTime);
        }
        if time_scale == 1.0 {
            return Ok(self.clone());
        }
        let scale = f64::from(time_scale);
        let duration = (f64::from(self.duration) * scale) as f32;
        if !duration.is_finite() || (self.duration > 0.0 && duration == 0.0) {
            return Err(AnimationError::InvalidTime);
        }
        let tracks = self
            .tracks
            .iter()
            .map(|track| track.retimed(scale))
            .collect::<Result<Vec<_>, _>>()?;
        Ok(Self {
            name: self.name.clone(),
            tracks,
            order: self.order.clone(),
            duration,
        })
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
        let tracks = self.order.iter().map(|index| &self.tracks[*index]);
        let channels = tracks
            .map(|track| Ok(((track.target(), track.property()), track.sample(time)?)))
            .collect::<Result<_, AnimationError>>()?;
        Ok(Pose { channels })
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
    /// Sorted by node and property, each at most once.
    channels: Vec<((NodeId, Property), Sample)>,
}

impl Pose {
    /// Sample for one node and local property, if present.
    #[must_use]
    pub fn get(&self, id: NodeId, property: Property) -> Option<Sample> {
        Some(self.channels[self.find(&(id, property))?].1)
    }

    fn find(&self, key: &(NodeId, Property)) -> Option<usize> {
        self.channels
            .binary_search_by_key(key, |(key, _)| *key)
            .ok()
    }

    /// Iterates the sampled channels in node and property order.
    pub fn channels(&self) -> impl ExactSizeIterator<Item = (NodeId, Property, Sample)> + '_ {
        self.channels
            .iter()
            .map(|&((id, property), sample)| (id, property, sample))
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
    /// Finite non-negative override weight; additive overlays require [0, 1].
    pub weight: f32,
}

/// Weighted blend of override layers and optional rest-relative additive layers.
/// A fixed captured rest pose is shared by both modes.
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
        let mut rest = BTreeMap::new();
        for clip in clips {
            for track in clip.tracks() {
                let key = (track.target(), track.property());
                let node = scene
                    .node(key.0)
                    .ok_or(AnimationError::MissingTarget(key.0))?;
                rest.insert(key, Sample::read(key.1, *node.transform())?);
            }
        }
        let channels = rest.into_iter().collect();
        Ok(Self {
            rest: Pose { channels },
        })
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
            // Both are sorted, so one walk along the rest pose meets every channel.
            let mut rest = self.rest.channels.iter();
            if !pose
                .channels
                .iter()
                .all(|(key, _)| rest.any(|(known, _)| known == key))
            {
                return Err(AnimationError::UnknownChannel);
            }
            let weight = f64::from(layer.weight);
            total += weight;
            inputs.push((pose.channels.into_iter().peekable(), weight));
        }

        let residual = (1.0 - total).max(0.0);
        let mut channels = Vec::with_capacity(self.rest.channels.len());
        let mut contributions = Vec::with_capacity(inputs.len() + 1);
        for &(key, base) in &self.rest.channels {
            let property = key.1;
            contributions.clear();
            for (pose, weight) in &mut inputs {
                let own = pose.next_if(|(at, _)| *at == key);
                contributions.push((own.map_or(base, |own| own.1).components(), *weight));
            }
            contributions.push((base.components(), residual));
            let mut reference = base.components();
            let mut maximum = 0.0;
            for &(sample, weight) in &contributions {
                if weight > maximum {
                    reference = sample;
                    maximum = weight;
                }
            }

            let mut sum = [0.0; 4];
            for &(v, weight) in &contributions {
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
            channels.push((key, Sample::from_components(property, components)?));
        }
        Ok(Pose { channels })
    }

    /// Evaluates the existing override blend, then overlays sparse local TRS
    /// deltas relative to the pose captured by [`Self::new`].
    ///
    /// Each additive weight must be finite and in [0, 1]; additive weights
    /// are not normalized together. Zero weight ignores the layer entirely.
    /// Capture the channels of both kinds of clip when constructing the mixer.
    /// An additive layer changes only channels tracked by its clip, with no
    /// residual rest contribution. Translation and scale add component
    /// differences from rest, including signed and zero scale components.
    /// Rotation adds the shortest local rotation from rest to the sampled
    /// orientation, weighted from identity and right-composed onto the
    /// override rotation in additive list order. Exact half-turns choose the
    /// sign whose first nonzero relative axis component is positive.
    ///
    /// Empty or exactly neutral additive layers leave the override result
    /// unchanged. No scene state is read or mutated during this evaluation.
    /// Uncaptured channels, invalid weights/time, or a nonfinite narrowed
    /// vector result return an error.
    pub fn sample_with_additive(
        &self,
        override_layers: &[Layer<'_>],
        additive_layers: &[Layer<'_>],
    ) -> Result<Pose, AnimationError> {
        let mut result = self.sample(override_layers)?;
        let mut vectors = BTreeMap::<_, [AdditiveSum; 3]>::new();
        for layer in additive_layers {
            if !(0.0..=1.0).contains(&layer.weight) {
                return Err(AnimationError::InvalidWeight);
            }
            if layer.weight == 0.0 {
                continue;
            }
            let pose = layer.clip.sample(layer.time, layer.playback)?;
            for (key, value) in pose.channels {
                // The override result has exactly the captured rest channels.
                let at = self.rest.find(&key).ok_or(AnimationError::UnknownChannel)?;
                let rest = self.rest.channels[at].1;
                let current = &mut result.channels[at].1;
                match (rest, value) {
                    (Sample::Rotation(rest), Sample::Rotation(value)) => {
                        let Some(delta) = weighted_local_delta(rest, value, layer.weight)? else {
                            continue;
                        };
                        let Sample::Rotation(base) = *current else {
                            unreachable!("captured channel property matches result");
                        };
                        *current = Sample::Rotation(
                            (base * delta)
                                .try_normalize()
                                .ok_or(AnimationError::InvalidPose)?,
                        );
                    }
                    _ => {
                        if rest == value {
                            continue;
                        }
                        let base = current.components();
                        let sums = vectors
                            .entry(key)
                            .or_insert_with(|| core::array::from_fn(|i| AdditiveSum::new(base[i])));
                        let rest = rest.components();
                        let value = value.components();
                        let weight = f64::from(layer.weight);
                        for i in 0..3 {
                            if rest[i] != value[i] {
                                // Each product of represented f32 inputs is
                                // exact in f64. Accumulate them separately so
                                // the difference cannot erase a small sample
                                // before cancellation against the base.
                                sums[i].add(weight * f64::from(value[i]));
                                sums[i].add(-weight * f64::from(rest[i]));
                            }
                        }
                    }
                }
            }
        }

        // Do not narrow intermediary vector layers. A later overlay can
        // cancel a sum that would not itself be representable as f32.
        for (key, sums) in vectors {
            let at = result.find(&key).ok_or(AnimationError::UnknownChannel)?;
            let current = &mut result.channels[at].1;
            let components = [sums[0].finish(), sums[1].finish(), sums[2].finish(), 0.0];
            let value = Sample::from_components(key.1, components)?;
            if value != *current {
                *current = value;
            }
        }
        Ok(result)
    }

    /// Evaluates the override and additive layers, then transactionally
    /// applies the complete pose. An error leaves the scene untouched.
    pub fn apply_with_additive(
        &self,
        scene: &mut Scene,
        override_layers: &[Layer<'_>],
        additive_layers: &[Layer<'_>],
    ) -> Result<(), AnimationError> {
        self.sample_with_additive(override_layers, additive_layers)?
            .apply(scene)
    }

    /// Blends and transactionally commits the resulting pose. An empty layer
    /// list restores all captured channels.
    pub fn apply(&self, scene: &mut Scene, layers: &[Layer<'_>]) -> Result<(), AnimationError> {
        self.sample(layers)?.apply(scene)
    }
}

// Compensated f64 sum for one vector component. Finite f32 weights/values
// and any in-memory number of layers cannot overflow f64. Separating
// weighted sample/rest products also preserves small residuals when the
// large represented terms cancel. This is not an exact-arithmetic sum.
#[derive(Clone, Copy)]
struct AdditiveSum {
    sum: f64,
    error: f64,
}

impl AdditiveSum {
    fn new(base: f32) -> Self {
        Self {
            sum: f64::from(base),
            error: 0.0,
        }
    }

    fn add(&mut self, term: f64) {
        let next = self.sum + term;
        self.error += if self.sum.abs() >= term.abs() {
            (self.sum - next) + term
        } else {
            (term - next) + self.sum
        };
        self.sum = next;
    }

    fn finish(self) -> f32 {
        (self.sum + self.error) as f32
    }
}

// Every term is an exact binary64 product of represented f32 quaternion
// components. Preserve the ordinary grouped sum unless its sign (including
// zero) can be affected by cancellation. In that case grow a four-term
// nonoverlapping expansion with error-free TwoSum. Summing the expansion
// from least to greatest significance retains the represented sign, even
// when a tiny residual was lost between two large cancelling products.
// Products in this domain are far from f64 overflow and underflow.
fn relative_component(terms: [f64; 4], paired: bool) -> f64 {
    let [a, b, c, d] = terms;
    let estimate = if paired {
        (a + b) + (c + d)
    } else {
        a + b + c + d
    };
    let magnitude = terms.iter().map(|term| term.abs()).sum::<f64>();
    if magnitude == 0.0 || estimate.abs() > 8.0 * f64::EPSILON * magnitude {
        return estimate;
    }
    let mut expansion = [0.0; 4];
    let mut count = 0;
    for mut carry in terms {
        let previous = expansion;
        let mut written = 0;
        for &term in &previous[..count] {
            let sum = carry + term;
            let virtual_term = sum - carry;
            let residual = (carry - (sum - virtual_term)) + (term - virtual_term);
            if residual != 0.0 {
                expansion[written] = residual;
                written += 1;
            }
            carry = sum;
        }
        if carry != 0.0 {
            expansion[written] = carry;
            written += 1;
        }
        count = written;
    }
    expansion[..count].iter().sum()
}

// Local relative rotation = conjugate(rest) * sampled rotation. The
// captured/sample quaternions are already validated unit orientations.
// Opposite quaternion representations produce opposite relative products;
// canonicalize the exact half-turn as well as the ordinary shortest arc.
fn weighted_local_delta(
    rest: Quat,
    sampled: Quat,
    weight: f32,
) -> Result<Option<Quat>, AnimationError> {
    let [rw, rx, ry, rz] = [rest.w, rest.x, rest.y, rest.z].map(f64::from);
    let [sw, sx, sy, sz] = [sampled.w, sampled.x, sampled.y, sampled.z].map(f64::from);
    let mut relative = [
        relative_component([rw * sw, rx * sx, ry * sy, rz * sz], false),
        relative_component([rw * sx, -rx * sw, rz * sy, -ry * sz], true),
        relative_component([rw * sy, -ry * sw, rx * sz, -rz * sx], true),
        relative_component([rw * sz, -rz * sw, ry * sx, -rx * sy], true),
    ];
    let Some(axis_sign) = relative[1..].iter().copied().find(|&v| v != 0.0) else {
        // Exact parallel or antiparallel orientations are neutral. Avoid
        // renormalizing the override quaternion in this path.
        return Ok(None);
    };
    if relative[0] < 0.0 || (relative[0] == 0.0 && axis_sign < 0.0) {
        relative = relative.map(|v| -v);
    }
    let [w, x, y, z] = relative.map(|v| v as f32);
    let delta = Quat::IDENTITY
        .slerp(Quat::new(w, x, y, z), weight)
        .ok_or(AnimationError::InvalidPose)?;
    // A very small weighted delta can round to identity.
    Ok((delta.x != 0.0 || delta.y != 0.0 || delta.z != 0.0).then_some(delta))
}

use tria_math::{Quat, Vec3};
use tria_scene::{NodeId, Transform};

use crate::AnimationError;

/// Interpolation between two consecutive keyframes.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Interpolation {
    /// Use the preceding key until the exact next key time.
    Step,
    /// Linear translation/scale and shortest-arc spherical rotation.
    Linear,
    /// Cubic Hermite interpolation. Each key is stored as three consecutive
    /// entries in the order incoming tangent, value, outgoing tangent. Tangents
    /// are derivatives per second. Quaternion tangents are not rotations.
    CubicSpline,
}

/// The local transform property affected by a track.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd, Hash)]
pub enum Property {
    /// Local translation.
    Translation,
    /// Local rotation.
    Rotation,
    /// Local scale.
    Scale,
}

/// A sampled transform channel.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Sample {
    /// Translation in parent space.
    Translation(Vec3),
    /// Unit quaternion with scalar first.
    Rotation(Quat),
    /// Per-axis scale.
    Scale(Vec3),
}

impl Sample {
    pub(crate) fn read(property: Property, local: Transform) -> Result<Self, AnimationError> {
        if local.matrix().is_none() {
            return Err(AnimationError::InvalidPose);
        }
        Ok(match property {
            Property::Translation => Self::Translation(local.translation()),
            Property::Rotation => Self::Rotation(
                local
                    .rotation()
                    .try_normalize()
                    .ok_or(AnimationError::InvalidPose)?,
            ),
            Property::Scale => Self::Scale(local.scale()),
        })
    }

    pub(crate) fn write(self, local: &mut Transform) {
        match self {
            Self::Translation(v) => local.set_translation(v),
            Self::Rotation(v) => local.set_rotation(v),
            Self::Scale(v) => local.set_scale(v),
        }
    }

    pub(crate) fn components(self) -> [f32; 4] {
        match self {
            Self::Translation(v) | Self::Scale(v) => [v.x, v.y, v.z, 0.0],
            Self::Rotation(q) => [q.w, q.x, q.y, q.z],
        }
    }

    pub(crate) fn from_components(property: Property, v: [f32; 4]) -> Result<Self, AnimationError> {
        if !v.iter().all(|c| c.is_finite()) {
            return Err(AnimationError::InvalidPose);
        }
        Ok(match property {
            Property::Translation => Self::Translation(Vec3::new(v[0], v[1], v[2])),
            Property::Scale => Self::Scale(Vec3::new(v[0], v[1], v[2])),
            Property::Rotation => Self::Rotation(
                Quat::new(v[0], v[1], v[2], v[3])
                    .try_normalize()
                    .ok_or(AnimationError::InvalidPose)?,
            ),
        })
    }
}

/// A validated, immutable track. Key times are finite, non-negative seconds
/// in strictly increasing order. Sampling outside the keys holds the endpoint.
#[derive(Clone, Debug, PartialEq)]
pub struct Track {
    target: NodeId,
    property: Property,
    interpolation: Interpolation,
    times: Vec<f32>,
    values: Vec<[f32; 4]>,
}

impl Track {
    /// Builds a translation channel.
    pub fn translation(
        target: NodeId,
        times: Vec<f32>,
        values: Vec<Vec3>,
        interpolation: Interpolation,
    ) -> Result<Self, AnimationError> {
        Self::new(
            target,
            Property::Translation,
            times,
            values.into_iter().map(Sample::Translation),
            interpolation,
        )
    }

    /// Builds a scale channel.
    pub fn scale(
        target: NodeId,
        times: Vec<f32>,
        values: Vec<Vec3>,
        interpolation: Interpolation,
    ) -> Result<Self, AnimationError> {
        Self::new(
            target,
            Property::Scale,
            times,
            values.into_iter().map(Sample::Scale),
            interpolation,
        )
    }

    /// Builds a rotation channel. Values are normalized on import. Cubic
    /// tangents keep their magnitudes and the cubic result is normalized.
    /// To import XYZW data use `Quat::new(w, x, y, z)`.
    pub fn rotation(
        target: NodeId,
        times: Vec<f32>,
        values: Vec<Quat>,
        interpolation: Interpolation,
    ) -> Result<Self, AnimationError> {
        Self::new(
            target,
            Property::Rotation,
            times,
            values.into_iter().map(Sample::Rotation),
            interpolation,
        )
    }

    fn new(
        target: NodeId,
        property: Property,
        times: Vec<f32>,
        values: impl ExactSizeIterator<Item = Sample>,
        interpolation: Interpolation,
    ) -> Result<Self, AnimationError> {
        if times.is_empty()
            || times.iter().any(|v| !v.is_finite() || *v < 0.0)
            || times.windows(2).any(|pair| pair[0] >= pair[1])
        {
            return Err(AnimationError::InvalidKeyTimes);
        }
        let cubic = interpolation == Interpolation::CubicSpline;
        if times.len().checked_mul(if cubic { 3 } else { 1 }) != Some(values.len()) {
            return Err(AnimationError::InvalidKeyValues);
        }
        let mut data = Vec::with_capacity(values.len());
        for (i, value) in values.enumerate() {
            let mut components = value.components();
            if components.iter().any(|v| !v.is_finite()) {
                return Err(AnimationError::InvalidKeyValues);
            }
            if let Sample::Rotation(q) = value
                && (!cubic || i % 3 == 1)
            {
                components =
                    Sample::Rotation(q.try_normalize().ok_or(AnimationError::InvalidKeyValues)?)
                        .components();
            }
            data.push(components);
        }
        Ok(Self {
            target,
            property,
            interpolation,
            times,
            values: data,
        })
    }

    // Retarget a validated, owned track without constructing or normalizing
    // its values a second time. Clip-level uniqueness is checked by the caller.
    pub(crate) fn with_target(mut self, target: NodeId) -> Self {
        self.target = target;
        self
    }

    // The clip has already validated the finite positive scale. Preserve raw
    // key-value payloads, particularly normalized quaternion keys, rather than
    // feeding a copied track back through the public constructors.
    pub(crate) fn retimed(&self, scale: f64) -> Result<Self, AnimationError> {
        let times = self
            .times
            .iter()
            .map(|&time| {
                let scaled = (f64::from(time) * scale) as f32;
                if !scaled.is_finite() || (time > 0.0 && scaled == 0.0) {
                    return Err(AnimationError::InvalidKeyTimes);
                }
                Ok(scaled)
            })
            .collect::<Result<Vec<_>, _>>()?;
        if times.windows(2).any(|pair| pair[0] >= pair[1]) {
            return Err(AnimationError::InvalidKeyTimes);
        }

        let mut values = self.values.clone();
        if self.interpolation == Interpolation::CubicSpline {
            for (i, value) in values.iter_mut().enumerate() {
                if i % 3 == 1 {
                    continue; // key value, not a derivative
                }
                for component in value {
                    let scaled = (f64::from(*component) / scale) as f32;
                    if !scaled.is_finite() || (*component != 0.0 && scaled == 0.0) {
                        return Err(AnimationError::InvalidKeyValues);
                    }
                    *component = scaled;
                }
            }
        }
        Ok(Self {
            target: self.target,
            property: self.property,
            interpolation: self.interpolation,
            times,
            values,
        })
    }

    /// Target node in the scene that owns the clip.
    #[must_use]
    pub const fn target(&self) -> NodeId {
        self.target
    }

    /// Affected local transform component.
    #[must_use]
    pub const fn property(&self) -> Property {
        self.property
    }

    /// Key times in seconds.
    #[must_use]
    pub fn times(&self) -> &[f32] {
        &self.times
    }

    /// Raw key values. Rotations are `[w, x, y, z]`, vectors are `[x, y, z, 0]`, and cubic
    /// tracks hold incoming tangent, value and outgoing tangent for every key.
    #[must_use]
    pub fn values(&self) -> &[[f32; 4]] {
        &self.values
    }

    /// Interpolation between keys.
    #[must_use]
    pub const fn interpolation(&self) -> Interpolation {
        self.interpolation
    }

    fn index(&self, key: usize) -> usize {
        if self.interpolation == Interpolation::CubicSpline {
            3 * key + 1
        } else {
            key
        }
    }

    /// Evaluates at a finite time. A cubic path through a zero quaternion,
    /// or a value outside the representable range, returns an error.
    pub fn sample(&self, time: f32) -> Result<Sample, AnimationError> {
        if !time.is_finite() {
            return Err(AnimationError::InvalidTime);
        }
        let end = self.times.partition_point(|key| *key <= time);
        let start = end.saturating_sub(1);
        let a = self.index(start);
        let first = self.values[a];
        if end == 0
            || end == self.times.len()
            || self.interpolation == Interpolation::Step
            || self.times[start] == time
        {
            return Sample::from_components(self.property, first);
        }
        let b = self.index(end);
        let second = self.values[b];
        let duration = f64::from(self.times[end]) - f64::from(self.times[start]);
        let t = (f64::from(time) - f64::from(self.times[start])) / duration;
        let result = if self.interpolation == Interpolation::CubicSpline {
            // glTF cubic spline tangents are derivatives. Scale each by the
            // interval duration before applying the Hermite basis.
            let t2 = t * t;
            let t3 = t2 * t;
            core::array::from_fn(|i| {
                ((2.0 * t3 - 3.0 * t2 + 1.0) * f64::from(first[i])
                    + (t3 - 2.0 * t2 + t) * duration * f64::from(self.values[a + 1][i])
                    + (-2.0 * t3 + 3.0 * t2) * f64::from(second[i])
                    + (t3 - t2) * duration * f64::from(self.values[b - 1][i]))
                    as f32
            })
        } else if self.property == Property::Rotation {
            let quat = |v: [f32; 4]| Quat::new(v[0], v[1], v[2], v[3]);
            return quat(first)
                .slerp(quat(second), t as f32)
                .map(Sample::Rotation)
                .ok_or(AnimationError::InvalidPose);
        } else {
            core::array::from_fn(|i| {
                ((1.0 - t) * f64::from(first[i]) + t * f64::from(second[i])) as f32
            })
        };
        Sample::from_components(self.property, result)
    }
}

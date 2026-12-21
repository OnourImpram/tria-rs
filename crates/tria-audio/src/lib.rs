//! Spatial 3D audio primitives for Tria.rs.
//!
//! Provides deterministic listener/source pose tracking, distance attenuation,
//! and stereo panning math ready for native and Web Audio backends.

use tria_math::Vec3;

/// Distance attenuation curve for a [`SpatialSource`].
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum AttenuationModel {
    /// Inverse-distance falloff (`ref_distance / (ref_distance + rolloff * (d - ref_distance))`).
    #[default]
    Inverse,
    /// Linear ramp from `1.0` at `ref_distance` to `0.0` at `max_distance`.
    Linear,
    /// Exponential power falloff (`(d / ref_distance).powf(-rolloff)`).
    Exponential,
}

/// World-space audio listener pose (usually synchronized with the active camera).
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct AudioListener {
    /// World-space listener position.
    pub position: Vec3,
    /// Normalized forward look direction.
    pub forward: Vec3,
    /// Normalized up vector.
    pub up: Vec3,
    /// World-space velocity for Doppler calculations.
    pub velocity: Vec3,
}

impl Default for AudioListener {
    fn default() -> Self {
        Self {
            position: Vec3::ZERO,
            forward: -Vec3::Z,
            up: Vec3::Y,
            velocity: Vec3::ZERO,
        }
    }
}

/// World-space positional sound emitter configuration.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SpatialSource {
    /// World-space emitter position.
    pub position: Vec3,
    /// World-space velocity for Doppler calculations.
    pub velocity: Vec3,
    /// Base linear gain in `[0.0, 1.0]`.
    pub gain: f32,
    /// Reference distance where attenuation begins (`> 0.0`).
    pub ref_distance: f32,
    /// Maximum audible distance (`>= ref_distance`).
    pub max_distance: f32,
    /// Attenuation rolloff factor (`>= 0.0`).
    pub rolloff: f32,
    /// Distance attenuation curve.
    pub model: AttenuationModel,
}

impl Default for SpatialSource {
    fn default() -> Self {
        Self {
            position: Vec3::ZERO,
            velocity: Vec3::ZERO,
            gain: 1.0,
            ref_distance: 1.0,
            max_distance: 100.0,
            rolloff: 1.0,
            model: AttenuationModel::Inverse,
        }
    }
}

impl SpatialSource {
    /// Evaluates the linear distance gain at distance `d` from the listener.
    #[must_use]
    pub fn attenuation(&self, distance: f32) -> f32 {
        if !distance.is_finite() || distance < 0.0 || self.ref_distance <= 0.0 {
            return 0.0;
        }
        let d = distance.clamp(self.ref_distance, self.max_distance.max(self.ref_distance));
        let factor = match self.model {
            AttenuationModel::Inverse => {
                self.ref_distance
                    / (self.ref_distance + self.rolloff.max(0.0) * (d - self.ref_distance))
            }
            AttenuationModel::Linear => {
                let span = (self.max_distance - self.ref_distance).max(1e-5);
                1.0 - self.rolloff.max(0.0) * ((d - self.ref_distance) / span)
            }
            AttenuationModel::Exponential => (d / self.ref_distance).powf(-self.rolloff.max(0.0)),
        };
        (factor * self.gain).clamp(0.0, 1.0)
    }
}

#[cfg(test)]
mod tests {
    use super::{AttenuationModel, AudioListener, SpatialSource};

    #[test]
    fn spatial_source_attenuation_decreases_with_distance() {
        let listener = AudioListener::default();
        let src = SpatialSource {
            model: AttenuationModel::Inverse,
            ..Default::default()
        };
        let near = src.attenuation((src.position - listener.position).length() + 1.0);
        let far = src.attenuation(10.0);
        assert!((near - 1.0).abs() < 1e-6);
        assert!(far < near && far > 0.0);
    }
}

use core::f32::consts::{FRAC_PI_2, TAU};

use tria_math::Vec3;

use crate::{CameraError, OrthographicCamera, PerspectiveCamera};

/// Platform-neutral, Y-up orbit controls. Input devices supply angular deltas,
/// world-unit panning and multiplicative distance changes. No clock is required.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct OrbitControls {
    target: Vec3,
    yaw: f32,
    pitch: f32,
    radius: f32,
    min_radius: f32,
    max_radius: f32,
    min_pitch: f32,
    max_pitch: f32,
}

impl OrbitControls {
    const PITCH_LIMIT: f32 = FRAC_PI_2 - 0.0001;

    /// Initializes from a non-vertical Y-up view. Positive yaw moves the eye
    /// from +Z toward +X and positive pitch moves it toward +Y.
    pub fn new(eye: Vec3, target: Vec3) -> Result<Self, CameraError> {
        let offset = eye - target;
        let planar = offset.x.hypot(offset.z);
        if planar == 0.0 {
            return Err(CameraError::InvalidView);
        }
        let state = Self {
            target,
            yaw: offset.x.atan2(offset.z),
            pitch: offset
                .y
                .atan2(planar)
                .clamp(-Self::PITCH_LIMIT, Self::PITCH_LIMIT),
            radius: offset.length(),
            min_radius: f32::MIN_POSITIVE,
            max_radius: f32::MAX,
            min_pitch: -Self::PITCH_LIMIT,
            max_pitch: Self::PITCH_LIMIT,
        };
        state.validated()
    }

    fn validated(self) -> Result<Self, CameraError> {
        if !self.radius.is_finite()
            || self.radius <= 0.0
            || tria_math::Mat4::look_at_rh(self.eye(), self.target, Vec3::Y).is_none()
        {
            return Err(CameraError::InvalidView);
        }
        Ok(self)
    }

    /// Current eye position.
    #[must_use]
    pub fn eye(self) -> Vec3 {
        let (sine, cosine) = self.yaw.sin_cos();
        let (elevation, planar) = self.pitch.sin_cos();
        self.target + Vec3::new(sine * planar, elevation, cosine * planar) * self.radius
    }

    /// Current pivot.
    #[must_use]
    pub const fn target(self) -> Vec3 {
        self.target
    }

    /// Current distance to the pivot.
    #[must_use]
    pub const fn radius(self) -> f32 {
        self.radius
    }

    /// Sets positive finite radius limits, clamping the current radius to fit.
    pub fn set_limits(&mut self, min: f32, max: f32) -> Result<(), CameraError> {
        if !min.is_finite() || !max.is_finite() || min <= 0.0 || max < min {
            return Err(CameraError::InvalidView);
        }
        *self = Self {
            min_radius: min,
            max_radius: max,
            radius: self.radius.clamp(min, max),
            ..*self
        }
        .validated()?;
        Ok(())
    }

    /// Limits the elevation in radians, clamping the current one to fit.
    pub fn set_pitch_limits(&mut self, min: f32, max: f32) -> Result<(), CameraError> {
        if min.is_nan() || max.is_nan() || min > max {
            return Err(CameraError::InvalidView);
        }
        self.min_pitch = min.clamp(-Self::PITCH_LIMIT, Self::PITCH_LIMIT);
        self.max_pitch = max.clamp(-Self::PITCH_LIMIT, Self::PITCH_LIMIT);
        self.orbit(0.0, 0.0)
    }

    /// Moves a share of the way towards `goal`, the short way around. The flag tells
    /// whether the two views are practically equal.
    pub(crate) fn towards(&self, goal: &Self, share: f32) -> (Self, bool) {
        let mut turn = (goal.yaw - self.yaw) % TAU;
        if turn.abs() > TAU / 2.0 {
            turn -= TAU.copysign(turn);
        }
        let rise = goal.pitch - self.pitch;
        // Equal zoom steps feel equal, so distances blend by ratio.
        let ratio = goal.radius / self.radius;
        let slide = goal.target - self.target;
        let resting = turn.abs().max(rise.abs()).max((ratio - 1.0).abs()) < 1e-5
            && slide.length() <= goal.radius * 1e-5;
        let next = Self {
            yaw: self.yaw + turn * share,
            pitch: self.pitch + rise * share,
            radius: self.radius * ratio.powf(share),
            target: self.target + slide * share,
            ..*goal
        };
        (next, resting)
    }

    /// Translates the pivot and eye over the ground, to the right and forward.
    pub fn pan_ground(&mut self, right: f32, forward: f32) -> Result<(), CameraError> {
        let (sine, cosine) = self.yaw.sin_cos();
        let target = self.target
            + Vec3::new(cosine, 0.0, -sine) * right
            + Vec3::new(-sine, 0.0, -cosine) * forward;
        *self = Self { target, ..*self }.validated()?;
        Ok(())
    }

    /// Applies angular deltas in radians, clamping pitch short of the poles.
    pub fn orbit(&mut self, yaw_delta: f32, pitch_delta: f32) -> Result<(), CameraError> {
        if !yaw_delta.is_finite() || !pitch_delta.is_finite() {
            return Err(CameraError::InvalidView);
        }
        let yaw = (self.yaw + yaw_delta % TAU) % TAU;
        let pitch = (self.pitch + pitch_delta).clamp(self.min_pitch, self.max_pitch);
        *self = Self {
            yaw,
            pitch,
            ..*self
        }
        .validated()?;
        Ok(())
    }

    /// Multiplies the eye-to-pivot distance by a positive factor. Values below
    /// one move closer. This does not change orthographic magnification.
    pub fn dolly(&mut self, factor: f32) -> Result<(), CameraError> {
        if !factor.is_finite() || factor <= 0.0 {
            return Err(CameraError::InvalidView);
        }
        let radius = (self.radius * factor).clamp(self.min_radius, self.max_radius);
        *self = Self { radius, ..*self }.validated()?;
        Ok(())
    }

    /// Translates the pivot and eye along the camera's right and up axes.
    pub fn pan(&mut self, right: f32, up: f32) -> Result<(), CameraError> {
        let forward = (self.target - self.eye())
            .try_normalize()
            .ok_or(CameraError::InvalidView)?;
        let side = forward
            .cross(Vec3::Y)
            .try_normalize()
            .ok_or(CameraError::InvalidView)?;
        let target = self.target + side * right + side.cross(forward) * up;
        *self = Self { target, ..*self }.validated()?;
        Ok(())
    }

    /// Updates a perspective camera without changing its projection.
    pub fn apply_to(self, camera: &mut PerspectiveCamera) -> Result<(), CameraError> {
        camera.set_view(self.eye(), self.target, Vec3::Y)
    }

    /// Updates an orthographic camera without changing its projection.
    pub fn apply_orthographic(self, camera: &mut OrthographicCamera) -> Result<(), CameraError> {
        camera.set_view(self.eye(), self.target, Vec3::Y)
    }
}

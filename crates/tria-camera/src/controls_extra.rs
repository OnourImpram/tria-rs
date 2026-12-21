//! First-person fly controls, deterministic camera shake, and AABB auto-framing.

use tria_geometry::Aabb;
use tria_math::Vec3;

use crate::{CameraError, PerspectiveCamera};

/// Free-flying 6-DOF camera controller using yaw/pitch Euler angles.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct FlyControls {
    /// Camera eye position in world space.
    pub position: Vec3,
    /// Yaw angle in radians around `+Y`.
    pub yaw: f32,
    /// Pitch angle in radians (clamped to `[-1.54, 1.54]`).
    pub pitch: f32,
    /// Movement speed in world units per second.
    pub move_speed: f32,
}

impl FlyControls {
    /// Creates a new fly controller looking toward `-Z`.
    #[must_use]
    pub const fn new(position: Vec3, move_speed: f32) -> Self {
        Self {
            position,
            yaw: 0.0,
            pitch: 0.0,
            move_speed,
        }
    }

    /// Unit forward look direction.
    #[must_use]
    pub fn forward(&self) -> Vec3 {
        let cp = self.pitch.cos();
        Vec3::new(self.yaw.sin() * cp, self.pitch.sin(), -self.yaw.cos() * cp)
            .try_normalize()
            .unwrap_or(-Vec3::Z)
    }

    /// Unit right direction perpendicular to forward and world `+Y`.
    #[must_use]
    pub fn right(&self) -> Vec3 {
        self.forward()
            .cross(Vec3::Y)
            .try_normalize()
            .unwrap_or(Vec3::X)
    }

    /// Rotates look direction by `(delta_yaw, delta_pitch)` in radians.
    pub fn rotate(&mut self, delta_yaw: f32, delta_pitch: f32) {
        if delta_yaw.is_finite() {
            self.yaw += delta_yaw;
        }
        if delta_pitch.is_finite() {
            self.pitch = (self.pitch + delta_pitch).clamp(-1.54, 1.54);
        }
    }

    /// Translates along local `(forward, right, up)` axes scaled by `move_speed * dt`.
    pub fn translate_local(
        &mut self,
        forward_input: f32,
        right_input: f32,
        up_input: f32,
        dt: f32,
    ) {
        if !dt.is_finite() || dt <= 0.0 {
            return;
        }
        let step = self.move_speed * dt;
        self.position += self.forward() * (forward_input * step)
            + self.right() * (right_input * step)
            + Vec3::Y * (up_input * step);
    }

    /// Applies the current pose to a [`PerspectiveCamera`].
    pub fn apply_to(&self, camera: &mut PerspectiveCamera) -> Result<(), CameraError> {
        let target = self.position + self.forward();
        camera.set_view(self.position, target, Vec3::Y)
    }
}

/// Trauma-based procedural camera shake with smooth exponential decay.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CameraShake {
    /// Current trauma intensity in `[0.0, 1.0]`.
    pub trauma: f32,
    /// Decay rate per second.
    pub decay: f32,
    /// Maximum positional offset in world units.
    pub max_offset: f32,
    /// Internal phase clock.
    clock: f32,
}

impl CameraShake {
    /// Creates an idle camera shake controller.
    #[must_use]
    pub const fn new(max_offset: f32, decay: f32) -> Self {
        Self {
            trauma: 0.0,
            decay,
            max_offset,
            clock: 0.0,
        }
    }

    /// Adds trauma impulse, clamped to `[0.0, 1.0]`.
    pub fn add_trauma(&mut self, amount: f32) {
        if amount.is_finite() && amount > 0.0 {
            self.trauma = (self.trauma + amount).clamp(0.0, 1.0);
        }
    }

    /// Advances decay and returns the deterministic world-space jitter offset.
    pub fn step(&mut self, dt: f32) -> Vec3 {
        if !dt.is_finite() || dt <= 0.0 || self.trauma <= 0.0 {
            return Vec3::ZERO;
        }
        self.clock += dt * 37.0;
        let shake = self.trauma * self.trauma * self.max_offset;
        let offset = Vec3::new(
            (self.clock * 1.13).sin() * shake,
            (self.clock * 1.71).cos() * shake,
            (self.clock * 2.29).sin() * shake * 0.5,
        );
        self.trauma = (self.trauma - self.decay * dt).max(0.0);
        offset
    }
}

/// High-level camera rig combining a [`PerspectiveCamera`] with auto-framing and shake.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct CameraRig {
    /// Underlying perspective camera.
    pub camera: PerspectiveCamera,
    /// Procedural shake state.
    pub shake: CameraShake,
}

impl CameraRig {
    /// Wraps a [`PerspectiveCamera`] into a rig.
    #[must_use]
    pub const fn new(camera: PerspectiveCamera) -> Self {
        Self {
            camera,
            shake: CameraShake::new(0.15, 1.8),
        }
    }

    /// Repositions the camera along `view_direction` (from target toward eye) so the
    /// entire `bounds` AABB fits comfortably inside the vertical and horizontal frustum.
    pub fn frame_aabb(
        &mut self,
        bounds: Aabb,
        view_direction: Vec3,
        padding: f32,
    ) -> Result<(), CameraError> {
        let dir = view_direction
            .try_normalize()
            .ok_or(CameraError::InvalidView)?;
        let pad = if padding.is_finite() && padding > 0.0 {
            padding
        } else {
            1.2
        };
        let center = bounds.center();
        let radius = bounds.half_extents().length().max(1e-3);
        let half_fov_y = self.camera.fov_y() * 0.5;
        let half_fov_x = (half_fov_y.tan() * self.camera.aspect()).atan();
        let min_half_fov = half_fov_y.min(half_fov_x).max(0.05);
        let distance = (radius / min_half_fov.sin()) * pad;
        let eye = center + dir * distance;
        let up = if dir.y.abs() > 0.98 { Vec3::Z } else { Vec3::Y };
        self.camera.set_view(eye, center, up)
    }

    /// Steps camera shake and returns a temporarily jittered copy of the camera.
    pub fn stepped_camera(&mut self, dt: f32) -> PerspectiveCamera {
        let jitter = self.shake.step(dt);
        if jitter == Vec3::ZERO {
            return self.camera;
        }
        let mut out = self.camera;
        let _ = out.set_view(
            self.camera.eye() + jitter,
            self.camera.target() + jitter * 0.5,
            self.camera.up(),
        );
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn frames_aabb_with_all_corners_in_front_of_camera() {
        let cam = PerspectiveCamera::new(
            Vec3::new(0.0, 0.0, 5.0),
            Vec3::ZERO,
            Vec3::Y,
            1.0,
            16.0 / 9.0,
            0.1,
            500.0,
        )
        .unwrap();
        let mut rig = CameraRig::new(cam);
        let bounds = Aabb::new(Vec3::new(-2.0, -1.0, -3.0), Vec3::new(4.0, 5.0, 1.0)).unwrap();
        rig.frame_aabb(bounds, Vec3::new(1.0, 0.6, 1.2), 1.25)
            .unwrap();

        let vp = rig.camera.view_projection_matrix().unwrap();
        let c = vp.transform_point(bounds.center()).unwrap();
        assert!(c.x.abs() < 1e-4 && c.y.abs() < 1e-4);
        assert!(c.z > 0.0 && c.z < 1.0);
    }

    #[test]
    fn fly_controls_and_shake_work() {
        let mut fly = FlyControls::new(Vec3::new(0.0, 2.0, 5.0), 10.0);
        fly.rotate(0.2, -0.1);
        fly.translate_local(1.0, 0.0, 0.0, 0.5);
        assert!(fly.position.z < 5.0);

        let mut shake = CameraShake::new(0.2, 1.0);
        shake.add_trauma(0.8);
        let j = shake.step(0.016);
        assert!(j.length() > 0.0);
    }
}

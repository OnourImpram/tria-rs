//! First-person fly controls, deterministic camera shake, and AABB auto-framing.

use tria_geometry::Aabb;
use tria_math::{Mat4, Vec3};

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

    /// Frames an AABB using the current perspective projection and clipping
    /// distances, or leaves the entire rig unchanged.
    ///
    /// The target is the represented bounds center and the eye is positioned
    /// along `view_direction` (from target toward eye). Finite `padding` must
    /// be at least one: each projected corner must satisfy
    /// `abs(x_ndc), abs(y_ndc) <= 1 / padding` and the closed near/far depth
    /// bounds. A fit stays close to the nearest feasible distance, with a
    /// small inward numerical margin when there is room for it.
    ///
    /// Invalid padding or an empty feasible distance interval returns
    /// [`CameraError::InvalidProjection`]. An invalid direction or a
    /// finite fit that cannot be reliably represented by the actual camera
    /// returns [`CameraError::InvalidView`]. A mathematical fit near a
    /// floating-point boundary need not succeed. Projection parameters,
    /// shake and the legacy [`Self::frame_aabb`] behavior are unchanged.
    /// This is geometric perspective framing, not pixel visibility or an
    /// automatic near/far adjustment.
    pub fn frame_aabb_checked(
        &mut self,
        bounds: Aabb,
        view_direction: Vec3,
        padding: f32,
    ) -> Result<(), CameraError> {
        if !padding.is_finite() || padding < 1.0 {
            return Err(CameraError::InvalidProjection);
        }
        let backward = fit_unit(fit_wide(view_direction)).ok_or(CameraError::InvalidView)?;
        let up = if backward[1].abs() > 0.98 {
            Vec3::Z
        } else {
            Vec3::Y
        };
        let forward = backward.map(|v| -v);
        let right =
            fit_unit(fit_cross(forward, fit_wide(up))).ok_or(CameraError::InvalidView)?;
        let vertical = fit_cross(right, forward);

        // Work relative to the represented target so subtraction, the
        // camera basis and the corner bounds do not first narrow to f32.
        let center = bounds.center();
        let target = fit_wide(center);
        let min = bounds.min().to_array();
        let max = bounds.max().to_array();
        let corners: [Vec3; 8] = std::array::from_fn(|i| {
            Vec3::from_array(std::array::from_fn(|axis| {
                if i & (1 << axis) == 0 {
                    min[axis]
                } else {
                    max[axis]
                }
            }))
        });
        let projection = self.camera.projection_matrix()?;
        let fx = f64::from(projection.elements[0]);
        let fy = f64::from(projection.elements[5]);
        if !(fx.is_finite() && fy.is_finite() && fx > 0.0 && fy > 0.0) {
            return Err(CameraError::InvalidProjection);
        }
        let [near, far] = self.camera.clip_distances().map(f64::from);
        let pad = f64::from(padding);
        let mut lower = f64::NEG_INFINITY;
        let mut upper = f64::INFINITY;
        for corner in corners {
            let relative = fit_sub(fit_wide(corner), target);
            let z = fit_dot(relative, backward);
            // At eye distance d, this corner has forward depth d-z.
            // Its horizontal, vertical and near constraints are lower
            // bounds on d; the far constraint is an upper bound.
            let x = pad * fx * fit_dot(relative, right).abs();
            let y = pad * fy * fit_dot(relative, vertical).abs();
            lower = lower.max(z + near.max(x).max(y));
            upper = upper.min(z + far);
        }
        if !(lower.is_finite() && upper.is_finite() && lower > 0.0 && lower <= upper) {
            return Err(CameraError::InvalidProjection);
        }

        // Select close to the limiting corner, not the midpoint of
        // a potentially enormous clipping interval. This margin only
        // chooses the eye; no clip comparison is relaxed.
        let margin = 64.0 * f64::from(f32::EPSILON) * lower;
        let distance = lower + margin.min((upper - lower) * 0.5);
        let eye = Vec3::from_array(std::array::from_fn(|i| {
            (target[i] + backward[i] * distance) as f32
        }));
        let actual_backward =
            fit_unit(fit_sub(fit_wide(eye), target)).ok_or(CameraError::InvalidView)?;
        if actual_backward
            .into_iter()
            .zip(backward)
            .any(|(actual, wanted)| (actual - wanted).abs() > 16.0 * f64::from(f32::EPSILON))
        {
            return Err(CameraError::InvalidView);
        }

        // Certify the actual f32 pose and represented view/projection, not
        // just the analytic interval. A rounded eye/matrix can lose a
        // world-space separation. Test all six closed homogeneous clip
        // planes and the explicit view depths, both in the real f32
        // matrix path and with widened row evaluation.
        let mut candidate = self.camera;
        candidate.set_view(eye, center, up)?;
        let view = candidate.view_matrix()?;
        let vp = candidate.view_projection_matrix()?;
        for corner in corners {
            let h = [corner.x, corner.y, corner.z, 1.0];
            let clip = vp.transform_vec4(h).map(f64::from);
            let depth = -f64::from(view.transform_vec4(h)[2]);
            if !fit_corner_inside(clip, depth, pad, near, far)
                || !fit_corner_certified(vp, view, h, pad, near, far)
            {
                return Err(CameraError::InvalidView);
            }
        }
        self.camera = candidate;
        Ok(())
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

// Private widened camera-fit arithmetic. The old framing path stays f32.
type FitVec = [f64; 3];

fn fit_wide(v: Vec3) -> FitVec {
    v.to_array().map(f64::from)
}

fn fit_sub(a: FitVec, b: FitVec) -> FitVec {
    std::array::from_fn(|i| a[i] - b[i])
}

fn fit_dot(a: FitVec, b: FitVec) -> f64 {
    a.into_iter().zip(b).map(|(a, b)| a * b).sum()
}

fn fit_cross(a: FitVec, b: FitVec) -> FitVec {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}

fn fit_unit(v: FitVec) -> Option<FitVec> {
    let length = fit_dot(v, v).sqrt();
    (length.is_finite() && length > 0.0).then(|| v.map(|x| x / length))
}

fn fit_transform(matrix: Mat4, p: [f32; 4]) -> [(f64, f64); 4] {
    let h = p.map(f64::from);
    std::array::from_fn(|row| {
        let terms: [f64; 4] =
            std::array::from_fn(|col| f64::from(matrix.elements[col * 4 + row]) * h[col]);
        // Promoted f32 products are exact in f64. Bound the row sum's
        // rounding by a conservative multiple of its absolute-term sum.
        // At large translations, a rounded-away separation cannot become
        // an admitted boundary merely because both paths round alike.
        let value = terms.into_iter().sum();
        let uncertainty = 8.0 * f64::EPSILON * terms.into_iter().map(f64::abs).sum::<f64>();
        (value, uncertainty)
    })
}

fn fit_corner_certified(
    vp: Mat4,
    view: Mat4,
    corner: [f32; 4],
    pad: f64,
    near: f64,
    far: f64,
) -> bool {
    let [(x, ex), (y, ey), (z, ez), (w, ew)] = fit_transform(vp, corner);
    let (view_z, error_depth) = fit_transform(view, corner)[2];
    let depth = -view_z;
    let lower_w = (w - ew).next_down();
    let upper_xy = |v: f64, e: f64| ((v.abs() + e).next_up() * pad).next_up();
    // Strict inward uncertainty intervals, never an expanded frustum.
    // Even a mathematically feasible boundary may be unrepresentable.
    lower_w.is_finite()
        && lower_w > 0.0
        && upper_xy(x, ex) <= lower_w
        && upper_xy(y, ey) <= lower_w
        && (z - ez).next_down() >= 0.0
        && (z + ez).next_up() <= lower_w
        && (depth - error_depth).next_down() >= near
        && (depth + error_depth).next_up() <= far
}

fn fit_corner_inside(clip: [f64; 4], depth: f64, pad: f64, near: f64, far: f64) -> bool {
    let [x, y, z, w] = clip;
    clip.into_iter().all(f64::is_finite)
        && depth.is_finite()
        && w > 0.0
        && x.abs() * pad <= w
        && y.abs() * pad <= w
        && z >= 0.0
        && z <= w
        && depth >= near
        && depth <= far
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

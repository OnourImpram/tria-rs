//! Camera controls driven by mouse, touch or pen movement in pixels.
use core::f32::consts::{PI, TAU};

use tria_math::{Quat, Vec3};

use crate::{CameraError, OrbitControls, PerspectiveCamera};

/// What a pan gesture does.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum PanMode {
    /// Slides in the image plane, for looking at an object.
    #[default]
    Screen,
    /// Slides along the ground, for maps and level editors.
    Ground,
}

/// Orbit controls with inertia, zoom towards the cursor, limits and auto-rotation.
///
/// Feed pixel movements as they come and call [`Self::update`] once per frame.
///
/// ```
/// use tria_camera::{PerspectiveCamera, PointerControls};
/// use tria_math::Vec3;
/// let mut camera =
///     PerspectiveCamera::new(Vec3::Z * 5.0, Vec3::ZERO, Vec3::Y, 0.9, 1.6, 0.1, 100.0).unwrap();
/// let mut controls = PointerControls::new(&camera).unwrap();
/// controls.rotate(200.0, 0.0, 800.0).unwrap(); // dragged 200 pixels to the right
/// while controls.update(1.0 / 60.0, &mut camera).unwrap() {} // until it comes to rest
/// assert!((camera.eye() - Vec3::X * -5.0).length() < 0.01);
/// ```
#[derive(Clone, Debug, PartialEq)]
pub struct PointerControls {
    goal: OrbitControls,
    current: OrbitControls,
    /// Seconds until about two thirds of a movement is done. 0 follows at once.
    pub smoothing: f32,
    /// Turns per second around the target while nobody touches the controls.
    pub auto_rotate: f32,
    /// What [`Self::pan`] does.
    pub pan_mode: PanMode,
}

impl PointerControls {
    /// Starts from the view of `camera`, which must not look straight up or down.
    pub fn new(camera: &PerspectiveCamera) -> Result<Self, CameraError> {
        let start = OrbitControls::new(camera.eye(), camera.target())?;
        Ok(Self {
            goal: start,
            current: start,
            smoothing: 0.08,
            auto_rotate: 0.0,
            pan_mode: PanMode::Screen,
        })
    }

    /// Smallest and largest distance to the target.
    pub fn set_distance_limits(&mut self, min: f32, max: f32) -> Result<(), CameraError> {
        self.goal.set_limits(min, max)?;
        self.current.set_limits(min, max)
    }

    /// Lowest and highest elevation in radians. A minimum above 0 keeps the camera over
    /// the ground.
    pub fn set_elevation_limits(&mut self, min: f32, max: f32) -> Result<(), CameraError> {
        self.goal.set_pitch_limits(min, max)?;
        self.current.set_pitch_limits(min, max)
    }

    /// Point the camera turns around once it is at rest.
    #[must_use]
    pub const fn target(&self) -> Vec3 {
        self.goal.target()
    }

    /// Turns the view by a pointer movement. Dragging across the full `height` of the view
    /// turns it once around.
    pub fn rotate(&mut self, dx: f32, dy: f32, height: f32) -> Result<(), CameraError> {
        let turn = TAU / positive(height)?;
        self.goal.orbit(-dx * turn, dy * turn)
    }

    /// Moves the target so that it stays under the pointer.
    pub fn pan(
        &mut self,
        dx: f32,
        dy: f32,
        height: f32,
        camera: &PerspectiveCamera,
    ) -> Result<(), CameraError> {
        let visible = 2.0 * self.goal.radius() * (camera.fov_y() * 0.5).tan();
        let scale = visible / positive(height)?;
        match self.pan_mode {
            PanMode::Screen => self.goal.pan(-dx * scale, dy * scale),
            PanMode::Ground => self.goal.pan_ground(-dx * scale, dy * scale),
        }
    }

    /// Zooms by a factor, below 1 for closer. The point under the cursor stays in place.
    ///
    /// `cursor` is in normalized device coordinates, see [`crate::screen_to_ndc`]. Pass
    /// `[0.0, 0.0]` to zoom towards the target. A mouse wheel step is usually 0.95.
    pub fn zoom(
        &mut self,
        factor: f32,
        cursor: [f32; 2],
        camera: &PerspectiveCamera,
    ) -> Result<(), CameraError> {
        let before = self.goal.radius();
        let mut next = self.goal;
        next.dolly(factor)?;
        let half = (camera.fov_y() * 0.5).tan() * (before - next.radius());
        next.pan(cursor[0] * half * camera.aspect(), cursor[1] * half)?;
        self.goal = next;
        Ok(())
    }

    /// Advances by `dt` seconds and moves `camera`. Returns whether it still moves, so an
    /// application can stop drawing when the answer is `false`.
    pub fn update(&mut self, dt: f32, camera: &mut PerspectiveCamera) -> Result<bool, CameraError> {
        if !dt.is_finite() || dt < 0.0 {
            return Err(CameraError::InvalidView);
        }
        if self.auto_rotate != 0.0 {
            self.goal.orbit(self.auto_rotate * TAU * dt, 0.0)?;
        }
        let share = if self.smoothing > 0.0 {
            1.0 - (-dt / self.smoothing).exp()
        } else {
            1.0
        };
        let (next, resting) = self.current.towards(&self.goal, share);
        self.current = if resting { self.goal } else { next };
        self.current.apply_to(camera)?;
        Ok(!resting || self.auto_rotate != 0.0)
    }
}

fn positive(value: f32) -> Result<f32, CameraError> {
    if value.is_finite() && value > 0.0 {
        Ok(value)
    } else {
        Err(CameraError::InvalidView)
    }
}

/// Free rotation in every direction without a fixed up axis, for looking at parts and
/// molecules.
///
/// ```
/// use tria_camera::{PerspectiveCamera, TrackballControls};
/// use tria_math::Vec3;
/// let mut camera =
///     PerspectiveCamera::new(Vec3::Z * 5.0, Vec3::ZERO, Vec3::Y, 0.9, 1.0, 0.1, 100.0).unwrap();
/// // Half a view height over the top turns the view upside down, which orbiting cannot do.
/// TrackballControls::default().rotate(0.0, 400.0, 800.0, &mut camera).unwrap();
/// assert!(camera.up().y < -0.99 && camera.eye().z < -4.99);
/// ```
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct TrackballControls {
    /// Radians per dragged view height.
    pub speed: f32,
}

impl Default for TrackballControls {
    fn default() -> Self {
        Self { speed: TAU }
    }
}

impl TrackballControls {
    /// Turns `camera` around its target by a pointer movement in pixels.
    pub fn rotate(
        &self,
        dx: f32,
        dy: f32,
        height: f32,
        camera: &mut PerspectiveCamera,
    ) -> Result<(), CameraError> {
        let angle = dx.hypot(dy) / positive(height)? * self.speed;
        if angle == 0.0 {
            return Ok(());
        }
        let offset = camera.eye() - camera.target();
        let back = offset.try_normalize().ok_or(CameraError::InvalidView)?;
        let right = camera.up().cross(back);
        let right = right.try_normalize().ok_or(CameraError::InvalidView)?;
        let up = back.cross(right);
        let axis = right * -dy + up * -dx;
        let turn = Quat::from_axis_angle(axis, angle % (2.0 * PI))
            .and_then(tria_math::Mat4::from_quat)
            .ok_or(CameraError::InvalidView)?;
        let eye = camera.target() + turn.transform_vector(offset);
        camera.set_view(eye, camera.target(), turn.transform_vector(up))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn camera(eye: Vec3) -> PerspectiveCamera {
        PerspectiveCamera::new(eye, Vec3::ZERO, Vec3::Y, 0.9, 1.6, 0.1, 1000.0).unwrap()
    }

    fn settle(controls: &mut PointerControls, camera: &mut PerspectiveCamera) -> u32 {
        (1..10_000)
            .find(|_| !controls.update(1.0 / 60.0, camera).unwrap())
            .unwrap()
    }

    /// World point under a cursor on the plane through `target` that faces the camera.
    fn under(camera: &PerspectiveCamera, [x, y]: [f32; 2], plane: Vec3, normal: Vec3) -> Vec3 {
        let ray = camera.ray_from_ndc(x, y).unwrap();
        let t = (plane - ray.origin()).dot(normal) / ray.direction().dot(normal);
        ray.at(t)
    }

    #[test]
    fn dragging_and_zooming_keep_the_point_under_the_cursor() {
        let mut view = camera(Vec3::new(3.0, 4.0, 5.0));
        let mut controls = PointerControls::new(&view).unwrap();
        let facing = view.eye().try_normalize().unwrap();
        let before = under(&view, [0.4, -0.3], Vec3::ZERO, facing);
        controls.zoom(0.5, [0.4, -0.3], &view).unwrap();
        assert!(settle(&mut controls, &mut view) > 5, "movement is smooth");
        assert!((under(&view, [0.4, -0.3], Vec3::ZERO, facing) - before).length() < 1e-3);
        assert!(((view.eye() - view.target()).length() - 50.0_f32.sqrt() / 2.0).abs() < 1e-3);

        // 80 of 800 pixels are 0.2 of the height in device coordinates.
        controls.pan(0.0, -80.0, 800.0, &view).unwrap();
        settle(&mut controls, &mut view);
        assert!((under(&view, [0.4, -0.1], Vec3::ZERO, facing) - before).length() < 1e-3);
    }

    #[test]
    fn ground_mode_keeps_the_height_and_limits_hold() {
        let mut view = camera(Vec3::new(0.0, 5.0, 5.0));
        let mut controls = PointerControls::new(&view).unwrap();
        controls.pan_mode = PanMode::Ground;
        controls.pan(35.0, 90.0, 600.0, &view).unwrap();
        settle(&mut controls, &mut view);
        assert!(view.target().y.abs() < 1e-6 && (view.eye().y - 5.0).abs() < 1e-4);
        assert!(view.target().z < -0.1 && view.target().x < -0.1);

        controls.set_elevation_limits(0.1, 1.2).unwrap();
        controls.set_distance_limits(2.0, 8.0).unwrap();
        controls.rotate(0.0, -5000.0, 600.0).unwrap();
        controls.zoom(100.0, [0.0; 2], &view).unwrap();
        settle(&mut controls, &mut view);
        let offset = view.eye() - view.target();
        assert!((offset.length() - 8.0).abs() < 1e-3);
        assert!(((offset.y / 8.0).asin() - 0.1).abs() < 1e-3);
        assert!(controls.set_elevation_limits(1.0, 0.5).is_err());
    }

    #[test]
    fn inertia_does_not_depend_on_the_frame_rate() {
        let run = |steps: u32| {
            let mut view = camera(Vec3::Z * 5.0);
            let mut controls = PointerControls::new(&view).unwrap();
            controls.rotate(100.0, 40.0, 800.0).unwrap();
            for _ in 0..steps {
                controls.update(0.1 / steps as f32, &mut view).unwrap();
            }
            view.eye()
        };
        assert!((run(3) - run(24)).length() < 1e-3);
    }

    #[test]
    fn auto_rotation_turns_once_in_its_period() {
        let mut view = camera(Vec3::new(0.0, 1.0, 5.0));
        let mut controls = PointerControls::new(&view).unwrap();
        (controls.auto_rotate, controls.smoothing) = (0.25, 0.0);
        for _ in 0..400 {
            assert!(controls.update(0.01, &mut view).unwrap());
        }
        assert!((view.eye() - Vec3::new(0.0, 1.0, 5.0)).length() < 1e-2);
    }

    #[test]
    fn trackball_keeps_distance_and_returns() {
        let mut view = camera(Vec3::new(1.0, 2.0, 3.0));
        let start = view;
        let ball = TrackballControls::default();
        ball.rotate(70.0, 30.0, 500.0, &mut view).unwrap();
        assert!((view.eye().length() - start.eye().length()).abs() < 1e-4);
        ball.rotate(-70.0, -30.0, 500.0, &mut view).unwrap();
        assert!((view.eye() - start.eye()).length() < 1e-4);
    }
}

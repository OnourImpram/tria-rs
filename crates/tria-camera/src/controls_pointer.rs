//! Camera controls driven by mouse, touch or pen movement in pixels.
use core::f32::consts::{PI, TAU};

use tria_math::{Quat, Vec3};

use crate::{CameraError, OrbitControls, PerspectiveCamera, controls::Lag};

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
    lag: Lag,
    /// Seconds until about two thirds of a movement is done. 0 follows at once.
    pub smoothing: f32,
    /// Turns per second around the target while nobody touches the controls.
    pub auto_rotate: f32,
    /// What [`Self::pan`] does.
    pub pan_mode: PanMode,
}

impl PointerControls {
    /// Starts from a +Y-up view, which must not look straight up or down.
    /// A rolled or differently oriented camera needs another control type.
    pub fn new(camera: &PerspectiveCamera) -> Result<Self, CameraError> {
        require_y_up(camera)?;
        let start = OrbitControls::new(camera.eye(), camera.target())?;
        Ok(Self {
            goal: start,
            lag: Lag::default(),
            smoothing: 0.08,
            auto_rotate: 0.0,
            pan_mode: PanMode::Screen,
        })
    }

    /// Smallest and largest distance to the target.
    pub fn set_distance_limits(&mut self, min: f32, max: f32) -> Result<(), CameraError> {
        self.limit(|view| view.set_limits(min, max))
    }

    /// Lowest and highest elevation in radians. A minimum above 0 keeps the camera over
    /// the ground.
    pub fn set_elevation_limits(&mut self, min: f32, max: f32) -> Result<(), CameraError> {
        self.limit(|view| view.set_pitch_limits(min, max))
    }

    /// Applies a limit to the view on screen as well, not only to where it is going.
    fn limit(
        &mut self,
        set: impl Fn(&mut OrbitControls) -> Result<(), CameraError>,
    ) -> Result<(), CameraError> {
        let (mut goal, mut shown) = (self.goal, self.goal.lagging(&self.lag));
        set(&mut goal)?;
        set(&mut shown)?;
        self.lag = goal.lag_of(&shown);
        self.goal = goal;
        Ok(())
    }

    /// Changes where the view is going. What is on screen stays and follows later.
    fn change(
        &mut self,
        edit: impl FnOnce(&mut OrbitControls) -> Result<(), CameraError>,
    ) -> Result<(), CameraError> {
        let mut goal = self.goal;
        edit(&mut goal)?;
        self.lag = self.lag.plus(goal.lag_of(&self.goal));
        self.goal = goal;
        Ok(())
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
        self.change(|goal| goal.orbit(-dx * turn, dy * turn))
    }

    /// Moves the target so that it stays under a pointer that drags it by `dx` and `dy` pixels.
    ///
    /// The ground in [`PanMode::Ground`] looks smaller farther away, so use [`Self::pan_to`] to
    /// hold any other point of it. Near the horizon it lags behind the pointer.
    pub fn pan(
        &mut self,
        dx: f32,
        dy: f32,
        height: f32,
        camera: &PerspectiveCamera,
    ) -> Result<(), CameraError> {
        let scale = 2.0 / positive(height)?;
        self.pan_to(
            [0.0; 2],
            [dx * scale / camera.aspect(), -dy * scale],
            camera,
        )
    }

    /// Moves the point under the cursor `from` to the cursor `to`, both in normalized device
    /// coordinates, see [`crate::screen_to_ndc`]. The point lies on the plane through the
    /// target that faces the camera, or on the ground in [`PanMode::Ground`].
    ///
    /// Call it for every pointer movement with the last and the new position, and the point
    /// where the drag began stays under the pointer.
    pub fn pan_to(
        &mut self,
        from: [f32; 2],
        to: [f32; 2],
        camera: &PerspectiveCamera,
    ) -> Result<(), CameraError> {
        require_y_up(camera)?;
        let [from, to] = [from, to].map(|cursor| slopes(cursor, camera));
        let mode = self.pan_mode;
        self.change(|goal| match mode {
            PanMode::Screen => {
                let step = |axis: usize| (from[axis] - to[axis]) * goal.radius();
                goal.pan(step(0), step(1))
            }
            PanMode::Ground => {
                let [from, to] = [from, to].map(|ray| goal.ground_point(ray));
                goal.pan_ground(from[0] - to[0], from[1] - to[1])
            }
        })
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
        require_y_up(camera)?;
        let ray = slopes(cursor, camera);
        let mode = self.pan_mode;
        self.change(|goal| {
            let before = *goal;
            goal.dolly(factor)?;
            match mode {
                PanMode::Screen => {
                    let closer = before.radius() - goal.radius();
                    goal.pan(ray[0] * closer, ray[1] * closer)
                }
                // Slides over the ground, so the target does not leave it.
                PanMode::Ground => {
                    let [old, new] = [before, *goal].map(|view| view.ground_point(ray));
                    goal.pan_ground(old[0] - new[0], old[1] - new[1])
                }
            }
        })
    }

    /// Advances by `dt` seconds and moves `camera`. Returns whether it still moves, so an
    /// application can stop drawing when the answer is `false`.
    pub fn update(&mut self, dt: f32, camera: &mut PerspectiveCamera) -> Result<bool, CameraError> {
        require_y_up(camera)?;
        if !dt.is_finite() || dt < 0.0 {
            return Err(CameraError::InvalidView);
        }
        if self.auto_rotate != 0.0 {
            let turn = self.auto_rotate * TAU * dt;
            self.change(|goal| goal.orbit(turn, 0.0))?;
        }
        let moving = !self.lag.is_resting(self.goal.radius());
        self.lag = if moving {
            self.lag.scaled(remaining(dt, self.smoothing))
        } else {
            Lag::default()
        };
        self.goal.lagging(&self.lag).apply_to(camera)?;
        Ok(moving || self.auto_rotate != 0.0)
    }
}

// The orbit's angular and pan coordinates use the world Y axis. Never
// silently replace a rolled camera's authored up direction when applying it.
fn require_y_up(camera: &PerspectiveCamera) -> Result<(), CameraError> {
    if camera.up().try_normalize() == Some(Vec3::Y) {
        Ok(())
    } else {
        Err(CameraError::InvalidView)
    }
}

/// Share of a movement that is left after `dt` seconds.
pub(crate) fn remaining(dt: f32, smoothing: f32) -> f32 {
    if smoothing > 0.0 {
        (-dt / smoothing).exp()
    } else {
        0.0
    }
}

/// Slopes to the right and up of the view ray through a cursor.
pub(crate) fn slopes([x, y]: [f32; 2], camera: &PerspectiveCamera) -> [f32; 2] {
    let half = (camera.fov_y() * 0.5).tan();
    [x * half * camera.aspect(), y * half]
}

pub(crate) fn positive(value: f32) -> Result<f32, CameraError> {
    if value.is_finite() && value > 0.0 {
        Ok(value)
    } else {
        Err(CameraError::InvalidView)
    }
}

/// Free rotation in every direction without a fixed up axis, for looking at parts and
/// molecules. [`crate::ArcballControls`] adds panning, zoom, roll and inertia.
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
    fn it_comes_to_rest_anywhere_at_any_frame_rate() {
        for place in [0.0, 10.0, 1e3, 1e5, -1e6] {
            let mut times = Vec::new();
            for rate in [24.0, 60.0, 144.0, 1000.0, 10_000.0] {
                let target = Vec3::new(place, 0.3, place);
                let eye = target + Vec3::new(3.0, 2.0, 4.0);
                let mut view =
                    PerspectiveCamera::new(eye, target, Vec3::Y, 0.9, 1.6, 0.1, 1e4).unwrap();
                let mut controls = PointerControls::new(&view).unwrap();
                controls.rotate(170.0, 40.0, 800.0).unwrap();
                controls.pan(37.0, -21.0, 800.0, &view).unwrap();
                controls.zoom(0.8, [0.3, 0.1], &view).unwrap();
                let frames = (1..30_000)
                    .find(|_| !controls.update(1.0 / rate, &mut view).unwrap())
                    .unwrap_or_else(|| panic!("still moves at {place} with {rate} frames"));
                times.push(frames as f32 / rate);
                assert_eq!(view.target(), controls.target());
                assert!(!controls.update(1.0 / rate, &mut view).unwrap());
            }
            // About one second everywhere, but for the length of a frame.
            for time in &times {
                assert!((time - times[4]).abs() < 0.06, "{place}: {times:?}");
            }
        }
    }

    #[test]
    fn ground_panning_keeps_the_point_under_the_pointer() {
        for degrees in [80.0_f32, 45.0, 20.0, 10.0, -30.0] {
            let (sine, cosine) = degrees.to_radians().sin_cos();
            for [dx, dy] in [[0.0, 80.0], [0.0, -80.0], [120.0, 60.0], [-90.0, -50.0]] {
                let mut view = camera(Vec3::new(0.6 * cosine, sine, 0.8 * cosine) * 7.0);
                let mut controls = PointerControls::new(&view).unwrap();
                controls.pan_mode = PanMode::Ground;
                controls.smoothing = 0.0;
                controls.pan(dx, dy, 800.0, &view).unwrap();
                controls.update(0.1, &mut view).unwrap();
                let matrix = view.view_projection_matrix().unwrap();
                let seen = matrix.transform_point(Vec3::ZERO).unwrap();
                let moved = [seen.x * 400.0 * view.aspect(), -seen.y * 400.0];
                let error = (moved[0] - dx).hypot(moved[1] - dy);
                assert!(error < 0.1, "{degrees}: {moved:?} for {:?}", [dx, dy]);
                assert_eq!(view.target().y, 0.0);

                // The same for a point that is not the target, in small steps.
                let start = [0.2, -0.3];
                let held = under(&view, start, view.target(), Vec3::Y);
                let end = [start[0] + dx / 640.0, start[1] - dy / 400.0];
                let at = |i: u32| {
                    let t = i as f32 / 40.0;
                    [0, 1].map(|k| start[k] + (end[k] - start[k]) * t)
                };
                for i in 0..40 {
                    controls.pan_to(at(i), at(i + 1), &view).unwrap();
                    controls.update(0.1, &mut view).unwrap();
                }
                let now = under(&view, end, view.target(), Vec3::Y);
                assert!((now - held).length() < 0.02, "{degrees}: {held:?} {now:?}");
            }
        }
        // Up to the horizon and beyond it the step stays finite.
        let mut view = camera(Vec3::new(0.0, 0.2, 7.0));
        let mut controls = PointerControls::new(&view).unwrap();
        controls.pan_mode = PanMode::Ground;
        controls.pan(0.0, -400.0, 800.0, &view).unwrap();
        settle(&mut controls, &mut view);
        assert!(view.target().length() < 100.0, "{:?}", view.target());
    }

    #[test]
    fn zooming_over_the_ground_stays_on_it() {
        let mut view = camera(Vec3::new(2.0, 3.0, 5.0));
        let mut controls = PointerControls::new(&view).unwrap();
        (controls.pan_mode, controls.smoothing) = (PanMode::Ground, 0.0);
        let before = under(&view, [0.5, -0.4], Vec3::ZERO, Vec3::Y);
        controls.zoom(0.6, [0.5, -0.4], &view).unwrap();
        controls.update(0.1, &mut view).unwrap();
        assert_eq!(view.target().y, 0.0);
        assert!((under(&view, [0.5, -0.4], Vec3::ZERO, Vec3::Y) - before).length() < 1e-3);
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

#[cfg(test)]
#[test]
fn y_up_pointer_controls_do_not_erase_a_rolled_camera() {
    let normal =
        PerspectiveCamera::new(Vec3::Z * 4.0, Vec3::ZERO, Vec3::Y, 0.9, 1.0, 0.1, 100.0).unwrap();
    let mut rolled =
        PerspectiveCamera::new(Vec3::Z * 4.0, Vec3::ZERO, Vec3::X, 0.9, 1.0, 0.1, 100.0).unwrap();
    assert!(PointerControls::new(&rolled).is_err());
    let mut controls = PointerControls::new(&normal).unwrap();
    controls.rotate(10.0, 0.0, 100.0).unwrap();
    let old = controls.clone();
    let camera = rolled;
    assert!(controls.update(0., &mut rolled).is_err());
    assert!(controls.pan_to([0., 0.], [0.1, 0.2], &rolled).is_err());
    assert!(controls.zoom(0.9, [0., 0.], &rolled).is_err());
    assert_eq!(rolled, camera);
    assert_eq!(controls, old);
}

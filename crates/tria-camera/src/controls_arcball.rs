//! Free rotation like a ball under the hand, with panning, zoom, roll and inertia.
use tria_math::{Quat, Vec3};

use crate::{
    CameraError, PerspectiveCamera,
    controls_pointer::{positive, remaining, slopes},
};

/// Turns the view like a ball that the pointer holds, without a fixed up axis.
///
/// A drag over the middle of the view turns the ball, and a drag around its edge rolls the
/// view, so every orientation can be reached. Feed pointer movements as they come and call
/// [`Self::update`] once per frame. Cursors are in normalized device coordinates, see
/// [`crate::screen_to_ndc`].
///
/// ```
/// use tria_camera::{ArcballControls, PerspectiveCamera};
/// use tria_math::Vec3;
/// let mut camera =
///     PerspectiveCamera::new(Vec3::Z * 5.0, Vec3::ZERO, Vec3::Y, 0.9, 1.0, 0.1, 100.0).unwrap();
/// let mut controls = ArcballControls::new(&camera).unwrap();
/// controls.rotate([0.0, 0.0], [0.4, 0.2], &camera).unwrap(); // dragged to the right and up
/// controls.zoom(0.5, [0.0, 0.0], &camera).unwrap();
/// while controls.update(1.0 / 60.0, &mut camera).unwrap() {} // until it comes to rest
/// assert!((camera.eye().length() - 2.5).abs() < 1e-3);
/// ```
#[derive(Clone, Debug, PartialEq)]
pub struct ArcballControls {
    goal: Pose,
    // What leads from the goal to the view on screen, see `Lag` of the orbit controls.
    slide: Vec3,
    turn: Quat,
    zoom: f32,
    limits: [f32; 2],
    /// Seconds until about two thirds of a movement is done. 0 follows at once.
    pub smoothing: f32,
    /// Radius of the ball in half view heights. Outside of it a drag rolls the view.
    pub ball: f32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
struct Pose {
    target: Vec3,
    /// Turns the camera axes, right, up and back, into world space.
    turn: Quat,
    distance: f32,
}

impl Pose {
    fn axis(&self, local: Vec3) -> Result<Vec3, CameraError> {
        self.turn.rotate_vec3(local).ok_or(CameraError::InvalidView)
    }

    fn apply_to(&self, camera: &mut PerspectiveCamera) -> Result<(), CameraError> {
        let eye = self.target + self.axis(Vec3::Z)? * self.distance;
        camera.set_view(eye, self.target, self.axis(Vec3::Y)?)
    }

    fn checked(self) -> Result<Self, CameraError> {
        let fine = self.target.is_finite() && self.distance.is_finite() && self.distance > 0.0;
        fine.then_some(self).ok_or(CameraError::InvalidView)
    }
}

impl ArcballControls {
    /// Starts from the view of `camera`.
    pub fn new(camera: &PerspectiveCamera) -> Result<Self, CameraError> {
        let offset = camera.eye() - camera.target();
        let axes = offset.try_normalize().and_then(|back| {
            let right = camera.up().cross(back).try_normalize()?;
            Quat::from_basis(right, back.cross(right).try_normalize()?, back)
        });
        let goal = Pose {
            target: camera.target(),
            turn: axes.ok_or(CameraError::InvalidView)?,
            distance: offset.length(),
        };
        Ok(Self {
            goal: goal.checked()?,
            slide: Vec3::ZERO,
            turn: Quat::IDENTITY,
            zoom: 0.0,
            limits: [f32::MIN_POSITIVE, f32::MAX],
            smoothing: 0.08,
            ball: 0.9,
        })
    }

    /// Smallest and largest distance to the target.
    pub fn set_distance_limits(&mut self, min: f32, max: f32) -> Result<(), CameraError> {
        if !min.is_finite() || !max.is_finite() || min <= 0.0 || max < min {
            return Err(CameraError::InvalidView);
        }
        self.limits = [min, max];
        let distance = self.goal.distance.clamp(min, max);
        self.change(Pose {
            distance,
            ..self.goal
        })
    }

    /// Point the camera turns around once it is at rest.
    #[must_use]
    pub const fn target(&self) -> Vec3 {
        self.goal.target
    }

    /// Changes where the view is going. What is on screen stays and follows later.
    fn change(&mut self, goal: Pose) -> Result<(), CameraError> {
        let goal = goal.checked()?;
        let shown = self.turn * self.goal.turn;
        let turn = (shown * inverse(goal.turn)).try_normalize();
        self.turn = turn.ok_or(CameraError::InvalidView)?;
        self.slide = self.slide + self.goal.target - goal.target;
        self.zoom += (self.goal.distance / goal.distance).ln();
        self.goal = goal;
        Ok(())
    }

    /// Turns the ball so that the point of it under the cursor `from` goes to the cursor `to`.
    pub fn rotate(
        &mut self,
        from: [f32; 2],
        to: [f32; 2],
        camera: &PerspectiveCamera,
    ) -> Result<(), CameraError> {
        let ball = positive(self.ball)?;
        let point = |[x, y]: [f32; 2]| {
            let (x, y) = (x * camera.aspect(), y);
            let square = x * x + y * y;
            // The ball in the middle continues as a flat funnel, so there is no jump.
            let z = if square < ball * ball * 0.5 {
                (ball * ball - square).sqrt()
            } else {
                ball * ball * 0.5 / square.sqrt()
            };
            Vec3::new(x, y, z)
                .try_normalize()
                .ok_or(CameraError::InvalidViewport)
        };
        let (a, b) = (point(from)?, point(to)?);
        let axis = a.cross(b);
        let angle = axis.length().atan2(a.dot(b));
        let Some(turn) = Quat::from_axis_angle(axis, -angle) else {
            return Ok(()); // No movement.
        };
        self.turn_by(turn)
    }

    /// Rolls the view around its middle by `angle` radians. Positive turns the picture
    /// counter-clockwise.
    pub fn roll(&mut self, angle: f32) -> Result<(), CameraError> {
        let turn = Quat::from_axis_angle(Vec3::Z, -angle);
        self.turn_by(turn.ok_or(CameraError::InvalidView)?)
    }

    /// Applies a turn given in the axes of the camera.
    fn turn_by(&mut self, turn: Quat) -> Result<(), CameraError> {
        let turn = (self.goal.turn * turn).try_normalize();
        self.change(Pose {
            turn: turn.ok_or(CameraError::InvalidView)?,
            ..self.goal
        })
    }

    /// Slides the view so that the point under the cursor `from` goes to the cursor `to`. The
    /// point lies on the plane through the target that faces the camera.
    pub fn pan(
        &mut self,
        from: [f32; 2],
        to: [f32; 2],
        camera: &PerspectiveCamera,
    ) -> Result<(), CameraError> {
        let [from, to] = [from, to].map(|cursor| slopes(cursor, camera));
        self.slide_by([from[0] - to[0], from[1] - to[1]], self.goal.distance)
    }

    fn slide_by(&mut self, [x, y]: [f32; 2], distance: f32) -> Result<(), CameraError> {
        let step = self.goal.axis(Vec3::new(x, y, 0.0) * distance)?;
        self.change(Pose {
            target: self.goal.target + step,
            ..self.goal
        })
    }

    /// Zooms by a factor, below 1 for closer. The point under the cursor stays in place. Pass
    /// `[0.0, 0.0]` to zoom towards the target.
    pub fn zoom(
        &mut self,
        factor: f32,
        cursor: [f32; 2],
        camera: &PerspectiveCamera,
    ) -> Result<(), CameraError> {
        let before = self.goal.distance;
        let [min, max] = self.limits;
        let distance = (before * positive(factor)?).clamp(min, max);
        let step = Vec3::from_array([slopes(cursor, camera)[0], slopes(cursor, camera)[1], 0.0])
            * (before - distance);
        self.change(Pose {
            target: self.goal.target + self.goal.axis(step)?,
            distance,
            ..self.goal
        })
    }

    /// Makes `point` the new middle, for example what a double click hits.
    pub fn focus(&mut self, point: Vec3) -> Result<(), CameraError> {
        self.change(Pose {
            target: point,
            ..self.goal
        })
    }

    /// Advances by `dt` seconds and moves `camera`. Returns whether it still moves, so an
    /// application can stop drawing when the answer is `false`.
    pub fn update(&mut self, dt: f32, camera: &mut PerspectiveCamera) -> Result<bool, CameraError> {
        if !dt.is_finite() || dt < 0.0 {
            return Err(CameraError::InvalidView);
        }
        let keep = remaining(dt, self.smoothing);
        let axis = Vec3::new(self.turn.x, self.turn.y, self.turn.z);
        let half = axis.length();
        // Both signs of a quaternion are the same turn. This takes the short way.
        let angle = 2.0 * half.atan2(self.turn.w.abs()).copysign(self.turn.w);
        let moving = angle.abs().max(self.zoom.abs()) >= 1e-5
            || self.slide.length() > self.goal.distance * 1e-5;
        let keep = if moving { keep } else { 0.0 };
        self.turn = Quat::from_axis_angle(axis, angle * keep).unwrap_or_default();
        self.slide *= keep;
        self.zoom *= keep;
        let shown = Pose {
            target: self.goal.target + self.slide,
            turn: self.turn * self.goal.turn,
            distance: self.goal.distance * self.zoom.exp(),
        };
        shown.apply_to(camera)?;
        Ok(moving)
    }
}

fn inverse(turn: Quat) -> Quat {
    Quat::new(turn.w, -turn.x, -turn.y, -turn.z)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn camera(eye: Vec3, target: Vec3) -> PerspectiveCamera {
        PerspectiveCamera::new(eye, target, Vec3::Y, 0.9, 1.6, 0.1, 1000.0).unwrap()
    }

    fn settle(controls: &mut ArcballControls, view: &mut PerspectiveCamera, rate: f32) -> f32 {
        let frames = (1..30_000).find(|_| !controls.update(1.0 / rate, view).unwrap());
        frames.expect("comes to rest") as f32 / rate
    }

    /// World point under a cursor on the plane through the target that faces the camera.
    fn under(view: &PerspectiveCamera, [x, y]: [f32; 2]) -> Vec3 {
        let ray = view.ray_from_ndc(x, y).unwrap();
        let normal = view.eye() - view.target();
        ray.at((view.target() - ray.origin()).dot(normal) / ray.direction().dot(normal))
    }

    #[test]
    fn a_drag_turns_the_front_with_the_pointer_and_around_the_edge_it_rolls() {
        let mut view = camera(Vec3::Z * 5.0, Vec3::ZERO);
        let mut controls = ArcballControls::new(&view).unwrap();
        controls.smoothing = 0.0;
        controls.rotate([0.0; 2], [0.2, 0.0], &view).unwrap();
        controls.update(0.1, &mut view).unwrap();
        // The front of the ball follows to the right, so the camera goes to the left.
        assert!(view.eye().x < -1.0 && view.eye().y.abs() < 1e-5);
        assert!((view.eye().length() - 5.0).abs() < 1e-4);

        // A full circle far outside the ball rolls once around and changes nothing else.
        let start = view;
        let at = |i: u32| {
            let (sine, cosine) = (i as f32 / 64.0 * std::f32::consts::TAU).sin_cos();
            [cosine * 40.0 / 1.6, sine * 40.0]
        };
        for i in 0..16 {
            controls.rotate(at(i), at(i + 1), &view).unwrap();
        }
        controls.update(0.1, &mut view).unwrap();
        assert!((view.eye() - start.eye()).length() < 0.2);
        // A quarter turn counter-clockwise of the picture brings its right side up.
        let right = Vec3::Y.cross(start.eye()).try_normalize().unwrap();
        assert!(view.up().dot(right) > 0.99, "{:?}", view.up());
    }

    #[test]
    fn it_passes_over_the_top_and_back() {
        let mut view = camera(Vec3::new(1.0, 2.0, 5.0), Vec3::new(1.0, 1.0, 0.0));
        let start = view;
        let mut controls = ArcballControls::new(&view).unwrap();
        for _ in 0..8 {
            controls.rotate([0.0, 0.1], [0.0, -0.3], &view).unwrap();
        }
        settle(&mut controls, &mut view, 60.0);
        assert!(view.up().y < 0.0, "upside down: {:?}", view.up());
        for _ in 0..8 {
            controls.rotate([0.0, -0.3], [0.0, 0.1], &view).unwrap();
        }
        settle(&mut controls, &mut view, 60.0);
        assert!((view.eye() - start.eye()).length() < 1e-3);
        assert!(view.up().dot(Vec3::Y) > 0.97);
    }

    #[test]
    fn panning_and_zooming_keep_the_point_under_the_cursor() {
        let mut view = camera(Vec3::new(3.0, 4.0, 5.0), Vec3::new(0.0, 0.5, 0.0));
        let mut controls = ArcballControls::new(&view).unwrap();
        controls.roll(0.7).unwrap();
        settle(&mut controls, &mut view, 60.0);
        let held = under(&view, [0.4, -0.3]);
        controls.zoom(0.5, [0.4, -0.3], &view).unwrap();
        settle(&mut controls, &mut view, 60.0);
        assert!((under(&view, [0.4, -0.3]) - held).length() < 1e-3);
        controls.pan([0.4, -0.3], [-0.2, 0.6], &view).unwrap();
        settle(&mut controls, &mut view, 60.0);
        assert!((under(&view, [-0.2, 0.6]) - held).length() < 1e-3);

        controls.set_distance_limits(2.0, 8.0).unwrap();
        controls.zoom(100.0, [0.0; 2], &view).unwrap();
        controls.focus(Vec3::X).unwrap();
        settle(&mut controls, &mut view, 60.0);
        assert_eq!(view.target(), Vec3::X);
        assert!(((view.eye() - Vec3::X).length() - 8.0).abs() < 1e-3);
        assert!(controls.set_distance_limits(3.0, 1.0).is_err());
        assert!(controls.zoom(0.0, [0.0; 2], &view).is_err());
        assert!(controls.rotate([f32::NAN; 2], [0.0; 2], &view).is_err());
        assert!(controls.focus(Vec3::splat(f32::NAN)).is_err());
    }

    #[test]
    fn it_comes_to_rest_anywhere_at_any_frame_rate() {
        for place in [0.0, 1e3, 1e6] {
            for rate in [30.0, 144.0, 5000.0] {
                let target = Vec3::splat(place);
                let mut view = camera(target + Vec3::new(3.0, 2.0, 4.0), target);
                let mut controls = ArcballControls::new(&view).unwrap();
                controls.rotate([0.1, 0.1], [-0.5, 0.4], &view).unwrap();
                controls.pan([0.0; 2], [0.3, 0.2], &view).unwrap();
                controls.zoom(1.3, [0.2, 0.2], &view).unwrap();
                let time = settle(&mut controls, &mut view, rate);
                assert!((0.8..1.2).contains(&time), "{place} {rate}: {time}");
            }
        }
    }
}
